import os
import csv
import time
import random
import hashlib
import zipfile
import warnings
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageOps

warnings.filterwarnings("ignore")

EXISTING_ROOT = r"C:\Users\lenovo\Downloads\ingredients\Combined Fruits and Vegetables Dataset"
APIFY_ROOT = r"C:\Users\lenovo\Downloads\ingredients\Apify Images Downloaded"
OUT_ROOT = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset"
OUT_ZIP = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset.zip"

CAP_PER_CLASS = 150
SEED = 42

# Drop classes with 0 recipes in cuisine_updated.csv (EN + HI)
DROP_EXISTING = {"blackberry", "blueberry", "rambutan"}

# Standardize names: lowercase, spaces only (NO underscores), fix typos
RENAME_EXISTING = {
    "chilli pepper": "red chilli",
    "jalepeno": "jalapeno",
    "raddish": "radish",
    "sweetpotato": "sweet potato",
    "eggplant": "brinjal",
}

def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()

def img_info(path):
    try:
        st = os.stat(path)
        with Image.open(path) as im:
            w, h = im.size
        return (path, w * h, st.st_size, file_md5(path))
    except Exception:
        return None

def collect_existing():
    by_cls = defaultdict(list)
    for split in ("train", "validation", "test"):
        sp = os.path.join(EXISTING_ROOT, split)
        for cls in sorted(os.listdir(sp)):
            if cls in DROP_EXISTING:
                continue
            std_cls = RENAME_EXISTING.get(cls, cls)
            cp = os.path.join(sp, cls)
            if not os.path.isdir(cp):
                continue
            for e in os.scandir(cp):
                if e.is_file():
                    by_cls[std_cls].append(e.path)
    return by_cls

def collect_apify():
    by_cls = defaultdict(list)
    for cls in sorted(os.listdir(APIFY_ROOT)):
        cp = os.path.join(APIFY_ROOT, cls)
        if not os.path.isdir(cp):
            continue
        for e in os.scandir(cp):
            if e.is_file():
                by_cls[cls].append(e.path)
    return by_cls

def save_as_jpeg(task):
    src, dst = task
    with Image.open(src) as im:
        if im.format == "GIF":
            im.seek(0)
        im = ImageOps.exif_transpose(im).convert("RGB")
        # Cap giant 4000px images down to max 1024px side so Colab zip stays compact & fast!
        im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        im.save(dst, format="JPEG", quality=92, optimize=True)
    return 1

def main():
    t0 = time.time()
    rng = random.Random(SEED)

    if os.path.exists(OUT_ROOT):
        raise RuntimeError(f"Output directory already exists: {OUT_ROOT}")
    if os.path.exists(OUT_ZIP):
        raise RuntimeError(f"Output zip already exists: {OUT_ZIP}")

    ex_by_cls = collect_existing()
    ap_by_cls = collect_apify()
    all_classes = sorted(set(ex_by_cls.keys()) | set(ap_by_cls.keys()))
    print(f"Existing classes kept: {len(ex_by_cls)} | Apify classes: {len(ap_by_cls)} | Total unique classes: {len(all_classes)}", flush=True)

    # Scan candidate image sizes & MD5s in parallel to prevent any cross-class exact dupes
    all_paths = []
    for c in ex_by_cls:
        all_paths.extend(ex_by_cls[c])
    for c in ap_by_cls:
        all_paths.extend(ap_by_cls[c])
    print(f"Indexing {len(all_paths)} candidate images for resolution + exact MD5 dedup...", flush=True)

    info_map = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(img_info, all_paths, chunksize=250):
            if res is not None:
                p, area, sz, md5 = res
                info_map[p] = (area, sz, md5)

    # Select balanced sample per class (up to CAP_PER_CLASS), enforcing zero cross-class exact MD5 overlap
    global_used_md5 = set()
    selected = {}
    stats = {}

    def pick_from_pool(pool_paths, limit):
        valid = [p for p in pool_paths if p in info_map]
        # Prefer good resolution (sort desc), take top min(len, limit*2.5) pool, shuffle for diversity!
        valid.sort(key=lambda p: (info_map[p][0], info_map[p][1]), reverse=True)
        diverse_pool = valid[:max(limit, int(limit * 2.5))]
        rng.shuffle(diverse_pool)
        # Also prepare fallback if dedup drops some
        rest = valid[len(diverse_pool):]
        rng.shuffle(rest)
        picked = []
        for p in diverse_pool + rest:
            if len(picked) >= limit:
                break
            md5 = info_map[p][2]
            if md5 in global_used_md5:
                continue
            global_used_md5.add(md5)
            picked.append(p)
        return picked

    for cls in all_classes:
        ex_pool = ex_by_cls.get(cls, [])
        ap_pool = ap_by_cls.get(cls, [])
        if ex_pool and ap_pool:
            # red chilli: combine half fresh (existing) + half dried (Apify) for rich variety
            half = CAP_PER_CLASS // 2
            p_ex = pick_from_pool(ex_pool, half)
            p_ap = pick_from_pool(ap_pool, CAP_PER_CLASS - len(p_ex))
            if len(p_ex) + len(p_ap) < CAP_PER_CLASS:
                # Top up from whichever still has more
                extra = [p for p in ex_pool if p not in set(p_ex)]
                p_ex.extend(pick_from_pool(extra, CAP_PER_CLASS - len(p_ex) - len(p_ap)))
            chosen = p_ex + p_ap
            src_note = f"{len(p_ex)} existing + {len(p_ap)} apify"
        elif ex_pool:
            chosen = pick_from_pool(ex_pool, CAP_PER_CLASS)
            src_note = "existing"
        else:
            chosen = pick_from_pool(ap_pool, CAP_PER_CLASS)
            src_note = "apify"

        rng.shuffle(chosen)
        n = len(chosen)
        n_train = round(n * 0.8)
        n_val = round(n * 0.1)
        splits = {
            "train": chosen[:n_train],
            "validation": chosen[n_train:n_train + n_val],
            "test": chosen[n_train + n_val:],
        }
        selected[cls] = splits
        stats[cls] = {
            "train": len(splits["train"]),
            "validation": len(splits["validation"]),
            "test": len(splits["test"]),
            "total": n,
            "source": src_note,
        }

    # Create directories & save standardized clean JPEGs (max 1024px side for fast Colab upload!)
    tasks = []
    for cls in all_classes:
        for split in ("train", "validation", "test"):
            d = os.path.join(OUT_ROOT, split, cls)
            os.makedirs(d, exist_ok=True)
            for i, src in enumerate(selected[cls][split], start=1):
                dst = os.path.join(d, f"{cls} {i:04d}.jpg")
                tasks.append((src, dst))

    print(f"Writing {len(tasks)} standardized JPEG images (max 1024px) across {len(all_classes)} classes...", flush=True)
    written = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(save_as_jpeg, tasks, chunksize=100):
            written += res
            if written % 2500 == 0 or written == len(tasks):
                print(f"  Written {written}/{len(tasks)} ({written/len(tasks)*100:.1f}%) | {time.time()-t0:.1f}s", flush=True)

    # Write dataset_summary.csv
    sum_csv = os.path.join(OUT_ROOT, "dataset_summary.csv")
    with open(sum_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["class", "train", "validation", "test", "total", "source"])
        for cls in all_classes:
            s = stats[cls]
            w.writerow([cls, s["train"], s["validation"], s["test"], s["total"], s["source"]])

    # Write README.md
    t_tr = sum(s["train"] for s in stats.values())
    t_va = sum(s["validation"] for s in stats.values())
    t_te = sum(s["test"] for s in stats.values())
    t_all = t_tr + t_va + t_te
    readme = os.path.join(OUT_ROOT, "README.md")
    with open(readme, "w", encoding="utf-8") as f:
        f.write(f"""# Combined Recipe Ingredients Dataset

Clean, balanced, 100%-real image dataset containing **only ingredients present in `cuisine_updated.csv`** (4,466 recipes: 3,449 English + 1,017 Hindi).

## Summary
- **Classes:** {len(all_classes)} (all standardized lowercase with spaces, **no underscores**)
  - 46 kept from `Combined Fruits and Vegetables Dataset` (dropped `blackberry`, `blueberry`, `rambutan`)
  - 25 new from `Apify_data` (dropped `litchi`, `sapota`)
  - `chilli pepper` renamed to `red chilli` and merged 50/50 with Apify dried red chilli
  - Fixed names: `eggplant → brinjal`, `jalepeno → jalapeno`, `raddish → radish`, `sweetpotato → sweet potato`
- **Total unique real images:** {t_all:,} (capped at {CAP_PER_CLASS}/class; max 1024px side JPEG quality 92; **0 offline augmented files**; **0 cross-class MD5 duplicates**)
- **Stratified 80/10/10 split (`seed={SEED}`):**
  - `train/`: {t_tr:,}
  - `validation/`: {t_va:,}
  - `test/`: {t_te:,}

## Notes for Google Colab
- Unzip this archive onto Colab's local disk (`/content/...`) for fast GPU training.
- Use **online augmentation** during training (flips, rotation, color jitter, mosaic) — especially helpful for the 7 classes with slightly fewer than 150 real images (`paprika`: 81, `cabbage`: 101, `jalapeno`: 105, `beetroot`: 109, `turnip`: 114, `lettuce`: 125, `fenugreek leaves`: 148).
- For multi-ingredient detection, bounding-box `.txt` labels still need to be generated (e.g., Grounding DINO / OWLv2 auto-labeling + real multi-ingredient photos) or tested first with **YOLO-World**.
""")

    # Create zip for Google Colab upload
    print(f"Creating zip archive: {OUT_ZIP} ...", flush=True)
    root_parent = os.path.dirname(OUT_ROOT)
    zcount = 0
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_STORED) as zf:
        for dirpath, _, filenames in os.walk(OUT_ROOT):
            for fn in sorted(filenames):
                fp = os.path.join(dirpath, fn)
                arcname = os.path.relpath(fp, root_parent)
                zf.write(fp, arcname)
                zcount += 1
    zip_mb = os.path.getsize(OUT_ZIP) / 1024**2
    print(f"DONE in {time.time()-t0:.1f}s! Classes={len(all_classes)}, Images={t_all} (train={t_tr}, val={t_va}, test={t_te}), Zip={zip_mb:.1f} MB ({zcount} files)", flush=True)

if __name__ == "__main__":
    main()
