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
apps/                   workloads
  clickhouse/             log store, users, schema Job (schema/*.sql)
  vector/                 CloudTrail from SQS into ClickHouse
  honeypot/               the HR MCP honeypot
  log-collector/          honeypot logs from the node into ClickHouse
  edge/                   Cloudflare Tunnel connector, the honeypot's only route in
```

## Namespaces

| Namespace | Runs |
|---|---|
| `soc-ingest` | Vector: reads CloudTrail events from SQS |
| `soc-data` | ClickHouse: the log store |
| `honeypot` | the HR MCP honeypot (internet-facing through the tunnel) |
| `soc-collect` | the node log collector |
| `edge` | cloudflared: the Cloudflare Tunnel connector |
| `kagent` | the kagent controller |
| `soc-agents` | the SOC agents and their MCP servers |

Each enforces the `restricted` Pod Security Standard and starts with **no network access except DNS**. A workload ships with NetworkPolicies that allow exactly the connections it needs. `default` gets the same deny-all baseline. Two exceptions, both tighter or narrower than the rule:

- `honeypot` gets **no egress at all**, not even DNS. Only the tunnel connector may reach it. The connector dials out to Cloudflare, so the node has no open inbound port; the public hostname is set in the Cloudflare dashboard, not in this repository.
- `soc-collect` enforces `privileged`, because reading `/var/log/pods` takes a read-only hostPath volume. It holds only the collector, which drops every capability and still warns and audits against `restricted`.

**No pod reaches the EC2 instance metadata service**, which would hand it the node's AWS role. A CI check rejects any NetworkPolicy that opens a path to `169.254.169.254`, with no exceptions. The node also sets IMDSv2's hop limit to 1, so a pod could not get a session token even without the policies.

A pod that needs AWS assumes its own role with its service account token. IAM trusts the cluster's token issuer, and each role trusts exactly one service account. Today the only one is `soc-ingest/vector`.

## Log pipeline

CloudTrail management events reach an SQS queue through EventBridge. Vector reads them with the ingest role, maps each record to OCSF API Activity columns (`api_operation`, `actor_user_uid`, and so on: OCSF paths with `.` written as `_`), and inserts them into `soc.cloudtrail` in ClickHouse. A message leaves the queue only after ClickHouse has accepted it. Rows live for 30 days.

ClickHouse has one user per job: `admin` for the schema Job, `ingest` for Vector and `collect` for the log collector. Both writers may only insert; `collect` only into `soc.honeypot`. Nothing can create users at runtime. A NetworkPolicy lets only the two writers and the schema Job connect. The schema lives in `apps/clickhouse/schema/` as numbered SQL files; the Job applies each one once and records it in `soc.schema_migrations`.

## Honeypot

The HR MCP honeypot ([asoc-platform](https://github.com/seanmcnally256/asoc-platform), `honeypot/`) runs from an image pinned by digest, with no service account token and no secrets. It writes one JSON line per request and per tool call to stdout. The log collector, a Vector DaemonSet in `soc-collect`, reads only the honeypot namespace's container logs and inserts them into `soc.honeypot`: OCSF HTTP Activity columns (shared with `soc.cloudtrail`, so the tables join on `src_endpoint_ip`) plus MCP fields such as the tools called and the client's self-reported name. Rows live for 90 days. CI runs unit tests for the mapping (`apps/log-collector/vector.tests.yaml`).

## Secrets and settings

- **Secrets** are committed encrypted with [SOPS](https://getsops.io) as `*.sops.yaml` files. Only the values are encrypted, so a review still shows which keys changed. To add one, write the Secret and run `sops encrypt --in-place <file>.sops.yaml`; `.sops.yaml` supplies the public key. Flux decrypts in the cluster with the private key, which the node loads from AWS Parameter Store at boot. CI fails on any Secret that is not encrypted.
- **Account-specific values** (queue URL, role ARNs, region) are not secret, but they stay out of this public repository. The node writes them to the ConfigMap `flux-system/cluster-settings`, and Flux fills in `${name}` placeholders from it. A literal `${` in a manifest therefore needs escaping as `$${`, or the resource needs the annotation `kustomize.toolkit.fluxcd.io/substitute: disabled` (Vector's config and the schema script use it). Flux checks strictly, comments included, so CI fails on any `${name}` it could not fill in.

## How Flux gets here

The node's first boot installs k3s, then applies `clusters/lab/flux-system` once. From then on Flux manages everything, itself included. Renovate regenerates `gotk-components.yaml` when Flux releases, and the upgrade ships as an ordinary PR.

## Checks

Every PR runs:

- **secret scan:** gitleaks over the full history, plus a self-test.
- **lint:** actionlint, yamllint and shellcheck.
- **validate manifests:** builds each Flux path, validates it against the Kubernetes and Flux schemas, and checks that no pod can reach the metadata service and that every Secret is encrypted.

CI holds no cloud credentials. `main` accepts changes only through pull requests with passing checks.

## License

[MIT](LICENSE)
