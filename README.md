# C4 model drift study

Do teams keep their Structurizr (C4) models up to date with their code?

This repo holds the scripts and data behind the blog post
"In half of 93 active team repos, the C4 model hasn't changed in a year".
Everything in the post can be rebuilt from what is here.

## Findings in short

The data was collected on 7 December 2026. Of 93 active team repos that keep a
Structurizr model:

- In 52% (range 41–61%), the model was last edited more than a year before the
  latest code commit. The README in the same repos was that stale in 20%.
- In 25% (range 16–34%), a new deployed unit (a folder with a Dockerfile, Helm
  chart or serverless config) appeared after the model's last edit.
- In 60% (range 51–70%), only one person ever edited the model.
- In 39% (range 28–48%), every model edit happened within 30 days of its creation.

Model creation has jumped in 2026, and about one in six of this year's new
models came from a commit signed by an AI tool. See `data/ai_origin.md`.

The ranges are 95% bootstrap intervals. The full numbers are in
[`data/report.md`](data/report.md).

## How it works

1. **Find every model.** `enumerate.py` searches GitHub code for
   `filename:workspace.dsl` and for `.dsl` files containing `softwareSystem`.
   GitHub returns at most 1,000 results per query, so the script splits each
   query by file size until every slice fits. Result: 6,250 files in 2,057 repos.
2. **Filter by metadata.** `repos.py` fetches each repo's details, and
   `sample.py` drops forks, mirrors, templates and archived repos, repos whose
   name, description or topics mark them as demos, tutorials or modelling
   tools, repos with no commit in the year before the study date, and repos with
   fewer than 50 commits.
3. **Measure from git history.** `analyze.py` clones each remaining repo, one
   at a time and history only (`--filter=blob:none`), and measures:
   - when the model was created and last edited, and by how many people;
   - how many human code commits came after the last model edit;
   - whether new **units** appeared after it. A unit is a folder that gains a
     build manifest (Dockerfile, `go.mod`, `package.json`, `pom.xml`...).
     A **deployed unit** is the stricter version: a Dockerfile, Helm chart or
     serverless config;
   - for each new unit, whether the model changed between 14 days before and
     30 days after it appeared;
   - the same measures for the root README, as a baseline.

   Commits by bots (Dependabot, Renovate, GitHub Actions and similar) are
   ignored throughout. The definitions are at the top of `analyze.py`.
4. **Filter by history, then by hand.** `report.py` keeps repos with 2+ human
   authors, 50+ human code commits, a human code commit in the last year, and
   a model created at least 6 months before the latest code. It drops repos
   where model edits are half or more of all commits, since those are
   docs-only repos. It then removes the repos listed in `data/exclude.tsv`.
5. **AI origin.** `ai_origin.py` looks at the commit that added each repo's
   first `.dsl` file and checks it for a `Co-Authored-By` line or other
   signature from an AI tool.

### The hand check

After the automatic filters, 145 repos were left. I read each one and removed
52 whose `.dsl` file does not model the repo's own system. They fall into four
groups:

- tools that ship sample or test `.dsl` files;
- forks and copies GitHub doesn't flag as forks;
- courses, notes and personal sites;
- one file that wasn't Structurizr at all.

Each removed repo and its reason is in `data/exclude.tsv`. If you disagree with
a call, delete its line and rerun `report.py`.

## Run it

You need Python 3.10+ (standard library only), `git`, and the GitHub CLI
(`gh`) logged in.

To rebuild the report from the data in this repo (no network needed):

```sh
python3 scripts/report.py > data/report.md
```

To redo the whole study from scratch (results will differ, since GitHub has moved on):

```sh
python3 scripts/enumerate.py                        # data/hits.jsonl, ~30 min (rate limited)
python3 scripts/repos.py                            # data/repos.jsonl
python3 scripts/sample.py 0 1 > data/eligible.txt   # every eligible repo
python3 scripts/analyze.py data/eligible.txt        # data/metrics.jsonl, ~1 hour, ~1.6 GB of clones in repos/
python3 scripts/report.py > data/report.md
python3 scripts/ai_origin.py > data/ai_origin.md    # needs the clones in repos/
```

Change the study date in `sample.py` (`CUTOFF`) if you rerun it. `sample.py 100 1`
draws the 100-repo pilot sample in `data/sample.txt`.

## Data files

| File | What it holds |
|---|---|
| `data/hits.jsonl` | Every code search hit: repo, file path, query |
| `data/repos.jsonl` | GitHub metadata for each repo found |
| `data/funnel-metadata.tsv` | How many repos each metadata filter kept |
| `data/eligible.txt` | The 741 repos that were measured |
| `data/sample.txt` | The 100-repo pilot sample |
| `data/metrics.jsonl` | One row of measures per measured repo (fields defined in `analyze.py`; times are Unix seconds) |
| `data/exclude.tsv` | The hand check: removed repos and why |
| `data/report.md` | The findings |
| `data/ai_origin.md` | Models created per year, and how many were AI-signed |
| `data/enumerate.log` | Hit counts for each search slice |

## What this doesn't show

- It covers public GitHub only. Private company repos may do better or worse.
- Code search only indexes default branches and files under 384 KB, and its
  counts are approximate.
- "New unit" is a proxy for "the architecture changed". It misses changes that
  don't add a manifest, and counts some folders that don't belong in a C4 model.
- The 30-day window for "the model changed with the new unit" is a judgment
  call. A team that updates its model in a quarterly batch looks worse than it is.
- The AI share is a minimum, because many tools don't sign commits. Models that
  were later deleted are missing, which shrinks the older years.

## Licence

The code is under the MIT licence (`LICENSE`). The data in `data/` is under
CC BY 4.0 (`data/LICENSE`): reuse it freely, with credit to this study.
