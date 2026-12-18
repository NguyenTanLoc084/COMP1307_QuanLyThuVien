"""Page Object for Loans Management page (R03 - R04)."""

from __future__ import annotations

from typing import Optional

from tests.ui.pages.base_page import BasePage


class LoansPage(BasePage):
    def open(self) -> None:
        self.open_path("/loans")

    def create_loan(
        self, reader_id: int, book_id: int, loan_date: Optional[str] = None
    ) -> None:
        self.by_testid("loan-reader-select").select_option(str(reader_id))
        self.by_testid("loan-book-select").select_option(str(book_id))
        if loan_date is not None:
            self.by_testid("loan-date-input").fill(loan_date)
        self.by_testid("loan-submit-btn").click()
        self.page.wait_for_load_state("networkidle")

    def renew_loan(self, loan_id: int) -> None:
        self.by_testid(f"loan-renew-btn-{loan_id}").click()
        self.page.wait_for_load_state("networkidle")

    def return_loan(self, loan_id: int, return_date: Optional[str] = None) -> None:
        if return_date is not None:
            self.by_testid(f"loan-return-date-{loan_id}").fill(return_date)
        self.by_testid(f"loan-return-btn-{loan_id}").click()
        self.page.wait_for_load_state("networkidle")

    def report_lost(self, loan_id: int, return_date: Optional[str] = None) -> None:
        if return_date is not None:
            self.by_testid(f"loan-lost-date-{loan_id}").fill(return_date)
        self.by_testid(f"loan-lost-btn-{loan_id}").click()
        self.page.wait_for_load_state("networkidle")

    def latest_loan_id(self) -> int:
        first_row = self.page.locator("[data-testid^='loan-row-']").first
        testid = first_row.get_attribute("data-testid")
        assert testid is not None
        return int(testid.replace("loan-row-", ""))
