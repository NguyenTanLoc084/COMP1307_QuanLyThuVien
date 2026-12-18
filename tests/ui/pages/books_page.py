"""Page Object for Books Management page (R01)."""

from __future__ import annotations

from tests.ui.pages.base_page import BasePage


class BooksPage(BasePage):
    def open(self) -> None:
        self.open_path("/books")

    def create_book(
        self, isbn: str, title: str, author: str, price: int, copies: int
    ) -> None:
        self.by_testid("book-isbn-input").fill(isbn)
        self.by_testid("book-title-input").fill(title)
        self.by_testid("book-author-input").fill(author)
        self.by_testid("book-price-input").fill(str(price))
        self.by_testid("book-copies-input").fill(str(copies))
        self.by_testid("book-submit-btn").click()
        self.page.wait_for_load_state("networkidle")

    def filter_books(
        self, title: str = "", author: str = "", status: str = ""
    ) -> None:
        self.by_testid("filter-book-title").fill(title)
        self.by_testid("filter-book-author").fill(author)
        self.by_testid("filter-book-status").select_option(status)
        self.by_testid("filter-book-submit").click()
        self.page.wait_for_load_state("networkidle")

    def rows_count(self) -> int:
        return self.page.locator("[data-testid^='book-row-']").count()

    def row_by_isbn(self, isbn: str):
        return self.page.locator(f"tr[data-isbn='{isbn}']")
