#!/usr/bin/env python3
"""Clone each repo (history only, no old file contents) and measure drift.

Usage: python3 scripts/analyze.py data/sample.txt
Reads one owner/name per line. Appends to data/metrics.jsonl; re-running
skips repos already measured. Runs one clone at a time on purpose.

Words used below:
  human commit  - a commit whose author is not a bot.
  model file    - any *.dsl file, plus files a .dsl at HEAD !includes.
  code commit   - a human commit that touches at least one code path
                  (not docs, not lockfiles, not CI config, not the model).
  unit          - a folder holding a build manifest (Dockerfile, go.mod,
                  package.json, pom.xml, ...). A new unit is a rough sign
                  the architecture grew: a new service, job or library.
  docker unit   - a folder holding a Dockerfile, Helm chart or serverless
                  config: something that is deployed, not just built.
"""
import json, os, re, shutil, subprocess, sys, time
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CLONES = f"{ROOT}/repos"
OUT = f"{ROOT}/data/metrics.jsonl"
DAY = 86400

BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|snyk-bot|"
                 r"greenkeeper|pre-commit-ci|mergify|semantic-release|"
                 r"allcontributors|imgbot|^noreply@github\.com$|"
                 r"action@github\.com|azure-pipelines|gitlab-bot", re.I)
NON_CODE = re.compile(
    r"(^|/)(docs?|documentation|\.github|\.gitlab|\.circleci|adr|adrs)/|"
    r"\.(md|mdx|rst|txt|adoc|png|jpe?g|gif|svg|ico|pdf|dsl|puml|drawio)$|"
    r"(^|/)(LICENSE|NOTICE|CHANGELOG|CODEOWNERS|\.gitignore|"
    r"\.gitattributes|\.editorconfig)[^/]*$|"
    r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|"
    r"go\.sum|Cargo\.lock|poetry\.lock|Gemfile\.lock|composer\.lock|"
    r"uv\.lock|Pipfile\.lock|packages\.lock\.json)$|"
    r"(^|/)workspace\.json$", re.I)
MANIFEST = re.compile(
    r"^(Dockerfile.*|go\.mod|Cargo\.toml|pom\.xml|build\.gradle(\.kts)?|"
    r"pyproject\.toml|setup\.py|package\.json|.+\.csproj|Chart\.yaml|"
    r"serverless\.ya?ml|mix\.exs|Gemfile)$")
DEPLOY = re.compile(r"^(Dockerfile.*|Chart\.yaml|serverless\.ya?ml)$")
SKIP_DIR = re.compile(
    r"(^|/)(tests?|__tests__|e2e|examples?|samples?|fixtures?|mocks?|"
    r"node_modules|vendor|third_party|\.github|docs?|demo|testdata|"
    r"templates?)(/|$)", re.I)
INCLUDE = re.compile(r"^\s*!include\s+(\S+)", re.M)


def git(path, *args, check=True):
    p = subprocess.run(["git", "-C", path, *args], capture_output=True,
                       text=True, errors="replace")
    if check and p.returncode:
        raise RuntimeError(p.stderr.strip()[:300])
    return p.stdout


def clone(repo):
    dest = f"{CLONES}/{repo.replace('/', '__')}"
    if not os.path.exists(f"{dest}/.git") and not os.path.exists(f"{dest}/HEAD"):
        shutil.rmtree(dest, ignore_errors=True)
        p = subprocess.run(
            ["git", "clone", "-q", "--filter=blob:none", "--no-checkout",
             "--single-branch", f"https://github.com/{repo}.git", dest],
            capture_output=True, text=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=1800)
        if p.returncode:
            raise RuntimeError("clone: " + p.stderr.strip()[:300])
    return dest


def read_log(path):
    """Every non-merge commit, oldest first, with its added/deleted/changed
    paths. --no-renames: rename detection would download old file contents."""
    raw = git(path, "log", "--no-merges", "--no-renames", "--reverse",
              "--format=\x1e%H\x1f%at\x1f%an\x1f%ae", "--name-status", "HEAD")
    commits = []
    for chunk in raw.split("\x1e")[1:]:
        head, _, body = chunk.partition("\n")
        sha, at, an, ae = head.split("\x1f")
        files = []
        for line in body.splitlines():
            if "\t" in line:
                st, _, p = line.partition("\t")
                files.append((st[0], p))
        commits.append({"sha": sha, "t": int(at), "author": ae.lower() or an,
                        "bot": bool(BOT.search(an) or BOT.search(ae)),
                        "files": files})
    return commits


def include_targets(path, dsl_files):
    """Non-.dsl files that the model at HEAD pulls in with !include."""
    found = set()
    for f in dsl_files:
        try:
            text = git(path, "show", f"HEAD:{f}")
        except RuntimeError:
            continue
        for inc in INCLUDE.findall(text):
            if inc.startswith("http"):
                continue
            full = os.path.normpath(os.path.join(os.path.dirname(f), inc))
            if not full.endswith(".dsl"):
                found.add(full)
    return found


def last_touch(commits, pred):
    ts = [c["t"] for c in commits if any(pred(p) for _, p in c["files"])]
    return (min(ts), max(ts), len(ts)) if ts else (None, None, 0)


def unit_events(commits):
    """(time, dir, kind, is_docker) for units born or removed. A manifest
    deleted and re-added in the same commit under another folder with the
    same file name is treated as a move, not a birth."""
    live = defaultdict(set)  # dir -> manifest names present
    events = []
    for c in commits:
        adds = [(p, os.path.basename(p)) for s, p in c["files"]
                if s == "A" and MANIFEST.match(os.path.basename(p))]
        dels = [(p, os.path.basename(p)) for s, p in c["files"]
                if s == "D" and MANIFEST.match(os.path.basename(p))]
        moved = {b for _, b in adds} & {b for _, b in dels}
        for p, b in dels:
            d = os.path.dirname(p)
            live[d].discard(b)
            if not live[d] and not SKIP_DIR.search(p) and b not in moved:
                events.append((c["t"], d, "removed", bool(DEPLOY.match(b)),
                               c["bot"]))
        for p, b in adds:
            d = os.path.dirname(p)
            was_empty = not live[d]
            live[d].add(b)
            if was_empty and not SKIP_DIR.search(p) and b not in moved:
                events.append((c["t"], d, "born", bool(DEPLOY.match(b)),
                               c["bot"]))
    return events


def measure(repo):
    path = clone(repo)
    commits = read_log(path)
    human = [c for c in commits if not c["bot"]]
    head_files = git(path, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    dsl_head = [f for f in head_files if f.endswith(".dsl")]
    model_paths = {p for c in commits for _, p in c["files"]
                   if p.endswith(".dsl")} | include_targets(path, dsl_head)

    def is_model(p):
        return p in model_paths

    def is_code(p):
        return not NON_CODE.search(p)

    code = [c for c in human if any(is_code(p) for _, p in c["files"])]
    m_first, m_last, m_n = last_touch(human, is_model)
    r_first, r_last, r_n = last_touch(
        human, lambda p: re.fullmatch(r"README(\.\w+)?", p, re.I) is not None)
    events = [e for e in unit_events(commits) if not e[4]]
    last_code = code[-1]["t"] if code else None
    now = int(time.time())

    def after(t):
        return [c for c in code if t is not None and c["t"] > t]

    def units_after(t, kind="born", docker_only=False):
        if t is None:
            return None
        return len({e[1] for e in events if e[0] > t and e[2] == kind
                    and (e[3] or not docker_only)})

    # Did the model change near the time a unit was born? Only units born
    # after the model existed count. Window: 14 days before to 30 after.
    births = [e for e in events if e[2] == "born" and m_first
              and e[0] > m_first]
    model_times = [c["t"] for c in human
                   if any(is_model(p) for _, p in c["files"])]
    cochanged = sum(1 for e in births if any(
        e[0] - 14 * DAY <= t <= e[0] + 30 * DAY for t in model_times))

    authors_all = {c["author"] for c in human}
    authors_1y = {c["author"] for c in human if c["t"] > now - 365 * DAY}
    model_authors = {c["author"] for c in human
                     if any(is_model(p) for _, p in c["files"])}

    return {
        "repo": repo,
        "measured_at": now,
        "commits": len(commits),
        "human_commits": len(human),
        "code_commits": len(code),
        "authors": len(authors_all),
        "authors_1y": len(authors_1y),
        "model_authors": len(model_authors),
        "first_commit": commits[0]["t"] if commits else None,
        "last_code_commit": last_code,
        "dsl_files_head": len(dsl_head),
        "model_files": len(model_paths),
        "model_first": m_first,
        "model_last": m_last,
        "model_commits": m_n,
        "model_share": round(m_n / len(human), 3) if human else None,
        "code_commits_after_model": len(after(m_last)),
        "units_born_after_model": units_after(m_last),
        "docker_units_born_after_model": units_after(m_last, docker_only=True),
        "units_removed_after_model": units_after(m_last, "removed"),
        "units_born_since_model_created": len(births),
        "units_born_with_model_change": cochanged,
        "readme_first": r_first,
        "readme_last": r_last,
        "readme_commits": r_n,
        "code_commits_after_readme": len(after(r_last)),
        "units_born_after_readme": units_after(r_last),
        "docker_units_born_after_readme": units_after(r_last,
                                                      docker_only=True),
        "units_total": len({e[1] for e in events if e[2] == "born"}),
    }


def main():
    repos = [l.strip() for l in open(sys.argv[1]) if l.strip()]
    done = set()
    if os.path.exists(OUT):
        done = {json.loads(l)["repo"] for l in open(OUT)}
    os.makedirs(CLONES, exist_ok=True)
    with open(OUT, "a") as out:
        for i, repo in enumerate(repos):
            if repo in done:
                continue
            t0 = time.time()
            try:
                row = measure(repo)
            except Exception as e:  # record and move on
                row = {"repo": repo, "error": str(e)[:300]}
            out.write(json.dumps(row) + "\n")
            out.flush()
            print(f"{i + 1}/{len(repos)} {repo} {time.time() - t0:.0f}s "
                  f"{row.get('error', '')}", file=sys.stderr)


if __name__ == "__main__":
    main()
