"""Windows entry point for a dedicated Colab runtime."""
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
from cloud import Colab, NAME, validate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = Path(os.environ.get('FLASHCUA_SRC', ROOT / 'flash-src'))
HOME = Path(os.environ['LOCALAPPDATA']) / 'FlashCUA-Colab'
PREFS = HOME / 'settings.json'
OPTIONS = (60, 15, 30, 120, 240, 0)


def settings():
    HOME.mkdir(exist_ok=True, parents=True)
    prefs = json.loads(PREFS.read_text('utf8')) if PREFS.exists() else {}
    if '--settings' in sys.argv or not Path(prefs.get('file','')).is_file():
        import tkinter as tk
        from tkinter import filedialog, ttk, messagebox
        win = tk.Tk()
        win.title('FlashCUA · Google Colab')
        box = ttk.Frame(win, padding=20)
        box.pack()
        path = tk.StringVar(value=prefs.get('file',''))
        idle = tk.StringVar(value=str(prefs.get('idle',60)))
        auto = tk.BooleanVar(value=prefs.get('auto',False))
        ttk.Label(box,text='Google 桌面应用 OAuth JSON（保存在仓库外）').grid(sticky='w')
        ttk.Entry(box,textvariable=path,width=55).grid(sticky='ew',row=1,column=0)
        ttk.Button(box,text='选择文件',command=lambda: path.set(filedialog.askopenfilename(
            filetypes=[('OAuth JSON','*.json')]))).grid(row=1,column=1)
        ttk.Label(box,text='空闲后释放实例 · 分钟（0 为永不）').grid(row=2,column=0,sticky='w',pady=12)
        ttk.Combobox(box,textvariable=idle,values=OPTIONS,width=8,state='readonly').grid(row=2,column=1)
        ttk.Checkbutton(box,text='授权后自动创建并部署专用 L4（会消耗自己的 Colab 额度）',
                        variable=auto).grid(row=3,columnspan=2,sticky='w')
        saved = []
        def save():
            try:
                p = Path(path.get()).resolve()
                if p.is_relative_to(ROOT):
                    raise ValueError('请把凭据移到仓库外')
                validate(json.loads(p.read_text('utf-8-sig')))
            except Exception:
                messagebox.showerror('配置未完成','请选择仓库外有效的 Google 桌面 OAuth JSON。')
                return
            prefs.update(file=str(p),idle=int(idle.get()),auto=auto.get())
            PREFS.write_text(json.dumps(prefs),'utf8')
            saved.append(True)
            win.destroy()
        ttk.Button(box,text='保存并连接',command=save).grid(row=4,columnspan=2,pady=(16,0))
        win.mainloop()
        if not saved:
            sys.exit()
    if (type(prefs.get('idle')) is not int or prefs['idle'] not in OPTIONS
            or type(prefs.get('auto')) is not bool):
        sys.exit('请重新运行设置')
    config = json.loads(Path(prefs['file']).read_text('utf-8-sig'))
    validate(config)
    return prefs, config


def deploy(api, prefs):
    minutes = prefs['idle']
    if not prefs['auto']:
        status = api.run("from pathlib import Path; print(Path('/content/.flashcua-ready').exists())")
        if status != 'True':
            raise ValueError('实例尚未部署，请在设置中启用自动部署')
    else:
        print('正在部署或复用 FlashCUA。首次需下载模型，源码编译可能超过一小时。',flush=True)
        script = (ROOT/'deploy.sh').read_text('utf8')
        watch = (ROOT/'runtime.py').read_text('utf8')
        status = api.run(f"""
import subprocess, sys, importlib
from pathlib import Path
Path('/content/flash_idle.py').write_text({watch!r})
sys.path.insert(0,'/content')
import flash_idle
importlib.reload(flash_idle)
ready = Path('/content/.flashcua-ready')
ready.unlink(missing_ok=True)
flash_idle.arm({minutes}, deploying=True)
log = Path('/content/flashcua-deploy.log')
try:
    with log.open('w') as out:
        rc = subprocess.run(['bash','-c',{script!r}], stdout=out, stderr=subprocess.STDOUT, timeout=10800).returncode
    if rc == 0:
        ready.touch()
        print('READY')
    else:
        print(log.read_text(errors='replace')[-1200:])
finally:
    flash_idle.arm({minutes})
""")
        if not status.endswith('READY'):
            print('完整日志位于 /content/flashcua-deploy.log')
            raise RuntimeError('部署失败，可重新运行或使用关闭实例脚本')
    code = (HERE/'colab_bridge.py').read_text('utf8')
    result = api.run(f"""import sys, ipykernel
sys.path.insert(0,'/content')
import flash_idle
flash_idle.arm({minutes})
{code}
print('KERNEL='+pathlib.Path(ipykernel.get_connection_file()).stem.removeprefix('kernel-'))""")
    if 'KERNEL=' not in result:
        raise RuntimeError('未取得内核 ID')
    info = api.call('get_runtime',name=NAME)['connectionInfo']
    return dict(url=info['url'],token=info['token'],kid=result.split('KERNEL=')[-1].strip(),
                key=secrets.token_hex(24))


def main():
    prefs, config = settings()
    api = Colab(config)
    lock = threading.Lock()
    def control(minutes):
        with lock:
            if minutes == -1:
                api.call('delete_runtime', name=NAME)
                if api.existing():
                    raise RuntimeError('请再次检查实例状态')
                return dict(text='Colab 实例已释放，请退出助手')
            if minutes not in OPTIONS:
                raise ValueError()
            api.run(f'import flash_idle; flash_idle.arm({minutes})')
            prefs['idle'] = minutes
            PREFS.write_text(json.dumps(prefs),'utf8')
            label = f'{minutes} 分钟' if minutes else '永不自动关闭'
            return dict(text='Colab 空闲设置已更新 · '+label, label=label)
    if '--shutdown' in sys.argv:
        if not api.existing():
            print('专用实例未运行')
            return
        if input('将删除 flashcua-l4 及其临时文件，输入 YES 确认 ') == 'YES':
            print(control(-1)['text'])
        return
    os.chdir(SRC)
    sys.path.insert(0,str(SRC/'live'))
    import panel, wire
    if not all((SRC/'.target/release'/n).is_file() for n in ('LivePanel.exe','livenet.dll','livecapture.dll')):
        raise ValueError('请先完成本地编译')
    api.ensure(prefs['auto'])
    try:
        conf = deploy(api,prefs)
    except BaseException:
        print('请检查云端实例。可用 shutdown.cmd 手动释放。')
        raise
    os.environ.update(LIVE_KEY=conf['key'], FLASHCUA_ASR_DIR=os.getenv('FLASHCUA_ASR_DIR',str(HERE)),
                      FLASHCUA_IDLE=str(prefs['idle']))
    panel.cloud_handler = control
    connect = wire.Net.connect
    def warm(self, relay):
        link = connect(self,relay)
        time.sleep(1.5)
        return link
    wire.Net.connect = warm
    proc = subprocess.Popen([sys.executable,'-u',HERE/'bridge.py'], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,text=True)
    try:
        proc.stdin.write(json.dumps(conf)+'\n')
        proc.stdin.close()
        for line in proc.stdout:
            if line.startswith('READY '):
                break
        else:
            raise ConnectionError('通道建立失败，请重启客户端')
        def drain():
            for line in proc.stdout:
                print(line.rstrip())
            print("云端通道已断开，请检查实例状态。")
        threading.Thread(target=drain,daemon=True).start()
        return panel.main(['--relay','127.0.0.1:19002'])
    finally:
        proc.terminate()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('连接或部署未完成',type(exc).__name__)
        if type(exc) in (RuntimeError,ValueError,ConnectionError):
            print(str(exc))
        sys.exit(1)
