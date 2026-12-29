"""Offline SenseVoiceSmall worker. The only protocol output is on the private stdout pipe."""
import os, sys, json, queue, threading, time, re
from pathlib import Path
from collections import deque
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here/'asr_deps'))
channel = sys.stdout
sys.stdout = sys.stderr
os.environ.update(HF_HUB_OFFLINE="1", MODELSCOPE_OFFLINE="1", OMP_NUM_THREADS="4")
def emit(kind, text=""):
    print(json.dumps([kind, str(text)], ensure_ascii=True), file=channel, flush=True)

def init():
    global np, asr, vad
    import numpy as np
    from funasr import AutoModel
    root = Path(os.environ.get('FLASHCUA_ASR_MODELS',Path(sys.executable).parent/'modelscope_cache/models'))
    def model(name):
        dirs = (root/name, root/'iic'/name, root/('iic--'+name)/'snapshots/master')
        p = next((d for d in dirs if (d/'model.pt').is_file()),dirs[0])
        if not (p/'model.pt').is_file(): raise FileNotFoundError(name)
        return AutoModel(model=str(p), device='cpu', disable_update=True, disable_pbar=True, ncpu=4, disable_log=True)
    asr=model('SenseVoiceSmall')
    vad=model('speech_fsmn_vad_zh-cn-16k-common-pytorch')

def decode(data):
    result=asr.generate(input=data, language="zh", use_itn=True)[0]["text"]
    if '<|nospeech|>' in result or '<|BGM|>' in result and '<|Speech|>' not in result:return ''
    return re.sub(r'<\|[^|]*\|>', '',result).strip()

def recognize(blocks, active):
    cache={}
    history=deque(maxlen=6)
    utterance=None
    last=0
    for block in blocks:
        if not active():break
        history.append(block)
        value=vad.generate(input=block,cache=cache,is_final=False,chunk_size=100,max_end_silence_time=650)[0]['value']
        if utterance is not None:utterance.append(block)
        for start,end in value:
            if start>=0 and utterance is None:
                utterance=list(history)
                last=0
                emit('speech')
            if end>=0 and utterance is not None:
                if len(utterance)<=205:
                    text=decode(np.concatenate(utterance))
                    if active():
                        if text and re.search(r'\w',text):emit('final',text)
                        else:emit('reject','没听清，请再说一遍')
                else:emit('reject','指令太长，请分两次说')
                utterance=None
                history.clear()
        if utterance is not None:
            size=len(utterance)
            if size==206:emit('reject','指令太长，请分两次说')
            if size>206:utterance.pop()
            if 8<=size<=200 and size-last>=6 and active():
                last=size
                text=decode(np.concatenate(utterance))
                if text and active():emit('partial',text)

def main():
    if len(sys.argv)>1:
        import soundfile as sf
        init()
        emit('ready')
        for file in sys.argv[1:]:
            data,rate=sf.read(file,dtype='float32')
            assert rate==16000
            samples=np.pad(data,(8000,24000))
            recognize((samples[i:i+1600] for i in range(0,len(samples)-1599,1600)),lambda:True)
        return
    import sounddevice as sd
    commands=queue.Queue()
    def read():
        for cmd in sys.stdin:commands.put(cmd.strip())
        os._exit(0)
    init()
    threading.Thread(target=read,daemon=True).start()
    while True:
        token=commands.get()
        if not token.startswith('on '):continue
        if not commands.empty():continue
        audio=queue.Queue(maxsize=50)
        lost=threading.Event()
        def capture(samples,frames,clock,status):
            if status.input_overflow:lost.set()
            try:audio.put_nowait(samples[:,0].copy())
            except queue.Full:lost.set()
        def blocks():
            while commands.empty():
                if lost.is_set():raise RuntimeError('音频处理超时，请重新开启麦克风')
                try:x=audio.get(timeout=.2)
                except queue.Empty:continue
                emit('level',min(100,int(float(np.max(np.abs(x)))*350)))
                yield x
        try:
            with sd.InputStream(channels=1,samplerate=16000,blocksize=1600,dtype='float32',callback=capture):
                emit('ready',token[3:])
                recognize(blocks(),commands.empty)
        except Exception as ex:emit('error',type(ex).__name__)

if __name__=='__main__':
    try:main()
    except Exception as ex:
        emit("error",type(ex).__name__)
        raise
