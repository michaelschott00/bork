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
