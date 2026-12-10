# Khôi phục cơ sở dữ liệu GDG

`gdg-2026-12-10.tar.gz.gpg` là snapshot mã hóa AES-256 bằng GnuPG, chụp ngày 10/12/2026. Gói chứa SQLite ERP (`erp.sqlite3`), bản xuất MariaDB OJ (`gdgoj.sql`) và thư mục bộ chấm đang dùng (`problems.tar.gz`). Các dữ liệu trong snapshot thuộc môi trường GDG hackathon. Chủ repo cấp khóa giải mã riêng cho người được phép khôi phục. Clone repo là đủ để đọc tài liệu, tiếp tục sửa mã và chạy dữ liệu khởi tạo.

SHA-256 của gói mã hóa là `e9f6b65ba46ac696b89c6c03d048a23ca512f2c8414078701e151d30f5a87d72`. Đã đối chiếu bản MariaDB sau khi nhập vào cơ sở dữ liệu thử nghiệm và mở bản SQLite bằng ứng dụng ERP.

Giải mã vào một thư mục cục bộ có quyền truy cập giới hạn. Chạy các lệnh sau từ thư mục gốc của repo trên Debian có GnuPG. Trên Windows có thể dùng GnuPG cho Windows để giải mã và `tar.exe` để giải nén vào cùng đường dẫn.

```bash
umask 077
mkdir -p .local/restore
gpg --output .local/restore/gdg.tar.gz --decrypt database/gdg-2026-12-10.tar.gz.gpg
tar -xzf .local/restore/gdg.tar.gz -C .local/restore
```

## GDG ERP

Chạy trên checkout mới hoặc chọn thư mục trạng thái mới. Trên Windows, sau khi giải mã gói vào `.local/restore`, chạy PowerShell từ thư mục dự án:

```powershell
$env:GDG_ERP_STATE = Join-Path (Get-Location) '.local/erp-restored'
New-Item -ItemType Directory -Path $env:GDG_ERP_STATE -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath '.local/restore/erp.sqlite3' -Destination $env:GDG_ERP_STATE
python -m pip install -r erp/requirements.txt
python erp/manage.py migrate
python erp/manage.py changepassword damn
python erp/manage.py localerp
```

Mở `http://127.0.0.1:18766/` và kiểm tra lớp, buổi học, hồ sơ và liên kết OJ. Ở Linux, có thể đặt `GDG_ERP_STATE` bằng `export` và dùng `cp` để đặt `erp.sqlite3` vào thư mục riêng. Với contest riêng tư, cấp token đọc mới trên OJ và cấu hình lại bằng `python erp/manage.py set_oj_reader <id_lớp>`.

## GDG OJ

Chuẩn bị một VM Debian 12 mới. Clone dự án vào `/opt/gdg-oj/project` và giải mã gói trên máy đó. Trình cài nhập snapshot, tạo khóa judge và khóa phiên mới, rồi xóa phiên và token OJ được kế thừa từ bản sao. Nếu đã có database `gdgoj` hoặc một bản cài GDG OJ, dùng VM khác.

```bash
cd /opt/gdg-oj/project
sudo bash deploy/install.sh "$PWD/.local/restore"
cd /opt/gdg-oj/site
sudo -u gdgsite /opt/gdg-oj/venv/bin/python manage.py changepassword giaovien
systemctl is-active gdg-web gdg-bridge gdg-worker
curl -fsS http://127.0.0.1:8000/problems/ -o /dev/null
```

Khi ERP chạy trên máy khác, mở SSH tunnel như trong README. Đối chiếu bài `gdgden`, bảng điểm và các lượt nộp. Kiểm tra chấm một bài mới trên bản khôi phục. Tạo lại token OJ cần dùng cho môi trường mới. Giữ cả file đã giải mã lẫn khóa giải mã ngoài Git.
