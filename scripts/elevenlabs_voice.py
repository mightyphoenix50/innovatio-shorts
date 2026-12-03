"""Generates the voiceover for a Remotion episode with ElevenLabs text-to-speech.

Usage (from the project root):
    pip install requests
    python scripts/elevenlabs_voice.py remotion/episodes/mariana.json

Does the same job as azure_voice.py and gemini_voice.py, so produce.py can use any of them (VOICE_ENGINE=elevenlabs):
  1. Speaks each narration line with ElevenLabs' "with timestamps" endpoint, which returns when every character
     is spoken, so the word timings for the captions come straight from ElevenLabs (no faster-whisper needed).
     The lines before and after are sent as context, so the reading flows like one take.
  2. Retimes the episode so each scene lasts as long as its line, writes the voice track to
     remotion/public/audio/<episode>.mp3 (about -14 LUFS), saves word timings into the episode JSON
     and builds the music and sound-effects bed.

Needs ELEVENLABS_API_KEY in .env or the environment. Optional settings:
  ELEVENLABS_VOICE_ID       narrator voice (default Brian, nPczCjzI2devNBz1zQrb, one of ElevenLabs' default voices)
  ELEVENLABS_SKIT_VOICE_ID  the mascot's end-skit voice (default Jessica, cgSgspJ2msm6clMCkdW9)
  ELEVENLABS_MODEL          default eleven_multilingual_v2; eleven_flash_v2_5 costs half the credits per character
  ELEVENLABS_SPEED          speaking speed, 0.7 to 1.2 (default 1.05)

Free plan: about 10,000 credits a month, no commercial licence (not for a monetized channel), and output must
credit elevenlabs.io. Free accounts can only use the default voices over the API, not Voice Library voices,
and ElevenLabs may refuse free-plan requests from cloud servers (such as GitHub Actions) or VPNs.
The key is sent in a request header, never in the URL, so it can't appear in logs.
"""
import array
import base64
import difflib
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import requests

from scripts.env_config import ROOT, load_dotenv
from scripts.episode_timing import LEAD_IN, end_time, fit_timeline, place_skit
from scripts.gemini_voice import _write_wav, fill, tokens
from scripts import sound_design

if sys.stdout is not None and sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

SAMPLE_RATE = 24000
API = "https://api.elevenlabs.io/v1/text-to-speech"
NARRATOR = "nPczCjzI2devNBz1zQrb"  # Brian
MASCOT = "cgSgspJ2msm6clMCkdW9"  # Jessica


def _explain(r: requests.Response) -> str:
    try:
        detail = r.json().get("detail", {})
    except ValueError:
        detail = {}
    status = detail.get("status", "") if isinstance(detail, dict) else ""
    message = detail.get("message", "") if isinstance(detail, dict) else str(detail)
    hint = {
        "quota_exceeded": " (out of credits for this month)",
        "detected_unusual_activity": " (ElevenLabs blocks free-plan use from some cloud servers and VPNs: "
                                     "run it on your own computer or use a paid plan)",
        "invalid_api_key": " (check ELEVENLABS_API_KEY)",
        "voice_not_found": " (free accounts can only use the default voices over the API)",
        "paid_plan_required": " (this voice or model needs a paid plan)",
    }.get(status, "")
    return f"{r.status_code} {status} {message}".strip()[:300] + hint


def speak(text: str, voice_id: str, prev: str = "", nxt: str = "") -> tuple[array.array, dict]:
    """One ElevenLabs request. Returns 16-bit mono samples at 24 kHz and the character alignment."""
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise SystemExit("Add ELEVENLABS_API_KEY to .env (or the GitHub secrets) first.")
    body = {
        "text": text,
        "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2").strip(),
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True,
                           "speed": float(os.environ.get("ELEVENLABS_SPEED", "1.05"))},
    }
    if prev:
        body["previous_text"] = prev
    if nxt:
        body["next_text"] = nxt
    for attempt in range(6):
        try:
            # MP3 is offered on every plan; it's decoded to PCM below.
            r = requests.post(f"{API}/{voice_id}/with-timestamps", params={"output_format": "mp3_44100_128"},
                              headers={"xi-api-key": key, "Content-Type": "application/json"},
                              json=body, timeout=180)
        except requests.RequestException as e:
            print(f"   ElevenLabs unreachable ({e}); retrying", flush=True)
            time.sleep(10)
            continue
        if r.status_code == 200:
            data = r.json()
            pcm = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "pipe:1"],
                input=base64.b64decode(data["audio_base64"]), capture_output=True, check=True).stdout
            samples = array.array("h")
            samples.frombytes(pcm[: len(pcm) // 2 * 2])
            return samples, data.get("alignment") or data.get("normalized_alignment") or {}
        if r.status_code in (429, 500, 502, 503, 504):
            wait = min(60, 5 * 2 ** attempt)
            print(f"   ElevenLabs busy ({r.status_code}); retrying in {wait}s", flush=True)
            time.sleep(wait)
            continue
        raise SystemExit("ElevenLabs text-to-speech failed: " + _explain(r))
    raise SystemExit("ElevenLabs text-to-speech still busy after 6 tries.")


def word_times(text: str, alignment: dict, duration: float) -> list[dict]:
    """Turns ElevenLabs' per-character times into the captions' per-word {start, end, char, len}."""
    toks = tokens(text)
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    # Map each character of our text to its place in the alignment (identical unless ElevenLabs changed spacing).
    where = {}
    sm = difflib.SequenceMatcher(None, text, "".join(chars), autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            where[a + k] = b + k
    times = []
    for t in toks:
        first, last = where.get(t["char"]), where.get(t["char"] + t["len"] - 1)
        times.append((starts[first], ends[last]) if first is not None and last is not None and last < len(ends) else None)
    fill(toks, times, duration)
    return [{"start": t["start"], "end": t["end"], "char": t["char"], "len": t["len"]} for t in toks]


def tidy(samples: array.array, words: list[dict]) -> tuple[array.array, list[dict]]:
    """Cuts the silence ElevenLabs leaves before and after the line, keeping a short margin."""
    if not words:
        return samples, words
    lo = max(0.0, words[0]["start"] - 0.06)
    hi = min(len(samples) / SAMPLE_RATE, words[-1]["end"] + 0.15)
    clip = samples[int(lo * SAMPLE_RATE):int(hi * SAMPLE_RATE)]
    return clip, [{**w, "start": round(w["start"] - lo, 3), "end": round(w["end"] - lo, 3)} for w in words]


def say(text: str, voice_id: str, prev: str = "", nxt: str = "") -> tuple[array.array, list[dict]]:
    samples, alignment = speak(text, voice_id, prev, nxt)
    return tidy(samples, word_times(text, alignment, len(samples) / SAMPLE_RATE))


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/elevenlabs_voice.py remotion/episodes/<episode>.json")
    episode_path = os.path.abspath(sys.argv[1])
    name = os.path.splitext(os.path.basename(episode_path))[0]
    load_dotenv()

    with open(episode_path, "r", encoding="utf-8") as f:
        ep = json.load(f)

    narrator = os.environ.get("ELEVENLABS_VOICE_ID", "").strip() or NARRATOR
    texts = [n["text"] for n in ep["narration"]]
    print(f"ElevenLabs voice {narrator}, {sum(len(t) for t in texts)} characters")
    spoken = []
    for i, line in enumerate(ep["narration"]):
        prev = " ".join(texts[max(0, i - 2):i])
        nxt = texts[i + 1] if i + 1 < len(texts) else ""
        clip, words = say(line["text"], narrator, prev, nxt)
        spoken.append((clip, words))
        print(f"[{i + 1}/{len(texts)}] {len(clip) / SAMPLE_RATE:4.2f}s  {line['heading']}")

    skit = None
    if ep.get("skit"):
        skit_voice = os.environ.get("ELEVENLABS_SKIT_VOICE_ID", "").strip() or MASCOT
        skit = say(ep["skit"]["text"], skit_voice)
        print(f"[skit] {len(skit[0]) / SAMPLE_RATE:4.2f}s  {ep['skit']['text']}")

    old_end = end_time(ep)
    fit_timeline(ep, [len(s) / SAMPLE_RATE for s, _ in spoken])
    skit_start = place_skit(ep, len(skit[0]) / SAMPLE_RATE) if skit else None
    print(f"\nRetimed to fit the voice: {old_end:.1f}s -> {end_time(ep):.1f}s")

    track = array.array("h", bytes(2 * int((end_time(ep) + 1) * SAMPLE_RATE)))
    for line, (samples, words) in zip(ep["narration"], spoken):
        offset = line["from"] + LEAD_IN
        pos = int(offset * SAMPLE_RATE)
        track[pos:pos + len(samples)] = samples
        line["words"] = [{"start": round(offset + w["start"], 3), "end": round(offset + w["end"], 3),
                          "char": w["char"], "len": w["len"]} for w in words]
    if skit:
        samples, words = skit
        pos = int(skit_start * SAMPLE_RATE)
        track[pos:pos + len(samples)] = samples
        ep["skit"]["words"] = [{"start": round(skit_start + w["start"], 3), "end": round(skit_start + w["end"], 3),
                                "char": w["char"], "len": w["len"]} for w in words]

    audio_dir = os.path.join(ROOT, "remotion", "public", "audio")
    os.makedirs(audio_dir, exist_ok=True)
    raw_path = os.path.join(audio_dir, f"{name}_raw.wav")
    mp3_path = os.path.join(audio_dir, f"{name}.mp3")
    _write_wav(raw_path, track)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", raw_path, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         "-ar", "48000", "-b:a", "192k", mp3_path],
        check=True,
    )
    os.remove(raw_path)

    ep["voiceover"] = f"audio/{name}.mp3"
    ep["music"] = sound_design.build(ep, os.path.join(audio_dir, f"{name}_bed.mp3"))
    with open(episode_path, "w", encoding="utf-8") as f:
        json.dump(ep, f, indent=2)
        f.write("\n")
    print(f"\nVoiceover: {mp3_path}\nWord timings saved to {episode_path}")


if __name__ == "__main__":
    main()
