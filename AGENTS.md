# Hướng dẫn làm việc với GDG OJ và GDG ERP

- Đọc [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) trước khi tiếp tục công việc. Tài liệu ghi mục tiêu, các quyết định nghiệp vụ, bản đồ mã nguồn và trạng thái bàn giao. Dùng [README.md](README.md) để chạy dự án và [database/README.md](database/README.md) để khôi phục dữ liệu.
- Giữ thứ tự ưu tiên đã thống nhất: Online Judge, nghiệp vụ ERP cơ bản, rồi tích hợp hai hệ thống. Chỉ mở rộng sang DS, ML hoặc AI khi được yêu cầu. Viết UI và tài liệu cho người dùng bằng tiếng Việt.
- Kiểm tra workspace, dịch vụ và dữ liệu đang dùng trước khi sửa hoặc chạy lệnh. OJ dùng MariaDB và thư mục bộ chấm trên Debian. ERP dùng SQLite riêng. Giữ nguyên phiên bản dữ liệu và mã đang chạy khi chỉ được yêu cầu đọc hoặc kiểm tra.
- Dùng dữ liệu giả hoặc cơ sở dữ liệu thử nghiệm để kiểm tra. Repo là dự án GDG hackathon. Mọi thao tác lên CSATOJ hoặc CSAT Portal cần phạm vi được người dùng giao riêng.
- Giữ mật khẩu, token đọc contest và các bản giải mã trong thư mục cục bộ đã được Git bỏ qua. Với snapshot thật, làm việc trên môi trường khôi phục riêng, giới hạn truy cập và kiểm tra quyền với contest riêng tư.
- Khi kết thúc một thay đổi đáng kể, cập nhật ngắn gọn mục liên quan trong `docs/PROJECT_CONTEXT.md`. Ghi kết quả đã kiểm chứng và việc còn dở để Codex ở máy khác tiếp tục.
