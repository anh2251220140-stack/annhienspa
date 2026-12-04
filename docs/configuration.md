# Cấu hình và triển khai

Hướng dẫn bổ sung cho [README](../README.md). Các biến tương ứng với [config/settings.py](../config/settings.py) và [ai_features/config.py](../ai_features/config.py).

## Cấu hình cục bộ

Sao chép `.env.example` thành `.env` nếu chưa có; không ghi đè cấu hình của bản cài đang hoạt động.

| Nhóm | Biến |
| --- | --- |
| Django | `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` |
| MySQL | `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` |
| Email | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL` |
| payOS | `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY`, `PAYOS_RETURN_URL`, `PAYOS_CANCEL_URL` |

`DJANGO_DEBUG=true` dành cho phát triển. Với `DEBUG=False`, dùng SECRET_KEY riêng và HTTPS phù hợp với cookie Secure. Không bật TLS và SSL SMTP cùng lúc. Các thông tin xác thực payOS phải thuộc cùng kênh.

Chạy `collectstatic` sau khi sửa CSS/JS nếu dùng WhiteNoise với `DEBUG=False`. Đặt `DJANGO_LOCAL_MEDIA_ENABLED=true` để xem ảnh tải lên khi phát triển trực tiếp trên máy; tuyến media cục bộ chỉ nhận kết nối loopback và kiểm tra quyền avatar.

## Gemini và RAG

| Cấu hình | Ý nghĩa |
| --- | --- |
| `AI_CHAT_ENABLED=true` | Bật chatbot; mặc định 30 lượt/ngày, cách nhau 5 giây. |
| `AI_PROVIDER=gemini` | Chọn Gemini; `mock` dùng phản hồi nội bộ. |
| `AI_GEMINI_API_KEY` | Khóa Gemini riêng của môi trường. |
| `AI_GEMINI_MODEL` | Model tạo sinh; mặc định mã nguồn là `gemini-3.5-flash-lite`. |
| `AI_GEMINI_EMBEDDING_MODEL` | Mặc định `gemini-embedding-001`, 768 chiều. |
| `AI_RAG_ENABLED=true` | Bật RAG. |
| `AI_RAG_STORAGE` | `mysql` hoặc `sqlite`; mặc định MySQL trên Vercel, SQLite ở môi trường khác. |
| `AI_RAG_DIRECTORY` | Vị trí chỉ mục SQLite, mặc định `.rag-index/`; không phải kho bền vững trên Vercel. |
| `AI_RAG_INDEX_UPDATE_APPROVED` | Cho phép cập nhật vector từ dữ liệu công khai đã duyệt. |
| `AI_ASSISTANCE_ENABLED` | Bật phân tích đánh giá theo quyền quản trị. |
| `AI_PERSONALIZATION_EXPORT_APPROVED`, `AI_REVIEW_EXPORT_APPROVED` | Cho phép gửi dữ liệu tương ứng sang Gemini sau khi người vận hành duyệt phạm vi. |

Với cấu hình Free Tier, xác minh gói và quota trên Google rồi đặt `AI_GEMINI_REQUESTS_APPROVED=true`, `AI_GEMINI_FREE_TIER_CONFIRMED=true`, `AI_GEMINI_FREE_TIER_ONLY=true`, `AI_PAID_CALLS_APPROVED=false`. Các cờ ghi nhận xác nhận của người vận hành; không thay thế việc kiểm tra gói và hạn mức trên Google.

Sau khi cấu hình đúng database, provider và quyền cập nhật:

```powershell
.\.venv\Scripts\python.exe manage.py index_spa
```

Lệnh có thể gọi embedding API. Trên Vercel, chỉ mục nằm trong `rag_document_index`. Tài liệu có dấu vân tay để loại nội dung đã thay đổi khỏi truy xuất tới khi đồng bộ lại; chỉ lập chỉ mục dữ liệu công khai của spa.

## Triển khai Vercel

1. Import repository, chọn thư mục có `manage.py` và `requirements.txt`; ứng dụng dùng `config/wsgi.py`.
2. Cấu hình Django và MySQL cho Production: `DJANGO_DEBUG=false`, SECRET_KEY riêng, hostname/origin HTTPS đúng và MySQL bên ngoài mà Vercel truy cập được.
3. Kiểm tra kế hoạch migration và sao lưu trước khi áp dụng trên database đã có dữ liệu.
4. Kết nối Vercel Private Blob cho ảnh tải lên và bản sao danh mục công khai. Giữ thông tin xác thực Blob trong biến môi trường.
5. Cấu hình SMTP, payOS và Gemini khi bật các tích hợp đó. URL webhook payOS là `/api/billing/webhook/payos/` trên hostname HTTPS của website.
6. Triển khai rồi kiểm tra trang công khai, static, đăng nhập, quyền User/Admin và các tích hợp đã bật. Biến môi trường mới có hiệu lực từ lần triển khai tiếp theo.

Danh mục công khai được xuất bản lại sau khi thay đổi từ quản trị được commit vào MySQL. `PUBLIC_CATALOG_BLOB_ENABLED=false` tắt bản sao để quay về đọc MySQL. Gói database phải có đủ số kết nối cho tải thực tế.

### Cảnh báo thanh toán

Cấu hình `PAYOS_SHOW_COURSEWORK_NOTICE` tự bật khi `VERCEL=1`; đây không phải biến môi trường độc lập. Chế độ minh họa cũng luôn hiển thị thông báo. Khi payOS chạy thật, cảnh báo nói rõ QR chuyển tiền thật. `PAYOS_DEMO_ONLY=true` là chế độ riêng chặn tạo/làm mới QR; giao diện khi đó giải thích đúng chế độ và cho khách chọn trả tại spa. Cảnh báo không tự đổi chế độ thanh toán.

## Docker Compose

[compose.yaml](../compose.yaml) chạy Django/Gunicorn và Nginx, kết nối MySQL trên Windows. `media/` và `.rag-index/` phải có trước; `DOCKER_MYSQL_CONNECT_HOST` xác định máy chủ từ container. Đọc cấu hình để khớp với môi trường của bạn.
