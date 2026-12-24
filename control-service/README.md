# Control service

A small Python web app. Forgejo calls it when an issue's labels change. If the
issue is open and has the label `agent`, it creates a Kubernetes Job for that
issue. For now the Job is a fake agent that only prints hello.

- One Job per issue. The Job's name comes from the repo and issue number, so
  Kubernetes refuses a second one. To run an issue again, delete its Job, then
  remove the label and add it again.
- It needs one credential, the webhook secret. Forgejo signs each request with
  it. The fake agent doesn't talk to Forgejo, so no Forgejo token is needed yet.
- It is reachable only from inside the cluster.

## Tests

No cluster needed:

```sh
cd control-service
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest
```

## Deploy

Run these from the top folder of this repository. You need `docker`, and
`kubectl` and `aws` signed in.

1. Apply the Forgejo manifest again if your Forgejo was started before it had
   the `ALLOWED_HOST_LIST` setting. Without it, Forgejo refuses to call the
   control service. This restarts Forgejo, so start the port-forward again
   afterwards:

   ```sh
   kubectl apply -f k8s/forgejo.yaml
   ```

2. Create a private image registry in AWS (ECR), once:

   ```sh
   aws ecr create-repository --region eu-central-1 --repository-name control-service
   ```

3. Build the image and push it. The cluster's machines may pull from this
   registry without further setup:

   ```sh
   REGISTRY=$(aws sts get-caller-identity --query Account --output text).dkr.ecr.eu-central-1.amazonaws.com
   IMAGE=$REGISTRY/control-service:$(git rev-parse --short HEAD)
   aws ecr get-login-password --region eu-central-1 | sudo docker login --username AWS --password-stdin $REGISTRY
   sudo docker build -t $IMAGE control-service
   sudo docker push $IMAGE
   ```

4. Create the webhook secret, once per cluster:

   ```sh
   kubectl create namespace factory
   kubectl -n factory create secret generic control-service \
     --from-literal=webhook-secret="$(openssl rand -hex 32)"
   ```

5. Start the service, in the same terminal as step 3 because it uses `$IMAGE`:

   ```sh
   sed "s|CONTROL_SERVICE_IMAGE|$IMAGE|" k8s/control-service.yaml | kubectl apply -f -
   kubectl -n factory rollout status deploy/control-service
   ```

6. Show the webhook secret in your terminal, to paste in the next step:

   ```sh
   kubectl -n factory get secret control-service -o jsonpath='{.data.webhook-secret}' | base64 -d; echo
   ```

7. In Forgejo, open the repository's Settings, then Webhooks, and add a webhook
   of type Forgejo:
   - Target URL: `http://control-service.factory.svc.cluster.local:8080/webhook`
   - HTTP method `POST`, content type `application/json`
   - Secret: the value from step 6
   - Trigger on: Custom events, and under Issue events only Labels

8. In the same repository, create a label named `agent` and put it on an issue.
   Then look for the hello:

   ```sh
   kubectl -n factory get jobs
   kubectl -n factory logs -l app=agent --prefix
   ```

If no Job shows up, the webhook's page in Forgejo lists each delivery and the
answer it got, and `kubectl -n factory logs deploy/control-service` shows the
requests that arrived.

`terraform destroy` does not remove the image registry. To delete it:

```sh
aws ecr delete-repository --region eu-central-1 --repository-name control-service --force
```
