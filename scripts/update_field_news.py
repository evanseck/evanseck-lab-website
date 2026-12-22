"""
"Advancements in the field" on the Home page: one new paper from ACS journals each day in biophysics
and one in organic chemistry, with a sentence or two on what it is.

Runs every day with the other updates (.github/workflows/site.yml), or by hand:
    python scripts/update_field_news.py
How it picks: it asks Crossref (the DOI registry ACS uses) for papers from the last 30 days in the
journals and topics listed in scripts/config.json ("field_news"), ranked by how well they match the
topics, keeping only papers whose title or abstract mentions one of the track's "require" words.
Each day it takes a top match not shown in the last 30 days, preferring papers whose abstract is
available. The choice is saved in data/field_news.json.
To change journals or topics, edit "field_news" in scripts/config.json.
"""
import datetime
import hashlib
import html
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8")).get("field_news", {})
OUT = ROOT / "data" / "field_news.json"
UA = {"User-Agent": "evanseck-group-website/1.0 (GitHub Action; daily 'advances in the field' pick)"}


def crossref(track, today):
    since = (today - datetime.timedelta(days=int(CONFIG.get("days", 30)))).isoformat()
    filters = [f"from-pub-date:{since}", f"until-pub-date:{today.isoformat()}", "type:journal-article"]
    filters += [f"issn:{i}" for i in track["issns"]]
    params = {"filter": ",".join(filters), "query": track["topics"], "rows": 60,
              "select": "DOI,title,container-title,short-container-title,published,published-online,issued,abstract,author,score"}
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)["message"]["items"]


def clean(abstract):
    """Plain text from a Crossref abstract (JATS XML), without the leading 'Abstract'."""
    t = re.sub(r"<(/?)(jats:)?(sup|sub|italic|bold|i|b|sc)>", "", abstract or "")     # keep "Mg2+" together
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return re.sub(r"^(abstract|summary)[:.]?\s+", "", t, flags=re.I)


def summary(text, limit=300):
    """The first sentence or two, at most about `limit` characters."""
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)
    out = ""
    for s in sents:
        if out and len(out) + len(s) > limit:
            break
        out = (out + " " + s).strip()
    if len(out) > limit + 60:
        out = out[:limit].rsplit(" ", 1)[0] + "…"
    return out


def when(item):
    for k in ("published-online", "published", "issued"):
        parts = ((item.get(k) or {}).get("date-parts") or [[None]])[0]
        if parts and parts[0]:
            y, m, d = (parts + [1, 1])[:3]
            try:
                return datetime.date(int(y), int(m or 1), int(d or 1))
            except ValueError:
                continue
    return None


def paper(item):
    authors = [a.get("family") or a.get("name") or "" for a in item.get("author") or []]
    lead = authors[0] if authors else ""
    d = when(item)
    return {"doi": f"https://doi.org/{item['DOI']}", "title": re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", (item.get("title") or [""])[0]))).strip(),
            "journal": re.sub(r"\s+", " ", (item.get("container-title") or [""])[0]).strip(),
            "journal_short": re.sub(r"\s+", " ", (item.get("short-container-title") or [""])[0]).strip(),
            "date": d.isoformat() if d else "", "authors": f"{lead} et al." if len(authors) > 1 else lead,
            "summary": summary(clean(item.get("abstract", "")))}


def on_topic(p, words):
    """True when the title or summary mentions one of the track's "require" words (any, if none are set)."""
    text = f"{p['title']} {p['summary']}"
    return not words or any(re.search(r"\b" + re.escape(w), text, re.I) for w in words)   # "RNA" not inside "internal"


def figure(doi):
    """The abstract graphic's address on the paper's ACS page, if the page can be read ("" if not)."""
    try:
        req = urllib.request.Request(doi.replace("https://doi.org/", "https://pubs.acs.org/doi/"),
                                     headers={"User-Agent": "Mozilla/5.0 (evanseck-group-website build)", "Accept": "text/html"})
        with urllib.request.urlopen(req, timeout=25) as r:
            page = r.read().decode("utf-8", "replace")
    except Exception:
        return ""
    m = re.search(r'(/cms/10\.1021/[^"\s]+/asset/images/(?:medium|large)/[^"\s]+\.(?:gif|jpg|jpeg|png))', page)
    return "https://pubs.acs.org" + m.group(1) if m else ""


def pick(items, shown, today, key, require=()):
    papers = [paper(i) for i in items if (i.get("title") or [""])[0]]
    papers = [p for p in papers if on_topic(p, require)]
    recent = {p["doi"] for p in shown}
    fresh = [p for p in papers if p["doi"] not in recent] or papers
    with_text = [p for p in fresh if len(p["summary"]) > 60]
    pool = (with_text or fresh)[:12]            # the best matches; rotate among them day by day
    if not pool:
        return None
    n = int(hashlib.md5(f"{today}{key}".encode()).hexdigest(), 16) % len(pool)
    return pool[n]


def main():
    if not CONFIG.get("show", True):
        print("'Advancements in the field' is switched off (field_news.show in scripts/config.json).")
        return
    today = datetime.date.today()
    state = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    setup = hashlib.md5(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()[:10]   # journals/topics changed: choose again
    if state.get("date") == today.isoformat() and state.get("setup") == setup and all(state.get("picks", {}).get(k) for k in CONFIG.get("tracks", {})):
        print("Today's picks are already chosen.")
        return
    picks, history = dict(state.get("picks", {})), state.get("history", {})
    for key, track in CONFIG.get("tracks", {}).items():
        try:
            items = crossref(track, today)
        except Exception as e:
            print(f"  {key}: Crossref not reached ({e}); keeping yesterday's pick")
            continue
        past = [h for h in history.get(key, []) if h.get("shown", "") >= (today - datetime.timedelta(days=30)).isoformat()]
        choice = pick(items, past, today.isoformat(), key, track.get("require", ()))
        if not choice:
            print(f"  {key}: nothing found; keeping yesterday's pick")
            continue
        choice["image"] = figure(choice["doi"])
        picks[key] = choice
        history[key] = [h for h in past if h["shown"] != today.isoformat()] + [{"doi": choice["doi"], "shown": today.isoformat()}]
        print(f"{track.get('label', key)}: {choice['title'][:90]} ({choice['journal']})")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"date": today.isoformat(), "setup": setup, "picks": picks, "history": history}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Field news skipped: {e}")
        sys.exit(0)
