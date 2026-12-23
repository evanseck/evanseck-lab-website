"""
Sorting the group's papers into the Research tab's subtopics, used by build.py (key papers) and
update_collaborators.py (who worked with us on each topic).

content/research/<n>-<topic>/topic.md      a broad topic (title, intro, hand-added collaborators)
content/research/<n>-<topic>/<n>-<sub>.md  its subtopics; each may list
    keywords:  words that mark a paper as belonging here (matched against titles, case ignored,
               at the start of a word: "dimer" matches "dimerizes" and "dimeric")
    papers:    DOIs that always belong here (they are listed first)
    exclude:   DOIs that never belong here
A paper goes to the subtopic whose keywords it matches most often (ties: the first subtopic).
Only papers from the last "years" years (scripts/config.json, research.years, default 12) are matched by keyword.
Papers that match no subtopic are left out and named in the build log, to be sorted by hand.
"""
import re

import yaml


def bare_doi(d):
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", str(d or "").strip(), flags=re.I).lower()


def read_front(path):
    text = path.read_text(encoding="utf-8").replace("\r", "")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        return None
    try:
        return (yaml.safe_load(m.group(1)) or {}), m.group(2)
    except yaml.YAMLError:
        return None


def load_topics(content_dir):
    topics = []
    root = content_dir / "research"
    if not root.exists():
        return topics
    for d in sorted(x for x in root.iterdir() if x.is_dir() and not x.name.startswith("_")):
        r = read_front(d / "topic.md") if (d / "topic.md").exists() else None
        if not r or not r[0].get("title"):
            continue
        subs = []
        for p in sorted(d.glob("*.md")):
            if p.name.startswith("_") or p.name == "topic.md":
                continue
            rr = read_front(p)
            if rr and rr[0].get("title") and not rr[0].get("hidden"):
                subs.append({"path": p, "meta": rr[0], "body": rr[1], "slug": re.sub(r"^\d+-", "", p.stem)})
        topics.append({"path": d / "topic.md", "meta": r[0], "body": r[1], "slug": re.sub(r"^\d+-", "", d.name),
                       "subs": subs})
    return topics


def _hits(title, words):
    """Keywords found in a title. Short ones (3 letters or fewer, e.g. "pH", "LDA") must be a whole word
    with the same capitals, so "pH" does not match "Phosphoryl"."""
    n = 0
    for w in words:
        w = str(w or "")
        if not w:
            continue
        if len(w) <= 3:
            n += bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", title))
        else:
            n += bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(w), title, re.I))
    return n


def assign(topics, pubs, is_paper, since=None):
    """{(topic slug, sub slug): [publication, ...] newest first} and the papers that matched nothing.
    since: only papers from this year on are matched by keyword (DOIs listed under papers: always count)."""
    by_doi = {bare_doi(p.get("doi")): p for p in pubs if p.get("doi")}
    out = {(t["slug"], s["slug"]): [] for t in topics for s in t["subs"]}
    pinned, excluded = {}, {}
    for t in topics:
        for s in t["subs"]:
            k = (t["slug"], s["slug"])
            excluded[k] = {bare_doi(d) for d in s["meta"].get("exclude") or []}
            for d in s["meta"].get("papers") or []:
                pinned[bare_doi(d)] = k
    unsorted = []
    for p in pubs:
        if not is_paper(p):
            continue
        d = bare_doi(p.get("doi"))
        if d in pinned:
            out[pinned[d]].append(p)
            continue
        if since and int(str(p.get("year") or 0)[:4] or 0) < since:
            continue
        best, score = None, 0
        for t in topics:
            for s in t["subs"]:
                k = (t["slug"], s["slug"])
                if d in excluded[k]:
                    continue
                h = _hits(p.get("title", ""), s["meta"].get("keywords") or [])
                if h > score:
                    best, score = k, h
        if best:
            out[best].append(p)
        else:
            unsorted.append(p)
    for k in out:
        pins = [bare_doi(d) for t in topics for s in t["subs"] if (t["slug"], s["slug"]) == k
                for d in s["meta"].get("papers") or []]
        out[k].sort(key=lambda p: (bare_doi(p.get("doi")) not in pins, -(int(str(p.get("year") or 0)[:4] or 0))))
    # pinned DOIs that are not (yet) in the publication list still count
    for d, k in pinned.items():
        if d not in by_doi:
            out[k].insert(0, {"doi": "https://doi.org/" + d, "title": "", "venue": "", "year": ""})
    return out, unsorted
