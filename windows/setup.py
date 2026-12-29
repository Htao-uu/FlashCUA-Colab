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
(src/'.venv/flashcua-installed').touch()
