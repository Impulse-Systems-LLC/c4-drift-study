# C4 model drift: findings

## Which repos count

| Step | Repos |
|---|---|
| found by search | 2057 |
| still exists | 2057 |
| not a fork, mirror, template or archived | 2035 |
| not a demo, tutorial or tool repo | 1624 |
| commit in the last year | 1140 |
| 50+ commits | 741 |
| cloned without error | 741 |
| has a model in its history | 732 |
| model still in the repo | 731 |
| 2+ human authors | 588 |
| 50+ human code commits | 441 |
| human code commit in the last year | 435 |
| model created 6+ months before the latest code | 145 |
| model is under half the commits (not a docs-only repo) | 145 |
| hand check removed: demo, course, notes or personal site | 123 |
| hand check removed: fork or copy | 114 |
| hand check removed: modelling tool or test data | 94 |
| hand check removed: not a Structurizr model | 93 |

## Age (the old measure)

- Model last edited 1+ year before the latest code commit: 52% (48/93; range 41%–61%)
- Median days between the model's last edit and the latest code: 454 (range 264–524)
- Median human code commits since the model's last edit: 134 (range 82–217)

## Did the architecture change after the model stopped?

- A new unit (service, job or library folder) appeared after the model's last edit: 43% (40/93; range 33%–53%)
- A new deployed unit (Dockerfile, Helm chart, serverless) appeared after the model's last edit: 25% (23/93; range 16%–34%)
- A unit was removed after the model's last edit: 25% (23/93; range 16%–33%)
- Repos that grew a unit after creating a model: 64
  - of those, the model changed (14 days before to 30 after) for none of the new units: 39% (25/64; range 28%–52%)
  - for at least half of them: 44% (28/64; range 31%–56%)
  - for every one: 23% (15/64; range 12%–34%)

## Who and when

- Only one person ever edited the model: 60% (56/93; range 51%–70%)
- All model edits happened within 30 days of its creation: 39% (36/93; range 28%–48%)
- Median model edits: 3 (range 2–4)

## Baseline: the README in the same repos

- Repos with a root README: 93
- README last edited 1+ year before the latest code: 20% (19/93; range 13%–29%)
- New deployed unit after the README's last edit: 10% (9/93; range 4%–16%)
- Model older than the README: 68% (63/93; range 58%–76%)
