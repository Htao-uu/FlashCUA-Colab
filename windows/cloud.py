"""Authenticated Colab MCP client. Credentials stay in memory."""
import json
import uuid
import time
import requests
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

NAME = 'runtimes/flashcua-l4'
SPEC = dict(variant='VARIANT_GPU', accelerator='L4', shape='SHAPE_STANDARD')
SCOPE = 'https://www.googleapis.com/auth/colaboratory'


def validate(config):
    app = config.get('installed', {})
    if not all(isinstance(app.get(k), str) and app[k].strip()
               for k in ('client_id', 'client_secret', 'auth_uri', 'token_uri')):
        raise ValueError('请提供完整的 Google 桌面应用 OAuth JSON')
    if (app['auth_uri'] not in ('https://accounts.google.com/o/oauth2/auth',
                                'https://accounts.google.com/o/oauth2/v2/auth')
            or app['token_uri'] != 'https://oauth2.googleapis.com/token'
            or not app['client_id'].endswith('.apps.googleusercontent.com')):
        raise ValueError('请重新下载 Google 桌面应用凭据')


class Colab:
    def __init__(self, config):
        validate(config)
        flow = InstalledAppFlow.from_client_config(config, [SCOPE])
        self.creds = flow.run_local_server(port=0, host='127.0.0.1', timeout_seconds=240,
                                           authorization_prompt_message='请在浏览器完成 Google 授权')
        self.http = requests.Session()
        result = self.rpc('initialize', dict(protocolVersion='2025-06-18', capabilities={},
                                             clientInfo=dict(name='flashcua', version='1.0')))
        self.http.headers['MCP-Protocol-Version'] = result['protocolVersion']
        self.rpc('notifications/initialized', {}, True)

    def rpc(self, method, params, notify=False):
        if not self.creds.valid:
            self.creds.refresh(Request())
        msg = dict(jsonrpc='2.0', method=method, params=params)
        if not notify:
            msg['id'] = str(uuid.uuid4())
        headers = {'Authorization': 'Bearer ' + self.creds.token,
                   'Accept': 'application/json, text/event-stream'}
        with self.http.post('https://colaboratory.googleapis.com/mcp', json=msg,
                            headers=headers, stream=True, timeout=(15, 650),
                            allow_redirects=False) as r:
            r.raise_for_status()
            if 'Mcp-Session-Id' in r.headers:
                self.http.headers['Mcp-Session-Id'] = r.headers['Mcp-Session-Id']
            if notify:
                return
            if 'event-stream' in r.headers.get('Content-Type', ''):
                for line in r.iter_lines(chunk_size=1):
                    if line.startswith(b'data:'):
                        data = json.loads(line[5:])
                        if data.get('id') == msg['id']:
                            break
                else:
                    raise ConnectionError('MCP 连接中断')
            else:
                data = r.json()
            if 'error' in data:
                raise RuntimeError(str(data['error'].get('code')))
            return data['result']

    def call(self, name, /, **args):
        r = self.rpc('tools/call', dict(name=name, arguments=args))
        text = next((x['text'] for x in r.get('content', []) if x['type']=='text'), '')
        if r.get('isError'):
            for flag in ('UNAVAILABLE','DEADLINE_EXCEEDED','RESOURCE_EXHAUSTED'):
                if flag in text:
                    raise TimeoutError(flag)
            raise RuntimeError(name + ' 失败，请核实授权、额度与实例状态')
        if 'structuredContent' in r:
            return r['structuredContent']
        if name == 'delete_runtime':
            return {}
        if not text:
            raise RuntimeError('Colab 返回为空，无法确认实例状态')
        return json.loads(text)

    def existing(self):
        return next((r for r in self.call('list_runtimes').get('runtimes', [])
                     if r['name'] == NAME), None)

    def ensure(self, auto):
        runtime = self.existing()
        if runtime:
            if runtime['runtimeSpec'] != SPEC:
                raise ValueError('同名实例规格不匹配，已停止')
            return False
        if auto is not True:
            raise ValueError('没有专用实例，自动部署未开启')
        specs = self.call('list_runtime_specs').get('runtimeSpecs', [])
        if not any(x.get('eligible') and x['key']==SPEC for x in specs):
            raise ValueError('此账号没有标准 L4 可用额度或权限')
        print('正在创建专用 L4 实例…', flush=True)
        self.call('create_runtime', runtimeId=NAME.split('/')[1],
                  requestId=str(uuid.uuid4()), runtime=dict(runtimeSpec=SPEC))
        return True

    def run(self, code):
        id = str(uuid.uuid4())
        for i in range(12):
            try:
                result = self.call('execute_code', session=NAME+'/sessions/flashcua',
                                   executionId=id, code=code)
                break
            except (TimeoutError, requests.ConnectionError, requests.Timeout):
                if i == 11:
                    raise
                time.sleep(min(30, 2**i))
        if result.get('executionError'):
            raise RuntimeError('云端执行失败 ' + result['executionError']['name'])
        return result.get('stdout', '').strip()
