"""Generates the voiceover for a Remotion episode with Google Gemini text-to-speech.

Usage (from the project root):
    pip install requests faster-whisper
    python scripts/gemini_voice.py remotion/episodes/mariana.json

Does the same job as azure_voice.py, so produce.py can use either:
  1. Reads the whole narration in one Gemini request (and the end skit in a second one, in the mascot's voice).
     Two requests per episode keeps well inside the free tier's daily limit.
  2. Speeds it up without changing the pitch if Gemini read slower than GEMINI_WPM (default 155 words/min).
  3. Finds when every word is spoken with faster-whisper, then cuts the reading into one clip per line.
     If faster-whisper can't run, it falls back to one Gemini request per line and estimates word timings.
  4. Retimes the episode so each scene lasts as long as its line, writes the voice track to
     remotion/public/audio/<episode>.mp3 (about -14 LUFS), saves word timings into the episode JSON
     (for the captions) and builds the music and sound-effects bed.

Needs GEMINI_API_KEY (a Google AI Studio key) in .env or the environment. Optional settings:
  GEMINI_VOICE (default Charon), GEMINI_SKIT_VOICE (default Puck), GEMINI_TTS_MODEL (a model to try first),
  GEMINI_WPM (target speaking speed, default 155), WHISPER_MODEL (default base.en).
The key is sent in a request header, never in the URL, so it can't appear in logs.
"""
import array
import base64
import difflib
import json
import os
import re
import subprocess
import sys
import time
import wave

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import requests

from scripts.env_config import ROOT, load_dotenv
from scripts.episode_timing import LEAD_IN, end_time, fit_timeline, place_skit
from scripts import sound_design

if sys.stdout is not None and sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

SAMPLE_RATE = 24000  # Gemini returns 16-bit mono PCM at 24 kHz
MODELS = ["gemini-2.5-flash-preview-tts", "gemini-2.5-flash-tts", "gemini-2.5-pro-preview-tts"]
STYLE = ("Read this as an engaging science narrator for a fast-paced YouTube Short: warm, clear and curious, "
         "with a hint of awe at the big reveals. Keep a brisk pace, about 160 words per minute. "
         "Pause briefly between paragraphs. Read every word exactly as written.")
SKIT_STYLE = ("Say this as a small, cheeky, friendly robot mascot: bright, quick and playful, a little smug. "
              "Read every word exactly as written.")
PUNCT = "\"'“”‘’()[],.?!:;…—–-"
MAX_TEMPO = 1.35


def _retry_delay(resp: requests.Response, attempt: int) -> float:
    """How long to wait before retrying: the server's own hint if it gives one, else a growing backoff."""
    after = resp.headers.get("Retry-After")
    if after and after.isdigit():
        return float(after)
    m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', resp.text)
    if m:
        return float(m.group(1)) + 1
    return min(60.0, 10.0 * 2 ** attempt)


def tts(text: str, voice: str, style: str) -> array.array:
    """One Gemini request. Returns 16-bit mono samples at 24 kHz."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Add GEMINI_API_KEY to .env (or the GitHub secrets) first.")
    first = os.environ.get("GEMINI_TTS_MODEL", "").strip()
    models = ([first] if first else []) + [m for m in MODELS if m != first]
    problems = []
    for model in models:
        for attempt in range(6):
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                    json={"contents": [{"parts": [{"text": f"{style}\n\n{text}"}]}],
                          "generationConfig": {"responseModalities": ["AUDIO"],
                                               "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                    timeout=300)
            except requests.RequestException as e:
                problems.append(f"{model}: {e}")
                time.sleep(10)
                continue
            if r.status_code == 200:
                try:
                    part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                except (KeyError, IndexError, ValueError):
                    problems.append(f"{model}: reply had no audio")
                    break
                samples = array.array("h")
                samples.frombytes(base64.b64decode(part["data"]))
                return samples
            if r.status_code in (429, 500, 502, 503, 504):
                wait = _retry_delay(r, attempt)
                print(f"   Gemini {model} busy ({r.status_code}); retrying in {wait:.0f}s", flush=True)
                time.sleep(wait)
                continue
            problems.append(f"{model}: {r.status_code} {' '.join(r.text.split())[:200]}")
            break  # this model refused outright (not found, bad request...): try the next one
        else:
            problems.append(f"{model}: still busy after 6 tries")
    raise SystemExit("Gemini text-to-speech failed. " + " | ".join(problems))


def _write_wav(path: str, samples: array.array) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(samples.tobytes())


def speed_up(samples: array.array, factor: float) -> array.array:
    """Plays the audio `factor` times faster without changing the pitch (ffmpeg atempo)."""
    if factor <= 1.001:
        return samples
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0",
         "-af", f"atempo={factor:.4f}", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "pipe:1"],
        input=samples.tobytes(), capture_output=True, check=True)
    out = array.array("h")
    out.frombytes(r.stdout[: len(r.stdout) // 2 * 2])
    return out


def voiced_span(samples: array.array, threshold: int = 600) -> tuple[int, int]:
    """First and last sample of speech (10 ms windows louder than the threshold)."""
    win = SAMPLE_RATE // 100
    loud = [i for i in range(0, len(samples), win) if max((abs(s) for s in samples[i:i + win]), default=0) > threshold]
    if not loud:
        return 0, len(samples)
    return loud[0], min(len(samples), loud[-1] + win)


def tokens(text: str) -> list[dict]:
    """The words of a line, with the character offset and length the captions highlight (punctuation left off)."""
    out = []
    for m in re.finditer(r"\S+", text):
        word = m.group(0)
        lead = len(word) - len(word.lstrip(PUNCT))
        core = word.strip(PUNCT)
        if core:
            parts = [_norm(p) for p in re.split(r"[-–—]", core) if _norm(p)] or [_norm(core)]
            out.append({"char": m.start() + lead, "len": len(core), "norm": _norm(core), "parts": parts})
    return out


def _norm(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


_WHISPER = None


def whisper_words(samples: array.array, prompt: str) -> list[tuple[str, float, float]]:
    """Every word faster-whisper hears, with start and end in seconds. Raises if faster-whisper can't run."""
    global _WHISPER
    from faster_whisper import WhisperModel  # imported here so the fallback works without it
    if _WHISPER is None:
        _WHISPER = WhisperModel(os.environ.get("WHISPER_MODEL", "base.en"), device="cpu", compute_type="int8")
    # Hand faster-whisper 16 kHz float samples directly, so it doesn't need to decode a file itself.
    import numpy as np
    pcm16k = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0",
         "-f", "f32le", "-ar", "16000", "-ac", "1", "pipe:1"],
        input=samples.tobytes(), capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm16k[: len(pcm16k) // 4 * 4], dtype=np.float32)
    segments, _ = _WHISPER.transcribe(audio, language="en", word_timestamps=True, beam_size=5,
                                      initial_prompt=prompt[:800], vad_filter=False,
                                      condition_on_previous_text=False)
    heard = []
    for seg in segments:
        for w in seg.words or []:
            for part in w.word.replace("-", " ").split():  # "fifty-five" may come back as one word
                n = _norm(part)
                if n:
                    heard.append((n, float(w.start), float(w.end)))
    return heard


def align(toks: list[dict], heard: list[tuple[str, float, float]], duration: float) -> list[bool]:
    """Gives every script word a start and end: matched to what was heard, else spread between its neighbours.
    Returns which words were matched."""
    # Hyphenated script words ("fifty-five") count as several heard words; match on their parts.
    flat, owner = [], []
    for i, t in enumerate(toks):
        for p in t["parts"]:
            flat.append(p)
            owner.append(i)
    times = [None] * len(toks)
    sm = difflib.SequenceMatcher(None, flat, [h[0] for h in heard], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            i = owner[a + k]
            s, e = heard[b + k][1], heard[b + k][2]
            times[i] = (s, e) if times[i] is None else (min(times[i][0], s), max(times[i][1], e))
    matched = [t is not None for t in times]
    fill(toks, times, duration)
    return matched


def fill(toks: list[dict], times: list, duration: float) -> None:
    """Writes start/end into toks; words without a time share the gap around them by length."""
    i = 0
    while i < len(toks):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(toks) and times[j] is None:
            j += 1
        gap_start = times[i - 1][1] if i > 0 else 0.0
        gap_end = times[j][0] if j < len(toks) else duration
        if gap_end <= gap_start:
            gap_end = gap_start + 0.08 * (j - i)
        weights = [toks[k]["len"] + 1 for k in range(i, j)]
        total, t = sum(weights), gap_start
        for k, w in zip(range(i, j), weights):
            d = (gap_end - gap_start) * w / total
            times[k] = (t, t + d)
            t += d
        i = j
    last_end = 0.0
    for t, (s, e) in zip(toks, times):
        s = max(s, last_end)
        e = max(e, s + 0.05)
        t["start"], t["end"] = round(s, 3), round(e, 3)
        last_end = e


def snap_onsets(samples: array.array, toks: list[dict], threshold: int = 600) -> None:
    """faster-whisper often starts a word too early, in the pause before it (or the tail of the word before).
    If the word's span holds a pause, move its start to where sound begins after that pause."""
    win = SAMPLE_RATE // 100

    def loud(i: int) -> bool:
        return max((abs(x) for x in samples[i:i + win]), default=0) > threshold

    for t in toks:
        a, b = int(t["start"] * SAMPLE_RATE), int(t["end"] * SAMPLE_RATE)
        quiet = 0
        for i in range(a, max(a, b - 5 * win), win):
            if not loud(i):
                quiet += 1
            elif quiet >= 3 or (quiet and i - a <= 3 * win):  # sound after a real pause (30 ms+)
                t["start"] = round(i / SAMPLE_RATE, 3)
                break


def cut_lines(samples: array.array, lines: list[list[dict]]) -> list[tuple[array.array, list[dict]]]:
    """Splits one long reading into a clip per line, with each line's word timings relative to its clip."""
    total = len(samples) / SAMPLE_RATE
    starts = [ln[0]["start"] for ln in lines]
    ends = [ln[-1]["end"] for ln in lines]
    clips = []
    for i, ln in enumerate(lines):
        lo = max(0.0, starts[i] - 0.06)
        if i > 0:
            lo = max(lo, (ends[i - 1] + starts[i]) / 2)
        hi = min(total, ends[i] + 0.15)
        if i + 1 < len(lines):
            hi = min(hi, (ends[i] + starts[i + 1]) / 2)
        clip = samples[int(lo * SAMPLE_RATE):int(hi * SAMPLE_RATE)]
        words = [{"start": round(w["start"] - lo, 3), "end": round(w["end"] - lo, 3), "char": w["char"], "len": w["len"]}
                 for w in ln]
        clips.append((clip, words))
    return clips


def tempo_for(samples: array.array, n_words: int) -> float:
    lo, hi = voiced_span(samples)
    seconds = max(0.5, (hi - lo) / SAMPLE_RATE)
    wpm = n_words / seconds * 60
    target = float(os.environ.get("GEMINI_WPM", "155"))
    factor = min(MAX_TEMPO, max(1.0, target / wpm))
    print(f"   read at {wpm:.0f} words/min; playing {factor:.2f}x to reach about {wpm * factor:.0f}")
    return factor


def trimmed(samples: array.array) -> array.array:
    lo, hi = voiced_span(samples)
    pad = int(0.04 * SAMPLE_RATE)
    return samples[max(0, lo - pad):min(len(samples), hi + pad)]


def voice_whole(texts: list[str], voice: str, style: str) -> list[tuple[array.array, list[dict]]]:
    """Reads all lines in one request, then cuts it per line using faster-whisper's word times."""
    raw = tts("\n\n".join(texts), voice, style)
    toks = [tokens(t) for t in texts]
    n_words = sum(len(t) for t in toks)
    samples = speed_up(raw, tempo_for(raw, n_words))
    flat = [w for t in toks for w in t]
    heard = whisper_words(samples, " ".join(texts))
    matched = align(flat, heard, len(samples) / SAMPLE_RATE)
    # Trust the cut only if most words were recognised, and some in every line; else read line by line.
    if sum(matched) < 0.7 * len(flat):
        raise RuntimeError(f"faster-whisper matched only {sum(matched)} of {len(flat)} words")
    k = 0
    for i, t in enumerate(toks):
        if not any(matched[k:k + len(t)]):
            raise RuntimeError(f"faster-whisper found none of line {i + 1}")
        k += len(t)
    snap_onsets(samples, flat)
    return cut_lines(samples, toks)


def voice_each(texts: list[str], voice: str, style: str) -> list[tuple[array.array, list[dict]]]:
    """Fallback without faster-whisper: one request per line, word timings estimated across the voiced part."""
    raws = []
    for t in texts:
        raws.append(trimmed(tts(t, voice, style)))
    joined = array.array("h")
    for r in raws:
        joined.extend(r)
    factor = tempo_for(joined, sum(len(tokens(t)) for t in texts))
    out = []
    for t, r in zip(texts, raws):
        clip = speed_up(r, factor)
        toks = tokens(t)
        lo, hi = voiced_span(clip)
        fill(toks, [None] * len(toks), (hi - lo) / SAMPLE_RATE)
        out.append((clip, [{"start": round(w["start"] + lo / SAMPLE_RATE, 3), "end": round(w["end"] + lo / SAMPLE_RATE, 3),
                            "char": w["char"], "len": w["len"]} for w in toks]))
    return out


def voice(texts: list[str], voice_name: str, style: str) -> list[tuple[array.array, list[dict]]]:
    try:
        return voice_whole(texts, voice_name, style)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 - faster-whisper missing or confused: still produce a voiceover
        print(f"   word alignment unavailable ({e}); reading line by line with estimated word timings")
        return voice_each(texts, voice_name, style)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/gemini_voice.py remotion/episodes/<episode>.json")
    episode_path = os.path.abspath(sys.argv[1])
    name = os.path.splitext(os.path.basename(episode_path))[0]
    load_dotenv()

    with open(episode_path, "r", encoding="utf-8") as f:
        ep = json.load(f)

    narrator = os.environ.get("GEMINI_VOICE", "Charon")
    print(f"Gemini voice {narrator}")
    spoken = voice([n["text"] for n in ep["narration"]], narrator, STYLE)
    for i, (line, (clip, _)) in enumerate(zip(ep["narration"], spoken)):
        print(f"[{i + 1}/{len(spoken)}] {len(clip) / SAMPLE_RATE:4.2f}s  {line['heading']}")

    skit = None
    if ep.get("skit"):
        skit_voice = os.environ.get("GEMINI_SKIT_VOICE", "Puck")
        skit = voice([ep["skit"]["text"]], skit_voice, SKIT_STYLE)[0]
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
