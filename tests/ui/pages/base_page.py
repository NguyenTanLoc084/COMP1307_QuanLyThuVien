"""Base Page Object using stable data-testid locators."""

from __future__ import annotations

from playwright.sync_api import Locator, Page


class BasePage:
    def __init__(self, page: Page, base_url: str) -> None:
        self.page = page
        self.base_url = base_url.rstrip("/")

    def open_path(self, path: str) -> None:
        self.page.goto(f"{self.base_url}{path}", wait_until="networkidle")

    def by_testid(self, testid: str) -> Locator:
        return self.page.get_by_test_id(testid)

    @property
    def success_alert(self) -> Locator:
        return self.by_testid("alert-success")

    @property
    def error_alert(self) -> Locator:
        return self.by_testid("alert-error")
