"""Uploads a finished Short to YouTube with no approval step: title A, scheduled for the next free publish slot.

Called by produce.py after the quality checks pass. The upload goes up private and YouTube makes it public at
the slot (config/settings.json → youtube.publish_slots_utc, default 16:00 UTC; one Short per slot). Each upload
is recorded in state/pending_drafts.json, so slots aren't double-booked and an episode is never uploaded twice.
A Telegram notice says when it will go live (or why it failed).

Needs GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN (or config/youtube_token.pickle locally).
"""
import html
import json
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts import notify
from scripts import pipeline_state as state
from scripts.env_config import ROOT, SETTINGS_PATH, load_dotenv

DONE = ("SCHEDULED", "PUBLISHED", "UPLOADING")


def settings() -> dict:
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def already_uploaded(episode: str) -> dict | None:
    for d in state.all_drafts().values():
        if d.get("episode") == episode and d.get("status") in DONE:
            return d
    return None


def publish(meta: dict, now: bool = False) -> dict:
    """meta comes from produce.py. With now=True it goes public straight away instead of at the next slot.
    Returns the registry entry. Raises if the upload fails."""
    load_dotenv()
    cfg = settings()
    episode = meta["episode"]
    done = already_uploaded(episode)
    if done:
        print(f"   {episode} is already on YouTube ({done.get('status')}, {done.get('youtube_url', 'uploading')}); "
              "not uploading it again")
        return done

    # Older drafts of this episode still waiting for a Telegram tap are replaced by this upload.
    for key, d in state.all_drafts().items():
        if d.get("episode") == episode and d.get("status") in ("PENDING", "FAILED"):
            state.update_draft(key, status="SUPERSEDED")

    title = (meta.get("titles") or [episode])[0]
    publish_at = None if now else state.next_publish_slot(cfg)
    key = f"auto-{episode}-{int(time.time())}"
    state.put_draft(key, {
        **{k: meta[k] for k in ("episode", "video_path", "titles", "description", "tags") if k in meta},
        "contains_synthetic_media": bool(meta.get("contains_synthetic_media", False)),
        "status": "UPLOADING", "scheduled_at": publish_at, "created_at": time.time(),
    })
    video = meta["video_path"] if os.path.isabs(meta["video_path"]) else os.path.join(ROOT, meta["video_path"])
    when = state.fmt_local(publish_at, cfg) if publish_at else "now"
    print(f"   uploading {os.path.basename(video)} as {title!r}, public {when}")
    try:
        from scripts.youtube_publisher import YouTubePublisher
        yt = cfg.get("youtube", {})
        res = YouTubePublisher().upload_short(
            video, title, meta.get("description", ""), meta.get("tags", []),
            privacy_status=yt.get("privacy_status", "public"), publish_at=publish_at,
            contains_synthetic_media=bool(meta.get("contains_synthetic_media", False)),
            category_id=str(yt.get("category_id", "28")),
        )
    except Exception as e:
        state.update_draft(key, status="FAILED", error=str(e)[:500], scheduled_at=None)
        notify.telegram(f"⚠️ Upload to YouTube failed for '{episode}': {str(e)[:500]}")
        raise
    entry = state.update_draft(key, status="SCHEDULED" if publish_at else "PUBLISHED", title_used=title,
                               video_id=res["video_id"], youtube_url=res["url"], scheduled_at=publish_at)
    print(f"   {'scheduled' if publish_at else 'published'}: {res['url']} goes public {when}")
    note = f"\n⚠️ {html.escape(res['warning'])}" if res.get("warning") else ""
    head = "📅 <b>Scheduled on YouTube</b>" if publish_at else "🚀 <b>Published on YouTube</b>"
    notify.telegram(f"{head}\n{html.escape(title)}\nGoes public {html.escape(when)}\n"
                    f"{res['url']}\nStudio: {res['studio_url']}{note}", html=True)
    return entry
