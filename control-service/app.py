"""Control service: turns a labelled Forgejo issue into a Kubernetes Job."""

import hashlib
import hmac
import os
import re

from flask import Flask, request
from kubernetes import client, config

WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
AGENT_IMAGE = os.environ["AGENT_IMAGE"]
NAMESPACE = os.environ["NAMESPACE"]
AGENT_LABEL = os.environ.get("AGENT_LABEL", "agent")

# Stands in for the real agent, which comes in the next step.
FAKE_AGENT = 'echo "hello from the fake agent: $REPO issue $ISSUE_NUMBER"'

app = Flask(__name__)


def signature_ok(body, signature):
    """Forgejo signs the request body with the shared secret (HMAC-SHA256)."""
    expected = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), signature.encode())


def wants_agent(event, payload):
    """True if this event leaves an open issue with the agent label on it.

    Forgejo also sends label_updated for an issue created with a label.
    """
    if event != "issues" or payload.get("action") != "label_updated":
        return False
    issue = payload["issue"]
    labels = [label["name"] for label in issue["labels"] or []]
    return issue["state"] == "open" and AGENT_LABEL in labels


def k8s_safe(text, length):
    """Shorten text to what Kubernetes allows in a label value."""
    return re.sub(r"[^A-Za-z0-9_.-]", "-", text)[:length].strip("-_.")


def job_name(repo, issue_number):
    """Same issue, same name, so Kubernetes itself refuses a second Job.

    The hash keeps repos apart that look alike once shortened.
    """
    readable = re.sub(r"[^a-z0-9]+", "-", repo.lower())[:30].strip("-")
    digest = hashlib.sha256(repo.encode()).hexdigest()[:6]
    return f"agent-{readable}-{digest}-{issue_number}"


def build_job(repo, issue_number):
    owner, name = repo.split("/")
    # The labels say what each agent works on, for kubectl and later a dashboard.
    labels = {
        "app": "agent",
        "repo-owner": k8s_safe(owner, 63),
        "repo-name": k8s_safe(name, 63),
        "issue": str(issue_number),
    }
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": job_name(repo, issue_number), "labels": labels},
        "spec": {
            "backoffLimit": 2,
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "restartPolicy": "Never",
                    # The agent has no business with the Kubernetes API.
                    "automountServiceAccountToken": False,
                    "containers": [
                        {
                            "name": "agent",
                            "image": AGENT_IMAGE,
                            "command": ["sh", "-c", FAKE_AGENT],
                            "env": [
                                {"name": "REPO", "value": repo},
                                {"name": "ISSUE_NUMBER", "value": str(issue_number)},
                            ],
                            "resources": {
                                "requests": {"cpu": "50m", "memory": "32Mi"},
                                "limits": {"memory": "128Mi"},
                            },
                        }
                    ],
                },
            },
        },
    }


def create_job(job):
    """Create the Job. Returns False if this issue already has one."""
    config.load_incluster_config()
    try:
        client.BatchV1Api().create_namespaced_job(NAMESPACE, job)
    except client.ApiException as error:
        if error.status == 409:
            return False
        raise
    return True


@app.get("/healthz")
def healthz():
    return "ok\n"


@app.post("/webhook")
def webhook():
    if not signature_ok(request.get_data(), request.headers.get("X-Forgejo-Signature", "")):
        return "bad signature\n", 401

    payload = request.get_json()
    if not wants_agent(request.headers.get("X-Forgejo-Event"), payload):
        return "ignored\n"

    job = build_job(payload["repository"]["full_name"], payload["issue"]["number"])
    name = job["metadata"]["name"]
    if not create_job(job):
        return f"{name} already exists\n"
    print(f"created job {name}", flush=True)
    return f"created {name}\n", 201
