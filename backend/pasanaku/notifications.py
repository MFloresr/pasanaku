"""Push notifications to the participants' phones (Web Push). Free, no provider account: the browser's own push service delivers them.

`send_push` is the only door: a new channel (SMS, e-mail...) would be added next to it without touching the reminder logic.
"""

import json
import logging

from django.conf import settings
from pywebpush import WebPushException, webpush

from .models import PushSubscription

logger = logging.getLogger(__name__)

# How long the push service keeps a notification if the phone is off or out of coverage. Not 0: Windows'
# push service answers 400 to a notification that expires at once (the library's default).
PUSH_TTL_SECONDS = 12 * 3600


def push_enabled() -> bool:
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def send_push(user, title: str, body: str, url: str = "/dashboard") -> int:
    """Sends a notification to every phone of the user. Returns how many accepted it.

    A subscription the push service reports as gone (404/410) is deleted, so we stop trying with it.
    """
    if not push_enabled():
        return 0
    payload = json.dumps({"title": title, "body": body, "url": url})
    delivered = 0
    for sub in PushSubscription.objects.filter(user=user):
        try:
            webpush(
                subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
                data=payload,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_CLAIM_EMAIL},
                ttl=PUSH_TTL_SECONDS,
                timeout=10,
            )
            delivered += 1
        except WebPushException as error:
            status = getattr(error.response, "status_code", None)
            if status in (404, 410):
                sub.delete()
            else:
                logger.warning("Push rechazado (%s) para la suscripción %s", status, sub.pk)
        except Exception:  # a network failure must not stop the rest of the reminders
            logger.exception("No se pudo enviar el push a la suscripción %s", sub.pk)
    return delivered
