# Review Tiến Độ & Chi Tiết Triển Khai: Hệ Thống Giám Sát Lợn Vượt Chuồng


## 1. Mục tiêu công việc 

Xây dựng hệ thống thị giác máy tính chạy theo thời gian thực (real-time) từ camera chuồng nuôi nhằm giải quyết 3 nhiệm vụ chính:
1. **Nhận diện, tính tâm và theo dõi từng cá thể lợn:** Phát hiện khung bao từng con lợn, tính tọa độ tâm từ khung bao và gán mã định danh (`ID`) ổn định qua các khung hình để theo dõi di chuyển, tránh đếm trùng.
2. **Thiết lập ranh giới vùng chuồng trực quan:** Cho phép người dùng tự vẽ hoặc tinh chỉnh vùng chuồng dạng đa giác (polygon) trực tiếp trên giao diện web sao cho khớp với góc nghiêng của camera thực tế.
3. **Phát hiện và cảnh báo lợn vượt chuồng:** Dùng tọa độ tâm của khung bao lợn đối chiếu với vùng chuồng đã vẽ để phân loại trạng thái (`Trong` / `Ra ngoài`) và cảnh báo ngay khi có lợn sổng chuồng.


## 2. Chi tiết cách triển khai 

### A. Backend API nhận diện, tính tâm & theo dõi lợn (`backend.py`)
- **Công nghệ : Python, FastAPI, Uvicorn, thư viện Ultralytics YOLOv11, thuật toán theo dõi ByteTrack.
- **Cách thực hiện:**
  - Khởi tạo server **FastAPI** (`backend.py`), cấu hình CORS và viết endpoint `POST /detect` để tiếp nhận từng khung hình (frame) gửi lên từ giao diện web.
  - Nạp mô hình **YOLOv11** với bộ trọng số đã huấn luyện riêng cho dữ liệu lợn (`pig_set.pt`) và cấu hình chạy suy luận trên GPU (CUDA) để đảm bảo tốc độ thời gian thực.
  - Tích hợp thuật toán **ByteTrack** (`model.track(..., persist=True, tracker="bytetrack.yaml")`) để gán và giữ mã `ID` liên tục cho từng con lợn xuyên suốt quá trình di chuyển.
  - Từ tọa độ khung bao (`bounding box`) nhận diện được, tính toán tọa độ **tâm của từng con lợn `(cx, cy)`** và đóng gói cùng tọa độ khung bao, `track_id`, độ tin cậy thành dữ liệu JSON trả về cho frontend.

### B. Giao diện giám sát & Vẽ vùng chuồng (`giam_sat_lon.html`)
- **Công nghệ sử dụng:** HTML5 Canvas, JavaScript thuần.
- **Cách thực hiện:**
  - Xây dựng giao diện web sử dụng thẻ `<video>` để đọc luồng camera/video và lớp `<canvas>` phủ phía trên để vẽ trực quan theo thời gian thực.
  - **Hiển thị khung bao & điểm tâm:** Vẽ **khung bao (bounding box)**, **điểm tâm**, mã `ID` cùng nhãn trạng thái (`Trong` / `Ra ngoài`) lên từng con lợn trên Canvas. Bổ sung bước làm mượt tọa độ qua các frame và căn chỉnh lại vị trí hiển thị chữ để tránh đè nhãn khi đàn lợn nằm sát nhau.
  - **Vẽ vùng chuồng đa giác (Polygon ROI):** Lập trình sự kiện chuột trên Canvas cho phép click chấm từng đỉnh, kéo thả chỉnh góc nghiêng cho khớp phối cảnh camera, vẽ viền nét đứt ranh giới và thêm nút tạo nhanh **vùng chuồng**.
  - **Lưu trữ tự động vùng chuồng:** Dùng `localStorage` của trình duyệt để tự động lưu tọa độ các đỉnh đa giác mỗi khi vẽ hoặc kéo chỉnh xong, giúp giữ nguyên vùng chuồng khi tải lại trang hoặc tắt/mở lại ứng dụng.

### C. Cài đặt thuật toán kiểm tra lợn vượt rào (Point-in-Polygon)
- **Cách thực hiện:**
  - Viết hàm kiểm tra hình học theo thuật toán **Ray-Casting** (bắn tia đếm số giao điểm với các cạnh đa giác) bằng JavaScript ngay trên frontend.
  - Chỉ sử dụng tọa độ **điểm tâm `(cx, cy)`** của khung bao (không dùng cạnh hay diện tích khung bao) để truyền vào hàm Ray-Casting kiểm tra điểm tâm nằm bên trong hay bên ngoài đa giác vùng chuồng.
  - Dựa vào kết quả trả về để gán nhãn trạng thái **`Trong`** (tâm nằm trong đa giác – màu xanh) hoặc **`Ra ngoài`** (tâm vượt qua ranh giới đa giác – màu đỏ cảnh báo) cho từng cá thể lợn.

---

## 3. Khó khăn gặp phải & Cách giải quyết

| Khó khăn gặp phải | Nguyên nhân | Cách giải quyết |
| :--- | :--- | :--- |
| **1. Tốc độ suy luận quá chậm (trễ vài giây/frame)** | Môi trường Python ban đầu cài PyTorch bản CPU, không tận dụng được GPU rời nên xử lý `/detect` bị nghẽn cổ chai. | Cài đặt lại đúng bộ `torch` và `torchvision` hỗ trợ **CUDA (`cu126`)** cho GPU (NVIDIA RTX 3050 6GB), đẩy mô hình lên GPU để đạt tốc độ thời gian thực. |
| **2. Bắt sai trạng thái khi lợn đứng sát vạch chuồng** | Nếu dùng khung bao để xét chạm vạch thì khi lợn đứng sát bên trong chuồng, phần mép khung bao vẫn ló ra ngoài vạch gây báo nhầm; ngoài ra trạng thái chạm vạch trung gian dễ gây nhiễu. | Vẫn vẽ khung bao để dễ quan sát, nhưng **không dùng khung bao để xét vượt rào** mà chốt phương án lấy **điểm tâm `(cx, cy)`** của khung bao làm chuẩn, dùng thuật toán **Ray-Casting** xét tâm nằm trong hay ngoài đa giác. |
| **3. Khung bao bị rung nhẹ và nhãn chữ đè lên nhau** | Tọa độ dự đoán dao động nhẹ giữa các frame và vị trí vẽ nhãn cố định dễ chồng chéo khi đàn lợn đứng/nằm sát nhau. | Tinh chỉnh tham số bộ theo dõi (Tracker), làm mượt tọa độ khung bao và tâm qua các frame, đồng thời căn chỉnh lại bố cục nhãn `ID + trạng thái`. |
| **4. Mất vùng chuồng khi mở lại app & khó căn góc camera** | Chưa lưu tọa độ đa giác vào bộ nhớ trình duyệt và thao tác chấm tay từ đầu khó căn chuẩn góc nghiêng chuồng. | Bổ sung cơ chế tự động lưu/khôi phục vùng chuồng qua `localStorage` và thêm nút tạo khung đa giác mẫu để chỉ cần kéo chỉnh các đỉnh. |

---

## 4. Kết quả đạt được hiện tại

- Hệ thống chạy ổn định theo thời gian thực (**real-time**) trên GPU với độ trễ thấp, không còn tình trạng giật lag khung hình.
- Giao diện `giam_sat_lon.html` hiển thị đầy đủ khung bao, điểm tâm, mã `ID` rõ ràng; cho phép vẽ, chỉnh góc nghiêng và tự động lưu vùng chuồng đa giác ổn định.
- Tính tâm, giữ `ID` từng cá thể lợn liên tục và phân biệt chính xác trạng thái `Trong` / `Ra ngoài` dựa trên tọa độ tâm để cảnh báo kịp thời khi lợn vượt chuồng.

---
