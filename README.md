# Pig Monitor V3.1 — Pig & Person Detection

**DS 445 · Lưu Hoàng Bảo Nguyên (TV4)** · Nhánh [`BaoNguyen_v2`](https://github.com/nam480728-oss/Pig_Farm_DS_445/tree/BaoNguyen_v2) · Mốc 03/12/2026 · commit mã nguồn V3.1 `12abc18`.

**Phiên bản sử dụng để demo: V3.1 (Detection + ROI, không Tracking ID).** Trọng số lợn vẫn là YOLO11m V3 ngày 01/12, không có huấn luyện lại. V3.0 và mã nguồn Legacy được giữ làm đối chứng, không phải đường chạy mặc định. Đây là module/Testing Lab độc lập, chưa nghiệm thu webapp tổng thể.

## 1. Bắt đầu nhanh

Nếu thành viên khác clone repo, cần Git LFS và môi trường Python tương thích:

```bash
git clone --single-branch --branch BaoNguyen_v2 git@github.com:nam480728-oss/Pig_Farm_DS_445.git
cd Pig_Farm_DS_445
git lfs pull
conda activate pig_v3
python demo_v31/app.py
```

Nếu dùng thư mục cá nhân hiện tại:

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


## 2. Kiến trúc và yêu cầu giảng viên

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


| Yêu cầu | Triển khai |
|---|---|
| Phát hiện lợn | YOLO11m V3 tự huấn luyện |
| Phát hiện người | YOLO11n COCO pretrained |
| Vẽ vùng chuồng | Một polygon do người dùng xác định |
| Không cần tracking ID | `model.predict`, không `model.track` trong V3.1 |
| Phạm vi camera | Inference toàn frame; ROI chỉ dùng phân loại vị trí |

- **Đếm:** tâm bbox gốc nằm trong polygon được tính trong chuồng, kể cả tâm nằm trên biên. Hộp chạm biên là thống kê chẩn đoán riêng, có thể đồng thời được tính trong chuồng; không cộng ba cột như các nhóm loại trừ nhau. Mỗi giây lấy số nhỏ nhất quan sát được, sau đó chọn giá trị lớn nhất trong các cửa sổ 5 giây liên tục. Độ phủ tối thiểu 80%; nếu thiếu thì đếm lại. Chế độ chuẩn 900/120 giây; demo 15/10 hoặc 8/5 giây. Video ngắn hơn đợt đếm không có kết luận kiểm kê.
- **Ngoài vùng:** bbox gốc hoàn toàn không giao/chạm polygon. Cảnh báo `pig_outside_roi` khi tình trạng có ít nhất một bbox lợn ngoài ROI liên tục ≥ 5 giây video; gap > 1 giây hoặc không còn hộp ngoài sẽ reset xác nhận. Nhắc lại sau 300 giây nếu tình trạng tiếp diễn. Không dùng tracking ID, không suy ra cá thể đã thoát hay đã quay về.
- **Người:** YOLO11n pretrained COCO, class 0 `person`, chạy trên toàn ảnh, không nhận dạng danh tính. Model lợn riêng có class 0 `pig`; không trộn ID lớp giữa hai model. Chưa đánh giá người bằng dữ liệu gán nhãn.
- **BBox bàn giao:** theo thiết kế nhóm, downstream dùng ảnh rộng 960 px và crop mở rộng 12% mỗi chiều (6% mỗi phía, giới hạn tại biên ảnh). Ví dụ 200 × 100 → 224 × 112 px nếu không bị cắt. Demo xuất `bbox_raw` và `bbox_expanded` theo pixel ảnh gốc; module downstream cần đổi hệ tọa độ khi resize. `imgsz=960` của YOLO không phải yêu cầu resize chiều rộng 960 của downstream. Dùng bbox gốc để đếm/cảnh báo. Lọc diện tích theo % ảnh gốc và lọc hộp lồng là tùy chọn, mặc định không lọc thêm.


## 3. Trọng số, môi trường và cấu trúc

- `models/pig_set_demo.pt`: checkpoint chính thức, Git LFS, 40.535.845 byte, SHA-256 `cc7fc00b71feacc429493005ea2864097d468135119aba89a3bc6e12d77cf379`. Đối chiếu bằng `shasum -a 256 models/pig_set_demo.pt`.
- `models/yolo11n.pt`: tùy chọn chuẩn bị sẵn; nếu chưa có, Ultralytics tải pretrained khi bật person. Không phải model tự huấn luyện.
- `handoff_exp01/pig_set.pt`: checkpoint EXP01; không mặc định trùng model chính thức. `models/pig_det.pt`: legacy. `models/yolo11m.pt`: pretrained để train, không phải detector lợn.
- Môi trường đã sử dụng: Mac M5, MPS, Ultralytics 8.4.48. `requirements.txt` ghi lại môi trường cũ; không cài đè mù quáng nếu đã có `pig_v3` hoạt động. CPU hỗ trợ debug.

```text
demo_v31/                    # Luồng demo chính, không tracking
  app.py                     # HTTP + inference 2 model
  index.html                 # Dashboard
  logic.py                   # Bộ lọc, đếm và cảnh báo vùng
  compare.py                 # So sánh cấu hình
  test_app.py                # Kiểm thử
  TEST_RESULTS.txt           # Log 7 test
HUONG_DAN_V31.md              # Hướng dẫn kỹ thuật
models/pig_set_demo.pt        # Model lợn V3 (LFS)
src/business.py              # Hình học dùng lại từ V3
src/common.py                # Kiểm tra phiên bản/thiết bị
src/inference.py              # CLI V3 cũ, có BoT-SORT
pig.py                       # CLI V3 train/val/predict/video
configs/                     # Cấu hình V3
config/ scripts/              # Legacy, không dùng cho demo chính
handoff_exp01/                # Minh chứng EXP01
reports/training_evidence/    # Log và biểu đồ đánh giá V3
review.md                    # Review cá nhân
BAO_CAO_TV4.md                # Báo cáo ngắn cho giảng viên
report_charts/                # Biểu đồ + ảnh kiểm thử
```

## 4. Dữ liệu và đánh giá detector

PigDetect 2.931 ảnh / 42.177 bbox: train 2.431 ảnh (33.197 bbox), validation 250 (3.544), test 250 (5.436). Giữ nguyên split. Dùng transfer learning và khảo sát fixed learning rate, AdamW. EXP01 có log 30 epoch, imgsz 800, batch 4, LR 0,0003; không suy diễn đó là lịch sử của checkpoint cuối.

| Chỉ số | Validation | Test |
|---|---:|---:|
| Precision (đường cong) | 97,25% | 96,33% |
| Recall (đường cong) | 95,88% | 93,73% |
| mAP@50 | 98,83% | **98,10%** |
| mAP@50–95 | 85,18% | 76,16% |

| Chỉ số vận hành trên Test | Conf 0,15 | Conf 0,35 |
|---|---:|---:|
| Precision | 89,71% | 95,31% |
| Recall | 96,60% | 94,68% |
| F1 | 93,03% | 95,00% |
| FP / FN | 602 / 185 | 253 / 289 |
| MAE (con/ảnh) | 1,924 | 0,968 |

Các kết quả ngày 01/12/2026 dùng cùng checkpoint V3, imgsz 640, NMS IoU 0,60 cho cấu hình vận hành. MAE giảm 49,7% ở ngưỡng 0,35. Precision/Recall đường cong khác chỉ số tại ngưỡng vận hành. Đây là số liệu PigDetect, không phải đánh giá V3.1 trên video thực tế; mAP50–95 test chưa đạt 80% nếu mục tiêu là chỉ số đó.


![Validation và Test](report_charts/01_validation_test.png)

## 5. Kiểm thử và giới hạn

| Hạng mục | Kết quả |
|---|---|
| V2 lịch sử | 45/45 unit test, không phải V3.1 |
| V3 | 24/24 unit test theo `reports/unit_tests.txt` |
| V3.1 | 7/7 unit/HTTP test theo `demo_v31/TEST_RESULTS.txt` (mock YOLO + video tổng hợp) |
| V3.1 chạy Mac thực tế | Đã thấy lợn và người cùng frame, không ID |
| Cảnh báo ngoài vùng, MP4, độ chính xác đếm thực địa | Chưa nghiệm thu đầy đủ |

Video thực tế có đếm thừa/thiếu khi lợn chồng lấp, góc nghiêng, ở xa hoặc thiếu sáng. Khảo sát độ phân giải và CLAHE làm tăng cả hộp hữu ích lẫn hộp dư, chưa chọn tối ưu theo ground truth. Giữ V3 làm baseline, không train V4. Không có đánh giá AP cho person. Xem [báo cáo](BAO_CAO_TV4.md) để biết kết quả từng thử nghiệm.

## 6. Tài liệu và bàn giao

- [review.md](review.md), [Báo cáo giảng viên](BAO_CAO_TV4.md), [Hướng dẫn V3.1](HUONG_DAN_V31.md).
- [EXP01](handoff_exp01/README.md), [minh chứng V3](reports/training_evidence/), [CLI V3](reports/cli_help.txt).
- Chỉ dùng nhánh `BaoNguyen_v2`. Không ghi đè `main`, không đưa dataset, cache, video upload hay checkpoint trung gian lên Git. Giữ file model chính thức bằng LFS. Các thư mục log `v4_baseline` là đánh giá V3, không phải V4 đã train.
- Đầu ra demo là log chẩn đoán cục bộ; cần thống nhất adapter schema với TV2/TV3 trước khi tích hợp hệ thống chung. Một ROI; không có nhận dạng cá thể. Đa ROI và so sánh nhiều cấu hình ngay trên UI chưa triển khai.

## 7. Phụ lục — Tái lập nghiên cứu V3 (tùy chọn)


Không cần train lại để chạy demo. Chỉ thực hiện phần này nếu cần tái lập thí nghiệm. Chuẩn bị dataset đã chuyển sang YOLO với cấu trúc sau, giữ nguyên split:

```text
ĐACN/
├── Pig_Det_FINAL/
└── data_pig_det_final/
    ├── images/{train,val,test}/
    └── labels/{train,val,test}/
```

CLI mặc định tìm dataset tại thư mục cùng cấp `../data_pig_det_final`; có thể chỉ rõ đường dẫn khác bằng `--dataset` trước tên subcommand. Audit tạo báo cáo và working copy tách khỏi dữ liệu gốc.

```bash
python pig.py --device mps --dataset ../data_pig_det_final audit
python pig.py --device mps prepare --cache disk
python pig.py --device mps smoke --cache disk
python pig.py --device mps benchmark --axis lr --cache disk
```

Ví dụ tái lập cấu hình EXP01 (không đảm bảo checkpoint có hash hoặc kết quả giống tuyệt đối):

```bash
python pig.py --device mps main --cache disk --imgsz 800 --batch 4 --epochs 30 --lr0 0.0003
```

`main` của CLI giới hạn 20–40 epoch. Nếu dùng EXP02, cần có trọng số pretrained chính thức `models/yolo11m.pt`; script yêu cầu chọn `--lr0`. Xem `python train_exp02.py --help` để biết tùy chọn. Các run mới ghi vào `runs/`; không tự động thay model bàn giao.

Sau huấn luyện, dùng thư mục run thực tế vừa sinh ra:

```bash
RUN="runs/main_THAY_BANG_TEN_RUN_THUC_TE"
python pig.py --device mps calibrate --run "$RUN" --sizes 640 800 960
python pig.py --device mps test --run "$RUN"
python pig.py --device mps release --run "$RUN"
```

Chỉ chọn tham số bằng validation, khóa chúng trước khi đánh giá test. Giữ checkpoint/log cục bộ nếu cần resume. Các lệnh này dành cho run đầy đủ mới tạo trên máy, không thể resume trực tiếp từ `reports/training_evidence/` vì checkpoint không được đưa vào đó.

