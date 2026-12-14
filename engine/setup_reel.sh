#!/usr/bin/env bash
# One-time setup per session for engine/reel.py: logo + icon libraries.
# The narrator is Gemini Charon (engine/voice_charon.py + engine/get_voice.sh), so no voice model is needed here.
# KOKORO=1 bash engine/setup_reel.sh also installs the old Kokoro voice, for the emergency --kokoro flag only.
set -euo pipefail
cd "$(dirname "$0")"
pip install --break-system-packages -q soundfile pillow numpy >/dev/null 2>&1 || pip install --break-system-packages soundfile pillow numpy
mkdir -p .cache
if [ "${KOKORO:-0}" = "1" ]; then
  pip install --break-system-packages -q kokoro-onnx >/dev/null 2>&1 || pip install --break-system-packages kokoro-onnx
  REL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
  [ -s .cache/kokoro.onnx ] || curl -sSfL -o .cache/kokoro.onnx "$REL/kokoro-v1.0.onnx"
  [ -s .cache/voices.bin ]  || curl -sSfL -o .cache/voices.bin  "$REL/voices-v1.0.bin"
fi
[ -d node_modules/simple-icons ] && [ -d node_modules/lucide-static ] || npm install --silent --no-audit --no-fund
python3 -c "import playwright" && command -v ffmpeg >/dev/null
echo "reel engine ready"
