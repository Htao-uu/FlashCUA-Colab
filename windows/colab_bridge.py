import os,sys,threading,socket,base64,time,secrets,pathlib,queue,select
root=pathlib.Path('/content/flashcua')
sys.path.insert(0,str(root/'live'))
import wire
kpath=root/'live/.run/key'
kpath.parent.mkdir(exist_ok=True,mode=0o700)
if not kpath.exists():
    with kpath.open('x') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(secrets.token_hex(24))
os.environ.update(LIVE_KEY=kpath.read_text().strip(),LIVE_BIND='127.0.0.1')
def speech_relay(q, send):
    import json, subprocess
    d = pathlib.Path('/content/flash-speech')
    with open(d/'worker.log','a') as log, subprocess.Popen(
        [str(d/'.venv/bin/python'),'-u',str(d/'cloud_speech.py')],
        env=dict(os.environ,CUDA_VISIBLE_DEVICES=''), cwd=d, text=True,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log) as worker:
        def read():
            try:
                for line in worker.stdout:
                    send(**json.loads(line))
            finally:
                if worker.poll() not in (0,-15):
                    send(error='speech')
        reader = threading.Thread(target=read,daemon=True)
        reader.start()
        try:
            while True:
                batch=q.get(timeout=20)
                if batch is None:
                    return
                if len(batch)!=5 or any(len(b)>1800 for b in batch):
                    raise ValueError('invalid speech packet')
                worker.stdin.write(json.dumps(batch)+'\n')
                worker.stdin.flush()
        finally:
            worker.terminate()
            reader.join(timeout=2)

def bind_flash(comm,msg):
    boxes={}
    @comm.on_msg
    def receive(m):
        data=m['content']['data']
        cid=data['id']
        if 'start' in data:
            q=boxes[cid]=queue.Queue(4096)
            threading.Thread(target=relay,args=(cid,data['start'],q),daemon=True).start()
        elif cid in boxes:
            boxes[cid].put_nowait(data.get('p'))
    def relay(cid,kind,q):
        def send(**kw):comm.send(dict(id=cid,**kw))
        try:
            if kind=='speech':
                return speech_relay(q,send)
            assert kind in ('probe','session')
            addr='127.0.0.1'
            with socket.create_connection((addr,9000),3) as t,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as u:
                u.bind((addr,0))
                t.sendall((kind+':'+os.environ['LIVE_KEY']+' near\n').encode())
                peer=t.makefile('rb').readline().decode().split()[1]
                assert peer.startswith('127.0.0.1:')
                u.connect((addr,int(peer.split(':')[1])))
                t.sendall(f'at 127.0.0.1:{u.getsockname()[1]}\n'.encode())
                u.settimeout(1)
                assert u.recv(100)==b'hi'
                u.send(b'yo')
                t.sendall(b'open\n')
                send(ready=True)
                last=beat=time.monotonic()
                while time.monotonic()-last<90:
                    if kind!='session' and time.monotonic()-beat>.24:
                        u.send(b'e\xff00')
                        beat=time.monotonic()
                    while not q.empty():
                        ps=q.get()
                        if ps is None:return
                        for p in ps:u.send(base64.b64decode(p))
                        last=time.monotonic()
                    if select.select([u],[],[],.002)[0]:
                        packets=[]
                        for _ in range(64):
                            v=u.recv(65535)
                            if len(v)>2 and v!=b'e\xff00': packets.append(base64.b64encode(v).decode())
                            if not select.select([u],[],[],0)[0]:break
                        if packets:send(p=packets)
        except Exception as e:send(error=type(e).__name__)
        finally: boxes.pop(cid,None)
    comm.send({'hello':'flash35'})
get_ipython().kernel.comm_manager.register_target('flash35',bind_flash)
print('Private probe listener ready')