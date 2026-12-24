# k8s-factory

A simple software factory on Kubernetes, built to learn Kubernetes and AWS.
Labelled issues in Forgejo trigger agents, agents open pull requests, and a
human reviews and merges them.

The goal, design, build order and current status are in [CLAUDE.md](CLAUDE.md).

## Layout

- `terraform/`: the AWS network and EKS cluster

## Cluster

Not validated or applied yet. Applying creates AWS resources that cost money,
roughly 150 USD per month if left running.

```sh
cd terraform
terraform init
terraform plan
terraform apply
```

`terraform apply` prints the command that sets up `kubectl`. Before running
`terraform destroy`, delete volume claims and any load balancers.
