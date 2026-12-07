# C4 model drift study

Do teams keep their Structurizr (C4) models up to date with their code?

The first attempt (2 Nov 2026) looked at 71 repos picked from the top of two
GitHub searches and compared file dates. This redo tries to fix that:

1. **Every repo, not the top 100.** `enumerate.py` splits each search by
   file size so GitHub's 1000-result cap doesn't cut it short.
2. **Filters you can see.** `sample.py` and `report.py` print how many repos
   each filter removes (forks, demos, tool repos, inactive, solo, too young).
3. **Bots don't count.** Dependabot and friends don't make a model look old.
4. **Did the architecture change, not just the date.** `analyze.py` finds
   folders that gained a build manifest (Dockerfile, go.mod, package.json…)
   after the model's last edit, and checks whether the model changed when
   each new one appeared.
5. **A baseline.** The same measures for the README in the same repos.

## Run it

```sh
python3 scripts/enumerate.py              # data/hits.jsonl   (~30 min, rate limited)
python3 scripts/repos.py                  # data/repos.jsonl
python3 scripts/sample.py 100 1 > data/sample.txt   # 0 = every eligible repo
python3 scripts/analyze.py data/sample.txt          # data/metrics.jsonl, clones in repos/
python3 scripts/report.py > data/report.md
```

Needs `gh` logged in. Clones are history-only (`--filter=blob:none`).

## Known limits

- GitHub code search only indexes default branches and files under 384 KB,
  and its counts are approximate.
- Public repos only. Private company repos may behave differently.
- "New unit" is a proxy for "the architecture changed". A new library
  folder may not belong in a C4 model; the Dockerfile-only count is the
  stricter version.
