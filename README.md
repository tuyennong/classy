# 🎒 Classy – Thời khóa biểu của lớp mình

Ứng dụng web tiếng Việt (giao diện pastel, mobile-first) quản lý thời khóa biểu lớp **10A1**:
học sinh xem lịch theo ngày, báo nghỉ, chat lớp, nhận thông báo; giáo viên chủ nhiệm quản lý
lịch học theo đúng ngày/buổi/tiết, duyệt báo nghỉ, quản lý học sinh.

## 🚀 Cách chạy

### Trên máy tính (Windows)
```bat
run.bat
```
hoặc:
```powershell
pip install -r backend\requirements.txt
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```
Mở trình duyệt: http://localhost:8000

### Trên LDPlayer (máy ảo Android)
1. Chạy `run.bat` ở máy tính (server lắng nghe `0.0.0.0:8000`).
2. Trong LDPlayer, mở app **Chrome/trình duyệt**, nhập địa chỉ:
   `http://<IP-máy-tính-trong-LAN>:8000` (VD: `http://192.168.1.10:8000`).
   Xem IP bằng lệnh `ipconfig` trên Windows.
3. Đăng nhập bằng tài khoản demo bên dưới. Có thể bấm **“Thêm vào màn hình chính”**
   trong Chrome để cài như app (PWA).

> Ghi chú: bản này là Web App responsive (theo mục 10 của đề bài). Dữ liệu lưu SQLite
> (`database/classy.db`) — đổi sang PostgreSQL khi triển khai thật chỉ cần thay lớp truy vấn.

## 🔑 Tài khoản demo (mật khẩu: `123456` cho tất cả)

| Vai trò | Tên đăng nhập | Mật khẩu | Ghi chú |
|---|---|---|---|
| 👩‍🏫 Giáo viên chủ nhiệm | `gv.huong` | `123456` | Cô Nguyễn Thị Hương – chủ nhiệm 10A1 |
| 🧑‍🎓 Học sinh | `hs.an` | `123456` | An Nguyễn |
| 🧑‍🎓 Học sinh | `hs.binh` | `123456` | Bình Trần |
| 🧑‍🎓 Học sinh | `hs.chi` | `123456` | Chi Võ |
| 🧑‍🎓 Học sinh | `hs.minh` | `123456` | Minh Hoàng |
| 🧑‍🎓 Học sinh | `hs.lan` | `123456` | Lan Anh |
| 🧑‍🎓 Học sinh | `hs.tuan` | `123456` | Tuấn Anh |
| 🧑‍🎓 Học sinh | `hs.thao` | `123456` | Thảo Nguyên |
| 🧑‍🎓 Học sinh | `hs.khoa` | `123456` | Khoa Đăng |
| 🧑‍🎓 Học sinh | `hs.tam` | `123456` | Tâm Như |
| 🧑‍🎓 Học sinh | `hs.phuc` | `123456` | Phúc Thịnh |
| 🧑‍🎓 Học sinh lớp **11A3** | `hs.mai` | `123456` | Mai Phương (HS11A3-001) |
| 🧑‍🎓 Học sinh lớp **11A3** | `hs.nam` | `123456` | Đức Nam |
| 🧑‍🎓 Học sinh lớp **11A3** | `hs.son` | `123456` | Sơn Tùng |

Trên màn hình đăng nhập có sẵn nút điền nhanh **“👩‍🏫 Giáo viên”** và **“🧑‍🎓 Học sinh”**.
Quên mật khẩu: demo đặt lại thành `123456` (màn hình production nên gửi email/SMS thật).

## ✨ Chức năng đã làm

**Chung**
- Đăng nhập/đăng xuất, ghi nhớ đăng nhập, đổi mật khẩu, quên mật khẩu (demo), phân quyền theo vai trò (backend kiểm tra).
- Mở app tự động chọn **hôm nay**, thanh T2–CN highlight ngày hiện tại + nhãn “Hôm nay”, nút ↩ về hôm nay, chuyển tuần trước/sau, **vuốt ngang** đổi ngày, ngày quá khứ mờ.
- Loading skeleton, empty state dễ thương, toast thành công/thất bại, đèn Online/Offline.
- Thông báo trong app: đổi lịch, báo nghỉ mới, duyệt/từ chối, tin nhắn chat, thông báo quan trọng; đánh dấu đã đọc.

**Học sinh**
- Xem lịch theo ngày/cả tuần (lịch tự sinh quanh ngày hiện tại nên hôm nay luôn có tiết), chi tiết tiết học, trạng thái Đã hủy/Đã thay đổi, màu riêng từng môn.
- **Báo nghỉ**: cả ngày / nửa ngày (sáng–chiều) / một tiết / nửa tiết (đầu–cuối), kèm lý do + ghi chú; xem lịch sử; hủy khi đang chờ duyệt. Giáo viên duyệt mới tính là nghỉ có phép.
- Chat lớp: text, emoji, ảnh (≤1,5MB), avatar/tên/giờ, phân chia theo ngày, tự cập nhật mỗi 3 giây, tự cuộn xuống cuối. Chat tách riêng theo từng lớp.
- **Nhiều lớp**: thanh chọn lớp dạng **dropdown** trên cùng (GV chọn lớp mình chủ nhiệm; HS chỉ thấy đúng lớp của mình). Lịch, báo nghỉ, chat, dashboard, danh sách HS đều lọc theo lớp đang chọn.

**Giáo viên chủ nhiệm**
- Dashboard: tổng học sinh, nghỉ hôm nay, chờ xác nhận, tiết hôm nay; thống kê số lần nghỉ từng học sinh.
- Quản lý TKB theo **đúng ngày–buổi–tiết–giờ**: thêm/sửa/xóa, hủy/khôi phục tiết, đổi môn/giờ/phòng, áp dụng “chỉ ngày này” hoặc “các tuần tiếp theo (12 tuần)”; thay đổi đồng bộ + tạo thông báo cho học sinh ngay.
- Quản lý báo nghỉ: lọc theo ngày/trạng thái/học sinh, xác nhận/từ chối kèm ghi chú, **xuất CSV**.
- **Tạo nhiều lớp** (nút “➕ Lớp mới” cạnh dropdown): đặt tên lớp, niên khóa, phòng học, tự tạo TKB mẫu; sửa/xóa lớp trống. Mỗi lớp có sĩ số riêng.
- Quản lý học sinh **theo từng lớp**: thêm tài khoản kèm thông tin cơ bản — họ tên, **mã học sinh, ngày sinh, giới tính, phụ huynh + SĐT, địa chỉ, email, ghi chú**; sửa/chuyển lớp (mỗi HS đúng 1 lớp), khóa/mở, xóa. Hồ sơ cá nhân của HS cũng hiển thị các thông tin này.
- Chat: ghim thông báo, xóa tin vi phạm, khóa/mở chat, gửi thông báo quan trọng.

## 🗃️ Cấu trúc

```
TKB/
├── run.bat                  # chạy nhanh trên Windows
├── README.md
├── backend/
│   ├── requirements.txt
│   └── app/main.py          # FastAPI: auth JWT, schedules, absences, chat, notifications, dashboard, students
├── frontend/
│   └── index.html           # SPA mobile-first (pastel) — phục vụ tại "/"
└── database/
    └── classy.db            # SQLite, tự seed dữ liệu demo khi khởi động lần đầu
```

## 🔌 API chính
`POST /api/auth/login` · `GET /api/schedules?date=` · `POST/PUT/DELETE /api/schedules` (GV) ·
`POST /api/absences`, `PUT /api/absences/{id}/review` (GV), `GET /api/absences/export.csv` ·
`GET/POST /api/messages`, `POST /api/messages/{id}/pin` (GV) · `GET /api/notifications` ·
`GET /api/dashboard` (GV) · `GET/POST/PUT/DELETE /api/students` (GV) · `GET /api/health`

## 🔒 Bảo mật
Mật khẩu băm PBKDF2; JWT HMAC ký bằng secret cấu hình qua biến môi trường `CLASSY_SECRET`;
học sinh chỉ thấy dữ liệu lớp mình và không sửa được lịch (backend trả 403); giáo viên chỉ
quản lý lớp được phân công.
"# classy" 
