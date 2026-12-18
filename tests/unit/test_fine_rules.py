"""Unit tests (EP, BVA, and white-box branch coverage) for fine calculation."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from app.services.rules import tinh_tien_phat

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "fine_rules_ep_bva.csv"


def _load_fine_cases():
    cases = []
    with DATA_FILE.open(encoding="utf-8") as fp:
        for row in csv.DictReader(fp):
            cases.append(
                pytest.param(
                    int(row["so_ngay_qua_han"]),
                    int(row["gia_bia"]),
                    row["trang_thai_sach"],
                    int(row["expected_tien_phat"]),
                    row["expected_khoa_the"].lower() == "true",
                    id=row["case_id"],
                )
            )
    return cases


@pytest.mark.parametrize(
    (
        "so_ngay_qua_han",
        "gia_bia",
        "trang_thai_sach",
        "expected_tien_phat",
        "expected_khoa_the",
    ),
    _load_fine_cases(),
)
def test_tinh_tien_phat_ep_bva(
    so_ngay_qua_han: int,
    gia_bia: int,
    trang_thai_sach: str,
    expected_tien_phat: int,
    expected_khoa_the: bool,
) -> None:
    result = tinh_tien_phat(
        so_ngay_qua_han=so_ngay_qua_han,
        gia_bia=gia_bia,
        trang_thai_sach=trang_thai_sach,
    )
    assert result["tien_phat"] == expected_tien_phat
    assert result["khoa_the"] is expected_khoa_the


def test_tinh_tien_phat_negative_price_raises() -> None:
    with pytest.raises(ValueError, match="Giá bìa không được âm"):
        tinh_tien_phat(so_ngay_qua_han=5, gia_bia=-1000, trang_thai_sach="DA_TRA")


def test_tinh_tien_phat_invalid_status_raises() -> None:
    with pytest.raises(ValueError, match="Trạng thái sách không hợp lệ"):
        tinh_tien_phat(so_ngay_qua_han=5, gia_bia=100_000, trang_thai_sach="HU_HONG")
