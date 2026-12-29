#!/usr/bin/env bash
set -euo pipefail
cd /content
if [[ ${MODE:-35b} == 35b ]] && ! nvidia-smi --query-gpu=name --format=csv,noheader | grep -qw L4; then
    echo 'Select an NVIDIA L4 GPU in Colab.'
    exit 2
fi
nvidia-smi --query-gpu=name,memory.free --format=csv
if ! command -v Xvfb >/dev/null || ! command -v xauth >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq xvfb xauth
fi
command -v uv >/dev/null || python -m pip install -q uv
export PATH="$HOME/.cargo/bin:$PATH"
if ! command -v cargo >/dev/null; then
  curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal
fi
rev=ab2b1b1c75772b096aa3be47298cc58234c6056d
if [ ! -d flashcua ]; then
  tmp=$(mktemp -d /content/flash-src-XXXXXX)
  git -C "$tmp" init -q
  git -C "$tmp" remote add origin https://github.com/Pranjal2041/flashcua.git
  git -C "$tmp" fetch --depth 1 origin "$rev"
  git -C "$tmp" checkout -q --detach FETCH_HEAD
  mv "$tmp" flashcua
fi
cd flashcua
[ "$(git rev-parse HEAD)" = "$rev" ] || { echo "Different checkout in /content/flashcua, refusing overwrite"; exit 1; }

umask 077
MODE=${MODE:-35b}
if [[ -f /content/flash35.pid ]]; then
    pid=$(cat /content/flash35.pid)
    if [[ "$pid" =~ ^[0-9]+$ ]] && [[ -r /proc/$pid/cmdline ]] && tr '\0' ' ' < /proc/$pid/cmdline | grep -q '^bash /content/start35.sh '; then
        if [[ "$MODE" == stop ]]; then
            kill -TERM "$pid"
            for n in {1..30}; do [[ -s /proc/$pid/cmdline ]] || [[ -n "$(tr -d '\0' </proc/$pid/cmdline 2>/dev/null || true)" ]] || break; sleep 1; done
        elif [[ "$MODE" == 35b ]]; then
            echo 'Reusing existing 35B server'
            for n in {1..900}; do
                grep -q LIVE_READY /content/server35.log && break
                kill -0 "$pid" 2>/dev/null || exit 1
                sleep 1
            done
            grep -q LIVE_READY /content/server35.log
            exec xvfb-run -a -s "-screen 0 1280x736x24 -nolisten tcp" .venv/bin/python -u /content/check35.py
        fi
    fi
fi
case "$MODE" in
    stop) echo '35B stopped'; exit 0 ;;
    35b) ;;
    *) echo 'Choose 35b or stop'; exit 2 ;;
esac
cat >/content/start35.sh <<'SERVE'
#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /content/flashcua
dir=$PWD/.build/ninfer
export NINFER_URL=http://127.0.0.1:18035 NINFER_MODEL=qwen4-35b-a3b
export NINFER_FLASHCUA_COMPACT=1 NINFER_FLASHCUA_PREENCODE=0
export LIVE_BIND=127.0.0.1 LIVE_PORT=9000
export LIVE_OPTIONS='{"dump":false,"sizes":[[1280,736]],"prime":false,"settle_ms":90}'
export NINFER_API_KEY=$(python -c 'import secrets; print(secrets.token_hex(24))')
run=$(mktemp -d /content/qwen35-XXXXXX)
echo "$run" > /content/flash35-current
echo "Logs $run"
pid=""
live=""
end(){
    if [[ "$live" ]]; then kill "$live" 2>/dev/null || true; wait "$live" || true; fi
    if [[ "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" || true; fi
}
trap end EXIT
trap 'exit 0' INT TERM
for mode in resident overlay; do
    chunk=1024
    if [[ $mode == overlay ]]; then chunk=512; fi
    "$dir/build/apps/ninfer-serve" "$dir/Qwen4-35B-A3B-UD-IQ4_XS-ninfer-v3.ninfer" \
    --ngram-table "$dir/Qwen4-35B-A3B-ngram-table-IQ4_NL-ninfer-v3.ninfer" --ngram-residency ram \
    --model-id "$NINFER_MODEL" --host 127.0.0.1 --port 18035 --api-key "$NINFER_API_KEY" \
    --max-context 16384 --kv-dtype bf16 --prefill-chunk "$chunk" --embedding-residency host \
    --host-cache-mib 2048 --vision --vision-residency "$mode" --vision-max-merged 2048 \
    --spec mtp --draft-tokens 5 --draft-min-p 0.75 --structured-output --log-colours off --log-stats-panel off >"$run/$mode.log" 2>&1 &
    pid=$!
    for i in {1..360}; do
        if ! kill -0 "$pid" 2>/dev/null; then break; fi
        if curl -fs --max-time 2 -H "Authorization: Bearer $NINFER_API_KEY" "$NINFER_URL/v1/models" | grep -q "$NINFER_MODEL"; then
            echo "NInfer ready ($mode)"
            nvidia-smi --query-gpu=name,memory.used,memory.free --format=csv
            exec 4>&1
            bash live/local.sh >"$run/live.log" 2>&1 &
            live=$!
            for j in {1..180}; do
                if grep -q 'Serving on' "$run/live.log"; then
                    echo "LIVE_READY"
                    wait -n "$pid" "$live"
                    exit $?
                fi
                kill -0 "$live" 2>/dev/null || { tail -20 "$run/live.log"; exit 1; }
                sleep 1
            done
            exit 2
        fi
        sleep 1
    done
    tail -15 "$run/$mode.log"
    kill "$pid" 2>/dev/null || true
    wait "$pid" || true
    pid=""
done
exit 1

SERVE
cat >/content/check35.py <<'CHECK'
# Test real X11 button presses.
import subprocess as sp,sys,os,time,tempfile,json,random
from pathlib import Path
from Xlib import X,display
from PIL import Image
import mss
d=display.Display()
root=d.screen().root
root.change_attributes(event_mask=X.ButtonPressMask)
W,H=root.get_geometry().width,root.get_geometry().height
assert (W,H)==(1280,736)
out=Path(tempfile.mkdtemp(prefix="live35-",dir="/content"))
print("Report:",out,flush=True)
def rect(c,x,y,w,h):
    root.fill_rectangle(root.create_gc(foreground=c),x,y,w,h)
positions=[(115,190),(500,420),(887,112)]
random.SystemRandom().shuffle(positions)
colors={'green':0x19b961,'red':0xed4850,'blue':0x3565e9}
boxes=dict(zip(colors,positions))
target=os.environ.get('TARGET_COLOR','green')
assert target in boxes
def draw(done=False):
    rect(0xf0f2fa,0,0,W,H)
    for name,(x,y) in boxes.items():
        if not done or name!=target:
            rect(colors[name],x,y,258,155)
    d.sync()
    with mss.mss() as m:
        m.shot(mon=1,output=str(out/('after.png' if done else 'before.png')))
draw()
task=f'Click the {target} rectangle once. When it disappears, finish with done. Do not click any other rectangle.'
print(task,flush=True)
start=time.monotonic()
cmd=[sys.executable,'live/cli.py','run',task,'--timeout','90','--out',str(out/'report')]
proc=sp.Popen(cmd)
events=[]
try:
    while True:
        d.sync()
        while d.pending_events():
            e=d.next_event()
            if e.type==X.ButtonPress:
                x,y=e.root_x,e.root_y
                label=next((k for k,(a,b) in boxes.items() if a<=x<a+258 and b<=y<b+155),None)
                events.append(dict(x=x,y=y,button=e.detail,color=label,seconds=round(time.monotonic()-start,3)))
                print("X11",events[-1],flush=True)
                if label==target:draw(True)
        if proc.poll() is not None:break
        if time.monotonic()-start>115:raise TimeoutError("Live CLI")
        time.sleep(.015)
finally:
    if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
    d.close()
ok=proc.returncode==0 and len(events)==1 and events[0]['color']==target and events[0]['button']==1
data=dict(task=task,positions=boxes,events=events,exit_code=proc.returncode,passed=ok)
(out/'result.json').write_text(json.dumps(data,indent=2))
if not ok:sys.exit("35B click verification failed: "+str(out))
print('PASS Qwen4-35B-A3B FlashCUA Live',out,flush=True)

CHECK
cat >/content/auto35.sh <<'AUTO'
set -eu
cd /content/flashcua
if [ ! -x .build/ninfer/build/apps/ninfer-serve ]; then echo 'Waiting for build'; exit 1; fi
touch /content/server35.log
: >/content/server35.log
nohup bash /content/start35.sh </dev/null >/content/server35.log 2>&1 &
srv=$!
echo "$srv" >/content/flash35.pid
for i in {1..1000}; do
  if grep -q LIVE_READY /content/server35.log; then
    xvfb-run -a -s "-screen 0 1280x736x24 -nolisten tcp" .venv/bin/python -u /content/check35.py
    exit 0
  fi
  if ! kill -0 "$srv" 2>/dev/null; then tail -20 /content/server35.log; exit 1; fi
  sleep 1
done
exit 1
AUTO
cache=/content/ninfer-L4.gz
exe=.build/ninfer/build/apps/ninfer-serve
fetch_binary() {
    local url=https://github.com/Htao-uu/FlashCUA-Colab/releases/download/l4-v1/ninfer-L4.gz
    mkdir -p "$cache.parts"
    for i in {01..17}; do
        part="$cache.parts/$i"
        if [[ ! -s "$part" ]]; then
            echo "Fetching L4 binary $i/17"
            curl -fsSL --retry 3 --connect-timeout 15 --max-time 180 "$url.$i" -o "$part.tmp" || return 1
            mv "$part.tmp" "$part" || return 1
        fi
    done
    cat "$cache.parts"/{01..17} > "$cache.tmp" || return 1
    echo "7d1a6e835a5febfc932a3390694041c812f4f1633ac3b083a48f5d74d9a1a234  $cache.tmp" | sha256sum -c - || return 1
    mv "$cache.tmp" "$cache"
}
if [[ ! -x "$exe" && ! -f "$cache" && ${FORCE_SOURCE:-0} != 1 ]]; then
    fetch_binary || echo 'Binary unavailable. Building from source.'
fi
if [[ ! -x "$exe" && -f "$cache" && ${FORCE_SOURCE:-0} != 1 ]]; then
    echo "7d1a6e835a5febfc932a3390694041c812f4f1633ac3b083a48f5d74d9a1a234  $cache" | sha256sum -c -
    mkdir -p "$(dirname "$exe")"
    gzip -dc "$cache" > "$exe.tmp"
    echo "9325f13e44c5aeb58e59e559d1aaaf96ee9ab3fbc9ca9ba9162ed3df38b08f14  $exe.tmp" | sha256sum -c -
    if ! ldd "$exe.tmp" | grep -q 'not found'; then
        chmod 700 "$exe.tmp"
        mv "$exe.tmp" "$exe"
    fi
fi
if [[ ! -x .build/ninfer/build/apps/ninfer-serve ]]; then
    apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ninja-build libavformat-dev libavcodec-dev libavutil-dev libswscale-dev libhwloc-dev liburing-dev libcurl4-openssl-dev libjpeg-dev libzstd-dev meson nasm
fi
bash live/local.sh setup
set -eo pipefail
cd /content/flashcua
mkdir -p .build/ninfer
sed -e 's/curl.exe/curl/g;s/tar.exe/tar/g' tools/build_ninfer_windows.py > tools/l4build.py
if [[ ! -x .build/ninfer/build/apps/ninfer-serve && ! -f .build/ninfer/src/.linux-ready ]]; then
python -c 'from tools.l4build import *; apply_overlay(unpack("src"))'
cd /content/flashcua/.build/ninfer/src
python - <<'PY'
from pathlib import Path
def edit(path,old,new):
 p=Path(path)
 s=p.read_text()
 if old in s:p.write_text(s.replace(old,new))
 else:assert new in s
folder='src/models/qwen3_5/frontend/'
edit(folder+'processor.cpp','#include <windows.h>','''#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>''')
p=Path(folder+'serialized_vision.inc')
s=p.read_text()
if 'OpenFileMappingA' in s:
 p.write_text(s[:s.index('    const auto name =')] + '''    const auto name = "/dev/shm/" + image.mapping;
    auto buf = std::make_shared_for_overwrite<std::uint8_t[]>(bytes);
    int fd = ::open(name.c_str(), O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    struct stat st{};
    if(fd<0 || ::fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_uid!=::geteuid()
       || (st.st_mode & 077) || image.offset+bytes>static_cast<size_t>(st.st_size)
       || ::pread(fd,buf.get(),bytes,image.offset)!=static_cast<ssize_t>(bytes)){
        if(fd>=0) ::close(fd);
        throw std::invalid_argument("invalid private screenshot");
    }
    ::close(fd);
    std::shared_ptr<const void> hold(buf,buf.get());
    const auto* begin=buf.get();
''' +s[s.index('    if (payload.patch_elements'):])
edit('src/serve/serialized_request.inc','''image.mapping.size() != prefix.size() + 32 ||
                    image.mapping.find_first_not_of("0123456789abcdef", prefix.size())''','''image.mapping.size() <= prefix.size() || image.mapping.size() > 96 ||
                    image.mapping.find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyz_-", prefix.size())''')
PY

touch .linux-ready
fi
cd /content/flashcua
(
cd /content/flashcua
HF_HUB_DISABLE_PROGRESS_BARS=1 python -u - <<'PY'
from tools.l4build import *
from huggingface_hub import hf_hub_download
import time
for name,(repo,rev,digest) in MODELS.items():
    dst=WORK/name
    for i in range(4):
        try:
            if not dst.exists():
                print("Downloading",name)
                hf_hub_download("WaveCut/"+repo,filename=name,revision=rev,local_dir=WORK)
            with dst.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
            if actual!=digest:raise SystemExit('Bad digest '+name)
            print("Verified",name,actual)
            break
        except Exception:
            if i==3:raise
            time.sleep(3**i)
PY
) &
downloader=$!
if [[ ! -x .build/ninfer/build/apps/ninfer-serve ]]; then
set -e; cd /content/flashcua/.build/ninfer/src; bash scripts/fetch-media-sources.sh

set -eo pipefail
cd /content/flashcua/.build/ninfer/src
cmake -G Ninja -S . -B ../build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=89 -DNINFER_CUDA_PTX=OFF -DBUILD_TESTING=OFF
ninja -C ../build -j10 -k 16 ninfer-serve
fi
wait "$downloader"
cd /content/flashcua
bash /content/auto35.sh
