#!/usr/bin/env bash
# Usage: bash engine/get_voice.sh SLUG [MAX_SECONDS]
# Waits for the Charon narration that engine/voice_charon.py published to the voice-cache branch,
# then unpacks it to engine/.cache/voice/SLUG/ for engine/reel.py.
set -euo pipefail
cd "$(dirname "$0")/.."
SLUG=$1; MAX=${2:-180}
for ((t=0; t<=MAX; t+=15)); do
  if git fetch -q --depth 1 origin +voice-cache:refs/remotes/origin/voice-cache 2>/dev/null && git cat-file -e "origin/voice-cache:$SLUG/manifest.json" 2>/dev/null; then
    DEST=engine/.cache/voice; mkdir -p "$DEST"; rm -rf "$DEST/$SLUG"
    git archive origin/voice-cache "$SLUG" | tar -x -C "$DEST"
    python3 -c "import json,sys; m=json.load(open('$DEST/$SLUG/manifest.json')); print('voice ready:', m['voice'], m['seconds'], 'seconds,', len(m['clips']), 'clips')"
    exit 0
  fi
  sleep 15
done
echo "Charon voice for $SLUG not found on voice-cache after ${MAX}s (run make_voice in the Composio workbench first)"; exit 1
