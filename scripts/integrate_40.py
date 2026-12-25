import os
import csv
import time
import random
import shutil
import hashlib
import zipfile
import warnings
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageEnhance, ImageOps

warnings.filterwarnings("ignore")

DL_DIR = r"C:\Users\lenovo\Downloads"
DS_ROOT = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset"
DS_ZIP = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset.zip"
TARGET_TRAIN = 120   # 80% of 150 images/class (matches the existing 64-class dataset!)
SEED = 42

NEW_CLASSES = sorted([
    'ajwain', 'bitter gourd', 'black cardamom', 'black peppercorns', 'bottle gourd', 'bread',
    'chana dal', 'chicken', 'chickpeas', 'coriander seeds', 'cumin seeds', 'dill leaves',
    'drumstick leaves', 'fennel seeds', 'fenugreek seeds', 'fish', 'green beans', 'horse gram',
    'kalonji', 'kokum', 'mace', 'masoor dal', 'moong dal', 'moong sprouts', 'mustard seeds',
    'mutton', 'oats', 'papaya', 'pistachios', 'poha', 'poppy seeds', 'prawns', 'raisins',
    'rice', 'saffron', 'sesame seeds', 'star anise', 'toor dal', 'urad dal', 'vermicelli',
])

def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 16), b""):
            h.update(ch)
    return h.hexdigest()

def augment_image(src_path, rng):
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        # 1. Horizontal flip (50% chance)
        if rng.random() < 0.5:
            im = ImageOps.mirror(im)
        # 2. Mild random crop (85% - 96%)
        cs = rng.uniform(0.85, 0.96)
        cw, ch = max(64, int(w * cs)), max(64, int(h * cs))
        left = rng.randint(0, max(0, w - cw))
        top = rng.randint(0, max(0, h - ch))
        im = im.crop((left, top, left + cw, top + ch))
        # 3. Mild rotation (-15 to +15 deg) with corner-safe zoom crop
        angle = rng.uniform(-15.0, 15.0)
        if abs(angle) > 1.5:
            rw, rh = im.size
            im = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)
            zw, zh = max(64, int(rw * 0.88)), max(64, int(rh * 0.88))
            zx, zy = (rw - zw) // 2, (rh - zh) // 2
            im = im.crop((zx, zy, zx + zw, zy + zh))
        # 4. Resize back to original dims
        im = im.resize((w, h), Image.Resampling.BICUBIC)
        # 5. Gentle lighting/color jitter
        im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.84, 1.16))
        im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.84, 1.16))
        im = ImageEnhance.Color(im).enhance(rng.uniform(0.86, 1.14))
        return im

def main():
    t0 = time.time()
    rng = random.Random(SEED)

    # Sanity check: none of the 40 classes already exist in DS_ROOT
    ex_classes = set(os.listdir(os.path.join(DS_ROOT, "train")))
    overlap = ex_classes & set(NEW_CLASSES)
    if overlap:
        raise RuntimeError(f"Unexpected class overlap with existing dataset: {overlap}")

    # 1. Index existing dataset MD5s to guarantee 0 cross-class overlap with existing 64 classes
    ex_files = []
    for split in ("train", "validation", "test"):
        sp = os.path.join(DS_ROOT, split)
        for cls in os.listdir(sp):
            cp = os.path.join(sp, cls)
            if os.path.isdir(cp):
                for e in os.scandir(cp):
                    if e.is_file():
                        ex_files.append(e.path)
    print(f"Indexing {len(ex_files)} existing dataset MD5s...", flush=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        ex_md5s = set(ex.map(file_md5, ex_files, chunksize=250))

    # 2. Scan all 40 extracted folders in Downloads
    new_items = []
    by_md5_new = defaultdict(list)
    for cls in NEW_CLASSES:
        cp = os.path.join(DL_DIR, cls)
        if not os.path.isdir(cp):
            raise RuntimeError(f"Missing extracted folder: {cp}")
        for e in sorted(os.scandir(cp), key=lambda x: x.name):
            if not e.is_file():
                continue
            md5 = file_md5(e.path)
            new_items.append((cls, e.path, md5))
            by_md5_new[md5].append((cls, e.path))

    # Identify MD5s appearing in >1 new class OR already in existing dataset
    bad_md5s = {m for m, grp in by_md5_new.items() if len({c for c, _ in grp}) > 1 or m in ex_md5s}
    dropped_cross = 0
    clean_by_cls = defaultdict(list)
    for cls, path, md5 in new_items:
        if md5 in bad_md5s:
            dropped_cross += 1
            continue
        clean_by_cls[cls].append(path)

    print(f"Scanned {len(new_items)} new files across {len(NEW_CLASSES)} classes.", flush=True)
    print(f"Dropped {dropped_cross} cross-class/colliding duplicate files ({len(bad_md5s)} unique colliding MD5s).", flush=True)

    # 3. Stratified 80/10/10 split + copy real images + augment train/ up to TARGET_TRAIN
    new_stats = []
    total_real_added = 0
    total_aug_added = 0

    for i, cls in enumerate(NEW_CLASSES, 1):
        paths = list(clean_by_cls[cls])
        rng.shuffle(paths)
        n = len(paths)
        n_train = round(n * 0.8)
        n_val = round(n * 0.1)
        splits = {
            "train": paths[:n_train],
            "validation": paths[n_train:n_train + n_val],
            "test": paths[n_train + n_val:],
        }

        for split, spaths in splits.items():
            dst_dir = os.path.join(DS_ROOT, split, cls)
            os.makedirs(dst_dir, exist_ok=True)
            for idx, src in enumerate(spaths, 1):
                dst = os.path.join(dst_dir, f"{cls} {idx:04d}.jpg")
                shutil.copy2(src, dst)
        total_real_added += n

        # Augment train/ only to reach TARGET_TRAIN
        train_real = splits["train"]
        needed = max(0, TARGET_TRAIN - len(train_real))
        if needed > 0:
            pool = list(train_real)
            rng.shuffle(pool)
            out_tr = os.path.join(DS_ROOT, "train", cls)
            for k in range(needed):
                aug_im = augment_image(pool[k % len(pool)], rng)
                aug_im.save(os.path.join(out_tr, f"{cls} aug {k+1:04d}.jpg"), format="JPEG", quality=92, optimize=True)
            total_aug_added += needed

        st = {
            "class": cls,
            "train": len(train_real) + needed,
            "validation": len(splits["validation"]),
            "test": len(splits["test"]),
            "total": n + needed,
            "source": f"apify ({n} real + {needed} aug)" if needed > 0 else f"apify ({n} real)",
        }
        new_stats.append(st)
        print(f"  [{i:2d}/40] {cls:20s}: real={n:3d} -> train={len(train_real):3d}+{needed:2d}aug={st['train']:3d} | val={st['validation']:2d} | test={st['test']:2d}", flush=True)

    # 4. Update dataset_summary.csv
    sum_csv = os.path.join(DS_ROOT, "dataset_summary.csv")
    with open(sum_csv, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        existing_rows = list(reader)

    all_rows = existing_rows + new_stats
    all_rows.sort(key=lambda r: r["class"])
    with open(sum_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(all_rows)

    t_tr = sum(int(r["train"]) for r in all_rows)
    t_va = sum(int(r["validation"]) for r in all_rows)
    t_te = sum(int(r["test"]) for r in all_rows)
    t_all = t_tr + t_va + t_te

    # 5. Update README.md
    readme = os.path.join(DS_ROOT, "README.md")
    with open(readme, "w", encoding="utf-8") as f:
        f.write(f"""# Combined Recipe Ingredients Dataset

Clean, balanced ingredient image dataset matching `cuisine_updated.csv` (standardized lowercase names with spaces, **no underscores**).

## Summary
- **Classes:** {len(all_rows)} (64 existing produce/Indian ingredients + 40 new Apify classes from Top 50 missing ingredients)
- **Pending (Group 1 — not yet extracted):** `green chilli`, `coconut`, `jaggery`, `cinnamon stick`, `cloves`, `bay leaf`, `cardamom`, `cashew nuts`, `shallots`, `almonds`
- **Total images:** {t_all:,} (**0** cross-class exact MD5 duplicates; `validation/` and `test/` are **100% real**, never augmented)
  - `train/`: {t_tr:,} *(the 40 newly added classes are augmented in `train/` only — tagged `aug` — up to {TARGET_TRAIN} train images/class to match the 64 existing classes)*
  - `validation/`: {t_va:,}
  - `test/`: {t_te:,}

## Cleanup Applied
- Dropped 0-recipe classes: `blackberry`, `blueberry`, `rambutan`, `litchi`, `sapota`
- Dropped rare classes: `olive`, `pear`, `jalapeno`, `turmeric root`, `jamun`, `banana flower`, `snake gourd`
- Dropped {dropped_cross} cross-class colliding duplicate files (mostly shared dal comparison images across `chana dal`, `masoor dal`, `toor dal`, `urad dal`)
- Renamed `eggplant → brinjal`, `chilli pepper → red chilli` (merged fresh + dried), `jalepeno → jalapeno`, `raddish → radish`, `sweetpotato → sweet potato`

See `dataset_summary.csv` for per-class counts and real/augmented breakdown.
""")

    # 6. Rebuild zip archive (atomic replace)
    print(f"\nRebuilding zip: {DS_ZIP} ...", flush=True)
    tmp_zip = DS_ZIP + ".tmp"
    zcount = 0
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_STORED) as zf:
        for dirpath, _, filenames in os.walk(DS_ROOT):
            for fn in sorted(filenames):
                fp = os.path.join(dirpath, fn)
                arcname = os.path.relpath(fp, os.path.dirname(DS_ROOT))
                zf.write(fp, arcname)
                zcount += 1
    os.replace(tmp_zip, DS_ZIP)
    zip_mb = os.path.getsize(DS_ZIP) / 1024**2

    # 7. Verify all 3 splits have identical 104 classes before removing loose extracted folders from Downloads
    csets = {s: set(os.listdir(os.path.join(DS_ROOT, s))) for s in ("train", "validation", "test")}
    assert csets["train"] == csets["validation"] == csets["test"], "Split class mismatch!"
    assert len(csets["train"]) == 104, f"Expected 104 classes, got {len(csets['train'])}"

    # Remove the 40 loose extracted folders from Downloads (ds_top50.zip & apify_cache.zip remain untouched!)
    removed_dirs = 0
    for cls in NEW_CLASSES:
        cp = os.path.join(DL_DIR, cls)
        if os.path.isdir(cp):
            shutil.rmtree(cp)
            removed_dirs += 1

    print(f"\nDONE in {time.time()-t0:.1f}s!")
    print(f"Added: {total_real_added} real + {total_aug_added} aug = {total_real_added + total_aug_added} images across 40 new classes.")
    print(f"Final dataset: {len(all_rows)} classes, {t_all} total images (train={t_tr}, val={t_va}, test={t_te})")
    print(f"Zip: {DS_ZIP} ({zip_mb:.1f} MB, {zcount} entries)")
    print(f"Moved/cleaned {removed_dirs} loose folders from Downloads (ds_top50.zip preserved).")

if __name__ == "__main__":
    main()
