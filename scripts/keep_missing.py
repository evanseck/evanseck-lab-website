"""
Protects the automatic lists (publications, alumni and member papers, collaborators) from a bad day at
the free databases they come from. If an item that was on the site is suddenly not in the answer, it
stays, and comes off only when it has been missing for DAYS days in a row. data/missing.json remembers
since when. Items that are hidden or removed on purpose are not kept (the `wanted` test).
"""
import datetime
import json
import pathlib

FILE = pathlib.Path(__file__).resolve().parent.parent / "data" / "missing.json"
DAYS = 14


def keep_missing(name, old, new, key, wanted=lambda x: True):
    """`new`, plus the items of `old` that went missing less than DAYS days ago (added at the end)."""
    today = datetime.date.today()
    try:
        record = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        record = {}
    before, now, kept = record.get(name, {}), {}, []
    have = {key(x) for x in new}
    for x in old:
        k = key(x)
        if k in have or not wanted(x):
            continue
        have.add(k)
        first = before.get(k, today.isoformat())
        if (today - datetime.date.fromisoformat(first)).days < DAYS:
            kept.append(x)
            now[k] = first
    if kept:
        print(f"::warning::{name}: {len(kept)} item(s) missing from today's answer; kept on the site for now "
              f"(they come off if still missing after {DAYS} days).")
    if now != before:
        record = {**record, name: now}
        FILE.write_text(json.dumps({k: v for k, v in sorted(record.items()) if v}, indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    return list(new) + kept
