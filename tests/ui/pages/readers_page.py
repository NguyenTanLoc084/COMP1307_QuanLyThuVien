"""Page Object for Readers Management page (R02)."""

from __future__ import annotations

from tests.ui.pages.base_page import BasePage


class ReadersPage(BasePage):
    def open(self) -> None:
        self.open_path("/readers")

    def create_reader(
        self,
        code: str,
        name: str,
        card_type: str = "SINH_VIEN",
        status: str = "ACTIVE",
        debt: int = 0,
    ) -> None:
        self.by_testid("reader-code-input").fill(code)
        self.by_testid("reader-name-input").fill(name)
        self.by_testid("reader-type-select").select_option(card_type)
        self.by_testid("reader-status-select").select_option(status)
        self.by_testid("reader-debt-input").fill(str(debt))
        self.by_testid("reader-submit-btn").click()
        self.page.wait_for_load_state("networkidle")

    def row_by_code(self, code: str):
        return self.page.locator(f"tr[data-code='{code}']")
