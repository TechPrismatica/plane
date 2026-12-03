# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Pure-Python parsers, slug builders, and webhook signature verifiers."""

import base64
import hashlib
import hmac
import re

ISSUE_REF_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9]{1,11})-(\d+)\b")
CLOSING_REF_RE = re.compile(
    r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#?([A-Za-z][A-Za-z0-9]{1,11})-(\d+)\b"
)
FIGMA_URL_RE = re.compile(r"https://(?:www\.)?figma\.com/(?:file|design|proto|board|slides)/[^\s\"'<>)]+")
AT_MENTION_RE = re.compile(r"<at>.*?</at>", re.IGNORECASE | re.DOTALL)
HTML_TAG_RE = re.compile(r"<[^>]+>")


def extract_issue_refs(text: str | None) -> list[tuple[str, int]]:
    """Return ordered, deduplicated (PROJECT_IDENTIFIER, sequence_id) tuples from text."""
    if not text:
        return []
    seen = set()
    refs = []
    for raw_ident, raw_seq in ISSUE_REF_RE.findall(text):
        key = (raw_ident.upper(), int(raw_seq))
        if key not in seen:
            seen.add(key)
            refs.append(key)
    return refs


def extract_closing_refs(text: str | None) -> set[tuple[str, int]]:
    """Return {(PROJECT_IDENTIFIER, sequence_id)} explicitly referenced with closing keywords."""
    if not text:
        return set()
    return {(ident.upper(), int(seq)) for ident, seq in CLOSING_REF_RE.findall(text)}


def extract_figma_urls(text: str | None) -> list[str]:
    """Extract ordered, deduplicated Figma design/board/proto/slides URLs from HTML or markdown."""
    if not text:
        return []
    seen = set()
    urls = []
    for raw_url in FIGMA_URL_RE.findall(text):
        cleaned = raw_url.rstrip(".,;:!?")
        if cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)
    return urls


def build_suggested_branch(identifier: str, sequence_id: int, name: str) -> str:
    """Build a deterministic git branch slug like `feat/vico-12-wildebeest-rig`."""
    prefix = f"feat/{identifier.lower()}-{sequence_id}"
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    if not slug:
        return prefix
    combined = f"{prefix}-{slug}"
    return combined[:60].rstrip("-")


def parse_teams_command(raw_text: str | None) -> tuple[str, list[str]]:
    """Parse Microsoft Teams outgoing webhook message text into (command, args)."""
    clean = AT_MENTION_RE.sub(" ", raw_text or "")
    clean = HTML_TAG_RE.sub(" ", clean).strip()
    clean = re.sub(r"\s+", " ", clean)
    if not clean:
        return ("help", [])
    tokens = clean.split(" ")
    cmd = tokens[0].lower().lstrip("/")
    if cmd in {"create", "new", "bug"}:
        return ("create", tokens[1:])
    if cmd in {"status", "get", "show"}:
        return ("status", tokens[1:])
    if cmd in {"list", "ls"}:
        return ("list", tokens[1:])
    if cmd == "help":
        return ("help", [])
    # Treat bare `<KEY-123>` as a status lookup
    if ISSUE_REF_RE.fullmatch(tokens[0]):
        return ("status", [tokens[0]])
    return ("create", tokens)


def verify_gitlab_token(header_token: str | None, expected_secret: str) -> bool:
    if not expected_secret or not header_token:
        return False
    return hmac.compare_digest(header_token.strip(), expected_secret.strip())


def verify_github_signature(body_bytes: bytes, signature_header: str | None, secret: str) -> bool:
    if not secret or not signature_header or not signature_header.startswith("sha256="):
        return False
    digest = "sha256=" + hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature_header.strip())


def verify_sentry_signature(body_bytes: bytes, signature_header: str | None, secret: str) -> bool:
    if not secret or not signature_header:
        return False
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest.lower(), signature_header.strip().lower())


def verify_bearer_token(auth_header: str | None, expected_token: str) -> bool:
    if not expected_token or not auth_header:
        return False
    prefix = "Bearer "
    if not auth_header.startswith(prefix):
        return False
    provided = auth_header[len(prefix) :].strip()
    return hmac.compare_digest(provided, expected_token.strip())


def verify_teams_hmac(body_bytes: bytes, auth_header: str | None, base64_secret: str) -> bool:
    if not base64_secret or not auth_header or not auth_header.startswith("HMAC "):
        return False
    provided = auth_header[len("HMAC ") :].strip()
    try:
        key = base64.b64decode(base64_secret.strip())
    except Exception:
        return False
    computed = base64.b64encode(hmac.new(key, body_bytes, hashlib.sha256).digest()).decode("ascii")
    return hmac.compare_digest(computed, provided)
