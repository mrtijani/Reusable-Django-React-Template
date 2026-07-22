"""Demonstration tasks proving worker and beat are wired correctly.

These exist to satisfy Phase 1's acceptance criteria and to model the shape of a
task. Delete them once real tasks exist.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="tasks.demo.echo")
def echo(message: str) -> str:
    """Return the message, so an on-demand task can be observed end to end."""
    logger.info("demo echo task received: %s", message)
    return f"echo: {message}"


@shared_task(name="tasks.demo.heartbeat")
def heartbeat() -> str:
    """Fire on a schedule, so beat can be observed in the logs."""
    logger.info("celery beat heartbeat")
    return "heartbeat ok"
