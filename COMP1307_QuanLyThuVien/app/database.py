"""SQLite database connection, schema initialization, and synthetic seeding."""

from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "library.db"


def get_db_path() -> str:
    """Return active SQLite database path (configurable via LIBRARY_DB_PATH)."""
    return os.environ.get("LIBRARY_DB_PATH", str(DEFAULT_DB_PATH))


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with row_factory and foreign keys enabled."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency yielding a SQLite connection."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db(seed: bool = True) -> None:
    """Create tables if missing and insert synthetic sample data on first run."""
    db_path = Path(get_db_path())
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                isbn TEXT NOT NULL UNIQUE CHECK (
                    length(isbn) IN (10, 13) AND isbn NOT GLOB '*[^0-9]*'
                ),
                ten_sach TEXT NOT NULL CHECK (length(ten_sach) BETWEEN 2 AND 150),
                tac_gia TEXT NOT NULL,
                gia_bia INTEGER NOT NULL CHECK (gia_bia >= 10000 AND gia_bia <= 5000000),
                so_ban_sao INTEGER NOT NULL CHECK (so_ban_sao >= 0 AND so_ban_sao <= 500)
            );

            CREATE TABLE IF NOT EXISTS readers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_doc_gia TEXT NOT NULL UNIQUE,
                ho_ten TEXT NOT NULL,
                loai_the TEXT NOT NULL CHECK (loai_the IN ('SINH_VIEN', 'GIANG_VIEN', 'THUONG')),
                trang_thai_the TEXT NOT NULL CHECK (trang_thai_the IN ('ACTIVE', 'EXPIRED', 'LOCKED')),
                no_phat INTEGER NOT NULL DEFAULT 0 CHECK (no_phat >= 0)
            );

            CREATE TABLE IF NOT EXISTS loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id INTEGER NOT NULL,
                reader_id INTEGER NOT NULL,
                ngay_muon TEXT NOT NULL,
                han_tra TEXT NOT NULL,
                ngay_tra TEXT,
                so_lan_gia_han INTEGER NOT NULL DEFAULT 0,
                trang_thai TEXT NOT NULL CHECK (
                    trang_thai IN ('DANG_MUON', 'GIA_HAN', 'QUA_HAN', 'DA_TRA', 'MAT_SACH')
                ),
                tien_phat INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE RESTRICT,
                FOREIGN KEY (reader_id) REFERENCES readers (id) ON DELETE RESTRICT
            );
            """
        )

        if seed:
            book_count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
            reader_count = conn.execute("SELECT COUNT(*) FROM readers").fetchone()[0]
            if book_count == 0 and reader_count == 0:
                _seed_synthetic_data(conn)

        conn.commit()
    finally:
        conn.close()


def _seed_synthetic_data(conn: sqlite3.Connection) -> None:
    """Populate purely synthetic records (no real personal information)."""
    sample_books = [
        ("9786041000011", "Kiểm thử phần mềm cơ bản", "Tác giả Mẫu A", 120_000, 4),
        ("9786041000028", "Cấu trúc dữ liệu và giải thuật", "Tác giả Mẫu B", 150_000, 2),
        ("9786041000035", "Thiết kế hệ thống hướng đối tượng", "Tác giả Mẫu C", 200_000, 2),
        ("6041000042", "Nhập môn cơ sở dữ liệu", "Tác giả Mẫu D", 95_000, 4),
        ("9786041000059", "Kỹ nghệ yêu cầu phần mềm", "Tác giả Mẫu E", 180_000, 0),
        ("6041000066", "Lập trình Python thực hành", "Tác giả Mẫu F", 110_000, 6),
    ]
    conn.executemany(
        "INSERT INTO books (isbn, ten_sach, tac_gia, gia_bia, so_ban_sao) VALUES (?, ?, ?, ?, ?)",
        sample_books,
    )

    sample_readers = [
        ("DG001", "Độc giả Sinh viên 01", "SINH_VIEN", "ACTIVE", 0),
        ("DG002", "Độc giả Giảng viên 01", "GIANG_VIEN", "ACTIVE", 0),
        ("DG003", "Độc giả Thường 01", "THUONG", "ACTIVE", 0),
        ("DG004", "Độc giả Hết hạn 01", "SINH_VIEN", "EXPIRED", 0),
        ("DG005", "Độc giả Bị khóa 01", "THUONG", "LOCKED", 50_000),
    ]
    conn.executemany(
        "INSERT INTO readers (ma_doc_gia, ho_ten, loai_the, trang_thai_the, no_phat) VALUES (?, ?, ?, ?, ?)",
        sample_readers,
    )

    today = date.today()
    # 1. Active loan (not overdue)
    loan1_start = (today - timedelta(days=2)).isoformat()
    loan1_due = (today + timedelta(days=12)).isoformat()
    # 2. Overdue loan (10 days overdue)
    loan2_start = (today - timedelta(days=24)).isoformat()
    loan2_due = (today - timedelta(days=10)).isoformat()
    # 3. Returned loan
    loan3_start = (today - timedelta(days=20)).isoformat()
    loan3_due = (today - timedelta(days=6)).isoformat()
    loan3_return = (today - timedelta(days=7)).isoformat()

    sample_loans = [
        (1, 1, loan1_start, loan1_due, None, 0, "DANG_MUON", 0),
        (2, 2, loan2_start, loan2_due, None, 0, "QUA_HAN", 0),
        (3, 3, loan3_start, loan3_due, loan3_return, 0, "DA_TRA", 0),
    ]
    conn.executemany(
        """
        INSERT INTO loans (book_id, reader_id, ngay_muon, han_tra, ngay_tra, so_lan_gia_han, trang_thai, tien_phat)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        sample_loans,
    )
