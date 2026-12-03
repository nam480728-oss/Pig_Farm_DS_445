# TỔNG HỢP CÔNG VIỆC ĐÃ LÀM & TÀI LIỆU REVIEW NHÁNH `Thanh`

**Dự án:** `Pig_Farm_DS_445` — Hệ thống giám sát trang trại lợn thông minh qua camera (SmartFarm AI)  
**Người thực hiện:** Thành (TV3 — Webapp, Backend API, Database & Kiểm thử tích hợp)  
**Nhánh Git:** `Thanh` (repo `nam480728-oss/Pig_Farm_DS_445`)  
**Mục đích file:** Tổng hợp đầy đủ **đã làm những gì, làm như thế nào, gặp khó khăn gì, giải quyết ra sao, kết quả hiện tại** và **những điểm còn mở cần các thành viên khác đọc hiểu, chạy thử và góp ý (feedback)** trước khi ghép nối các module AI và merge nhánh.

---

## Mục lục
1. [Tóm tắt tiến trình thực hiện](#1-tóm-tắt-tiến-trình-thực-hiện)
2. [Cấu trúc sản phẩm đã xây dựng trên nhánh `Thanh`](#2-cấu-trúc-sản-phẩm-đã-xây-dựng-trên-nhánh-thanh)
3. [Chi tiết đã làm gì & làm như thế nào?](#3-chi-tiết-đã-làm-gì--làm-như-thế-nào)
4. [Những khó khăn đã gặp & cách giải quyết](#4-những-khó-khăn-đã-gặp--cách-giải-quyết)
5. [Kết quả đạt được & phạm vi kiểm chứng](#5-kết-quả-đạt-được--phạm-vi-kiểm-chứng)
6. [Cách pull nhánh `Thanh` về chạy thử & tích hợp](#6-cách-pull-nhánh-thanh-về-chạy-thử--tích-hợp)
7. [Các điểm chưa rõ / hạn chế hiện tại cần thành viên góp ý (Feedback)](#7-các-điểm-chưa-rõ--hạn-chế-hiện-tại-cần-thành-viên-góp-ý-feedback)

---

## 1. Tóm tắt tiến trình thực hiện

Phần việc của mình tập trung vào xây dựng **toàn bộ hệ thống Webapp trung tâm** để kết nối với các module AI của các thành viên khác (đếm lợn, phát hiện sổng chuồng, phát hiện người lạ/nghi trộm, theo dõi ăn uống, nhịp thở và cân nặng/độ phát triển). Quá trình làm trải qua 4 chặng chính:

| Giai đoạn | Mốc / Commit | Nội dung chính đã thực hiện |
|---|---|---|
| **Chặng 1** | Chuẩn bị & chốt giao diện dữ liệu (`docs/`) | Thống nhất định dạng JSON cho 9 loại sự kiện (`docs/dinh_dang_su_kien.md`), cấu trúc tọa độ vùng ROI (`docs/ve_vung.md`), kịch bản demo (`docs/kich_ban_demo.md`) và tài liệu hướng dẫn tích hợp (`HUONG_DAN.md`). |
| **Chặng 2** | Commit `79c22f8` (12/11/2026) | Dựng hoàn chỉnh Webapp v1 bằng Flask + SQLite (5.576 dòng thêm mới trên 35 file): đầy đủ các trang theo dõi, màn hình camera phong cách **Imou**, 2 chế độ AI (Tự động theo lịch & Kiểm tra thủ công), banner cảnh báo polling 3 giây, công cụ vẽ vùng `<canvas>`, báo cáo đàn & biểu đồ SVG, cầu nối `pipeline_adapter.py` (kèm `mock`), script `seed.py` / `simulate.py` / `demo.py` / `kiem_thu.py`. |
| **Chặng 3** | Commit `8535151` (18/11/2026) | Nâng cấp giao diện đa thiết bị **Responsive 3 cấp** + Design System (`shadcn.css`, bảng màu Graphite Sáng/Tối, icon SVG `_icons.html`), thêm **CRUD ô chuồng** (`o_chuong.js`), bổ sung tab **Phát triển ổn định**, lọc sự kiện `Chưa xử lý`, tinh gọn bộ công cụ vẽ vùng còn 4 công cụ thực dụng (`o`, `mang_an`, `lc_vung`, `lc_vach`), thêm xuất SQL MySQL (`xuat_mysql.py`, `trang_trai_mysql.sql`) và viết `BAO_CAO_TRINH_BAY.md`. |
| **Chặng 4** | Cập nhật mới nhất (20/11 – 26/11/2026) | Chuyển hoàn toàn từ SQLite + đồng bộ tay sang **MySQL duy nhất** (`pymysql`), cô lập database test tạm `TT_MYSQL_DB` trong `kiem_thu.py`, nâng cấp ảnh minh họa kiểm tra AI theo kịch bản (`demo/`), và tạo bộ **8 video test chuẩn HD `1280×720`** ở local để kiểm thử mô hình AI (không push các file `.mp4` nặng lên Git). |

---

## 2. Cấu trúc sản phẩm đã xây dựng trên nhánh `Thanh`

```text
DAKHMT/ (nhánh Thanh)
├── README.md
├── HUONG_DAN.md                  # Tài liệu hướng dẫn chi tiết v1 (từ chặng 2)
├── BAO_CAO_TRINH_BAY.md          # Báo cáo trình bày chi tiết, sơ đồ kiến trúc/ERD & Q&A
├── review.md                     # File tổng hợp công việc & yêu cầu feedback (file này)
├── demo_lac_nguoi_dem.mp4        # (Chỉ lưu local, không push Git) Video demo tổng hợp 1280x720
├── test_videos/                  # (Chỉ lưu local, không push Git) 8 video test model AI + tao_video_test.py
└── webapp/
    ├── app.py                    # Flask server: 10 route giao diện + 19 API/media endpoint
    ├── db.py                     # Kết nối MySQL duy nhất (pymysql), schema 5 bảng, cài đặt mặc định
    ├── events.py                 # Định nghĩa & validate 9 loại sự kiện, 3 mức độ
    ├── thong_bao.py              # Quy tắc quyết định hiện banner & kiểm tra hợp lệ cài đặt
    ├── vung.py                   # Kiểm tra, đọc/lưu vùng ROI tỉ lệ 0..1 và quy đổi sang pixel
    ├── phat_trien.py             # Tính chỉ số tăng trưởng đàn, đồng đều, phân nhóm & vẽ SVG chart
    ├── pipeline_adapter.py       # Cầu nối gọi ai/pipeline.py (tự fallback sang MOCK nếu chưa có)
    ├── seed.py                   # Tạo dữ liệu mẫu trong MySQL + ảnh giả lập
    ├── simulate.py               # CLI gửi sự kiện giả lập để test banner thời gian thực
    ├── demo.py                   # Script phát kịch bản demo 2 phút (có cờ --nhanh)
    ├── kiem_thu.py               # Bộ kiểm thử tự động 30 mục trên MySQL DB tạm
    ├── xuat_mysql.py             # Xuất/nạp backup DB MySQL sang file .sql (dùng với Navicat)
    ├── trang_trai_mysql.sql      # File dump SQL mẫu (từ chặng 3)
    ├── requirements.txt          # flask>=3.0, opencv-python-headless, numpy, pymysql>=1.1
    ├── docs/                     # Hợp đồng tích hợp ngắn gọn cho TV2, TV4, TV5
    ├── templates/                # 14 file Jinja2 HTML (base, _icons, _su_kien_item, các màn hình)
    ├── static/css/               # app.css + shadcn.css (Sáng/Tối, Responsive 3 cấp)
    ├── static/js/                # app.js, xem_camera.js, ve_vung.js, chay_video.js, o_chuong.js
    └── data/                     # (Trong .gitignore) Ảnh camera, video upload, ảnh sự kiện/con
```

---

## 3. Chi tiết đã làm gì & làm như thế nào?

### 3.1. Backend, API & Cơ sở dữ liệu MySQL (`webapp/db.py`, `webapp/app.py`)
- **Làm gì:** Xây dựng máy chủ Flask phục vụ cả trang web lẫn REST/JSON API cho các module AI gọi vào, lưu trữ toàn bộ dữ liệu có cấu trúc trong **1 database MySQL duy nhất** (`trang_trai`, engine `InnoDB`, `utf8mb4_unicode_ci`), còn file ảnh/video lưu trên đĩa (`webapp/data/`).
- **Làm như nào:**
  - Thiết kế **5 bảng** trong `db.py`:
    1. `o_chuong`: thông tin ô chuồng cố định (`ma`, `ten`, `so_dang_ky`, `camera`, `vung_json`). Lưu vùng ROI dạng JSON thay vì tách bảng tọa độ để đọc/ghi nguyên khối trong 1 truy vấn.
    2. `dan`: tách riêng lứa lợn nuôi trong ô (`ma`, `o` khóa ngoại sang `o_chuong.ma`, `so_con`, `ngay_nhap`, `kg_nhap_tb`, `moc_kg_ngay`). Khóa ngoại giúp ngăn xóa nhầm ô chuồng khi đang nuôi đàn.
    3. `lan_do`: chuỗi thời gian cân nặng từng cá thể (`id`, `dan` khóa ngoại sang `dan.ma`, `con_id`, `thoi_gian`, `kg`, `anh`).
    4. `su_kien`: nhật ký cảnh báo (`id`, `loai`, `o`, `thoi_gian`, `muc`, `anh`, `du_lieu` JSON, `trang_thai`, `hien_ngay`, có index `ix_su_kien_tg` trên `thoi_gian DESC`).
    5. `cai_dat`: cặp `khoa` – `gia_tri` JSON (`gio_canh_gac`, `gio_dem`, `gio_cho_an`, `tu_dong`, `nguong`), tự ghép với `DEFAULT_SETTINGS` khi có khóa con mới.
  - Viết 3 lớp bọc `_Row`, `_CursorWrapper`, `_ConnWrapper` trong `db.py` quanh `pymysql` để quản lý transaction `commit`/`rollback` tự động qua `with db.connect() as c:` và hỗ trợ truy cập cột theo cả tên (`r['ma']`) lẫn vị trí (`r[0]`).
  - Viết `xuat_mysql.py` để xuất toàn bộ bảng và dữ liệu ra `trang_trai_mysql.sql` hoặc nạp thẳng sang máy khác qua `--host`, phục vụ kiểm tra trực quan bằng Navicat.
  - Triển khai **10 trang HTML** (`/`, `/o-chuong`, `/xem/<ma>`, `/dan`, `/dan/<ma>`, `/su-kien`, `/cai-dat`, `/ve-vung`, `/ve-vung/<ma>`, `/chay-video`) và **19 endpoint API / media** (CRUD ô chuồng, đọc/lưu vùng, tải ảnh camera, kiểm tra AI thủ công, nhận/lấy/phản hồi sự kiện, polling thông báo, ghi/xem báo cáo cân nặng, đọc/lưu cài đặt, chạy/theo dõi job video, phục vụ file `camera` & `recordings`).

### 3.2. Giao diện Webapp & Tương tác người dùng (`templates/`, `static/`)
- **Làm gì:** Thiết kế giao diện giám sát trực quan theo phong cách ứng dụng camera **Imou**, chạy mượt trên cả điện thoại, máy tính bảng và màn hình máy tính.
- **Làm như nào:**
  - **Responsive 3 cấp (`base.html`, `app.css`, `shadcn.css`):** Mobile (`<768px`) hiện thanh 5 tab dưới đáy; Tablet (`>=768px`) đưa menu lên topbar; Desktop (`>=900px`) hiện sidebar trái `248px`. Có nút chuyển **Sáng / Tối** lưu vào `localStorage["tt_theme"]`. Thay toàn bộ emoji bằng bộ SVG Lucide đồng nhất trong `_icons.html`.
  - **Màn hình Xem Camera (`/xem/<ma>` — `xem_camera.html`, `xem_camera.js`):**
    - Bố cục 2 cột trên desktop: cột trái gồm khung player camera (đồng hồ thời gian thực, nút Tạm dừng/Tiếp tục, Toàn màn hình, nút `Hình gốc`, lớp phủ `<svg id="zones">` bật/tắt vùng AI, thanh chuyển ô có chấm đỏ cảnh báo, các nút Chụp ảnh / Vùng AI / Cập nhật hình từ ảnh hoặc video / Vẽ vùng AI) và khung kết quả `#ai-result`.
    - Cột phải gồm thống kê ô (`Đăng ký`, `AI đếm`, `Sự kiện mới`), **6 thẻ chức năng AI** (`Đếm số lợn`, `Độ phát triển`, `Phát hiện người`, `Theo dõi ăn uống`, `Sổng chuồng`, `Sức khỏe & Nhịp thở`) với công tắc gạt **Tự động ↔ Thủ công** (gửi `PUT /api/cai-dat`) và nút **Kiểm tra ngay** (gửi `POST /api/o/<ma>/kiem-tra`), kèm nút **Thử tình huống cảnh báo** để demo ngay hiệu ứng khoanh khung đỏ, ghi DB và bật banner.
  - **Quản lý Ô chuồng (`/o-chuong` — `o_chuong.js`):** Cho phép thêm ô mới (kèm ảnh/video hoặc tự sinh ảnh mẫu `tao_anh_camera_mau()`), sửa qua API, và xóa ô có kiểm tra ràng buộc đàn đang nuôi.
  - **Banner cảnh báo nổi & Lightbox (`app.js`):** Polling `GET /api/thong-bao?sau=<id>` mỗi **3 giây**; giữ hàng đợi `hangDoi` và con trỏ `sau` trong `sessionStorage` để chuyển trang không mất cảnh báo; hỗ trợ nút `Đúng` / `Báo nhầm` cập nhật đồng bộ cả banner, tin nhắn camera và danh sách sự kiện; click ảnh mở Lightbox hỗ trợ phím `Enter`/`Space`/`Escape`.

### 3.3. Quy tắc sự kiện & lớp thông báo (`events.py`, `thong_bao.py`)
- **Làm gì:** Chuẩn hóa dữ liệu AI gửi về và quyết định sự kiện nào được đẩy cảnh báo tức thời lên màn hình chủ trại.
- **Làm như nào:**
  - `events.validate()` bắt buộc 4 trường `loai` (9 loại: `dem_thieu`, `dem_du`, `nguoi_la`, `nghi_trom`, `lac_chuong`, `nghi_chet`, `tho_nhanh`, `bo_an`, `o_an_kem`), `o`, `thoi_gian` (ISO 8601), `muc` (`khan_cap`, `canh_bao`, `thong_tin`), kèm `anh` và `du_lieu` tùy chọn.
  - `thong_bao.quyet_dinh()` gán `hien_ngay = 1` nếu: thuộc nhóm `LUON_HIEN_NGAY` (`nghi_trom`, `lac_chuong`, `nghi_chet`), hoặc `muc == "khan_cap"`, hoặc `muc == "canh_bao"` (trừ `nguoi_la`). Riêng `nguoi_la` chỉ đặt `hien_ngay = 1` khi `gio_canh_gac.bat == True` và thời điểm sự kiện nằm trong khung giờ canh gác (hàm `trong_gio_canh_gac()` hỗ trợ cả khung giờ vắt qua nửa đêm như `20:00–05:00`). Mức `thong_tin` (ví dụ `dem_du`) chỉ lưu DB (`hien_ngay = 0`).
  - `thong_bao.kiem_tra_cai_dat()` kiểm tra định dạng `HH:MM`, số phút ăn uống (`5–180`), giờ đếm (`1–240` phút) và các ngưỡng (`> 0`).

### 3.4. Công cụ vẽ vùng ROI trên camera (`vung.py`, `ve_vung.js`)
- **Làm gì:** Cho phép chủ trại tự vẽ các vùng quan tâm trực tiếp trên ảnh camera (hoặc khung hình đầu trích từ video tải lên) để các model AI đọc lại qua API.
- **Làm như nào:**
  - Giao diện `<canvas>` hỗ trợ 4 công cụ: `o` (đa giác ô chuồng màu xanh), `mang_an` (nhiều đa giác máng ăn màu vàng), `lc_vung` (đa giác vùng ngoài chuồng màu đỏ), `lc_vach` (vạch giới hạn gồm 2 điểm đầu vạch + 1 điểm `diem_ngoai` ở phía ngoài vạch).
  - Toàn bộ tọa độ được chuẩn hóa `0..1` theo chiều rộng/cao ảnh. Khi các module AI gọi `GET /api/o/<ma>/vung?pixel=1&rong=1280&cao=720`, `vung.sang_pixel()` tự nhân làm tròn sang đúng tọa độ pixel video.

### 3.5. Theo dõi đàn & báo cáo tăng trưởng (`phat_trien.py`)
- **Làm gì:** Tiếp nhận dữ liệu cân nặng từng cá thể từ `POST /api/lan-do`, tổng hợp chỉ số sinh trưởng và phân nhóm cảnh báo sức khỏe/tăng trưởng.
- **Làm như nào:**
  - Gom các lần đo theo ngày và theo `con_id`; nếu một con được đo nhiều lần trong cùng ngày thì lấy **lần đo cuối cùng trong ngày** để tránh lệch trung bình.
  - Tính trung bình đàn gần nhất (`tb_kg`), mốc chuẩn (`kg_nhap_tb + moc_kg_ngay × tuổi ngày`), mức tăng trưởng kỳ gần nhất (chỉ so sánh trên tập `con_id` có mặt ở cả hai ngày đo để công bằng), độ đồng đều biên `±10%` kèm `CV%`.
  - Phân nhóm theo ngưỡng cấu hình trong `cai_dat.nguong`: `con_coi` (`<= TB × (1 - coi_phan_tram/100)`), `con_lon_nhanh` (`>= TB × (1 + lon_nhanh_phan_tram/100)`) và `con_binh_thuong` (phần ở giữa, hiển thị ở tab **Phát triển ổn định**).
  - Tự sinh biểu đồ đường SVG (`ve_bieu_do()`, khung `680×240`) so sánh trung bình đàn thực tế với đường mốc chuẩn nét đứt.

### 3.6. Cầu nối AI Pipeline & Bộ 8 Video Kiểm thử (`pipeline_adapter.py`, `test_videos/`)
- **Làm gì:** Chuẩn bị cơ chế chạy video bất đồng bộ nối với `ai/pipeline.py` và tạo bộ video test chuẩn khớp với vùng ROI của Ô A / Ô B.
- **Làm như nào:**
  - `POST /api/chay-video` lưu video (tối đa 500 MB) vào `data/videos/`, sinh mã `job` 8 ký tự hex và chạy trong `threading.Thread` nền; trang `/chay-video` (`chay_video.js`) hỏi tiến độ mỗi 1 giây qua `GET /api/chay-video/<job>`.
  - `pipeline_adapter.py` tự kiểm tra `importlib.import_module("ai.pipeline")`: nếu có thì gọi `chay_video(nguon, o, vung_px, on_event, tien_do)`, nếu chưa có thì chạy `_mock()` (phát hiện từ khóa `dem`, `nguoi`, `lac`, `ngu`, `an` trong tên file hoặc chọn 2 mẫu ngẫu nhiên).
  - Tạo bộ 8 video kiểm thử chuẩn **1280×720, 25 FPS, codec H.264 (`yuv420p`)** ở thư mục local `test_videos/` (chưa push lên Git để giữ repo nhẹ; có thể gửi riêng nếu cần test) bằng OpenCV + `imageio_ffmpeg`:
    1. `01_dem_lon_o_A.mp4` (10s): toàn cảnh Ô A (`>= 5s` vượt `dem_giu_giay`).
    2. `02_nguoi_la_xam_nhap_o_A.mp4` (10s): 2s bình thường → ~8s có người (`~200` khung liên tiếp > `nguoi_khung_lien_tiep = 10`).
    3. `03_lac_chuong_song_chuong_o_A.mp4` (12s): 2s bình thường → ~10s có 1 con ra hành lang phải (khớp vùng đỏ `lac_chuong` Ô A, > `lac_chuong_giay = 5s`).
    4. `04_an_uong_bo_an_o_A.mp4` (10s): 7 con ở máng ăn phải, 1 con nằm tách đàn bên trái.
    5. `05_suc_khoe_tho_nhanh_ngu_o_A.mp4` (12s): dùng `apply_breathing_warp()` (`cv2.remap`) tạo chuyển động phập phồng lồng ngực con nằm tách đàn ở tần số **0.9 Hz = 54 nhịp/phút** (> `tho_nhanh_nhip_phut = 40`).
    6. `06_suc_khoe_nghi_chet_o_A.mp4` (12s): con nằm tách đàn hoàn toàn bất động (**0 nhịp/phút**).
    7. `07_phat_trien_can_nang_o_B.mp4` (8s): góc camera Ô B rõ từng cá thể.
    8. `08_tong_hop_full_o_A_dem_nguoi_lac_an_ngu.mp4` (20s): chuyển tuần tự qua 4 kịch bản.

---

## 4. Những khó khăn đã gặp & cách giải quyết

| STT | Khó khăn gặp phải | Cách đã giải quyết |
|---|---|---|
| 1 | **Chưa có module `ai/pipeline.py` hoàn chỉnh lúc dựng Webapp:** Các model AI của thành viên khác làm song song trên các nhánh riêng nên không thể đợi đủ model mới dựng UI và luồng cảnh báo. | Tách rời Webapp và AI qua hợp đồng HTTP (`/api/su-kien`, `/api/lan-do`, `/api/o/<ma>/vung`), tạo `pipeline_adapter.py` tự chuyển `pipeline ↔ mock`, đồng thời bổ sung nút **Kiểm tra ngay** & **Thử tình huống cảnh báo** trên `/xem/<ma>` để test và demo trọn vẹn luồng ảnh khoanh khung + DB + banner. |
| 2 | **Chuyển đổi cơ sở dữ liệu từ SQLite sang MySQL-only:** Ban đầu dùng SQLite (`trang_trai.db`), sau đó thử đồng bộ 2 chiều sang MySQL (`sync_mysql`) trong commit `8535151`, nhưng chạy 2 DB dễ lệch dữ liệu khi kiểm thử và cú pháp SQLite (`?`, `json_extract`, `INSERT OR IGNORE`, `sqlite3.Row`) khác MySQL. | Loại bỏ hẳn SQLite và `sync_mysql`; viết wrapper `_Row` / `_CursorWrapper` / `_ConnWrapper` trong `db.py` quanh `pymysql` để giữ nguyên cấu trúc code gọn; chuyển toàn bộ câu SQL sang cú pháp MySQL 8/MariaDB; dùng biến môi trường `TT_MYSQL_DB` tạo DB test tạm `trang_trai_test_<pid>` để test không làm rác dữ liệu thật. |
| 3 | **Tọa độ vùng vẽ bị lệch giữa các màn hình & độ phân giải video khác nhau:** Canvas trên điện thoại/máy tính thay đổi kích thước khi thu phóng, còn video camera có thể là `640×360`, `1280×720` hoặc `1920×1080`. | Lưu toàn bộ tọa độ vùng theo tỉ lệ chuẩn hóa **`0..1`**; trên giao diện camera dùng `<svg viewBox="0 0 100 100" preserveAspectRatio="none">` để luôn khớp với ảnh; cung cấp `?pixel=1&rong=...&cao=...` qua `vung.sang_pixel()` cho module AI. |
| 4 | **Cảnh báo mất khi chuyển trang & nhiễu banner vào ban ngày:** Webapp multi-page sẽ mất DOM mỗi khi chuyển route; ngoài ra ban ngày người ra vào cho ăn sẽ làm bật banner liên tục, còn giờ canh gác ban đêm (`20:00–05:00`) vắt qua 0h sáng. | Lưu hàng đợi `hangDoi` và ID cuối `sau` trong `sessionStorage`, polling mỗi 3s và reload ngầm phần `.screen` bằng `DOMParser` để giữ nguyên `#banner`. Trong `thong_bao.py`, xử lý riêng khoảng giờ vắt qua nửa đêm và tách quy tắc `nguoi_la` ngày/đêm bằng cờ `hien_ngay`. |
| 5 | **Đồng bộ cài đặt 2 chiều & tránh mất dữ liệu form khi auto-reload:** Gạt công tắc tự động ngay ở `/xem/<ma>` phải cập nhật chung bảng `cai_dat` với `/cai-dat`, và trang `/o-chuong` có `autoreload` dễ làm mất dữ liệu nếu người dùng đang mở form thêm ô mới. | Đồng bộ hai chiều `tu_dong.dem_lon ↔ gio_dem.bat` và `tu_dong.canh_gac ↔ gio_canh_gac.bat` tại `PUT /api/cai-dat`; JS ở `xem_camera.js` tự rollback công tắc nếu API lỗi; `app.js` tạm bỏ qua `autoreload` khi `#box-them-o` đang mở. |
| 6 | **Thiếu video mẫu chuẩn cho các tình huống hiếm (nhịp thở 54 lần/phút, sổng chuồng):** Video thực tế khó kiểm soát đúng ngưỡng `40 bpm` hay đúng vị trí vùng ROI của Ô A để kiểm thử tự động. | Viết `test_videos/tao_video_test.py` dựng 8 video chuẩn H.264 (`1280×720, 25 FPS`), dùng `cv2.remap` tạo chuyển động phập phồng lồng ngực đúng tần số `0.9 Hz` (`54 nhịp/phút`) trên ảnh chuồng Ô A để các bạn làm model sức khỏe test trực tiếp. |

---

## 5. Kết quả đạt được & phạm vi kiểm chứng

### 5.1. Kiểm thử tự động (`webapp/kiem_thu.py`)
Đã chạy `python kiem_thu.py` trên database MySQL test tạm (`trang_trai_test_<pid>`, tự xóa sau khi test) và đạt **30/30 bài kiểm tra (`TẤT CẢ ĐẠT`, mã thoát `0`)**:
- **11 kiểm tra giao diện HTML (`HTTP 200`):** `/`, `/o-chuong`, `/dan`, `/dan/D01`, `/dan/D01?tab=coi`, `/dan/D01?tab=binh_thuong`, `/su-kien`, `/cai-dat`, `/ve-vung`, `/ve-vung/A`, `/chay-video`.
- **13 kiểm tra sự kiện & quy tắc banner:** nhận đủ 8 loại sự kiện (`nghi_trom`, `lac_chuong`, `nghi_chet`, `dem_thieu`, `tho_nhanh`, `bo_an`, `o_an_kem`, `dem_du`), xác minh `dem_du` không bật banner, xác minh `nguoi_la` ban ngày chỉ lưu (`hien_ngay=False`) và ban đêm bật banner (`hien_ngay=True`), từ chối dữ liệu sai (`HTTP 400`), kiểm tra hiển thị nhãn `Nhịp thở` trên `/su-kien`.
- **3 kiểm tra báo cáo đàn:** ghi lần đo (`POST /api/lan-do`), xác minh báo cáo đủ các trường (`tb_kg`, `tang_kg`, `tang_pct`, `dong_deu_pct`, `con_coi`, `con_lon_nhanh`, `con_binh_thuong`), từ chối cân nặng không hợp lệ (`kg = 9999`).
- **3 kiểm tra vùng & chạy video:** lưu vùng (`PUT /api/o/B/vung`), đọc quy đổi pixel `1920×1080`, upload và chạy xong job video giả lập ở chế độ `mock` và sinh sự kiện.

### 5.2. Sản phẩm & dữ liệu kiểm chứng hiện có
- **Webapp MySQL-only hoàn chỉnh:** giao diện đa thiết bị (Mobile / Tablet / Desktop), Sáng/Tối, 6 thẻ AI điều khiển tự động/thủ công, CRUD ô chuồng, vẽ vùng ROI, báo cáo đàn 4 tab + SVG chart, nhật ký & phản hồi `Đúng`/`Báo nhầm`.
- **Bộ 8 video test HD (`test_videos/01..08_*.mp4`) + `demo_lac_nguoi_dem.mp4` (lưu tại máy local):** đã tạo và kiểm tra mở được bằng OpenCV đúng kích thước `1280×720`, `25 FPS` (200–500 frame tùy kịch bản, riêng `demo_lac_nguoi_dem.mp4` là `1280×720`, `24 FPS`, 136 frame).
- **Phạm vi chưa kiểm tra tự động / còn ở mức giả lập (nói rõ để nhóm nắm):**
  - Các route `/xem/<ma>`, CRUD ô chuồng (`/api/o-chuong`), và `/api/o/<ma>/kiem-tra` chưa nằm trong danh sách test tự động của `kiem_thu.py` (mới kiểm thử qua trình duyệt/giao diện).
  - `pipeline_adapter.py` mới chạy thực tế ở chế độ **`mock`** vì nhánh `Thanh` chưa có `ai/pipeline.py` của nhóm AI.
  - Tính năng **Kiểm tra ngay** (`/api/o/<ma>/kiem-tra`) hiện dùng khung bounding box mẫu (`_PIG_BOXES` và ảnh trong `data/camera/demo/`) để minh họa luồng xử lý, chưa gọi model AI thật.
  - Lưu ý đồng bộ trên Git: nhánh `Thanh` vừa push bản code `webapp/` (MySQL-only) và `review.md`; các file `.mp4` test và bản nháp chỉnh sửa thêm của `BAO_CAO_TRINH_BAY.md` hiện giữ ở local.

---

## 6. Cách pull nhánh `Thanh` về chạy thử & tích hợp

```bash
git fetch origin
git checkout Thanh
git pull origin Thanh
```

### Chạy Webapp cục bộ (yêu cầu Python >= 3.10 và MySQL/MariaDB đang bật)
```bash
cd webapp
pip install -r requirements.txt
# Nếu MySQL của máy bạn có mật khẩu hoặc cổng khác mặc định (127.0.0.1:3306, user root, pass rỗng):
# set MYSQL_PASSWORD=...   (hoặc export MYSQL_PASSWORD=... trên Linux/macOS)
python seed.py          # Tạo database 'trang_trai' và dữ liệu mẫu (CẢNH BÁO: Xóa dữ liệu cũ trong DB!)
python kiem_thu.py      # Chạy bộ test tự động 30 mục (không đụng DB 'trang_trai' thật)
python app.py           # Mở trình duyệt tại http://127.0.0.1:5000
```

### Tích hợp nhanh cho các thành viên khác
- **Đọc vùng ROI của ô `A` theo pixel video `1280×720`:** `GET http://127.0.0.1:5000/api/o/A/vung?pixel=1&rong=1280&cao=720`
- **Gửi sự kiện AI về Webapp:** `POST http://127.0.0.1:5000/api/su-kien` (chi tiết trong `webapp/docs/dinh_dang_su_kien.md`)
- **Gửi cân nặng đàn:** `POST http://127.0.0.1:5000/api/lan-do`
- **Gắn pipeline video thật:** Tạo `ai/pipeline.py` (import được từ `webapp/`) có hàm `chay_video(nguon, o, vung, on_event, tien_do=None)`.

---

## 7. Các điểm chưa rõ / hạn chế hiện tại cần thành viên góp ý (Feedback)

Mình liệt kê thẳng những điểm còn đang phân vân hoặc chưa khớp giữa các nhánh để mọi người đọc và góp ý sớm:

1. **Hợp đồng `ai/pipeline.py` & ghép code với nhánh `BaoNguyen_v2` và `mainguyen`:**
   - Nhờ bạn phụ trách tích hợp pipeline và **Bảo Nguyên** (`BaoNguyen_v2` — YOLO11l `src/engine.py`, `src/counting.py`, `src/escape.py`) và **Mai Nguyên** (`mainguyen` — `nghi_trom.py`) xem giúp hàm `chay_video(nguon, o, vung, on_event, tien_do=None)` trong `webapp/pipeline_adapter.py` đã đủ tham số cho code của mọi người chưa?
   - Ví dụ: ngoài `vung` (pixel), các model có cần `pipeline_adapter.py` truyền thêm bộ ngưỡng `st["nguong"]` và `st["gio_canh_gac"]` từ `cai_dat` vào không, hay các bạn tự `GET /api/cai-dat`?
2. **Công cụ `vat_tham_chieu` cho bài toán ước lượng cân nặng (`phat_trien`):**
   - Trong `HUONG_DAN.md` và `webapp/docs/ve_vung.md` ban đầu có mục `vat_tham_chieu` (chấm 2 điểm biết chiều dài cm thật để đổi `cm_moi_pixel`), nhưng ở commit `8535151` mình đã bỏ công cụ này khỏi `vung.py` và `ve_vung.js` để giao diện vẽ vùng gọn hơn.
   - **Câu hỏi cho thành viên làm cân nặng / độ phát triển:** Mô hình ước lượng cân nặng của bạn có cần `vat_tham_chieu` không? Nếu cần thì mình sẽ bật lại công cụ này trên `/ve-vung`.
3. **Thư mục `webapp/data/` đang bị chặn trong `.gitignore` (ảnh camera thật & ảnh tình huống `demo/`):**
   - Khi các bạn pull nhánh `Thanh` về sẽ chưa có ảnh camera thật của Ô A–D hay thư mục `webapp/data/camera/demo/` (`A_nguoi_la.jpg`, `A_lac_chuong.jpg`, `A_bo_an.jpg`); chạy `python seed.py` sẽ chỉ tạo ảnh hình bầu dục giả lập.
   - **Câu hỏi cho cả nhóm:** Có nên đưa một bộ ảnh camera mẫu nhỏ (vài trăm KB) ra ngoài `data/` (ví dụ `webapp/assets_mau/` hoặc trong `test_videos/`) để mọi người pull về chạy ra giao diện giống hệt lúc demo không?
4. **Cơ chế chạy AI tự động theo lịch & xử lý nút "Kiểm tra ngay":**
   - Hiện tại 6 công tắc **Tự động** và khung giờ trên `/xem/<ma>` + `/cai-dat` mới lưu cấu hình vào MySQL (`cai_dat`), **chưa có scheduler nền** trong Flask để tự động kích hoạt model khi tới giờ (vd `07:00` tự đếm, `20:00` bật canh gác). Nhóm muốn bên Webapp chạy background scheduler hay bên service AI tự đọc `GET /api/cai-dat` để quyết định lúc nào chạy?
   - Nút **Kiểm tra ngay** (`/api/o/<ma>/kiem-tra`) hiện đang vẽ khung mẫu (`_PIG_BOXES`) lên ảnh tĩnh. Sau khi nối được model thật, mọi người muốn giữ nút này cho phép chạy inference thật trên 1 khung hình hiện tại hay tách riêng với luồng `/chay-video`?
5. **Đồng bộ lại tài liệu cũ (`HUONG_DAN.md`) & file dump `webapp/trang_trai_mysql.sql`:**
   - `HUONG_DAN.md` (từ chặng 2) vẫn mô tả bản SQLite (`trang_trai.db`), khung 420px và `vat_tham_chieu` (bản mới nhất là `BAO_CAO_TRINH_BAY.md`). Nếu nhóm thấy dễ nhầm, mình sẽ cập nhật lại `HUONG_DAN.md` hoặc gộp gọn tài liệu.
   - File `webapp/trang_trai_mysql.sql` hiện tại là bản dump từ ngày 13/11 (chưa có tọa độ `vung_json` Ô A dùng chung với `test_videos/`). Nếu các bạn cần file `.sql` có sẵn vùng ROI của Ô A để import vào Navicat, mình sẽ xuất lại bằng `python xuat_mysql.py`.
6. **Chạy thử bộ video test chuẩn HD trên model AI thật:**
   - Mình đã chuẩn bị sẵn bộ 8 video `1280×720 @ 25fps` ở local (`test_videos/01..08_*.mp4`, không đẩy file nặng lên Git). Nếu **Bảo Nguyên** và **Mai Nguyên** cần dùng để test model `pig_det.pt` hay `nghi_trom.py`, nhắn mình gửi qua để chạy thử rồi góp ý xem kích thước/góc quay/ngưỡng đã phù hợp chưa nhé.
7. **Tên gọi `lac_chuong` (trong JSON/DB) vs `Sổng chuồng` (trên giao diện):**
   - Mình giữ nguyên key `"lac_chuong"` trong API và database để không gãy code của các bạn đã viết theo hợp đồng tuần 1, chỉ đổi chữ hiển thị sang `"Sổng chuồng"` cho đúng ngữ cảnh chăn nuôi. Mọi người xác nhận giữ nguyên như vậy nhé?
8. **Chế độ phản hồi `Đúng` / `Báo nhầm` & bảo mật khi demo:**
   - Hiện bấm `Đúng` / `Báo nhầm` mới lưu trạng thái (`dung` / `bao_nham`) vào bảng `su_kien` để lọc việc chưa xử lý, chưa dùng để tự điều chỉnh ngưỡng cảnh báo. Nhóm có cần thêm màn hình thống kê tỉ lệ cảnh báo đúng/sai (Precision theo phản hồi chủ trại) cho phần đánh giá báo cáo cuối kỳ không?

---
*Mọi góp ý (điểm nào chưa hiểu luồng, API thiếu trường, hay cần sửa cấu trúc dữ liệu) các bạn cứ ghi chú trực tiếp hoặc nhắn lại để mình cập nhật trước khi merge vào `main`.*
