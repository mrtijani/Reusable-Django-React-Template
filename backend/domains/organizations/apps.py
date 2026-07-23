from django.apps import AppConfig


class OrganizationsConfig(AppConfig):
    """The organizations domain is also a Django app, because it owns models.

    The label is short (`organizations`, not `domains_organizations`) so table
    names and migration paths read naturally, matching the accounts app.
    """

    name = "domains.organizations"
    label = "organizations"
    default_auto_field = "django.db.models.BigAutoField"
