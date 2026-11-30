# Innovatio Shorts: handoff for a new coding agent

Everything an agent (e.g. Google Antigravity) needs to work on this project safely. Written 2026-11-20, updated 2026-11-30.

> **This repo is public.** Never put a key, token, password, chat ID or `.env` content in any file, commit,
> issue or log. Secrets live only in GitHub Actions secrets (and, for local runs, a git-ignored `.env`).

## 1. What it is

The fully automated pipeline behind the **Innovatio** YouTube channel (science / space / tech Shorts, "what if
you…" journey style). Each day: research → episode JSON → voice → sound → Remotion render → QC → YouTube upload,
scheduled automatically (no approval step). Nothing runs on a personal computer; it all runs on GitHub Actions plus one
Claude scheduled task.

- **Repo:** `https://github.com/mightyphoenix50/innovatio-shorts` (public, default branch `main`)
- **Owner GitHub account:** `mightyphoenix50`
- **Stack:** Python 3.11 (pipeline), Node 22 + Remotion 4.0.539 + React 19 + three.js (rendering), ffmpeg.

## 2. The daily flow

| # | When / trigger | What runs | Output |
|---|---|---|---|
| 1 | **19:36 SAST daily** (Claude scheduled task "Innovatio daily episode", cron `CRON_TZ=Africa/Johannesburg 36 19 * * *`) | A Claude session follows `content/DAILY_EPISODE_GUIDE.md`: takes the first `"status": "next"` topic in `content/topics.json`, researches it, writes `remotion/episodes/queue/<slug>.json`, validates with `scripts/validate_episode.py`, marks topic `queued` | One commit `Queue episode: <title>` pushed straight to `main` |
| 2 | Push touching `remotion/episodes/queue/*.json` | Workflow **Produce episodes** (`.github/workflows/produce.yml`) → `scripts/produce_queue.py` → `scripts/produce.py` per episode | MP4 on the GitHub release `drafts`; voice/timings/state committed back as `Produce: update drafts and episode files [skip ci]`; uploaded to YouTube by `scripts/auto_publish.py` (title A, private, public at the next free daily slot); one-way Telegram notice |

The Telegram approval step (workflow *Telegram approvals*, `telegram_daemon.py`, `telegram_desk.py`) was removed on 29 Nov 2026; the bot now only sends notices.

### produce.py steps (`python scripts/produce.py remotion/episodes/<slug>.json [flags]`)
1. **Voice:** `VOICE_ENGINE=gemini` (set in `produce.yml`) → `scripts/gemini_voice.py`: Gemini TTS, narrator `Charon`, skit voice `Puck`, sped up to ~155 wpm, word timings from faster-whisper (`WHISPER_MODEL`, default `base.en`). `VOICE_ENGINE=azure` falls back to `scripts/azure_voice.py` (Azure Speech, `en-US-AndrewNeural`, skit `en-US-AnaNeural`). Either writes `remotion/public/audio/<slug>.mp3` (−14 LUFS), writes per-word timings `{start,end,char,len}` into the episode JSON (captions depend on them), and refits the timeline to the voice (`scripts/episode_timing.py`). Re-run with `--revoice`.
2. **Photos:** `scripts/fetch_images.py` pulls the real photo for each line's `show` field from Wikimedia Commons (reuse-licensed only, credited in the description). No key needed.
3. **SFX:** real recordings from Freesound (`scripts/freesound_sfx.py`, `source_sfx.py`, Openverse fallback), best take picked by **earshot** (optional; falls back to code-made effects). Re-pick with `--resource`. Picks are saved in `audio/`.
4. **Bed:** lobby music + effects (`scripts/sound_design.py`; `SOUND_STYLE=lobby|ambient`).
5. **Render:** Remotion → `output/drafts/<slug>.mp4` (1080×1920, 30 fps).
6. **QC:** size, length, loudness, true peak, frozen frames, sources present. `--publish-anyway` overrides.
7. **Publish**: upload to YouTube, scheduled for the next free slot (skip with `--no-publish`; `--publish-anyway` ignores QC problems; `--publish-now` makes it public immediately).

### Templates (Remotion compositions in `remotion/src/`)
`Descent` (ocean dive), `Fall` (down through layers / up through sky), `Scale` (3D size ladder), `Orbit`
(3D world tour), `Story` (2D "what if you…" hero), shared captions/edit in `remotion/src/shared/`.
The owner prefers the 3D look (Scale, Orbit). Allowed fields per template are listed in the episode guide and
enforced by `scripts/validate_episode.py` (which mirrors `remotion/src/*/types.ts`, so keep them in sync).

## 3. Repo layout

| Path | What |
|---|---|
| `scripts/` | Pipeline steps (see above), plus `youtube_publisher.py`, `auto_publish.py`, `notify.py`, `gemini_voice.py`, `pipeline_state.py`, `merge_state.py`, `auth_youtube.py`, `env_config.py`, `voice_ab.py` |
| `remotion/` | Templates (`src/`), episodes (`episodes/*.json`, `episodes/queue/`, `queue/failed/`), generated audio in `public/audio/` |
| `content/` | `topics.json` (backlog) and `DAILY_EPISODE_GUIDE.md` (how episodes are written) |
| `state/` | `pending_drafts.json`, `telegram_offset.json`. Written by both workflows, merged by `scripts/merge_state.py` (custom git merge driver) |
| `audio/` | Chosen SFX per episode + manifests (CC0 / CC BY, credited in descriptions) |
| `config/settings.json` | Non-secret settings: publish slots (`16:00` UTC), display offset +2, YouTube category 28, privacy |
| `tools/` | `github_secrets.py` (copies `.env` → GitHub secrets), old Windows PC scripts (`install_daemon.ps1` etc., no longer used) |
| `.claude/skills/` | `earshot`, `real-sound` skills used by Claude sessions |

## 4. Keys, secrets, auth and logins (names and where they live; no values here)

### Where the values are
1. **Production:** GitHub → repo `mightyphoenix50/innovatio-shorts` → **Settings → Secrets and variables → Actions**.
   GitHub never shows a secret's value again after it is saved; you can only overwrite it. So to *read* a value you
   go to the provider console below (or the owner's local `.env`), not to GitHub.
2. **Local runs:** copy `.env.example` to `.env` (git-ignored) and fill the same names. The owner's original `.env`
   (from the old Windows PC setup) is the only file copy of the values, if it still exists.
3. **YouTube login file (local only):** `config/youtube_token.pickle` and `config/client_secret.json`, both git-ignored.

### Secrets
| Name | Used by | Where to get / rotate it |
|---|---|---|
| `GEMINI_API_KEY` | produce (**the narrator voice**), voice-ab | Google AI Studio (aistudio.google.com → API keys), signed in as the owner. Billing must be linked for paid-tier use; owner has Google AI Pro (monthly Cloud credits via Google Developer Program) |
| `AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION` | produce (only if `VOICE_ENGINE=azure`), voice-ab | Azure portal → the Speech resource → *Keys and Endpoint*. Region blank → `azure_voice.py` probes; `github_secrets.py` defaults it to `southafricanorth` |
| `AZURE_HD_SPEECH_KEY` / `AZURE_HD_SPEECH_REGION` | voice-ab only (optional) | A second Speech resource in a region with Dragon HD voices |
| `TELEGRAM_BOT_TOKEN` | produce (notices), voice-ab | Telegram → @BotFather → the bot → *API Token* (revoke/regenerate there) |
| `TELEGRAM_CHAT_ID` | produce, voice-ab | The owner's chat with the bot (send the bot a message, then `getUpdates` shows `chat.id`) |
| `FREESOUND_API_KEY` | produce | freesound.org → *API credentials* (freesound.org/apiv2/apply), owner's Freesound account |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | produce (YouTube upload) | Google Cloud console → the project with **YouTube Data API v3** enabled → *APIs & Services → Credentials* → the OAuth client (type *Desktop app*). The JSON download is `config/client_secret.json` |
| `YOUTUBE_REFRESH_TOKEN` | produce | The channel's login, scope `youtube.upload`. Regenerate: locally run `python scripts/auth_youtube.py` (browser sign-in **with the Google account that owns the Innovatio channel**; writes `config/youtube_token.pickle`), then `python tools/github_secrets.py` extracts the refresh token and sets the GitHub secrets via `gh`. If the OAuth consent screen is in *Testing* mode, refresh tokens expire after 7 days; keep it *In production* |
| `GH_TOKEN` | both workflows | Automatic `github.token`, not a stored secret |

Optional, non-secret settings (env / `.env`): `VOICE_ENGINE`, `GEMINI_VOICE`, `GEMINI_SKIT_VOICE`, `GEMINI_TTS_MODEL`,
`GEMINI_WPM`, `WHISPER_MODEL`, `AZURE_VOICE`, `AZURE_RATE`, `AZURE_SKIT_VOICE`, `SOUND_STYLE`, `OPENVERSE_TOKEN`,
`GOOGLE_PROJECT_ID`, `EARSHOT_PYTHON`, `REMOTION_GL`, `REMOTION_BROWSER_EXECUTABLE`.

### Logins / accounts involved
| Account | What it controls |
|---|---|
| GitHub `mightyphoenix50` | The repo, Actions secrets, workflow runs, the `drafts` release |
| Owner's Google account (owns the YouTube channel) | YouTube Studio, the Cloud project + OAuth client, AI Studio (Gemini key) |
| Microsoft Azure (owner) | Speech resource (fallback voice) |
| Telegram (owner) | The notice bot via @BotFather |
| Freesound (owner) | SFX API key |
| claude.ai (owner) | The scheduled task **Innovatio daily episode** that writes each day's episode. It lives on the owner's Claude account, not in the repo; Antigravity can't see or edit it. What it does is in §2 |

Notes:
- `tools/github_secrets.py` syncs only: Azure key/region, Telegram token/chat ID, Freesound, Google client ID/secret, YouTube refresh token. **`GEMINI_API_KEY` and `AZURE_HD_*` must be set by hand** (`gh secret set GEMINI_API_KEY`).
- Never print secrets in workflow logs; `gemini_voice.py` and `voice_ab.py` send keys in headers only, so keep that pattern.
- Git-ignored secret files: `.env`, `*.env`, `*.pickle`, `client_secret.json`, `config/auth_url.txt`.

## 5. Running things

- **Produce one episode:** Actions → *Produce episodes* → Run workflow, `episode` = `remotion/episodes/<slug>.json`, `flags` e.g. `--revoice --resource --no-send`.
- **Voice comparison:** Actions → *Voice A/B test* (sends blind samples to Telegram; changes nothing).
- **Local setup:**
  ```bash
  pip install -r requirements.txt
  ```
  ```bash
  cd remotion && npm ci && npx remotion browser ensure
  ```
  Needs ffmpeg (and `libasound2` for the Azure SDK on Linux). Preview templates with `npm run dev` in `remotion/`. Lint with `npm run lint`.
- **Validate an episode:** `python3 scripts/validate_episode.py remotion/episodes/queue/<slug>.json`.

## 6. Rules to keep the pipeline working

1. **No approval step.** Every Short that passes QC is uploaded and scheduled automatically; an episode is never uploaded twice (the registry in `state/` is checked first).
2. **`main` moves all day** (daily task + bot commits). Always `git pull --rebase` before pushing; never force-push `main`.
3. Don't hand-edit `state/*.json`; the workflows own them (merged by `scripts/merge_state.py`).
4. The daily task only touches `remotion/episodes/queue/<slug>.json` and `content/topics.json`. To change how episodes are written, edit `content/DAILY_EPISODE_GUIDE.md`, not the task.
5. If you add a template field, update `remotion/src/<template>/types.ts`, `scripts/validate_episode.py` and the guide together.
6. Captions need word timings in the episode JSON. Any voice provider swap must still produce `narration[].words` and `skit.words` as `{start, end, char, len}` (seconds; `char`/`len` index into the line text).
7. Pushes with `[skip ci]` don't trigger workflows; pushes to `remotion/episodes/queue/*.json` on `main` do.

## 7. Open work / known issues

- **Gemini voice is live** (`scripts/gemini_voice.py`, `VOICE_ENGINE=gemini` in `produce.yml`). Risk: its `MODELS` list tries `gemini-2.5-flash-preview-tts`, `gemini-2.5-flash-tts`, `gemini-2.5-pro-preview-tts` via `generateContent`. Check these are still served; Google's newer TTS models (`gemini-3.8-flash-tts`, `-lite-tts`) use `POST https://generativelanguage.googleapis.com/v1beta/interactions`. Set `GEMINI_TTS_MODEL` or update `MODELS` if uploads start failing at the voice step. `voice_ab.py` has the same stale model list.
- The Claude scheduled task's prompt still ends with "sends it to Telegram for approval"; that step no longer exists (harmless, the owner can update the prompt on claude.ai).
- `content/DAILY_EPISODE_GUIDE.md` calls the repo "private"; it is public.
- `produce.py` / `produce_queue.py` docstrings still mention the old PC daemon / `install_producer.ps1`; GitHub Actions now does this.
