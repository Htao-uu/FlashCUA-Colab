"""Runtime lifecycle for a dedicated FlashCUA Colab MCP session."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/content")
STATE = ROOT / ".flashcua-control"

def set_idle(minutes=60, deploying=False):
    if type(minutes) is not int or minutes not in (0, 15, 30, 60, 120, 240):
        raise ValueError("Choose 0, 15, 30, 60, 120 or 240")
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(minutes=minutes, since=time.time(), kernel=os.getpid() if deploying else 0)))
    tmp.replace(STATE)

def release():
    from google.colab import runtime
    runtime.unassign()

def monitor():
    import fcntl
    lock = open(ROOT / ".flashcua-watch.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    while True:
        time.sleep(15)
        try:
            cfg = json.loads(STATE.read_text())
            if not cfg["minutes"]:
                continue
            # Only real inference updates this log. Bridge pings are not work.
            last = cfg["since"]
            # Give an active installer up to three hours, even on source builds.
            if (cfg.get("kernel") and Path(f"/proc/{cfg['kernel']}").exists()
                    and time.time() - last < 10800):
                continue
            speech = ROOT / '.flash-speech-activity'
            if speech.exists():
                last = max(last, speech.stat().st_mtime)
            current = ROOT / "flash35-current"
            if current.exists():
                run = Path(current.read_text().strip())
                for name in ("resident.log", "overlay.log"):
                    log = run / name
                    if log.exists():
                        last = max(last, log.stat().st_mtime)
            if time.time() - last >= cfg["minutes"] * 60 and json.loads(STATE.read_text()) == cfg:
                print("Idle timeout reached. Releasing Colab.", flush=True)
                release()
                return
        except Exception as exc:
            print(type(exc).__name__, flush=True)
            time.sleep(30)

def arm(minutes, deploying=False):
    set_idle(minutes, deploying)
    with open(ROOT / "flashcua-idle.log", "a") as log:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--watch"],
                         start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=log, stderr=subprocess.STDOUT)

if __name__ == "__main__" and sys.argv[1:] == ["--watch"]:
    monitor()
