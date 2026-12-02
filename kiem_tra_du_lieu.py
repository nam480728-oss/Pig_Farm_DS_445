from pathlib import Path

def check_pig_det():
    print("=== KIỂM TRA DỮ LIỆU PIG_DET ===")
    base_dir = Path("data/processed/pig_det")
    splits = ["train", "val", "test"]
    sets = {}

    for split in splits:
        img_files = set(f.name for f in (base_dir / "images" / split).glob("*.*"))
        lbl_files = set(f.stem for f in (base_dir / "labels" / split).glob("*.txt"))
        sets[split] = img_files
        
        box_count = 0
        for lbl in (base_dir / "labels" / split).glob("*.txt"):
            with open(lbl, "r") as f:
                box_count += len([line for line in f if line.strip()])

        print(f"Tập {split.upper()}: {len(img_files)} ảnh | {len(lbl_files)} file nhãn | {box_count} Bounding Boxes.")

    # Kiểm tra trùng lặp giữa các tập
    train_val_overlap = sets["train"].intersection(sets["val"])
    train_test_overlap = sets["train"].intersection(sets["test"])
    print(f"Trùng lặp Train-Val: {len(train_val_overlap)} ảnh.")
    print(f"Trùng lặp Train-Test: {len(train_test_overlap)} ảnh.")

def check_pig_seg():
    print("\n=== KIỂM TRA DỮ LIỆU PIG_SEG ===")
    base_dir = Path("data/processed/pig_seg")
    for split in ["train", "val"]:
        img_count = len(list((base_dir / "images" / split).glob("*.*")))
        lbl_count = len(list((base_dir / "labels" / split).glob("*.txt")))
        print(f"Tập {split.upper()}: {img_count} ảnh | {lbl_count} file nhãn YOLO-seg.")

if __name__ == "__main__":
    check_pig_det()
    check_pig_seg()