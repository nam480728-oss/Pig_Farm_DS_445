# REVIEW – Phần việc cá nhân TV4 | Pig Farm DS 445

**Thành viên:** Lưu Hoàng Bảo Nguyên
**Đề tài:** Hệ thống giám sát trang trại lợn và ước tính cân nặng không tiếp xúc bằng camera  
**Môn học:** Đồ án chuyên ngành Khoa học dữ liệu – DS 445  
**Phiên bản detector sử dụng:** YOLO11m V3 – `pig_set_demo.pt`


## 1. Phạm vi trách nhiệm

Phụ trách huấn luyện mô hình phát hiện lợn, phát hiện và đếm lợn theo đợt, xác định lợn sổng chuồng bằng bounding box/vùng đa giác, đánh giá các chỉ số và bàn giao kết quả cho nhóm tích hợp. Phần viết báo cáo cuối kỳ được phân công gồm mục 2.3, 2.4, 2.5, 2.6 và 3.3.1.

| Công việc | Trạng thái tại mốc chốt | Minh chứng/ghi chú |
|---|---|---|
| Chuẩn bị môi trường và kiểm tra dữ liệu YOLO | Có quy trình và đã chạy train | PigDetect; Mac M5, MPS |
| Huấn luyện detector | Đã thực hiện | Bản YOLO11l cũ và các thử nghiệm YOLO11m V3 |
| Đánh giá detector | Đã có kết quả val/test V3 | Kết quả ghi nhận ngày 01/12; cần lưu log gốc kèm checkpoint |
| Logic đếm theo đợt | Có mã nguồn và unit test | `src/counting.py`; chưa có tỷ lệ đúng theo đợt trên video thực tế đủ căn cứ |
| Logic sổng chuồng | Có mã nguồn và unit test | `src/escape.py`, `src/geometry.py`; cần xác nhận thực nghiệm video |
| Chuẩn hóa dữ liệu bàn giao | Có giao diện module và schema | `src/contracts.py`, `src/engine.py`, `docs/INTEGRATION.md` |
| Nghiên cứu bổ sung hard negatives (V4) | Đã chuẩn bị dữ liệu, dừng trước train | Không thay thế detector V3 |

## 2. Quá trình thực hiện

### 2.1. Giai đoạn V1 – xây dựng nền tảng

Tìm hiểu bài toán object detection, định dạng bbox, confidence, IoU, NMS; xây dựng hướng xử lý từ video qua detector đến logic đếm và kiểm tra vùng. Tách nhiệm vụ học máy (dự đoán bbox) khỏi nghiệp vụ (kết luận thiếu lợn hoặc sổng chuồng). Mục đích là có thể kiểm thử logic ngay cả khi chưa có mô hình đã train.

### 2.2. Giai đoạn V2 – hoàn thiện module và quy trình huấn luyện

Triển khai 2.0 của tuần 1–2, có cấu hình vùng, schema sự kiện, mã nguồn, script train/evaluate và bộ kiểm thử. Các fixture dùng bbox và CSV giả lập, không phải output thực từ YOLO. Bản huấn luyện YOLO11l cũ, có checkpoint và log 100 epoch. Các số liệu của bản cũ chỉ có ý nghĩa lịch sử, không sử dụng thay số liệu V3.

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
| Input | 640 pixel |
| Thiết bị | Mac Apple M5, RAM 24 GB, `mps` |
| Ultralytics | 8.4.48 |
| LR | Thử nghiệm fixed LR; cần đối chiếu `args.yaml` của checkpoint cuối để ghi đúng số |
| Epoch/batch/optimizer | Không suy diễn từ YOLO11l hoặc từ run V3 trung gian; kiểm tra log checkpoint cuối |
| Trọng số | `pig_set_demo.pt` |

MPS là backend Metal của PyTorch trên Apple Silicon, khác CUDA dùng cho NVIDIA. Khi gặp thiếu bộ nhớ có thể giảm batch hoặc kích thước ảnh; nếu đổi thiết lập phải ghi lại để thí nghiệm tái lập được. Không giả định thông số MPS và CUDA tương đương về tốc độ.

## 4. Kiến trúc YOLO11 cần nắm

```mermaid
flowchart TD
    A[Camera / video] --> B[YOLO11m detector]
    B --> C[Bounding box, confidence, class]
    C --> D[BoT-SORT / ID ngắn hạn]
    D --> E[Đếm theo đợt]
    D --> F[Kiểm tra sổng chuồng]
    C --> G[Crop cho tư thế / mặt nạ]
    G --> H[Đặc trưng hình học / XGBoost]
    E --> I[Sự kiện cho pipeline / webapp]
    F --> I
    H --> J[Báo cáo cân nặng]
```

- **Backbone:** Conv, C3k2, SPPF, C2PSA trích xuất đặc trưng; Conv stride 2 giảm kích thước không gian, tăng vùng cảm nhận.
- **Neck:** FPN/PAN kết hợp feature maps sâu và nông; Upsample, Concat, C3k2 tạo thông tin đa tỉ lệ.
- **Head:** anchor-free, decoupled (nhánh lớp và nhánh hồi quy bbox); DFL hỗ trợ biểu diễn phân phối khoảng cách cạnh hộp.
- **P3/P4/P5:** với ảnh vuông 640 × 640, ba lưới 80 × 80, 40 × 40, 20 × 20 tạo 8.400 vị trí ứng viên, không phải 8.400 đối tượng thực.
- **NMS:** chọn hộp có confidence cao và loại hộp trùng vượt ngưỡng IoU; không ghép hình học hai hộp thành một.
- **Detect / Segment / Classify:** detect xuất bbox; segment xuất mặt nạ; classify xuất xác suất lớp của crop. Chúng dùng checkpoint riêng.
- **BoT-SORT:** liên kết detections qua các frame bằng thông tin chuyển động/ghép nối, tạo ID ngắn hạn. Không chứng minh nhận diện cá thể qua ngày.

## 5. Kết quả đánh giá detector V3 (01/12/2026)

| Chỉ số | Validation | Test |
|---|---:|---:|
| Số ảnh | 250 | 250 |
| Precision | 97,3% | 96,33% |
| Recall | 95,9% | 93,73% |
| mAP@50 | 98,8% | 98,10% |
| mAP@50–95 | 85,2% | 76,16% |
| F1 tính từ P/R | xấp xỉ 96,59% | xấp xỉ 95,01% |

Đây là số liệu được ghi nhận trong trao đổi ngày 01/12; số validation đã làm tròn. ZIP được cung cấp lưu bản cũ, không chứa log/checkpoint V3 cuối để chạy lại độc lập trong lần lập review. F1 tính từ P/R, không phải giá trị tối đa trên đồ thị F1-confidence.

### 5.1. Ý nghĩa kết quả

- Precision = TP/(TP+FP): tỷ lệ dự đoán được ghép đúng trên tổng dự đoán theo quy trình đánh giá.
- Recall = TP/(TP+FN): tỷ lệ đối tượng thật được phát hiện.
- F1 = 2PR/(P+R): cân bằng precision và recall.
- IoU = diện tích giao / diện tích hợp giữa hai hộp.
- AP là diện tích dưới đường P–R theo quy trình nội suy. mAP@50 dùng IoU 0,50; mAP@50–95 trung bình 10 ngưỡng 0,50 đến 0,95.
- Với một lớp, mAP theo lớp là AP của `pig`; vẫn phải phân biệt các ngưỡng IoU.

mAP@50 test cao nhưng mAP@50–95 giảm khoảng 9,04 điểm phần trăm so với val, cho thấy test khó hơn ở tiêu chí định vị chặt. Không đủ bằng chứng để xác định chính xác nguyên nhân nếu chưa phân tích từng ảnh. Nếu mục tiêu AP ≥ 80 của phân công là AP50–95, V3 chưa đạt trên test (thiếu 3,84 điểm phần trăm). Không dùng AP50 để thay thế mục tiêu AP50–95.

### 5.2. Cấu hình đếm và ngưỡng

- Dàn ý nhóm: `imgsz=640`, `conf=0.30`, `iou=0.60`.
- Thử nghiệm baseline đếm trên validation: `640/0.35/0.60`; P 96,32%, R 95,97%, MAE đếm 0,548 theo kết quả đã ghi nhận. Đây là cấu hình đếm, không phải toàn bộ cấu hình val AP.
- MAE đếm trên ảnh = trung bình |số hộp hợp lệ − số con theo nhãn|. Không đồng nghĩa MAE cân nặng (kg) và không đồng nghĩa tỷ lệ đợt đếm đúng.
- Nâng conf thường giảm hộp dư nhưng có thể bỏ sót. Tăng ngưỡng IoU của NMS có thể giữ nhiều hộp chồng lấp hơn, giúp trường hợp lợn chen chúc nhưng cũng có thể giữ hộp trùng. Không chọn ngưỡng từ test.

Không ghép các số TP/FP/FN của một ngưỡng cố định với P/R lấy từ ngưỡng tối ưu khác. Muốn đối chiếu confusion matrix, phải lấy cùng checkpoint, cùng ngưỡng và cùng quy tắc ghép.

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
3. Lấy một mẫu mỗi giây; nếu mất liên tục thì reset cửa sổ ổn định.
4. Đủ thời gian và coverage, kết luận mức ổn định cao nhất.
5. Nếu thiếu so với số đăng ký: chạy đếm lại, thiếu tiếp mới tạo `dem_thieu`. Nếu bằng: `dem_du`. Nếu dư: `overcount_review`, cần kiểm tra.
6. Thiếu dữ liệu, không đủ cửa sổ hoặc video quá ngắn: `insufficient_data`/incomplete; không báo đủ giả tạo.

Trong cấu hình V2, thời lượng đợt mặc định 900 giây, recount 120 giây, cửa sổ 5 mẫu, coverage tối thiểu 80%. Fixture dùng thời lượng ngắn hơn để kiểm thử. Lịch chạy thuộc pipeline chung.

## 7. Module phát hiện lợn sổng chuồng

### 7.1. Điều kiện hình học

Vùng ô do người dùng vẽ dưới dạng polygon. Kiểm tra bằng **bbox gốc** trong tọa độ pixel của ảnh gốc. Không dùng bbox mở rộng để kết luận sổng vì làm thay đổi vị trí biên hình học. Một bbox được coi là hoàn toàn ngoài vùng khi không chạm và không giao polygon. Không chỉ kiểm tra tâm hoặc bốn góc, vì cạnh hộp có thể cắt polygon dù các góc ở ngoài.

### 7.2. Điều kiện thời gian và trạng thái

```mermaid
stateDiagram-v2
    [*] --> Inside
    Inside --> OutsidePending: bbox hoàn toàn ngoài vùng
    OutsidePending --> Inside: quay lại hoặc chạm vùng
    OutsidePending --> Inside: mất liên tục theo quy tắc gap
    OutsidePending --> Alert: cùng ID ngoài >= 5 giây
    Alert --> Cooldown: phát lac_chuong
    Cooldown --> Inside: chu kỳ tiếp theo / đủ điều kiện
```

- Theo dõi cùng track ID trong ít nhất 5 giây ngoài vùng.
- Gap lớn hơn 1 giây reset thời gian xác nhận trong V2.
- Cảnh báo `lac_chuong` mức khẩn cấp, kèm ảnh bằng chứng khoanh đỏ.
- Cooldown 300 giây (5 phút) để hạn chế báo lặp; cấu hình V2 hỗ trợ theo ô hoặc theo track, mặc định theo ô.
- Khi không có track ID, module đếm vẫn dùng detection nhưng không phát sự kiện sổng theo cá thể.

Nếu camera nhìn thấy nhiều ô, phải xác định track thuộc ô nào bằng thông tin sở hữu/lịch sử. Không coi mọi con đang nằm ngoài ô A là con vừa thoát khỏi ô A. BoT-SORT có thể đổi ID khi che khuất lâu; cooldown theo ô giúp giảm spam nhưng có thể bỏ qua một con khác thoát trong cùng khoảng cooldown.

## 8. Bàn giao và tích hợp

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

TV2 phụ trách pipeline/tracking/lịch/ownership và mô hình cân nặng; TV3 phụ trách cơ sở dữ liệu, giao diện và thông báo. Module TV4 không sở hữu webapp, không tự kết nối database. Cần thống nhất chống trùng khi ghi sự kiện vào DB; JSONL append-only có thể trùng nếu chạy lại vào cùng output.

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

Các tình huống cần kiểm tra khi bảo vệ hoặc tích hợp:

| Tình huống | Kỳ vọng |
|---|---|
| Một frame bị che khuất | Không hạ số đếm ổn định ngay |
| Một frame có hộp dư | Không dùng đỉnh đơn lẻ làm kết luận |
| Thiếu liên tục cả hai đợt | `dem_thieu` |
| Không đủ mẫu/gap dài | Không kết luận `dem_du` |
| Bbox vẫn chạm vùng | Chưa sổng |
| Cùng ID ngoài vùng dưới 5 giây | Chưa cảnh báo |
| Cùng ID ngoài vùng đủ 5 giây | Cảnh báo nếu hợp lệ và hết cooldown |
| ID biến mất hoặc đổi | Không cộng dồn thời gian của hai ID khác nhau |
| Camera chứa nhiều ô | Kiểm tra quyền sở hữu track trước kết luận |
| Video/camera độ phân giải khác | Đồng bộ polygon và tọa độ bbox |

Các chỉ số nghiệp vụ cần có để nghiệm thu: tỷ lệ đợt đếm đúng, MAE đếm, precision/recall của sự kiện sổng, độ trễ và số lần cảnh báo nhầm. Ghép sự kiện dự đoán với nhãn thật theo ô, loại, cửa sổ thời gian, ghép một-một. Chưa có bộ video thực tế có nhãn đầy đủ và log end-to-end V3 trong nguồn đang dùng, nên không báo số liệu chưa kiểm chứng.

## 10. Khó khăn và cách xử lý

| Khó khăn | Cách xử lý | Kết quả/giới hạn |
|---|---|---|
| Chưa học ML2, cần hiểu YOLO từ cơ bản | Nghiên cứu forward, loss, gradient, IoU, AP, kiến trúc và transfer learning | Có nội dung lý thuyết mục 2.3–2.6 và câu hỏi ôn bên dưới |
| Tài nguyên train trên Mac | Dùng backend MPS, chọn YOLO11m, theo dõi cấu hình/LR | Có kết quả V3; chưa có benchmark đồng nhất so với YOLO11l |
| Lợn chen chúc/che khuất là thách thức bài toán | Dữ liệu đa dạng, chọn ngưỡng val, đếm theo thời gian | V3 test AP50 98,10%; AP50–95 còn 76,16% |
| Một frame không phản ánh số lợn thật | Cửa sổ ổn định và đếm lại | Module V2 có unit test; cần xác nhận trên video thật |
| Lợn ở sát biên, ID mất/đổi | Kiểm tra giao polygon, hold, reset gap, cooldown | Logic có test; vẫn cần ownership và tracking ổn định |
| Nguy cơ false positive khi đổi camera | Nghiên cứu hard negative mining, kiểm duyệt mẫu | V4 mới chuẩn bị dữ liệu, chưa huấn luyện |
| Khác tên checkpoint, khác phiên bản giữa nhóm | Ghi rõ V3 `pig_set_demo.pt` và tên báo cáo `pig_set.pt`, kiểm tra hash khi bàn giao | Chưa xác minh hash V3 với nhánh tích hợp |
| Đồng bộ giữa nhiều module | Schema chung 6 trường, tọa độ pixel, timestamp, track ID | Có tài liệu hợp đồng; cần test tích hợp cuối |

## 11. Hướng dẫn chạy lại (snapshot V2)

Sau khi đứng tại thư mục chứa `README.md` của snapshot V2 trên macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m scripts.replay --config examples/demo_config.json \
  --frames examples/frames.jsonl --out runs/demo_review
```

Replay dùng dữ liệu giả lập, không yêu cầu GPU và không phải demo detector thật. Dùng thư mục output mới mỗi lần. Để tái đánh giá V3 trên máy cá nhân, sử dụng môi trường Ultralytics 8.4.48, đường dẫn thực đến checkpoint và `data.yaml` giữ nguyên split. Ví dụ CLI (điều chỉnh đường dẫn đúng repository, không chạy nhầm model cũ):

```bash
yolo detect val model=/path/to/pig_set_demo.pt \
  data=/path/to/data.yaml split=test imgsz=640 device=mps
```

Để tái lập **đúng** con số 01/12, cần lấy đủ tham số validation gốc, phiên bản thư viện, log và hash checkpoint; lệnh trên chỉ là hướng dẫn tổng quát, không cam kết cho kết quả giống tuyệt đối.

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
19. **Bbox ra ngoài có báo ngay không?** Không; kiểm tra toàn bbox, ID, hold 5 giây và cooldown 300 giây.
20. **BoT-SORT nhận diện lợn qua ngày được không?** Không bảo đảm, ID chỉ phục vụ theo dõi ngắn hạn.
21. **Detector dự đoán kg được không?** Không. Hộp hỗ trợ crop; tư thế, mặt nạ, đặc trưng hình học và XGBoost mới dự đoán kg.
22. **Vì sao mở rộng bbox 12%?** Theo thiết kế nhóm để crop đủ ngữ cảnh cho bước sau; không dùng bbox mở rộng để kiểm tra biên sổng.
23. **Hard negative mining là gì?** Chọn ảnh nền khó, kiểm duyệt nhãn, thêm vào train để nghiên cứu giảm FP.
24. **V4 đã cải thiện chưa?** Chưa train, không có metric; vẫn dùng V3.
25. **45/45 PASS nghĩa là gì?** Kiểm thử module V2 đạt trên dữ liệu fixture; không phải độ chính xác YOLO hoặc nghiệm thu camera/webapp.
26. **Tại sao XGBoost?** Dữ liệu đặc trưng dạng bảng, quan hệ phi tuyến; mô hình hồi quy cây phù hợp. Đây là phần của TV2.
27. **MPS khác CUDA?** MPS dùng Metal trên Apple Silicon, CUDA dùng GPU NVIDIA. Không dùng `device=0` CUDA trên máy Mac không có NVIDIA.
28. **Có thể chạy nhiều camera không?** Thiết kế có thể mở rộng nhưng cần benchmark toàn pipeline, không suy từ latency một detector.
29. **Có đảm bảo báo đúng lợn sổng ở trại thật?** Chưa có đủ kết quả video thực địa; cần xác nhận ownership, che khuất và cảnh báo nhầm.
30. **Đóng góp chính của TV4?** Detector V3, quy trình đánh giá, logic đếm/sổng chuồng, kiểm thử module và hợp đồng bàn giao.



## 13. Tài liệu tham khảo

- Redmon et al. (2016). *You Only Look Once: Unified, Real-Time Object Detection*. https://arxiv.org/abs/1506.02640
- Jocher & Qiu (2024). *Ultralytics YOLO11*. https://docs.ultralytics.com/models/yolo11/
- Ultralytics. *YOLO Performance Metrics*. https://docs.ultralytics.com/guides/yolo-performance-metrics/
- Henrich et al. (2025). *Benchmarking pig detection and tracking under diverse and challenging conditions*, preprint v1, Bảng 5–6. https://arxiv.org/abs/2507.16639
- Aharon et al. (2022). *BoT-SORT: Robust Associations Multi-Pedestrian Tracking*. https://arxiv.org/abs/2206.14651
- Chen & Guestrin (2016). *XGBoost: A Scalable Tree Boosting System*. https://doi.org/10.1145/2939672.2939785
