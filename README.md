# Innovatio Shorts

The automated pipeline behind the Innovatio YouTube channel (science, space, tech): code-animated Shorts, written from sourced research, voiced, scored, rendered and scheduled on YouTube automatically, with no approval step. Nothing runs on a personal computer.

## How a day works

1. **19:36 SAST, Claude scheduled task "Innovatio daily episode":** picks the next topic from `content/topics.json`, researches it, writes `remotion/episodes/queue/<slug>.json` following `content/DAILY_EPISODE_GUIDE.md`, checks it with `scripts/validate_episode.py`, and pushes it here.
2. **GitHub workflow "Produce episodes"** (starts on that push): Gemini voice and word timings → sound effects (Freesound, picked by earshot) → lobby music bed → Remotion render → quality checks → uploaded to YouTube with title A, private, and scheduled to go public at the next free daily slot (16:00 UTC, 18:00 SAST; one Short per day). Telegram gets a one-way notice with the link, or a warning if anything failed; nothing waits for a tap. The video is also kept on the `drafts` release; state and timings are committed back.

If QC finds a problem the Short is not uploaded and Telegram says why. To change the slot, edit `youtube.publish_slots_utc` in `config/settings.json`.

## Doing things by hand

- **Produce one episode now:** Actions → Produce episodes → Run workflow, episode `remotion/episodes/<slug>.json` (flags e.g. `--revoice`, `--resource`, `--no-publish`, `--publish-anyway`).
- **Add or reorder topics:** edit `content/topics.json`.
- **Change how episodes are written:** edit `content/DAILY_EPISODE_GUIDE.md`.

## Layout

| Path | What |
|---|---|
| `remotion/` | The animation templates: `Descent` (ocean dive), `Fall` (down through layers, or up through the sky) and `Orbit` (a 3D world seen from space, with 2D pins and cards) |
| `remotion/episodes/` | One JSON file per episode; `queue/` holds new ones waiting to be produced |
| `scripts/` | Pipeline steps: `produce.py` runs them all; `produce_queue.py` runs it for each queued episode |
| `audio/` | Sound effects picked for each episode (CC0 / CC BY, credited in descriptions) |
| `state/` | Upload registry (which episode is scheduled for which slot), committed by the workflow |
| `content/` | Topic backlog and the episode-writing guide |
| `config/settings.json` | Publish slots, time zone, YouTube category |

## Secrets

Kept in Settings → Secrets and variables → Actions, never in files: `GEMINI_API_KEY` (the narrator voice), `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` (only if `VOICE_ENGINE=azure`), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `FREESOUND_API_KEY`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`. For local runs the same names go in `.env` (see `.env.example`).
