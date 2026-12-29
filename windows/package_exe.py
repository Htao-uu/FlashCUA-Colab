"""Build the standalone Windows client after setup.py using the client venv."""
import os
import sys
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
src = Path(os.getenv('FLASHCUA_SRC',root/'flash-src')).resolve()
work = root/'build'
work.mkdir(exist_ok=True)
live = src/'live'
sys.path[:0] = [str(live),str(src/'ril')]
import panel
icon = work/'FlashCUA.ico'
panel.logo_image(256).save(icon,sizes=[(n,n) for n in (16,24,32,48,64,128,256)])
native = src/'.target/release'
net = Path(os.getenv('FLASHCUA_NET_DLL',native/'livenet.dll'))
args = [sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--noupx',
        '--console','--name','FlashCUA-Colab-Windows-x64','--icon',icon,
        '--paths',live,'--paths',src/'ril','--paths',here,
        '--specpath',work,'--workpath',work,'--distpath',root/'dist',
        '--hidden-import','win32timezone','--hidden-import','mss.windows',
        '--copy-metadata','google-auth-oauthlib','--copy-metadata','google-auth']
for dll in [net,here/'libopus-0.x64.dll',native/'livecapture.dll',native/'LivePanel.exe']:
    args += ['--add-binary',f'{dll};.']
for data in [root/'deploy.sh',root/'runtime.py',root/'LICENSE',root/'NOTICE',live/'prompt.txt']:
    args += ['--add-data',f'{data};.']
for data in ['sensevoice.py','colab_bridge.py','cloud_speech.py','speech_setup.sh']:
    args += ['--add-data',f'{here/data};windows']
subprocess.run([*args,here/'launcher.py'],cwd=root,check=True)
