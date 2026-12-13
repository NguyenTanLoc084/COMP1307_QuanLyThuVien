"""Pure Python business rules for Library Management (R02, R03, R04).

This module has zero database or framework dependencies so it can be analyzed
directly with white-box testing techniques (CFG, cyclomatic complexity V(G),
basis paths, and MC/DC).
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, Any

HAN_MUC_LOAI_THE: Dict[str, int] = {
    "SINH_VIEN": 5,
    "GIANG_VIEN": 10,
    "THUONG": 3,
}

THOI_HAN_MUON_LOAI_THE: Dict[str, int] = {
    "SINH_VIEN": 14,
    "GIANG_VIEN": 30,
    "THUONG": 7,
}

TRANG_THAI_THE_HOP_LE = {"ACTIVE", "EXPIRED", "LOCKED"}
TRANG_THAI_TRA_HOP_LE = {"DA_TRA", "MAT_SACH"}

PHAT_MOI_NGAY_MUC_1 = 5_000
PHAT_MOI_NGAY_MUC_2 = 10_000
PHU_PHI_QUA_30_NGAY = 50_000
NGUONG_MUC_1 = 7
NGUONG_KHOA_THE = 30
SO_NGAY_GIA_HAN = 7


def tinh_ngay_hen_tra(ngay_muon: date, loai_the: str) -> date:
    """Calculate the due date based on loan date and card type."""
    if loai_the not in THOI_HAN_MUON_LOAI_THE:
        raise ValueError(f"Loại thẻ không hợp lệ: {loai_the}")
    return ngay_muon + timedelta(days=THOI_HAN_MUON_LOAI_THE[loai_the])


def kiem_tra_dieu_kien_muon(
    loai_the: str,
    trang_thai_the: str,
    so_sach_dang_muon: int,
    so_ban_sao_con: int,
    no_phat: int,
) -> Dict[str, Any]:
    """Validate whether a reader is eligible to borrow a book (R02, R03).

    Returns:
        dict with keys:
            - duoc_muon (bool)
            - ly_do (str)
    """
    if loai_the not in HAN_MUC_LOAI_THE:
        return {"duoc_muon": False, "ly_do": "Loại thẻ không hợp lệ"}

    if trang_thai_the not in TRANG_THAI_THE_HOP_LE:
        return {"duoc_muon": False, "ly_do": "Trạng thái thẻ không hợp lệ"}

    if so_sach_dang_muon < 0 or so_ban_sao_con < 0 or no_phat < 0:
        return {"duoc_muon": False, "ly_do": "Thông số đầu vào không được âm"}

    if trang_thai_the != "ACTIVE":
        if trang_thai_the == "EXPIRED":
            return {"duoc_muon": False, "ly_do": "Thẻ độc giả đã hết hạn"}
        return {"duoc_muon": False, "ly_do": "Thẻ độc giả đang bị khóa"}

    if no_phat > 0:
        return {"duoc_muon": False, "ly_do": "Độc giả đang có nợ phạt chưa thanh toán"}

    if so_ban_sao_con <= 0:
        return {"duoc_muon": False, "ly_do": "Sách đã hết bản sao khả dụng"}

    han_muc = HAN_MUC_LOAI_THE[loai_the]
    if so_sach_dang_muon >= han_muc:
        return {
            "duoc_muon": False,
            "ly_do": f"Độc giả đã đạt hạn mức mượn tối đa ({han_muc} cuốn)",
        }

    return {"duoc_muon": True, "ly_do": "Đủ điều kiện mượn sách"}


def tinh_tien_phat(
    so_ngay_qua_han: int,
    gia_bia: int,
    trang_thai_sach: str,
) -> Dict[str, Any]:
    """Calculate overdue/lost-book fine and card-lock flag (R04).

    Rules:
        - so_ngay_qua_han <= 0: 0 VND
        - 1..7 days: 5,000 VND/day
        - 8..30 days: 7 * 5,000 + (days - 7) * 10,000 VND
        - > 30 days: as above + 50,000 VND surcharge, and khoa_the = True
        - trang_thai_sach == "MAT_SACH": add 100% of gia_bia
        - Maximum cap: cannot exceed 200% of gia_bia

    Returns:
        dict with keys:
            - tien_phat (int)
            - khoa_the (bool)
    """
    if gia_bia < 0:
        raise ValueError("Giá bìa không được âm")

    if trang_thai_sach not in TRANG_THAI_TRA_HOP_LE:
        raise ValueError(f"Trạng thái sách không hợp lệ: {trang_thai_sach}")

    khoa_the = False
    if so_ngay_qua_han <= 0:
        phat_qua_han = 0
    elif so_ngay_qua_han <= NGUONG_MUC_1:
        phat_qua_han = so_ngay_qua_han * PHAT_MOI_NGAY_MUC_1
    elif so_ngay_qua_han <= NGUONG_KHOA_THE:
        phat_qua_han = (
            NGUONG_MUC_1 * PHAT_MOI_NGAY_MUC_1
            + (so_ngay_qua_han - NGUONG_MUC_1) * PHAT_MOI_NGAY_MUC_2
        )
    else:
        phat_qua_han = (
            NGUONG_MUC_1 * PHAT_MOI_NGAY_MUC_1
            + (so_ngay_qua_han - NGUONG_MUC_1) * PHAT_MOI_NGAY_MUC_2
            + PHU_PHI_QUA_30_NGAY
        )
        khoa_the = True

    phat_mat_sach = gia_bia if trang_thai_sach == "MAT_SACH" else 0
    tong_phat = phat_qua_han + phat_mat_sach
    tran_phat = gia_bia * 2
    tien_phat = min(tong_phat, tran_phat)

    return {"tien_phat": int(tien_phat), "khoa_the": khoa_the}
