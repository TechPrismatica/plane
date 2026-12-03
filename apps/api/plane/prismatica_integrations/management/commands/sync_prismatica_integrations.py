# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Idempotent management command to sync InstanceConfiguration keys from stdin JSON or env."""

import json
import os
import sys

from django.core.management.base import BaseCommand, CommandError

from plane.license.models import InstanceConfiguration
from plane.license.utils.encryption import decrypt_data, encrypt_data
from plane.prismatica_integrations.config import INTEGRATION_CONFIG_BY_KEY


class Command(BaseCommand):
    help = "Idempotently sync Prismatica integration InstanceConfiguration rows from JSON stdin or env vars."

    def add_arguments(self, parser):
        parser.add_argument(
            "--from-env",
            action="store_true",
            help="Read non-empty integration config values from os.environ instead of stdin JSON.",
        )

    def handle(self, *args, **options):
        if options["from_env"]:
            payload = {
                key: os.environ[key]
                for key in INTEGRATION_CONFIG_BY_KEY
                if (os.environ.get(key) or "").strip()
            }
        else:
            raw = sys.stdin.read()
            if not raw.strip():
                raise CommandError("Expected a JSON object on stdin (or pass --from-env).")
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise CommandError(f"Invalid JSON input: {exc}") from exc
            if not isinstance(payload, dict):
                raise CommandError("Stdin payload must be a JSON object.")

        for key, raw_val in payload.items():
            meta = INTEGRATION_CONFIG_BY_KEY.get(key)
            if meta is None:
                self.stderr.write(f"WARN unknown integration config key ignored: {key}")
                continue
            if raw_val is None:
                continue

            desired_val = str(raw_val)
            is_encrypted = bool(meta.get("is_encrypted", False))
            category = meta.get("category")

            obj, created = InstanceConfiguration.objects.get_or_create(key=key)
            current_val = None
            if not created:
                if obj.is_encrypted and obj.value:
                    try:
                        current_val = decrypt_data(obj.value)
                    except Exception:
                        current_val = None
                else:
                    current_val = obj.value

            changed = (
                created
                or current_val != desired_val
                or obj.category != category
                or obj.is_encrypted != is_encrypted
            )
            if not changed:
                continue

            obj.category = category
            obj.is_encrypted = is_encrypted
            obj.value = encrypt_data(desired_val) if is_encrypted else desired_val
            obj.save()
            self.stdout.write(f"CHANGE {key}")
