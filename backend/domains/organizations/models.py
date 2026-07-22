"""Tenancy data: who belongs where, and what a role means there.

Roles and their permission grants are rows rather than code so an administrator
can invent a role without a deploy. The permission *strings* those rows may
reference stay code-declared, in domains/access/catalogue.py — data decides who
holds a permission, code decides which permissions exist at all.

This module imports django.db, django.conf, and django.utils. It must not import
django.http, django.shortcuts, django.views, django.urls, django.template,
rest_framework, api, tasks, or integrations. See backend/tests/test_architecture.py.

The user is referenced through settings.AUTH_USER_MODEL rather than by importing
domains.accounts.models.User, so the FK itself and Django's model resolution stay
decoupled from the identity implementation. domains/organizations/services.py does
import the concrete User, but only for type annotations — django-stubs resolves
these FKs concretely regardless of the runtime setting, so an AbstractBaseUser
annotation fails mypy's disallow_untyped_defs checking. See AGENTS.md, "The user-model
split: FKs vs. type annotations," for what that does and does not imply for reuse
against a different user model.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class Organization(models.Model):
    """A tenant. Phase 3 attaches subscriptions and entitlements here."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Role(models.Model):
    """A named bundle of permissions, scoped to one organization.

    `is_system` marks the three roles seeded at creation. They are immutable
    (enforced in services, not here) because an administrator who strips Owner of
    `org.manage` locks every human out of the organization permanently.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="roles",
    )
    name = models.CharField(max_length=100)
    is_system = models.BooleanField(default=False)
    description = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                name="uniq_role_name_per_organization",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization.slug}:{self.name}"


class RolePermission(models.Model):
    """A single grant.

    One row per permission rather than a JSON list, so grants are queryable and
    joinable — "which roles can delete an organization" is a query, not a scan.
    """

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    permission = models.CharField(max_length=100)

    class Meta:
        ordering = ["permission"]
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"],
                name="uniq_permission_per_role",
            ),
        ]

    def __str__(self) -> str:
        return self.permission


class Membership(models.Model):
    """A user's place in an organization, and the role they hold there.

    An invited member has a row but no permissions: permission resolution
    considers only ACTIVE memberships, so an unaccepted invitation grants
    nothing.
    """

    class Status(models.TextChoices):
        INVITED = "invited", "Invited"
        ACTIVE = "active", "Active"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    # PROTECT, not CASCADE: deleting a role must never silently delete the people
    # who held it. Services refuse to delete a role that is still in use.
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.INVITED,
    )
    joined_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["organization_id", "user_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "organization"],
                name="uniq_membership_per_user_and_organization",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} in {self.organization.slug}"


class Invitation(models.Model):
    """An outstanding invitation, keyed on an email address.

    This deliberately does not subclass domains.accounts.models.TokenBase.
    TokenBase is keyed on a User foreign key, and the entire point of an
    invitation is that the recipient may not have an account yet. It reuses the
    *hashing* — domains.accounts.tokens.hash_token — not the model, so there is
    still exactly one audited hashing implementation in the codebase.

    Only the hash is stored, so a database read cannot yield a live join link.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    email = models.EmailField()
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="invitations")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    # SET_NULL: an inviter who leaves must not take pending invitations with them.
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_invitations",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Backstop for the race select_for_update() in
            # domains.organizations.services._create_invitation_superseding_pending
            # cannot cover on its own: two concurrent invite_member calls for an
            # address with no existing pending invitation both find nothing to
            # lock. This constraint is what makes the loser fail loudly (as an
            # IntegrityError the service retries) instead of both succeeding and
            # leaving two live tokens for the same address.
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=models.Q(accepted_at__isnull=True),
                name="uniq_pending_invitation_per_org_and_email",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.email} -> {self.organization.slug}"
