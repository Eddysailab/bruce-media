"""Bruce narrator: Gemini TTS voice "Charon" (Eddy, chosen 29 Nov 2026, wired in 14 Dec 2026).

Runs INSIDE the Composio remote workbench (it needs run_composio_tool and the Gemini and GitHub
connections). It speaks each scene's "say" line with Charon, checks every clip, and publishes the
clips (one commit) to the voice-cache branch of Eddysailab/bruce-media as SLUG/NN.wav plus SLUG/manifest.json.
In the workspace, engine/get_voice.sh SLUG then unpacks them for engine/reel.py.

Use (one workbench cell, after COMPOSIO_SEARCH_TOOLS has opened a session):
    import requests
    exec(requests.get("https://raw.githubusercontent.com/Eddysailab/bruce-media/main/engine/voice_charon.py", timeout=30).text)
    manifest = make_voice("2026-12-14-topic-slug", [scene["say"] for scene in spec["scenes"]])
    print(manifest["ok"], manifest["seconds"], manifest["log"])
"""
import base64, hashlib, io, json, re, time, wave

VOICE_NAME = "Charon"
MODELS = ["gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"]
STYLE = "Say in a deep, confident, engaging narrator voice, natural and conversational, with energy and a steady pace"
OWNER, REPO, BRANCH = "Eddysailab", "bruce-media", "voice-cache"
SR = 24000
MIN_WPS, MAX_WPS = 1.6, 4.6     # outside this, the clip is wrong (cut off, or extra words read aloud)


def say_hash(says):
    return hashlib.sha256(json.dumps(says, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _words(t):
    return len(re.findall(r"\S+", t or ""))


def _trim(pcm):
    """Trim leading and trailing silence from 16-bit mono PCM, keeping a small natural margin."""
    import array
    a = array.array("h"); a.frombytes(pcm)
    thr = 330  # about 1% of full scale
    idx = [i for i in range(0, len(a), 120) if abs(a[i]) > thr]
    if not idx:
        return pcm
    s = max(0, idx[0] - 480); e = min(len(a), idx[-1] + 1440)
    return a[s:e].tobytes()


def _speak(text):
    last = "no attempt"
    for model in MODELS:
        for attempt in range(2):
            r, err = run_composio_tool("GEMINI_GENERATE_CONTENT", {
                "model": model, "voice_name": VOICE_NAME, "prompt": f"{STYLE}: {text}"})
            if err or not r or not (r.get("data") or {}).get("audio_data"):
                last = f"{model}: {err or 'no audio returned'}"; time.sleep(3); continue
            mime = (r["data"].get("mime_type") or "").lower()
            if "rate=24000" not in mime or "l16" not in mime:
                last = f"{model}: unexpected audio format {mime}"; continue
            pcm = _trim(base64.b64decode(r["data"]["audio_data"]))
            secs = len(pcm) / 2 / SR
            wps = _words(text) / secs if secs else 0
            if not (MIN_WPS <= wps <= MAX_WPS):
                last = f"{model}: clip is {secs:.1f}s for {_words(text)} words ({wps:.1f} words/s), out of range"; continue
            return pcm, secs, model, None
    return None, 0, None, last


def _wav_b64(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def make_voice(slug, says):
    """Speak every line with Charon and publish to voice-cache/SLUG in one commit. Returns the manifest dict."""
    from concurrent.futures import ThreadPoolExecutor
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-z0-9-]+", slug):
        raise ValueError("slug must look like 2026-12-14-topic-slug (the posts/ folder name)")
    if not says or any(not s.strip() for s in says):
        raise ValueError("every scene needs a non-empty say line")
    # Safety: never write anywhere but the existing voice-cache branch.
    b, err = run_composio_tool("GITHUB_GET_A_BRANCH", {"owner": OWNER, "repo": REPO, "branch": BRANCH})
    if err or not b or (b.get("data") or {}).get("name") != BRANCH:
        raise RuntimeError(f"branch {BRANCH} not found, refusing to write: {err or b}")
    with ThreadPoolExecutor(max_workers=4) as ex:   # parallel so a 7-scene reel fits the 180 s workbench limit
        results = list(ex.map(_speak, says))
    clips, log = [], []
    for i, (text, (pcm, secs, model, problem)) in enumerate(zip(says, results)):
        if problem:
            raise RuntimeError(f"Charon failed on scene {i + 1}: {problem}")
        clips.append((pcm, secs, model)); log.append(f"scene {i + 1}: {secs:.2f}s, {_words(text)} words, {model}")
    total = sum(c[1] for c in clips)
    manifest = {"ok": True, "slug": slug, "voice": VOICE_NAME, "models": sorted({c[2] for c in clips}),
                "say_hash": say_hash(says), "clips": [f"{i:02d}.wav" for i in range(len(clips))],
                "durations": [round(c[1], 3) for c in clips], "seconds": round(total, 2),
                "words": sum(_words(s) for s in says), "log": log,
                "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    upserts = [{"path": f"{slug}/{i:02d}.wav", "content": _wav_b64(c[0]), "encoding": "base64"} for i, c in enumerate(clips)]
    upserts.append({"path": f"{slug}/manifest.json", "content": json.dumps(manifest, indent=1), "encoding": "utf-8"})
    r, err = run_composio_tool("GITHUB_COMMIT_MULTIPLE_FILES", {
        "owner": OWNER, "repo": REPO, "branch": BRANCH, "message": f"Charon voice for {slug}", "upserts": upserts})
    if err:
        raise RuntimeError(f"GitHub commit to {BRANCH} failed: {err}")
    return manifest
