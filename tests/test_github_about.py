"""Exercise metadata edits without contacting GitHub or changing the checkout."""
import json
import unittest
from unittest.mock import patch

from tools.github_about import sync


class About(unittest.TestCase):
    repo = "example/macbench"
    origin = "git@github.com:" + repo + ".git"

    def response(self, private=False, updated=False):
        return json.dumps(dict(full_name=self.repo, private=private, visibility="private" if private else "public",
                               description="new" if updated else "old",
                               topics=["existing", "python"] if updated else ["existing"]))

    @patch("tools.github_about.output")
    def test_refuses_other_origin_or_private_repo(self, run):
        for replies in (["https://github.com/other/repo"], [self.origin, self.response(True)]):
            run.reset_mock()
            run.side_effect = replies
            with self.assertRaises(SystemExit):
                sync(self.repo, "new", ["python"])
            self.assertEqual(run.call_count, len(replies))

    @patch("tools.github_about.output")
    def test_adds_missing_topics_and_checks_result(self, run):
        run.side_effect = [self.origin, self.response(), "", self.response(updated=True)]
        sync(self.repo, "new", ["python", "existing"])
        self.assertEqual(run.call_args_list[2].args, (
            "gh", "repo", "edit", "github.com/" + self.repo, "--description", "new",
            "--add-topic", "python"))
        self.assertEqual(run.call_count, 4)

    @patch("tools.github_about.output")
    def test_rejects_unconfirmed_update(self, run):
        run.side_effect = [self.origin, self.response(), "", self.response()]
        with self.assertRaises(SystemExit):
            sync(self.repo, "new", ["python"])
