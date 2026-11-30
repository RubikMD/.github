import pathlib
import textwrap
import unittest

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/slack-pr-status.yml"
REPO = "RubikMD/rubikmd-frontend"
PR_URL = f"https://github.com/{REPO}/pull/42"
CHANNEL = "C123"
BOT = "B123"


class SlackPRStatusTest(unittest.TestCase):
    def setUp(self):
        script = WORKFLOW.read_text().split("        run: |\n", 1)[1]
        namespace = {"__name__": "test"}
        exec(compile(textwrap.dedent(script), str(WORKFLOW), "exec"), namespace)
        self.notify = namespace["notify"]
        self.pr = {
            "state": "open",
            "draft": True,
            "merged": False,
            "created_at": "2026-11-29T00:00:00Z",
            "title": "<!channel> Handle A & B",
        }
        self.messages = []
        self.calls = []
        self.history_error = False

    def github(self, path):
        self.assertEqual(path, f"/repos/{REPO}/pulls/42")
        return self.pr

    def slack(self, method, payload=None):
        self.calls.append((method, payload))
        if method == "auth.test":
            return {"bot_id": BOT}
        if method == "conversations.history":
            self.assertEqual(payload["channel"], CHANNEL)
            self.assertEqual(payload["oldest"], "1795910400")
            if self.history_error:
                raise RuntimeError("Slack conversations.history failed")
            if self.messages and "cursor" not in payload:
                return {
                    "messages": [{"bot_id": "B999", "text": PR_URL, "ts": "1.123456"}],
                    "response_metadata": {"next_cursor": "next"},
                }
            if self.messages:
                self.assertEqual(payload["cursor"], "next")
            return {"messages": self.messages}
        if method == "chat.postMessage":
            self.messages.append({**payload, "bot_id": BOT, "ts": "1795910401.123456"})
        elif method == "chat.update":
            self.assertEqual(payload["ts"], self.messages[0]["ts"])
            self.messages[0].update(payload)
        else:
            self.fail(f"Unexpected Slack call: {method}")

    def sync(self):
        self.notify(REPO, 42, CHANNEL, self.github, self.slack)

    def test_one_message_through_draft_review_merge_and_retry(self):
        self.sync()
        self.assertEqual(
            self.messages[0]["text"].splitlines(),
            ["[rubikmd-frontend] 🎨 &lt;!channel&gt; Handle A &amp; B", f"<{PR_URL}>", "📝 Draft"],
        )
        self.messages[0]["text"] = f"📝 Draft · 🎨 Old layout <{PR_URL}>"
        self.messages[0]["blocks"][1]["text"]["text"] = f"<{PR_URL}>"
        self.pr["draft"] = False
        self.sync()
        self.assertIn("👀 Pending review", self.messages[0]["text"])
        self.messages[0]["text"] = f"🎨 Old layout\n👀 Pending review\n<{PR_URL}>"
        self.messages[0]["blocks"][1]["text"]["text"] = f"<{PR_URL}>"
        self.pr.update(state="closed", merged=True)
        self.sync()
        self.sync()
        self.assertIn("✅ Merged", self.messages[0]["text"])
        self.assertIn("&lt;!channel&gt; Handle A &amp; B", self.messages[0]["text"])
        self.assertEqual(self.messages[0]["blocks"][0]["text"]["type"], "plain_text")
        self.assertEqual(
            self.messages[0]["blocks"][0]["text"]["text"],
            "[rubikmd-frontend] 🎨 <!channel> Handle A & B",
        )
        self.assertEqual(
            self.messages[0]["blocks"][1]["text"]["text"], f"<{PR_URL}>\n✅ Merged"
        )
        self.assertEqual([name for name, _ in self.calls].count("chat.postMessage"), 1)
        self.assertEqual(len(self.messages), 1)

    def test_close_without_merge_and_reopen(self):
        self.pr.update(state="closed", draft=False)
        self.sync()
        self.assertIn("🚫 Closed", self.messages[0]["text"])
        self.pr["state"] = "open"
        self.sync()
        self.assertIn("👀 Pending review", self.messages[0]["text"])
        self.assertEqual(len(self.messages), 1)

    def test_slack_flattened_fallback_keeps_one_message(self):
        self.sync()
        self.messages[0]["text"] = " ".join(self.messages[0]["text"].splitlines())
        self.pr["draft"] = False
        self.sync()
        self.assertEqual(len(self.messages), 1)
        self.assertIn("👀 Pending review", self.messages[0]["text"])

    def test_history_failure_does_not_post_a_duplicate(self):
        self.sync()
        self.history_error = True
        with self.assertRaisesRegex(RuntimeError, "conversations.history"):
            self.sync()
        self.assertEqual(len(self.messages), 1)


if __name__ == "__main__":
    unittest.main()
