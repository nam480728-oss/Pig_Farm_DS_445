# Báo cáo mô hình phát hiện lợn – YOLO11m (EXP-01)

**Trọng số bàn giao:** `pig_set.pt` (từ `best.pt`). Mô hình được huấn luyện cho một lớp `pig`, phục vụ giám sát bằng camera.

## 1. Cấu hình và dữ liệu huấn luyện

| Thông số | Giá trị |
|---|---|
| Mô hình | YOLO11m pretrained, 1 lớp `pig` |
| Dữ liệu | Train: 2.431 ảnh; Validation: 250 ảnh / 3.544 nhãn; Test: 250 ảnh / 5.436 nhãn |
| Image size / Batch size | 800 × 800 / 4 |
| Epoch | 30/30 thực tế |
| Optimizer / Learning Rate | AdamW / 0.0003 cố định |
| Weight decay / Momentum | 0.0005 / 0.9 |
| Nominal batch / Gradient accumulation | 64 / 16 batch |
| Augmentation | Mosaic 1.0 (tắt từ epoch 26), fliplr 0.5 |
| Seed / Patience | 42 / 8 |
| Thiết bị / Cache | Apple M5 MPS / Disk |
| Môi trường | Python 3.14.7, PyTorch 2.15.0, Ultralytics 8.4.48 |
| Tổng thời gian 30 epoch | 27.900,8 giây ≈ 7 giờ 45 phút (không tính thời gian tạm dừng) |
| GPU_mem cao nhất trong log | 10,6 GB |
| Dung lượng best.pt | 40,6 MB |

## 2. Chỉ số trong quá trình train

### 2.1. Giải thích và biểu đồ Loss

Loss là sai số mà mô hình tối ưu trong huấn luyện; càng thấp thường càng tốt trong cùng điều kiện đo. YOLO11m detection sử dụng ba thành phần chính:

| Loss | Ý nghĩa | Epoch 1 | Epoch 30 | Mức giảm |
|---|---|---:|---:|---:|
| Box Loss | Sai số hồi quy bounding box (dựa trên CIoU), xét độ chồng lấn, vị trí tâm và tỷ lệ hình dạng box. | 0.9583 | 0.5726 | 40,25% |
| Cls Loss | Sai số dự đoán điểm phân loại đối tượng (BCE); hỗ trợ phân biệt lợn với nền. | 0.9051 | 0.3433 | 62,07% |
| DFL Loss | Distribution Focal Loss: tối ưu phân phối khoảng cách đến bốn cạnh box, giúp định vị chính xác hơn. | 1.1840 | 0.9485 | 19,89% |

![Biểu đồ ba loại Training Loss qua 30 epoch](charts/01_train_loss.png)

**Nhận xét:** Cả ba Loss đều giảm. Từ epoch 26, Mosaic bị tắt và Loss giảm thêm; không thể chỉ dựa vào Loss để khẳng định mô hình không bị overfitting.

### 2.2. Precision, Recall và mAP trên Validation

- **Precision:** tỷ lệ dự đoán đúng trong các dự đoán dương (TP / (TP + FP)).
- **Recall:** tỷ lệ đối tượng thực tế được phát hiện đúng (TP / (TP + FN)).
- **mAP50:** AP trung bình tại IoU 0.50; với một lớp, mAP bằng AP của lớp đó.
- **mAP50–95:** trung bình AP qua 10 mức IoU từ 0.50 đến 0.95, đánh giá khắt khe hơn về vị trí bounding box.

![Precision và Recall trên Validation](charts/02_precision_recall.png)

![mAP50 và mAP50–95 trên Validation](charts/03_map.png)

| Epoch | Box Loss | Cls Loss | DFL Loss | Precision | Recall | mAP50 | mAP50–95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.9583 | 0.9051 | 1.1840 | 96.0% | 90.1% | 96.5% | 79.8% |
| 5 | 0.7401 | 0.4773 | 1.0480 | 96.8% | 93.8% | 98.2% | 83.5% |
| 10 | 0.6539 | 0.4131 | 0.9970 | 96.7% | 94.7% | 98.6% | 84.8% |
| 15 | 0.6750 | 0.4226 | 1.0100 | 96.9% | 94.8% | 98.7% | 85.6% |
| 20 | 0.6476 | 0.4022 | 0.9911 | 97.7% | 95.4% | 98.9% | 86.1% |
| 23 | 0.6388 | 0.3916 | 0.9852 | 97.8% | 95.8% | 99.0% | 86.6% |
| 25 | 0.6283 | 0.3861 | 0.9844 | 97.4% | 95.5% | 99.0% | 86.5% |
| 26 | 0.5729 | 0.3485 | 0.9508 | 96.9% | 95.0% | 98.6% | 85.2% |
| 30 | 0.5726 | 0.3433 | 0.9485 | 97.7% | 95.1% | 98.8% | 85.5% |

Loss được đo trên Train; các chỉ số đánh giá trong bảng được đo trên Validation ở imgsz 800. Precision/Recall của Ultralytics trong log là chỉ số tại điểm đánh giá trên đường cong, không phải ngưỡng confidence triển khai.

**Nhận xét:** mAP50–95 cao nhất theo log tại epoch 23 (86,6%). Sau epoch 25, mAP50–95 giảm khi Mosaic được tắt, nhưng chưa đủ bằng chứng xác định nguyên nhân. Train hoàn thành 30/30 epoch (`TRAIN RUN PASS`), hai lần resume, 1.141 bước kiểm tra LR được ghi nhận; MPS có cảnh báo không bảo đảm tính tái lập tuyệt đối.

## 3. Kết quả sau train

### 3.1. Đánh giá lại best.pt trên Validation

| Precision | Recall | mAP50 | mAP50–95 |
|---:|---:|---:|---:|
| 97,8% | 95,7% | 99,0% | 86,6% |

Điều kiện đánh giá: imgsz 800, NMS IoU 0.7. Kết quả này là Validation sau train, không phải Test.

### 3.2. Calibration – cấu hình nhận diện

Khảo sát 120 tổ hợp trên Validation (3 kích thước ảnh × 5 NMS IoU × 8 confidence). Chọn MAE nhỏ nhất trong các tổ hợp thỏa Precision ≥ 90% và Recall ≥ 95%.

| Inference size | Confidence | NMS IoU | Max detections |
|---:|---:|---:|---:|
| 640 | 0.30 | 0.60 | 300 |

### 3.3. Chỉ số tại cấu hình đã khóa

| Chỉ số | Validation | Test |
|---|---:|---:|
| Precision | 96,47% | 93,84% |
| Recall | 96,33% | 94,67% |
| F1-score | 96,40% | 94,25% |
| TP – Phát hiện đúng | 3.414 | 5.146 |
| FP – Phát hiện sai | 125 | 338 |
| FN – Bỏ sót | 130 | 290 |
| MAE (con/ảnh) | 0.508 | 1.016 |
| RMSE (con/ảnh) | 0.914 | 1.456 |
| Bias (con/ảnh) | −0.020 | +0.192 |
| Đếm đúng tuyệt đối | 61,60% | 36,00% |
| Recall lợn ít chồng lấn | 96,35% | 97,60% |
| Recall lợn nằm gần nhau | 96,99% | 95,17% |
| Recall lợn chồng lấn nhiều | 94,43% | 89,81% |
| Recall lợn nhỏ | 80,53% | 87,20% |
| Thời gian xử lý model | 26,37 ms/ảnh | 26,80 ms/ảnh |

F1 là trung bình điều hòa của Precision và Recall. TP/FP/FN được ghép một-một tại IoU ≥ 0.5. MAE/RMSE đo sai số đếm trên từng ảnh; Bias dương là xu hướng đếm thừa. Thời gian xử lý trên không phải FPS toàn hệ thống camera.

### 3.4. Kết quả Test và mục tiêu

| Chỉ số | Kết quả Test | Mục tiêu | Đánh giá |
|---|---:|---:|---|
| Precision | 93,84% | ≥ 90% | Đạt |
| Recall | 94,67% | ≥ 90% | Đạt |
| F1-score | 94,25% | ≥ 92% | Đạt |
| mAP50 | 97,58% | ≥ 95% | Đạt |
| mAP50–95 | 76,01% | ≥ 80% | Chưa đạt |

![Kết quả Test so với mục tiêu](charts/04_test_targets.png)

mAP75 = 86,62%. AP tính ở imgsz 640, NMS IoU 0.60, confidence 0.001; Precision/Recall/F1 trong bảng lấy từ cấu hình vận hành confidence 0.30.



## 4. Sử dụng model

```python
from ultralytics import YOLO

model = YOLO("pig_set.pt")
results = model.predict(
    source="test.jpg",
    imgsz=640,
    conf=0.30,
    iou=0.60,
    max_det=300,
    device="mps",
    save=True,
)
```

Đổi `device=0` khi dùng NVIDIA CUDA hoặc `device="cpu"` khi dùng CPU.

