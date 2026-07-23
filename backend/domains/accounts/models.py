"""Identity data.

This module may import django.db and django.contrib.auth — the ORM and the
password hashers are the domain's own storage and cryptography, not a delivery
concern. It must not import django.http, rest_framework, api, tasks, or
integrations. See backend/tests/test_architecture.py.
"""

from __future__ import annotations

from typing import Any, ClassVar

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager["User"]):
    """Creates users with an email identifier instead of a username."""

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        if not email:
            raise ValueError("An email address is required.")
        extra.setdefault("is_active", False)
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra: Any) -> User:
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if extra["is_staff"] is not True or extra["is_superuser"] is not True:
            raise ValueError("A superuser must have is_staff and is_superuser set.")
        # A superuser is created by an operator, not by self-registration, so it
        # skips the verification gate that create_user applies.
        extra["is_active"] = True
        extra.setdefault("email_verified_at", timezone.now())
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """A person who can authenticate.

    Organization membership and roles live in domains/organizations — this model
    deliberately knows nothing about them, so identity stays separable from
    tenancy.
    """

    email = models.EmailField(unique=True)
    # blank=True/default="" keeps createsuperuser (email+password only) and the
    # migration for existing rows both valid; registration enforces non-blank
    # itself, at the serializer, because that is a signup policy, not an
    # identity-storage rule.
    first_name = models.CharField(max_length=150, blank=True, default="")
    last_name = models.CharField(max_length=150, blank=True, default="")
    is_active = models.BooleanField(
        default=False,
        help_text="False until the email address is verified.",
    )
    is_staff = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)

    objects: UserManager = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email

    @property
    def is_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class TokenBase(models.Model):
    """A single-use, expiring, hashed token.

    Only the hash is stored, so a database read cannot yield a live link.
    Nothing here can reconstruct the plaintext.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="%(class)ss")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.user_id})"


class EmailVerificationToken(TokenBase):
    pass


class PasswordResetToken(TokenBase):
    pass
