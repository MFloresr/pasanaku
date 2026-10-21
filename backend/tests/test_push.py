import json

import pytest
from pywebpush import WebPushException

from pasanaku import notifications
from pasanaku.models import PushSubscription

from .conftest import client_for, make_user

ENDPOINT = "https://push.example.com/send/abc123"
SUB = {"endpoint": ENDPOINT, "keys": {"p256dh": "BPublicKeyOfThePhone", "auth": "authsecret"}}


class Response:
    def __init__(self, status_code):
        self.status_code = status_code


@pytest.fixture
def push_on(settings):
    settings.VAPID_PUBLIC_KEY = "BPUBLICKEYOFTHESERVER"
    settings.VAPID_PRIVATE_KEY = "privatekeyoftheserver"
    settings.VAPID_CLAIM_EMAIL = "mailto:admin@example.com"


@pytest.fixture
def sent(monkeypatch):
    """Replaces the real push service: records every notification instead of sending it."""
    calls = []
    monkeypatch.setattr(notifications, "webpush", lambda **kw: calls.append(kw))
    return calls


# --- The server's key -------------------------------------------------------------------------


def test_push_is_off_until_the_keys_are_configured(admin_client, settings):
    settings.VAPID_PUBLIC_KEY = settings.VAPID_PRIVATE_KEY = ""
    assert admin_client.get("/api/v1/push/public-key/").json() == {"enabled": False, "public_key": None}


def test_public_key_is_given_when_configured(admin_client, push_on):
    assert admin_client.get("/api/v1/push/public-key/").json() == {"enabled": True, "public_key": "BPUBLICKEYOFTHESERVER"}


def test_push_endpoints_need_login(anon, push_on):
    for method, url in [(anon.get, "/api/v1/push/public-key/"), (anon.post, "/api/v1/push/subscribe/"), (anon.get, "/api/v1/push/devices/"), (anon.post, "/api/v1/push/test/")]:
        assert method(url).status_code == 401


# --- Turning reminders on and off on a phone --------------------------------------------------


def test_subscribe_stores_the_phone(admin_client, admin_user, push_on):
    assert admin_client.post("/api/v1/push/subscribe/", SUB, format="json", HTTP_USER_AGENT="Chrome Android").status_code == 201
    sub = PushSubscription.objects.get()
    assert sub.user == admin_user and sub.endpoint == ENDPOINT and sub.user_agent == "Chrome Android"


def test_subscribing_twice_does_not_duplicate(admin_client, push_on):
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json")
    admin_client.post("/api/v1/push/subscribe/", {**SUB, "keys": {"p256dh": "NewKey", "auth": "newauth"}}, format="json")
    assert PushSubscription.objects.count() == 1 and PushSubscription.objects.get().p256dh == "NewKey"


def test_a_phone_follows_the_last_person_who_turned_it_on(admin_client, push_on, db):
    other = client_for(make_user("otra"))
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json")
    other.post("/api/v1/push/subscribe/", SUB, format="json")
    assert PushSubscription.objects.get().user.username == "otra"


def test_subscribe_fails_clearly_when_push_is_off(admin_client, settings):
    settings.VAPID_PUBLIC_KEY = settings.VAPID_PRIVATE_KEY = ""
    response = admin_client.post("/api/v1/push/subscribe/", SUB, format="json")
    assert response.status_code == 503 and response.json()["code"] == "push_disabled"


@pytest.mark.parametrize("bad", [{"endpoint": "http://insecure.example.com/x", "keys": SUB["keys"]}, {"endpoint": ENDPOINT}, {"endpoint": "no-es-url", "keys": SUB["keys"]}, {"endpoint": ENDPOINT, "keys": {"p256dh": "x"}}])
def test_subscribe_validates_the_data(admin_client, push_on, bad):
    assert admin_client.post("/api/v1/push/subscribe/", bad, format="json").status_code == 400


def test_at_most_ten_phones_per_person(admin_client, push_on):
    for i in range(10):
        assert admin_client.post("/api/v1/push/subscribe/", {**SUB, "endpoint": f"{ENDPOINT}/{i}"}, format="json").status_code == 201
    assert admin_client.post("/api/v1/push/subscribe/", {**SUB, "endpoint": f"{ENDPOINT}/extra"}, format="json").json()["code"] == "too_many_devices"


def test_devices_lists_only_mine_and_unsubscribe_only_removes_mine(admin_client, push_on, db):
    other = client_for(make_user("otra"))
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json")
    other.post("/api/v1/push/subscribe/", {**SUB, "endpoint": ENDPOINT + "/otra"}, format="json")
    assert [d["endpoint"] for d in admin_client.get("/api/v1/push/devices/").json()] == [ENDPOINT]
    assert admin_client.post("/api/v1/push/unsubscribe/", {"endpoint": ENDPOINT + "/otra"}, format="json").status_code == 204  # not mine: nothing happens
    assert PushSubscription.objects.count() == 2
    admin_client.post("/api/v1/push/unsubscribe/", {"endpoint": ENDPOINT}, format="json")
    assert PushSubscription.objects.count() == 1


# --- Sending ----------------------------------------------------------------------------------


def test_test_notification_goes_to_my_phones(admin_client, push_on, sent):
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json")
    assert admin_client.post("/api/v1/push/test/").json() == {"sent": 1}
    call = sent[0]
    assert call["subscription_info"]["endpoint"] == ENDPOINT and call["subscription_info"]["keys"]["auth"] == "authsecret"
    assert call["vapid_claims"] == {"sub": "mailto:admin@example.com"}
    assert call["ttl"] == notifications.PUSH_TTL_SECONDS > 0  # a TTL of 0 is rejected by Windows' push service
    assert json.loads(call["data"])["title"] == "Pasanaku"


def test_a_phone_that_no_longer_exists_is_removed(admin_client, admin_user, push_on, monkeypatch):
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json")

    def gone(**kw):
        raise WebPushException("gone", response=Response(410))

    monkeypatch.setattr(notifications, "webpush", gone)
    assert notifications.send_push(admin_user, "t", "b") == 0
    assert PushSubscription.objects.count() == 0


def test_a_temporary_failure_keeps_the_phone(admin_client, admin_user, push_on, monkeypatch):
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json")

    def busy(**kw):
        raise WebPushException("busy", response=Response(503))

    monkeypatch.setattr(notifications, "webpush", busy)
    assert notifications.send_push(admin_user, "t", "b") == 0
    assert PushSubscription.objects.count() == 1


def test_one_failing_phone_does_not_stop_the_others(admin_client, admin_user, push_on, monkeypatch):
    for i in range(2):
        admin_client.post("/api/v1/push/subscribe/", {**SUB, "endpoint": f"{ENDPOINT}/{i}"}, format="json")
    done = []

    def flaky(**kw):
        if kw["subscription_info"]["endpoint"].endswith("/1"):
            raise ConnectionError("sin red")
        done.append(kw)

    monkeypatch.setattr(notifications, "webpush", flaky)
    assert notifications.send_push(admin_user, "t", "b") == 1 and len(done) == 1


def test_nothing_is_sent_when_push_is_off(admin_user, settings, sent):
    settings.VAPID_PUBLIC_KEY = settings.VAPID_PRIVATE_KEY = ""
    assert notifications.send_push(admin_user, "t", "b") == 0 and sent == []


def test_generate_vapid_keys_prints_a_usable_pair(capsys):
    from django.core.management import call_command

    call_command("generate_vapid_keys")
    out = capsys.readouterr().out
    public = next(line for line in out.splitlines() if line.startswith("VAPID_PUBLIC_KEY=")).split("=", 1)[1]
    private = next(line for line in out.splitlines() if line.startswith("VAPID_PRIVATE_KEY=")).split("=", 1)[1]
    assert len(public) == 87 and public.startswith("B")  # uncompressed P-256 point, base64url
    assert len(private) == 43


def test_deleting_the_account_removes_the_phones_and_the_export_lists_them(admin_client, admin_user, push_on):
    admin_client.post("/api/v1/push/subscribe/", SUB, format="json", HTTP_USER_AGENT="Pixel")
    assert admin_client.get("/api/v1/auth/me/export/").json()["push_devices"][0]["device"] == "Pixel"
    from .conftest import PASSWORD

    assert admin_client.delete("/api/v1/auth/me/", {"password": PASSWORD}, format="json").status_code == 204
    assert PushSubscription.objects.count() == 0
