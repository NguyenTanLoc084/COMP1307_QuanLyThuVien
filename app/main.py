"""FastAPI backend and Jinja2 Web UI for Library Management (COMP1307)."""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.database import get_db, init_db
from app.models import (
    BookCreate,
    BookOut,
    BookUpdate,
    LoanCreate,
    LoanOut,
    LoanRenewRequest,
    LoanReturnRequest,
    ReaderCreate,
    ReaderOut,
    ReaderUpdate,
)
from app.services.rules import (
    HAN_MUC_LOAI_THE,
    SO_NGAY_GIA_HAN,
    THOI_HAN_MUON_LOAI_THE,
    kiem_tra_dieu_kien_muon,
    tinh_ngay_hen_tra,
    tinh_tien_phat,
)

BASE_DIR = Path(__file__).resolve().parent
ACTIVE_LOAN_STATUSES = ("DANG_MUON", "GIA_HAN", "QUA_HAN")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Hệ thống Quản lý Thư viện (COMP1307)",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _sync_overdue_loans(conn: sqlite3.Connection, ref_date: Optional[date] = None) -> None:
    """Mark active loans past their due date as QUA_HAN."""
    today_iso = (ref_date or date.today()).isoformat()
    conn.execute(
        """
        UPDATE loans
        SET trang_thai = 'QUA_HAN'
        WHERE trang_thai IN ('DANG_MUON', 'GIA_HAN') AND han_tra < ?
        """,
        (today_iso,),
    )
    conn.commit()


def _book_row_to_out(row: sqlite3.Row) -> BookOut:
    return BookOut(
        id=row["id"],
        isbn=row["isbn"],
        ten_sach=row["ten_sach"],
        tac_gia=row["tac_gia"],
        gia_bia=row["gia_bia"],
        so_ban_sao=row["so_ban_sao"],
        con_sach=row["so_ban_sao"] > 0,
    )


def _count_active_loans(conn: sqlite3.Connection, reader_id: int) -> int:
    row = conn.execute(
        """
        SELECT COUNT(*) FROM loans
        WHERE reader_id = ? AND trang_thai IN ('DANG_MUON', 'GIA_HAN', 'QUA_HAN')
        """,
        (reader_id,),
    ).fetchone()
    return int(row[0])


def _reader_row_to_out(conn: sqlite3.Connection, row: sqlite3.Row) -> ReaderOut:
    loai_the = row["loai_the"]
    return ReaderOut(
        id=row["id"],
        ma_doc_gia=row["ma_doc_gia"],
        ho_ten=row["ho_ten"],
        loai_the=loai_the,
        trang_thai_the=row["trang_thai_the"],
        no_phat=row["no_phat"],
        han_muc=HAN_MUC_LOAI_THE[loai_the],
        thoi_han_muon=THOI_HAN_MUON_LOAI_THE[loai_the],
        so_sach_dang_muon=_count_active_loans(conn, row["id"]),
    )


def _fetch_loans(conn: sqlite3.Connection, trang_thai: Optional[str] = None) -> List[LoanOut]:
    _sync_overdue_loans(conn)
    query = """
        SELECT
            l.id, l.book_id, b.ten_sach AS book_title, b.isbn AS book_isbn,
            b.gia_bia AS book_price,
            l.reader_id, r.ma_doc_gia AS reader_code, r.ho_ten AS reader_name,
            l.ngay_muon, l.han_tra, l.ngay_tra,
            l.so_lan_gia_han, l.trang_thai, l.tien_phat
        FROM loans l
        JOIN books b ON b.id = l.book_id
        JOIN readers r ON r.id = l.reader_id
    """
    params: List[Any] = []
    if trang_thai:
        query += " WHERE l.trang_thai = ?"
        params.append(trang_thai)
    query += " ORDER BY l.id DESC"
    rows = conn.execute(query, params).fetchall()
    return [LoanOut(**dict(row)) for row in rows]


def _fetch_loan_by_id(conn: sqlite3.Connection, loan_id: int) -> Optional[LoanOut]:
    row = conn.execute(
        """
        SELECT
            l.id, l.book_id, b.ten_sach AS book_title, b.isbn AS book_isbn,
            b.gia_bia AS book_price,
            l.reader_id, r.ma_doc_gia AS reader_code, r.ho_ten AS reader_name,
            l.ngay_muon, l.han_tra, l.ngay_tra,
            l.so_lan_gia_han, l.trang_thai, l.tien_phat
        FROM loans l
        JOIN books b ON b.id = l.book_id
        JOIN readers r ON r.id = l.reader_id
        WHERE l.id = ?
        """,
        (loan_id,),
    ).fetchone()
    return LoanOut(**dict(row)) if row else None


def _query_books(
    conn: sqlite3.Connection,
    ten_sach: Optional[str] = None,
    tac_gia: Optional[str] = None,
    trang_thai: Optional[str] = None,
) -> List[BookOut]:
    sql = "SELECT * FROM books WHERE 1=1"
    params: List[Any] = []
    if ten_sach and ten_sach.strip():
        sql += " AND LOWER(ten_sach) LIKE ?"
        params.append(f"%{ten_sach.strip().lower()}%")
    if tac_gia and tac_gia.strip():
        sql += " AND LOWER(tac_gia) LIKE ?"
        params.append(f"%{tac_gia.strip().lower()}%")
    if trang_thai == "CON_SACH":
        sql += " AND so_ban_sao > 0"
    elif trang_thai == "HET_SACH":
        sql += " AND so_ban_sao = 0"
    sql += " ORDER BY id DESC"
    rows = conn.execute(sql, params).fetchall()
    return [_book_row_to_out(r) for r in rows]


def _redirect_with_message(path: str, msg: Optional[str] = None, err: Optional[str] = None) -> RedirectResponse:
    params: Dict[str, str] = {}
    if msg:
        params["msg"] = msg
    if err:
        params["err"] = err
    url = f"{path}?{urlencode(params)}" if params else path
    return RedirectResponse(url=url, status_code=303)


def _format_validation_error(exc: ValidationError) -> str:
    messages = []
    for err in exc.errors():
        raw = err.get("msg", "Dữ liệu không hợp lệ")
        if raw.startswith("Value error, "):
            raw = raw.replace("Value error, ", "", 1)
        messages.append(raw)
    return "; ".join(messages)


# ---------------------------------------------------------------------------
# Core domain actions shared by REST API and Web UI
# ---------------------------------------------------------------------------


def _create_loan_action(conn: sqlite3.Connection, payload: LoanCreate) -> LoanOut:
    _sync_overdue_loans(conn)
    book = conn.execute("SELECT * FROM books WHERE id = ?", (payload.book_id,)).fetchone()
    if not book:
        raise HTTPException(status_code=404, detail="Không tìm thấy sách")

    reader = conn.execute("SELECT * FROM readers WHERE id = ?", (payload.reader_id,)).fetchone()
    if not reader:
        raise HTTPException(status_code=404, detail="Không tìm thấy độc giả")

    so_sach_dang_muon = _count_active_loans(conn, reader["id"])
    check = kiem_tra_dieu_kien_muon(
        loai_the=reader["loai_the"],
        trang_thai_the=reader["trang_thai_the"],
        so_sach_dang_muon=so_sach_dang_muon,
        so_ban_sao_con=book["so_ban_sao"],
        no_phat=reader["no_phat"],
    )
    if not check["duoc_muon"]:
        raise HTTPException(status_code=400, detail=check["ly_do"])

    ngay_muon = payload.ngay_muon or date.today()
    han_tra = tinh_ngay_hen_tra(ngay_muon, reader["loai_the"])
    trang_thai = "QUA_HAN" if han_tra < date.today() else "DANG_MUON"

    cursor = conn.execute(
        """
        INSERT INTO loans (book_id, reader_id, ngay_muon, han_tra, ngay_tra, so_lan_gia_han, trang_thai, tien_phat)
        VALUES (?, ?, ?, ?, NULL, 0, ?, 0)
        """,
        (book["id"], reader["id"], ngay_muon.isoformat(), han_tra.isoformat(), trang_thai),
    )
    conn.execute("UPDATE books SET so_ban_sao = so_ban_sao - 1 WHERE id = ?", (book["id"],))
    conn.commit()

    loan = _fetch_loan_by_id(conn, cursor.lastrowid)
    assert loan is not None
    return loan


def _renew_loan_action(
    conn: sqlite3.Connection, loan_id: int, ngay_gia_han: Optional[date] = None
) -> LoanOut:
    row = conn.execute("SELECT * FROM loans WHERE id = ?", (loan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu mượn")

    if row["trang_thai"] in ("DA_TRA", "MAT_SACH"):
        raise HTTPException(status_code=400, detail="Phiếu mượn đã kết thúc, không thể gia hạn")

    check_date = ngay_gia_han or date.today()
    han_tra_cu = date.fromisoformat(row["han_tra"])
    if check_date > han_tra_cu or row["trang_thai"] == "QUA_HAN":
        conn.execute("UPDATE loans SET trang_thai = 'QUA_HAN' WHERE id = ?", (loan_id,))
        conn.commit()
        raise HTTPException(status_code=400, detail="Phiếu mượn đã quá hạn, không thể gia hạn")

    if row["so_lan_gia_han"] >= 1 or row["trang_thai"] == "GIA_HAN":
        raise HTTPException(status_code=400, detail="Phiếu mượn đã được gia hạn tối đa 1 lần")

    han_tra_moi = han_tra_cu + timedelta(days=SO_NGAY_GIA_HAN)
    conn.execute(
        """
        UPDATE loans
        SET han_tra = ?, so_lan_gia_han = so_lan_gia_han + 1, trang_thai = 'GIA_HAN'
        WHERE id = ?
        """,
        (han_tra_moi.isoformat(), loan_id),
    )
    conn.commit()
    loan = _fetch_loan_by_id(conn, loan_id)
    assert loan is not None
    return loan


def _return_loan_action(
    conn: sqlite3.Connection, loan_id: int, payload: LoanReturnRequest
) -> Dict[str, Any]:
    row = conn.execute(
        """
        SELECT l.*, b.gia_bia
        FROM loans l
        JOIN books b ON b.id = l.book_id
        WHERE l.id = ?
        """,
        (loan_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu mượn")

    if row["trang_thai"] in ("DA_TRA", "MAT_SACH"):
        raise HTTPException(status_code=400, detail="Phiếu mượn này đã được xử lý trả/mất sách")

    ngay_tra = payload.ngay_tra or date.today()
    ngay_muon = date.fromisoformat(row["ngay_muon"])
    if ngay_tra < ngay_muon:
        raise HTTPException(
            status_code=400,
            detail="Ngày trả không được trước ngày mượn",
        )
    han_tra = date.fromisoformat(row["han_tra"])
    so_ngay_qua_han = (ngay_tra - han_tra).days

    ket_qua_phat = tinh_tien_phat(
        so_ngay_qua_han=so_ngay_qua_han,
        gia_bia=int(row["gia_bia"]),
        trang_thai_sach=payload.trang_thai_sach,
    )
    tien_phat = ket_qua_phat["tien_phat"]
    khoa_the = ket_qua_phat["khoa_the"]

    conn.execute(
        """
        UPDATE loans
        SET trang_thai = ?, ngay_tra = ?, tien_phat = ?
        WHERE id = ?
        """,
        (payload.trang_thai_sach, ngay_tra.isoformat(), tien_phat, loan_id),
    )

    if payload.trang_thai_sach == "DA_TRA":
        conn.execute(
            "UPDATE books SET so_ban_sao = MIN(500, so_ban_sao + 1) WHERE id = ?",
            (row["book_id"],),
        )

    if tien_phat > 0:
        conn.execute(
            "UPDATE readers SET no_phat = no_phat + ? WHERE id = ?",
            (tien_phat, row["reader_id"]),
        )

    if khoa_the:
        conn.execute(
            "UPDATE readers SET trang_thai_the = 'LOCKED' WHERE id = ?",
            (row["reader_id"],),
        )

    conn.commit()
    loan = _fetch_loan_by_id(conn, loan_id)
    assert loan is not None
    return {
        "loan": loan.model_dump(),
        "so_ngay_qua_han": max(0, so_ngay_qua_han),
        "tien_phat": tien_phat,
        "khoa_the": khoa_the,
    }


# ---------------------------------------------------------------------------
# REST API Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/health")
def api_health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/books", response_model=List[BookOut])
def api_list_books(
    ten_sach: Optional[str] = Query(default=None),
    tac_gia: Optional[str] = Query(default=None),
    trang_thai: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> List[BookOut]:
    return _query_books(conn, ten_sach=ten_sach, tac_gia=tac_gia, trang_thai=trang_thai)


@app.post("/api/books", response_model=BookOut, status_code=201)
def api_create_book(payload: BookCreate, conn: sqlite3.Connection = Depends(get_db)) -> BookOut:
    try:
        cursor = conn.execute(
            "INSERT INTO books (isbn, ten_sach, tac_gia, gia_bia, so_ban_sao) VALUES (?, ?, ?, ?, ?)",
            (payload.isbn, payload.ten_sach, payload.tac_gia, payload.gia_bia, payload.so_ban_sao),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Mã ISBN đã tồn tại trong hệ thống")

    row = conn.execute("SELECT * FROM books WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _book_row_to_out(row)


@app.put("/api/books/{book_id}", response_model=BookOut)
def api_update_book(
    book_id: int, payload: BookUpdate, conn: sqlite3.Connection = Depends(get_db)
) -> BookOut:
    existing = conn.execute("SELECT id FROM books WHERE id = ?", (book_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Không tìm thấy sách")

    try:
        conn.execute(
            """
            UPDATE books
            SET isbn = ?, ten_sach = ?, tac_gia = ?, gia_bia = ?, so_ban_sao = ?
            WHERE id = ?
            """,
            (payload.isbn, payload.ten_sach, payload.tac_gia, payload.gia_bia, payload.so_ban_sao, book_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Mã ISBN đã tồn tại ở sách khác")

    row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    return _book_row_to_out(row)


@app.delete("/api/books/{book_id}")
def api_delete_book(book_id: int, conn: sqlite3.Connection = Depends(get_db)) -> Dict[str, Any]:
    existing = conn.execute("SELECT id FROM books WHERE id = ?", (book_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Không tìm thấy sách")

    active_count = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE book_id = ? AND trang_thai IN ('DANG_MUON', 'GIA_HAN', 'QUA_HAN')",
        (book_id,),
    ).fetchone()[0]
    if active_count > 0:
        raise HTTPException(status_code=400, detail="Không thể xóa sách đang có phiếu mượn chưa trả")

    conn.execute("DELETE FROM loans WHERE book_id = ?", (book_id,))
    conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()
    return {"deleted": True, "id": book_id}


@app.get("/api/readers", response_model=List[ReaderOut])
def api_list_readers(conn: sqlite3.Connection = Depends(get_db)) -> List[ReaderOut]:
    rows = conn.execute("SELECT * FROM readers ORDER BY id DESC").fetchall()
    return [_reader_row_to_out(conn, r) for r in rows]


@app.post("/api/readers", response_model=ReaderOut, status_code=201)
def api_create_reader(payload: ReaderCreate, conn: sqlite3.Connection = Depends(get_db)) -> ReaderOut:
    try:
        cursor = conn.execute(
            """
            INSERT INTO readers (ma_doc_gia, ho_ten, loai_the, trang_thai_the, no_phat)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.ma_doc_gia,
                payload.ho_ten,
                payload.loai_the,
                payload.trang_thai_the,
                payload.no_phat,
            ),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Mã độc giả đã tồn tại")

    row = conn.execute("SELECT * FROM readers WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _reader_row_to_out(conn, row)


@app.put("/api/readers/{reader_id}", response_model=ReaderOut)
def api_update_reader(
    reader_id: int, payload: ReaderUpdate, conn: sqlite3.Connection = Depends(get_db)
) -> ReaderOut:
    existing = conn.execute("SELECT id FROM readers WHERE id = ?", (reader_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Không tìm thấy độc giả")

    conn.execute(
        """
        UPDATE readers
        SET ho_ten = ?, loai_the = ?, trang_thai_the = ?, no_phat = ?
        WHERE id = ?
        """,
        (payload.ho_ten, payload.loai_the, payload.trang_thai_the, payload.no_phat, reader_id),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM readers WHERE id = ?", (reader_id,)).fetchone()
    return _reader_row_to_out(conn, row)


@app.get("/api/loans", response_model=List[LoanOut])
def api_list_loans(
    trang_thai: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> List[LoanOut]:
    return _fetch_loans(conn, trang_thai=trang_thai)


@app.post("/api/loans", response_model=LoanOut, status_code=201)
def api_create_loan(payload: LoanCreate, conn: sqlite3.Connection = Depends(get_db)) -> LoanOut:
    return _create_loan_action(conn, payload)


@app.post("/api/loans/{loan_id}/renew", response_model=LoanOut)
def api_renew_loan(
    loan_id: int,
    payload: Optional[LoanRenewRequest] = None,
    conn: sqlite3.Connection = Depends(get_db),
) -> LoanOut:
    ngay_gia_han = payload.ngay_gia_han if payload else None
    return _renew_loan_action(conn, loan_id, ngay_gia_han=ngay_gia_han)


@app.post("/api/loans/{loan_id}/return")
def api_return_loan(
    loan_id: int,
    payload: LoanReturnRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> Dict[str, Any]:
    return _return_loan_action(conn, loan_id, payload)


# ---------------------------------------------------------------------------
# Web UI Routes (Jinja2 HTML)
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
def ui_dashboard(request: Request, conn: sqlite3.Connection = Depends(get_db)) -> HTMLResponse:
    _sync_overdue_loans(conn)
    total_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    available_books = conn.execute("SELECT COUNT(*) FROM books WHERE so_ban_sao > 0").fetchone()[0]
    total_readers = conn.execute("SELECT COUNT(*) FROM readers").fetchone()[0]
    active_loans = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE trang_thai IN ('DANG_MUON', 'GIA_HAN', 'QUA_HAN')"
    ).fetchone()[0]
    overdue_loans = conn.execute("SELECT COUNT(*) FROM loans WHERE trang_thai = 'QUA_HAN'").fetchone()[0]
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_nav": "home",
            "stats": {
                "total_books": total_books,
                "available_books": available_books,
                "total_readers": total_readers,
                "active_loans": active_loans,
                "overdue_loans": overdue_loans,
            },
        },
    )


@app.get("/books", response_class=HTMLResponse)
def ui_books(
    request: Request,
    ten_sach: Optional[str] = Query(default=None),
    tac_gia: Optional[str] = Query(default=None),
    trang_thai: Optional[str] = Query(default=None),
    edit_id: Optional[int] = Query(default=None),
    msg: Optional[str] = Query(default=None),
    err: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> HTMLResponse:
    books = _query_books(conn, ten_sach=ten_sach, tac_gia=tac_gia, trang_thai=trang_thai)
    edit_book = None
    if edit_id:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (edit_id,)).fetchone()
        if row:
            edit_book = _book_row_to_out(row)
    return templates.TemplateResponse(
        request=request,
        name="books.html",
        context={
            "active_nav": "books",
            "books": books,
            "edit_book": edit_book,
            "filters": {
                "ten_sach": ten_sach or "",
                "tac_gia": tac_gia or "",
                "trang_thai": trang_thai or "",
            },
            "msg": msg,
            "err": err,
        },
    )


@app.post("/books/create")
def ui_create_book(
    isbn: str = Form(""),
    ten_sach: str = Form(""),
    tac_gia: str = Form(""),
    gia_bia: str = Form(""),
    so_ban_sao: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
) -> RedirectResponse:
    try:
        try:
            gia_bia_int = int(gia_bia.strip())
            so_ban_sao_int = int(so_ban_sao.strip())
        except ValueError:
            return _redirect_with_message("/books", err="Giá bìa và số bản sao phải là số nguyên hợp lệ")

        payload = BookCreate(
            isbn=isbn,
            ten_sach=ten_sach,
            tac_gia=tac_gia,
            gia_bia=gia_bia_int,
            so_ban_sao=so_ban_sao_int,
        )
        api_create_book(payload, conn)
        return _redirect_with_message("/books", msg=f"Đã thêm sách '{payload.ten_sach}' thành công")
    except ValidationError as exc:
        return _redirect_with_message("/books", err=_format_validation_error(exc))
    except HTTPException as exc:
        return _redirect_with_message("/books", err=str(exc.detail))


@app.post("/books/{book_id}/update")
def ui_update_book(
    book_id: int,
    isbn: str = Form(""),
    ten_sach: str = Form(""),
    tac_gia: str = Form(""),
    gia_bia: str = Form(""),
    so_ban_sao: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
) -> RedirectResponse:
    try:
        try:
            gia_bia_int = int(gia_bia.strip())
            so_ban_sao_int = int(so_ban_sao.strip())
        except ValueError:
            return _redirect_with_message("/books", err="Giá bìa và số bản sao phải là số nguyên hợp lệ")

        payload = BookUpdate(
            isbn=isbn,
            ten_sach=ten_sach,
            tac_gia=tac_gia,
            gia_bia=gia_bia_int,
            so_ban_sao=so_ban_sao_int,
        )
        api_update_book(book_id, payload, conn)
        return _redirect_with_message("/books", msg=f"Đã cập nhật sách '{payload.ten_sach}'")
    except ValidationError as exc:
        return _redirect_with_message("/books", err=_format_validation_error(exc))
    except HTTPException as exc:
        return _redirect_with_message("/books", err=str(exc.detail))


@app.post("/books/{book_id}/delete")
def ui_delete_book(book_id: int, conn: sqlite3.Connection = Depends(get_db)) -> RedirectResponse:
    try:
        api_delete_book(book_id, conn)
        return _redirect_with_message("/books", msg="Đã xóa sách thành công")
    except HTTPException as exc:
        return _redirect_with_message("/books", err=str(exc.detail))


@app.get("/readers", response_class=HTMLResponse)
def ui_readers(
    request: Request,
    edit_id: Optional[int] = Query(default=None),
    msg: Optional[str] = Query(default=None),
    err: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> HTMLResponse:
    rows = conn.execute("SELECT * FROM readers ORDER BY id DESC").fetchall()
    readers = [_reader_row_to_out(conn, r) for r in rows]
    edit_reader = None
    if edit_id:
        row = conn.execute("SELECT * FROM readers WHERE id = ?", (edit_id,)).fetchone()
        if row:
            edit_reader = _reader_row_to_out(conn, row)
    return templates.TemplateResponse(
        request=request,
        name="readers.html",
        context={
            "active_nav": "readers",
            "readers": readers,
            "edit_reader": edit_reader,
            "msg": msg,
            "err": err,
        },
    )


@app.post("/readers/create")
def ui_create_reader(
    ma_doc_gia: str = Form(""),
    ho_ten: str = Form(""),
    loai_the: str = Form(""),
    trang_thai_the: str = Form("ACTIVE"),
    no_phat: str = Form("0"),
    conn: sqlite3.Connection = Depends(get_db),
) -> RedirectResponse:
    try:
        try:
            no_phat_int = int(no_phat.strip())
        except ValueError:
            return _redirect_with_message("/readers", err="Tiền nợ phạt phải là số nguyên hợp lệ")

        payload = ReaderCreate(
            ma_doc_gia=ma_doc_gia,
            ho_ten=ho_ten,
            loai_the=loai_the,  # type: ignore[arg-type]
            trang_thai_the=trang_thai_the,  # type: ignore[arg-type]
            no_phat=no_phat_int,
        )
        api_create_reader(payload, conn)
        return _redirect_with_message("/readers", msg=f"Đã thêm độc giả '{payload.ho_ten}'")
    except ValidationError as exc:
        return _redirect_with_message("/readers", err=_format_validation_error(exc))
    except HTTPException as exc:
        return _redirect_with_message("/readers", err=str(exc.detail))


@app.post("/readers/{reader_id}/update")
def ui_update_reader(
    reader_id: int,
    ho_ten: str = Form(""),
    loai_the: str = Form(""),
    trang_thai_the: str = Form(""),
    no_phat: str = Form("0"),
    conn: sqlite3.Connection = Depends(get_db),
) -> RedirectResponse:
    try:
        try:
            no_phat_int = int(no_phat.strip())
        except ValueError:
            return _redirect_with_message("/readers", err="Tiền nợ phạt phải là số nguyên hợp lệ")

        payload = ReaderUpdate(
            ho_ten=ho_ten,
            loai_the=loai_the,  # type: ignore[arg-type]
            trang_thai_the=trang_thai_the,  # type: ignore[arg-type]
            no_phat=no_phat_int,
        )
        api_update_reader(reader_id, payload, conn)
        return _redirect_with_message("/readers", msg=f"Đã cập nhật độc giả '{payload.ho_ten}'")
    except ValidationError as exc:
        return _redirect_with_message("/readers", err=_format_validation_error(exc))
    except HTTPException as exc:
        return _redirect_with_message("/readers", err=str(exc.detail))


@app.get("/loans", response_class=HTMLResponse)
def ui_loans(
    request: Request,
    trang_thai: Optional[str] = Query(default=None),
    msg: Optional[str] = Query(default=None),
    err: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> HTMLResponse:
    loans = _fetch_loans(conn, trang_thai=trang_thai)
    books = _query_books(conn)
    reader_rows = conn.execute("SELECT * FROM readers ORDER BY id ASC").fetchall()
    readers = [_reader_row_to_out(conn, r) for r in reader_rows]
    return templates.TemplateResponse(
        request=request,
        name="loans.html",
        context={
            "active_nav": "loans",
            "loans": loans,
            "books": books,
            "readers": readers,
            "filter_status": trang_thai or "",
            "today_iso": date.today().isoformat(),
            "msg": msg,
            "err": err,
        },
    )


@app.post("/loans/create")
def ui_create_loan(
    book_id: int = Form(...),
    reader_id: int = Form(...),
    ngay_muon: Optional[str] = Form(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> RedirectResponse:
    try:
        parsed_date = date.fromisoformat(ngay_muon) if ngay_muon and ngay_muon.strip() else None
        payload = LoanCreate(book_id=book_id, reader_id=reader_id, ngay_muon=parsed_date)
        loan = _create_loan_action(conn, payload)
        return _redirect_with_message(
            "/loans",
            msg=f"Tạo phiếu mượn #{loan.id} thành công (Hạn trả: {loan.han_tra})",
        )
    except ValueError:
        return _redirect_with_message("/loans", err="Ngày mượn không hợp lệ")
    except HTTPException as exc:
        return _redirect_with_message("/loans", err=str(exc.detail))


@app.post("/loans/{loan_id}/renew")
def ui_renew_loan(loan_id: int, conn: sqlite3.Connection = Depends(get_db)) -> RedirectResponse:
    try:
        loan = _renew_loan_action(conn, loan_id)
        return _redirect_with_message(
            "/loans",
            msg=f"Gia hạn phiếu #{loan.id} thành công (Hạn trả mới: {loan.han_tra})",
        )
    except HTTPException as exc:
        return _redirect_with_message("/loans", err=str(exc.detail))


@app.post("/loans/{loan_id}/return")
def ui_return_loan(
    loan_id: int,
    trang_thai_sach: str = Form("DA_TRA"),
    ngay_tra: Optional[str] = Form(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> RedirectResponse:
    try:
        parsed_date = date.fromisoformat(ngay_tra) if ngay_tra and ngay_tra.strip() else None
        payload = LoanReturnRequest(
            trang_thai_sach=trang_thai_sach,  # type: ignore[arg-type]
            ngay_tra=parsed_date,
        )
        result = _return_loan_action(conn, loan_id, payload)
        fine = result["tien_phat"]
        locked_note = " (Thẻ độc giả đã bị khóa do quá hạn > 30 ngày)" if result["khoa_the"] else ""
        return _redirect_with_message(
            "/loans",
            msg=f"Đã cập nhật phiếu #{loan_id} ({trang_thai_sach}). Tiền phạt: {fine:,} VNĐ{locked_note}",
        )
    except ValueError:
        return _redirect_with_message("/loans", err="Ngày trả không hợp lệ")
    except HTTPException as exc:
        return _redirect_with_message("/loans", err=str(exc.detail))
