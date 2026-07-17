import pytest
from playwright.sync_api import Page, expect

from tests.factories import AppUserFactory

pytestmark = pytest.mark.django_db(transaction=True)


def test_edit_user_flow(page: Page, live_server):
    user = AppUserFactory(username="e2e-user", email="before@example.com")

    page.goto(f"{live_server.url}/")
    page.locator("tr", has_text=user.username).get_by_role("link", name="Edit").click()

    page.locator("#id_email").fill("after@example.com")
    page.get_by_role("button", name="Save").click()

    page.wait_for_url(f"{live_server.url}/")
    row = page.locator("tr", has_text=user.username)
    expect(row).to_contain_text("after@example.com")
