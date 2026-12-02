# Pig Detection V3 — YOLO11m

**Đồ án chuyên ngành Khoa học dữ liệu — DS 445 I | Đại học Duy Tân**  
**Đề tài:** Hệ thống giám sát trang trại lợn và ước tính cân nặng không tiếp xúc bằng camera.  
**Thành viên phụ trách:** Lưu Hoàng Bảo Nguyên  


## 1. Tổng quan

Module TV4 phát hiện lợn từ ảnh/video bằng YOLO11m, cung cấp bounding box và confidence cho các khâu tiếp theo của hệ thống. Module còn có luồng demo độc lập để đếm lợn theo vùng và phát hiện lợn sổng chuồng bằng tracking, hình học đa giác và luật thời gian.

Phạm vi của nhánh này là **module phát hiện lợn và nghiệp vụ liên quan**, không phải toàn bộ webapp, cơ sở dữ liệu hay mô hình ước tính cân nặng của nhóm. Bbox mở rộng có thể được chuyển cho pipeline tư thế, phân đoạn lưng và hồi quy cân nặng do thành viên khác phụ trách.

```mermaid
flowchart TD
    A[Ảnh / video camera] --> B[YOLO11m V3]
    B --> C[Bbox gốc + confidence]
    C --> D[Đếm lợn trong ROI]
    C --> E[BoT-SORT / track ID]
    E --> F[Kiểm tra bbox và polygon]
    F --> G[Xác nhận sổng chuồng]
    C --> H[Bbox mở rộng 12%]
    H --> I[Pipeline cân nặng của nhóm]
    D --> J[Kết quả / sự kiện demo]
    G --> J
```

## 2. Phiên bản và trọng số

| Trọng số | Vai trò | Sử dụng |
|---|---|---|
| [`models/pig_set_demo.pt`](models/pig_set_demo.pt) | YOLO11m V3, một lớp `pig` | **Model chính thức để demo/bàn giao** |
| [`handoff_exp01/pig_set.pt`](handoff_exp01/pig_set.pt) | Checkpoint của thí nghiệm EXP01 | Đối chiếu kết quả nghiên cứu, không mặc định giống model chính thức |
| [`models/pig_det.pt`](models/pig_det.pt) | Model đã có trên nhánh cũ | Legacy; không dùng thay V3 |
| `models/yolo11m.pt` | Pretrained YOLO11m | Khởi tạo khi huấn luyện lại; không phải detector lợn đã fine-tune; không được commit |

Trọng số V3 được quản lý bằng Git LFS. SHA-256 của model chính thức:

```text
cc7fc00b71feacc429493005ea2864097d468135119aba89a3bc6e12d77cf379
```

Dung lượng chính xác theo Git LFS: 40.535.845 byte (khoảng 40,5 MB). Hash này trùng với `weight_sha256` trong provenance của các lượt đánh giá validation/test ngày 01/12. Khi tích hợp vào hệ thống chung dưới tên `pig_set.pt`, cần kiểm tra hash và thống nhất đường dẫn, không giả định các checkpoint cùng tên là giống nhau.

## 3. Cấu trúc thư mục

```text
Pig_Farm_DS_445/                 # Nhánh BaoNguyen_v2
├── configs/                     # Cấu hình V3
│   ├── train.yaml
│   └── zones.example.json
├── src/                         # V3 và các module cũ còn lưu
│   ├── common.py                # Đường dẫn, thiết bị, hash, tiện ích
│   ├── data.py                  # Audit dataset, working copy, cache
│   ├── training.py              # Huấn luyện, LR monitor, checkpoint
│   ├── evaluation.py            # IoU, matching, calibration, test
│   ├── inference.py             # Dự đoán ảnh/video, BoT-SORT
│   └── business.py              # Logic đếm, hình học, sổng chuồng V3
├── tests/
│   └── test_core.py             # Unit test V3
├── models/
│   ├── pig_set_demo.pt          # Model V3 chính thức (LFS)
│   └── pig_det.pt               # Model cũ (LFS)
├── handoff_exp01/               # Model, cấu hình, số liệu của EXP01
├── EXP01_README_with_charts/    # Báo cáo và biểu đồ EXP01
├── reports/
│   ├── training_evidence/      # Minh chứng các lần chạy, không có checkpoint
│   ├── unit_tests.txt          # Log kiểm thử V3
│   └── cli_help.txt            # Hướng dẫn CLI
├── config/                     # Legacy: cấu hình phiên bản cũ
├── scripts/                    # Legacy: script phiên bản cũ
├── pig.py                       # Entry point chính của V3
├── train_exp02.py               # Script thí nghiệm EXP02
├── requirements.txt             # Môi trường đã ghi nhận
├── review.md                    # Báo cáo cá nhân chi tiết
└── README.md                    # Tài liệu này
```

`runs/` và `cache/` được tạo trên máy khi chạy, không chứa trong bản bàn giao Git thông thường. Dataset gốc cũng không nằm trong repo. Các file thuộc `src/` ngoài sáu module V3 liệt kê ở trên có thể là mã nguồn giữ lại từ nhánh cũ. Không trộn CLI `scripts/` với `pig.py` khi chưa kiểm tra tương thích. Cấu trúc cây trên chỉ liệt kê các thành phần chính.

## 4. Dữ liệu và huấn luyện

Bộ dữ liệu PigDetect sử dụng nhãn YOLO detection, một lớp `pig` (class 0), giữ nguyên phân chia chính thức:

| Tập | Số ảnh | Số bounding box |
|---|---:|---:|
| Train | 2.431 | 33.197 |
| Validation | 250 | 3.544 |
| Test | 250 | 5.436 |
| Tổng | 2.931 | 42.177 |

Train dùng để cập nhật trọng số; validation để chọn tham số và calibration; test dùng để đánh giá sau khi khóa cấu hình. Dữ liệu được TV1 chuẩn bị, TV4 kiểm tra và sử dụng cho quy trình huấn luyện.

Nguồn dữ liệu: [PigDetect / PigTrack](https://huggingface.co/datasets/jonaden/pig-detection-and-tracking) — Henrich và cộng sự, [Benchmarking pig detection and tracking under diverse and challenging conditions](https://arxiv.org/abs/2507.16639).

### Các giai đoạn nghiên cứu

| Giai đoạn | Nội dung |
|---|---|
| V1 / V2 | Xây dựng module, kiểm thử logic và huấn luyện YOLO11l ban đầu |
| V3 / EXP01 | YOLO11m; khảo sát cache, kích thước ảnh, batch, fixed LR; thực nghiệm 30 epoch, imgsz 800, batch 4, AdamW, LR 0,0003 |
| V3 / EXP02 | Script thí nghiệm imgsz 640, batch 4, LR 0,0002 hoặc 0,0003, hỗ trợ 20–100 epoch |
| V4 | Nghiên cứu hard negatives, không có model V4 đã được nghiệm thu thay thế V3 |

Thông số EXP01 lấy từ [báo cáo EXP01](handoff_exp01/README.md). Các giá trị trong `configs/train.yaml` là cấu hình mặc định của CLI, không nhất thiết là cấu hình của checkpoint cuối. Script EXP02 hỗ trợ tới 100 epoch, không đồng nghĩa đã huấn luyện đủ 100 epoch. Không gán cấu hình của một run cho model khác nếu chưa xác minh provenance.

## 5. Kết quả đánh giá model chính thức

### 5.1. Đánh giá detection ngày 01/12/2026

Các chỉ số dưới đây lấy từ `official_ap` trong log baseline của model `pig_set_demo.pt`, không phải checkpoint EXP01 hay model YOLO11l cũ.

| Chỉ số | Validation (250 ảnh) | Test (250 ảnh) |
|---|---:|---:|
| Precision (curve) | 97,25% | 96,33% |
| Recall (curve) | 95,88% | 93,73% |
| mAP@50 | 98,83% | 98,10% |
| mAP@75 | 93,52% | 87,78% |
| mAP@50–95 | 85,18% | 76,16% |

mAP@50 trên test vượt 95%, nhưng mAP@50–95 trên test chưa đạt mục tiêu AP ≥ 80%. Chênh lệch giữa val và test cho thấy khả năng định vị hộp ở ngưỡng IoU khắt khe trên dữ liệu chưa thấy còn hạn chế. Precision/Recall từ đường cong đánh giá không đồng nhất với các chỉ số tại một confidence cố định.

### 5.2. Hai cấu hình vận hành đã chọn trên validation

Cả hai cấu hình đều dùng imgsz 640 và NMS IoU 0,60; khác nhau ở confidence. Không nhầm NMS IoU với ngưỡng IoU ghép dự đoán–nhãn khi đánh giá.

| Chỉ số trên test | Ưu tiên recall (conf 0,15) | Ưu tiên cân bằng đếm (conf 0,35) |
|---|---:|---:|
| Precision | 89,71% | 95,31% |
| Recall | 96,60% | 94,68% |
| F1 | 93,03% | 95,00% |
| MAE đếm (con/ảnh) | 1,924 | 0,968 |
| Đếm đúng tuyệt đối (ảnh) | 20,4% | 34,8% |
| Thời gian model trung bình | 28,44 ms/ảnh | 30,58 ms/ảnh |

Cấu hình 0,35 giảm đếm thừa và MAE trên test, đổi lại recall thấp hơn. Cấu hình 0,15 ưu tiên phát hiện nhiều lợn hơn nhưng precision trên test thấp hơn 90%. Thời gian model không phải FPS của toàn hệ thống. MAE trên ảnh không thay thế tỷ lệ đếm đúng theo đợt trên video.

**Minh chứng trực tiếp:**

- [Validation — summary.json](reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/summary.json) · [provenance](reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/provenance.json)
- [Test — confidence 0,15](reports/training_evidence/v4_baseline_test_20261201_194350_ee523d/summary.json) · [Test — confidence 0,35](reports/training_evidence/v4_baseline_test_20261201_195156_a01741/summary.json)
- [Cấu hình ưu tiên recall](reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/locked.json) · [Cấu hình đếm](reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/locked_counting.json)
- [Provenance test 0,35](reports/training_evidence/v4_baseline_test_20261201_195156_a01741/provenance.json)

Tên thư mục `v4_baseline_*` xuất phát từ giai đoạn chuẩn bị nghiên cứu V4, nhưng các file provenance xác nhận chúng đánh giá **trọng số V3**. Đây không phải kết quả huấn luyện V4.

### 5.3. Biểu đồ thực nghiệm EXP01

Các biểu đồ sau mô tả thí nghiệm EXP01, không được dùng thay số liệu đánh giá model chính thức nêu trên.

![Training loss EXP01](handoff_exp01/charts/01_train_loss.png)

![mAP EXP01](handoff_exp01/charts/03_map.png)

Xem thêm [báo cáo và biểu đồ EXP01](handoff_exp01/README.md) và [toàn bộ minh chứng huấn luyện](reports/training_evidence/).

## 6. Cài đặt và chạy nhanh

### 6.1. Clone đúng nhánh và tải Git LFS

Cài Git và Git LFS trước khi clone (macOS có Homebrew: `brew install git-lfs`). Cần có quyền truy cập repo nếu repo ở chế độ riêng tư.

```bash
git lfs install
git clone --single-branch --branch BaoNguyen_v2 https://github.com/nam480728-oss/Pig_Farm_DS_445.git Pig_Det_FINAL
cd Pig_Det_FINAL
git lfs pull
git lfs ls-files
```

Nếu đã clone repo, chuyển đúng nhánh cá nhân trong một working tree sạch rồi `git pull --ff-only` và `git lfs pull`. Không cần merge vào `main` để chạy module.

Kiểm tra model thực tế đã tải, không phải file pointer Git LFS:

```bash
ls -lh models/pig_set_demo.pt
shasum -a 256 models/pig_set_demo.pt
```

So sánh với hash ở mục 2 (Linux có thể dùng `sha256sum`).

### 6.2. Môi trường Python

Môi trường ghi nhận của EXP01: Mac Apple M5, Python 3.14.7, PyTorch 2.15.0, Ultralytics 8.4.48, MPS. `requirements.txt` lưu các phiên bản đã sử dụng, không bảo đảm mọi wheel đều có sẵn trên máy hoặc hệ điều hành khác. CLI V3 kiểm tra chính xác Ultralytics 8.4.48 và chỉ hỗ trợ `mps` hoặc `cpu`.

Nếu đã có môi trường gốc:

```bash
conda activate pig_v3
python --version
python -m pip check
python pig.py --device mps doctor
```

Nếu cài trên máy mới, tạo môi trường Conda riêng (ví dụ Python 3.14 nếu các gói tương thích), kiểm tra khả năng cài rồi mới dùng:

```bash
conda create -n pig_v3 python=3.14 pip -y
conda activate pig_v3
python -m pip install -r requirements.txt
python -m pip check
python pig.py --device cpu doctor
```

Không coi các lệnh trên là xác nhận cài đặt thành công trên mọi nền tảng. Nếu pip không tìm thấy bản tương ứng, cần thiết lập lại tổ hợp Python/PyTorch phù hợp và kiểm thử; không tự thay đổi môi trường gốc đang hoạt động. Trên Mac có MPS, dùng `--device mps`. Windows/Linux có thể dùng CPU để debug; CUDA không được hỗ trợ trực tiếp bởi CLI V3 hiện tại.

### 6.3. Nhận diện ảnh — không cần dataset huấn luyện

Thay `test.jpg` bằng ảnh thật trên máy. Ví dụ sử dụng cấu hình đếm đã khóa trên validation:

```bash
python pig.py --device mps predict \
  --weights models/pig_set_demo.pt \
  --source test.jpg \
  --inference reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/locked_counting.json
```

Có thể đổi `--device mps` thành `--device cpu`. Cấu hình JSON được CLI kiểm tra hash để tránh áp nhầm cho checkpoint khác. Hoặc đặt thủ công `--imgsz 640 --conf 0.35 --iou 0.60` thay cho `--inference`.

Kết quả: `runs/predict_*/images/` và `runs/predict_*/detections.json` (số detection, bbox gốc, bbox mở rộng và confidence).

### 6.4. Demo đếm và sổng chuồng trên video

Tạo bản sao cấu hình mẫu, chỉnh vùng chuồng và số lợn đăng ký cho video thực tế:

```bash
cp configs/zones.example.json configs/zones.local.json
```

Ví dụ cấu trúc JSON:

```json
{
  "pen_id": "O01",
  "registered_count": 23,
  "polygon_normalized": [[0.05, 0.08], [0.68, 0.08], [0.68, 0.90], [0.05, 0.90]],
  "hold_seconds": 5,
  "cooldown_seconds": 300,
  "max_gap_seconds": 1
}
```

Đây chỉ là ROI mẫu. Tọa độ được chuẩn hóa theo chiều rộng/cao ảnh (0–1); phải chỉnh cho đúng ô chuồng. Polygon phải đơn, có diện tích và không tự cắt.

```bash
python pig.py --device mps video \
  --weights models/pig_set_demo.pt \
  --source demo.mp4 \
  --zones configs/zones.local.json \
  --inference reports/training_evidence/v4_baseline_val_20261201_193724_589cb7/locked_counting.json
```

Kết quả nằm trong `runs/video_*/`: `annotated.mp4`, `frames.jsonl`, `events.jsonl`, ảnh sự kiện và `video_summary.json`. Video summary được đánh dấu `DEMO_ONLY`. Thời gian sự kiện là giây video, không phải timestamp thực để ghi thẳng vào cơ sở dữ liệu production.

## 7. Chạy lại quy trình nghiên cứu (tùy chọn)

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

## 8. Logic nghiệp vụ V3

- **Bounding box:** `bbox_raw` là hộp dự đoán; `bbox_expanded` tăng tổng chiều rộng/cao 12% quanh tâm và cắt theo biên ảnh, phục vụ khâu crop. Logic vùng sử dụng hộp gốc.
- **Đếm lợn:** đếm theo tâm bbox trong polygon. Mỗi giây giữ mức đếm nhỏ nhất quan sát trong giây đó; kết luận lấy giá trị lớn nhất trong các cửa sổ gồm 5 giây liên tiếp có dữ liệu. Đợt mặc định 900 giây, recount 120 giây, yêu cầu tối thiểu 80% số giây có dữ liệu; có trạng thái thiếu dữ liệu và nghi đếm thừa.
- **Sổng chuồng:** BoT-SORT cung cấp ID ngắn hạn. Track phải từng được quan sát nằm hoàn toàn trong vùng, sau đó toàn bộ bbox ra ngoài liên tục ít nhất 5 giây. Chạm/cắt biên không tính là đã thoát. Mất quan sát hoặc gap quá giới hạn đặt lại bộ đếm thời gian xác nhận. Cooldown 300 giây theo track; track mất sau khi đã thoát được ghi nhận riêng.
- **Tích hợp:** JSONL trong demo là dữ liệu chẩn đoán. Cần thống nhất schema sự kiện, thời gian thực, mức độ cảnh báo và ownership nhiều ô với pipeline chung trước khi triển khai.

## 9. Kiểm thử và giới hạn

Chạy kiểm thử V3 từ thư mục gốc:

```bash
python -m unittest discover -s tests -v
```

Log [`reports/unit_tests.txt`](reports/unit_tests.txt) ghi nhận **24 test PASS** trên môi trường V3 lúc lập log, bao gồm audit nhãn, IoU/matching, geometry, logic sổng chuồng, đếm và learning rate. Kết quả 45/45 của snapshot V2 được trình bày riêng trong `review.md`, không phải số test của V3 hiện tại. Chưa chạy lại bộ test trên bản hợp nhất FINAL trong lượt viết README này.

Các báo cáo đánh giá ngày 01/12 ghi `farm_validation: NOT_RUN`. Vì vậy:

- Chưa xác nhận độ chính xác đếm theo đợt hoặc precision/recall cảnh báo sổng chuồng trên video trang trại thật.
- Lợn chen chúc, vật thể nhỏ, ánh sáng và góc camera khác dữ liệu train có thể ảnh hưởng đến kết quả.
- Track ID có thể thay đổi khi che khuất; không phải nhận dạng cá thể dài hạn.
- Chưa xác nhận hiệu năng toàn bộ pipeline cân nặng/webapp và khả năng tương thích của toàn bộ mã nguồn Legacy sau khi hợp nhất.
- V4 chưa có kết quả model được nghiệm thu; không dùng nghiên cứu hard negatives để tuyên bố đã cải thiện độ chính xác.

## 10. Tài liệu bàn giao và quy ước Git

| Tài liệu | Mục đích |
|---|---|
| [review.md](review.md) | Báo cáo đóng góp cá nhân, lý thuyết, khó khăn, kết quả, câu hỏi bảo vệ |
| [EXP01 README](handoff_exp01/README.md) | Phân tích chi tiết thí nghiệm EXP01 |
| [Training evidence](reports/training_evidence/) | CSV, JSON, cấu hình, biểu đồ và minh chứng các run |
| [CLI help](reports/cli_help.txt) | Cú pháp các subcommand |
| [Unit tests](reports/unit_tests.txt) | Log kiểm thử V3 |

Nhánh bàn giao là `BaoNguyen_v2`; không push đè `main`. Không đưa dataset gốc, cache hay toàn bộ checkpoint của `runs/` vào Git. Model chính thức dùng Git LFS; khi thay đổi model phải cập nhật SHA-256, provenance, báo cáo và cấu hình inference tương ứng. Các thành viên nên feedback trên đúng nhánh, nêu rõ file, bước tái hiện và lỗi quan sát được.

---

**Tài liệu tham khảo kỹ thuật:** [Ultralytics YOLO11](https://docs.ultralytics.com/models/yolo11/) · [Ultralytics tracking](https://docs.ultralytics.com/modes/track/) · [PigDetect / PigTrack](https://arxiv.org/abs/2507.16639).
