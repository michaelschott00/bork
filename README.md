# k8s-factory

A simple software factory on Kubernetes, built to learn Kubernetes and AWS.
Labelled issues in Forgejo trigger agents, agents open pull requests, and a
human reviews and merges them.

The goal, design, build order and current status are in [CLAUDE.md](CLAUDE.md).

## Layout

- `terraform/`: the AWS network, EKS cluster and image repository
- `k8s/`: Kubernetes manifests, starting with Forgejo
- `control-service/`: the web app that starts an agent for a labelled issue

## Cluster

Applying creates AWS resources that cost roughly 7 to 8 USD per day while they
run.

```sh
cd terraform
terraform init
terraform plan
terraform apply
```

`terraform apply` prints the command that sets up `kubectl`. It also writes
`terraform.tfstate`, which is needed to change or remove the cluster. Keep that
file, and never commit it. Always run Terraform in the folder that holds it.

Before running `terraform destroy`, delete volume claims and any load
balancers.

## Forgejo

Create the namespace and its secret once per cluster, then apply the manifest:

```sh
kubectl create namespace forgejo
kubectl -n forgejo create secret generic forgejo \
  --from-literal=secret-key="$(openssl rand -hex 32)"
kubectl apply -f k8s/forgejo.yaml
```

Forgejo is not exposed publicly. To open it at http://localhost:3000, run:

```sh
kubectl -n forgejo port-forward svc/forgejo 3000:3000
```
