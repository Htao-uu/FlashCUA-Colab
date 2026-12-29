"""One CPU-only recognizer per active microphone. stdin carries Opus batches."""
import base64
import ctypes as c
import json
from pathlib import Path
import re
import sys
import time

import numpy as np
import sherpa_onnx as sherpa

ROOT = Path('/content/flash-speech')
MODEL = ROOT/'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'
recognizer = sherpa.OfflineRecognizer.from_sense_voice(
    model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),
    language='zh',provider='cpu',num_threads=2,use_itn=True)
cfg = sherpa.VadModelConfig()
cfg.sample_rate = 16000
cfg.silero_vad.model = str(ROOT/'silero_vad.onnx')
cfg.silero_vad.min_silence_duration = 0.65
cfg.silero_vad.min_speech_duration = 0.22
cfg.silero_vad.max_speech_duration = 28
vad = sherpa.VoiceActivityDetector(cfg,buffer_size_in_seconds=35)
lib = c.CDLL('libopus.so.0')
lib.opus_decoder_create.restype = c.c_void_p
lib.opus_decode_float.argtypes = [c.c_void_p,c.c_char_p,c.c_int,c.c_void_p,c.c_int,c.c_int]
err = c.c_int()
decoder = lib.opus_decoder_create(16000,1,c.byref(err))
if err.value or not decoder:
    raise RuntimeError('Opus init')

def decode(samples):
    stream = recognizer.create_stream()
    stream.accept_waveform(16000,np.asarray(samples,dtype=np.float32))
    recognizer.decode_stream(stream)
    return re.sub(r'<\|[^|]*\|>','',stream.result.text).strip()

def output(**kwargs):
    print(json.dumps(kwargs),flush=True)

def run():
    pending = np.empty(0,np.float32)
    last = 0
    speaking = False
    output(ready=True)
    for seq,line in enumerate(sys.stdin,1):
        frames = json.loads(line)
        if len(frames)!=5:
            raise ValueError('invalid packet count')
        audio = np.empty((5,320),np.float32)
        for i,frame in enumerate(frames):
            packet = base64.b64decode(frame,validate=True)
            if lib.opus_decode_float(decoder,packet,len(packet),audio[i].ctypes.data,320,0)!=320:
                raise ValueError('invalid Opus frame')
        pending = np.concatenate((pending,audio.ravel()))
        while len(pending)>=512:
            vad.accept_waveform(pending[:512])
            pending = pending[512:]
        while not vad.empty():
            samples = vad.front.samples
            vad.pop()
            text = decode(samples) if len(samples)<26*16000 else ''
            if text:
                Path('/content/.flash-speech-activity').touch()
                output(event=['final',text])
            else:
                output(event=['reject','请分成短句重试'])
            speaking = False
        if vad.is_speech_detected():
            if not speaking:
                output(event=['speech',''])
                speaking = True
                last = seq
            if seq-last>=8:
                samples = vad.current_segment.samples
                if len(samples)>4800:
                    text = decode(samples)
                    if text:
                        output(event=['partial',text])
                last = seq
        if seq%5==0:
            output(ack=seq)

if '--check' in sys.argv:
    output(ready=True)
else:
    run()
