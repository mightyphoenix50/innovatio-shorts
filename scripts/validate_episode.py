"""Checks an episode file before it's rendered, so a bad file fails here with a clear message instead of mid-render.

    python scripts/validate_episode.py remotion/episodes/queue/<episode>.json

Mirrors the Remotion schemas (remotion/src/descent/types.ts, remotion/src/fall/types.ts,
remotion/src/orbit/types.ts, remotion/src/scale/types.ts and remotion/src/story/types.ts) plus the
channel's own rules: sources for every fact, titles under 100 characters, scenes in order, a known sound need.
Exits 0 when the file is fine, 1 with a list of problems otherwise. Needs only the standard library.
"""
import json
import os
import re
import sys

if sys.stdout is not None and sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

CREATURES = {"fish", "turtle", "jelly", "lantern", "squid", "whale", "angler", "gulper", "dumbo", "cuc", "snail", "amph", "xeno"}
LANDMARKS = {"mine", "borehole", "boundary", "center", "mountain", "plane", "balloon", "station"}
DOWN_TEXTURES = {"soil", "strata", "granite", "mantle", "liquid", "crystal"}
UP_TEXTURES = {"cloud", "ozone", "haze", "aurora", "stars"}
BODIES = {"earth", "mars", "moon", "venus", "mercury", "gas", "ice", "lava"}
SFX_NEEDS = {"dive_splash", "sonar_ping", "hull_creak", "seabed_thud", "whoosh",
             "fall_wind", "rock_rumble", "lava_bubble", "plane_flyby", "station_beep", "cartoon_pop"}
SKIT_MOODS = {"wink", "smug", "gasp", "shrug", "laugh"}
SCALE_KINDS = {"earth", "mars", "moon", "venus", "mercury", "gas", "ice", "lava", "star"}
STORY_PLACES = {"city", "room", "street", "stadium", "lab", "night", "meadow"}
STORY_POSES = {"idle", "catch", "point", "cheer", "shrug", "think", "run", "slump"}
STORY_MOODS = {"neutral", "happy", "smug", "shocked", "determined", "sad"}
STORY_PROPS = {"ball", "phone", "cup", "clock", "car", "bulb", "trophy", "book", "flower", "bee", "eye", "brain", "rocket", "coin"}
STORY_MOTIONS = {"hold", "fall", "fly", "float"}
STORY_EFFECTS = {"none", "slowmo", "speed", "glow", "uv"}
STORY_CAMERAS = {"push", "pull", "pan", "still"}
COMPARE_ICONS = {"tower", "mountain", "plane", "ship", "person", "building", "whale", "rocket", "moon", "land"}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def _pairs(v) -> bool:
    return isinstance(v, list) and len(v) >= 2 and all(
        isinstance(p, list) and len(p) == 2 and all(isinstance(x, (int, float)) for x in p) for p in v)


def validate(ep: dict, filename: str = "") -> list[str]:
    p = []
    req = lambda k: p.append(f"missing '{k}'") if k not in ep else None  # noqa: E731
    template = ep.get("template", "Descent")
    if template not in ("Descent", "Fall", "Orbit", "Scale", "Story"):
        p.append(f"template must be Descent, Fall, Orbit, Scale or Story, not {template!r}")
    if filename:
        slug = os.path.splitext(os.path.basename(filename))[0]
        if not SLUG.match(slug):
            p.append(f"file name '{slug}' should be lowercase words joined by hyphens")
    orbit = template == "Orbit"
    scale = template == "Scale"
    story = template == "Story"
    nokeys = scale or story  # their camera follows the objects or scenes
    for k in ("title", "narration", "youtube", "sources") + (() if nokeys else ("keyframes",)) + (() if orbit or nokeys else ("maxDepth", "temperature")):
        req(k)

    k = ep.get("keyframes", [])
    if nokeys:
        pass  # Scale and Story have no keyframes
    elif not _pairs(k):
        p.append(f"keyframes must be a list of [seconds, {'zoom' if orbit else 'metres'}] pairs")
    elif any(b[0] < a[0] for a, b in zip(k, k[1:])):
        p.append("keyframes must be in time order")
    if not orbit and not nokeys and not _pairs(ep.get("temperature", [])):
        p.append("temperature must be a list of [metres, °C] pairs")

    lines = ep.get("narration", [])
    if not 5 <= len(lines) <= 12:
        p.append(f"narration should have 5–12 lines (has {len(lines)})")
    for i, n in enumerate(lines):
        for f in ("from", "to", "heading", "text"):
            if f not in n:
                p.append(f"narration[{i}] missing '{f}'")
        if "from" in n and "to" in n and n["to"] <= n["from"]:
            p.append(f"narration[{i}] ends before it starts")
        if i and "from" in n and abs(n["from"] - lines[i - 1].get("to", -1)) > 0.01:
            p.append(f"narration[{i}] should start where line {i - 1} ends")
        words = len(n.get("text", "").split())
        if words > 28:
            p.append(f"narration[{i}] has {words} words; keep lines under 28 so captions fit")
        if len(n.get("heading", "")) > 28:
            p.append(f"narration[{i}] heading is too long for the caption card")
    total = sum(len(n.get("text", "").split()) for n in lines)
    if not 90 <= total <= 190:
        p.append(f"script is {total} words; aim for 110–170 (about 45–60 s spoken)")

    yt = ep.get("youtube", {})
    titles = yt.get("titles", [])
    if not 1 <= len(titles) <= 2:
        p.append("youtube.titles needs one or two titles")
    for t in titles:
        if len(t) > 100:
            p.append(f"title over 100 characters: {t!r}")
    if not yt.get("description"):
        p.append("youtube.description is empty")

    sources = ep.get("sources", [])
    if len(sources) < 3:
        p.append("list at least 3 sources (one per fact)")
    for s in sources:
        if not str(s.get("url", "")).startswith("https://"):
            p.append(f"source url must start with https://: {s.get('url')!r}")
        if not s.get("claim"):
            p.append("every source needs the claim it supports")

    for s in ep.get("sfx") or []:
        if s.get("need") not in SFX_NEEDS:
            p.append(f"unknown sound need {s.get('need')!r}; use one of {', '.join(sorted(SFX_NEEDS))}")
        at = s.get("at")
        if isinstance(at, str) and not (at in ("fallAt", "diagramAt", "platesAt", "skit") or re.match(r"^depth:\d+(\.\d+)?$", at)):
            p.append(f"sfx 'at' must be seconds, fallAt, diagramAt, skit or depth:<metres>, not {at!r}")

    sk = ep.get("skit")
    if sk is None and "queue" in os.path.normpath(filename).split(os.sep):
        p.append("new episodes need a 'skit': Bit's one-line joke at the end (see the guide)")
    if sk is not None:
        text = str(sk.get("text", ""))
        if not text:
            p.append("skit.text is empty")
        if len(text.split()) > 16:
            p.append(f"skit.text has {len(text.split())} words; keep the joke to 16 or fewer")
        if any(ch in text for ch in "&<>"):
            p.append("skit.text can't contain &, < or >")
        if sk.get("mood", "wink") not in SKIT_MOODS:
            p.append(f"skit.mood must be one of {', '.join(sorted(SKIT_MOODS))}")
        if len(str(sk.get("action", ""))) > 24:
            p.append("skit.action is too long (≤ 24 characters)")

    # The hook and beats (the editing layer, shared/Edit.tsx)
    queued = "queue" in os.path.normpath(filename).split(os.sep)
    hook = ep.get("hook")
    if hook is None and queued:
        p.append("new episodes need a 'hook': banner, flash and previewLine (see the guide)")
    if hook is not None:
        banner = str(hook.get("banner", ""))
        if not banner or len(banner.split()) > 8 or banner[-1:] not in "?!":
            p.append("hook.banner must be ≤ 8 words and end with ? or !")
        if len(str(hook.get("flash", ""))) > 18:
            p.append("hook.flash is too long (≤ 18 characters)")
        pl = hook.get("previewLine")
        if pl is not None and not (2 <= pl < len(lines)):
            p.append("hook.previewLine must point at a later narration line (2 or more), usually the climax")
        if queued and (pl is None or not hook.get("flash")):
            p.append("new episodes need hook.flash and hook.previewLine for the cold open")
    if lines:
        first = lines[0].get("text", "")
        if queued and len(first.split()) > 16:
            p.append(f"the hook line has {len(first.split())} words; keep it to 16 or fewer")
        if queued and not re.search(r"\byou(r|'re|'d|'ll)?\b", first.lower()):
            p.append("the hook line should speak to the viewer (use 'you')")
    beat_kinds = {"stat", "compare", "stamp", "warning"}
    # Story's scoreboard and chain take the beats' place on screen, so their lines count as having beats.
    device_lines = {s.get("line") for s in ep.get("scenes") or [] if s.get("score") or s.get("chain")} if story else set()
    with_beats = 0
    shows = []
    for i, n in enumerate(lines):
        bs = n.get("beats") or []
        sh = n.get("show")
        if bs or i in device_lines or sh:
            with_beats += 1
        if bs and i in device_lines:
            p.append(f"narration[{i}] has a scoreboard or chain; leave its beats out (they share the same spot)")
        if sh is not None:
            # The real photo of the subject (shared/Edit.tsx ShowCard), fetched by scripts/fetch_images.py.
            shows.append(i)
            if not str(sh.get("file", "")).startswith("File:"):
                p.append(f"narration[{i}].show.file must be a Wikimedia Commons file title starting with 'File:'")
            cap = str(sh.get("caption", ""))
            if not cap or len(cap) > 40:
                p.append(f"narration[{i}].show.caption must be 1–40 characters")
            if bs:
                p.append(f"narration[{i}] shows an image; leave its beats out (the picture takes their place)")
            if i in device_lines:
                p.append(f"narration[{i}] has a scoreboard or chain; show the image on another line")
            if i == 0:
                p.append("narration[0] is the hook; show images from line 1 on")
        if len(bs) > 3:
            p.append(f"narration[{i}] has {len(bs)} beats; 3 at most")
        norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
        words = [norm(w) for w in n.get("text", "").split()]
        for b in bs:
            if b.get("kind") not in beat_kinds:
                p.append(f"narration[{i}] beat kind must be one of {', '.join(sorted(beat_kinds))}")
                continue
            if b.get("word") and not any(w.startswith(norm(b["word"].split()[0])) for w in words if w):
                p.append(f"narration[{i}] beat word {b['word']!r} isn't in the line's text")
            if b["kind"] in ("stat", "stamp", "warning") and not b.get("value"):
                p.append(f"narration[{i}] {b['kind']} beat needs a value")
            if b["kind"] in ("stamp", "warning") and len(str(b.get("value", ""))) > 18:
                p.append(f"narration[{i}] {b['kind']} text is too long (≤ 18 characters)")
            if b["kind"] == "compare":
                c = b.get("compare") or {}
                need = ("name", "value", "icon", "subject", "subjectValue", "unit")
                if any(k2 not in c for k2 in need):
                    p.append(f"narration[{i}] compare beat needs {', '.join(need)}")
                elif c["icon"] not in COMPARE_ICONS:
                    p.append(f"narration[{i}] compare icon must be one of {', '.join(sorted(COMPARE_ICONS))}")
    if queued and len(shows) < 2:
        p.append(f"new episodes must show the real subject: give at least 2 lines a 'show' image (has {len(shows)})")
    elif queued and shows[0] > 2:
        p.append("show the subject early: the first 'show' image should be on line 1 or 2")
    if queued and lines and with_beats < max(1, round(0.6 * (len(lines) - 1))):
        p.append(f"only {with_beats} lines have beats; give at least 60% of the lines after the hook one or two")

    if orbit:
        if _pairs(k) and any(not 0 <= z <= 1 for _, z in k):
            p.append("Orbit keyframes are [seconds, zoom] with zoom from 0 (far) to 1 (close)")
        if not ep.get("sfx"):
            p.append("Orbit episodes need an sfx list (3–7 effects)")
        b = ep.get("body") or {}
        if not b:
            p.append("missing 'body'")
        if b and b.get("kind") not in BODIES:
            p.append(f"unknown body kind {b.get('kind')!r}; use one of {', '.join(sorted(BODIES))}")
        if b and not b.get("name"):
            p.append("body.name is empty")
        for c in (b.get("colours") or []):
            if not HEX.match(str(c)):
                p.append(f"body colour must be #RRGGBB: {c!r}")
        if b.get("colours") is not None and len(b["colours"]) != 3:
            p.append("body.colours needs exactly three colours (light to dark)")
        if b.get("glow") is not None and not HEX.match(str(b["glow"])):
            p.append("body.glow must be #RRGGBB")
        stops = ep.get("stops", [])
        if len(stops) < 3:
            p.append("Orbit needs at least 3 stops (places on the world)")
        seen = set()
        for i, st in enumerate(stops):
            line = st.get("line")
            if not isinstance(line, int) or not 0 <= line < len(lines):
                p.append(f"stops[{i}].line must be a narration line index (0–{len(lines) - 1})")
            elif line in seen:
                p.append(f"stops[{i}]: line {line} already has a stop")
            seen.add(line)
            if not -90 <= st.get("lat", 999) <= 90 or not -180 <= st.get("lon", 999) <= 180:
                p.append(f"stops[{i}] needs lat -90..90 and lon -180..180")
            if not st.get("label") or len(st.get("label", "")) > 24:
                p.append(f"stops[{i}].label must be 1–24 characters")
            if len(st.get("value", "")) > 9:
                p.append(f"stops[{i}].value is too long for the stat card (≤ 9 characters)")
            if len(st.get("caption", "")) > 22:
                p.append(f"stops[{i}].caption is too long (≤ 22 characters)")
    elif scale:
        objs = ep.get("objects") or []
        if len(objs) < 3:
            p.append("Scale needs at least 3 objects")
        prev_line, prev_r = -1, 0.0
        for o in objs:
            nm = o.get("name", "?")
            if o.get("kind") not in SCALE_KINDS:
                p.append(f"object {nm!r}: kind must be one of {', '.join(sorted(SCALE_KINDS))}")
            r = o.get("radiusKm", 0)
            if not isinstance(r, (int, float)) or r <= 0:
                p.append(f"object {nm!r}: radiusKm must be a positive number (the real radius)")
            elif r <= prev_r:
                p.append(f"object {nm!r}: objects must get bigger, each larger than the one before")
            else:
                prev_r = r
            ln = o.get("line", -1)
            if not isinstance(ln, int) or not (0 <= ln < len(lines)) or ln <= prev_line:
                p.append(f"object {nm!r}: line must be a narration index, each object on a later line than the last")
            else:
                prev_line = ln
            if len(nm) > 22:
                p.append(f"object {nm!r}: name ≤ 22 characters")
            if len(str(o.get("value", ""))) > 14 or not o.get("value"):
                p.append(f"object {nm!r}: value is required, ≤ 14 characters")
            if len(str(o.get("caption", "WIDE"))) > 20:
                p.append(f"object {nm!r}: caption ≤ 20 characters")
            for c in o.get("colours") or []:
                if not HEX.match(str(c)):
                    p.append(f"object {nm!r}: colours must be #RRGGBB")
        if objs and objs[0].get("line", 0) != 0:
            p.append("the first object must be on line 0 (it's on screen from the start)")

    elif story:
        scenes = ep.get("scenes") or []
        hero = ep.get("hero") or {}
        if hero.get("hoodie") is not None and not HEX.match(str(hero["hoodie"])):
            p.append("hero.hoodie must be #RRGGBB")
        if not scenes or scenes[0].get("line") != 0:
            p.append("Story needs a scene on line 0 (the first scene is on screen from the start)")
        prev = -1
        places = set()
        for i, sc in enumerate(scenes):
            ln = sc.get("line", -1)
            if not isinstance(ln, int) or not (0 <= ln < len(lines)) or ln <= prev:
                p.append(f"scenes[{i}].line must be a narration index, each scene on a later line than the last")
            else:
                prev = ln
            for key, allowed, default in (("place", STORY_PLACES, None), ("pose", STORY_POSES, "idle"), ("mood", STORY_MOODS, "neutral"),
                                          ("effect", STORY_EFFECTS, "none"), ("camera", STORY_CAMERAS, "push")):
                val = sc.get(key, default)
                if val not in allowed:
                    p.append(f"scenes[{i}].{key} must be one of {', '.join(sorted(allowed))}")
            places.add(sc.get("place"))
            if not 0 <= sc.get("x", 0.5) <= 1:
                p.append(f"scenes[{i}].x must be between 0 and 1")
            pr = sc.get("prop")
            if pr is not None:
                if pr.get("kind") not in STORY_PROPS:
                    p.append(f"scenes[{i}].prop.kind must be one of {', '.join(sorted(STORY_PROPS))}")
                if pr.get("motion", "hold") not in STORY_MOTIONS:
                    p.append(f"scenes[{i}].prop.motion must be one of {', '.join(sorted(STORY_MOTIONS))}")
            if not 0 <= sc.get("others", 0) <= 5:
                p.append(f"scenes[{i}].others must be 0–5")
            if sc.get("othersPose", "idle") not in ("idle", "cheer", "point"):
                p.append(f"scenes[{i}].othersPose must be idle, cheer or point")
            lb = sc.get("label")
            if lb is not None:
                if not lb.get("text") or len(lb["text"]) > 14:
                    p.append(f"scenes[{i}].label.text must be 1–14 characters")
                if lb.get("on", "head") not in ("head", "hand", "prop"):
                    p.append(f"scenes[{i}].label.on must be head, hand or prop")
                if lb.get("on") == "prop" and not pr:
                    p.append(f"scenes[{i}].label is on the prop, but the scene has no prop")
            sco = sc.get("score")
            if sco is not None and (not isinstance(sco, list) or len(sco) != 2 or any(len(str(x)) > 4 or not str(x) for x in sco)):
                p.append(f"scenes[{i}].score must be two short values, each 1–4 characters, e.g. [\"21\", \"0\"]")
            ch = sc.get("chain")
            if ch is not None and (not isinstance(ch, list) or not 2 <= len(ch) <= 4 or any(not x or len(x) > 10 for x in ch)):
                p.append(f"scenes[{i}].chain must be 2–4 steps, each 1–10 characters")
            if sco is not None and ch is not None:
                p.append(f"scenes[{i}] can have a score or a chain, not both")
        if len(scenes) < len(lines) - 2:
            p.append(f"only {len(scenes)} scenes for {len(lines)} lines; give nearly every line its own scene")
        if scenes and len(places) < 3:
            p.append("use at least 3 different places so the story moves around")

    elif template == "Descent":
        for f in ("colours", "zones", "creatures"):
            req(f)
        for c in ep.get("creatures", []):
            if c.get("kind") not in CREATURES:
                p.append(f"unknown creature {c.get('kind')!r}; use one of {', '.join(sorted(CREATURES))}")
            if not 0 <= c.get("x", -1) <= 1:
                p.append("creature x must be between 0 and 1")
        for z in ep.get("zones", []):
            if not HEX.match(str(z.get("colour", ""))):
                p.append(f"zone colour must be #RRGGBB: {z.get('colour')!r}")
    else:
        up = ep.get("direction", "down") == "up"
        for f in ("fallAt", "visualScale", "layers", "landmarks", "pressure"):
            req(f)
        if not _pairs(ep.get("visualScale", [])):
            p.append("visualScale must be a list of [metres, px] pairs")
        else:
            vs = ep["visualScale"]
            if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(vs, vs[1:])):
                p.append("visualScale must increase in both metres and px")
            if vs[-1][0] < ep.get("maxDepth", 0):
                p.append("visualScale must reach past maxDepth")
        textures = UP_TEXTURES if up else DOWN_TEXTURES
        for L in ep.get("layers", []):
            if L.get("texture") not in textures:
                p.append(f"layer texture {L.get('texture')!r} doesn't draw when going {'up' if up else 'down'}; "
                         f"use one of {', '.join(sorted(textures))}")
            for c in ("colourTop", "colourBottom"):
                if not HEX.match(str(L.get(c, ""))):
                    p.append(f"layer {L.get('name')!r} {c} must be #RRGGBB")
        for L in ep.get("landmarks", []):
            if L.get("kind") not in LANDMARKS:
                p.append(f"unknown landmark {L.get('kind')!r}; use one of {', '.join(sorted(LANDMARKS))}")
            if len(L.get("label", "")) > 30:
                p.append(f"landmark label too long: {L.get('label')!r}")
        d = ep.get("diagram")
        if d:
            for f in ("start", "end", "timer", "speed"):
                if not d.get(f):
                    p.append(f"diagram.{f} is empty")
            if ep.get("diagramAt") is None:
                p.append("diagram needs diagramAt")
        if ep.get("pressureUnit", "atm") not in ("atm", "percent"):
            p.append("pressureUnit must be atm or percent")
    return p


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/validate_episode.py <episode>.json")
    path = sys.argv[1]
    try:
        with open(path, "r", encoding="utf-8") as f:
            ep = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"✗ can't read {path}: {e}")
        raise SystemExit(1)
    problems = validate(ep, path)
    if problems:
        print(f"✗ {path}")
        for x in problems:
            print(f"  - {x}")
        raise SystemExit(1)
    print(f"✓ {path} is ready to produce")


if __name__ == "__main__":
    main()
