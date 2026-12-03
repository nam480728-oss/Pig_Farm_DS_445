# Pig Monitor V3.1 — ROI Testing Lab

## 1. Cài đặt không ghi đè V3

Giải nén ZIP tại thư mục `Pig_Det_FINAL/`. Gói này thêm `demo_v31/` và tài liệu này; không chứa model, không sửa `src/`, `demo/` hay dataset. Phụ thuộc `src/business.py` và `src/common.py` hiện tại. Dùng môi trường Conda `pig_v3` đã chạy được V3.

```bash
cd "$HOME/Documents/ĐACN/Pig_Det_FINAL"
conda activate pig_v3
python demo_v31/app.py
```

Mở http://127.0.0.1:8766. Cổng 8765 của demo cũ không thay đổi. Nên dừng inference cũ trước để tránh tranh chấp GPU. Chọn video (tự upload); vẽ polygon bằng click các đỉnh theo chu vi. Nhập số lợn đăng ký thực tế. Chọn demo 8s/5s cho video ngắn, 15s/10s cho video dài hơn, hoặc chuẩn 900s/120s. Bấm Bắt đầu. Khi hoàn tất, chọn “Về ảnh đầu / sửa ROI” để chỉnh vùng hoặc chạy lại. Video upload được giữ trong `runs/demo_v31_upload_*` để so sánh, không tự xóa. Xóa thủ công nếu cần giải phóng ổ đĩa sau khi sao lưu minh chứng.

## 2. Mô hình và tham số

- `models/pig_set_demo.pt`: V3, một lớp pig, kiểm tra SHA-256 theo log 01/12/2026. Không train hay thay đổi weights.
- Người: YOLO11n COCO, class 0 person. Nếu có `models/yolo11n.pt` dùng file đó, nếu không Ultralytics sẽ thử tải `yolo11n.pt` lần đầu. Cần mạng lần đầu hoặc chuẩn bị file trước. Có thể tắt nhận diện người nếu chỉ kiểm thử lợn. Không nhận diện danh tính người.
- Baseline: imgsz 640, conf .35, NMS .60, CLAHE tắt, lọc hộp lồng tắt, min/max diện tích 0/100%. Các cấu hình khác chỉ là ứng viên thử nghiệm.
- Không BoT-SORT/ID. Hai lượt inference khi bật người, có thể chậm hơn. MPS hoặc CPU; không tự chuyển thiết bị.
- Cấu hình kích thước áp dụng trên diện tích hộp gốc / diện tích ảnh gốc × 100%. Không coi hộp nhỏ là sai mặc định. Bộ lọc hộp lồng chỉ loại hộp nhỏ hơn ≤65% hộp lớn, nằm trong ≥90% diện tích hộp nhỏ, confidence thấp hơn ít nhất .10; có thể loại nhầm lợn thật bị che khuất.
- Theo `report.docx` của nhóm, bước xử lý phía sau dùng khung rộng 960 px và crop hộp nới 12%. Hộp nới 12% cả chiều rộng lẫn cao, mỗi phía 6%, cắt tại biên ảnh. Demo xuất cả `bbox_raw` và `bbox_expanded` trong detections.jsonl; bật hiển thị hộp mở rộng để xem. Tọa độ đầu ra là pixel ảnh gốc, chưa resize rộng 960: module downstream phải đổi tỷ lệ trước crop nếu cần. `imgsz=960` của YOLO không đồng nghĩa resize chiều rộng 960 cho downstream.

## 3. Đếm và cảnh báo

Đếm trong ROI bằng tâm hộp gốc; hộp chạm biên được thống kê riêng (có thể trùng nhóm trong ROI). Ngoài ROI là hộp hoàn toàn không giao polygon. Hệ thống suy luận toàn ảnh camera, không cắt sát chuồng. Cảnh báo `pig_outside_roi` khi có ít nhất một hộp ngoài ROI liên tục ≥5 giây video; khoảng gián đoạn >1 giây reset xác nhận. Nhắc lại sau 300 giây nếu tình trạng tiếp tục. Không xác định cá thể vừa thoát khỏi chuồng, không khẳng định lợn thuộc ô nào. Không nhìn thấy ngoài ROI nữa cũng không chứng minh lợn đã trở về. Dùng camera cố định; nếu camera di chuyển phải chỉnh lại vùng.

Kiểm kê lấy giá trị lớn nhất trong các giá trị nhỏ nhất của cửa sổ 5 giây, yêu cầu ≥80% số giây có mẫu. Đợt thiếu sẽ đếm lại. Video ngắn hơn đợt đếm không có kết luận kiểm kê. `stable_preview` chỉ là số tạm tính. Số đăng ký không phải ground truth từng frame.

## 4. So sánh nhanh trên cùng video

```bash
python demo_v31/compare.py --video "/duong/dan/video.mov" --samples 5
```

Có 8 cấu hình, cùng các frame, không tracking. Kết quả `runs/v31_compare_*`: ảnh gốc, ảnh dự đoán, `counts.csv`, `summary.csv`, `truth_template.csv`. Đếm thủ công số lợn **nhìn thấy** trong từng ảnh raw, điền cột count trong truth_template.csv. Dùng chính video đó và chạy lại:

```bash
python demo_v31/compare.py --video "/duong/dan/video.mov" --truth "runs/v31_compare_.../truth_template.csv"
```

MAE/RMSE chỉ tính trên frame có nhãn count thủ công. Chưa tính AP, TP/FP/FN vì cần nhãn bounding box một-một. Không xếp hạng dựa vào số bbox khi thiếu ground truth. Giữ riêng video chọn cấu hình và video đánh giá cuối để tránh test leakage.

## 5. Hướng nghiên cứu fine-tune (tạm dừng, chưa train)

Dùng ảnh raw từ các video có góc gần, xa, tối, nhiều lợn, cửa sổ/máng ăn. Gán một hộp cho mỗi lợn nhìn thấy theo quy ước dataset; không gán hộp cho nền hoặc từng bộ phận riêng. Ảnh không có lợn mới được dùng nhãn rỗng. Kiểm tra nhãn bằng mắt. Chia theo camera/video, không chia ngẫu nhiên các frame liền kề. Giữ test PigDetect cũ và một test ngoài thực tế độc lập; không dùng ảnh test để train. Sau khi đủ nhãn, mới tạo bản fine-tune riêng từ checkpoint V3, không ghi đè baseline. Nếu muốn model hai lớp cần nhãn đầy đủ pig và person; hiện dùng hai model tách biệt.

## 6. Kiểm thử và đầu ra

```bash
python -m unittest discover -s demo_v31 -p 'test_app.py' -v
```

Đã kiểm tra Python/JS syntax và 7 unit/HTTP tests (video tổng hợp, mock YOLO, logic vùng giả lập, logic hold/count thật). Ngày 03/12 đã chạy trên trình duyệt Mac M5 và quan sát đồng thời bbox lợn/người. Chưa nghiệm thu cảnh báo ngoài ROI, xuất video thực tế, độ chính xác đếm và AP người. Commit mã nguồn V3.1 `12abc18` đã push lên `BaoNguyen_v2`. Tính năng xuất MP4 tùy chọn, không giữ âm thanh nguồn; ghi frame theo FPS danh nghĩa, video VFR có thể không giữ chính xác timing gốc. Kết quả dưới `runs/demo_v31_*` gồm CSV, bbox JSONL, event JSONL, ảnh minh chứng, summary/settings JSON, MP4 nếu bật. Giao diện một ROI; đa ROI và so sánh nhiều cấu hình trực tiếp trên UI chưa triển khai (dùng compare.py).
