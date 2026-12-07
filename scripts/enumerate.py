#!/usr/bin/env python3
"""Find every Structurizr DSL file GitHub code search will show.

Code search returns at most 1000 results per query, so each query is split
by file size until every slice holds under 1000 hits.

Output: data/hits.jsonl, one line per (repo, path).
Usage: python3 scripts/enumerate.py
"""
import json, os, subprocess, sys, time, urllib.parse, urllib.request

QUERIES = [
    "filename:workspace.dsl",
    "extension:dsl softwareSystem",
]
MAX_SIZE = 400_000  # code search skips files over 384 KB
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "hits.jsonl")
TOKEN = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
_last = [0.0]


def search(q, page):
    # Code search allows 10 requests a minute.
    wait = 6.5 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    url = "https://api.github.com/search/code?" + urllib.parse.urlencode(
        {"q": q, "per_page": 100, "page": page})
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "c4-drift-study"})
    for attempt in range(6):
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 502, 503):
                time.sleep(30 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"gave up on {q} page {page}")


def collect(base, lo, hi, out, seen):
    q = f"{base} size:{lo}..{hi}"
    first = search(q, 1)
    total = first["total_count"]
    if total >= 1000 and hi - lo > 1:
        mid = (lo + hi) // 2
        collect(base, lo, mid, out, seen)
        collect(base, mid + 1, hi, out, seen)
        return
    print(f"{q}: {total}", file=sys.stderr)
    page, items = 1, first["items"]
    while True:
        for it in items:
            key = (it["repository"]["full_name"], it["path"])
            if key in seen:
                continue
            seen.add(key)
            out.write(json.dumps({"repo": key[0], "path": key[1],
                                  "query": base}) + "\n")
        out.flush()
        if len(items) < 100 or page * 100 >= min(total, 1000):
            break
        page += 1
        items = search(q, page)["items"]


def main():
    seen = set()
    if os.path.exists(OUT):
        for line in open(OUT):
            d = json.loads(line)
            seen.add((d["repo"], d["path"]))
    with open(OUT, "a") as out:
        for base in QUERIES:
            collect(base, 0, MAX_SIZE, out, seen)
    print(f"{len(seen)} files", file=sys.stderr)


if __name__ == "__main__":
    main()
