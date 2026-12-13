"""End-to-end Playwright UI tests using Page Object Model (R01 - R04)."""

from __future__ import annotations

from datetime import date, timedelta

from playwright.sync_api import Page, expect

from tests.ui.pages.books_page import BooksPage
from tests.ui.pages.loans_page import LoansPage
from tests.ui.pages.readers_page import ReadersPage


def test_ui_r01_create_and_filter_book(page: Page, live_server_url: str) -> None:
    books_page = BooksPage(page, live_server_url)
    books_page.open()

    books_page.create_book(
        isbn="9786041088882",
        title="Giáo trình Kiểm thử Hộp đen",
        author="Tác giả UI",
        price=145_000,
        copies=3,
    )
    expect(books_page.success_alert).to_contain_text("Giáo trình Kiểm thử Hộp đen")
    expect(books_page.row_by_isbn("9786041088882")).to_be_visible()

    books_page.filter_books(title="Hộp đen", status="CON_SACH")
    assert books_page.rows_count() == 1


def test_ui_r01_reject_invalid_isbn_displays_error(page: Page, live_server_url: str) -> None:
    books_page = BooksPage(page, live_server_url)
    books_page.open()

    books_page.create_book(
        isbn="12345ABC",
        title="Sách ISBN sai",
        author="Tác giả UI",
        price=100_000,
        copies=2,
    )
    expect(books_page.error_alert).to_contain_text("10 hoặc 13 ký tự số")


def test_ui_r01_empty_numeric_fields_show_friendly_error(
    page: Page, live_server_url: str
) -> None:
    books_page = BooksPage(page, live_server_url)
    books_page.open()

    books_page.by_testid("book-isbn-input").fill("9786041077771")
    books_page.by_testid("book-title-input").fill("Sách thiếu giá bìa")
    books_page.by_testid("book-author-input").fill("Tác giả UI")
    books_page.by_testid("book-price-input").fill("")
    books_page.by_testid("book-copies-input").fill("")
    books_page.by_testid("book-submit-btn").click()
    page.wait_for_load_state("networkidle")

    expect(books_page.error_alert).to_contain_text("số nguyên hợp lệ")


def test_ui_r02_create_reader_and_verify_limits(page: Page, live_server_url: str) -> None:
    readers_page = ReadersPage(page, live_server_url)
    readers_page.open()

    readers_page.create_reader(
        code="DG201",
        name="Độc giả Giảng viên UI",
        card_type="GIANG_VIEN",
        status="ACTIVE",
        debt=0,
    )
    expect(readers_page.success_alert).to_contain_text("Độc giả Giảng viên UI")
    row = readers_page.row_by_code("DG201")
    expect(row).to_be_visible()
    expect(row).to_contain_text("10 cuốn / 30 ngày")


def test_ui_r03_borrow_and_renew_loan_successfully(page: Page, live_server_url: str) -> None:
    loans_page = LoansPage(page, live_server_url)
    loans_page.open()

    today = date.today().isoformat()
    loans_page.create_loan(reader_id=1, book_id=6, loan_date=today)
    expect(loans_page.success_alert).to_contain_text("Tạo phiếu mượn")

    loan_id = loans_page.latest_loan_id()
    expect(loans_page.by_testid(f"loan-status-{loan_id}")).to_have_text("DANG_MUON")

    loans_page.renew_loan(loan_id)
    expect(loans_page.success_alert).to_contain_text("Gia hạn phiếu")
    expect(loans_page.by_testid(f"loan-status-{loan_id}")).to_have_text("GIA_HAN")
    expect(loans_page.by_testid(f"loan-renew-count-{loan_id}")).to_have_text("1")


def test_ui_r03_borrow_denied_for_expired_card(page: Page, live_server_url: str) -> None:
    loans_page = LoansPage(page, live_server_url)
    loans_page.open()

    # Reader 4 has EXPIRED status
    loans_page.create_loan(reader_id=4, book_id=1)
    expect(loans_page.error_alert).to_contain_text("hết hạn")


def test_ui_r04_return_overdue_over_30_days_shows_fine_and_locks_card(
    page: Page, live_server_url: str
) -> None:
    loans_page = LoansPage(page, live_server_url)
    loans_page.open()

    # Reader 3 (THUONG, 7 days) borrows Book 6 (price 110,000)
    borrow_date = date(2026, 2, 1)
    return_date = borrow_date + timedelta(days=7 + 31)  # 31 days overdue
    loans_page.create_loan(reader_id=3, book_id=6, loan_date=borrow_date.isoformat())
    loan_id = loans_page.latest_loan_id()

    loans_page.return_loan(loan_id, return_date=return_date.isoformat())
    # Cap = 200% * 110,000 = 220,000 VND
    expect(loans_page.success_alert).to_contain_text("220,000 VNĐ")
    expect(loans_page.success_alert).to_contain_text("khóa")
    expect(loans_page.by_testid(f"loan-status-{loan_id}")).to_have_text("DA_TRA")

    readers_page = ReadersPage(page, live_server_url)
    readers_page.open()
    expect(readers_page.by_testid("reader-status-3")).to_have_text("LOCKED")
