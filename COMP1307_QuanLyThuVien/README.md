# Hệ thống Quản lý Thư viện (COMP1307 – Kiểm thử phần mềm cơ bản)

Ứng dụng Web **Quản lý Thư viện** xây dựng theo **Hướng B (Tự xây dựng và kiểm thử)** phục vụ tiểu luận cuối kỳ môn **Kiểm thử phần mềm cơ bản (COMP1307)**.

## 1. Công nghệ sử dụng

- **Backend & Web UI:** Python 3.11+, FastAPI, Jinja2, HTML/CSS (đầy đủ thuộc tính `data-testid` ổn định).
- **Cơ sở dữ liệu:** SQLite (tự động tạo bảng và dữ liệu mẫu tổng hợp khi chạy lần đầu, không chứa thông tin cá nhân thật).
- **Kiểm thử tự động:**
  - **Unit test & Branch coverage:** `pytest`, `pytest-cov`, dữ liệu EP/BVA từ `tests/data/*.csv`.
  - **API test:** `fastapi.testclient.TestClient` (`httpx`) với CSDL SQLite cô lập theo từng test.
  - **UI E2E test:** `Playwright` áp dụng mẫu thiết kế **Page Object Model (POM)**.
- **CI/CD:** GitHub Actions (`.github/workflows/ci.yml`) tự động chạy Unit Test + đo Branch Coverage (xuất `htmlcov/` và `coverage.xml`), API Test và UI Test.

## 2. Cấu trúc thư mục

```text
.
├── README.md
├── requirements.txt
├── pytest.ini
├── run_app.bat
├── .gitignore
├── app/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── services/
│   │   └── rules.py          # 2 hàm nghiệp vụ thuần Python phục vụ hộp trắng
│   ├── templates/            # Giao diện Jinja2 có data-testid ổn định
│   └── static/
├── tests/
│   ├── conftest.py
│   ├── data/                 # Tập dữ liệu EP & BVA (.csv)
│   ├── unit/                 # Unit tests + parametrize
│   ├── api/                  # Kiểm thử REST API (R01-R04)
│   └── ui/                   # Kiểm thử Playwright UI (Page Object Model)
│       └── pages/
├── docs/
│   └── business_rules_overview.md
└── .github/
    ├── workflows/ci.yml
    └── ISSUE_TEMPLATE/bug_report.yml
```

## 3. Hướng dẫn cài đặt trên máy mới (Windows)

### Bước 1: Tạo môi trường ảo và cài đặt thư viện

Mở PowerShell hoặc Command Prompt tại thư mục dự án:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Bước 2: Cài đặt trình duyệt Chromium cho Playwright (phục vụ kiểm thử UI)

```powershell
python -m playwright install chromium
```

## 4. Chạy ứng dụng Web

### Cách 1: Chạy nhanh trên Windows

Nhấp đúp hoặc chạy lệnh:

```cmd
run_app.bat
```

### Cách 2: Chạy trực tiếp bằng uvicorn

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Sau khi khởi động, mở trình duyệt tại: **http://127.0.0.1:8000**  
(Tài liệu Swagger REST API tự động tại: **http://127.0.0.1:8000/docs**)

## 5. Hướng dẫn chạy từng bộ kiểm thử

### 5.1. Chạy Unit Test và đo Branch Coverage (`app/services/rules.py`)

```powershell
pytest tests/unit --cov=app/services --cov-branch --cov-report=term-missing
```

Xuất báo cáo HTML (`htmlcov/`) và XML (`coverage.xml`):

```powershell
pytest tests/unit --cov=app/services --cov-branch --cov-report=term-missing --cov-report=html:htmlcov --cov-report=xml:coverage.xml
```

### 5.2. Chạy kiểm thử API (R01 – R04)

```powershell
pytest tests/api
```

### 5.3. Chạy kiểm thử UI (Playwright + Page Object Model)

Fixture trong `tests/ui/conftest.py` sẽ tự khởi chạy server tạm thời với CSDL SQLite độc lập cho mỗi kịch bản:

```powershell
pytest tests/ui
```

Muốn xem trình duyệt chạy trực quan (headed mode):

```powershell
$env:HEADED="1"; pytest tests/ui
```

### 5.4. Chạy toàn bộ tất cả các bộ kiểm thử

```powershell
pytest --cov=app/services --cov-branch --cov-report=term-missing
```

## 6. Đặc tả nghiệp vụ tóm tắt (R01 – R04)

Xem chi tiết tại [docs/business_rules_overview.md](docs/business_rules_overview.md).
