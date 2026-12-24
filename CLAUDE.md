# Software factory (learning project)

## Goal
A simple software factory on Kubernetes, built to learn Kubernetes and AWS.
Labelled issues in a Git front end trigger agents; agents open pull requests;
I review and merge them into main.

## Scope
- Single user (me). Not for production.
- Keep it simple. No hardening, short-lived credentials or sandboxing for now.
- Runs on AWS EKS, region eu-central-1 (Frankfurt).
- Should be fairly easy to port to Azure (AKS).

## Design
- Forgejo: Git front end, with a persistent volume.
- Control service: small web app (language not chosen). Receives the Forgejo
  webhook for the "agent" label, checks a shared secret, creates a Kubernetes Job.
  Its service account may only create Jobs.
- Agent: container running Claude Code headless with my subscription. Gets repo
  and issue number as env vars, pushes a branch, opens a PR via the Forgejo API.
- Claude auth token stored as a Kubernetes Secret.
- Job backoffLimit of 2-3 for retries.

## Infrastructure
- Layer 1 (cluster): Terraform with the community VPC and EKS modules.
- Layer 2 (apps): plain Kubernetes manifests, no Terraform. Helm later, to learn it.

## Build order
1. Cluster.
2. Forgejo alone, until I can push a repo. Use kubectl port-forward at first.
3. Control service with a fake agent that prints hello.
4. Real agent.

Down the road, after step 4 (order between them not decided): dashboard, and
Telegram alerts and decisions. See Planned features.

## Planned features
Not started. Only the points under "Decided" are settled.

### Dashboard
Decided:
- Prometheus and Grafana.
- Shows how many agents are working and roughly what each is working on.

Suggested:
- Label each agent Job with its repo and issue number from the start.
  kube-state-metrics can then give Prometheus both the count of active Jobs and
  what they are for, with no metrics code in the agent. It only exports Job
  labels that are listed in its --metric-labels-allowlist flag.
- Open Grafana with kubectl port-forward at first, like Forgejo.

Open:
- Is repo and issue number enough for "what", or should it show the issue title
  or the agent's current step? Those need more than Job labels.
- Plain manifests or a Helm chart? This could be the first use of Helm.

### Telegram alerts and decisions
Decided:
- A Telegram bot alerts me on my phone when an agent comes back with a result
  or needs a decision from me.

Wanted if possible:
- Answer the decision from the phone too.

Suggested:
- Have the bot fetch my replies by long polling (getUpdates), not a webhook.
  Then nothing in the cluster has to be reachable from the internet.
- Accept replies only from my own chat ID.
- Store the bot token as a Kubernetes Secret, never in this public repo.

Open:
- Which events send an alert: PR opened, issue created by an agent, Job failed?
- How does an agent ask? Either the Job waits for the answer, or it posts the
  question on the issue and exits, and my answer starts a new Job.
- Does the bot live in the control service or in its own Deployment?
- Can I merge from the phone, or only answer questions?

### Conflicts with the rest of these notes
Not resolved yet:
- Cluster size: main.tf has two t3.medium nodes (4 GiB memory and, by default,
  at most 17 pods each). Prometheus and Grafana share that with Forgejo and the
  agents, so it may need bigger or more nodes, which raises the monthly cost.
- Permissions: the control service may only create Jobs. If it also starts a new
  Job after an answer, that still fits. If it has to look up running Jobs, it
  needs read access too (so does the restart idea under Later).
- Access: with port-forward only, links in an alert won't open on my phone.
  That needs the ingress under Later, or alerts that make sense without links.
- Destroying the cluster when not in use also stops alerts and deletes the
  dashboard history.

## Status
- terraform/main.tf is written but has NOT been validated, planned or applied.
- Next: terraform init and plan, then apply, then the Forgejo manifests.

## Gotchas
- Forgejo's volume needs the EBS CSI driver and a default StorageClass
  (both are in main.tf).
- Rough cost if left running: 150 USD per month. Destroy when not in use.
- Before terraform destroy, delete volume claims and any load balancers.

## Later
- Usage limits: retrying at once fails again. Have the control service
  periodically find labelled issues with no PR and no running Job, and restart them.
- Ingress for browser access. The ingress-nginx project has been retired, so
  pick something else.
