"""Pure-Python unit tests for parsers, branch slugger, and webhook verifiers."""

import base64
import hashlib
import hmac
import importlib.util
from pathlib import Path
import unittest

_PARSER_PATH = Path(__file__).resolve().parents[1] / "parser.py"
_SPEC = importlib.util.spec_from_file_location("prismatica_parser", _PARSER_PATH)
parser = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(parser)


class ParserTests(unittest.TestCase):
    def test_extract_issue_refs_dedupes_and_uppercases(self):
        text = "feat/vico-12-rigging: Closes VICO-12 and fixes gen-4, also vico-12."
        self.assertEqual(parser.extract_issue_refs(text), [("VICO", 12), ("GEN", 4)])

    def test_extract_closing_refs_only_matches_closing_keywords(self):
        text = "Related to GEN-1. Closes vico-7 and resolves #PLAT-99."
        self.assertEqual(parser.extract_closing_refs(text), {("VICO", 7), ("PLAT", 99)})

    def test_extract_figma_urls(self):
        html = (
            '<p>See <a href="https://www.figma.com/design/abc123/Vico-UI?node-id=1-2">spec</a> '
            'and https://figma.com/board/xyz/Flow.</p>'
        )
        self.assertEqual(
            parser.extract_figma_urls(html),
            [
                "https://www.figma.com/design/abc123/Vico-UI?node-id=1-2",
                "https://figma.com/board/xyz/Flow",
            ],
        )

    def test_build_suggested_branch(self):
        self.assertEqual(
            parser.build_suggested_branch("VICO", 12, "Add Wildebeest Shot Camera Rig!"),
            "feat/vico-12-add-wildebeest-shot-camera-rig",
        )

    def test_parse_teams_command(self):
        self.assertEqual(
            parser.parse_teams_command("<at>Plane</at> create VICO Fix blender timeout"),
            ("create", ["VICO", "Fix", "blender", "timeout"]),
        )
        self.assertEqual(parser.parse_teams_command("<at>Plane</at> VICO-12"), ("status", ["VICO-12"]))
        self.assertEqual(parser.parse_teams_command("<at>Plane</at> list VICO"), ("list", ["VICO"]))
        self.assertEqual(parser.parse_teams_command(""), ("help", []))

    def test_signature_verifiers(self):
        body = b'{"hello":"world"}'
        secret = "super-secret"

        self.assertTrue(parser.verify_gitlab_token(secret, secret))
        self.assertFalse(parser.verify_gitlab_token("wrong", secret))

        gh_sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertTrue(parser.verify_github_signature(body, gh_sig, secret))
        self.assertFalse(parser.verify_github_signature(body, "sha256=bad", secret))

        sentry_sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertTrue(parser.verify_sentry_signature(body, sentry_sig, secret))

        self.assertTrue(parser.verify_bearer_token("Bearer tok123", "tok123"))
        self.assertFalse(parser.verify_bearer_token("Basic tok123", "tok123"))

        teams_key_b64 = base64.b64encode(b"teams-raw-secret").decode()
        teams_sig = base64.b64encode(hmac.new(b"teams-raw-secret", body, hashlib.sha256).digest()).decode()
        self.assertTrue(parser.verify_teams_hmac(body, f"HMAC {teams_sig}", teams_key_b64))
        self.assertFalse(parser.verify_teams_hmac(body, "HMAC wrong", teams_key_b64))


if __name__ == "__main__":
    unittest.main()
