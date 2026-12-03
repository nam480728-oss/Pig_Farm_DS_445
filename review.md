# REVIEW – Phần việc cá nhân TV4 | Pig Farm DS 445

**Thành viên:** Lưu Hoàng Bảo Nguyên (TV4)  
**Đề tài:** Hệ thống giám sát trang trại lợn và ước tính cân nặng không tiếp xúc bằng camera  
**Môn học:** Đồ án chuyên ngành Khoa học dữ liệu – DS 445 I  
**Mốc chốt nội dung:** 03/12/2026 (trọng số chốt 01/12/2026; V3.1 push commit `12abc18`)  
**Phiên bản sử dụng:** Pig Monitor V3.1, YOLO11m V3 – `pig_set_demo.pt` + YOLO11n COCO pretrained (người), không Tracking ID

> Tài liệu này để các thành viên đọc, kiểm tra và góp ý trước khi bảo vệ. Kết quả detector V3, kiểm thử V2/V3/V3.1 và benchmark bài báo được trình bày riêng. V3.1 là luồng demo chính; V2/V3.0 giữ làm lịch sử. Không sử dụng số liệu giả lập để khẳng định độ chính xác thực địa.

## 1. Phạm vi trách nhiệm

Theo tài liệu phân công ban đầu, tôi phụ trách huấn luyện mô hình phát hiện lợn, phát hiện và đếm lợn theo đợt, xác định lợn sổng chuồng bằng bounding box/vùng đa giác, đánh giá các chỉ số và bàn giao kết quả cho nhóm tích hợp. Phần viết báo cáo cuối kỳ được phân công gồm mục 2.3, 2.4, 2.5, 2.6 và 3.3.1.

| Công việc | Trạng thái tại mốc chốt | Minh chứng/ghi chú |
|---|---|---|
| Chuẩn bị môi trường và kiểm tra dữ liệu YOLO | Có quy trình và đã chạy train | PigDetect; Mac M5, MPS |
| Huấn luyện detector | Đã thực hiện | Bản YOLO11l cũ và các thử nghiệm YOLO11m V3 |
| Đánh giá detector | Đã có kết quả val/test V3 | Log ngày 01/12 đã đưa lên `reports/training_evidence/`; SHA-256 khớp Git LFS |
| Logic đếm theo đợt | Có mã nguồn và unit test | V3.1 `demo_v31/logic.py`; V2 `src/counting.py`; chưa có tỷ lệ đúng theo đợt trên video thực tế đủ căn cứ |
| Logic sổng chuồng | Có mã nguồn và unit test | V3.1 cảnh báo theo vùng `demo_v31/logic.py`; V2 theo ID là lịch sử; cần xác nhận video |
| Chuẩn hóa dữ liệu bàn giao | Có giao diện module và schema | Schema V2 lịch sử; V3.1 xuất JSONL/CSV, cần adapter |
| Nghiên cứu bổ sung hard negatives (V4) | Đã chuẩn bị dữ liệu, dừng trước train | Không thay thế detector V3 |
| Tích hợp pipeline/webapp | Có hợp đồng tích hợp; phụ thuộc nhánh chung | Chưa xác nhận nghiệm thu toàn hệ thống từ nhánh V3 trong tài liệu hiện có |
| Báo cáo và review | Hoàn thành nội dung cá nhân | `PHAN_CONG_REPORT.docx`, `review.md` |

## 2. Quá trình thực hiện

### 2.1. Giai đoạn V1 – xây dựng nền tảng

Tìm hiểu bài toán object detection, định dạng bbox, confidence, IoU, NMS; xây dựng hướng xử lý từ video qua detector đến logic đếm và kiểm tra vùng. Tách nhiệm vụ học máy (dự đoán bbox) khỏi nghiệp vụ (kết luận thiếu lợn hoặc sổng chuồng). Mục đích là có thể kiểm thử logic ngay cả khi chưa có mô hình đã train.

### 2.2. Giai đoạn V2 – hoàn thiện module và quy trình huấn luyện

Gói `BaoNguyen.zip` chứa bộ triển khai 2.0 của tuần 1–2, có cấu hình vùng, schema sự kiện, mã nguồn, script train/evaluate và bộ kiểm thử. Các fixture dùng bbox và CSV giả lập, không phải output thực từ YOLO. Gói `train_pigdet.zip` lưu bản huấn luyện YOLO11l cũ, có checkpoint và log 100 epoch. Các số liệu của bản cũ chỉ có ý nghĩa lịch sử, không sử dụng thay số liệu V3.

### 2.3. Giai đoạn V3 – YOLO11m và đánh giá

Chuyển sang YOLO11m nhằm cân bằng chi phí tài nguyên và khả năng phát hiện. Thiết bị thực hiện là Mac Apple M5 RAM 24 GB, sử dụng MPS qua PyTorch và Ultralytics 8.4.48. Giữ nguyên phân chia PigDetect và huấn luyện detector một lớp `pig`. Thử nghiệm các cấu hình learning rate cố định thay vì suy luận rằng một cấu hình tự động luôn tối ưu. Có các run V3 trung gian; chỉ dùng bảng kết quả tại mốc 01/12 cho checkpoint chốt, không trộn chỉ số của các run.

Đã chọn tiếp tục dùng `pig_set_demo.pt` (V3). Trong báo cáo chung, tên detector là `pig_set.pt`; cần so hash checkpoint và thống nhất tên khi tích hợp, không chỉ đổi tên rồi mặc định hai trọng số giống nhau.

### 2.4. Giai đoạn nghiên cứu V4 – cải thiện dữ liệu

Nghiên cứu hard negative mining nhằm tăng độ đa dạng nền và giảm nguy cơ false positive trong điều kiện ngoài phân phối huấn luyện. Quy trình kiểm duyệt ghi nhận:

| Phân loại ứng viên | Số ảnh |
|---|---:|
| Đã duyệt (approved) | 21 |
| Loại (rejected) | 22 |
| Chưa chắc chắn (uncertain) | 31 |
| Tổng | 74 |

Nếu chỉ bổ sung 21 ảnh âm đã duyệt vào train, tổng số ảnh là 2.952 (train 2.452, val 250, test 250). Ảnh âm phải được xác nhận không có lợn; nhãn YOLO tương ứng là file `.txt` rỗng. Ảnh có lợn nhưng thiếu nhãn không được dùng như ảnh âm. Tránh đưa ảnh có liên hệ với test/val vào train.

Đã quyết định dừng trước khi train V4, giữ V3 để bảo vệ. Chưa có AP/MAE cho V4; không khẳng định V4 cải thiện kết quả. Hoạt động này là nghiên cứu phòng ngừa/cải tiến dữ liệu, không phải bằng chứng detector cá nhân từng nhận diện nhầm cột chuồng thành lợn.

### 2.5. V3.1 — thực hiện góp ý giảng viên (03/12)

Giảng viên định hướng vẽ bound cho chuồng, bỏ Tracking ID, mở phạm vi camera, phát hiện lợn và người. Tôi giữ model lợn V3, tích hợp model người YOLO11n COCO pretrained; thay logic tracking bằng detection + polygon + thời gian. Bổ sung dashboard upload, điều chỉnh inference, bộ lọc bbox tùy chọn và compare CLI. Đã chạy trên Mac M5, push commit `12abc18` lên `BaoNguyen_v2`. Không train thêm, không thay checkpoint. Tính năng cảnh báo ngoài vùng không xác định cá thể sổng.

## 3. Dữ liệu và phương pháp huấn luyện

### 3.1. PigDetect

| Tập dữ liệu | Số ảnh | Vai trò |
|---|---:|---|
| Train | 2.431 | Cập nhật trọng số |
| Validation | 250 | Theo dõi, lựa chọn cấu hình |
| Test | 250 | Đánh giá sau khi chốt cấu hình |
| Tổng | 2.931 | 42.177 bbox theo tài liệu bộ dữ liệu |

TV1 phụ trách nguồn dữ liệu và chuyển nhãn; phần của tôi sử dụng, kiểm tra cấu trúc YOLO, lớp 0, cặp ảnh/nhãn và phân chia dữ liệu. Không nhận công việc chuẩn bị toàn bộ dataset của thành viên khác là đóng góp riêng.

Ví dụ cấu trúc:

```text
data/
  images/{train,val,test}/
  labels/{train,val,test}/
  data.yaml
```

Mỗi dòng nhãn `0 cx cy w h` là class 0 và bốn tọa độ chuẩn hóa trong khoảng 0–1. `cx, cy` là tâm hộp; `w, h` là chiều rộng/cao. Kiểm tra file thiếu, nhãn sai, box ngoài biên, ảnh trùng; audit trùng nội dung không chứng minh đã loại mọi rò rỉ giữa các video/chuồng.

### 3.2. Transfer learning và cấu hình

Dùng mô hình YOLO pretrained để tái sử dụng đặc trưng thị giác; fine-tune trên PigDetect vì COCO không có lớp `pig` riêng. Trong train, forward tạo dự đoán; loss đo sai số; backward tính gradient và optimizer cập nhật trọng số. Validation không cập nhật trọng số. Epoch là một lượt qua tập train; batch là số ảnh xử lý mỗi bước. LR quá lớn có thể làm dao động; LR quá nhỏ có thể hội tụ chậm.

| Thông số | Giá trị/ghi chú |
|---|---|
| Detector chốt | YOLO11m V3 |
| Class | `pig`, id=0 |
| Input đánh giá / baseline | imgsz 640; không suy ra kích thước train cuối |
| Thiết bị | Mac Apple M5, RAM 24 GB, `mps` |
| Ultralytics | 8.4.48 |
| LR | Thử nghiệm fixed LR; cần đối chiếu `args.yaml` của checkpoint cuối để ghi đúng số |
| Epoch/batch/optimizer | Không suy diễn từ YOLO11l hoặc từ run V3 trung gian; kiểm tra log checkpoint cuối |
| Trọng số | `pig_set_demo.pt` |

MPS là backend Metal của PyTorch trên Apple Silicon, khác CUDA dùng cho NVIDIA. Khi gặp thiếu bộ nhớ có thể giảm batch hoặc kích thước ảnh; nếu đổi thiết lập phải ghi lại để thí nghiệm tái lập được. Không giả định thông số MPS và CUDA tương đương về tốc độ.

## 4. Kiến trúc YOLO11 cần nắm

```mermaid
flowchart LR
    A[Toàn khung hình video] --> B[YOLO11m - pig]
    A --> C[YOLO11n COCO - person]
    B --> D[Confidence / NMS / lọc tùy chọn]
    D --> E[Polygon ROI + thời gian]
    D --> F[Bbox gốc và crop mở rộng 12%]
    E --> G[Đếm / cảnh báo ngoài vùng]
    C --> H[Đếm người trong camera]
    G --> I[Dashboard / log]
    H --> I
```

- **Backbone:** Conv, C3k2, SPPF, C2PSA trích xuất đặc trưng; Conv stride 2 giảm kích thước không gian, tăng vùng cảm nhận.
- **Neck:** FPN/PAN kết hợp feature maps sâu và nông; Upsample, Concat, C3k2 tạo thông tin đa tỉ lệ.
- **Head:** anchor-free, decoupled (nhánh lớp và nhánh hồi quy bbox); DFL hỗ trợ biểu diễn phân phối khoảng cách cạnh hộp.
- **P3/P4/P5:** với ảnh vuông 640 × 640, ba lưới 80 × 80, 40 × 40, 20 × 20 tạo 8.400 vị trí ứng viên, không phải 8.400 đối tượng thực.
- **NMS:** chọn hộp có confidence cao và loại hộp trùng vượt ngưỡng IoU; không ghép hình học hai hộp thành một.
- **Detect / Segment / Classify:** detect xuất bbox; segment xuất mặt nạ; classify xuất xác suất lớp của crop. Chúng dùng checkpoint riêng.
- **BoT-SORT (lịch sử V2/V3.0, không dùng V3.1):** liên kết detections qua các frame bằng thông tin chuyển động/ghép nối, tạo ID ngắn hạn. Không chứng minh nhận diện cá thể qua ngày.

## 5. Kết quả đánh giá detector V3 (01/12/2026)

| Chỉ số | Validation | Test |
|---|---:|---:|
| Số ảnh | 250 | 250 |
| Precision | 97,25% | 96,33% |
| Recall | 95,88% | 93,73% |
| mAP@50 | 98,83% | 98,10% |
| mAP@50–95 | 85,18% | 76,16% |

Số liệu theo summary.json ngày 01/12, checkpoint SHA-256 khớp Git LFS pointer. Precision/Recall lấy từ đường cong; xem bảng vận hành dưới đây.

### 5.1. Ý nghĩa kết quả

- Precision = TP/(TP+FP): tỷ lệ dự đoán được ghép đúng trên tổng dự đoán theo quy trình đánh giá.
- Recall = TP/(TP+FN): tỷ lệ đối tượng thật được phát hiện.
- F1 = 2PR/(P+R): cân bằng precision và recall.
- IoU = diện tích giao / diện tích hợp giữa hai hộp.
- AP là diện tích dưới đường P–R theo quy trình nội suy. mAP@50 dùng IoU 0,50; mAP@50–95 trung bình 10 ngưỡng 0,50 đến 0,95.
- Với một lớp, mAP theo lớp là AP của `pig`; vẫn phải phân biệt các ngưỡng IoU.

mAP@50 test cao nhưng mAP@50–95 giảm khoảng 9,02 điểm phần trăm so với val, cho thấy test khó hơn ở tiêu chí định vị chặt. Không đủ bằng chứng để xác định chính xác nguyên nhân nếu chưa phân tích từng ảnh. Nếu mục tiêu AP ≥ 80 của phân công là AP50–95, V3 chưa đạt trên test (thiếu 3,84 điểm phần trăm). Không dùng AP50 để thay thế mục tiêu AP50–95.

### 5.2. Cấu hình đếm và ngưỡng

- Dàn ý nhóm: `imgsz=640`, `conf=0.30`, `iou=0.60`.
- Thử nghiệm baseline đếm trên validation: `640/0.35/0.60`; P 96,32%, R 95,97%, MAE đếm 0,548 theo kết quả đã ghi nhận. Đây là cấu hình đếm, không phải toàn bộ cấu hình val AP.
- MAE đếm trên ảnh = trung bình |số hộp hợp lệ − số con theo nhãn|. Không đồng nghĩa MAE cân nặng (kg) và không đồng nghĩa tỷ lệ đợt đếm đúng.
- Nâng conf thường giảm hộp dư nhưng có thể bỏ sót. Tăng ngưỡng IoU của NMS có thể giữ nhiều hộp chồng lấp hơn, giúp trường hợp lợn chen chúc nhưng cũng có thể giữ hộp trùng. Không chọn ngưỡng từ test.

Không ghép các số TP/FP/FN của một ngưỡng cố định với P/R lấy từ ngưỡng tối ưu khác. Muốn đối chiếu confusion matrix, phải lấy cùng checkpoint, cùng ngưỡng và cùng quy tắc ghép.

| Chỉ số vận hành trên Test | Conf 0,15 | Conf 0,35 |
|---|---:|---:|
| Precision | 89,71% | 95,31% |
| Recall | 96,60% | 94,68% |
| F1 | 93,03% | 95,00% |
| FP / FN | 602 / 185 | 253 / 289 |
| MAE (con/ảnh) | 1,924 | 0,968 |

Các kết quả ngày 01/12/2026 dùng cùng checkpoint V3, imgsz 640, NMS IoU 0,60 cho cấu hình vận hành. MAE giảm 49,7% ở ngưỡng 0,35. Precision/Recall đường cong khác chỉ số tại ngưỡng vận hành. Đây là số liệu PigDetect, không phải đánh giá V3.1 trên video thực tế; mAP50–95 test chưa đạt 80% nếu mục tiêu là chỉ số đó.

## 6. Module đếm lợn theo đợt

### 6.1. Bài toán và giải pháp

Một frame có thể bị thiếu con do che khuất. Giải pháp của module TV4 là tổng hợp theo thời gian, đếm bbox thuộc vùng ô theo tâm bbox. Với một mẫu mỗi giây, xét các cửa sổ 5 mẫu liên tục và chọn giá trị lớn nhất trong các giá trị nhỏ nhất của từng cửa sổ:

```text
stable_count = max(min(window_5s) for each valid contiguous window)
```

Ví dụ: `[4,5,5,5,5,5,4]` cho kết quả ổn định 5. Nếu chỉ có một frame nhảy lên 6, không kết luận đàn có 6 con từ frame đó. Dùng mức cao ổn định để giảm tác động của bỏ sót tạm thời; false positive kéo dài vẫn có thể làm đếm dư.

### 6.2. Luồng xử lý

1. Nhận frame, bbox, confidence, mã ô và polygon cùng hệ tọa độ.
2. Lọc detection phù hợp; đếm hộp có tâm nằm trong polygon (biên được tính trong ô).
3. Lấy số thấp nhất trong mỗi bucket giây; cửa sổ 5 giây phải có đủ 5 bucket liên tiếp.
4. Đủ thời gian và coverage, kết luận mức ổn định cao nhất.
5. Nếu thiếu so với số đăng ký: chạy đếm lại, thiếu tiếp mới tạo `dem_thieu`. Nếu bằng: `dem_du`. Nếu dư: `overcount_review`, cần kiểm tra.
6. Thiếu dữ liệu, không đủ cửa sổ hoặc video quá ngắn: `insufficient_data`/incomplete; không báo đủ giả tạo.

Trong V3.1, thời lượng đợt mặc định 900 giây, recount 120 giây, cửa sổ 5 mẫu, coverage tối thiểu 80%. Demo có chế độ 15/10 và 8/5 giây. Lịch sản xuất thuộc pipeline chung.

## 7. Giám sát lợn ngoài vùng và người — V3.1

- **Đếm:** tâm bbox gốc nằm trong polygon được tính trong chuồng, kể cả tâm nằm trên biên. Hộp chạm biên là thống kê chẩn đoán riêng, có thể đồng thời được tính trong chuồng; không cộng ba cột như các nhóm loại trừ nhau. Mỗi giây lấy số nhỏ nhất quan sát được, sau đó chọn giá trị lớn nhất trong các cửa sổ 5 giây liên tục. Độ phủ tối thiểu 80%; nếu thiếu thì đếm lại. Chế độ chuẩn 900/120 giây; demo 15/10 hoặc 8/5 giây. Video ngắn hơn đợt đếm không có kết luận kiểm kê.
- **Ngoài vùng:** bbox gốc hoàn toàn không giao/chạm polygon. Cảnh báo `pig_outside_roi` khi tình trạng có ít nhất một bbox lợn ngoài ROI liên tục ≥ 5 giây video; gap > 1 giây hoặc không còn hộp ngoài sẽ reset xác nhận. Nhắc lại sau 300 giây nếu tình trạng tiếp diễn. Không dùng tracking ID, không suy ra cá thể đã thoát hay đã quay về.
- **Người:** YOLO11n pretrained COCO, class 0 `person`, chạy trên toàn ảnh, không nhận dạng danh tính. Model lợn riêng có class 0 `pig`; không trộn ID lớp giữa hai model. Chưa đánh giá người bằng dữ liệu gán nhãn.
- **BBox bàn giao:** theo thiết kế nhóm, downstream dùng ảnh rộng 960 px và crop mở rộng 12% mỗi chiều (6% mỗi phía, giới hạn tại biên ảnh). Ví dụ 200 × 100 → 224 × 112 px nếu không bị cắt. Demo xuất `bbox_raw` và `bbox_expanded` theo pixel ảnh gốc; module downstream cần đổi hệ tọa độ khi resize. `imgsz=960` của YOLO không phải yêu cầu resize chiều rộng 960 của downstream. Dùng bbox gốc để đếm/cảnh báo. Lọc diện tích theo % ảnh gốc và lọc hộp lồng là tùy chọn, mặc định không lọc thêm.

## 8. Bàn giao và tích hợp

**V3.1 hiện tại:** `demo_v31/app.py` gọi hai model, `logic.py` xử lý count/hold; `detections.jsonl` chứa frame, timestamp_s, pigs, persons, filtered. Mỗi pig có bbox_raw, bbox_expanded, confidence, region; person có bbox_raw, confidence. `events.jsonl` chứa loai, timestamp_s, frame, snapshot và dữ liệu sự kiện. Không có track_id. Cần adapter cho schema nhóm; không coi schema V2 dưới đây là output V3.1.

### 8.1. Hợp đồng đầu vào của module V2

```json
{
  "t": 6.0,
  "wall_time": "2026-12-02T08:00:06+07:00",
  "pen": "A",
  "size": [640, 360],
  "image": "frame_006.png",
  "detections": [
    {"bbox": [50, 80, 150, 180], "confidence": 0.92, "class_id": 0, "track_id": 12}
  ]
}
```

Đây là ví dụ minh họa hợp đồng, không phải một khung hình thực nghiệm. `t` là giây video, `wall_time` có offset; bbox là `[x1,y1,x2,y2]` pixel, không phải tọa độ normalized. `size=[W,H]` phải khớp polygon. `Engine.process(frame)` trả danh sách sự kiện và gói V2 lưu JSONL.

### 8.2. Hợp đồng sự kiện

| Trường | Ý nghĩa |
|---|---|
| `loai` | `dem_du`, `dem_thieu`, `lac_chuong`... |
| `o` | Mã ô chuồng |
| `thoi_gian` | Thời điểm sự kiện |
| `muc` | Thông tin/cảnh báo/khẩn cấp theo schema |
| `anh` | Đường dẫn ảnh bằng chứng |
| `du_lieu` | Dữ liệu chi tiết tùy loại sự kiện |

Theo phân công lịch sử, TV2 phụ trách pipeline/tracking/lịch/ownership và mô hình cân nặng; TV3 phụ trách cơ sở dữ liệu, giao diện và thông báo. Module TV4 không sở hữu webapp, không tự kết nối database. Cần thống nhất chống trùng khi ghi sự kiện vào DB; JSONL append-only có thể trùng nếu chạy lại vào cùng output.

### 8.3. Sơ đồ các file đã kiểm tra trong gói V2

| Đường dẫn | Chức năng |
|---|---|
| `config/data.yaml` | Cấu hình dữ liệu |
| `config/train.yaml` | Cấu hình train bản cũ |
| `config/pen.json` | Polygon, thời lượng, ngưỡng nghiệp vụ |
| `src/contracts.py` | Kiểm tra dữ liệu vào/ra |
| `src/counting.py` | Đếm theo cửa sổ ổn định, recount |
| `src/geometry.py` | Kiểm tra quan hệ bbox/polygon |
| `src/escape.py` | Hold, tracking, cooldown |
| `src/engine.py` | Điều phối và xuất sự kiện |
| `src/metrics.py` | Chỉ số nghiệp vụ |
| `scripts/data_tools.py` | Audit/visualize dữ liệu |
| `scripts/train.py`, `scripts/evaluate.py` | Train và đánh giá |
| `scripts/analyze.py`, `scripts/package_model.py` | Phân tích log và đóng gói model |
| `scripts/video.py`, `scripts/replay.py` | Xử lý video / replay fixture |
| `tests/test_system.py` | Kiểm thử tự động |
| `docs/INTEGRATION.md`, `schemas/event.schema.json` | Tài liệu và schema bàn giao |

Tên file trên là từ snapshot V2, không khẳng định toàn bộ vẫn y nguyên trong repo V3 cuối.

## 9. Kiểm thử và giới hạn minh chứng

Gói V2 có `reports/TEST_RESULTS.txt`, `reports/RELEASE_VERIFICATION.json`: 45 unit tests PASS; 13 CLI commands không lỗi trong lần kiểm tra bản đóng gói. Ngày lập review, chạy lại `python -m unittest discover -s tests -v` trên snapshot `BaoNguyen.zip` đã giải nén: **45/45 PASS**. Các test là kiểm thử logic/fixture, không chứng minh model AI đạt 100%.

V3 có 24/24 test theo log `reports/unit_tests.txt`. V3.1 có 7/7 test theo `demo_v31/TEST_RESULTS.txt` (upload, hash sai, ROI, pipeline giả lập, lọc bbox, hold và count). Không cộng ba bộ test thành một số nghiệm thu.

### Kiểm thử video ngoài tập PigDetect — 03/12/2026

- Video chuồng gần: tại 37,3 s, demo V3 hiển thị 13 hộp, 10 tâm trong vùng, số đăng ký 5. Có hộp trùng trên cùng con và ROI cắt qua lợn. Không tính tỷ lệ chính xác từ một ảnh.
- Video góc xa (694 frame, khoảng 12,55 s): kiểm tra 12 cấu hình confidence/NMS, 5 frame, không tracking. Tại 12,44 s, NMS 0,60 và confidence 0,35 / 0,50 / 0,65 / 0,80 cho 11 / 10 / 7 / 4 bbox. Ngưỡng cao bỏ sót rõ lợn ở xa; tham chiếu 5 con của video trước không phải ground truth và không dùng để xếp hạng.
- Video khác dài khoảng 25 s: khảo sát 8 cấu hình trên 5 frame, không tracking, NMS 0,60. Kết quả dưới đây chỉ là số bbox trung bình; chưa có nhãn thủ công.

| Image size / tiền xử lý | Conf 0,15 | Conf 0,35 |
|---|---:|---:|
| 640, ảnh gốc | 21,4 | 12,0 |
| 960, ảnh gốc | 27,0 | 17,2 |
| 1280, ảnh gốc | 35,6 | 21,2 |
| 960, CLAHE | 29,4 | 19,6 |

![Khảo sát độ phân giải và CLAHE](report_charts/05_video_resolution.png)

Cùng frame 12,43 s: 640/conf 0,35 cho 10 hộp, 960/conf 0,35 cho 17 hộp; ảnh 960 có hộp trùng ở lợn phía dưới bên phải. Các ảnh 1280 và CLAHE được gửi ở thời điểm khác, không dùng để đối chiếu trực tiếp cùng frame; có dấu hiệu hộp nền ở máng ăn/cửa sổ. Tăng số hộp không đồng nghĩa tăng recall. Không xác nhận lỗi nhận diện cột là lỗi của bản cá nhân.

![Cùng khung hình, 640](report_charts/06_baseline_640.jpg)

![Cùng khung hình, 960](report_charts/07_candidate_960.jpg)

- V3.1 đã chạy thực tế trên Mac M5: ảnh giao diện tại 6,7 s hiển thị 12 bbox lợn, 12 tâm trong ROI, 3 hộp chạm biên, 0 hộp ngoài, 1 người, 0 hộp bị lọc; số đăng ký 25. Số đăng ký không xác nhận số con nhìn thấy, do đó không suy ra recall 48%. Người dùng nhận xét bản cải tiến ổn hơn và quyết định giữ trọng số V3, không fine-tune thêm. Chưa có file `settings.json` của lần chạy được chấp nhận để khẳng định ngưỡng cuối cùng.

![Minh chứng V3.1 nhận diện lợn và người](report_charts/08_demo_v31.jpg)

Kết luận: đã xác nhận chạy inference và hiển thị đồng thời hai lớp bằng hai model trên video. Chưa xác nhận độ chính xác đếm, AP người, tỷ lệ cảnh báo đúng, xuất MP4 thực tế hoặc tích hợp end-to-end với webapp nhóm. Cần camera cố định nhìn rõ chuồng và lối đi; camera không thể đếm chắc chắn con bị che khuất hoàn toàn. ROI gần phủ toàn ảnh không phù hợp để kiểm thử lợn ngoài vùng.

## 10. Khó khăn và cách xử lý

| Khó khăn | Cách xử lý | Kết quả/giới hạn |
|---|---|---|
| Chưa học ML2, cần hiểu YOLO từ cơ bản | Nghiên cứu forward, loss, gradient, IoU, AP, kiến trúc và transfer learning | Có nội dung lý thuyết mục 2.3–2.6 và câu hỏi ôn bên dưới |
| Tài nguyên train trên Mac | Dùng backend MPS, chọn YOLO11m, theo dõi cấu hình/LR | Có kết quả V3; chưa có benchmark đồng nhất so với YOLO11l |
| Lợn chen chúc/che khuất là thách thức bài toán | Dữ liệu đa dạng, chọn ngưỡng val, đếm theo thời gian | V3 test AP50 98,10%; AP50–95 còn 76,16% |
| Một frame không phản ánh số lợn thật | Cửa sổ ổn định và đếm lại | Module V2 có unit test; cần xác nhận trên video thật |
| Lợn sát biên, ID mất/đổi ở bản cũ | V3.1 bỏ ID, kiểm tra bbox gốc và vùng theo thời gian | Không xác định cá thể vừa thoát |
| Nguy cơ false positive khi đổi camera | Nghiên cứu hard negative mining, kiểm duyệt mẫu | V4 mới chuẩn bị dữ liệu, chưa huấn luyện |
| Khác tên checkpoint, khác phiên bản giữa nhóm | Ghi rõ V3 `pig_set_demo.pt` và tên báo cáo `pig_set.pt`, kiểm tra hash khi bàn giao | Chưa xác minh hash V3 với nhánh tích hợp |
| Đồng bộ giữa nhiều module | JSONL/CSV, bbox gốc/mở rộng, timestamp video; schema V2 là lịch sử | Cần adapter và test tích hợp cuối |

## 11. Hướng dẫn chạy V3.1

```bash
cd "$HOME/Documents/ĐACN/Pig_Det_FINAL"
conda activate pig_v3
python demo_v31/app.py
```

Mở http://127.0.0.1:8766. Chọn video (tự upload), vẽ polygon theo chu vi, nhập số đăng ký thực tế, chọn MPS/CPU, chế độ đếm phù hợp chiều dài video, rồi Bắt đầu xử lý. Dùng 640 / 0,35 / 0,60 làm baseline đối chứng; CLAHE và lọc hộp lồng tắt; diện tích 0–100%; người bật, conf 0,35. Có thể thử 960/0,15/0,70 nhưng không tuyên bố tối ưu. Model người có thể cần mạng lần đầu.

```bash
python -m unittest discover -s demo_v31 -p 'test_app.py' -v
python demo_v31/compare.py --video "/duong/dan/video.mov" --samples 5
```

Điền số lợn **nhìn thấy** từng frame trong `truth_template.csv`, chạy lại với `--truth /duong/dan/truth_template.csv` và đúng video. So sánh MAE/RMSE chỉ trên frame có count thủ công; AP/TP/FP/FN cần nhãn bbox. Log `runs/demo_v31_*`: `settings.json`, `frames.csv`, `detections.jsonl`, `events.jsonl`, `summary.json`, ảnh sự kiện và MP4 nếu bật. MP4 không giữ âm thanh, timing có thể lệch với VFR. Không commit video nguồn hoặc toàn bộ runs.

## 12. Câu hỏi ôn bảo vệ và trả lời ngắn

1. **YOLO là gì?** Detector một giai đoạn; một lần forward tạo các ứng viên hộp/lớp, rồi lọc hậu xử lý.
2. **Tại sao phải train lại?** COCO không có lớp pig riêng; fine-tune giúp mô hình học lợn theo dữ liệu chuồng.
3. **YOLO11m và YOLO11l khác gì?** Khác model scaling, số tham số và chi phí. Chọn m cho bản V3 để cân bằng tài nguyên; không khẳng định vượt l trong mọi phép thử.
4. **Backbone, neck, head làm gì?** Trích đặc trưng, kết hợp đa tỉ lệ, dự đoán lớp và hộp.
5. **C3k2 là gì?** Khối xử lý theo nhánh kiểu CSP/C2f, ghép đặc trưng để cân bằng chi phí và năng lực học.
6. **C2PSA là gì?** Khối attention trên một phần feature map, hỗ trợ quan hệ không gian/ngữ cảnh.
7. **Anchor-free nghĩa là gì?** Không dùng bộ anchor box kích thước/tỉ lệ định trước; dùng điểm tham chiếu để hồi quy hộp.
8. **DFL là gì?** Loss hỗ trợ học phân phối khoảng cách cạnh hộp trên các bin; giải mã thành khoảng cách khi dự đoán.
9. **8.400 vị trí có phải 8.400 con?** Không; là số điểm ứng viên ở 3 lưới nếu ảnh vuông 640.
10. **Confidence là gì?** Điểm mô hình cho dự đoán lớp/hộp, không bảo đảm là xác suất đúng đã hiệu chỉnh.
11. **IoU là gì?** Tỷ số diện tích giao và hợp. IoU NMS giữa dự đoán khác IoU để đánh giá với nhãn thật.
12. **NMS làm gì?** Giữ hộp điểm cao, loại hộp trùng quá ngưỡng; có thể loại nhầm khi hai lợn chồng lấp.
13. **Precision và Recall?** Precision đo mức đúng trong dự đoán; Recall đo mức phát hiện đủ đối tượng thật.
14. **mAP50 khác mAP50–95?** AP ở một ngưỡng IoU 0,50 so với trung bình 10 ngưỡng khắt khe hơn.
15. **Kết quả cá nhân?** V3 test: P 96,33%, R 93,73%, mAP50 98,10%, mAP50–95 76,16%.
16. **Đạt mục tiêu AP ≥80 chưa?** Nếu mục tiêu là AP50–95 test thì chưa; thiếu 3,84 điểm phần trăm. Không dùng AP50 để thay thế.
17. **Tại sao test thấp hơn val?** Có thể do phân phối ảnh hoặc điều kiện khó hơn; cần phân tích lỗi cụ thể để kết luận.
18. **Tại sao không dùng một frame để đếm?** Che khuất và hộp dư tạm thời; dùng mức cao ổn định 5 giây và recount.
19. **Bbox ra ngoài có báo ngay không?** Không; kiểm tra toàn bbox ngoài ROI và tình trạng có lợn ngoài vùng duy trì 5 giây; nhắc lại sau 300 giây, không dùng ID.
20. **Vì sao V3.1 bỏ BoT-SORT?** Định hướng giám sát vùng không cần danh tính cá thể; ID cũ dễ đổi khi che khuất. Bỏ tracking không tự sửa lỗi detection.
21. **Detector dự đoán kg được không?** Không. Hộp hỗ trợ crop; tư thế, mặt nạ, đặc trưng hình học và XGBoost mới dự đoán kg.
22. **Vì sao mở rộng bbox 12%?** Theo thiết kế nhóm để crop đủ ngữ cảnh cho bước sau; không dùng bbox mở rộng để kiểm tra biên sổng.
23. **Hard negative mining là gì?** Chọn ảnh nền khó, kiểm duyệt nhãn, thêm vào train để nghiên cứu giảm FP.
24. **V4 đã cải thiện chưa?** Chưa train, không có metric; vẫn dùng V3.
25. **45/45 PASS nghĩa là gì?** Kiểm thử module V2 đạt trên dữ liệu fixture; không phải độ chính xác YOLO hoặc nghiệm thu camera/webapp.
26. **Tại sao XGBoost?** Dữ liệu đặc trưng dạng bảng, quan hệ phi tuyến; mô hình hồi quy cây phù hợp. Đây là phần của TV2.
27. **MPS khác CUDA?** MPS dùng Metal trên Apple Silicon, CUDA dùng GPU NVIDIA. Không dùng `device=0` CUDA trên máy Mac không có NVIDIA.
28. **Có thể chạy nhiều camera không?** Thiết kế có thể mở rộng nhưng cần benchmark toàn pipeline, không suy từ latency một detector.
29. **Có đảm bảo báo đúng lợn sổng ở trại thật?** Chưa có đủ kết quả video thực địa; V3.1 chỉ cảnh báo hiện diện ngoài ROI, không kết luận cá thể sổng; cần test video có nhãn.
30. **Đóng góp chính của TV4?** Detector V3, đánh giá, V3.1 detection lợn/người và ROI, logic đếm/cảnh báo vùng, kiểm thử và bàn giao.

31. **Em có train model người không?** Không; YOLO11n COCO pretrained được tích hợp riêng, chưa đánh giá AP người.
32. **Tăng imgsz có chắc đếm tốt hơn?** Không; có thể tăng cả hộp đúng, hộp trùng và hộp nền. Cần ground truth.
33. **25 đăng ký, 12 bbox có phải recall 48%?** Không; recall cần ghép nhãn từng đối tượng thật.

## 13. Checklist để các thành viên feedback

- [ ] Đối chiếu `pig_set_demo.pt` với `pig_set.pt` bằng SHA256 và xác nhận checkpoint tích hợp.
- [x] Log val/test và checkpoint SHA-256 đã đối chiếu.
- [ ] Lưu đầy đủ cấu hình train cuối nếu có.
- [ ] Chốt conf dùng cho từng chức năng (dàn ý 0,30; baseline đếm 0,35), không thay ngưỡng tùy tiện.
- [ ] Thống nhất polygon, bbox gốc/crop mở rộng và sự kiện vùng không ID với TV2.
- [ ] Xác nhận mapping schema và chống trùng sự kiện với TV3.
- [ ] Chạy test video cố định có nhãn count/bbox và sự kiện ngoài vùng; kiểm thử MP4.
- [ ] Lưu settings.json của cấu hình người dùng chấp nhận; chưa xác nhận thông số cuối.
- [ ] Kiểm tra báo cáo mục 3.11.4 của nhóm dùng đúng số liệu V3 test, không lấy YOLO11l cũ.
- [ ] Chốt tiêu chí AP ≥80 là mAP50 hay mAP50–95; trình bày trung thực phần chưa đạt.

## 14. Tài liệu tham khảo

- Redmon et al. (2016). *You Only Look Once: Unified, Real-Time Object Detection*. https://arxiv.org/abs/1506.02640
- Jocher & Qiu (2024). *Ultralytics YOLO11*. https://docs.ultralytics.com/models/yolo11/
- Ultralytics. *YOLO Performance Metrics*. https://docs.ultralytics.com/guides/yolo-performance-metrics/
- Henrich et al. (2025). *Benchmarking pig detection and tracking under diverse and challenging conditions*, preprint v1, Bảng 5–6. https://arxiv.org/abs/2507.16639
- Aharon et al. (2022). *BoT-SORT: Robust Associations Multi-Pedestrian Tracking*. https://arxiv.org/abs/2206.14651
- Chen & Guestrin (2016). *XGBoost: A Scalable Tree Boosting System*. https://doi.org/10.1145/2939672.2939785
- Tài liệu nội bộ: `report.docx`, `PHAN_CONG_REPORT.docx`, `Phan_cong_DS_445_update.docx`, snapshot `BaoNguyen.zip`, `train_pigdet.zip`, kết quả tiến độ V3 ghi nhận ngày 01/12/2026.

**Ghi chú quản lý phiên bản:** Nhánh chính thức `BaoNguyen_v2`, commit V3.1 `12abc18`, đã push theo Terminal ngày 03/12. Không ghi đè main. V4 hard negatives chưa train; giữ V3.1 demo với trọng số V3. Xem `README.md` và `HUONG_DAN_V31.md` để chạy.