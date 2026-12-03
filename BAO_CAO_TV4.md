# Báo cáo kết quả thực hiện — Phát hiện, đếm và giám sát lợn

**Đồ án:** Hệ thống giám sát trang trại lợn và ước tính cân nặng không tiếp xúc bằng camera  
**Học phần:** DS 445 — Đồ án chuyên ngành Khoa học dữ liệu  
**Sinh viên:** Lưu Hoàng Bảo Nguyên (TV4)  
**Phiên bản:** Pig Monitor V3.1 — YOLO11m V3 + YOLO11n COCO, không Tracking ID  
**Mốc đánh giá mô hình:** 01/12/2026 · **Cập nhật triển khai:** 03/12/2026 (commit `12abc18`) · [Mã nguồn nhánh BaoNguyen_v2](https://github.com/nam480728-oss/Pig_Farm_DS_445/tree/BaoNguyen_v2)

## 1. Mục tiêu và phạm vi thực hiện

Xây dựng module phát hiện lợn từ hình ảnh camera, hỗ trợ đếm số lợn trong vùng chuồng và cảnh báo lợn ngoài vùng chuồng. Theo góp ý giảng viên, V3.1 bổ sung phát hiện người, bỏ tracking ID, vẽ ROI và xử lý toàn phạm vi camera. Phần việc gồm huấn luyện detector, hiệu chỉnh ngưỡng nhận diện, đánh giá trên tập kiểm định và tập kiểm tra độc lập, xây dựng logic nghiệp vụ và chuẩn bị bàn giao cho nhóm tích hợp.

Mô hình YOLO11m được chọn thay cho YOLO11l ở bản trước nhằm cân bằng khả năng phát hiện và chi phí tài nguyên. Phiên bản chính thức sử dụng trọng số `models/pig_set_demo.pt` (40,5 MB), một lớp `pig`.

## 2. Phương pháp và dữ liệu

| Tập PigDetect | Số ảnh | Số bounding box |
|---|---:|---:|
| Train | 2.431 | 33.197 |
| Validation | 250 | 3.544 |
| Test | 250 | 5.436 |
| **Tổng** | **2.931** | **42.177** |

Dữ liệu được thành viên phụ trách dữ liệu chuyển sang định dạng YOLO; module V3 kiểm tra cặp ảnh/nhãn, tọa độ và phân chia dữ liệu. Huấn luyện dùng transfer learning từ YOLO11m pretrained trên Mac M5 (MPS), Ultralytics 8.4.48. Các thử nghiệm khảo sát kích thước ảnh, batch, cache và learning rate cố định với AdamW. Tập test không dùng để chọn ngưỡng.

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

- **Đếm:** tâm bbox gốc nằm trong polygon được tính trong chuồng, kể cả tâm nằm trên biên. Hộp chạm biên là thống kê chẩn đoán riêng, có thể đồng thời được tính trong chuồng; không cộng ba cột như các nhóm loại trừ nhau. Mỗi giây lấy số nhỏ nhất quan sát được, sau đó chọn giá trị lớn nhất trong các cửa sổ 5 giây liên tục. Độ phủ tối thiểu 80%; nếu thiếu thì đếm lại. Chế độ chuẩn 900/120 giây; demo 15/10 hoặc 8/5 giây. Video ngắn hơn đợt đếm không có kết luận kiểm kê.
- **Ngoài vùng:** bbox gốc hoàn toàn không giao/chạm polygon. Cảnh báo `pig_outside_roi` khi tình trạng có ít nhất một bbox lợn ngoài ROI liên tục ≥ 5 giây video; gap > 1 giây hoặc không còn hộp ngoài sẽ reset xác nhận. Nhắc lại sau 300 giây nếu tình trạng tiếp diễn. Không dùng tracking ID, không suy ra cá thể đã thoát hay đã quay về.
- **Người:** YOLO11n pretrained COCO, class 0 `person`, chạy trên toàn ảnh, không nhận dạng danh tính. Model lợn riêng có class 0 `pig`; không trộn ID lớp giữa hai model. Chưa đánh giá người bằng dữ liệu gán nhãn.
- **BBox bàn giao:** theo thiết kế nhóm, downstream dùng ảnh rộng 960 px và crop mở rộng 12% mỗi chiều (6% mỗi phía, giới hạn tại biên ảnh). Ví dụ 200 × 100 → 224 × 112 px nếu không bị cắt. Demo xuất `bbox_raw` và `bbox_expanded` theo pixel ảnh gốc; module downstream cần đổi hệ tọa độ khi resize. `imgsz=960` của YOLO không phải yêu cầu resize chiều rộng 960 của downstream. Dùng bbox gốc để đếm/cảnh báo. Lọc diện tích theo % ảnh gốc và lọc hộp lồng là tùy chọn, mặc định không lọc thêm.

## 3. Kết quả huấn luyện và đánh giá

EXP01 là một thực nghiệm V3 có log đủ 30 epoch (imgsz 800, batch 4, AdamW, LR 0,0003 cố định). Box loss giảm 0,9583 → 0,5726; classification loss giảm 0,9051 → 0,3433; DFL loss giảm 1,1840 → 0,9485. mAP@50–95 trên validation đạt cao nhất 86,6% ở epoch 23. Đây là log thực nghiệm EXP01, **không mặc định là lịch sử huấn luyện của `pig_set_demo.pt`**.

![Training loss EXP01](report_charts/04_exp01_loss.png)

### 3.1. Kết quả model chính thức ngày 01/12/2026

| Chỉ số | Validation | Test |
|---|---:|---:|
| Precision (đường cong) | 97,25% | 96,33% |
| Recall (đường cong) | 95,88% | 93,73% |
| mAP@50 | **98,83%** | **98,10%** |
| mAP@50–95 | 85,18% | 76,16% |

![So sánh validation và test](report_charts/01_validation_test.png)

mAP@50 trên test vượt mục tiêu AP ≥ 80% nếu quy ước AP tại IoU 0,50; mAP@50–95 chưa đạt 80%. Khoảng cách 9,02 điểm phần trăm giữa validation và test ở mAP@50–95 cho thấy định vị bbox tại các mức IoU nghiêm ngặt còn hạn chế. Các chỉ số Precision/Recall trong bảng là chỉ số đường cong đánh giá, không phải chỉ số tại ngưỡng vận hành.

### 3.2. Hiệu chỉnh cấu hình vận hành

Hai cấu hình được chọn trên validation với imgsz 640 và NMS IoU 0,60; sau đó đánh giá trên test (250 ảnh).

| Chỉ số Test | Conf 0,15 (ưu tiên recall) | Conf 0,35 (ưu tiên đếm) |
|---|---:|---:|
| Precision | 89,71% | 95,31% |
| Recall | 96,60% | 94,68% |
| F1 | 93,03% | 95,00% |
| FP / FN | 602 / 185 | 253 / 289 |
| MAE đếm (con/ảnh) | 1,924 | 0,968 |

![Precision, Recall và F1 tại hai ngưỡng](report_charts/02_confidence.png)

![Sai số đếm MAE](report_charts/03_count_mae.png)

Ngưỡng 0,35 giảm sai số đếm trung bình khoảng 49,7% so với 0,15 trên test, đổi lại recall giảm. Đây là baseline ưu tiên đếm trên PigDetect, chưa được xác nhận tối ưu ngoài thực tế; không tuyên bố tỷ lệ đếm đúng theo đợt từ MAE trên ảnh. Thời gian xử lý model trung bình 30,58 ms/ảnh tại ngưỡng 0,35 trên thiết bị MPS, không phải độ trễ toàn hệ thống.

## 4. Triển khai theo định hướng mới

| Yêu cầu giảng viên | Kết quả |
|---|---|
| Detect lợn | YOLO11m V3 giữ nguyên |
| Vẽ bound cho chuồng | Polygon trên ảnh video |
| Không tracking ID | Pipeline V3.1 dùng detection thuần |
| Mở phạm vi camera | Hai model suy luận toàn frame |
| Detect người | YOLO11n COCO pretrained, đã thấy người trong video |

V3.1 có dashboard upload, xem frame/bbox, đếm, thống kê người, cảnh báo vùng, tùy chỉnh inference, biểu đồ và xuất log/video tùy chọn. Đã push commit `12abc18` lên `BaoNguyen_v2`. V3 có 24/24 test theo log; V3.1 có 7/7 test tự động (video tổng hợp và mock YOLO). Không dùng unit test để khẳng định độ chính xác AI.

## 5. Kiểm thử video thực tế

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

## 6. Kết luận

Đã hoàn thành phần huấn luyện/đánh giá detector lợn, module demo theo góp ý giảng viên và tích hợp detector người pretrained. Kết quả PigDetect test mAP@50 98,10%, mAP@50–95 76,16%. Video ngoài tập dữ liệu cho thấy còn đếm thừa và thiếu; việc đổi thông số không bảo đảm cải thiện đồng thời. Giữ V3.1 để demo; chưa huấn luyện V4. Hướng phát triển nếu tiếp tục: camera cố định, dữ liệu gán nhãn theo góc nhìn thực tế, test độc lập theo video/chuồng, đánh giá cảnh báo và tích hợp webapp.

## 7. Minh chứng

- [Báo cáo cá nhân review.md](https://github.com/nam480728-oss/Pig_Farm_DS_445/blob/BaoNguyen_v2/review.md)
- [Log EXP01 và biểu đồ](https://github.com/nam480728-oss/Pig_Farm_DS_445/tree/BaoNguyen_v2/handoff_exp01)
- [Validation V3](https://github.com/nam480728-oss/Pig_Farm_DS_445/blob/BaoNguyen_v2/reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/summary.json)
- [Test conf 0,35](https://github.com/nam480728-oss/Pig_Farm_DS_445/blob/BaoNguyen_v2/reports/training_evidence/v4_baseline_test_20261201_195156_a01741/summary.json) · [Test conf 0,15](https://github.com/nam480728-oss/Pig_Farm_DS_445/blob/BaoNguyen_v2/reports/training_evidence/v4_baseline_test_20261201_194350_ee523d/summary.json)
- [Mã nguồn V3.1 tại commit 12abc18](https://github.com/nam480728-oss/Pig_Farm_DS_445/tree/12abc18/demo_v31) · [Log kiểm thử V3.1](https://github.com/nam480728-oss/Pig_Farm_DS_445/blob/BaoNguyen_v2/demo_v31/TEST_RESULTS.txt)
- [Log unit test V3](https://github.com/nam480728-oss/Pig_Farm_DS_445/blob/BaoNguyen_v2/reports/unit_tests.txt)

Các thư mục log có tiền tố `v4_baseline` là đánh giá baseline trên model V3, không phải kết quả huấn luyện V4. Mã SHA-256 của trọng số được đối chiếu với Git LFS pointer và `provenance.json`: `cc7fc00b71feacc429493005ea2864097d468135119aba89a3bc6e12d77cf379`.
