"""Fetches the real photos or renders an episode shows, from Wikimedia Commons, and checks each one's licence.

Each narration line can name one image to show while it plays (`show`):
    "show": {"file": "File:Olympus Mons alt.jpg", "caption": "Olympus Mons, seen by Viking 1"}

For each one this script asks the Commons API for the file, keeps it only under a licence that allows reuse with
credit (public domain, CC0, CC BY, CC BY-SA; never NC/ND or fair use), downloads a 1080 px copy into
remotion/public/images/<episode>/ and writes `src`, `credit` and `page` back into the episode, so the video shows
it and the YouTube description credits it. An image that can't be used is left out (the line plays without it).

    python scripts/fetch_images.py remotion/episodes/<episode>.json            # fetch and update the episode
    python scripts/fetch_images.py --check remotion/episodes/queue/<x>.json     # only check; exit 1 on any problem

The daily episode task runs --check before it pushes, so every image it picks is known to exist and be usable.
"""
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

if sys.stdout is not None and sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia asks every client to identify itself.
HEADERS = {"User-Agent": "InnovatioShorts/1.0 (https://github.com/mightyphoenix50/innovatio-shorts)"}
WIDTH = 1080
OK_LICENCE = re.compile(r"^(public domain|pd\b|cc0|cc[ -]?by\b|attribution)", re.I)
BAD_LICENCE = re.compile(r"\b(nc|nd|non-?commercial|no ?deriv|fair use)\b", re.I)


def _plain(s: str) -> str:
    """Commons metadata is HTML: strip the tags and entities, and squash whitespace."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


class Response:
    def __init__(self, status: int, body: bytes):
        self.status_code = status
        self.content = body

    def json(self):
        return json.loads(self.content.decode("utf-8"))


def _get(url: str, params: dict | None = None, timeout: int = 30) -> Response:
    """GET with Wikimedia's etiquette: our User-Agent, and waiting it out when told to slow down (429/503).
    Standard library only, so the daily task can run --check without installing anything."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as r:
                return Response(r.status, r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or attempt == 4:
                raise
            wait = int(e.headers.get("Retry-After", "0") or 0) or 5 * 2 ** attempt
            print(f"   Commons asked us to slow down; waiting {wait}s")
            time.sleep(min(wait, 120))
    raise RuntimeError("unreachable")


def _title(t: str) -> str:
    t = (t or "").strip().replace("_", " ")
    return t if t.startswith("File:") else "File:" + t


def lookup_all(titles: list[str]) -> dict[str, dict]:
    """For each file title: its thumbnail URL, licence and author, or {"problem": why it can't be used}.
    One API request for the whole episode."""
    titles = [_title(t) for t in titles]
    out: dict[str, dict] = {}
    try:
        r = _get(API, params={
            "action": "query", "titles": "|".join(titles), "prop": "imageinfo", "format": "json",
            "iiprop": "url|extmetadata|mime", "iiurlwidth": WIDTH,
        })
        q = r.json().get("query", {})
    except (urllib.error.URLError, OSError, ValueError) as e:
        return {t: {"problem": f"Commons lookup failed: {e}"} for t in titles}
    # The API normalises titles (underscores, capitals); map them back to what the episode asked for.
    alias = {n["to"]: n["from"] for n in q.get("normalized", [])}
    for page in q.get("pages", {}).values():
        asked = alias.get(page.get("title"), page.get("title"))
        if "missing" in page or not page.get("imageinfo"):
            out[asked] = {"problem": f"no such file on Wikimedia Commons: {asked}"}
            continue
        info = page["imageinfo"][0]
        meta = info.get("extmetadata", {})
        licence = _plain(meta.get("LicenseShortName", {}).get("value", ""))
        if not licence or BAD_LICENCE.search(licence) or not OK_LICENCE.match(licence):
            out[asked] = {"problem": f"licence {licence or 'unknown'!r} doesn't allow reuse (need public domain, CC0, CC BY or CC BY-SA)"}
            continue
        if not str(info.get("mime", "")).startswith("image/"):
            out[asked] = {"problem": f"not an image ({info.get('mime')})"}
            continue
        artist = (_plain(meta.get("Artist", {}).get("value", "")) or _plain(meta.get("Credit", {}).get("value", "")) or "Unknown author")[:60]
        out[asked] = {
            "thumb": info.get("thumburl") or info.get("url"),
            "page": info.get("descriptionurl", ""),
            "credit": f"{artist} · {licence}",
        }
    for t in titles:
        out.setdefault(t, {"problem": f"no such file on Wikimedia Commons: {t}"})
    return out


def process(path: str, check: bool) -> list[str]:
    with open(path, "r", encoding="utf-8") as f:
        ep = json.load(f)
    name = os.path.splitext(os.path.basename(path))[0]
    problems = []
    changed = False
    wanted = [L["show"].get("file", "") for L in ep.get("narration", []) if L.get("show")]
    found = lookup_all(wanted) if wanted else {}
    for i, line in enumerate(ep.get("narration", [])):
        show = line.get("show")
        if not show:
            continue
        info = found.get(_title(show.get("file", "")), {"problem": "not looked up"})
        if "problem" in info:
            problems.append(f"line {i} ({show.get('file')}): {info['problem']}")
            print(f"   ✗ line {i}: {info['problem']}")
            if not check and show.get("src"):
                show.pop("src")
                changed = True
            continue
        print(f"   ✓ line {i}: {show['file']} — {info['credit']}")
        if check:
            continue
        ext = os.path.splitext(info["thumb"].split("?")[0])[1].lower() or ".jpg"
        rel = f"images/{name}/{i}{ext}"
        dest = os.path.join(ROOT, "remotion", "public", rel)
        if not os.path.exists(dest):
            try:
                r = _get(info["thumb"], timeout=60)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, "wb") as f:
                    f.write(r.content)
            except (urllib.error.URLError, OSError) as e:
                problems.append(f"line {i}: download failed: {e}")
                print(f"   ✗ line {i}: download failed: {e}")
                show.pop("src", None)
                changed = True
                continue
        for k, v in (("src", rel), ("credit", info["credit"]), ("page", info["page"])):
            if show.get(k) != v:
                show[k] = v
                changed = True
    if changed and not check:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(ep, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return problems


def image_credits(ep: dict) -> str:
    """Credit lines for the YouTube description, one per image shown."""
    lines = [f"- {L['show']['caption']}: {L['show']['credit']}, {L['show']['page']}"
             for L in ep.get("narration", []) if (L.get("show") or {}).get("src") and L["show"].get("credit")]
    return ("Images (Wikimedia Commons):\n" + "\n".join(lines)) if lines else ""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("episode")
    p.add_argument("--check", action="store_true", help="only check that every image exists and is usable")
    a = p.parse_args()
    problems = process(a.episode, a.check)
    if problems and a.check:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
