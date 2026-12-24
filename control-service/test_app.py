"""Run with: python -m unittest (in this directory, no cluster needed)."""

import hashlib
import hmac
import json
import os
import re
import unittest
from unittest import mock

os.environ.update(WEBHOOK_SECRET="test-secret", AGENT_IMAGE="busybox", NAMESPACE="factory")

import app  # noqa: E402  (needs the variables above)


def payload(action="label_updated", labels=("agent",), state="open"):
    return {
        "action": action,
        "issue": {"number": 7, "state": state, "labels": [{"name": n} for n in labels]},
        "repository": {"full_name": "michael/demo"},
    }


class WebhookTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("app.create_job", return_value=True)
        self.create_job = patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, data, secret="test-secret", event="issues"):
        body = json.dumps(data).encode()
        signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return app.app.test_client().post(
            "/webhook",
            data=body,
            content_type="application/json",
            headers={"X-Forgejo-Signature": signature, "X-Forgejo-Event": event},
        )

    def test_label_creates_job(self):
        self.assertEqual(self.post(payload()).status_code, 201)
        job = self.create_job.call_args.args[0]
        env = {e["name"]: e["value"] for e in job["spec"]["template"]["spec"]["containers"][0]["env"]}
        self.assertEqual(env, {"REPO": "michael/demo", "ISSUE_NUMBER": "7"})

    def test_second_event_for_same_issue(self):
        self.create_job.return_value = False
        response = self.post(payload())
        self.assertEqual(response.status_code, 200)
        self.assertIn("already exists", response.text)

    def test_wrong_or_missing_signature(self):
        self.assertEqual(self.post(payload(), secret="wrong").status_code, 401)
        self.assertEqual(app.app.test_client().post("/webhook", json=payload()).status_code, 401)
        self.create_job.assert_not_called()

    def test_ignored_events(self):
        for data, event in [
            (payload(labels=["bug"]), "issues"),
            (payload(labels=[]), "issues"),
            (payload(action="opened"), "issues"),
            (payload(state="closed"), "issues"),
            (payload(), "pull_request"),
            ({"ref": "refs/heads/main"}, "push"),
        ]:
            with self.subTest(data=data, event=event):
                self.assertEqual(self.post(data, event=event).status_code, 200)
        self.create_job.assert_not_called()


class NameTest(unittest.TestCase):
    def test_awkward_repo_names_stay_valid(self):
        for repo in ["Michael/My_Repo.x", "a/" + "x" * 100, "o" * 40 + "/-_.r"]:
            with self.subTest(repo=repo):
                job = app.build_job(repo, 123456)
                name = job["metadata"]["name"]
                self.assertRegex(name, r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$")
                self.assertLessEqual(len(name), 63)
                for value in job["metadata"]["labels"].values():
                    self.assertTrue(re.fullmatch(r"[A-Za-z0-9]([\w.-]{0,61}[A-Za-z0-9])?", value))

    def test_similar_repos_get_different_names(self):
        self.assertNotEqual(app.job_name("a/b.c", 1), app.job_name("a/b-c", 1))


if __name__ == "__main__":
    unittest.main()
