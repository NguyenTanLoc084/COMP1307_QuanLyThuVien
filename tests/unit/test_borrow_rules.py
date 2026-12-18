"""Unit tests (EP, BVA, and white-box branch coverage) for borrow rules."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pytest

from app.services.rules import kiem_tra_dieu_kien_muon, tinh_ngay_hen_tra

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "borrow_rules_ep_bva.csv"


def _load_borrow_cases():
    cases = []
    with DATA_FILE.open(encoding="utf-8") as fp:
        for row in csv.DictReader(fp):
            cases.append(
                pytest.param(
                    row["loai_the"],
                    row["trang_thai_the"],
                    int(row["so_sach_dang_muon"]),
                    int(row["so_ban_sao_con"]),
                    int(row["no_phat"]),
                    row["expected_duoc_muon"].lower() == "true",
                    row["expected_reason_substr"],
                    id=row["case_id"],
                )
            )
    return cases


@pytest.mark.parametrize(
    (
        "loai_the",
        "trang_thai_the",
        "so_sach_dang_muon",
        "so_ban_sao_con",
        "no_phat",
        "expected_duoc_muon",
        "expected_reason_substr",
    ),
    _load_borrow_cases(),
)
def test_kiem_tra_dieu_kien_muon_ep_bva(
    loai_the: str,
    trang_thai_the: str,
    so_sach_dang_muon: int,
    so_ban_sao_con: int,
    no_phat: int,
    expected_duoc_muon: bool,
    expected_reason_substr: str,
) -> None:
    result = kiem_tra_dieu_kien_muon(
        loai_the=loai_the,
        trang_thai_the=trang_thai_the,
        so_sach_dang_muon=so_sach_dang_muon,
        so_ban_sao_con=so_ban_sao_con,
        no_phat=no_phat,
    )
    assert result["duoc_muon"] is expected_duoc_muon
    assert expected_reason_substr in result["ly_do"]


@pytest.mark.parametrize(
    ("loai_the", "expected_days"),
    [
        ("SINH_VIEN", 14),
        ("GIANG_VIEN", 30),
        ("THUONG", 7),
    ],
)
def test_tinh_ngay_hen_tra_valid_card_types(loai_the: str, expected_days: int) -> None:
    ngay_muon = date(2026, 5, 1)
    han_tra = tinh_ngay_hen_tra(ngay_muon, loai_the)
    assert (han_tra - ngay_muon).days == expected_days


def test_tinh_ngay_hen_tra_invalid_card_type() -> None:
    with pytest.raises(ValueError, match="Loại thẻ không hợp lệ"):
        tinh_ngay_hen_tra(date(2026, 5, 1), "VIP")
