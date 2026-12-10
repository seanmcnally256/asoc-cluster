# asoc-cluster

Everything that runs on the **agentic SOC lab**'s Kubernetes cluster, applied by [Flux](https://fluxcd.io). Merging to `main` is the deploy: Flux pulls this repository every minute and makes the cluster match it.

The AWS side (the k3s node, the log pipeline into it, CI/CD) and the project's docs live in [asoc-infra](https://github.com/seanmcnally256/asoc-infra).

## Layout

```
clusters/lab/           Flux entry point for the lab cluster
  flux-system/            Flux itself, and the sync from this repository
  infrastructure.yaml     applies infrastructure/ first
  apps.yaml               then apps/
infrastructure/         cluster baseline
  namespaces/             one folder per namespace
  network-baseline/       default deny + DNS, stamped into every namespace
apps/                   workloads (from Phase 3)
```

## Namespaces

| Namespace | Runs |
|---|---|
| `soc-ingest` | Vector: reads CloudTrail events from SQS |
| `soc-data` | ClickHouse: the log store |
| `kagent` | the kagent controller |
| `soc-agents` | the SOC agents and their MCP servers |

Each enforces the `restricted` Pod Security Standard and starts with **no network access except DNS**. A workload ships with NetworkPolicies that allow exactly the connections it needs. `default` gets the same deny-all baseline.

**No pod reaches the EC2 instance metadata service**, which would hand it the node's AWS role. A CI check rejects any NetworkPolicy that opens a path to `169.254.169.254`, with no exceptions. The node also sets IMDSv2's hop limit to 1, so a pod could not get a session token even without the policies.

A pod that needs AWS assumes its own role with its service account token. IAM trusts the cluster's token issuer, and each role trusts exactly one service account. Today the only one is `soc-ingest/vector` ([ADR-0011](https://github.com/seanmcnally256/asoc-infra/blob/main/docs/adr/0011-secrets-and-workload-identity.md)).

## Secrets and settings

- **Secrets** are committed encrypted with [SOPS](https://getsops.io) as `*.sops.yaml` files. Only the values are encrypted, so a review still shows which keys changed. To add one, write the Secret and run `sops encrypt --in-place <file>.sops.yaml`; `.sops.yaml` supplies the public key. Flux decrypts in the cluster with the private key, which the node loads from AWS Parameter Store at boot. CI fails on any Secret that is not encrypted.
- **Account-specific values** (queue URL, role ARNs, region) are not secret, but they stay out of this public repository. The node writes them to the ConfigMap `flux-system/cluster-settings`, and Flux fills in `${name}` placeholders from it. A literal `${` in a manifest therefore needs escaping as `$${`.

## How Flux gets here

The node's first boot installs k3s, then applies `clusters/lab/flux-system` once. From then on Flux manages everything, itself included. Renovate regenerates `gotk-components.yaml` when Flux releases, and the upgrade ships as an ordinary PR. Why it works this way: [ADR-0009](https://github.com/seanmcnally256/asoc-infra/blob/main/docs/adr/0009-flux-from-first-boot.md).

## Checks

Every PR runs:

- **secret scan:** gitleaks over the full history, plus a self-test.
- **lint:** actionlint, yamllint and shellcheck.
- **validate manifests:** builds each Flux path, validates it against the Kubernetes and Flux schemas, and checks that no pod can reach the metadata service and that every Secret is encrypted.

CI holds no cloud credentials. `main` accepts changes only through pull requests with passing checks.

## License

[MIT](LICENSE)
