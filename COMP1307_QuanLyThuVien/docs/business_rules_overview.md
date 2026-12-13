# Tài liệu Đặc tả Nghiệp vụ & Cơ sở Kiểm thử (R01 – R04)

## 1. Phạm vi nghiệp vụ

| Mã | Nhóm chức năng | Quy tắc & Ràng buộc chính |
|---|---|---|
| **R01** | Quản lý sách | CRUD + lọc theo tên sách, tác giả, trạng thái (`CON_SACH`/`HET_SACH`). ISBN: 10 hoặc 13 chữ số; tên sách: 2–150 ký tự; giá bìa: 10.000–5.000.000 VNĐ; bản sao: 0–500. |
| **R02** | Quản lý độc giả & loại thẻ | `SINH_VIEN` (5 cuốn / 14 ngày), `GIANG_VIEN` (10 cuốn / 30 ngày), `THUONG` (3 cuốn / 7 ngày). Trạng thái thẻ: `ACTIVE`, `EXPIRED`, `LOCKED`. |
| **R03** | Mượn, trả, gia hạn | Duyệt mượn khi: bản sao > 0, thẻ `ACTIVE`, đang mượn < hạn mức, nợ phạt = 0. Vòng đời: `DANG_MUON` → `GIA_HAN` (tối đa 1 lần +7 ngày khi chưa quá hạn) / `QUA_HAN` → `DA_TRA` / `MAT_SACH`. |
| **R04** | Tính tiền phạt | Quá hạn ≤ 0 ngày: 0đ; 1–7 ngày: 5.000đ/ngày; 8–30 ngày: 35.000đ + (ngày − 7) × 10.000đ; > 30 ngày: cộng thêm 50.000đ và khóa thẻ (`khoa_the = True`); `MAT_SACH`: +100% giá bìa; trần phạt tối đa 200% giá bìa. |

## 2. Hai hàm thuần Python phục vụ kiểm thử hộp trắng (`app/services/rules.py`)

1. `kiem_tra_dieu_kien_muon(loai_the, trang_thai_the, so_sach_dang_muon, so_ban_sao_con, no_phat)`
   - Trả về: `{"duoc_muon": bool, "ly_do": str}`.
   - Thích hợp vẽ đồ thị luồng điều khiển (CFG), tính độ phức tạp cyclomatic $V(G)$, xác định tập đường cơ sở và bảng MC/DC cho điều kiện ghép `so_sach_dang_muon < 0 or so_ban_sao_con < 0 or no_phat < 0`.

2. `tinh_tien_phat(so_ngay_qua_han, gia_bia, trang_thai_sach)`
   - Trả về: `{"tien_phat": int, "khoa_the": bool}`.
   - Thích hợp kiểm thử phân vùng tương đương (EP), giá trị biên (BVA: `0, 1, 7, 8, 30, 31`), kiểm thử nhánh (branch coverage) và trần phạt 200%.

## 3. Liên kết dữ liệu & bộ kiểm thử

- Dữ liệu EP/BVA: `tests/data/borrow_rules_ep_bva.csv`, `tests/data/fine_rules_ep_bva.csv`
- Unit test: `tests/unit/test_borrow_rules.py`, `tests/unit/test_fine_rules.py`
- API test: `tests/api/test_library_api.py`
- UI test (Playwright + POM): `tests/ui/pages/`, `tests/ui/test_library_ui.py`
