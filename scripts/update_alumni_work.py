"""
"New work by group alumni" on the Publications page: recent papers by past members of the group,
written after they left (papers with Evanseck are already in the main list, so they are left out).

Runs every day with the other updates (.github/workflows/site.yml), or by hand:
    python scripts/update_alumni_work.py

How it finds people without guessing from names alone:
  1. Each past member's file in content/people/alumni/ gives their name (and "published_as" names).
  2. Their papers with the group (in OpenAlex) tell us which OpenAlex author profile is theirs.
     Their ORCID is used too: the "orcid:" in their file if set, otherwise any ORCID recorded for
     them on the group's papers.
  3. Their recent papers are then looked up by that profile, not by name.
So someone who never published with the group is only found if their file has an "orcid:".
To leave someone out, add their name to "alumni_work" -> "hide_people" in scripts/config.json;
to hide one paper, add its DOI to "hide_dois".
Saves data/alumni_work.json.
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

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8"))
SETTINGS = CONFIG.get("alumni_work", {})
OUT = ROOT / "data" / "alumni_work.json"
API = "https://api.openalex.org"
UA = {"User-Agent": "evanseck-group-website (GitHub Action; alumni publications)"}
TYPES = "article|review|letter|preprint"


def get(path, params):
    params = dict(params)
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    url = f"{API}/{path}?{urllib.parse.urlencode(params, safe=':|,')}"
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


def keys(name):
    """(surname, first initial) for a name like 'Eliza A. Ruben' or 'Ruben, E. A.'."""
    name = str(name)
    if "," in name:
        last, first = name.split(",", 1)
        name = f"{first} {last}"
    w = plain(name).split()
    return (w[-1], w[0][0]) if len(w) >= 2 else None


def alumni():
    out = []
    for f in sorted((ROOT / "content" / "people" / "alumni").glob("*.md")):
        if f.name.startswith("_"):
            continue
        m = re.match(r"^---\s*\n(.*?)\n---", f.read_text(encoding="utf-8"), re.S)
        meta = yaml.safe_load(m.group(1)) if m else {}
        if not meta or not meta.get("name") or meta["name"] in SETTINGS.get("hide_people", []):
            continue
        names = [meta["name"]] + list(meta.get("published_as") or [])
        out.append({"name": meta["name"], "now": str(meta.get("now") or ""), "end": meta.get("end"),
                    "keys": {k for k in map(keys, names) if k},
                    "orcid": re.sub(r"^https?://orcid\.org/", "", str(meta.get("orcid") or "")).strip()})
    return out


def orcids_from_group_papers(person):
    """ORCIDs recorded for this person on the group's own papers (data/publications.json)."""
    try:
        pubs = json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8")).get("publications", [])
    except Exception:
        return set()
    found = set()
    for p in pubs:
        for a, o in zip(p.get("authors") or [], p.get("orcids") or []):
            if o and keys(a) in person["keys"]:
                found.add(re.sub(r"^https?://orcid\.org/", "", str(o)).strip())
    return found


def pi_ids():
    ids = list(CONFIG.get("openalex_author_ids") or [])
    try:
        ids += json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8")).get("author_ids", [])
    except Exception:
        pass
    return sorted({i.rsplit("/", 1)[-1] for i in ids if i})


def group_authorships(pis):
    """Every (OpenAlex author id, display name) on the PI's papers."""
    seen, cursor = {}, "*"
    while cursor:
        d = get("works", {"filter": f"author.id:{'|'.join(pis)}", "per-page": 200, "cursor": cursor,
                          "select": "id,authorships"})
        for w in d.get("results", []):
            for a in w.get("authorships") or []:
                au = a.get("author") or {}
                names = [au.get("display_name") or "", a.get("raw_author_name") or ""]
                if au.get("id"):
                    seen.setdefault(au["id"].rsplit("/", 1)[-1], set()).update(n for n in names if n)
        cursor = (d.get("meta") or {}).get("next_cursor")
        if not d.get("results"):
            break
    return seen


def work(w, person, pis):
    ids = {((a.get("author") or {}).get("id") or "").rsplit("/", 1)[-1] for a in w.get("authorships") or []}
    if ids & set(pis):
        return None                      # written with the group: already in the main list
    src = ((w.get("primary_location") or {}).get("source") or {})
    authors = [(a.get("author") or {}).get("display_name") or a.get("raw_author_name") or "" for a in w.get("authorships") or []]
    return {"person": person["name"], "now": person["now"], "title": re.sub(r"<[^>]+>", "", w.get("display_name") or w.get("title") or "").strip(),
            "date": w.get("publication_date") or "", "venue": src.get("display_name") or "",
            "doi": w.get("doi") or (w.get("primary_location") or {}).get("landing_page_url") or "",
            "authors": authors[:12] + (["et al."] if len(authors) > 12 else []), "type": w.get("type") or ""}


def main():
    pis = pi_ids()
    if not pis:
        print("::warning::Alumni work skipped: no OpenAlex id for the PI yet (run the publications update first).")
        return
    people = alumni()
    co = group_authorships(pis)
    since = (datetime.date.today() - datetime.timedelta(days=365 * int(SETTINGS.get("years", 3)))).isoformat()
    hide = {d.lower().replace("https://doi.org/", "") for d in SETTINGS.get("hide_dois", [])}
    found = []
    for p in people:
        ids = {aid for aid, names in co.items() if aid not in pis and any(keys(n) in p["keys"] for n in names)}
        orcids = {p["orcid"]} if p["orcid"] else orcids_from_group_papers(p)
        for orcid in orcids:
            try:
                ids |= {a["id"].rsplit("/", 1)[-1] for a in get("authors", {"filter": f"orcid:{orcid}"}).get("results", [])}
            except Exception as e:
                print(f"  {p['name']}: ORCID not looked up ({e})")
        if not ids:
            continue
        start = since
        if str(p.get("end") or "").isdigit():
            start = max(since, f"{int(p['end'])}-01-01")       # only after they left
        try:
            d = get("works", {"filter": f"author.id:{'|'.join(sorted(ids))},from_publication_date:{start},type:{TYPES}",
                              "sort": "publication_date:desc", "per-page": 25,
                              "select": "id,doi,display_name,publication_date,type,primary_location,authorships"})
        except Exception as e:
            print(f"  {p['name']}: papers not read ({e})")
            continue
        mine = [x for x in (work(w, p, pis) for w in d.get("results", [])) if x and x["title"]]
        mine = [x for x in mine if x["doi"].lower().replace("https://doi.org/", "") not in hide]
        if mine:
            print(f"{p['name']}: {len(mine)} recent paper(s)")
        found += mine
    # one copy of a paper written by two alumni together, naming both
    merged = {}
    for x in found:
        k = re.sub(r"[^a-z0-9]", "", x["title"].lower())         # same title = same paper (e.g. two editions)
        if k in merged:
            if x["person"] not in merged[k]["people"]:
                merged[k]["people"].append(x["person"])
        else:
            merged[k] = dict(x, people=[x["person"]])
    papers = sorted(merged.values(), key=lambda x: x["date"], reverse=True)[: int(SETTINGS.get("max", 40))]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": datetime.date.today().isoformat(), "papers": papers}, indent=1,
                              ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {len(papers)} recent papers by past members.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Alumni work skipped: {e}")
        sys.exit(0)
