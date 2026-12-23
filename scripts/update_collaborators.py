"""
Collaborators for each broad topic of the Research tab, found from the group's papers.

Runs every day with the other updates (.github/workflows/site.yml), or by hand:
    python scripts/update_collaborators.py
How it works:
  1. The papers of each topic are the ones the Research tab lists under its subtopics
     (scripts/research_match.py: keywords, papers, exclude) from the last "years" years.
  2. Their authors are looked up in OpenAlex (author profile, ORCID, institution, position on the paper).
  3. Group members (current and past, from content/people) and the PI are left out.
  4. Students are left out too, as far as a database can tell: a co-author is kept if they were
     the last author (usually the lab head) on a shared paper, or have at least "min_works" papers
     of their own in OpenAlex.
  5. Collaborators added by hand in a topic's topic.md keep their own link and always show;
     names in "hide" never show.
Settings: "collaborators" in scripts/config.json. Saves data/collaborators.json.
"""
import datetime
import json
import os
import pathlib
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import research_match as rm  # noqa: E402

CONFIG = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8"))
SETTINGS = CONFIG.get("collaborators", {})
OUT = ROOT / "data" / "collaborators.json"
API = "https://api.openalex.org"
UA = {"User-Agent": "evanseck-group-website (GitHub Action; collaborators)"}


def get(path, params):
    params = dict(params)
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    url = f"{API}/{path}?{urllib.parse.urlencode(params, safe=':|,/')}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.load(r)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def plain(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s.replace("-", " "))


def key(name):
    name = str(name)
    if "," in name:
        last, first = name.split(",", 1)
        name = f"{first} {last}"
    w = plain(name).split()
    return (w[-1], w[0][0]) if len(w) >= 2 else None


def is_paper(p):
    """Journal papers only (same rule as the site build)."""
    pages = str(p.get("pages", "")).strip()
    if not p.get("doi") or not p.get("venue"):
        return False
    if p.get("type") and p["type"] not in ("article", "review", "letter", "book-chapter"):
        return False
    return not re.search(r"\d+a$", pages)


def group_keys():
    keys = set()
    for folder in ("people", "people/alumni"):
        for f in (ROOT / "content" / folder).glob("*.md"):
            if f.name.startswith("_"):
                continue
            r = rm.read_front(f)
            if not r:
                continue
            for n in [r[0].get("name")] + list(r[0].get("published_as") or []):
                k = key(n) if n else None
                if k:
                    keys.add(k)
    for n in CONFIG.get("pi_names", []) + ["Jeffrey D. Evanseck"]:
        k = key(n)
        if k:
            keys.add(k)
    return keys


def works_by_doi(dois):
    out = {}
    dois = sorted(set(dois))
    for i in range(0, len(dois), 40):
        chunk = dois[i:i + 40]
        d = get("works", {"filter": "doi:" + "|".join(chunk), "per-page": 50,
                          "select": "doi,publication_year,authorships"})
        for w in d.get("results", []):
            out[rm.bare_doi(w.get("doi"))] = w
    return out


def author_records(ids):
    out = {}
    ids = sorted(set(ids))
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        d = get("authors", {"filter": "openalex:" + "|".join(chunk), "per-page": 50,
                            "select": "id,display_name,orcid,works_count,last_known_institutions"})
        for a in d.get("results", []):
            out[a["id"].rsplit("/", 1)[-1]] = a
    return out


def main():
    today = datetime.date.today()
    years = int(SETTINGS.get("years", 10))
    min_works = int(SETTINGS.get("min_works", 20))
    hide = {key(n) for n in SETTINGS.get("hide", []) if key(n)}
    pubs = json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8")).get("publications", [])
    topics = rm.load_topics(ROOT / "content")
    if not topics:
        print("No research topics (content/research/<topic>/topic.md); nothing to do.")
        return
    assigned, _ = rm.assign(topics, pubs, is_paper,
                            since=today.year - int(CONFIG.get("research", {}).get("years", 12)))
    since = today.year - years
    topic_dois = {t["slug"]: [rm.bare_doi(p["doi"]) for s in t["subs"] for p in assigned[(t["slug"], s["slug"])]
                              if p.get("doi") and int(str(p.get("year") or 0)[:4] or 0) >= since]
                  for t in topics}
    works = works_by_doi([d for v in topic_dois.values() for d in v])
    ours = group_keys()
    result = {}
    cand_ids = set()
    per_topic = {}
    for t in topics:
        people = {}
        for d in topic_dois[t["slug"]]:
            w = works.get(d)
            if not w:
                continue
            for a in w.get("authorships") or []:
                au = a.get("author") or {}
                name = au.get("display_name") or a.get("raw_author_name") or ""
                k = key(name)
                if not k or k in ours or k in hide or not au.get("id"):
                    continue
                aid = au["id"].rsplit("/", 1)[-1]
                e = people.setdefault(aid, {"name": name, "papers": set(), "last_author": False, "year": 0,
                                            "orcid": au.get("orcid") or "", "institution": ""})
                e["papers"].add(d)
                e["last_author"] |= a.get("author_position") == "last"
                e["year"] = max(e["year"], int(w.get("publication_year") or 0))
                inst = [i.get("display_name") for i in a.get("institutions") or [] if i.get("display_name")]
                if inst and e["year"] == int(w.get("publication_year") or 0):
                    e["institution"] = inst[0]
        per_topic[t["slug"]] = people
        cand_ids |= set(people)
    records = author_records(cand_ids) if cand_ids else {}
    from keep_missing import keep_missing
    before = json.loads(OUT.read_text(encoding="utf-8")).get("topics", {}) if OUT.exists() else {}
    for slug, people in per_topic.items():
        keep, seen = [], set()
        for aid, e in people.items():
            rec = records.get(aid, {})
            works_n = int(rec.get("works_count") or 0)
            if not (e["last_author"] or works_n >= min_works):
                continue                                    # most likely a student
            k = key(e["name"])
            if k in seen:
                continue
            seen.add(k)
            inst = [i.get("display_name") for i in rec.get("last_known_institutions") or [] if i.get("display_name")]
            keep.append({"name": rec.get("display_name") or e["name"],
                         "institution": inst[0] if inst else e["institution"],
                         "orcid": (rec.get("orcid") or e["orcid"] or "").replace("https://orcid.org/", ""),
                         "shared_papers": len(e["papers"]), "last_year": e["year"]})
        keep = keep_missing(f"collaborators, {slug}", before.get(slug, []), keep, key=lambda x: " ".join(key(x["name"]) or [x["name"]]),
                            wanted=lambda x: key(x["name"]) not in ours and key(x["name"]) not in hide
                            and int(x.get("last_year") or 0) >= since)
        keep.sort(key=lambda x: (-x["shared_papers"], -x["last_year"], x["name"]))
        result[slug] = keep
        print(f"{slug}: {len(keep)} collaborators from {len(topic_dois[slug])} papers")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": today.isoformat(), "topics": result}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Collaborators skipped: {e}")
        sys.exit(0)
