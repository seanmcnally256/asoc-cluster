#!/usr/bin/env python3
"""Fail if a Secret would be committed without SOPS encryption.

This repository is public. Every Secret must be a `*.sops.yaml` file encrypted
with the key in `.sops.yaml`: a `sops` block, and every value under `data` or
`stringData` encrypted (`ENC[...]`). Reads rendered manifests on stdin
(`kubectl kustomize <dir> | check-secrets.py`).

kubeconform skips Secrets, because the `sops` block is not part of the schema;
this check covers them instead.
"""

import sys

import yaml


def problems_in(secret):
    meta = secret.get("metadata", {})
    name = f"{meta.get('namespace', 'default')}/{meta.get('name', '?')}"
    if not isinstance(secret.get("sops"), dict) or "age" not in secret["sops"]:
        return [f"{name}: not encrypted with SOPS (no sops.age block)"]
    found = []
    for field in ("data", "stringData"):
        for key, value in (secret.get(field) or {}).items():
            if not str(value).startswith("ENC["):
                found.append(f"{name}: {field}.{key} is plain text")
    return found


def main():
    problems, checked = [], 0
    for doc in yaml.safe_load_all(sys.stdin):
        if not doc or doc.get("kind") != "Secret":
            continue
        checked += 1
        problems.extend(problems_in(doc))

    for problem in problems:
        print(f"::error::Secret {problem}")
    print(f"Checked {checked} Secrets; {len(problems)} problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
