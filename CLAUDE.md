# Software factory (learning project)

## Goal
A simple software factory on Kubernetes, built to learn Kubernetes and AWS.
Labelled issues in a Git front end trigger agents; agents open pull requests;
I review and merge them into main.

## Scope
- Single user (me). Not for production.
- Keep it simple. No hardening, short-lived credentials or sandboxing for now.
- No credentials inside the project: never in the repo, where work on the code
  could leak them. This is a precaution, not hardening.
- Every service is reachable only by me. Nothing is exposed publicly, because
  that would require hardening: no public load balancers, ingress or webhooks.
  Exception for now: the cluster's Kubernetes API answers from any address
  (endpoint_public_access in main.tf). It still requires a sign-in. I chose not
  to limit it to my IP address, because I'm not sure that address is static.
- Runs on AWS EKS, region eu-central-1 (Frankfurt).
- Should be fairly easy to port to Azure (AKS).

## Design
- Forgejo: Git front end, with a persistent volume.
- Control service: small web app in Python (Flask). Receives the Forgejo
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
2. Forgejo alone, until I can push a repo. Reach it with kubectl port-forward.
3. Control service with a fake agent that prints hello.
4. Real agent.

Down the road, after step 4 (order between them not decided): dashboard,
Telegram alerts and decisions, and the approval service. See Planned features.
Private access through NetBird also comes later, not before step 3 is done.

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
- Open Grafana with kubectl port-forward, like Forgejo.

Open:
- Is repo and issue number enough for "what", or should it show the issue title
  or the agent's current step? Those need more than Job labels.
- Plain manifests or a Helm chart? This could be the first use of Helm.

### Telegram alerts and decisions
Decided:
- A Telegram bot alerts me on my phone when an agent comes back with a result
  or needs a decision from me.
- The bot uses outgoing connections only: long polling (getUpdates) for my
  replies, not a public webhook. This follows from the private-only rule.

Wanted if possible:
- Answer the decision from the phone too.

Suggested:
- Make alerts readable without links. Forgejo is private, so links to it won't
  open on my phone until NetBird is set up (see Private access).
- Accept replies only from my own chat ID.
- Store the bot token as a Kubernetes Secret, never in this public repo.

Open:
- Which events send an alert: PR opened, issue created by an agent, Job failed?
- How does an agent ask? Either the Job waits for the answer, or it posts the
  question on the issue and exits, and my answer starts a new Job.
- Does the bot live in the control service or in its own Deployment?
- Can I merge from the phone, or only answer questions?

### Private access from my phone (NetBird)
Decided:
- Use NetBird, a private mesh VPN I already have an account for, so Forgejo
  links open on my phone without anything being public.

Suggested:
- Use NetBird's Kubernetes operator. It runs a routing peer in the cluster and
  gives each service I pick a private DNS name. Services stay ClusterIP. Since it
  is configured by manifests, it comes back with a rebuilt cluster. It installs
  with Helm, so this could be the first use of Helm.
- Simpler alternative: a plain Deployment of the NetBird client, enrolled with a
  setup key. The routes and DNS are then set up by hand in NetBird.
- Allow only my own devices, and only the services I need. NetBird denies access
  until a policy allows it.
- The operator's access token and any setup key are credentials: keep them in a
  Kubernetes Secret, never in this public repo.
- Set Forgejo's ROOT_URL to the private name, or its links will point elsewhere.
- Later option: the operator can also proxy the Kubernetes API over NetBird. The
  public API address could then be closed, which would end the exception under
  Scope. Keep a way back in, because the proxy runs inside the cluster.

Open:
- Do the private DNS names work on my phone? NetBird's docs are unclear on this
  for mobile, and say Android's Private DNS setting must be off. Test it first.

### Approval service (credential broker)
Decided:
- Agents don't hold credentials for things like AWS or servers. They ask this
  service to act for them.
- The service asks me first and acts only if I approve.
- The service makes the call itself. It does not hand out temporary credentials.
- Exceptions for now: the agent keeps its Claude token and its Forgejo access.
  Neither goes through this service.
- The service is a precaution against leaked credentials, not hardening, so the
  no-hardening rule under Scope stays.

Preferred direction, not final:
- Make it an MCP server, with one tool for each kind of action that needs
  authorization. That means many tools, but the list defines precisely what an
  agent may do.

Suggested:
- Start with AWS and Terraform only.
- Ask for approval through the Telegram bot. Answering from the phone is then
  required, not just wanted.
- Keep the tools few and task-sized. Don't mirror the AWS API.
- Let harmless read-only tools run without approval.
- Terraform: I approve one saved plan, and the service applies exactly that plan.
  An apply tool that takes any configuration would undo the precise limits.
- Don't count terraform plan as harmless. It runs providers and external data
  sources from the configuration, using the service's credentials.
- Run it in its own pod, not as a sidecar, and give agents no other route to
  credentials (such as the node's AWS role). The tool list only limits agents if
  it is the only way through.

Open:
- What happens while a tool call waits for my approval, possibly for hours? Same
  choice as "How does an agent ask?" above.
- Which actions count as harmless?
- What may the service's own AWS role do? It limits the damage if a tool is wrong.

### Conflicts with the rest of these notes
Not resolved yet:
- Cluster size: main.tf has two t3.medium nodes (4 GiB memory and, by default,
  at most 17 pods each). Prometheus and Grafana share that with Forgejo and the
  agents, so it may need bigger or more nodes, which raises the monthly cost.
  The NetBird pods add a little to this.
- Permissions: the control service may only create Jobs. If it also starts a new
  Job after an answer, that still fits. If it has to look up running Jobs, it
  needs read access too (so does the restart idea under Later).
- Destroying the cluster when not in use also stops alerts and deletes the
  dashboard history.
- Azure: AWS tools in the approval service would have to be redone for AKS.

## Status
- terraform/main.tf is written but has NOT been validated, planned or applied.
- Next: terraform init and plan, then apply, then the Forgejo manifests.
- The control service with the fake agent is written (control-service/, k8s/)
  but not deployed. Steps are in control-service/README.md.

## Gotchas
- Forgejo's volume needs the EBS CSI driver and a default StorageClass
  (both are in main.tf).
- Rough cost if left running: 150 USD per month. Destroy when not in use.
- Before terraform destroy, delete volume claims and any load balancers.

## Later
- Usage limits: retrying at once fails again. Have the control service
  periodically find labelled issues with no PR and no running Job, and restart them.
- Ingress for browser access, only if it stays private. The ingress-nginx project
  has been retired, so pick something else.
