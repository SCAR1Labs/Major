import collections
import csv
import hashlib
import io
import os
import random
import re
import shutil
import time
import warnings
import zipfile
from PIL import Image, ImageOps

warnings.filterwarnings("ignore")

DL = r"C:\Users\lenovo\Downloads"
Z_V1 = os.path.join(DL, "FOOD-INGREDIENTS dataset.v1i.yolo26.zip")
Z_V2 = os.path.join(DL, "Fruits and vegetables.v2i.yolo26.zip")
Z_MIX = os.path.join(DL, "yolo_mixed_images.zip")
Z_MIX_BACKUP = os.path.join(DL, "yolo_mixed_images_orig_backup.zip")
Z_CLS113 = os.path.join(DL, "ingredients", "Combined Recipe Ingredients Dataset.zip")

SEED = 42
MIN_BOX_SIZE = 0.005  # drop tiny degenerate boxes (<0.5% of image width/height)
MAX_SIDE = 1280       # keep images crisp for YOLO without bloating archive

# Visually verified keep-list (287 raw multi-ingredient photos from yolo_mixed_images.zip)
MIXED_KEEP_NUMS = sorted({
    # s_01
    1, 2, 6, 9, 11, 14, 15, 19, 21, 22, 23, 24, 25, 26, 27, 28, 30, 32, 33, 38, 39, 40, 43, 45,
    # s_02
    50, 51, 54, 56, 79, 83, 85, 91, 96,
    # s_03
    101, 122, 127, 136, 138, 141, 142, 144,
    # s_04
    149, 154, 155, 158, 164, 180, 181, 186, 190,
    # s_05 (0215 excluded - exact MD5 overlap with dill leaves in 113-class zip)
    218, 219, 230, 240,
    # s_06
    243, 245, 247, 252, 253, 255, 256, 257, 260, 261, 263, 264, 265, 267, 268, 269, 270, 276, 278, 280, 281, 282, 283, 284, 285, 286, 287, 288,
    # s_07
    289, 290, 291, 292, 293, 295, 297, 298, 299, 300, 301, 302, 303, 304, 306, 308, 309, 313, 314, 327,
    # s_08
    340, 349, 351, 352, 356, 357, 360, 361, 366, 367, 368, 371, 373, 374, 376, 379, 380, 381, 382, 383,
    # s_09 (0416 excluded - visual duplicate of 0414)
    385, 386, 387, 388, 389, 390, 391, 392, 393, 395, 396, 397, 398, 400, 402, 405, 406, 407, 408, 409, 410, 412, 413, 414, 417, 418, 419, 421, 422, 423, 424, 425, 426, 428, 432,
    # s_10
    433, 434, 435, 440, 442, 444, 451, 453, 457, 458, 463,
    # s_11
    483, 485, 486, 492, 519, 523,
    # s_12
    532, 536, 538, 546, 558, 563, 564, 565, 566, 570, 571, 572, 573, 575,
    # s_13
    578, 583, 593, 594, 609, 615,
    # s_14
    629, 638, 642, 643, 644, 647, 648, 649, 652,
    # s_15
    675, 679, 682, 686, 690, 695, 698, 701, 703, 704, 706, 708, 712, 715,
    # s_16
    726, 728, 732, 734, 755, 763,
    # s_17
    770, 772, 776,
    # s_18
    829, 841, 842, 843, 844, 846, 847, 848, 849, 856, 858, 860,
    # s_19
    873, 874, 877, 881, 884, 886, 887, 888, 889, 892, 894, 898, 901, 910,
    # s_20
    917, 918, 920, 926, 936, 938, 943, 944, 948, 950,
    # s_21
    964, 980, 983, 984, 989, 992, 993, 995, 997, 1000, 1001, 1004, 1005, 1006, 1007,
    # s_22
    1010, 1012, 1014, 1017, 1018, 1020, 1028, 1035, 1038, 1040,
})
assert 215 not in MIXED_KEEP_NUMS and 416 not in MIXED_KEEP_NUMS

# Verified mappings -> our standardized 113 class names (lowercase spaces, NO underscores)
MAP_V1 = {
    "Apple": "apple",
    "Avocado": "avocado",
    "Banana": "banana",
    "Beans": "green beans",
    "Beaten Rice -Chiura-": "poha",
    "Beetroot": "beetroot",
    "Bitter Gourd": "bitter gourd",
    "Bottle Gourd -Lauka-": "bottle gourd",
    "Bread": "bread",
    "Brinjal": "brinjal",
    "Broccoli": "broccoli",
    "Cabbage": "cabbage",
    "Capsicum": "capsicum",
    "Carrot": "carrot",
    "Cauliflower": "cauliflower",
    "Chicken": "chicken",
    "Chickpeas": "chickpeas",
    "Coriander -Dhaniya-": "coriander leaves",
    "Corn": "corn",
    "Cucumber": "cucumber",
    "Egg": "egg",
    "Fish": "fish",
    "Garlic": "garlic",
    "Ginger": "ginger",
    "Green Brinjal": "brinjal",
    "Green Mint -Pudina-": "mint leaves",
    "Jack Fruit": "raw jackfruit",
    "Lemon -Nimbu-": "lemon",
    "Lime -Kagati-": "lemon",
    "Moringa Leaves -Sajyun ko Munta-": "drumstick leaves",
    "Mushroom": "mushroom",
    "Mutton": "mutton",
    "Onion": "onion",
    "Onion Leaves": "spring onion",
    "Orange": "orange",
    "Palak -Indian Spinach-": "spinach",
    "Palungo -Nepali Spinach-": "spinach",
    "Paneer": "paneer",
    "Papaya": "papaya",
    "Potato": "potato",
    "Pumpkin -Farsi-": "pumpkin",
    "Radish": "radish",
    "Rice -Chamal-": "rice",
    "Sajjyun -Moringa Drumsticks-": "drumstick",
    "Strawberry": "strawberry",
    "Sweet Potato -Suthuni-": "sweet potato",
    "Taro Root-Pidalu-": "colocasia",
    "Tomato": "tomato",
    "Turnip": "turnip",
    "Water Melon": "watermelon",
}

MAP_V2 = {
    "apple": "apple",
    "avocado": "avocado",
    "banana": "banana",
    "beet": "beetroot",
    "bell pepper": "capsicum",
    "bitter gourd": "bitter gourd",
    "broccoli": "broccoli",
    "cabbage": "cabbage",
    "carrot": "carrot",
    "cauliflower": "cauliflower",
    "corn": "corn",
    "cucumber": "cucumber",
    "custard apple": "custard apple",
    "eggplant": "brinjal",
    "fig": "fig",
    "garlic": "garlic",
    "grape": "grapes",
    "hot pepper": "red chilli",
    "kiwi": "kiwi",
    "lemon": "lemon",
    "mango": "mango",
    "onion": "onion",
    "orange": "orange",
    "papaya": "papaya",
    "pineapple": "pineapple",
    "pomegranate": "pomegranate",
    "potato": "potato",
    "pumpkin": "pumpkin",
    "radish": "radish",
    "strawberry": "strawberry",
    "tomato": "tomato",
    "turnip": "turnip",
    "watermelon": "watermelon",
}


def parse_yaml_names(text):
    m = re.search(r"names:\s*\[(.*?)\]", text, re.S)
    if m:
        return [a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", m.group(1))]
    raise RuntimeError("Could not parse class names from data.yaml")


def base_stem(fn):
    return os.path.splitext(os.path.basename(fn))[0].split(".rf.")[0]


def clamp01(v):
    return max(0.0, min(1.0, v))


def convert_label_lines(raw_text, cid_to_target):
    """Returns (list_of_(target_name, cx, cy, w, h), n_poly_converted, n_dropped_small)."""
    boxes = []
    n_poly = 0
    n_small = 0
    for line in raw_text.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        cid = int(float(parts[0]))
        tname = cid_to_target.get(cid)
        if not tname:
            continue
        if len(parts) == 5:
            cx, cy, bw, bh = map(float, parts[1:5])
            x1 = clamp01(cx - bw / 2.0)
            y1 = clamp01(cy - bh / 2.0)
            x2 = clamp01(cx + bw / 2.0)
            y2 = clamp01(cy + bh / 2.0)
        else:
            coords = list(map(float, parts[1:]))
            if len(coords) < 6 or len(coords) % 2 != 0:
                continue
            xs = [clamp01(x) for x in coords[0::2]]
            ys = [clamp01(y) for y in coords[1::2]]
            x1, x2 = min(xs), max(xs)
            y1, y2 = min(ys), max(ys)
            n_poly += 1
        bw = x2 - x1
        bh = y2 - y1
        if bw < MIN_BOX_SIZE or bh < MIN_BOX_SIZE:
            n_small += 1
            continue
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        boxes.append((tname, cx, cy, bw, bh))
    return boxes, n_poly, n_small


def select_best_unique_items(zip_path, mapping, source_tag):
    """Pick 1 best uncorrupted copy per unique .rf. base stem (most valid kept boxes)."""
    items = []
    total_rf_files = 0
    dropped_no_kept_cls = 0
    poly_total = 0
    small_total = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        names_set = set(zf.namelist())
        yml = [n for n in names_set if n.endswith("data.yaml")][0]
        rf_names = parse_yaml_names(zf.read(yml).decode("utf-8", errors="replace"))
        cid_to_target = {i: mapping[nm] for i, nm in enumerate(rf_names) if nm in mapping}

        lbl_files = sorted(
            n for n in names_set
            if n.endswith(".txt") and "README" not in n and "/labels/" in n.replace("\\", "/")
        )
        total_rf_files = len(lbl_files)

        by_stem = collections.defaultdict(list)
        for lf in lbl_files:
            by_stem[base_stem(lf)].append(lf)

        for st, lfs in sorted(by_stem.items()):
            best = None
            best_score = (-1, -1, "")
            for lf in sorted(lfs):
                txt = zf.read(lf).decode("utf-8", errors="ignore")
                boxes, npoly, nsmall = convert_label_lines(txt, cid_to_target)
                if not boxes:
                    continue
                ip_base = lf.replace("\\", "/").replace("/labels/", "/images/").rsplit(".", 1)[0]
                img_entry = None
                for ext in (".jpg", ".jpeg", ".png", ".webp"):
                    cand = ip_base + ext
                    if cand in names_set:
                        img_entry = cand
                        break
                if not img_entry:
                    continue
                score = (len(boxes), zf.getinfo(img_entry).file_size, -len(lf))
                if score > best_score:
                    best_score = score
                    best = (img_entry, lf, boxes, npoly, nsmall)

            if best is None:
                dropped_no_kept_cls += 1
                continue
            img_entry, lf, boxes, npoly, nsmall = best
            poly_total += npoly
            small_total += nsmall
            items.append({
                "source": source_tag,
                "zip_path": zip_path,
                "img_entry": img_entry,
                "stem": st,
                "boxes": boxes,
            })

    print(
        f"[{source_tag}] rf_files={total_rf_files}, unique_stems={len(by_stem)}, "
        f"kept_unique={len(items)}, dropped_no_matching_cls={dropped_no_kept_cls}, "
        f"polys_converted={poly_total}, tiny_boxes_dropped={small_total}",
        flush=True,
    )
    return items


def main():
    t0 = time.time()
    rng = random.Random(SEED)

    # 1. Verify our target mapping vocabulary matches the 113-class zip strictly
    with zipfile.ZipFile(Z_CLS113, "r") as zf:
        valid_113 = sorted({
            n.replace("\\", "/").split("/")[2]
            for n in zf.namelist()
            if n.replace("\\", "/").startswith("Combined Recipe Ingredients Dataset/train/")
            and len(n.replace("\\", "/").split("/")) == 4
        })
    assert len(valid_113) == 113
    bad_v1 = set(MAP_V1.values()) - set(valid_113)
    bad_v2 = set(MAP_V2.values()) - set(valid_113)
    assert not bad_v1 and not bad_v2, f"Unrecognized targets: {bad_v1} | {bad_v2}"

    # 2. Extract best unique base items from v1i and v2i (skip v4i: 100% duplicate stems of v1i)
    items_v1 = select_best_unique_items(Z_V1, MAP_V1, "v1i")
    items_v2 = select_best_unique_items(Z_V2, MAP_V2, "v2i")

    # 3. Backup original yolo_mixed_images.zip BEFORE touching it
    if not os.path.exists(Z_MIX_BACKUP):
        print(f"\nBacking up original yolo_mixed_images.zip -> {os.path.basename(Z_MIX_BACKUP)} ...", flush=True)
        shutil.copy2(Z_MIX, Z_MIX_BACKUP)
    else:
        print(f"\nBackup already exists: {os.path.basename(Z_MIX_BACKUP)}", flush=True)

    # 4. Read & validate all labeled images + dedup by MD5 across v1i and v2i
    print("\nValidating, resizing (max 1280px), and MD5-deduplicating labeled images...", flush=True)
    global_md5 = set()
    corrupt_dropped = 0
    md5_dup_dropped = 0
    clean_items = []
    # Also prepare scratch output dir
    stage_dir = r"C:\Users\lenovo\.gemini\antigravity\brain\ae66ec73-1eba-4136-b402-6cfed8c9795a\scratch\unified_yolo_build"
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir)
    root_dir = os.path.join(stage_dir, "yolo_mixed_images")
    for sp in ("train", "val", "test"):
        os.makedirs(os.path.join(root_dir, "labeled_yolo", "images", sp), exist_ok=True)
        os.makedirs(os.path.join(root_dir, "labeled_yolo", "labels", sp), exist_ok=True)
    os.makedirs(os.path.join(root_dir, "unlabeled_raw_mixed", "images"), exist_ok=True)

    raw_cache_bytes = {}  # keep temp paths on disk instead of RAM!
    tmp_img_dir = os.path.join(stage_dir, "_tmp_imgs")
    os.makedirs(tmp_img_dir, exist_ok=True)

    with zipfile.ZipFile(Z_V1, "r") as z1, zipfile.ZipFile(Z_V2, "r") as z2:
        zmap = {Z_V1: z1, Z_V2: z2}
        # Process v1i first (South Asian core), then v2i
        for idx, it in enumerate(items_v1 + items_v2, 1):
            raw = zmap[it["zip_path"]].read(it["img_entry"])
            raw_md5 = hashlib.md5(raw).hexdigest()
            if raw_md5 in global_md5:
                md5_dup_dropped += 1
                continue
            try:
                with Image.open(io.BytesIO(raw)) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    w, h = im.size
                    if w < 100 or h < 100:
                        corrupt_dropped += 1
                        continue
                    if max(w, h) > MAX_SIDE:
                        sc = MAX_SIDE / float(max(w, h))
                        im = im.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, format="JPEG", quality=92, optimize=True)
                    out_bytes = buf.getvalue()
            except Exception:
                corrupt_dropped += 1
                continue

            out_md5 = hashlib.md5(out_bytes).hexdigest()
            if out_md5 in global_md5:
                md5_dup_dropped += 1
                continue
            global_md5.add(raw_md5)
            global_md5.add(out_md5)

            tmp_fp = os.path.join(tmp_img_dir, f"{len(clean_items)+1:05d}.jpg")
            with open(tmp_fp, "wb") as f:
                f.write(out_bytes)

            it["tmp_fp"] = tmp_fp
            it["md5"] = out_md5
            clean_items.append(it)
            if idx % 1000 == 0:
                print(f"  processed {idx}/{len(items_v1)+len(items_v2)} | kept={len(clean_items)} | md5_dups={md5_dup_dropped}", flush=True)

    print(f"Labeled clean unique images: {len(clean_items)} (md5_dups_dropped={md5_dup_dropped}, corrupt_or_tiny={corrupt_dropped})", flush=True)

    # 5. Build contiguous class list (only classes with >= 1 valid box)
    cls_box_total = collections.Counter()
    cls_img_total = collections.Counter()
    for it in clean_items:
        seen = set()
        for tname, *_ in it["boxes"]:
            cls_box_total[tname] += 1
            seen.add(tname)
        for tname in seen:
            cls_img_total[tname] += 1

    final_classes = sorted(cls_box_total.keys())
    cls_to_id = {c: i for i, c in enumerate(final_classes)}
    assert all("_" not in c for c in final_classes), "Underscore in class name!"
    print(f"Active labeled classes: {len(final_classes)} (out of 113 recipe classes)", flush=True)

    # 6. True Iterative Stratified 80/10/10 split at UNIQUE image level
    #    Every class (rarest -> commonest) gets its own ~80/10/10 share of unassigned images!
    rng.shuffle(clean_items)
    unassigned = set(range(len(clean_items)))
    img_present = [{b[0] for b in it["boxes"]} for it in clean_items]
    split_of = {}
    cur_tot = {"train": 0, "val": 0, "test": 0}
    cur_cls = {sp: collections.Counter() for sp in ("train", "val", "test")}

    # Process classes from rarest to commonest
    for c in sorted(final_classes, key=lambda x: (cls_img_total[x], x)):
        c_idxs = [i for i in unassigned if c in img_present[i]]
        if not c_idxs:
            continue
        rng.shuffle(c_idxs)
        # How many of class c are already in each split (from rarer multi-label images)?
        already_tr = cur_cls["train"][c]
        already_va = cur_cls["val"][c]
        already_te = cur_cls["test"][c]
        tot_c = cls_img_total[c]

        if tot_c < 5:
            # Tiny classes (1-4 images): put all into train so model learns them
            need_va = 0
            need_te = 0
        else:
            tgt_va = max(1, round(tot_c * 0.10))
            tgt_te = max(1, round(tot_c * 0.10))
            need_va = max(0, tgt_va - already_va)
            need_te = max(0, tgt_te - already_te)

        # Assign val first, then test, then train from remaining c_idxs
        for i in c_idxs:
            if need_va > 0:
                sp = "val"
                need_va -= 1
            elif need_te > 0:
                sp = "test"
                need_te -= 1
            else:
                sp = "train"
            split_of[i] = sp
            unassigned.remove(i)
            cur_tot[sp] += 1
            for pc in img_present[i]:
                cur_cls[sp][pc] += 1

    assert not unassigned, f"Leftover unassigned items: {len(unassigned)}"
    assigned = {"train": [], "val": [], "test": []}
    for i, it in enumerate(clean_items):
        assigned[split_of[i]].append(it)

    # Write labeled images + remapped YOLO bbox .txt files
    audit_rows = []
    split_box_counts = {"train": 0, "val": 0, "test": 0}
    split_src_counts = {sp: collections.Counter() for sp in ("train", "val", "test")}
    counter = 0
    for sp in ("train", "val", "test"):
        rng.shuffle(assigned[sp])
        for it in assigned[sp]:
            counter += 1
            fn_base = f"{it['source']}_{counter:05d}"
            img_dst = os.path.join(root_dir, "labeled_yolo", "images", sp, fn_base + ".jpg")
            lbl_dst = os.path.join(root_dir, "labeled_yolo", "labels", sp, fn_base + ".txt")
            shutil.move(it["tmp_fp"], img_dst)
            lines = []
            for tname, cx, cy, bw, bh in it["boxes"]:
                cid = cls_to_id[tname]
                lines.append(f"{cid} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")
                split_box_counts[sp] += 1
            with open(lbl_dst, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            split_src_counts[sp][it["source"]] += 1

    shutil.rmtree(tmp_img_dir)

    # 7. Write data.yaml
    data_yaml_path = os.path.join(root_dir, "labeled_yolo", "data.yaml")
    with open(data_yaml_path, "w", encoding="utf-8") as f:
        f.write("# Unified Indian Recipe Ingredients — Labeled Multi-Object YOLO Dataset\n")
        f.write("# Sources: FOOD-INGREDIENTS v1i (South Asian, deduplicated) + Fruits & Vegetables v2i (filtered, deduplicated)\n")
        f.write("# Note: v4i excluded (100% duplicate base stems of v1i). Polygons converted to bounding boxes.\n\n")
        f.write("path: .\n")
        f.write("train: images/train\n")
        f.write("val: images/val\n")
        f.write("test: images/test\n\n")
        f.write(f"nc: {len(final_classes)}\n")
        f.write("names:\n")
        for i, c in enumerate(final_classes):
            f.write(f"  {i}: {c}\n")

    # 8. Filter & copy the 287 visually verified raw multi-ingredient photos from backup zip
    print("\nCopying 287 visually verified unlabeled raw mixed images...", flush=True)
    kept_unlabeled_manifest = []
    unlabeled_dup_skip = 0
    with zipfile.ZipFile(Z_MIX_BACKUP, "r") as zb:
        rows = list(csv.DictReader(io.StringIO(zb.read("yolo_mixed_images/manifest.csv").decode("utf-8"))))
        keep_set = set(MIXED_KEEP_NUMS)
        out_idx = 0
        for r in sorted(rows, key=lambda x: x["file"]):
            num = int(r["file"].replace("images/mixed", "").replace(".jpg", ""))
            if num not in keep_set:
                continue
            raw = zb.read("yolo_mixed_images/" + r["file"])
            m = hashlib.md5(raw).hexdigest()
            if m in global_md5:
                unlabeled_dup_skip += 1
                continue
            global_md5.add(m)
            out_idx += 1
            new_fn = f"rawmix{out_idx:04d}.jpg"
            dst = os.path.join(root_dir, "unlabeled_raw_mixed", "images", new_fn)
            with open(dst, "wb") as f:
                f.write(raw)
            kept_unlabeled_manifest.append({
                "file": f"images/{new_fn}",
                "original_file": r["file"],
                "query": r["query"],
                "width": r["width"],
                "height": r["height"],
                "source_kind": r["source_kind"],
                "url": r["url"],
            })

    with open(os.path.join(root_dir, "unlabeled_raw_mixed", "manifest.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "original_file", "query", "width", "height", "source_kind", "url"])
        w.writeheader()
        w.writerows(kept_unlabeled_manifest)

    print(f"Unlabeled raw mixed kept: {len(kept_unlabeled_manifest)} (skipped {unlabeled_dup_skip} MD5 overlaps w/ labeled set)", flush=True)

    # 9. Write audit_report.csv
    cls_src_imgs = {c: collections.Counter() for c in final_classes}
    for sp in ("train", "val", "test"):
        for it in assigned[sp]:
            for c in {b[0] for b in it["boxes"]}:
                cls_src_imgs[c][it["source"]] += 1

    with open(os.path.join(root_dir, "audit_report.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["class_id", "class_name", "v1i_imgs", "v2i_imgs", "train_imgs", "val_imgs", "test_imgs", "total_imgs", "total_boxes"])
        for cid, c in enumerate(final_classes):
            w.writerow([
                cid, c,
                cls_src_imgs[c]["v1i"], cls_src_imgs[c]["v2i"],
                cur_cls["train"][c], cur_cls["val"][c], cur_cls["test"][c],
                cls_img_total[c], cls_box_total[c],
            ])

    # 10. Write README.md
    total_labeled = len(clean_items)
    total_boxes = sum(split_box_counts.values())
    missing_from_rf = sorted(set(valid_113) - set(final_classes))
    with open(os.path.join(root_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(f"""# Unified Indian Recipe Ingredients — YOLO Mixed Dataset

Clean, deduplicated, leak-free combined dataset built from your 4 downloaded archives.
Original unlabeled `yolo_mixed_images.zip` is backed up at `C:\\Users\\lenovo\\Downloads\\yolo_mixed_images_orig_backup.zip`.

## Folder Structure
```text
yolo_mixed_images/
  labeled_yolo/               # READY TO TRAIN in Ultralytics YOLO immediately!
    data.yaml                 # {len(final_classes)} standardized classes (lowercase spaces, NO underscores)
    images/{{train,val,test}}/
    labels/{{train,val,test}}/
  unlabeled_raw_mixed/        # Visually verified raw multi-ingredient scenes (NEED bbox labeling!)
    images/                   # {len(kept_unlabeled_manifest)} clean photos (0 cooked dishes, 0 ads, 0 text cards)
    manifest.csv
  audit_report.csv            # Per-class image & bounding-box counts
  README.md
```

> **Important:** Keep `unlabeled_raw_mixed/` separate until you auto-label it (e.g., Grounding DINO / OWLv2 / Roboflow). Never mix unlabeled images directly into `labeled_yolo/images/train/` without `.txt` labels, or YOLO treats them as empty background negatives.

## Summary Stats
- **Labeled YOLO (`labeled_yolo/`):** **{total_labeled:,} unique images**, **{total_boxes:,} bounding boxes**, **{len(final_classes)} classes**
  - `train/`: **{cur_tot['train']:,}** images ({split_box_counts['train']:,} boxes) — `v1i={split_src_counts['train']['v1i']}`, `v2i={split_src_counts['train']['v2i']}`
  - `val/`: **{cur_tot['val']:,}** images ({split_box_counts['val']:,} boxes) — `v1i={split_src_counts['val']['v1i']}`, `v2i={split_src_counts['val']['v2i']}`
  - `test/`: **{cur_tot['test']:,}** images ({split_box_counts['test']:,} boxes) — `v1i={split_src_counts['test']['v1i']}`, `v2i={split_src_counts['test']['v2i']}`
- **Unlabeled raw mixed (`unlabeled_raw_mixed/`):** **{len(kept_unlabeled_manifest)}** visually verified photos (filtered down from 1,048 across 22 contact sheets; removed cooked dishes, biryani/curries, ads/pouches, text graphics, single-object shots, `mixed0215.jpg` duplicate, `mixed0416.jpg` visual twin).

## Filtering & Cleanup Applied
1. **`FOOD-INGREDIENTS dataset.v4i.yolo26.zip` excluded:** 100% of its 1,136 unique base images already existed inside `v1i` (1,153 base images).
2. **`FOOD-INGREDIENTS dataset.v1i.yolo26.zip` filtered & deduplicated:** Collapsed 9,780 Roboflow augmented copies down to 1 unique best copy per base stem (fixing 102 leaked stems across splits), mapped 50 visually verified South Asian classes, dropped noisy/mislabeled classes (`Cinnamon`, `Rahar ko Daal`, `Akabare Khursani`, `Chili Pepper -Khursani-`, `Long Beans -Bodi-`, 1–2 img watermarked dal bowls) and all non-recipe/Western/pantry items.
3. **`Fruits and vegetables.v2i.yolo26.zip` filtered & deduplicated:** Collapsed 9,956 augmented copies down to unique base stems, mapped 33 verified classes (`beet→beetroot`, `bell pepper→capsicum`, `eggplant→brinjal`, `grape→grapes`, `hot pepper→red chilli`, etc.), dropped 8 non-recipe classes (`abricot`, `durian`, `melon`, `peach`, `pear`, `persimmon`, `plum`, `zucchini`), converted all segmentation polygons to axis-aligned bounding boxes.
4. **Global exact MD5 dedup:** Dropped {md5_dup_dropped} exact MD5 duplicate images across sources.
5. **Classes still needing bbox data from your 113-class zip (+ pending `almonds`):** {len(missing_from_rf)} classes not present in Roboflow (`{', '.join(missing_from_rf)}`).
""")

    # 11. Rigorous verification on staged files before zipping
    print("\nRunning rigorous post-build verification...", flush=True)
    for sp in ("train", "val", "test"):
        im_dir = os.path.join(root_dir, "labeled_yolo", "images", sp)
        lb_dir = os.path.join(root_dir, "labeled_yolo", "labels", sp)
        im_stems = {os.path.splitext(x)[0] for x in os.listdir(im_dir)}
        lb_stems = {os.path.splitext(x)[0] for x in os.listdir(lb_dir)}
        assert im_stems == lb_stems, f"Image/label stem mismatch in {sp}!"
        for fn in os.listdir(lb_dir):
            fp = os.path.join(lb_dir, fn)
            txt = open(fp, "r", encoding="utf-8").read().strip()
            assert txt, f"Empty label file: {fp}"
            for line in txt.splitlines():
                ps = line.split()
                assert len(ps) == 5, f"Bad column count in {fp}: {line}"
                cid = int(ps[0])
                assert 0 <= cid < len(final_classes), f"Bad cid in {fp}: {cid}"
                cx, cy, bw, bh = map(float, ps[1:])
                assert 0 <= cx <= 1 and 0 <= cy <= 1 and 0 < bw <= 1 and 0 < bh <= 1, f"Out of range bbox in {fp}: {line}"

    # Verify zero MD5 overlap across splits inside labeled_yolo
    seen_split_md5 = {}
    for sp in ("train", "val", "test"):
        im_dir = os.path.join(root_dir, "labeled_yolo", "images", sp)
        for fn in os.listdir(im_dir):
            fp = os.path.join(im_dir, fn)
            assert os.path.getsize(fp) > 0, f"Zero-byte image: {fp}"
            m = hashlib.md5(open(fp, "rb").read()).hexdigest()
            assert m not in seen_split_md5, f"MD5 collision: {sp}/{fn} == {seen_split_md5[m]}"
            seen_split_md5[m] = f"{sp}/{fn}"

    # 12. Atomically build final yolo_mixed_images.zip
    tmp_zip = Z_MIX + ".tmp"
    print(f"Building unified zip: {Z_MIX} ...", flush=True)
    zcount = 0
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_STORED) as zf:
        for dp, _, fns in os.walk(root_dir):
            for fn in sorted(fns):
                fp = os.path.join(dp, fn)
                zf.write(fp, os.path.relpath(fp, stage_dir))
                zcount += 1
    os.replace(tmp_zip, Z_MIX)
    zip_mb = os.path.getsize(Z_MIX) / 1024**2

    # Clean up staging folder
    shutil.rmtree(stage_dir)

    print(f"\nALL DONE in {time.time()-t0:.1f}s!")
    print(f"Labeled YOLO: {total_labeled} imgs ({total_boxes} boxes, {len(final_classes)} classes) | train={cur_tot['train']}, val={cur_tot['val']}, test={cur_tot['test']}")
    print(f"Unlabeled raw mixed: {len(kept_unlabeled_manifest)} visually verified photos")
    print(f"Final zip: {Z_MIX} ({zip_mb:.1f} MB, {zcount} entries)")
    print(f"Original backup: {Z_MIX_BACKUP} ({os.path.getsize(Z_MIX_BACKUP)/1024**2:.1f} MB)")


if __name__ == "__main__":
    main()
