from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """The accounts domain is also a Django app, because it owns models.

    The app label is deliberately short (`accounts`, not `domains_accounts`) so
    migrations, table names, and `get_user_model()` lookups read naturally.
    """

    name = "domains.accounts"
    label = "accounts"
    default_auto_field = "django.db.models.BigAutoField"
