#!/usr/bin/env python3
"""Fail if a NetworkPolicy lets pods reach the EC2 instance metadata service.

The metadata service hands out the node's AWS credentials. NetworkPolicies only
add permissions, so one broad egress rule anywhere in a namespace undoes its
default deny. This check reads rendered manifests on stdin
(`kubectl kustomize <dir> | check-network-policies.py`) and flags any egress
rule that reaches 169.254.169.254:

  - a rule with no `to` (any destination), or
  - an `ipBlock` whose CIDR contains the address and does not except it.

Only Vector's namespace may reach the metadata service, because Vector uses the
node's role to read the ingest queue (ADR-0004).
"""

import ipaddress
import sys

import yaml

METADATA = ipaddress.ip_address("169.254.169.254")
ALLOWED_NAMESPACES = {"soc-ingest"}


def reaches_metadata(rule):
    peers = rule.get("to")
    if not peers:
        return "allows any destination"
    for peer in peers:
        block = peer.get("ipBlock")
        if not block:
            continue
        if METADATA not in ipaddress.ip_network(block["cidr"]):
            continue
        excepted = any(METADATA in ipaddress.ip_network(c) for c in block.get("except", []))
        if not excepted:
            return f"ipBlock {block['cidr']} does not except 169.254.169.254/32"
    return None


def main():
    problems, checked = [], 0
    for doc in yaml.safe_load_all(sys.stdin):
        if not doc or doc.get("kind") != "NetworkPolicy":
            continue
        checked += 1
        meta = doc["metadata"]
        namespace = meta.get("namespace", "default")
        if namespace in ALLOWED_NAMESPACES:
            continue
        for rule in doc["spec"].get("egress", []):
            reason = reaches_metadata(rule)
            if reason:
                problems.append(f"{namespace}/{meta['name']}: {reason}")

    for problem in problems:
        print(f"::error::NetworkPolicy {problem}")
    print(f"Checked {checked} NetworkPolicies; {len(problems)} reach the metadata service.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
