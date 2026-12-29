import os,sys,uuid,datetime,threading,queue,base64,socket,select,time,json,secrets
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'deps'))
import websocket
def uid():return uuid.uuid4().hex
sid,comm=uid(),uid()
loop='127.0.0.1'
import urllib.parse
conf=json.loads(sys.stdin.readline())
if urllib.parse.urlsplit(conf['url']).scheme != 'https':raise ValueError('HTTPS required')
ws=websocket.create_connection(conf['url'].replace('https:','wss:').rstrip('/')+'/api/kernels/'+conf['kid']+'/channels?session_id='+sid,header={'X-Colab-Runtime-Proxy-Token':conf['token']},suppress_origin=True,timeout=18,redirect_limit=0)
print("TLS",ws.status,flush=True)
def ping():
    while True:
        time.sleep(12)
        ws.ping()
threading.Thread(target=ping,daemon=True).start()
def post(d,op='comm_msg'):
    h=dict(msg_id=uid(),username='live',session=sid,date=datetime.datetime.now(datetime.timezone.utc).isoformat(),msg_type=op,version='5.3')
    content=dict(comm_id=comm,data=d)
    if op=='comm_open':content['target_name']='flash35'
    ws.send(json.dumps(dict(channel='shell',header=h,parent_header={},content=content,metadata={},buffers=[])))
def recv():
    while True:
        m=json.loads(ws.recv())
        if m['content'].get('comm_id')==comm:return m['content']['data']
post({},'comm_open')
assert recv().get('hello')=='flash35'
ws.settimeout(None)
boxes={}
def serve(t,port):
    cid=uid()
    q=boxes[cid]=queue.Queue()
    try:
        with t,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as u:
            t.settimeout(10)
            r=t.makefile('rb')
            what=r.readline(200).decode().strip()
            kind=what.split(':')[0]
            if kind not in ('probe','session') or what!=kind+':'+key+' near':return
            post(dict(id=cid,start=kind))
            status=q.get(timeout=10)
            if not status.get('ready'):print('Remote:',status.get('error'),flush=True);return
            u.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,4194304)
            u.bind((loop,0))
            t.sendall(f'at {loop}:{u.getsockname()[1]}\n'.encode())
            peer=r.readline().decode().split()[1]
            assert peer.startswith(loop+':')
            u.connect((loop,int(peer.split(':')[1])))
            u.send(b'hi')
            if r.readline().strip()!=b'open':return
            last=time.monotonic()
            while time.monotonic()-last<85:
                while not q.empty():
                    item=q.get()
                    if 'error' in item:print(item['error'],flush=True);return
                    for p in item['p']:u.send(base64.b64decode(p))
                if select.select([u],[],[],.002)[0]:
                    time.sleep(.008)
                    packets=[]
                    for _ in range(24):
                        v=u.recv(65535)
                        if v not in (b'yo',b'hi'):packets.append(base64.b64encode(v).decode())
                        if not select.select([u],[],[],0)[0]:break
                    if packets:post(dict(id=cid,p=packets));last=time.monotonic()
                    if kind=='probe' and v==b'done':break
    except Exception as e:print('Closed',type(e).__name__,flush=True)
    finally:
        boxes.pop(cid,None)
        post(dict(id=cid))
def listen(port):
    s=socket.socket()
    s.bind((loop,port))
    s.listen()
    def accept():
        while True:threading.Thread(target=serve,args=(s.accept()[0],port),daemon=True).start()
    threading.Thread(target=accept,daemon=True).start()
key=conf['key']
listen(19002)
import voice_client
threading.Thread(target=voice_client.commands,args=(post,boxes,uid),daemon=True).start()
print('READY 127.0.0.1:19002',flush=True)
while True:
    d=recv()
    if (q:=boxes.get(d.get('id'))) is not None:q.put(d)
