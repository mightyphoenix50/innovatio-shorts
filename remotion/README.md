# The Descent: Remotion template

Renders a vertical 1080×1920 Short of a journey down a depth scale, with a live depth/pressure/temperature HUD, a zone gauge, creatures placed by depth and timed narration captions. Episode 1 is the Mariana Trench (60 s).

Every frame is computed from its frame number and a seed, so the same episode always renders the same video.

## Setup (once)

```powershell
cd remotion
npm install
```

## Preview and edit

```powershell
npm run dev
```

Opens Remotion Studio. You can change the props in the right-hand panel and see the result live.

## Voiceover (Azure AI Speech)

From the project root (`YT Shorts`), once:

```powershell
pip install azure-cognitiveservices-speech requests
```

Then for each episode:

```powershell
python scripts\gemini_voice.py remotion\episodes\mariana.json
```

(`scripts\azure_voice.py` and `scripts\elevenlabs_voice.py` do the same with Azure and ElevenLabs; `produce.py` picks the engine from `VOICE_ENGINE`.)

This does four things:

- Speaks every line at a natural pace and retimes the episode so each scene lasts as long as its line plus a short beat. The animation stretches or shrinks to match, so there are no long gaps. Running it again gives the same timing.
- Writes the voice to `remotion\public\audio\mariana.mp3` and the word timings into the episode file, so captions highlight each word as it's spoken.
- Builds an original music and sound-effects bed, `mariana_bed.mp3`, with `scripts\sound_design.py`: an ambient pad and drone that darken with depth, water texture, a sonar ping at each new zone, hull creaks in the deep, a thud on landing and a whoosh into the plates scene. It's all synthesised, so there's nothing to license.
- The template lowers the music under the voice automatically.

With Gemini, change the narrator with `GEMINI_VOICE=` (default Charon), the mascot with `GEMINI_SKIT_VOICE=` (default Puck) and the target speed with `GEMINI_WPM=` (default 155) in `.env`; word timings come from faster-whisper. With Azure, use `AZURE_VOICE=` and `AZURE_RATE=` (percent, default 5). With ElevenLabs, set `ELEVENLABS_API_KEY=`, and optionally `ELEVENLABS_VOICE_ID=` (default Brian), `ELEVENLABS_SKIT_VOICE_ID=` (default Jessica), `ELEVENLABS_MODEL=` (default `eleven_multilingual_v2`; `eleven_flash_v2_5` uses half the credits) and `ELEVENLABS_SPEED=` (0.7–1.2, default 1.05); word timings come from ElevenLabs itself. The free plan has no commercial licence, so don't use it on a monetized channel. To rebuild only the sound bed: `python scripts\sound_design.py remotion\episodes\mariana.json`.

## Render

```powershell
npx remotion render Descent ..\output\drafts\mariana-descent.mp4 --props=episodes\mariana.json
```

To make a new episode, copy `episodes/mariana.json`, change it, and pass the new file with `--props`. The orchestrator can write these JSON files directly.

## Episode fields

| Field | What it does |
| --- | --- |
| `keyframes` | `[seconds, depth]` pairs. The sub eases between them. The video ends at the last keyframe or narration line. |
| `narration` | Caption lines with `from`/`to` seconds. This text is also the voiceover script. |
| `zones` | Named depth bands, shown on the gauge and under the depth readout. |
| `colours`, `temperature` | Water colour and temperature by depth. |
| `creatures` | `{depth, x, kind}`. `x` is 0–1 across the screen. Kinds: fish, turtle, jelly, lantern, squid, whale, angler, gulper, dumbo, cuc, snail, amph, xeno. |
| `comparison` | Optional marker on the gauge, such as Everest's height. |
| `platesAt` | Second when the plate-tectonics cross-section appears. Leave out to skip it. |
| `voiceover` | Optional audio file in `public/`, for example `audio/mariana.mp3`. |
| `music` | Optional music and sound-effects bed in `public/`, lowered automatically under the voice. |
| `seed` | Changes the marine-snow pattern. |

## Files

- `src/descent/draw.ts`: canvas drawing (water, light, particles, seabed, creatures, sub, plates)
- `src/descent/Descent.tsx`: HUD, gauge, captions and audio
- `src/descent/types.ts`: the episode schema
- `src/descent/episodes/mariana.ts`: episode 1 with its fact sources
- `public/fonts/`: Barlow Condensed (SIL Open Font License), bundled so renders work offline

# Orbit: 3D world template

A world seen from space, in 3D (three.js via `@remotion/three`), with the same 2D stat card, caption pill and source tag as Fall. The globe turns to each narration line's `stops` entry and pins it; `keyframes` are `[seconds, zoom]` from 0 (far) to 1 (close). Earth is drawn from the real Natural Earth coastlines (`world-atlas`, public domain); mars, moon, mercury, venus, gas, ice and lava are drawn in code from the seed. A stop with `ballKm` stands a ball of that size on the place, to scale. Example: `episodes/earth-water.json`.

```powershell
npx remotion render Orbit ..\output\drafts\earth-water.mp4 --props=episodes\earth-water.json --gl=angle
```

`--gl=angle` uses your graphics card. GitHub runners have none, so `scripts/produce.py` renders Orbit with `--gl=swangle` (software WebGL) unless `REMOTION_GL` is set. Rules for 3D code here: drive every motion from `useCurrentFrame()`, never `useFrame()`.

- `src/orbit/types.ts`: the episode schema
- `src/orbit/Orbit.tsx`: the 3D world, pins, cards, captions and audio
- `src/orbit/view.ts`: zoom, rotation and the projection that keeps 2D pins on the 3D surface
- `src/orbit/textures.ts`: the surface maps for each kind of world

# Story: "what if you…" template

A second-person story in 2D SVG (no WebGL, so it renders fast): the channel's own hero, a round indigo-headed kid in a teal hoodie, acts out each narration line in a painted place. Each `scenes` entry sets the place, the hero's pose and mood, a prop and how it moves, background extras, an effect (slow motion, speed lines, power glow, ultraviolet vision), the camera move, and optional devices: an arrowed callout label, a flip scoreboard, or a cause → effect chain. Poses blend from one scene to the next; a change of place cross-fades. Example: `episodes/see-ultraviolet.json`. Files: `src/story/Story.tsx` (layout, effects, devices), `Hero.tsx` (the character rig), `Places.tsx`, `Props.tsx`, `types.ts`.
