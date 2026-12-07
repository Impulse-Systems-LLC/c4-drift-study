#!/usr/bin/env python3
"""Fetch metadata for every repo in data/hits.jsonl (GraphQL, 50 per call).

Output: data/repos.jsonl. Re-running skips repos already fetched.
"""
import json, os, subprocess, sys, time

ROOT = os.path.join(os.path.dirname(__file__), "..", "data")
FIELDS = """
  nameWithOwner isFork isArchived isTemplate isMirror isPrivate
  createdAt pushedAt stargazerCount diskUsage description
  primaryLanguage { name }
  owner { __typename }
  repositoryTopics(first: 20) { nodes { topic { name } } }
  defaultBranchRef { name target { ... on Commit {
    committedDate history { totalCount } } } }
"""


def gql(query):
    for attempt in range(5):
        p = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}"],
                           capture_output=True, text=True)
        if p.returncode == 0 or p.stdout.strip().startswith("{"):
            return json.loads(p.stdout)
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(p.stderr)


def main():
    hits = [json.loads(l) for l in open(f"{ROOT}/hits.jsonl")]
    repos = sorted({h["repo"] for h in hits})
    out_path = f"{ROOT}/repos.jsonl"
    done = set()
    if os.path.exists(out_path):
        done = {json.loads(l)["repo"] for l in open(out_path)}
    todo = [r for r in repos if r not in done]
    with open(out_path, "a") as out:
        for i in range(0, len(todo), 50):
            batch = todo[i:i + 50]
            parts = []
            for j, r in enumerate(batch):
                o, n = r.split("/", 1)
                parts.append(f'r{j}: repository(owner: {json.dumps(o)}, '
                             f'name: {json.dumps(n)}) {{ {FIELDS} }}')
            res = gql("query {" + "\n".join(parts) + "}")
            data = res.get("data") or {}
            for j, r in enumerate(batch):
                node = data.get(f"r{j}")
                out.write(json.dumps({"repo": r, "meta": node}) + "\n")
            out.flush()
            print(f"{i + len(batch)}/{len(todo)}", file=sys.stderr)


if __name__ == "__main__":
    main()
