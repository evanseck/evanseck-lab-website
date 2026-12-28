"""
Post a research video to the lab's Instagram as a reel.

Two ways in, both on GitHub (Actions):
  * the "Post a video to Instagram" button (.github/workflows/instagram.yml): pick a video, check or post it;
  * after a merge (.github/workflows/site.yml, job "instagram"), only if "post_on_merge" is true in
    scripts/config.json ("instagram"). It posts videos whose entry in data/research_videos.json says
    "instagram": "post". Entries that say "hold" are never posted this way.

Nothing is posted twice: a posted video's link is written into its entry, and before posting the
account's recent posts are searched for the paper's DOI.
Needs the INSTAGRAM_TOKEN secret (see instagram_api.py), with permission to read and to publish. Never print the token:
the logs of a public repository are public.
"""
import argparse
import json
import os
import pathlib
import sys
import time
import urllib.request

from instagram_api import Instagram, Problem

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8")).get("instagram", {})
LIST = ROOT / "data" / "research_videos.json"
SITE = os.environ.get("SITE_URL", "https://evanseck.github.io/evanseck-lab-website").rstrip("/")
POLL = float(os.environ.get("POLL_SECONDS", "30"))


def video_url(v):
    return f"{SITE}/images/research/videos/{v['file']}.mp4"


def wait_until_public(url):
    """Instagram fetches the video from the website, so it has to be there first."""
    for left in range(5, -1, -1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
                if r.headers.get("Content-Type", "").startswith("video/"):
                    return
        except Exception:
            pass
        if left:
            time.sleep(POLL)
    raise Problem(f"the video is not on the website yet: {url}")


def already_posted(ig, doi):
    after = None
    for _ in range(4):
        page = ig.call(f"{ig.id}/media", fields="caption,permalink", limit=50, **({"after": after} if after else {}))
        for m in page.get("data", []):
            if doi.lower() in (m.get("caption") or "").lower():
                return m.get("permalink", "posted")
        after = (page.get("paging") or {}).get("cursors", {}).get("after")
        if not after or not (page.get("paging") or {}).get("next"):
            return None
    return None


def handle(v, ig, really):
    caption = (v.get("caption") or "").strip()
    if not caption:
        raise Problem(f"{v['file']} has no caption in data/research_videos.json")
    if v["doi"].lower() not in caption.lower():
        raise Problem(f"the caption of {v['file']} must contain the paper's DOI ({v['doi']})")
    if len(caption) > 2200:
        raise Problem(f"the caption of {v['file']} is over Instagram's 2,200 characters")
    link = v.get("instagram_link") or already_posted(ig, v["doi"])
    if link:
        print(f"{v['file']} is already on Instagram: {link}. Not posted again.")
        v["instagram_link"] = link
        return
    wait_until_public(video_url(v))
    print(f"\nVideo: {video_url(v)}\nCaption:\n{caption}\n")
    if not really:
        print("CHECK ONLY: everything is ready. Nothing was posted.")
        return
    params = {"media_type": "REELS", "video_url": video_url(v), "caption": caption, "share_to_feed": "true"}
    if CONFIG.get("ai_label", True):
        params["is_ai_generated"] = "true"
    box = ig.call(f"{ig.id}/media", post=True, **params)["id"]
    for _ in range(20):
        state = ig.call(box, fields="status_code").get("status_code")
        if state == "FINISHED":
            break
        if state in ("ERROR", "EXPIRED"):
            raise Problem(f"Instagram could not process {v['file']} ({state}). Nothing was posted.")
        time.sleep(POLL)
    else:
        raise Problem("Instagram is still processing the video after 10 minutes. Nothing was posted; try again later.")
    media = ig.call(f"{ig.id}/media_publish", post=True, creation_id=box)["id"]
    v["instagram_link"] = "posted"          # it is public now, whatever happens to the lookup below
    try:
        v["instagram_link"] = ig.call(media, fields="permalink")["permalink"]
    except Exception:
        pass
    print(f"POSTED: {v['instagram_link']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", help="the video's 'file' name in data/research_videos.json")
    ap.add_argument("--post", action="store_true", help="really post it (without this: check only)")
    ap.add_argument("--after-merge", action="store_true")
    a = ap.parse_args()
    state = json.loads(LIST.read_text(encoding="utf-8"))
    if a.after_merge:
        if CONFIG.get("post_on_merge") is not True:
            print("Posting after a merge is switched off (scripts/config.json, instagram, post_on_merge).")
            return
        todo = [v for v in state["videos"] if v.get("instagram") == "post" and not v.get("instagram_link")]
        if not todo:
            print("No new video to post.")
            return
    else:
        todo = state["videos"][-1:] if a.video == "The newest video" else [v for v in state["videos"] if v["file"] == a.video]
        if not todo:
            raise Problem(f"no video called {a.video!r} in data/research_videos.json")
    ig = Instagram()
    print(f"Connected to @{ig.username}.")
    before = LIST.read_text(encoding="utf-8")
    try:
        for v in todo:
            handle(v, ig, a.post or a.after_merge)
    finally:
        after = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
        if json.loads(after) != json.loads(before):
            LIST.write_text(after, encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Problem as e:
        print(f"::error::{e}")
        sys.exit(1)
