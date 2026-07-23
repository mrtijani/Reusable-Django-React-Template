"""Grant billing.view/billing.manage to existing organizations' system roles.

New organizations already get these from `services.create_organization`, which
seeds system roles from the live catalogue. `resolve_permissions` reads stored
`RolePermission` rows rather than the catalogue, so organizations created
before this migration need their rows written explicitly. The actual grant
logic lives in `domains.organizations.permission_backfill` so it has a stable,
importable path outside this digit-prefixed migration module.
"""

from __future__ import annotations

from django.db import migrations

from domains.organizations.permission_backfill import (
    grant_billing_permissions,
    revoke_billing_permissions,
)


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0002_invitation_uniq_pending_invitation_per_org_and_email"),
    ]

    operations = [
        migrations.RunPython(grant_billing_permissions, revoke_billing_permissions),
    ]
