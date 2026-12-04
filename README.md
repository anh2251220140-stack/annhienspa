# An Nhiên Spa

Website quản lý và đặt lịch dịch vụ spa, tích hợp chatbot RAG, gợi ý dịch vụ và phân tích đánh giá bằng Gemini. Đồ án tốt nghiệp của **Nguyễn Thị Lan Anh — 2251220140**, ngành Công nghệ thông tin, Trường Đại học Kiến trúc Đà Nẵng.

**[Xem website](https://annhienspa-sepia.vercel.app/)** · [Cấu hình và triển khai](docs/configuration.md) · [Docker Compose](compose.yaml)

## Chức năng

- **Khách chưa đăng nhập:** xem trang chủ, danh sách và chi tiết dịch vụ, khuyến mãi.
- **Khách hàng:** tra cứu dịch vụ, sản phẩm giới thiệu và khuyến mãi; đăng ký, đăng nhập, quản lý hồ sơ, đặt lại mật khẩu; đặt lịch, xem hóa đơn, thanh toán và đánh giá dịch vụ.
- **Quản trị viên:** quản lý danh mục, nhân viên, ca làm, lịch hẹn, khuyến mãi, hóa đơn, giao dịch, đánh giá và báo cáo hoạt động.
- **AI:** chatbot tư vấn dựa trên dữ liệu spa, gợi ý tối đa ba dịch vụ phù hợp và phân tích cảm xúc, nội dung đánh giá. Có phương án dự phòng khi AI không khả dụng.

Đặt lịch kiểm tra thời lượng dịch vụ, ca làm, ca nghỉ và xung đột của nhân viên lẫn khách hàng. Khi xác nhận lịch, hệ thống lập một hóa đơn, lưu tên và giá dịch vụ tại thời điểm lập. Backend kiểm tra quyền và quyền sở hữu dữ liệu trong từng thao tác.

## Công nghệ

| Thành phần | Công nghệ |
| --- | --- |
| Giao diện | Django Templates, HTML, CSS, JavaScript thuần |
| Backend và dữ liệu | Python 3.12, Django 5.2, MySQL, Django ORM |
| AI | Google Gemini, Google Gen AI SDK; RAG xếp hạng cosine bằng Python |
| Thanh toán | payOS, QR động, xác minh webhook; ghi nhận khoản thu tại spa |
| Production | Vercel, MySQL trên Filess.io, Vercel Private Blob |
| Cục bộ | Docker Compose, Gunicorn, Nginx hoặc Django development server |

Trên Vercel, chỉ mục RAG nằm trong bảng MySQL `rag_document_index`; danh mục công khai có bản sao trong Private Blob để giảm truy cập MySQL. `AI_RAG_DIRECTORY` dùng cho chỉ mục SQLite cục bộ khi được cấu hình. Ảnh tải lên được kiểm tra quyền qua Django.

## Chạy trên máy cá nhân

Chuẩn bị Python 3.12 và database MySQL riêng. Thực hiện tại thư mục chứa `manage.py` bằng PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Điền cấu hình Django và MySQL trong `.env`, sau đó kiểm tra:

```powershell
.\.venv\Scripts\python.exe tools\check_mysql.py
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate --plan
```

Với database mới, áp dụng migration và tạo tài khoản quản trị:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Với database đã có dữ liệu, sao lưu trước khi áp dụng thay đổi. Không có tài khoản hoặc mật khẩu quản trị mặc định.

```powershell
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Mở [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Xem [hướng dẫn cấu hình](docs/configuration.md) để bật ảnh cục bộ, email, Gemini/RAG hoặc triển khai Vercel.

## Thanh toán trên website đồ án

**payOS trên bản công khai có thể tạo giao dịch thật.** Trang hóa đơn cảnh báo trước các nút thanh toán: quét QR và xác nhận trong ứng dụng ngân hàng sẽ chuyển tiền thật. Vui lòng không chuyển tiền khi tham khảo hoặc đánh giá đồ án.

Tạo QR không đánh dấu hóa đơn đã thanh toán. Backend xác minh webhook, đối chiếu số tiền, xử lý thông báo lặp và các khoản cần đối soát. Chọn trả tại spa chỉ ghi nhận lựa chọn; quản trị viên ghi nhận khoản thu sau khi nhận tiền. Thanh toán không tự hoàn thành lịch hẹn.

## Kiểm thử

Trình chạy sử dụng MySQL cô lập và SQLite tạm, tách khỏi database nghiệp vụ; các tích hợp bên ngoài được mô phỏng:

```powershell
.\.venv\Scripts\python.exe -B tools\run-django-mysql.py --output-dir .test-artifacts\django
```

Yêu cầu Windows và bộ MySQL Server 8.4 tại đường dẫn mặc định hoặc truyền `--mysql-bin`. Kết quả được lưu theo từng lần chạy. Hồ sơ trong `docs/` ghi nhận trạng thái tại thời điểm thực hiện, không thay thế kết quả của lần chạy mới.

## Cấu trúc mã nguồn

```text
accounts/                  Tài khoản và hồ sơ khách hàng
services/, products/       Dịch vụ và sản phẩm giới thiệu
employees/, appointments/  Nhân viên, ca làm và lịch hẹn
promotions/, billing/      Ưu đãi, hóa đơn và thanh toán
reviews/, dashboard/       Đánh giá, thống kê và báo cáo
ai_features/               Gemini, RAG và lịch sử hội thoại
core/, config/             Trang, API dùng chung và cấu hình
templates/, static/        Giao diện và tài nguyên Django
tools/, docs/              Công cụ và tài liệu kỹ thuật
```

HTML, `css/`, `js/` ở thư mục gốc là bản tham chiếu giao diện ban đầu. Website Django dùng `templates/` và `static/`; không sửa đầu ra `staticfiles/`. Không cần bước biên dịch frontend.

## Phạm vi và dữ liệu

Hệ thống phục vụ một cơ sở spa; sản phẩm chỉ được giới thiệu, không bán trực tuyến. AI hỗ trợ tư vấn, không thay thế chuyên môn y tế. Bản đồ án dùng dữ liệu giả lập. Giữ khóa API, mật khẩu, `.env`, bản sao database và media riêng ngoài Git; tên biến mẫu nằm trong `.env.example`.
