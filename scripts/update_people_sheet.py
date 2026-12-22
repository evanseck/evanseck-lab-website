"""
Reads the group's shared sheet (a Google Sheet, or an Excel file on OneDrive), so former members' jobs,
graduations and the collaborators can be updated without GitHub.

Runs a few times a day (.github/workflows/site.yml), or by hand:
    python scripts/update_people_sheet.py
The sheet has three tabs whose names and first-row headings must stay as they are:
  Current members: Name | Role now | Degree | Year finished | Current position
  Former members:  Name | Degree and year | Current position | More about them | Web link
  Collaborators:   Show on website | Research area | Name | Affiliation | Web link
Rules:
  - The newest change wins, whether it was made in the sheet or in the files here. When both changed
    since the last run, the sheet wins. An empty cell changes nothing; a dash (-) clears the entry.
  - Current members: with a degree and a year, the person's file moves to content/people/alumni.
    Emptying both again moves it back (only for people who were moved this way).
  - Collaborators: Yes shows the person, No hides them, also when they are found automatically.
  - If the sheet cannot be read, or a tab looks wrong, the last good copy is kept.
The other direction (website to sheet) is done by a script inside the Google Sheet: tools/people-sheet/sync.gs.
Setting: "people_sheet" > "link" in scripts/config.json: a link that lets anyone VIEW the file
(never a link that can edit: this repository is public). Saves data/people_sheet.json.
"""
import csv
import http.cookiejar
import io
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402

OUT = ROOT / "data" / "people_sheet.json"
MEMBERS = {"name": "Name", "now": "Current position", "story": "More about them", "website": "Web link"}
CURRENT = {"name": "Name", "degree": "Degree", "year": "Year finished", "now": "Current position"}
DEGREES = {"phd": "PhD", "ms": "MS", "bs": "BS", "postdoc": "Postdoc"}
MOVED = "moved_by_sheet"
COLLABS = {"show": "Show on website", "area": "Research area", "name": "Name",
           "affiliation": "Affiliation", "url": "Web link"}


UA = {"User-Agent": "Mozilla/5.0 (compatible; evanseck-group-website; GitHub Action)"}


def google_tab(link, tab):
    """One tab of a Google Sheet, as rows."""
    sid = re.search(r"/d/([\w-]{20,})", link).group(1)
    q = urllib.parse.urlencode({"tqx": "out:csv", "headers": 1, "sheet": tab})
    req = urllib.request.Request(f"https://docs.google.com/spreadsheets/d/{sid}/gviz/tq?{q}", headers=UA)
    with urllib.request.urlopen(req, timeout=40) as r:
        return list(csv.reader(io.StringIO(r.read().decode("utf-8"))))


def download(link):
    """The Excel file behind a OneDrive or SharePoint view link."""
    parts = urllib.parse.urlsplit(link)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k not in ("web", "download")] + [("download", "1")]
    url = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q), fragment=""))
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    with opener.open(urllib.request.Request(url, headers=UA), timeout=60) as r:
        body = r.read(20_000_000)
    if not body.startswith(b"PK"):                         # every .xlsx file starts with these letters
        raise ValueError("the link did not give an Excel file; does it open without signing in, "
                         "and has it expired?")
    return body


def excel_tabs(body):
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    return {w.title.strip().lower(): [["" if v is None else str(v) for v in r] for r in w.iter_rows(values_only=True)]
            for w in wb.worksheets}


def parse(rows, columns, limit=2000):
    head = [h.strip().lower() for h in rows[0]] if rows else []
    missing = [c for c in columns.values() if c.lower() not in head]
    if missing:
        raise ValueError(f"heading(s) not found: {', '.join(missing)}")
    at = {k: head.index(c.lower()) for k, c in columns.items()}
    out = []
    for r in rows[1:]:
        e = {k: (r[i].strip()[:limit] if i < len(r) else "") for k, i in at.items()}
        if e["name"]:
            out.append(e)
    return out


def with_base(key, rows, before):
    """Remember, for every cell, what the files said when the cell last changed (see scripts/build.py)."""
    if key == "members":
        here = {build.sheet_name(m["name"]): build.member_values(m, b) for _, m, b in build.items("people/alumni") if m.get("name")}
        old = {build.sheet_name(r["name"]): r for r in before}
        for r in rows:
            k = build.sheet_name(r["name"])
            now, prev = here.get(k, {}), old.get(k, {})
            r["base"] = {f: prev["base"][f] if prev and prev.get(f) == r[f] and f in prev.get("base", {}) else now.get(f, "")
                         for f in ("now", "story", "website")}
    elif key == "collaborators":
        here = {slug: build.collaborators_here(m, slug) for _, m, _, slug, _ in build.research_topics()}
        old = {(build.collab_key(r["name"]), r["area"].lower()): r for r in before}
        for r in rows:
            k = build.collab_key(r["name"])
            prev = old.get((k, r["area"].lower()))
            same = prev and "base" in prev and all(prev.get(f) == r[f] for f in COLLABS)
            r["base"] = prev["base"] if same else {slug: c[k] for slug, c in here.items() if k in c}
    return rows


def set_front(text, values):
    """The profile's text with these front-matter lines replaced (None removes the line)."""
    m = re.match(r"^(---\r?\n)(.*?)(\r?\n---\r?\n?.*)$", text, re.S)
    if not m:
        raise ValueError("no front matter")
    lines = [x for x in m.group(2).splitlines() if x.split(":", 1)[0] not in values]
    lines += [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in values.items() if v is not None]
    return m.group(1) + "\n".join(lines) + m.group(3)


def move_graduates(rows):
    people = {build.sheet_name(m["name"]): (p, m) for p, m, _ in build.items("people") if m.get("name")}
    past = {build.sheet_name(m["name"]): (p, m) for p, m, _ in build.items("people/alumni") if m.get("name")}
    folder = ROOT / "content" / "people"
    for r in rows:
        k = build.sheet_name(r["name"])
        degree = DEGREES.get(re.sub(r"[^a-z]", "", r["degree"].lower()))
        year = re.fullmatch(r"((?:19|20)\d\d)(\.0)?", r["year"])
        if k in people and degree and year:
            p, m = people[k]
            to = folder / "alumni" / p.name
            if str(m.get("group", "")).strip().lower() == "pi" or k in past or to.exists():
                continue
            values = {"degree": degree, "end": int(year.group(1)), MOVED: True}
            if r["now"] not in ("", "-"):
                values["now"] = r["now"]
            to.write_text(set_front(p.read_text(encoding="utf-8"), values), encoding="utf-8")
            p.unlink()
            print(f"{r['name']} moved to Past members ({degree} {year.group(1)})")
        elif k in past and past[k][1].get(MOVED) and not r["degree"] and not r["year"]:
            p, _ = past[k]
            if not (folder / p.name).exists():
                (folder / p.name).write_text(set_front(p.read_text(encoding="utf-8"),
                                             {"degree": None, "end": None, "now": None, MOVED: None}), encoding="utf-8")
                p.unlink()
                print(f"{r['name']} moved back to the current members")


def main():
    cfg = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8")).get("people_sheet", {})
    link = str(cfg.get("link") or "").strip()
    if not link:
        print("No shared sheet set (people_sheet.link in scripts/config.json); nothing to do.")
        return
    google = "docs.google.com" in link
    tabs = {} if google else excel_tabs(download(link))
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for key, tab, cols in (("current", "Current members", CURRENT), ("members", "Former members", MEMBERS),
                           ("collaborators", "Collaborators", COLLABS)):
        try:
            rows = parse(google_tab(link, tab) if google else tabs.get(tab.lower(), []), cols)
            if key == "current":
                move_graduates(rows)
            else:
                if not rows and data.get(key):
                    raise ValueError("the tab is empty")
                data[key] = with_base(key, rows, data.get(key) or [])
            print(f"{tab}: {len(rows)} rows")
        except Exception as e:
            print(f"::warning::Shared sheet, tab '{tab}': {e}. The last good copy is kept.")
    if data:
        OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Shared sheet skipped, the last good copy is kept: {e}")
        sys.exit(0)
