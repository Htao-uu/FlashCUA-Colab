"""Microphone -> mono Opus. No audio is captured until explicitly enabled."""
import base64
import ctypes as c
import json
import queue
import sys
import threading
from pathlib import Path

class Encoder:
    def __init__(self):
        self.lib = lib = c.CDLL(str(Path(__file__).with_name('libopus-0.x64.dll')))
        lib.opus_encoder_create.argtypes = [c.c_int]*3 + [c.POINTER(c.c_int)]
        lib.opus_encoder_create.restype = c.c_void_p
        lib.opus_encoder_destroy.argtypes = [c.c_void_p]
        lib.opus_encode.argtypes = [c.c_void_p,c.c_char_p,c.c_int,c.c_char_p,c.c_int]
        err = c.c_int()
        self.ptr = lib.opus_encoder_create(16000,1,2048,c.byref(err))
        if not self.ptr or err.value:
            raise RuntimeError('Opus init')
        lib.opus_encoder_ctl.argtypes = [c.c_void_p,c.c_int,c.c_int]
        if lib.opus_encoder_ctl(self.ptr,4002,24000):
            raise RuntimeError('Opus bitrate')

    def close(self):
        if self.ptr:
            self.lib.opus_encoder_destroy(self.ptr)
            self.ptr = None

    def encode(self, pcm):
        if len(pcm)!=3200:
            raise ValueError('Expected 100 ms of 16 kHz mono int16')
        out = c.create_string_buffer(1275)
        packets = []
        for i in range(0,3200,640):
            n = self.lib.opus_encode(self.ptr,pcm[i:i+640],320,out,len(out))
            if n<=0:
                raise RuntimeError('Opus encode')
            packets.append(base64.b64encode(out.raw[:n]).decode('ascii'))
        return packets


def commands(post, boxes, uid):
    stop = threading.Event()
    def record(epoch, cancelled):
        import numpy as np
        cid = uid()
        replies = boxes[cid] = queue.Queue()
        def emit(kind,text=''):
            if not cancelled.is_set():
                print('ASR '+json.dumps([epoch,kind,str(text)]),flush=True)
        encoder = None
        try:
            import sounddevice as sd
            encoder = Encoder()
            post(dict(id=cid,start='speech'))
            if not replies.get(timeout=30).get('ready'):
                raise RuntimeError('ASR')
            if cancelled.is_set():
                return
            with sd.RawInputStream(channels=1,samplerate=16000,blocksize=1600,dtype='int16') as stream:
                emit('ready',epoch)
                sent = ack = 0
                while not cancelled.is_set():
                    samples, overflow = stream.read(1600)
                    if cancelled.is_set():
                        break
                    if overflow or sent-ack>70:
                        raise TimeoutError('audio backlog')
                    pcm = bytes(samples)
                    emit('level',int(min(100,np.max(np.abs(np.frombuffer(pcm,dtype='<i2').astype('int32')))/95)))
                    post(dict(id=cid,p=encoder.encode(pcm)))
                    sent += 1
                    while not replies.empty():
                        reply = replies.get_nowait()
                        if 'error' in reply:
                            raise RuntimeError('ASR')
                        if 'ack' in reply:
                            ack = reply['ack']
                        if 'event' in reply:
                            emit(*reply['event'])
        except Exception as exc:
            emit('error',type(exc).__name__)
        finally:
            if encoder:
                encoder.close()
            boxes.pop(cid,None)
            post(dict(id=cid))

    for line in sys.stdin:
        stop.set()
        if line.startswith('on '):
            stop = threading.Event()
            threading.Thread(target=record,args=(int(line.split()[1]),stop),daemon=True).start()
