set -euo pipefail
mkdir -p /content/flash-speech
cd /content/flash-speech
test -x .venv/bin/python || uv venv --allow-existing --python 3.12 .venv
uv pip install --python .venv/bin/python sherpa-onnx==2.0.4 numpy==2.6.0
name=sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17
url=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
fetch() {
    if ! echo "$2  $1" | sha256sum --check --status 2>/dev/null; then
        curl -fsSL --retry 3 --connect-timeout 20 --max-time 500 "$url/$1" -o "$1.part"
        echo "$2  $1.part" | sha256sum --check
        mv "$1.part" "$1"
    fi
}
fetch silero_vad.onnx 9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6
if [[ ! -f "$name/.ready" ]]; then
    fetch "$name.tar.bz2" f6b2a72ebcb1ac7a764d4cfccd886e6bcb2a95c4657c2199d0ba95ed4b9ea71a
    tar xjf "$name.tar.bz2" "$name/model.int8.onnx" "$name/tokens.txt"
    touch "$name/.ready"
fi
CUDA_VISIBLE_DEVICES="" .venv/bin/python cloud_speech.py --check
