"""
A web link for collaborators who have none (for example, typed into the shared sheet without one).

Runs after the shared sheet is read (.github/workflows/site.yml), or by hand:
    python scripts/update_links.py
In this order, and only when exactly one person matches both the name and the institution:
  1. their ORCID, from ORCID's public search;
  2. their profile in OpenAlex (openalex.org), a free, open index of researchers: its ORCID if it has one,
     otherwise the OpenAlex page itself.
Google Scholar and ResearchGate have no public search and do not allow automatic lookups; those links have to
be typed in. A link typed in the sheet or in topic.md always wins, and a dash (-) in the sheet's "Web link"
means no link at all. A wrong match goes in "links_ignore" under "collaborators" in scripts/config.json.
Results are remembered in data/collaborator_links.json; people without a match are tried again every 14 days.
"""
import datetime
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import update_collaborators as uc  # noqa: E402

OUT = ROOT / "data" / "collaborator_links.json"
IGNORE = set(uc.SETTINGS.get("links_ignore", []))
RECHECK_DAYS = 14


def ask_orcid(first, last, place):
    q = f'given-names:("{first}") AND family-name:("{last}") AND affiliation-org-name:("{place}")'
    url = "https://pub.orcid.org/v3.0/expanded-search/?" + urllib.parse.urlencode({"q": q, "rows": 5})
    req = urllib.request.Request(url, headers={**uc.UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("expanded-result") or []


def words(name):
    return build.plain(re.sub(r"\(.*?\)", " ", str(name))).replace(".", " ").replace(",", " ").split()


def same_name(a, b):
    """Same surname, and first names that agree (an initial agrees with a name that starts with it)."""
    a, b = words(a), words(b)
    if len(a) < 2 or len(b) < 2 or a[-1] != b[-1]:
        return False
    return a[0] == b[0] or (min(len(a[0]), len(b[0])) == 1 and a[0][0] == b[0][0])


def find(name, affiliation):
    w = words(name)
    place = re.sub(r"\s*\(.*?\)", "", affiliation).strip().replace('"', "")
    if len(w) < 2 or not place:
        return "", ""
    hits = {f"https://orcid.org/{h['orcid-id']}" for h in ask_orcid(w[0], w[-1], place)
            if same_name(f"{h.get('given-names')} {h.get('family-names')}", name)} - IGNORE
    if len(hits) == 1:
        return hits.pop(), "ORCID"
    if hits:
        return "", ""                                      # several people: leave it to a person
    want = build.place_key(affiliation)
    found = []
    for a in uc.get("authors", {"search": name, "per-page": 25,
                                "select": "id,display_name,orcid,works_count,affiliations,last_known_institutions"}).get("results", []):
        places = [x.get("institution") or {} for x in a.get("affiliations") or []] + list(a.get("last_known_institutions") or [])
        url = a.get("orcid") or a["id"].replace("https://openalex.org/A", "https://openalex.org/authors/A")
        if same_name(a.get("display_name", ""), name) and want in {build.place_key(p.get("display_name")) for p in places} \
                and url not in IGNORE and int(a.get("works_count") or 0) >= 2:
            found.append((url, "ORCID, through OpenAlex" if a.get("orcid") else "OpenAlex"))
    return found[0] if len(found) == 1 else ("", "")


def main():
    known = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    today = datetime.date.today()
    keep, before = {}, json.dumps(known, sort_keys=True)
    for _, m, _, slug, _ in build.research_topics():
        for e in build.topic_collaborators(m, slug, found_links=False):
            if e["url"] or e.get("no_link"):
                continue
            k = build.link_key(e)
            hit = keep.get(k) or known.get(k)
            if hit and hit.get("url") and hit["url"] not in IGNORE:
                keep[k] = hit
                continue
            if hit and hit.get("checked", "") > (today - datetime.timedelta(days=RECHECK_DAYS)).isoformat() and not hit.get("url"):
                keep[k] = hit
                continue
            try:
                url, how = find(e["name"], e["affiliation"])
            except Exception as x:
                print(f"  {e['name']}: search not reached ({x})")
                continue
            keep[k] = {"name": e["name"], "url": url, "how": how, "checked": today.isoformat()}
            print(f"  {e['name']}: " + (f"{url} ({how})" if url else "no single match; the link has to be typed in"))
            time.sleep(0.5)
    for k, v in known.items():                              # keep links already in use (the sheet now has them typed in)
        keep.setdefault(k, v)
    if json.dumps(keep, sort_keys=True) != before:
        OUT.write_text(json.dumps(keep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Collaborators' links skipped: {e}")
        sys.exit(0)
