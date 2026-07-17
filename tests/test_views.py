import pytest
from django.urls import reverse

from tests.factories import AppUserFactory

pytestmark = pytest.mark.django_db


def test_index_returns_200_and_lists_seeded_users(client):
    users = AppUserFactory.create_batch(3)

    response = client.get(reverse("index"))

    assert response.status_code == 200
    assert response.templates[0].name == "hello/index.html"
    for user in users:
        assert user.username.encode() in response.content


def test_edit_get_returns_200_and_prefills_current_values(client):
    user = AppUserFactory(username="prefill-me")

    response = client.get(reverse("user_edit", args=[user.pk]))

    assert response.status_code == 200
    assert response.templates[0].name == "hello/user_edit.html"
    assert response.context["form"].initial["username"] == "prefill-me"


def test_edit_get_nonexistent_pk_returns_404(client):
    # CHARACTERIZATION: current behaviour, not necessarily correct.
    response = client.get(reverse("user_edit", args=[999999]))

    assert response.status_code == 404


def test_edit_post_valid_change_persists_and_redirects(client):
    user = AppUserFactory(first_name="Before")

    response = client.post(
        reverse("user_edit", args=[user.pk]),
        data={
            "username": user.username,
            "email": user.email,
            "phone_number": user.phone_number,
            "first_name": "After",
            "last_name": user.last_name,
            "is_active": "on" if user.is_active else "",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("index")
    user.refresh_from_db()
    assert user.first_name == "After"


def test_edit_post_invalid_input_rerenders_with_errors(client):
    # CHARACTERIZATION: current behaviour, not necessarily correct.
    user = AppUserFactory()

    response = client.post(
        reverse("user_edit", args=[user.pk]),
        data={
            "username": user.username,
            "email": user.email,
            "phone_number": "not-a-phone-number",
            "first_name": user.first_name,
            "last_name": user.last_name,
            "is_active": "on" if user.is_active else "",
        },
    )

    assert response.status_code == 200
    assert response.templates[0].name == "hello/user_edit.html"
    assert response.context["form"].is_valid() is False
    assert "phone_number" in response.context["form"].errors
    user.refresh_from_db()
    assert user.phone_number != "not-a-phone-number"
