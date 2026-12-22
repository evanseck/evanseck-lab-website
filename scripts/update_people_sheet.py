"""
Reads the group's Google Sheet, so former members' jobs and the collaborators can be
updated without GitHub.

Runs a few times a day (.github/workflows/site.yml), or by hand:
    python scripts/update_people_sheet.py
The sheet has two tabs whose names and first-row headings must stay as they are:
  Former members:  Name | Year | Current position | More about them | Web link
  Collaborators:   Show on website | Research area | Name | Affiliation | Web link
Rules:
  - A filled cell replaces what the site has; an empty cell changes nothing; a dash (-) clears it.
  - Collaborators: Yes shows the person, No hides them, also when they are found automatically.
  - If the sheet cannot be read, or a tab looks wrong, the last good copy is kept.
Setting: "people_sheet" > "id" in scripts/config.json (the long code in the sheet's address).
The sheet must be shared as "Anyone with the link: Viewer". Saves data/people_sheet.json.
"""
import csv
import io
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "people_sheet.json"
MEMBERS = {"name": "Name", "now": "Current position", "story": "More about them", "website": "Web link"}
COLLABS = {"show": "Show on website", "area": "Research area", "name": "Name",
           "affiliation": "Affiliation", "url": "Web link"}


def sheet_id(value):
    m = re.search(r"/d/([\w-]{20,})", str(value))          # the whole address works too
    return m.group(1) if m else str(value).strip()


def fetch(sid, tab):
    q = urllib.parse.urlencode({"tqx": "out:csv", "headers": 1, "sheet": tab})
    req = urllib.request.Request(f"https://docs.google.com/spreadsheets/d/{sid}/gviz/tq?{q}",
                                 headers={"User-Agent": "evanseck-group-website (GitHub Action)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8")


def parse(text, columns, limit=2000):
    rows = list(csv.reader(io.StringIO(text)))
    head = [h.strip().lower() for h in rows[0]] if rows else []
    missing = [c for c in columns.values() if c.lower() not in head]
    if missing:
        raise ValueError(f"heading(s) not found: {', '.join(missing)} (is the sheet shared with 'Anyone with the link'?)")
    at = {k: head.index(c.lower()) for k, c in columns.items()}
    out = []
    for r in rows[1:]:
        e = {k: (r[i].strip()[:limit] if i < len(r) else "") for k, i in at.items()}
        if e["name"]:
            out.append(e)
    return out


def main():
    cfg = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8")).get("people_sheet", {})
    sid = sheet_id(cfg.get("id") or "")
    if not sid:
        print("No Google Sheet set (people_sheet.id in scripts/config.json); nothing to do.")
        return
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for key, tab, cols in (("members", "Former members", MEMBERS), ("collaborators", "Collaborators", COLLABS)):
        try:
            rows = parse(fetch(sid, tab), cols)
            if not rows and data.get(key):
                raise ValueError("the tab is empty")
            data[key] = rows
            print(f"{tab}: {len(rows)} rows")
        except Exception as e:
            print(f"::warning::Google Sheet, tab '{tab}': {e}. The last good copy is kept.")
    if data:
        OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site build over this
        print(f"::warning::Google Sheet skipped: {e}")
        sys.exit(0)
