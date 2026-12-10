#!/usr/bin/env python3
"""Fail if Flux would meet a variable it cannot fill in.

Flux substitutes ${name} in every rendered resource from the cluster-settings
ConfigMap, in strict mode: an unknown name fails the whole Kustomization. This
check reads rendered manifests on stdin (`kubectl kustomize <dir> | ...`) and
flags any ${name} that is not a cluster-settings key, skipping resources
annotated `kustomize.toolkit.fluxcd.io/substitute: disabled` and escaped
$${name}. Comments inside ConfigMap data count too: Flux sees them.
"""

import re
import sys

import yaml

# Written by the node at boot (asoc-infra: infra/terraform/lab/main.tf,
# cluster_settings). Add a key here when it is added there.
SETTINGS = {"aws_region", "ingest_queue_url", "ingest_role_arn"}

VARIABLE = re.compile(r"(?<!\$)\$\{([^}]*)\}")


def main():
    problems = []
    for doc in yaml.safe_load_all(sys.stdin):
        if not doc:
            continue
        meta = doc.get("metadata", {})
        annotations = meta.get("annotations") or {}
        if annotations.get("kustomize.toolkit.fluxcd.io/substitute") == "disabled":
            continue
        text = yaml.safe_dump(doc, width=10**6)
        for name in sorted(set(VARIABLE.findall(text)) - SETTINGS):
            problems.append(f"{doc.get('kind')} {meta.get('namespace', '')}/{meta.get('name')}: ${{{name}}}")

    for problem in problems:
        print(f"::error::Flux cannot substitute {problem} (not a cluster-settings key)")
    print(f"{len(problems)} unknown substitution variables.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
