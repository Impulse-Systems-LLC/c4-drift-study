#!/usr/bin/env python3
"""Apply the metadata filters and draw a random sample.

Usage: python3 scripts/sample.py N SEED > data/sample.txt
N=0 means every eligible repo. Prints the filter funnel to stderr.
The filters that need history (enough authors, model old enough) run
later, in report.py, because they need the clone.
"""
import json, os, random, re, sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.join(os.path.dirname(__file__), "..", "data")
# The study date: "active" means a commit in the year before it.
CUTOFF = datetime(2026, 12, 7, tzinfo=timezone.utc) - timedelta(days=365)
# Matched as whole words against name, description and topics.
TOY = re.compile(r"\b(demos?|examples?|samples?|tutorials?|templates?|"
                 r"workshops?|katas?|playground|courses?|training|tests?|"
                 r"poc|boilerplate|starter|exercises?|homework|learning|"
                 r"study|studies|bootcamp|assignments?)\b", re.I)
# Matched against the repo name only: repos about the modelling tool itself.
TOOL = re.compile(r"structurizr|c4|diagrams?|architecture[-_]?as[-_]?code|"
                  r"plantuml|dsl", re.I)


def main():
    n, seed = int(sys.argv[1]), int(sys.argv[2])
    rows = [json.loads(l) for l in open(f"{ROOT}/repos.jsonl")]
    funnel = [("found by search", len(rows))]

    def keep(label, pred):
        nonlocal rows
        rows = [r for r in rows if pred(r)]
        funnel.append((label, len(rows)))

    keep("still exists", lambda r: r["meta"])
    keep("not a fork, mirror, template or archived", lambda r: not (
        r["meta"]["isFork"] or r["meta"]["isMirror"]
        or r["meta"]["isTemplate"] or r["meta"]["isArchived"]))

    def text(r):
        m = r["meta"]
        topics = " ".join(t["topic"]["name"]
                          for t in m["repositoryTopics"]["nodes"])
        return f'{r["repo"]} {m["description"] or ""} {topics}'
    keep("not a demo, tutorial or tool repo", lambda r: not (
        TOY.search(text(r)) or TOOL.search(r["repo"].split("/")[1])))

    def last_commit(r):
        ref = r["meta"]["defaultBranchRef"]
        return ref and datetime.fromisoformat(
            ref["target"]["committedDate"].replace("Z", "+00:00"))
    keep("commit in the last year", lambda r: (last_commit(r) or CUTOFF) > CUTOFF)
    keep("50+ commits", lambda r:
         r["meta"]["defaultBranchRef"]["target"]["history"]["totalCount"] >= 50)

    for label, k in funnel:
        print(f"{k:6d}  {label}", file=sys.stderr)
    if not n:  # the full run: keep the funnel for report.py
        with open(f"{ROOT}/funnel-metadata.tsv", "w") as f:
            f.writelines(f"{label}\t{k}\n" for label, k in funnel)
    repos = sorted(r["repo"] for r in rows)
    if n:
        random.Random(seed).shuffle(repos)
        repos = repos[:n]
    print("\n".join(repos))


if __name__ == "__main__":
    main()
