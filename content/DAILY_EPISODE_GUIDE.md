# Daily episode guide

How the daily scheduled task writes one new Innovatio Short. It follows this file every evening, so editing it changes how every future episode is written; the task itself never needs to change.

The project is the private GitHub repo `mightyphoenix50/innovatio-shorts`. Clone it, work in the clone, and push to `main`. Paths below are relative to the repo root.

## What a run does

1. **Pick the topic.** Open `content/topics.json` and take the first entry with `"status": "next"`. Skip it if `remotion/episodes/<slug>.json` or `remotion/episodes/queue/<slug>.json` already exists. If fewer than 3 topics are left, add new ones (see "Finding new topics").
2. **Research.** Look up every number and claim the script will use, on the web, before writing. Open each source page and check it says what the script says. Prefer Wikipedia, NASA, NOAA, USGS, Guinness World Records, university and museum pages, and major science outlets. Don't use content farms, AI-written fact sites or forums.
3. **Write the episode** as JSON, using the matching example file as the pattern (below).
4. **Save it** to `remotion/episodes/queue/<slug>.json` and **check it**: `python3 scripts/validate_episode.py remotion/episodes/queue/<slug>.json` must print ✓, and `python3 scripts/fetch_images.py --check remotion/episodes/queue/<slug>.json` must show ✓ for every image (see "Show the real subject"). Fix every problem they list.
   It must include a `skit` (the checker fails new episodes without one).
5. **Update `content/topics.json`**: set the topic's `status` to `"queued"` and add `"queued_on": "<YYYY-MM-DD>"`.
6. **Commit and push** both files to `main` in one commit, `Queue episode: <title>` (pull with rebase first if the push is rejected). The push starts the "Produce episodes" GitHub workflow, which voices, renders and checks the episode and schedules it on YouTube automatically (no approval step).
7. **Report** in one short message: the title, the twist, and the sources.

Change only `remotion/episodes/queue/<slug>.json` and `content/topics.json`. Don't edit code, workflows or settings, don't run `produce.py` or any workflow, don't delete anything, and don't push anything else.

## The six formats

| Format | Use for | Example to copy |
|---|---|---|
| `Descent` (no `template` field) | Sinking through water: the ocean, a lake, a whale's dive. Depth zones, sea creatures, water temperature, pressure. | `remotion/episodes/mariana.json` |
| `Fall` + `"direction": "down"` | Falling or digging through solid layers: a planet, a moon, ice, rock. Ends on a tunnel diagram. | `remotion/episodes/earth-fall.json` |
| `Fall` + `"direction": "up"` | Rising through the sky: altitude, air thinning, things that fly. Ends by zooming out to the planet. | `remotion/episodes/float-up.json` |
| `Scale` | **Size ladders in 3D**: real objects side by side at true relative size, the camera pulling back from each to the next bigger one (moons, planets, stars). The "Powers of Ten" format behind some of the biggest science Shorts. | `remotion/episodes/biggest-star.json` |
| `Orbit` | A tour around a whole world seen from space, in 3D: places on its surface, how big things are, what covers it. Earth uses the real map; other worlds are drawn in their style. | `remotion/episodes/earth-water.json` |
| `Story` | **"What if *you* could…" stories in 2D**: the channel's hero (a round-headed kid in a teal hoodie) lives the premise scene by scene: a superpower, a body that works differently, a world with one rule changed. Everyday life first, then it escalates, a twist, a payoff. Best for biology, the senses, the body and physics "what ifs" that have no journey through layers. | `remotion/episodes/see-ultraviolet.json` |

Copy the example's structure field for field, then change the content. Don't invent new fields.

**Prefer the 3D look.** The owner likes the 3D toon animation style of Orbit and Scale (flat toon shading, glowing atmospheres, the purple starfield) far more than the flat 2D templates. Prefer Scale and Orbit whenever the topic fits; use Descent and Fall only for journeys down or up, and Story for "what if you…" premises about people, the body and the senses. Don't repeat the same template two days running.

What each format can draw (anything else is rejected by the checker):

- **Descent creatures:** fish, turtle, jelly, lantern, squid, whale, angler, gulper, dumbo, cuc (sea cucumber), snail (snailfish), amph (amphipod), xeno (xenophyophore). `x` is 0–1 across the screen.
- **Fall landmarks:** `mine` (tunnel with miners), `borehole` (drill pipe ending at the depth), `boundary` (dashed line with a label: use for any layer edge or named level), `center` (glowing point), `mountain` (peak reaching that altitude), `plane` (airliner crossing), `balloon` (high-altitude balloon), `station` (space station). Labels ≤ 30 characters, e.g. `"Deepest mine · 4 km"`.
- **Fall textures going down:** soil, strata, granite, mantle (slow swirls), liquid (waves), crystal (facets; also works as ice).
- **Fall textures going up:** cloud, ozone, haze, aurora, stars.
- **Scale objects (`objects`):** 3–7 objects, each bigger than the last, each on its own narration line (the first on line 0), `{line, name, value, caption, kind, radiusKm, colours?, glow?, rings?}`. `kind` is any Orbit world kind or `star`. `radiusKm` is the real radius (it sets the true relative size, so get it from the source). `value` ≤ 14 characters is the big readout (`"12,756 km"`, `"764× Sun"`), `caption` ≤ 20 (`"WIDE"`). Stars glow in their `colours` (three, light to dark: yellow `#FFF1B8 #FFC94D #FF8A2E`, red giant `#FFB38A #F2603A #B8321E`, blue `#E8F4FF #9CC8FF #4F7FE0`); give Earth `"glow": "#7EC8F0"`. The camera flies to each object as its line starts; lines without a new object hold on the last one (good for the twist). A whoosh plays on each move automatically; no `sfx` needed. Don't repeat the object's number as a stat beat (the card already shows it): use beats for how many fit inside, comparisons and stamps.
- **Orbit worlds (`body.kind`):** earth (real continents and oceans, with clouds), mars, moon, mercury, venus, gas (a banded giant; set `colours` to three bands light to dark, and `rings: true` for Saturn), ice (cracked ice like Europa), lava (glowing cracks like Io). Optional `moon: true` (a small moon orbiting behind), `glow` (atmosphere colour, `#RRGGBB`; leave out for airless worlds), `tilt` (degrees) and `radiusKm` (the real radius; needed for `ballKm`).
- **Orbit stops:** one place per narration line that needs one, `{line, lat, lon, label, value, caption}`. The globe turns to bring the place to the front while its line plays and drops a pin on it. `label` ≤ 24 characters (next to the pin), `value` ≤ 9 (the big number on the stat card, e.g. `"10.9 km"`), `caption` ≤ 22 (above the number, e.g. `"Deepest point"`). Use real coordinates for Earth places; on other worlds use the feature's real lat/lon even though the surface is stylised. `ballKm` (optional) stands a ball of that diameter on the place, to scale with the world: use it for "if you gathered all of X into one ball" moments. 3+ stops; at most one per line.
- **Story scenes (`scenes`):** one per narration line (nearly every line gets its own; the first on line 0), `{line, place, pose, mood, x?, prop?, others?, othersPose?, effect?, camera?, label?, score?, chain?}`. The hero acts each line out:
  - `place`: city (dusk skyline), room (window, shelf), street (night, traffic light), stadium (night floodlights, crowd), lab (benches, glowing flasks), night (stars, moon), meadow (sunny hills, flowers). Use at least 3 places; changing place plays a whoosh automatically.
  - `pose`: idle, catch (one arm up), point, cheer (both arms up, bouncing), shrug, think (hand on chin), run, slump. `mood`: neutral, happy, smug, shocked, determined, sad. `x`: where the hero stands, 0–1 (default 0.5).
  - `prop` `{kind, motion}`: kind is ball, phone, cup, clock, car, bulb, trophy, book, flower, bee, eye, brain, rocket or coin; motion is hold (in the hand), fall (drops from the top into the hand), fly (crosses the screen) or float (hovers beside the hero).
  - `others`: 0–5 people in the background, `othersPose` idle, cheer or point.
  - `effect`: slowmo (blue tint, ripples, frozen dust, the prop crawls: "the world in slow motion"), speed (speed lines), glow (golden power aura), uv (violet "bee vision", flowers show their nectar guides), or none. `camera`: push, pull, pan or still.
  - `label` `{text, on}`: an arrowed callout on the head, hand or prop, ≤ 14 characters, e.g. `{"text": "LENS", "on": "prop"}`.
  - `score`: a flip scoreboard, two values ≤ 4 characters, e.g. `["21", "0"]`. `chain`: a cause → effect chain that lights up step by step, 2–4 steps ≤ 10 characters, e.g. `["LIGHT", "LENS", "RETINA"]` (great for "here's how it works"). A line with a score or chain gets no beats (same spot on screen); it counts as a line with beats.
  - Write Story scripts as a mini story in second person: the impossible premise, how it works (a chain), everyday life, escalation, the twist, the payoff. Keep every claim real and sourced, as always; the story is the frame, the facts are the content.
  - `hero.hoodie` (optional) recolours the hoodie, `#RRGGBB`; keep the default teal unless the episode has a reason.
- **Sound effects (`sfx`):** dive_splash, sonar_ping, hull_creak, seabed_thud, whoosh, fall_wind, rock_rumble, lava_bubble, plane_flyby, station_beep. `at` is seconds, `"fallAt"`, `"diagramAt"`, `"skit"`, or `"depth:<metres>"` (the moment that depth is reached). Use 3–7 effects; always a `whoosh` at `diagramAt` when there is a diagram. Descent episodes can leave `sfx` out (they get pings, creaks and a landing thud automatically). Orbit episodes must list them in seconds: a `whoosh` (`"align": "peak"`) on big turns or zooms, `station_beep` at the start, `sonar_ping` for anything deep.

If a great topic needs something not on these lists, don't force it: set its status to `"needs_visuals"` with a note saying what it needs, and take the next topic.

## Writing the script

The channel voice follows the reference video the owner liked (Awaken, "Can 2 People Really Restart Humanity?"): second person, escalating, curious, a little playful, always sourced.

- **Hook (line 1):** see "The hook" below. It's the most important line in the video.
- **8–9 lines, 110–170 words in all.** Each line under 28 words, with one fact per line, and each one more extreme than the last.
- **Headings** are short labels for the caption card: "4 km down", "The mantle", "The twist", ≤ 28 characters.
- **One twist** about two-thirds through: a counter-intuitive fact that reframes the journey (it's 1,000 °C up there but you'd freeze; the whole fall takes only 38 minutes).
- **Close** with a zoom-out or payoff, then a question viewers can answer in the comments. Bit's skit follows it (see "The end skit").
- Numbers as words where they're spoken ("Four kilometres", "minus 56 degrees") so the voice reads them naturally.
- **Write for the ear.** Read every line aloud in your head. Use contractions (you're, it's, can't), mix very short sentences with longer ones ("And it's deep." then a long one), and put the surprising word last, after a comma or a question mark, so the voice pauses before it ("The twist? A bacterium is eating the ship."). No parentheses, slashes or lists in narration.
- No gore or shock about death: people pass out or need suits; keep it factual and light.
- Every line with a fact gets a short `source` tag, e.g. `"Kola Superdeep Borehole"`, `"NASA Space Place"`. Every fact also appears in `sources` with the exact page URL and the claim it supports.

## The hook (every episode)

The first two seconds decide whether anyone watches. Every episode opens with three things:

1. **A cold open.** The picture flashes forward to the episode's most extreme moment (`previewLine`, usually the climax or the twist) with a big red stamp (`flash`), then whip-cuts back to the start. The viewer sees the payoff first and stays to see how you get there.
2. **The hook line** (narration line 1), spoken over the cold open and the banner. ≤ 16 words, says "you", creates a curiosity gap. Strong patterns:
   - **Challenge:** "You think Earth is a water planet? Wait till you see it in one ball."
   - **Impossible situation:** "Someone dug a hole straight through the Earth. And you just tripped into it."
   - **Countdown or stakes:** "You have thirty-eight minutes before you come out the other side of the planet."
   - **Shock number:** "Three thousand eight hundred metres down, something is eating the Titanic."
   - Never open with "Did you know", "In this video", "Today we" or a greeting.
3. **The banner:** the question the whole video answers, ≤ 8 words, ending in ? or !, shown big while the hook line plays. The last word is highlighted in gold, so end on the key word: "How much water does Earth REALLY have?"

```json
"hook": {"banner": "How much water does Earth really have?", "flash": "1,400 km WIDE", "previewLine": 7}
```

`flash` ≤ 18 characters: the most striking number or phrase from the preview moment. `previewLine` is a narration index (2 or later). Leave `coldOpen` out (1.3 s).

## Beats: something new every 1–2 seconds

Breakout Shorts change something on screen every 1–2 seconds. Give at least 60% of the lines after the hook one or two **beats**: small graphics that land on a spoken word. `word` must be a word in that line's text (the beat lands when it's spoken).

- **`stat`**: a number that counts up, with a small label. `{"word": "seventy-one", "kind": "stat", "value": "71%", "label": "of the surface"}`. Don't repeat a number the template already shows big (Orbit's stat card, the depth counter).
- **`compare`**: the thing next to something familiar, as two bars. The best retention tool there is: people grasp size only against things they know (Everest, the Burj Khalifa at 828 m, an airliner at 11 km, the Moon at 3,475 km, all land on Earth). `{"word": "eleven", "kind": "compare", "compare": {"name": "Mount Everest", "value": 8.8, "icon": "mountain", "subject": "Challenger Deep", "subjectValue": 10.9, "unit": "km", "note": "Everest would vanish"}}`. Icons: tower, mountain, plane, ship, person, building, whale, rocket, moon, land. Both numbers must be sourced.
- **`stamp`**: a slammed phrase with a camera punch, for the big moments: `{"word": "frozen", "kind": "stamp", "value": "FROZEN SOLID"}`. ≤ 18 characters, capitals. One or two per video.
- **`warning`**: a red warning pill: `{"word": "drink", "kind": "warning", "value": "UNDRINKABLE"}`. ≤ 18 characters.

At most 3 beats per line; vary the kinds through the video. Lines with a `show` image get none. Captions are big word-by-word pops; nothing to set.

## Show the real subject (every episode)

Viewers have to **see** what the video is about, not just hear about it. Whenever a line names a real thing (an animal, a place, a planet, a spacecraft, a person, an object), show a real photo or render of it on that line with `show`:

```json
{"text": "This is Olympus Mons, roughly tied for the tallest mountain in the solar system.",
 "show": {"file": "File:Olympus Mons alt.jpg", "caption": "Olympus Mons, from orbit"}}
```

- **At least 2 lines** per episode get a `show`, and the first one is on **line 1 or 2**, where the subject is introduced. Show every key subject the script names: the animal itself, the spacecraft, the real place, the painting. 3–4 is typical.
- **`file`**: a Wikimedia Commons file title, `File:…` exactly as on its Commons page. Prefer NASA, ESA, NOAA, USGS and other public-domain images, then CC BY / CC BY-SA photos. Never NC/ND or "fair use" files; GFDL-only files are refused too. The picture must clearly show the named thing: a whole elephant for "elephants", the real caldera for "the summit craters". No diagrams of something else, no artist's impressions presented as photos (an impression is fine if the caption says so, e.g. "Artist's impression").
- **Finding files:** search Commons with the API, one request every few seconds (Commons rate-limits): `https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch=<words>&gsrnamespace=6&gsrlimit=8&prop=imageinfo&iiprop=extmetadata|size&format=json` (send a User-Agent header naming the channel). Pick files at least 1000 px wide and check `LicenseShortName`.
- **`caption`** ≤ 40 characters: what it is, e.g. "African bush elephants", "Galileo probe, before launch", "Artist's impression".
- A line with a `show` gets **no beats** (the picture takes their place) and counts as a line with beats; not on line 0 (the hook), and not on a Story line with a scoreboard or chain.
- Run `python3 scripts/fetch_images.py --check <file>` before pushing: it confirms each file exists and its licence allows reuse. The production step downloads the images, puts them on screen and credits each one in the YouTube description automatically. Don't add `src`, `credit` or `page` yourself.

## The end skit (every episode)

Every Short ends with a tiny comedy beat from **Bit**, the channel's mascot: a small, friendly AI robot that pops in after the last line, says one joke in its own voice and reacts. It's the channel's signature, so every new episode has one.

```json
"skit": {"text": "See? Still more than enough water to keep me cool.", "mood": "wink", "action": "*winks*"}
```

- **`text`**: one line, ≤ 16 words, spoken by Bit. It lands best as a self-aware AI aside on the episode's payoff or closing question: Bit being smug, oblivious, dramatic or a bit too pleased with itself (in the example, a nod to computers needing water for cooling). Examples of the tone: "Relax. I only need a teaspoon of the Sun." / "Thirty-eight minutes? I'd still be buffering." / "Good thing I'm waterproof. I think."
- **`mood`**: Bit's reaction on the last word: `wink`, `smug`, `gasp`, `shrug` or `laugh`.
- **`action`** (optional, ≤ 24 characters): a stage direction shown under the bubble, e.g. `"*winks*"`, `"*nervous beep*"`.
- Keep it kind: the joke is on Bit, never on the viewer or real people. No new facts in the skit (it isn't sourced), and don't contradict the episode.
- The voice step times it after the last line, so leave out `from`, `to` and `words`. A cartoon pop plays as Bit appears; don't add it to `sfx`.

## Timing and visuals

- Start times: `narration` lines run back to back from 0, about 6 s each (line 1 is 3 s). The voice step retimes everything to the real voice, so rough numbers are fine, but lines must touch (each `from` = previous `to`).
- `keyframes` are `[seconds, metres]`. Arrive at each landmark about 2 s into its line, then drift slowly (don't sit perfectly still) until the next line. Hold the final depth to the end.
- `fallAt` (Fall): when you trip in or lift off, about 2.6 s.
- `visualScale` (Fall): `[metres, pixels]` pairs that stretch the interesting parts. Give each landmark roughly 500–900 px of travel from the one before, and extend one step past `maxDepth` so the screen never runs out of world.
- `diagramAt`: the start of the last one or two lines. Tunnel diagrams use `start`, `end`, `timer` and `speed` as the four labels. The atmosphere diagram (`"kind": "atmosphere"`) uses `timer` and `speed` for two headline pills, `start` for the air label and `end` for the orbit label.
- Orbit `keyframes` are `[seconds, zoom]`, zoom 0 (the whole world small in space) to 1 (flown in close). Start at 0, ease to 0.3–0.5 for wide facts and 0.7–0.75 for close-ups, about 2 s into each line, and pull back to 0.1–0.15 for the twist or the close. Orbit has no `maxDepth`, `temperature`, `fallAt` or `diagramAt`.
- Temperature in °C. Pressure in atm (`"pressureUnit": "atm"`) going down, or percent of surface air (`"pressureUnit": "percent"`) going up.
- Colours `#RRGGBB`, from the reference palette: warm sky #E8DAC8 → #E29578 → #5C4D7D; earth browns #8C6A4F / #A7825F; molten #B5532E → #F09A3E; ice blues #CFE8F3 → #7FB8D6; blueprint #0D1B2A.
- `seed` = the slug.

## YouTube fields

- `youtube.titles`: two options under 70 characters. One "What if…" question, one plain statement. No clickbait the video doesn't pay off.
- `youtube.description`: 1–2 sentences on what the viewer will see (sources and credits are added automatically).
- `youtube.tags`: 5–8 lowercase tags, ending with `"science shorts"`.
- `series`: `"What if…"` for Fall and Story episodes, `"Journeys"` for Descent, `"Planet scale"` for Orbit.

## Finding new topics

When fewer than 3 `next` topics remain, add 5 more to `content/topics.json`. Good topics are journeys through real, measurable layers, tours of a whole world's surface, size ladders, or "what if you could…" premises about the body and senses (Story), with a surprising twist, that fit one of the formats. If the vidIQ connector is available, check `vidiq_outliers` / `vidiq_keyword_research` for "what if" and scale/journey Shorts in science, space and earth science for what's rising. Don't copy other videos' scripts: use them only to see which questions people are curious about.

Each topic entry: `{"slug": "...", "title": "...", "format": "Descent|Fall-down|Fall-up|Orbit|Scale|Story", "angle": "the hook and the twist in one sentence", "status": "next"}`.
