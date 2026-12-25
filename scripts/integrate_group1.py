import csv
import hashlib
import os
import random
import shutil
import time
import warnings
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageEnhance, ImageOps

warnings.filterwarnings("ignore")

SRC_DIR = r"C:\Users\lenovo\Downloads\ingredients\Group 1 Downloaded"
DS_ROOT = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset"
DS_ZIP = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset.zip"
TARGET_TRAIN = 120
SEED = 42

NEW_CLASSES = sorted([
    "bay leaf",
    "cardamom",
    "cashew nuts",
    "cinnamon stick",
    "cloves",
    "coconut",
    "green chilli",
    "jaggery",
    "shallots",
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
        if rng.random() < 0.5:
            im = ImageOps.mirror(im)
        cs = rng.uniform(0.85, 0.96)
        cw, ch = max(64, int(w * cs)), max(64, int(h * cs))
        left = rng.randint(0, max(0, w - cw))
        top = rng.randint(0, max(0, h - ch))
        im = im.crop((left, top, left + cw, top + ch))
        angle = rng.uniform(-15.0, 15.0)
        if abs(angle) > 1.5:
            rw, rh = im.size
            im = im.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)
            zw, zh = max(64, int(rw * 0.88)), max(64, int(rh * 0.88))
            zx, zy = (rw - zw) // 2, (rh - zh) // 2
            im = im.crop((zx, zy, zx + zw, zy + zh))
        im = im.resize((w, h), Image.Resampling.BICUBIC)
        im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.84, 1.16))
        im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.84, 1.16))
        im = ImageEnhance.Color(im).enhance(rng.uniform(0.86, 1.14))
        return im


def main():
    t0 = time.time()
    rng = random.Random(SEED)

    # Sanity check: none of the 9 classes exist yet
    ex_classes = set(os.listdir(os.path.join(DS_ROOT, "train")))
    overlap = ex_classes & set(NEW_CLASSES)
    if overlap:
        raise RuntimeError(f"Unexpected class overlap with existing dataset: {overlap}")

    # 1. Index existing dataset MD5s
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

    # 2. Scan all 9 downloaded folders
    new_items = []
    by_md5_new = defaultdict(list)
    for cls in NEW_CLASSES:
        cp = os.path.join(SRC_DIR, cls)
        if not os.path.isdir(cp):
            raise RuntimeError(f"Missing downloaded folder: {cp}")
        files = sorted(e.path for e in os.scandir(cp) if e.is_file())
        if not files:
            raise RuntimeError(f"No images found in: {cp}")
        for fp in files:
            md5 = file_md5(fp)
            new_items.append((cls, fp, md5))
            by_md5_new[md5].append((cls, fp))

    bad_md5s = {m for m, grp in by_md5_new.items() if len({c for c, _ in grp}) > 1 or m in ex_md5s}
    dropped_cross = 0
    clean_by_cls = defaultdict(list)
    for cls, path, md5 in new_items:
        if md5 in bad_md5s:
            dropped_cross += 1
            continue
        clean_by_cls[cls].append(path)

    print(f"Scanned {len(new_items)} new files across {len(NEW_CLASSES)} classes.", flush=True)
    print(f"Dropped {dropped_cross} cross-class/colliding duplicate files.", flush=True)

    # 3. Stratified 80/10/10 split + copy real images + augment train/ only up to TARGET_TRAIN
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

        train_real = splits["train"]
        needed = max(0, TARGET_TRAIN - len(train_real))
        if needed > 0:
            pool = list(train_real)
            rng.shuffle(pool)
            out_tr = os.path.join(DS_ROOT, "train", cls)
            for k in range(needed):
                aug_im = augment_image(pool[k % len(pool)], rng)
                aug_im.save(
                    os.path.join(out_tr, f"{cls} aug {k+1:04d}.jpg"),
                    format="JPEG",
                    quality=92,
                    optimize=True,
                )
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
        print(
            f"  [{i}/9] {cls:16s}: real={n:3d} -> train={len(train_real):3d}+{needed:2d}aug={st['train']:3d} "
            f"| val={st['validation']:2d} | test={st['test']:2d}",
            flush=True,
        )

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
- **Classes:** {len(all_rows)} (64 existing produce/Indian ingredients + 40 Apify classes from Groups 2–5 + 9 Apify classes from Group 1)
- **Pending (1 remaining from Top 50):** `almonds` (hit Apify run max charge limit before searching)
- **Note:** `shallots` returned only 59 rows from Apify before the max charge limit was reached (see `dataset_summary.csv` for exact real/aug split).
- **Total images:** {t_all:,} (**0** cross-class exact MD5 duplicates; `validation/` and `test/` are **100% real**, never augmented)
  - `train/`: {t_tr:,} *(newly added Apify classes are augmented in `train/` only — tagged `aug` — up to {TARGET_TRAIN} train images/class to match the 64 existing classes)*
  - `validation/`: {t_va:,}
  - `test/`: {t_te:,}

## Cleanup Applied
- Dropped 0-recipe classes: `blackberry`, `blueberry`, `rambutan`, `litchi`, `sapota`
- Dropped rare classes: `olive`, `pear`, `jalapeno`, `turmeric root`, `jamun`, `banana flower`, `snake gourd`
- Dropped 49 cross-class colliding duplicate files in Groups 2–5 and {dropped_cross} in Group 1
- Renamed `eggplant → brinjal`, `chilli pepper → red chilli` (merged fresh + dried), `jalepeno → jalapeno`, `raddish → radish`, `sweetpotato → sweet potato`

See `dataset_summary.csv` for per-class counts and real/augmented breakdown.
""")

    # 6. Full integrity verification before zipping
    print("\nVerifying dataset integrity...", flush=True)
    csets = {s: set(os.listdir(os.path.join(DS_ROOT, s))) for s in ("train", "validation", "test")}
    assert csets["train"] == csets["validation"] == csets["test"], "Split class mismatch!"
    expected_classes = 113
    assert len(csets["train"]) == expected_classes, f"Expected {expected_classes} classes, got {len(csets['train'])}"
    underscore_classes = [c for c in csets["train"] if "_" in c]
    assert not underscore_classes, f"Underscore classes found: {underscore_classes}"

    zero_byte = []
    aug_leak = []
    all_files = []
    for split in ("train", "validation", "test"):
        sp = os.path.join(DS_ROOT, split)
        for cls in sorted(os.listdir(sp)):
            cp = os.path.join(sp, cls)
            for e in os.scandir(cp):
                if not e.is_file():
                    continue
                if e.stat().st_size == 0:
                    zero_byte.append(e.path)
                if split in ("validation", "test") and "aug" in e.name.lower().split():
                    aug_leak.append(e.path)
                all_files.append((cls, e.path))
    assert not zero_byte, f"Zero-byte files: {zero_byte[:5]}"
    assert not aug_leak, f"Aug images leaked to val/test: {aug_leak[:5]}"
    assert len(all_files) == t_all, f"File count mismatch: disk={len(all_files)} vs csv={t_all}"

    with ThreadPoolExecutor(max_workers=8) as ex:
        md5s = list(ex.map(file_md5, [p for _, p in all_files], chunksize=250))
    md5_cls = defaultdict(set)
    for (cls, _), m in zip(all_files, md5s):
        md5_cls[m].add(cls)
    cross_collisions = {m: cs for m, cs in md5_cls.items() if len(cs) > 1}
    assert not cross_collisions, f"Cross-class MD5 collisions found: {len(cross_collisions)} sample={list(cross_collisions.items())[:3]}"

    # 7. Rebuild zip archive atomically
    print(f"Rebuilding zip: {DS_ZIP} ...", flush=True)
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
    assert zcount == t_all + 2, f"Zip entry mismatch: {zcount} vs {t_all + 2}"
    zip_mb = os.path.getsize(DS_ZIP) / 1024**2

    print(f"\nDONE in {time.time()-t0:.1f}s!")
    print(f"Added: {total_real_added} real + {total_aug_added} aug = {total_real_added + total_aug_added} images across 9 new classes.")
    print(f"Verified: {len(all_rows)} classes | 0 underscores | 0 zero-byte | 0 aug leaks | 0 cross-class MD5 collisions")
    print(f"Final dataset: {t_all} total images (train={t_tr}, val={t_va}, test={t_te})")
    print(f"Zip: {DS_ZIP} ({zip_mb:.1f} MB, {zcount} entries)")


if __name__ == "__main__":
    main()
