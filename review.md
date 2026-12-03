# REVIEW CÔNG VIỆC: TIỀN XỬ LÝ & CHUẨN HÓA DỮ LIỆU (DATA PREPROCESSING)

* **Người thực hiện:** Trần Bùi Minh Nhật

* **Phạm vi công việc:** Tiền xử lý, làm sạch, phân chia tập dữ liệu và kiểm tra tính toàn vẹn đầu vào cho chuỗi mô hình thị giác máy tính (`pig_det.pt`, `pig_seg.pt`).

* **Mục đích tài liệu:** Giúp các thành viên phụ trách huấn luyện mô hình (Training) và tích hợp hệ thống (Webapp) nắm rõ cấu trúc dữ liệu, cách thức xử lý, các điểm cần lưu ý để tiện review và phản hồi (feedback).

## 1. Tổng quan:

Toàn bộ công việc tập trung vào việc biến đổi dữ liệu thô từ các bộ dữ liệu gốc (`PigDetect` và `PIGRGB-Weight`) thành cấu trúc thư mục tiêu chuẩn của **Ultralytics YOLO** lưu tại `data/processed/`.

Cụ thể, tôi đã xây dựng và thực thi **3 script Python độc lập** trong thư mục `scripts/`:

1. **`scripts/chuan_bi_pigdetect.py`**: Chuẩn hóa và chia tập dữ liệu phát hiện cá thể lợn (`pig_det`).

2. **`scripts/mat_na_sang_yolo.py`**: Cắt vùng đối tượng (crop), chuyển đổi mặt nạ nhị phân thành đa giác chuẩn YOLO-seg và chia tập theo cá thể (`pig_seg`).

3. **`scripts/kiem_tra_du_lieu.py`**: Rà soát số lượng file, thống kê nhãn và kiểm tra chéo chống trùng lặp dữ liệu.

## 2. Chi tiết cách làm (Methodology)

### 2.1. Xử lý dữ liệu Phát hiện lợn (`scripts/chuan_bi_pigdetect.py`)

* **Nguồn dữ liệu:** 2.931 ảnh từ 31 chuồng (bao gồm cả ảnh ban ngày và ảnh hồng ngoại ban đêm) từ thư mục `dev/` (2.681 ảnh) và `test/` (250 ảnh).

* **Cách thực hiện:**

  * Sử dụng `random.seed(42)` để cố định tính ngẫu nhiên (đảm bảo bất kỳ ai chạy lại code cũng ra kết quả chia giống hệt nhau).

  * Trộn ngẫu nhiên 2.681 ảnh trong `dev/` và tách chính xác **250 ảnh** làm tập `val`, **2.431 ảnh** còn lại làm tập `train`. Giữ nguyên 250 ảnh tập `test` độc lập.

  * Đồng bộ toàn bộ tệp nhãn `.txt` theo chuẩn YOLO 1 lớp (`class_id = 0`: `<0> <x_center> <y_center> <width> <height>`).

### 2.2. Xử lý dữ liệu Phân đoạn lưng (`scripts/mat_na_sang_yolo.py`)

* **Nguồn dữ liệu:** Tập `RGB_MASK_3394` thuộc bộ `PIGRGB-Weight` (gồm 3.394 ảnh RGB và 3.394 ảnh mặt nạ vẽ tay tương ứng của 51 con lợn).

* **Cách thực hiện:**

  * **Chia tập theo cá thể (Pig-ID Split):** Quét 51 thư mục con (mỗi thư mục là 1 con lợn), xáo trộn với `seed=42` và chia tỷ lệ 80/20: **40 con cho tập `train`** (2.769 ảnh) và **11 con cho tập `val`** (625 ảnh).

  * **Cắt khung bao quanh (Bounding Box Crop):** Nhị phân hóa mặt nạ (`threshold > 127`), tìm khung chữ nhật bao quanh con lợn chính ở giữa (`cv2.boundingRect`), sau đó **nới rộng biên thêm 12% mỗi cạnh** (`pad_w`, `pad_h`) và cắt đồng thời cả ảnh RGB lẫn mặt nạ.

  * **Chuyển đổi đa giác YOLO-seg:** Trích xuất đường viền ngoài lớn nhất (`cv2.findContours`), rút gọn số đỉnh đa giác (`cv2.approxPolyDP` với $\epsilon = 0.005 \times \text{chu vi}$) và chuẩn hóa toàn bộ tọa độ $(x, y)$ về khoảng $[0, 1]$ theo kích thước ảnh đã cắt.

### 2.3. Kiểm tra & Đối soát chất lượng (`scripts/kiem_tra_du_lieu.py`)

* Viết script tự động quét toàn bộ thư mục `data/processed/` để đối chiếu tỷ lệ 1:1 giữa số lượng ảnh và file nhãn `.txt`, đếm tổng số bounding box và kiểm tra giao tập hợp (set intersection) giữa `train`, `val`, `test`.

## 3. Khó khăn gặp phải & Cách giải quyết

| Vấn đề / Khó khăn | Nguyên nhân | Giải pháp đã áp dụng | 
| ----- | ----- | ----- | 
| **1. Nguy cơ rò rỉ dữ liệu (Data Leakage) ở tập Segmentation** | Tập `RGB_MASK_3394` chứa nhiều ảnh chụp liên tiếp của cùng một con lợn. Nếu chia ngẫu nhiên theo ảnh, mô hình sẽ học thuộc đặc điểm từng con thay vì học đặc trưng tổng quát. | Gom nhóm theo **thư mục mã cá thể (Pig-ID)** trước khi chia. Đảm bảo 40 con ở `train` và 11 con ở `val` tách biệt hoàn toàn. | 
| **2. Nhiễu từ các con lợn ở rìa khung hình** | Trong ảnh gốc của `RGB_MASK_3394`, đôi khi có các con lợn khác lọt vào rìa ảnh nhưng không được vẽ mặt nạ. Nếu train trực tiếp toàn ảnh, mô hình sẽ bị phạt nhầm (False Negative). | Thực hiện **cắt khung (crop)** cô lập con lợn trung tâm dựa trên mặt nạ, đồng thời **nới rộng thêm 12%** để giữ ngữ cảnh nền tự nhiên giống lúc `pig_det` cắt khung thực tế. | 
| **3. Lỗi thiếu tệp nhãn ở ảnh nền (Background images)** | Một số ảnh trong chuồng trống không có lợn nên không có file `.txt` đi kèm, dễ gây lỗi dừng đột ngột khi huấn luyện YOLO. | Lập trình tự động kiểm tra: nếu ảnh không có file nhãn nguồn thì dùng `lbl_dst.touch()` để **khởi tạo tệp `.txt` rỗng** tương ứng. | 
| **4. Sự phụ thuộc dữ liệu của bài toán Cân nặng (`RGB_9579`)** | Tập `RGB_9579` (9.578 ảnh) không có sẵn mặt nạ vẽ tay nên chưa thể trích xuất đặc trưng hình học ngay ở bước tiền xử lý thô. | Tách biệt rõ phạm vi: hoàn thiện sạch dữ liệu để team train xong `pig_seg.pt` trước, sau đó mới dùng `pig_seg.pt` chạy suy luận (inference) qua `RGB_9579` để xuất `dac_trung.csv`. | 

## 4. Kết quả đạt được (Output & Validation)

Toàn bộ dữ liệu sạch đã được xuất ra thư mục `data/processed/` với cấu trúc như sau:

```
data/processed/
├── pig_det/
│   ├── images/ {train (2431), val (250), test (250)}
│   └── labels/ {train (2431), val (250), test (250)}
└── pig_seg/
    ├── images/ {train (2769), val (625)}
    └── labels/ {train (2769), val (625)}

```

### Kết quả kiểm tra từ `scripts/kiem_tra_du_lieu.py`:

* **Bộ dữ liệu `pig_det`:**

  * **TRAIN:** 2.431 ảnh | 2.431 file nhãn | 33.291 hộp ranh giới (\~13,7 con/ảnh).

  * **VAL:** 250 ảnh | 250 file nhãn | 3.450 hộp ranh giới (\~13,8 con/ảnh).

  * **TEST:** 250 ảnh | 250 file nhãn | 5.436 hộp ranh giới (\~21,7 con/ảnh).

  * **Độ sạch:** Trùng lặp `Train - Val`: **0 ảnh** | Trùng lặp `Train - Test`: **0 ảnh**.

* **Bộ dữ liệu `pig_seg`:**

  * **TRAIN:** 2.769 ảnh | 2.769 file nhãn đa giác YOLO-seg (từ 40 con lợn).

  * **VAL:** 625 ảnh | 625 file nhãn đa giác YOLO-seg (từ 11 con lợn).

## 