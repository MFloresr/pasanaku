from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = "Clave-Segura-2026"


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """With the real settings (`--ds=config.settings`) the limits are real and would add up from test to test."""
    cache.clear()


def make_user(username):
    return User.objects.create_user(username=username, email=f"{username}@example.com", password=PASSWORD)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def admin_user(db):
    return make_user("ana")


@pytest.fixture
def users(db):
    return [make_user(name) for name in ("luis", "marta", "pedro")]


@pytest.fixture
def admin_client(admin_user):
    return client_for(admin_user)


@pytest.fixture
def anon(db):
    return APIClient()


GROUP_DATA = {
    "name": "Pasanaku de la oficina",
    "amount": "50.00",
    "currency": "EUR",
    "frequency": "mensual",
    "max_participants": 4,
}


@pytest.fixture
def group_data():
    return {**GROUP_DATA, "start_date": str(timezone.localdate() + timedelta(days=7))}


@pytest.fixture
def draft_group(admin_client, group_data):
    """A draft group created through the API by the admin."""
    response = admin_client.post("/api/v1/groups/", group_data, format="json")
    assert response.status_code == 201, response.data
    return response.json()


@pytest.fixture
def full_draft(draft_group, users):
    """Draft group with the admin plus three members."""
    for user in users:
        assert client_for(user).post("/api/v1/groups/join/", {"code": draft_group["invite_code"]}, format="json").status_code == 200
    return draft_group


@pytest.fixture
def active_group(admin_client, full_draft):
    response = admin_client.post(f"/api/v1/groups/{full_draft['id']}/start/", {"order_mode": "random"}, format="json")
    assert response.status_code == 200, response.data
    return response.json()
