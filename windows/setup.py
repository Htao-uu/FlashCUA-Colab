"""Build only the local Live client. Never allocate a GPU during setup."""
import os
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
src = here.parent/'flash-src'
rev = 'ab2b1b1c75772b096aa3be47298cc58234c6056d'
src.mkdir(exist_ok=True)
os.chdir(src)
if not (src/'.git').exists():
    subprocess.run(['git','init','-q'],check=True)
if subprocess.run(['git','rev-parse','--verify','-q','HEAD'],stdout=subprocess.DEVNULL).returncode:
    subprocess.run(['git','fetch','--depth=1','https://github.com/Pranjal2041/flashcua.git',rev],check=True)
    subprocess.run(['git','checkout','--detach','FETCH_HEAD'],check=True)
if subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()!=rev:
    sys.exit('Unexpected FlashCUA version')
patch = ['git','apply','--ignore-space-change']
if subprocess.run(patch+['--reverse','--check',here/'client.patch'],stderr=subprocess.DEVNULL).returncode:
    subprocess.run(patch+[here/'client.patch'],check=True)
os.environ.pop('CARGO_TARGET_DIR',None)
subprocess.run([sys.executable,'live/windows.py','setup'],check=True)
python = src/'.venv/Scripts/python.exe'
subprocess.run([python,'-m','ensurepip','--upgrade'],check=True)
subprocess.run([python,'-m','pip','install','-r',here/'requirements.txt'],check=True)
# Only the bundled x64 Opus runtime is needed from this pinned wheel.
import hashlib, tempfile, zipfile
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([python,'-m','pip','download','--no-deps','--only-binary=:all:',
                    '-d',tmp,'discord.py==2.7.1'],check=True)
    with zipfile.ZipFile(next(Path(tmp).glob('*.whl'))) as wheel:
        dll = wheel.read('discord/bin/libopus-0.x64.dll')
    if hashlib.sha256(dll).hexdigest() != 'c84da836e8d92421ac305842cfe5a724898ed09d340d46b129e210bdc9448131':
        sys.exit('Invalid libopus digest')
    (here/'libopus-0.x64.dll').write_bytes(dll)
(src/'.venv/flashcua-installed-v2').touch()
