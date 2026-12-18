"""Pydantic schemas and validation constraints for R01 - R04."""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


ISBN_PATTERN = re.compile(r"^([0-9]{10}|[0-9]{13})$")


class BookBase(BaseModel):
    isbn: str = Field(..., description="Mã ISBN gồm 10 hoặc 13 chữ số")
    ten_sach: str = Field(..., description="Tên sách từ 2 đến 150 ký tự")
    tac_gia: str = Field(..., description="Tên tác giả từ 2 đến 100 ký tự")
    gia_bia: int = Field(..., ge=10_000, le=5_000_000, description="Giá bìa 10.000 - 5.000.000 VNĐ")
    so_ban_sao: int = Field(..., ge=0, le=500, description="Số bản sao từ 0 đến 500")

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, value: str) -> str:
        cleaned = value.strip()
        if not ISBN_PATTERN.match(cleaned):
            raise ValueError("Mã ISBN phải gồm đúng 10 hoặc 13 ký tự số")
        return cleaned

    @field_validator("ten_sach")
    @classmethod
    def validate_ten_sach(cls, value: str) -> str:
        cleaned = value.strip()
        if not (2 <= len(cleaned) <= 150):
            raise ValueError("Tên sách phải có độ dài từ 2 đến 150 ký tự")
        return cleaned

    @field_validator("tac_gia")
    @classmethod
    def validate_tac_gia(cls, value: str) -> str:
        cleaned = value.strip()
        if not (2 <= len(cleaned) <= 100):
            raise ValueError("Tên tác giả phải có độ dài từ 2 đến 100 ký tự")
        return cleaned


class BookCreate(BookBase):
    pass


class BookUpdate(BookBase):
    pass


class BookOut(BookBase):
    id: int
    con_sach: bool


class ReaderBase(BaseModel):
    ma_doc_gia: str = Field(..., description="Mã độc giả định danh duy nhất")
    ho_ten: str = Field(..., description="Họ tên độc giả")
    loai_the: Literal["SINH_VIEN", "GIANG_VIEN", "THUONG"]
    trang_thai_the: Literal["ACTIVE", "EXPIRED", "LOCKED"] = "ACTIVE"
    no_phat: int = Field(0, ge=0, description="Tổng tiền nợ phạt (VNĐ)")

    @field_validator("ma_doc_gia")
    @classmethod
    def validate_ma_doc_gia(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not (2 <= len(cleaned) <= 20):
            raise ValueError("Mã độc giả phải từ 2 đến 20 ký tự")
        return cleaned

    @field_validator("ho_ten")
    @classmethod
    def validate_ho_ten(cls, value: str) -> str:
        cleaned = value.strip()
        if not (2 <= len(cleaned) <= 100):
            raise ValueError("Họ tên độc giả phải từ 2 đến 100 ký tự")
        return cleaned


class ReaderCreate(ReaderBase):
    pass


class ReaderUpdate(BaseModel):
    ho_ten: str
    loai_the: Literal["SINH_VIEN", "GIANG_VIEN", "THUONG"]
    trang_thai_the: Literal["ACTIVE", "EXPIRED", "LOCKED"]
    no_phat: int = Field(0, ge=0)

    @field_validator("ho_ten")
    @classmethod
    def validate_ho_ten(cls, value: str) -> str:
        cleaned = value.strip()
        if not (2 <= len(cleaned) <= 100):
            raise ValueError("Họ tên độc giả phải từ 2 đến 100 ký tự")
        return cleaned


class ReaderOut(ReaderBase):
    id: int
    han_muc: int
    thoi_han_muon: int
    so_sach_dang_muon: int


class LoanCreate(BaseModel):
    book_id: int = Field(..., gt=0)
    reader_id: int = Field(..., gt=0)
    ngay_muon: Optional[date] = None


class LoanRenewRequest(BaseModel):
    ngay_gia_han: Optional[date] = None


class LoanReturnRequest(BaseModel):
    trang_thai_sach: Literal["DA_TRA", "MAT_SACH"] = "DA_TRA"
    ngay_tra: Optional[date] = None


class LoanOut(BaseModel):
    id: int
    book_id: int
    book_title: str
    book_isbn: str
    book_price: int
    reader_id: int
    reader_code: str
    reader_name: str
    ngay_muon: str
    han_tra: str
    ngay_tra: Optional[str] = None
    so_lan_gia_han: int
    trang_thai: str
    tien_phat: int
