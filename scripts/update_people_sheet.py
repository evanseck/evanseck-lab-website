"""
Reads the group's shared sheet (an Excel file on OneDrive, or a Google Sheet), so former members' jobs and the collaborators can be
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
OUT = ROOT / "data" / "people_sheet.json"
MEMBERS = {"name": "Name", "now": "Current position", "story": "More about them", "website": "Web link"}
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


def main():
    cfg = json.loads((ROOT / "scripts" / "config.json").read_text(encoding="utf-8")).get("people_sheet", {})
    link = str(cfg.get("link") or "").strip()
    if not link:
        print("No shared sheet set (people_sheet.link in scripts/config.json); nothing to do.")
        return
    google = "docs.google.com" in link
    tabs = {} if google else excel_tabs(download(link))
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for key, tab, cols in (("members", "Former members", MEMBERS), ("collaborators", "Collaborators", COLLABS)):
        try:
            rows = parse(google_tab(link, tab) if google else tabs.get(tab.lower(), []), cols)
            if not rows and data.get(key):
                raise ValueError("the tab is empty")
            data[key] = rows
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
