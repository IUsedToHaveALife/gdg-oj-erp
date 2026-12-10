# GDG OJ và GDG ERP

Repo chứa mã nguồn của hai website, kho bài và bộ test chấm, cùng [bản sao đã mã hóa của hai cơ sở dữ liệu](database/README.md). `AGENTS.md` và [ngữ cảnh dự án](docs/PROJECT_CONTEXT.md) giúp Codex ở máy mới tiếp tục các quyết định kỹ thuật và nghiệp vụ đã ghi lại.

## Mở dự án trong Codex ở máy khác

Đăng nhập GitHub bằng tài khoản có quyền đọc repo. Dán link GitHub rồi gửi prompt sau trong Codex. Nếu repo đã được clone, mở thư mục gốc đó làm project cho chat.

> Clone hoặc mở repo GitHub ở trên. Đọc `AGENTS.md`, `docs/PROJECT_CONTEXT.md` và các mục liên quan trong `README.md`, rồi kiểm tra mã nguồn thực tế. Tóm tắt các quyết định nghiệp vụ, trạng thái hiện tại và các mục còn cần xác minh. Dùng các tệp đó làm ngữ cảnh để tiếp tục yêu cầu của tôi. Khi có thay đổi đáng kể, cập nhật `docs/PROJECT_CONTEXT.md` với kết quả đã kiểm chứng.

## Chạy trên máy mới

1. Clone repo. Để chạy **ERP** trên Windows, cài Python rồi chạy `./start-erp.ps1` trong PowerShell. Trên Linux, cài `erp/requirements.txt` trong virtualenv và chạy `python erp/manage.py localerp`. Mở `http://127.0.0.1:18766/`. Lần đầu ERP tạo cơ sở dữ liệu và thông tin quản trị trong `.local/erp/`.
2. Để chạy **OJ**, dùng một máy hoặc VM Debian 12 chuyên dụng. Clone repo tại `/opt/gdg-oj/project` rồi chạy `sudo bash /opt/gdg-oj/project/deploy/install.sh`. DMOJ, bridge và worker được cài từ các commit đã ghim bên dưới. OJ phục vụ tại cổng `8000` trên Debian. Nếu ERP chạy trên máy khác, mở SSH tunnel `ssh -N -L 18765:127.0.0.1:8000 user@debian-host`. ERP mặc định đọc OJ từ `http://127.0.0.1:18765/`.
3. Để dùng dữ liệu hiện tại thay cho dữ liệu khởi tạo, thực hiện [khôi phục snapshot](database/README.md) trong môi trường riêng trước lần chạy đầu tiên.

## Bước 3 · Kết nối ERP với OJ

Trong [GDG ERP](http://127.0.0.1:18766/), quản trị viên ghép tài khoản OJ tại hồ sơ học sinh. Gia sư mở buổi học được phân công, chọn **Contest và điểm OJ** rồi nhập mã contest. ERP lấy điểm từ bảng xếp hạng OJ và cập nhật cả khi chấm lại. [Hướng dẫn kết nối và đồng bộ](erp/README.md#contest-và-điểm-oj).

## Bước 2 · GDG ERP

[Mở ERP cục bộ](http://127.0.0.1:18766/) để quản lý lớp, điểm danh và học phí. ERP có tài khoản, tiến trình và cơ sở dữ liệu riêng. [Hướng dẫn ERP](erp/README.md) có cách khởi động, lấy tài khoản quản trị và vận hành buổi học đầu tiên.

## Bước 1 · Online Judge

Bản DMOJ cục bộ cho bước 1 của hackathon. [Vào contest GDG – Khởi động](http://127.0.0.1:18765/contest/gdgkhoidong) hoặc [mở đề Nhịp đèn sân khấu](http://127.0.0.1:18765/problem/gdgden).

## Dùng trên máy Windows này

1. Chạy `./start-oj.ps1` trong PowerShell nếu máy ảo đang tắt. Mở trang contest sau khi Debian khởi động xong.
2. Đăng nhập bằng tài khoản `hocsinh`. Mật khẩu riêng của hai tài khoản nằm trong `.local/accounts.json`. Tài khoản `giaovien` dùng để quản trị tại `/admin/`.
3. Tham gia contest, mở bài, chọn **Nộp bài**, chọn Python 3 hoặc C++17 rồi gửi mã nguồn. Mở lại trang lượt nộp để xem kết quả khi chấm xong. Bảng xếp hạng giữ điểm cao nhất của học sinh cho mỗi bài.

Contest mở trong 30 ngày kể từ lần khởi tạo. Mỗi nhóm test đạt trọn điểm khi đúng tất cả test của nhóm. Giới hạn của bài là 1 giây và 256 MiB.

## Kho bài mẫu CSATOJ

Mở [Bài tập](http://127.0.0.1:18765/problems/) để tìm theo tên hoặc mã, lọc mức độ nhận thức, độ khó, tag, danh mục, dạng bài và khoảng điểm. Mỗi đề mẫu có liên kết về bài gốc. Giáo viên có thể sửa phân loại tại **Quản trị → Bài tập → Phân loại bài tập**.

- [problems.jsonl](data/csatoj-sample/problems.jsonl) chứa một bài trên mỗi dòng, gồm nội dung đề, nhãn CSATOJ, điểm, giới hạn, nguồn và cấu hình chấm. `source.id` và `source.code` là định danh trên CSATOJ. `code` là mã dùng trên GDG OJ.
- [coverage.json](data/csatoj-sample/coverage.json) ghi số bài theo từng tag, mức, mốc điểm và dạng bài, cùng mốc thời gian của bản chụp nguồn. Kho mẫu gồm 99 bài từ danh mục CSATOJ ngày 28/10/2026, phủ đủ A–F và có ít nhất ba bài cho mỗi tag trong 44 tag có bài. Dạng bài trong bản chụp là Batch.
- Mức nhận thức A–F lấy từ danh mục gốc. Độ khó trên GDG OJ quy đổi lần lượt từ 800, 1000, 1200, 1500, 1800 và 2000 điểm thành Rất dễ, Dễ, Trung bình, Khá, Khó và Thử thách. Đây là độ khó quy đổi. Khi đánh giá mô hình dự đoán độ khó, loại trường điểm khỏi đầu vào vì hai trường liên hệ trực tiếp. Bộ mẫu chứa dữ liệu đề và nhãn, còn lượt làm của học sinh cần được thu thập riêng.

Kho mẫu được chọn từ các bài công khai có gói chấm khớp nội dung bản chụp. Có thể dựng lại từ bản chụp và thư mục gói CSATOJ bằng `python deploy/prepare_sample.py SNAPSHOT PACKAGES OUTPUT PRIVATE_SOLUTIONS --keep data/csatoj-sample/problems.jsonl` (cần PyYAML). Giữ thư mục lời giải dùng để kiểm chứng ở ngoài tệp triển khai. Để nạp vào máy Debian đã cài sẵn, chép mã nguồn cập nhật vào `/opt/gdg-oj/project` rồi chạy `sudo bash /opt/gdg-oj/project/deploy/update-catalog.sh`.

## Kiểm tra lại

Chạy `python verify.py` với hai gói `requests` và `beautifulsoup4`. Mỗi lần kiểm tra tạo bốn lượt nộp mới qua biểu mẫu học sinh, đọc kết quả từ API DMOJ và đối chiếu bảng xếp hạng. Kết quả lưu ở `verification.json`.

Chạy `python verify_catalog.py` để kiểm tra bộ lọc và từng trang đề của kho mẫu. Thêm `--solutions ĐƯỜNG_DẪN` để gửi lời giải chuẩn qua tài khoản giáo viên và đối chiếu kết quả bộ chấm.

## Môi trường chạy

Windows chuyển tiếp cổng 18765 và 18222 trên loopback đến website và SSH của máy ảo. Dữ liệu MariaDB, đề, test và bài nộp được lưu trong đĩa Debian tại `D:\gdg-oj-runtime\debian.qcow2`. Tắt máy ảo bằng lệnh sau để MariaDB ghi xong dữ liệu.

```powershell
ssh -o UserKnownHostsFile=D:/gdg-oj-runtime/known_hosts -i D:/gdg-oj-runtime/vm_key -p 18222 debian@127.0.0.1 'sudo poweroff'
```

Trong Debian, ba dịch vụ `gdg-web`, `gdg-bridge` và `gdg-worker` tự khởi động cùng máy. Xem trạng thái bằng `systemctl status gdg-{web,bridge,worker}`. Tiến trình chấm chạy dưới tài khoản Linux riêng và dùng sandbox của DMOJ.

Trình cài lấy [website DMOJ](https://github.com/DMOJ/online-judge/tree/6aaddea6aaeabf4927b83787714509ff9fff8897) và [judge-server](https://github.com/DMOJ/judge-server/tree/1245dc4158dbb9e906c4c103e1ea939e012ee79b) theo hai commit đã ghim. Nginx phục vụ ứng dụng ở cổng 8000 trong máy ảo. Ở chế độ khởi tạo dữ liệu mẫu, thông tin tài khoản thử nghiệm được sinh trong `/var/lib/gdg-oj/accounts.json`.
