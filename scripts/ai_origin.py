#!/usr/bin/env python3
"""When was each model created, and was that commit signed by an AI tool?

Sample: active team repos from data/metrics.jsonl (2+ human authors, 50+
human code commits, human code commit in the last year, model still there,
not a docs-only repo), minus the hand-checked exclusions, minus repos whose
.dsl files all sit in test/example/fixture/template folders or that hold
more than 20 .dsl files (tools and generated sets). No model-age filter:
this counts new models too.

Usage: python3 scripts/ai_origin.py
"""
import json, os, re, subprocess, datetime as dt
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DAY = 86400
AI = re.compile(r"co-authored-by:.*(claude|anthropic|copilot|cursor|codex|"
                r"openai|gemini|devin|aider|windsurf|junie|amp)|"
                r"generated with \[?claude|🤖|claude code|copilot", re.I)
FIX = re.compile(r"(^|/)(tests?|__tests__|e2e|examples?|samples?|fixtures?|"
                 r"testdata|templates?|demo|archetypes?)(/|$)", re.I)


def git(path, *args):
    return subprocess.run(["git", "-C", path, *args], capture_output=True,
                          text=True, errors="replace").stdout


excluded = {l.split("\t")[0] for l in open(f"{ROOT}/data/exclude.tsv")
            if l.strip() and not l.startswith("#")}
rows = [json.loads(l) for l in open(f"{ROOT}/data/metrics.jsonl")]
rows = [r for r in rows if "error" not in r and r["model_first"]
        and r["dsl_files_head"] > 0 and r["authors"] >= 2
        and r["code_commits"] >= 50
        and r["last_code_commit"] > r["measured_at"] - 365 * DAY
        and r["model_share"] < 0.5 and r["repo"] not in excluded]

made, signed, screened = Counter(), Counter(), 0
for r in rows:
    path = f"{ROOT}/repos/{r['repo'].replace('/', '__')}"
    dsl = [f for f in git(path, "ls-tree", "-r", "--name-only",
                          "HEAD").splitlines() if f.endswith(".dsl")]
    if not dsl or len(dsl) > 20 or all(FIX.search(f) for f in dsl):
        screened += 1
        continue
    log = git(path, "log", "--reverse", "--diff-filter=A",
              "--format=%x1e%at%x1f%B", "--", "*.dsl").split("\x1e")[1:]
    if not log:
        continue
    at, body = log[0].split("\x1f", 1)
    year = dt.date.fromtimestamp(int(at)).year
    key = "2021-2024" if year <= 2024 else str(year)
    made[key] += 1
    signed[key] += bool(AI.search(body))

print(f"{len(rows)} active team repos after hand-check exclusions; "
      f"{screened} removed by the fixture screen")
print("| Year the model was created | Models | Signed by an AI tool |")
print("|---|---|---|")
for k in sorted(made):
    print(f"| {k} | {made[k]} | {signed[k]} ({signed[k] / made[k]:.0%}) |")
