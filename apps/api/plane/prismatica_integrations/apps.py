# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.apps import AppConfig


class PrismaticaIntegrationsConfig(AppConfig):
    name = "plane.prismatica_integrations"
    label = "prismatica_integrations"
    verbose_name = "Prismatica Integrations (GitLab, GitHub, Sentry, Alertmanager, Teams, Figma)"

    def ready(self):
        from plane.prismatica_integrations.injection import inject_all

        inject_all()
