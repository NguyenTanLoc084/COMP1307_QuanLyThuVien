"""Automated REST API tests covering R01 - R04."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# R01: Books CRUD, validation, and filtering
# ---------------------------------------------------------------------------


def test_r01_create_update_delete_book_lifecycle(client: TestClient) -> None:
    create_resp = client.post(
        "/api/books",
        json={
            "isbn": "9786041099991",
            "ten_sach": "Kiểm thử tự động với Pytest",
            "tac_gia": "Tác giả Kiểm thử",
            "gia_bia": 150_000,
            "so_ban_sao": 4,
        },
    )
    assert create_resp.status_code == 201
    book = create_resp.json()
    assert book["isbn"] == "9786041099991"
    assert book["con_sach"] is True

    update_resp = client.put(
        f"/api/books/{book['id']}",
        json={
            "isbn": "9786041099991",
            "ten_sach": "Kiểm thử tự động nâng cao",
            "tac_gia": "Tác giả Kiểm thử",
            "gia_bia": 180_000,
            "so_ban_sao": 0,
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["con_sach"] is False

    delete_resp = client.delete(f"/api/books/{book['id']}")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["deleted"] is True


@pytest.mark.parametrize(
    ("payload", "desc"),
    [
        (
            {
                "isbn": "12345",
                "ten_sach": "Sách hợp lệ",
                "tac_gia": "Tác giả A",
                "gia_bia": 50_000,
                "so_ban_sao": 2,
            },
            "ISBN invalid length",
        ),
        (
            {
                "isbn": "1234567890",
                "ten_sach": "A",
                "tac_gia": "Tác giả A",
                "gia_bia": 50_000,
                "so_ban_sao": 2,
            },
            "Title too short",
        ),
        (
            {
                "isbn": "1234567890",
                "ten_sach": "Sách hợp lệ",
                "tac_gia": "Tác giả A",
                "gia_bia": 9_999,
                "so_ban_sao": 2,
            },
            "Price below minimum",
        ),
        (
            {
                "isbn": "1234567890",
                "ten_sach": "Sách hợp lệ",
                "tac_gia": "Tác giả A",
                "gia_bia": 5_000_001,
                "so_ban_sao": 2,
            },
            "Price above maximum",
        ),
        (
            {
                "isbn": "1234567890",
                "ten_sach": "Sách hợp lệ",
                "tac_gia": "Tác giả A",
                "gia_bia": 50_000,
                "so_ban_sao": 501,
            },
            "Copies above maximum",
        ),
    ],
)
def test_r01_book_validation_constraints(client: TestClient, payload: dict, desc: str) -> None:
    resp = client.post("/api/books", json=payload)
    assert resp.status_code == 422, f"Expected 422 for {desc}"


def test_r01_filter_books_by_title_author_and_availability(client: TestClient) -> None:
    resp_available = client.get("/api/books", params={"trang_thai": "CON_SACH"})
    assert resp_available.status_code == 200
    assert all(b["so_ban_sao"] > 0 for b in resp_available.json())

    resp_out = client.get("/api/books", params={"trang_thai": "HET_SACH"})
    assert resp_out.status_code == 200
    assert len(resp_out.json()) >= 1
    assert all(b["so_ban_sao"] == 0 for b in resp_out.json())

    resp_search = client.get("/api/books", params={"ten_sach": "Python", "tac_gia": "Mẫu F"})
    assert resp_search.status_code == 200
    assert len(resp_search.json()) == 1


# ---------------------------------------------------------------------------
# R02: Readers & Card types
# ---------------------------------------------------------------------------


def test_r02_create_and_update_reader_card_types(client: TestClient) -> None:
    create_resp = client.post(
        "/api/readers",
        json={
            "ma_doc_gia": "DG100",
            "ho_ten": "Độc giả Kiểm thử 100",
            "loai_the": "GIANG_VIEN",
            "trang_thai_the": "ACTIVE",
            "no_phat": 0,
        },
    )
    assert create_resp.status_code == 201
    reader = create_resp.json()
    assert reader["han_muc"] == 10
    assert reader["thoi_han_muon"] == 30

    update_resp = client.put(
        f"/api/readers/{reader['id']}",
        json={
            "ho_ten": "Độc giả Kiểm thử 100 Updated",
            "loai_the": "THUONG",
            "trang_thai_the": "EXPIRED",
            "no_phat": 15_000,
        },
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["han_muc"] == 3
    assert updated["thoi_han_muon"] == 7
    assert updated["trang_thai_the"] == "EXPIRED"
    assert updated["no_phat"] == 15_000


# ---------------------------------------------------------------------------
# R03: Borrowing, Renewing, and Eligibility denials
# ---------------------------------------------------------------------------


def test_r03_borrow_and_renew_once_then_block_second_renew(client: TestClient) -> None:
    today = date.today()
    # Reader 1 (DG001, SINH_VIEN, ACTIVE) borrows Book 6 (6 copies)
    borrow_resp = client.post(
        "/api/loans",
        json={"book_id": 6, "reader_id": 1, "ngay_muon": today.isoformat()},
    )
    assert borrow_resp.status_code == 201
    loan = borrow_resp.json()
    assert loan["trang_thai"] == "DANG_MUON"
    expected_due = today + timedelta(days=14)
    assert loan["han_tra"] == expected_due.isoformat()

    # First renewal succeeds (+7 days)
    renew1 = client.post(f"/api/loans/{loan['id']}/renew")
    assert renew1.status_code == 200
    renewed = renew1.json()
    assert renewed["trang_thai"] == "GIA_HAN"
    assert renewed["so_lan_gia_han"] == 1
    assert renewed["han_tra"] == (expected_due + timedelta(days=7)).isoformat()

    # Second renewal must fail
    renew2 = client.post(f"/api/loans/{loan['id']}/renew")
    assert renew2.status_code == 400
    assert "tối đa 1 lần" in renew2.json()["detail"]


def test_r03_borrow_denied_for_expired_locked_and_out_of_stock(client: TestClient) -> None:
    # Reader 4 is EXPIRED
    resp_expired = client.post("/api/loans", json={"book_id": 1, "reader_id": 4})
    assert resp_expired.status_code == 400
    assert "hết hạn" in resp_expired.json()["detail"]

    # Reader 5 is LOCKED with debt
    resp_locked = client.post("/api/loans", json={"book_id": 1, "reader_id": 5})
    assert resp_locked.status_code == 400
    assert "bị khóa" in resp_locked.json()["detail"]

    # Book 5 has 0 copies
    resp_out = client.post("/api/loans", json={"book_id": 5, "reader_id": 1})
    assert resp_out.status_code == 400
    assert "hết bản sao" in resp_out.json()["detail"]


def test_r03_cannot_renew_overdue_loan(client: TestClient) -> None:
    # Seeded loan #2 is QUA_HAN
    resp = client.post("/api/loans/2/renew")
    assert resp.status_code == 400
    assert "quá hạn" in resp.json()["detail"]


def test_r01_reject_unicode_digits_in_isbn(client: TestClient) -> None:
    resp = client.post(
        "/api/books",
        json={
            "isbn": "٠١٢٣٤٥٦٧٨٩",
            "ten_sach": "Sách ISBN ký tự Unicode",
            "tac_gia": "Tác giả A",
            "gia_bia": 50_000,
            "so_ban_sao": 1,
        },
    )
    assert resp.status_code == 422


@pytest.mark.parametrize(
    ("isbn", "title"),
    [("12345", "Sách hợp lệ"), ("123456789A", "Sách hợp lệ"), ("1234567890", "A")],
)
def test_r01_database_check_constraints_reject_invalid_rows(
    client: TestClient, isbn: str, title: str
) -> None:
    import sqlite3

    from app.database import get_db_path

    conn = sqlite3.connect(get_db_path())
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO books (isbn, ten_sach, tac_gia, gia_bia, so_ban_sao) VALUES (?, ?, 'Tác giả', 50000, 1)",
                (isbn, title),
            )
    finally:
        conn.close()


def test_seed_available_copies_exclude_active_loans(client: TestClient) -> None:
    books = {b["id"]: b["so_ban_sao"] for b in client.get("/api/books").json()}
    assert books[1] == 4 and books[2] == 2


def test_r03_borrow_denied_when_active_reader_has_debt(client: TestClient) -> None:
    reader = client.post(
        "/api/readers",
        json={
            "ma_doc_gia": "DG_DEBT",
            "ho_ten": "Độc giả Có Nợ Phạt",
            "loai_the": "SINH_VIEN",
            "trang_thai_the": "ACTIVE",
            "no_phat": 10_000,
        },
    ).json()
    resp = client.post("/api/loans", json={"book_id": 1, "reader_id": reader["id"]})
    assert resp.status_code == 400
    assert "nợ phạt" in resp.json()["detail"]


def test_r03_borrow_denied_when_reader_reaches_card_limit(client: TestClient) -> None:
    reader = client.post(
        "/api/readers",
        json={
            "ma_doc_gia": "DG_LIMIT",
            "ho_ten": "Độc giả Đạt Hạn Mức",
            "loai_the": "THUONG",
            "trang_thai_the": "ACTIVE",
            "no_phat": 0,
        },
    ).json()
    for _ in range(3):
        ok_resp = client.post("/api/loans", json={"book_id": 6, "reader_id": reader["id"]})
        assert ok_resp.status_code == 201

    denied_resp = client.post("/api/loans", json={"book_id": 6, "reader_id": reader["id"]})
    assert denied_resp.status_code == 400
    assert "hạn mức" in denied_resp.json()["detail"]


# ---------------------------------------------------------------------------
# R04: Fine calculation, card lock > 30 days, lost book, and 200% cap
# ---------------------------------------------------------------------------


def test_r04_return_overdue_over_30_days_locks_reader_card(client: TestClient) -> None:
    # Create fresh loan for Reader 3 (THUONG: 7 days) & Book 1 (price 120,000)
    borrow_date = date(2026, 1, 1)
    loan = client.post(
        "/api/loans",
        json={"book_id": 1, "reader_id": 3, "ngay_muon": borrow_date.isoformat()},
    ).json()
    # Due date = 2026-01-08; return 31 days overdue => 2026-02-08
    # Raw fine = 7*5000 + 24*10000 + 50000 = 325,000 -> capped at 200% of 120,000 = 240,000
    ret_resp = client.post(
        f"/api/loans/{loan['id']}/return",
        json={"trang_thai_sach": "DA_TRA", "ngay_tra": "2026-02-08"},
    )
    assert ret_resp.status_code == 200
    body = ret_resp.json()
    assert body["tien_phat"] == 240_000
    assert body["khoa_the"] is True

    # Verify reader card is now LOCKED and debt updated
    readers = client.get("/api/readers").json()
    reader3 = next(r for r in readers if r["id"] == 3)
    assert reader3["trang_thai_the"] == "LOCKED"
    assert reader3["no_phat"] == 240_000


def test_r04_report_lost_book_adds_cover_price_and_does_not_restock(client: TestClient) -> None:
    books_before = client.get("/api/books").json()
    book4_before = next(b for b in books_before if b["id"] == 4)
    copies_before = book4_before["so_ban_sao"]
    price = book4_before["gia_bia"]  # 95,000

    borrow_date = date(2026, 3, 1)
    loan = client.post(
        "/api/loans",
        json={"book_id": 4, "reader_id": 1, "ngay_muon": borrow_date.isoformat()},
    ).json()
    # Due date = 2026-03-15; report lost 5 days late => 2026-03-20
    # Fine = 5*5000 + 95,000 = 120,000 (<= 190,000 cap)
    ret_resp = client.post(
        f"/api/loans/{loan['id']}/return",
        json={"trang_thai_sach": "MAT_SACH", "ngay_tra": "2026-03-20"},
    )
    assert ret_resp.status_code == 200
    body = ret_resp.json()
    assert body["tien_phat"] == 5 * 5_000 + price
    assert body["khoa_the"] is False

    books_after = client.get("/api/books").json()
    book4_after = next(b for b in books_after if b["id"] == 4)
    assert book4_after["so_ban_sao"] == copies_before - 1


def test_r03_return_date_before_borrow_date_rejected(client: TestClient) -> None:
    """Regression test: returning a book with ngay_tra < ngay_muon must be rejected (HTTP 400)."""
    borrow_date = date(2026, 5, 10)
    loan = client.post(
        "/api/loans",
        json={"book_id": 6, "reader_id": 1, "ngay_muon": borrow_date.isoformat()},
    ).json()

    invalid_return = client.post(
        f"/api/loans/{loan['id']}/return",
        json={"trang_thai_sach": "DA_TRA", "ngay_tra": "2026-05-05"},
    )
    assert invalid_return.status_code == 400
    assert "trước ngày mượn" in invalid_return.json()["detail"]
