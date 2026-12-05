# LexiTrack

**Hệ thống học và ghi nhớ từ vựng tiếng Anh cá nhân.**

LexiTrack giúp người học tra cứu từ ở nhiều nguồn, lưu vào các collection của riêng mình, học từ mới mỗi ngày, ôn tập theo lịch khoa học (Spaced Repetition với FSRS) và theo dõi tiến độ bằng thống kê, streak và lịch học.

> **Trạng thái:** MVP đã có các luồng chính; tài liệu [SRS](docs/SRS.md) và [SDD](docs/SDD.md) vẫn mô tả cả các tính năng ở giai đoạn sau.

---

## Tính năng chính

- **Tra cứu từ vựng** từ từ điển và dịch thuật, hiển thị rõ nguồn của từng thông tin.
- **Quản lý từ theo collection**: một từ có thể thuộc nhiều collection, có nhiều nghĩa và nhiều từ loại.
- **Học từ mới mỗi ngày** (mặc định 5 từ) bằng flashcard và quiz nhiều dạng.
- **Ôn tập bằng Spaced Repetition (FSRS)** với 4 mức đánh giá Again / Hard / Good / Easy.
- **Thống kê và phân tích ghi nhớ**: theo ngày, theo collection, phân loại Strong / Medium / Weak / Critical.
- **Learning Tracker và Streak**: lịch tháng, mục tiêu ngày, chuỗi ngày học liên tiếp, achievement.
- **Achievements** cho các mốc học tập.

### Phạm vi MVP

| Có trong MVP | Để sau |
|---|---|
| Auth, từ vựng, collection | AI Assistant |
| Tra cứu từ điển (adapter) | Nhắc học và notification |
| Học từ mới và quiz | Achievement |
| Ôn tập FSRS | Import/Export CSV |
| Streak, tracker, thống kê, dashboard, achievements | PWA, admin, OCR/PDF |

---

## Công nghệ

| Lớp | Công nghệ |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | FastAPI, Python, SQLAlchemy, Alembic |
| Database | PostgreSQL |
| Cache | Redis |
| Xác thực | JWT (access token + refresh token) |
| Từ điển | Oxford API, Google Translate API (và nguồn miễn phí cho phát triển) |
| Triển khai | Docker, Docker Compose |

**Kiến trúc:** Modular Monolith. Các module hiện có (auth, vocabulary, collection, dictionary, learning, review, tracker, statistics) được tách rõ trong cùng một backend.

---

## Cấu trúc thư mục

```
lexitrack/
├── README.md
├── docker-compose.yml
├── .env.example
├── Makefile
├── docs/                 # SRS, SDD, kế hoạch Agile
├── apps/
│   ├── api/              # FastAPI backend
│   │   ├── app/
│   │   │   ├── core/     # config, database, security, deps
│   │   │   ├── modules/  # auth, vocabulary, collection, dictionary,
│   │   │   │             # learning, review, tracker, statistics, ...
│   │   │   └── api/      # gom router /api/v1
│   │   ├── alembic/      # migrations
│   │   └── tests/        # unit + integration
│   └── web/              # Next.js frontend
│       └── src/          # app, components, lib, hooks, types
└── infra/                # postgres, nginx
```

Mỗi module backend gồm `router.py` (nhận request), `service.py` (nghiệp vụ), `models.py` (SQLAlchemy) và `schemas.py` (Pydantic).

---

## Bắt đầu nhanh

### Yêu cầu

- Docker và Docker Compose
- Git
- Node.js 20+ và Python 3.12+ (nếu chạy ngoài Docker)

### Cài đặt

```bash
git clone <repo-url> lexitrack
cd lexitrack

cp .env.example .env      # điền các giá trị cần thiết

docker compose up --build
```

The API applies the Alembic migrations before starting, so the database schema is ready on first run.

Sau khi chạy:

| Dịch vụ | Địa chỉ dự kiến |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

### Deploy production lên VPS

Repo có cấu hình production riêng tại `docker-compose.prod.yml`; không dùng `docker-compose.yml` dev trên VPS. Cấu hình production chạy API/web trong Docker, giữ PostgreSQL và Redis trên network nội bộ, và dùng Caddy để tự cấp HTTPS.

1. Trỏ bản ghi DNS `A` của domain về IP VPS. Cài Docker Engine và Docker Compose plugin trên VPS; mở cổng `80` và `443` (cùng cổng SSH).
2. Clone repo trên VPS, tạo `.env` từ `.env.example`, rồi cập nhật ít nhất:

   ```env
   DOMAIN=app.example.com
   APP_ENV=production
   POSTGRES_PASSWORD=<mật-khẩu-dài-chỉ-dùng-chữ-số-và-chữ>
   DATABASE_URL=postgresql+psycopg://lexitrack:<cùng-mật-khẩu>@postgres:5432/lexitrack
   JWT_SECRET=<chuỗi-ngẫu-nhiên-mạnh>
   NEXT_PUBLIC_API_URL=/api/v1
   CORS_ORIGINS=https://app.example.com
   ```

   Đảm bảo password trong `DATABASE_URL` giống `POSTGRES_PASSWORD`; dùng password URL-safe để không cần encode ký tự đặc biệt. Tạo `JWT_SECRET` bằng `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Giữ `.env` riêng tư, không commit lên Git.
3. Khởi chạy trên VPS:

   ```bash
   docker compose -f docker-compose.prod.yml up --build -d
   docker compose -f docker-compose.prod.yml logs -f
   ```

   Khi DNS đã trỏ đúng và cổng `80/443` truy cập được, mở `https://app.example.com`. Caddy tự xử lý chứng chỉ TLS; API migrations được chạy khi container API khởi động.
4. Khi cập nhật phiên bản, lấy code mới rồi chạy lại lệnh `docker compose ... up --build -d` ở trên. Sao lưu database/volume định kỳ; không chạy `docker compose down -v` trên production vì lệnh đó xóa dữ liệu.

### Biến môi trường

Danh sách trong `.env.example` (không commit file `.env` thật):

```env
# Database
POSTGRES_USER=lexitrack
POSTGRES_PASSWORD=change-me
POSTGRES_DB=lexitrack
DATABASE_URL=postgresql+psycopg://lexitrack:change-me@postgres:5432/lexitrack

# Redis
REDIS_URL=redis://redis:6379/0

# Auth
JWT_SECRET=change-me-to-a-long-random-string
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=30

# Frontend
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
CORS_ORIGINS=http://localhost:3000

# Dictionary providers (để trống nếu chưa có key, hệ thống dùng nguồn miễn phí / mock)
OXFORD_APP_ID=
OXFORD_APP_KEY=
GOOGLE_TRANSLATE_API_KEY=
```

> **Bảo mật:** API key chỉ lưu ở backend (biến môi trường hoặc secret manager), tuyệt đối không đưa vào frontend, không có tiền tố `NEXT_PUBLIC_`.

---

## Lệnh thường dùng

Các lệnh thường dùng trong `Makefile`:

```bash
make up           # chạy toàn bộ stack
make down         # dừng stack
make logs         # xem log
make migrate      # chạy Alembic migration
make revision m="mô tả"   # tạo migration mới
make test         # chạy toàn bộ test backend
make lint         # ruff, mypy, eslint, prettier
```

---

## Kiểm thử

- **Unit test:** logic thuần như daily goal, streak, máy trạng thái từ, FSRS, retention.
- **Integration test:** PostgreSQL thật cho đăng ký/đăng nhập, lưu từ, collection và kiểm tra quyền sở hữu. Cần đặt `TEST_DATABASE_URL`; migration test được áp dụng tự động.
- **E2E (Playwright):** chưa được thiết lập; kịch bản người dùng trong SRS là kế hoạch nghiệm thu.

```bash
cd apps/api
pytest
```

---

## Quy ước phát triển

- Nhánh nhỏ theo từng task; mỗi PR có checklist: migration, test, cập nhật OpenAPI.
- Không sửa migration đã áp dụng; thay đổi schema luôn tạo migration mới.
- Logic nghiệp vụ đặt trong `service.py`, không đặt trong `router.py`.
- Mọi truy vấn dữ liệu cá nhân phải lọc theo `user_id`.
- Cập nhật tiến độ học, daily goal và streak phải nằm trong transaction và có idempotency.
- Nội dung do AI tạo luôn được gắn nhãn và cần người dùng xác nhận trước khi lưu.

---

## Giai đoạn sau MVP

Nhắc học và notification, AI Assistant, import/export, PWA, OCR/PDF và tối ưu cho mobile là các hạng mục chưa triển khai.

Chi tiết sprint và backlog xem file `docs/LexiTrack_Agile_Plan.xlsx`.

---

## Tài liệu

- [Software Requirements Specification (SRS)](docs/SRS.md): yêu cầu chức năng, phi chức năng, quy tắc nghiệp vụ, tiêu chí nghiệm thu.
- [Software Design Description (SDD)](docs/SDD.md): kiến trúc, database, API, thuật toán, giao diện, bảo mật, triển khai.

---

## Lưu ý về tích hợp bên ngoài

- Các API từ điển và dịch thuật phải được tích hợp theo điều khoản của nhà cung cấp; không scraping trang web.
- Nội dung do AI tạo không được mặc định coi là dữ liệu từ điển đã xác minh.
- Dữ liệu học tập thuộc quyền của người dùng; có thể xuất dữ liệu và yêu cầu xóa tài khoản.

---

## Giấy phép

Chưa xác định. Bổ sung file `LICENSE` khi chọn giấy phép.