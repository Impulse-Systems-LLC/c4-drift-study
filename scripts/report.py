#!/usr/bin/env python3
"""Turn data/metrics.jsonl into the findings, with 95% bootstrap ranges.

Usage: python3 scripts/report.py [data/metrics.jsonl] > data/report.md
"""
import json, os, random, statistics, sys

DAY = 86400
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(__file__), "..", "data", "metrics.jsonl")
rows = [json.loads(l) for l in open(path)]

# Steps from sample.py (metadata only) come first; the last of them is
# the set analyze.py measured.
meta_funnel = os.path.join(os.path.dirname(path), "funnel-metadata.tsv")
funnel = []
if os.path.exists(meta_funnel):
    for line in open(meta_funnel):
        label, k = line.rstrip("\n").split("\t")
        funnel.append((label, int(k)))
if not funnel or funnel[-1][1] != len(rows):
    funnel.append(("measured", len(rows)))


def keep(label, pred):
    global rows
    rows = [r for r in rows if pred(r)]
    funnel.append((label, len(rows)))


keep("cloned without error", lambda r: "error" not in r)
keep("has a model in its history", lambda r: r["model_first"])
keep("model still in the repo", lambda r: r["dsl_files_head"] > 0)
keep("2+ human authors", lambda r: r["authors"] >= 2)
keep("50+ human code commits", lambda r: r["code_commits"] >= 50)
keep("human code commit in the last year", lambda r:
     r["last_code_commit"] > r["measured_at"] - 365 * DAY)
keep("model created 6+ months before the latest code", lambda r:
     r["last_code_commit"] - r["model_first"] >= 182 * DAY)
keep("model is under half the commits (not a docs-only repo)", lambda r:
     r["model_share"] < 0.5)
EXCLUDE = {}
for line in open(os.path.join(os.path.dirname(path), "exclude.tsv")):
    if line.strip() and not line.startswith("#"):
        repo, reason = line.rstrip("\n").split("\t")[:2]
        EXCLUDE[repo] = reason
for reason in sorted(set(EXCLUDE.values())):
    keep(f"hand check removed: {reason}",
         lambda r, reason=reason: EXCLUDE.get(r["repo"]) != reason)


def boot(values, stat, n=2000, seed=7):
    rnd = random.Random(seed)
    est = stat(values)
    sims = sorted(stat([rnd.choice(values) for _ in values]) for _ in range(n))
    return est, sims[int(n * 0.025)], sims[int(n * 0.975)]


def share(pred):
    vals = [1 if pred(r) else 0 for r in rows]
    est, lo, hi = boot(vals, lambda v: sum(v) / len(v))
    k = sum(vals)
    return f"{est:.0%} ({k}/{len(vals)}; range {lo:.0%}–{hi:.0%})"


def median(get):
    vals = [get(r) for r in rows]
    est, lo, hi = boot(vals, statistics.median)
    return f"{est:,.0f} (range {lo:,.0f}–{hi:,.0f})"


def age(r, key):
    return (r["last_code_commit"] - r[key]) / DAY


out = ["# C4 model drift: findings", "", "## Which repos count", ""]
out += [f"| {label} | {k} |" if i else f"| Step | Repos |\n|---|---|\n| {label} | {k} |"
        for i, (label, k) in enumerate(funnel)]
n = len(rows)
if n < 5:
    print("\n".join(out + ["", f"Only {n} repos left; no findings."]))
    sys.exit()

births = sum(r["units_born_since_model_created"] for r in rows)
with_model = sum(r["units_born_with_model_change"] for r in rows)
grew = [r for r in rows if r["units_born_since_model_created"]]

out += ["", "## Age (the old measure)", "",
        f"- Model last edited 1+ year before the latest code commit: "
        f"{share(lambda r: age(r, 'model_last') > 365)}",
        f"- Median days between the model's last edit and the latest code: "
        f"{median(lambda r: age(r, 'model_last'))}",
        f"- Median human code commits since the model's last edit: "
        f"{median(lambda r: r['code_commits_after_model'])}",
        "", "## Did the architecture change after the model stopped?", "",
        f"- A new unit (service, job or library folder) appeared after the "
        f"model's last edit: {share(lambda r: r['units_born_after_model'] > 0)}",
        f"- A new deployed unit (Dockerfile, Helm chart, serverless) appeared "
        f"after the model's last edit: "
        f"{share(lambda r: r['docker_units_born_after_model'] > 0)}",
        f"- A unit was removed after the model's last edit: "
        f"{share(lambda r: r['units_removed_after_model'] > 0)}",
        f"- Repos that grew a unit after creating a model: {len(grew)}"]
saved = rows
rows = grew
out += [f"  - of those, the model changed (14 days before to 30 after) for "
        f"none of the new units: "
        f"{share(lambda r: r['units_born_with_model_change'] == 0)}",
        f"  - for at least half of them: "
        f"{share(lambda r: r['units_born_with_model_change'] * 2 >= r['units_born_since_model_created'])}",
        f"  - for every one: "
        f"{share(lambda r: r['units_born_with_model_change'] == r['units_born_since_model_created'])}"]
rows = saved
out += [
        "", "## Who and when", "",
        f"- Only one person ever edited the model: "
        f"{share(lambda r: r['model_authors'] == 1)}",
        f"- All model edits happened within 30 days of its creation: "
        f"{share(lambda r: r['model_last'] - r['model_first'] <= 30 * DAY)}",
        f"- Median model edits: {median(lambda r: r['model_commits'])}",
        "", "## Baseline: the README in the same repos", ""]
has_readme = [r for r in rows if r["readme_last"]]
saved = rows
rows = has_readme
out += [f"- Repos with a root README: {len(rows)}",
        f"- README last edited 1+ year before the latest code: "
        f"{share(lambda r: age(r, 'readme_last') > 365)}",
        f"- New deployed unit after the README's last edit: "
        f"{share(lambda r: r['docker_units_born_after_readme'] > 0)}",
        f"- Model older than the README: "
        f"{share(lambda r: r['model_last'] < r['readme_last'])}"]
rows = saved
print("\n".join(out))
