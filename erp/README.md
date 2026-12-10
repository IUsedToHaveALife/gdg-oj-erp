# GDG ERP

Mở [GDG ERP](http://127.0.0.1:18766/) trên máy Windows của dự án. Tài khoản quản trị là `damn`. Thông tin đăng nhập của bản cục bộ nằm trong [first-admin.json](../.local/erp/first-admin.json). Khi khởi tạo cơ sở dữ liệu mới, ERP sinh mật khẩu riêng. Có thể đổi mật khẩu trong **Phân quyền → Sửa**.

Khi cần bật máy chủ, chạy lệnh sau ở thư mục gốc dự án và giữ cửa sổ PowerShell mở trong lúc sử dụng. Lần đầu cần Python và kết nối PyPI để cài các gói trong `erp/requirements.txt`. Nếu ERP đã chạy nền thì chỉ cần mở đường dẫn trên.

```powershell
.\start-erp.ps1
```

ERP lắng nghe trên loopback cổng 18766. Dữ liệu nằm trong `.local/erp/erp.sqlite3`, khóa phiên nằm trong cùng thư mục. Các lần khởi động tiếp theo sử dụng lại dữ liệu đã lưu. OJ chạy riêng ở cổng 18765. Logo GDG trong ERP là bản sao của tài sản giao diện OJ.

## Contest và điểm OJ

1. Bật OJ bằng `./start-oj.ps1` và ERP bằng `./start-erp.ps1`. Trong **Học sinh**, mở hồ sơ, chọn **Cập nhật liên kết** và nhập tên đăng nhập OJ. ERP tra cứu mã hồ sơ OJ và kiểm tra trùng trước khi lưu. Chỉ quản trị viên có quyền ghép hoặc gỡ tài khoản.
2. Từ **Lớp học → Lịch học**, mở buổi cần gắn, chọn **Contest và điểm OJ**, nhập mã (ví dụ `gdgkhoidong`) vào mục **Trên lớp**, **Bài tập về nhà** hoặc **Khác** rồi chọn **Gắn contest**. Có thể gắn nhiều contest trong mỗi mục, xem bảng điểm, đồng bộ hoặc gỡ riêng từng contest. Quản trị viên và gia sư được phân công có thể quản lý contest của buổi.
3. Bảng hiển thị tổng điểm chính thức, điểm từng bài và số lượt nộp của học sinh trong buổi. OJ quyết định quyền xem bảng điểm và tên bài. Học sinh chưa ghép tài khoản, chưa tham gia, đã tham gia nhưng chưa nộp hoặc bị loại có trạng thái riêng.
4. Khi ERP chạy, sau mỗi lượt quét hệ thống đợi 60 giây rồi cập nhật các contest của buổi chưa hủy. Nếu OJ đã chấm lại và tính lại bảng xếp hạng, lần đồng bộ sau lấy điểm mới, kể cả khi điểm giảm. Bấm **Đồng bộ ngay** để lấy điểm tức thì hoặc tải lại trang để xem lần đồng bộ nền gần nhất. Khi mất kết nối, ERP giữ điểm và thời gian đồng bộ thành công gần nhất.

### Cấp quyền cho contest riêng tư

Contest công khai dùng được ngay. Với contest riêng tư, quản trị viên thiết lập một tài khoản đọc cho mỗi lớp ERP. Ví dụ, lớp có đường dẫn `/classes/12/` dùng tài khoản OJ `erpclass12`.

1. Trên OJ, tạo tài khoản thường `erpclass12` do quản trị viên giữ. Trong trang sửa hồ sơ của tài khoản này, tạo API token.
2. Trên máy ERP, chạy `python erp/manage.py set_oj_reader 12` rồi nhập token khi được hỏi. Khóa nằm trong thư mục dữ liệu cục bộ của ERP. Nếu thay token trên OJ, chạy lại lệnh để cập nhật.
3. Trong quản trị OJ, mở contest riêng tư, bật hiển thị contest cho người có quyền và thêm `erpclass12` vào danh sách **View contest scoreboard**. Quay lại buổi học của lớp 12 và gắn mã contest. Để thu hồi quyền, bỏ tài khoản khỏi danh sách này.

## Báo cáo luyện bài

Trong **Học sinh → Báo cáo học tập**, phụ huynh chọn tuần, tháng hoặc toàn bộ lịch sử. Mặc định báo cáo tính bài tự chọn ngoài giờ và bài về nhà. Lịch học dùng giờ Việt Nam. Mỗi bài chỉ tính một lần trong kỳ, kể cả khi con nộp lại nhiều ngày. Kết quả đúng yêu cầu OJ đã chấm chính thức và đạt trọn điểm.

Để lấy lịch sử lượt nộp của contest riêng tư, tài khoản đọc của lớp cần có cả quyền **View contest scoreboard** và **View contest submissions** trên contest tương ứng. Báo cáo báo thiếu dữ liệu nếu OJ chưa cho phép đọc contest của lớp.

## Từ hồ sơ đến học phí

1. Vào **Gia sư**, **Phụ huynh** và **Học sinh** để tạo hồ sơ. Trang chi tiết học sinh có lịch sử ghi danh, điểm danh và giao dịch theo quyền truy cập. Quản trị viên có thể liên kết học sinh từ hồ sơ phụ huynh.
2. Trong **Lớp học**, tạo lớp, chọn gia sư, học sinh, học phí và thù lao mỗi buổi. Trang lớp có thông tin chung, danh sách học sinh và lịch từng buổi. Khi thêm buổi, có thể đặt lịch lặp theo tuần. ERP kiểm tra trùng trước khi lưu cả đợt. Lịch dùng giờ Việt Nam.
3. Trong trang lớp, tab **Học sinh** hỗ trợ ghi danh, đặt học phí riêng và kết thúc ghi danh. Thay đổi ở lớp áp dụng cho các buổi từ hôm nay chưa bắt đầu điểm danh. Mỗi buổi đã ghi nhận giữ danh sách, gia sư và đơn giá riêng. Quản trị viên có thể hủy buổi chưa điểm danh, kèm lý do. Lịch sử lớp giữ lại thao tác ghi danh, thay đổi phân công và trạng thái.
4. Vào **Kế toán** để đối soát dòng tiền, công nợ và thù lao. Các buổi **Có mặt** và **Vắng không phép** tính theo đơn giá của buổi. Quản trị viên ghi nhận khoản thu và hoàn tiền. Sau khi tháng kết thúc, đối soát và chốt kỳ để ghi chi thù lao. Điều chỉnh phải thu sau khi chốt được lưu riêng cùng lý do và người ghi.
5. Trong **Phân quyền**, tạo tài khoản cho người dùng, chọn vai trò và hồ sơ tương ứng. Quản trị viên có thể đặt lại mật khẩu, đổi liên kết hồ sơ và khóa quyền đăng nhập.

| Vai trò | Phạm vi |
| --- | --- |
| Quản trị viên | Quản lý hồ sơ, lớp, lịch, điểm danh, khoản thu và tài khoản. |
| Gia sư | Xem lớp hiện tại, các buổi mình được phân công và thù lao theo tháng. Điểm danh những buổi mình phụ trách trong kỳ còn mở. |
| Phụ huynh | Xem lớp, lịch, điểm danh và học phí của các con đã liên kết. |
| Học sinh | Xem lớp, lịch, điểm danh và học phí của chính mình. |

## Kiểm tra

```powershell
python erp/manage.py test center
```

Bộ kiểm tra dùng cơ sở dữ liệu thử nghiệm riêng cho các luồng hồ sơ, lịch trùng, quyền theo từng người, khóa tài khoản, cập nhật học phí và ghi thu.
