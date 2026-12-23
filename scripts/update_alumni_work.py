"""
Two drop-downs on the Publications page, from papers written without Evanseck (those are already
in the main list):
  "Collaborations by current members": current members' papers with other groups, from any year
      (data/member_work.json).
  "New work by group alumni": recent papers by past members, written after they left
      (data/alumni_work.json).

Runs every day with the other updates (.github/workflows/site.yml), or by hand:
    python scripts/update_alumni_work.py

How it finds people without guessing from names alone:
  1. Each member's file (content/people/, content/people/alumni/) gives their name (and "published_as" names).
  2. Their papers with the group (in OpenAlex) tell us which OpenAlex author profile is theirs.
     Their ORCID is used too: the "orcid:" line or ORCID link in their file, otherwise any ORCID
     recorded for them on the group's papers, otherwise ORCID's public search for their name with
     "Duquesne University" on their record, or, if no record mentions Duquesne, a name that only one
     ORCID record has (used only if exactly one record matches). ORCID links are then added to their
     People profiles automatically. A wrong match goes in "orcid_ignore" in scripts/config.json.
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
MEMBERS_OUT = ROOT / "data" / "member_work.json"
FOUND = ROOT / "data" / "orcid_found.json"          # ORCIDs found by search, and when each person was last searched
RECHECK_DAYS = 7                                    # people with no match are searched again after this many days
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


def orcid_of(meta):
    """The ORCID in a profile: an "orcid:" line, or an ORCID link under "links:"."""
    found = [str(meta.get("orcid") or "")] + [str(l.get("url") or "") for l in meta.get("links") or [] if isinstance(l, dict)]
    for o in found:
        m = re.search(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", o)
        if m:
            return m.group(0)
    return ""


def people_in(folder, skip_groups=()):
    out = []
    for f in sorted((ROOT / "content" / folder).glob("*.md")):
        if f.name.startswith("_"):
            continue
        m = re.match(r"^---\s*\n(.*?)\n---", f.read_text(encoding="utf-8").replace("\r", ""), re.S)
        try:
            meta = yaml.safe_load(m.group(1)) if m else {}
        except yaml.YAMLError:
            continue
        if not meta or not meta.get("name") or meta["name"] in SETTINGS.get("hide_people", []) or meta.get("group") in skip_groups:
            continue
        names = [meta["name"]] + list(meta.get("published_as") or [])
        out.append({"name": meta["name"], "now": str(meta.get("now") or ""), "end": meta.get("end"),
                    "keys": {k for k in map(keys, names) if k}, "orcid": orcid_of(meta)})
    return out


def alumni():
    return people_in("people/alumni")


def current_members():
    return people_in("people", skip_groups=("pi",))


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


def search_orcid(person, cache):
    """Look the person up in ORCID's public search: their name AND "Duquesne" in the education or
    employment on their ORCID record. Used only when exactly one record matches, so namesakes are
    never mixed up. Results are remembered in data/orcid_found.json."""
    name = person["name"]
    hit = cache.get(name, {})
    if hit.get("orcid") and hit["orcid"] not in SETTINGS.get("orcid_ignore", []):
        return hit["orcid"]
    if hit.get("checked", "") > (datetime.date.today() - datetime.timedelta(days=RECHECK_DAYS)).isoformat():
        return ""
    w = re.sub(r"\(.*?\)", " ", name).replace(",", " ").split()
    if len(w) < 2:
        return ""
    first, last = w[0].rstrip("."), w[-1]
    by_name = f'given-names:("{first}") AND family-name:("{last}")'
    ignore = set(SETTINGS.get("orcid_ignore", []))

    def ask(q):
        url = "https://pub.orcid.org/v3.0/expanded-search/?" + urllib.parse.urlencode({"q": q, "rows": 5})
        req = urllib.request.Request(url, headers={**UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
        hits = [x.get("orcid-id", "") for x in d.get("expanded-result") or [] if x.get("orcid-id") not in ignore]
        return d.get("num-found", 0), hits

    try:
        # 1. the name with Duquesne on the record; 2. if none has it, a name that only one ORCID record in the world has
        n, hits = ask(f'{by_name} AND affiliation-org-name:("{SETTINGS.get("orcid_affiliation", "Duquesne University")}")')
        how = "name + Duquesne"
        if n == 0:
            n, hits = ask(by_name)
            how = "only record with this name"
    except Exception as e:
        print(f"  {name}: ORCID search not reached ({e})")
        return ""
    d = {"num-found": n}
    orcid = hits[0] if n == 1 and len(hits) == 1 else ""
    cache[name] = {"orcid": orcid, "checked": datetime.date.today().isoformat()}
    if orcid:
        print(f"  {name}: ORCID {orcid} found by search ({how}); if it is the wrong person, add it to "
              f'"orcid_ignore" in scripts/config.json')
    elif d.get("num-found", 0) > 1:
        print(f"  {name}: {d['num-found']} ORCID records match; add the right one to their file")
    time.sleep(0.5)
    return orcid


ORCID_TYPES = {"journal-article", "preprint", "review", "book-chapter", "conference-paper", "letter", "data-paper"}


def group_dois():
    try:
        pubs = json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8")).get("publications", [])
    except Exception:
        return set()
    return {str(p.get("doi") or "").lower().replace("https://doi.org/", "") for p in pubs if p.get("doi")}


def orcid_works(orcid, person, start, known_dois):
    """The works listed on the person's public ORCID record (catches papers OpenAlex hasn't tied to them)."""
    try:
        req = urllib.request.Request(f"https://pub.orcid.org/v3.0/{orcid}/works", headers={**UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
    except Exception as e:
        print(f"  {person['name']}: ORCID record not read ({e})")
        return []
    out = []
    for g in d.get("group") or []:
        w = (g.get("work-summary") or [{}])[0]
        if w.get("type") not in ORCID_TYPES:
            continue
        title = (((w.get("title") or {}).get("title") or {}).get("value") or "").strip()
        ids = ((w.get("external-ids") or {}).get("external-id")) or []
        doi = next((str(i.get("external-id-value") or "").strip() for i in ids if i.get("external-id-type") == "doi"), "")
        doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi, flags=re.I).lower()
        pd = w.get("publication-date") or {}
        parts = [((pd.get(k) or {}).get("value") or "") for k in ("year", "month", "day")]
        date = "-".join(p for p in parts if p)
        if not title or (doi and doi in known_dois) or (start and date and date < start[: len(date)]):
            continue
        out.append({"person": person["name"], "now": person["now"], "title": title, "date": date,
                    "venue": ((w.get("journal-title") or {}).get("value") or ""),
                    "doi": f"https://doi.org/{doi}" if doi else "", "authors": [person["name"]], "type": w.get("type")})
    return out


def collect(people, pis, co, start_for, label, cache):
    hide = {d.lower().replace("https://doi.org/", "") for d in SETTINGS.get("hide_dois", [])}
    known = group_dois()
    found = []
    for p in people:
        ids = {aid for aid, names in co.items() if aid not in pis and any(keys(n) in p["keys"] for n in names)}
        orcids = {p["orcid"]} if p["orcid"] else orcids_from_group_papers(p)
        if not orcids:
            orcids = {o for o in [search_orcid(p, cache)] if o}
        for orcid in orcids:
            try:
                ids |= {a["id"].rsplit("/", 1)[-1] for a in get("authors", {"filter": f"orcid:{orcid}"}).get("results", [])}
            except Exception as e:
                print(f"  {p['name']}: ORCID not looked up ({e})")
        from_orcid = []
        for orcid in orcids:
            from_orcid += orcid_works(orcid, p, start_for(p), known)
        if not ids and not from_orcid:
            if label == "Member":
                print(f"  {p['name']}: no ORCID in their profile and no paper with the group yet; skipped")
            continue
        d = {"results": []}
        if ids:
            filt = f"author.id:{'|'.join(sorted(ids))},type:{TYPES}"
            if start_for(p):
                filt += f",from_publication_date:{start_for(p)}"
            try:
                d = get("works", {"filter": filt, "sort": "publication_date:desc", "per-page": 50,
                                  "select": "id,doi,display_name,publication_date,type,primary_location,authorships"})
            except Exception as e:
                print(f"  {p['name']}: papers not read ({e})")
        mine = [x for x in (work(w, p, pis) for w in d.get("results", [])) if x and x["title"]]
        have = {re.sub(r"[^a-z0-9]", "", x["title"].lower()) for x in mine} | {x["doi"].lower() for x in mine if x["doi"]}
        mine += [x for x in from_orcid if re.sub(r"[^a-z0-9]", "", x["title"].lower()) not in have
                 and (not x["doi"] or x["doi"].lower() not in have)]
        mine = [x for x in mine if x["doi"].lower().replace("https://doi.org/", "") not in hide]
        if mine:
            print(f"{label} {p['name']}: {len(mine)} paper(s)")
        found += mine
    merged = {}                       # one copy of a paper two members wrote together, naming both
    for x in found:
        k = re.sub(r"[^a-z0-9]", "", x["title"].lower())         # same title = same paper (e.g. two editions)
        if k in merged:
            if x["person"] not in merged[k]["people"]:
                merged[k]["people"].append(x["person"])
        else:
            merged[k] = dict(x, people=[x["person"]])
    return sorted(merged.values(), key=lambda x: x["date"], reverse=True)


def not_lost(path, label, papers, people, start_for):
    """Keep a paper that is suddenly missing for two weeks (keep_missing.py), as long as its author is
    still on that list, it is recent enough and it is not hidden."""
    from keep_missing import keep_missing
    try:
        old = json.loads(path.read_text(encoding="utf-8")).get("papers", [])
    except Exception:
        old = []
    who = {p["name"]: start_for(p) for p in people}
    hide = {d.lower().replace("https://doi.org/", "") for d in SETTINGS.get("hide_dois", [])}
    known = group_dois()
    title = lambda x: re.sub(r"[^a-z0-9]", "", x["title"].lower())
    bare = lambda x: x.get("doi", "").lower().replace("https://doi.org/", "")
    out = keep_missing(label, old, papers, key=title, wanted=lambda x: x["person"] in who
                       and (not who[x["person"]] or x["date"] >= who[x["person"]][: len(x["date"])])
                       and not (bare(x) and (bare(x) in hide or bare(x) in known)))
    return sorted(out, key=lambda x: x["date"], reverse=True)


def save(path, papers):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"updated": datetime.date.today().isoformat(), "papers": papers}, indent=1,
                               ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    pis = pi_ids()
    if not pis:
        print("::warning::Alumni work skipped: no OpenAlex id for the PI yet (run the publications update first).")
        return
    co = group_authorships(pis)
    since = (datetime.date.today() - datetime.timedelta(days=365 * int(SETTINGS.get("years", 3)))).isoformat()

    def after_leaving(p):             # alumni: the last few years, and only after they left
        return max(since, f"{int(p['end'])}-01-01") if str(p.get("end") or "").isdigit() else since

    try:
        cache = json.loads(FOUND.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    past, most = alumni(), int(SETTINGS.get("max", 40))
    papers = collect(past, pis, co, after_leaving, "Alumnus", cache)[:most]
    papers = not_lost(OUT, "papers by past members", papers, past, after_leaving)[:most]
    save(OUT, papers)
    print(f"Saved {len(papers)} recent papers by past members.")
    now = current_members()
    members = collect(now, pis, co, lambda p: "", "Member", cache)   # current members: any year
    members = not_lost(MEMBERS_OUT, "papers by current members", members, now, lambda p: "")
    save(MEMBERS_OUT, members)
    print(f"Saved {len(members)} papers by current members with other groups.")
    FOUND.write_text(json.dumps(dict(sorted(cache.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Alumni work skipped: {e}")
        sys.exit(0)
