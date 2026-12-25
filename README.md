# Indian Recipe Ingredient Recognition — Datasets & Pipeline

Complete datasets, metadata, caches, and Python build scripts for Indian recipe ingredient recognition and multi-ingredient YOLO detection (matched against `cuisine_updated.csv`).

## Repository Contents (Git `main`)
- **`docs/PROJECT_SUMMARY_END_TO_END.md`** — Full chronological end-to-end documentation (Phases 1–9, decisions, class breakdown, fixes)
- **`docs/additional_ingredients.md`** — Non-visual / pantry ingredients recommended as UI checkboxes
- **`data/recipes/cuisine_updated.csv`** — Filtered recipe dataset (**2,723** recipes: `2,711` with `prep_time <= 45` min + `12` blank, verified `image_file` column)
- **`data/apify_data/`** — Original 5 Apify CSVs (28 Indian ingredients) + 2 Group 1 Apify CSVs
- **`data/caches/`** — `apify_cache.zip` (Groups 2–5 JSON cache) & `yolo_mixed_cache.zip` (mixed YOLO JSON cache)
- **`scripts/`** — All 9 Python scripts used to parse recipes, download, validate, deduplicate, augment, split, and verify the datasets

## Large Dataset Archives — Download from Release [`v1.0-datasets`](https://github.com/SCAR1Labs/Major/releases/tag/v1.0-datasets)
*(Uploaded as GitHub Release assets because Git rejects single files >100 MB and Git LFS free tier is 1 GB.)*

### Primary Final Datasets
| Asset | Size | Description |
| :--- | :---: | :--- |
| `Combined.Recipe.Ingredients.Dataset.zip` | 1,820 MB | **113 classes**, **16,296 images** (`train=13,379`, `validation=1,457`, `test=1,460`; `14,581` real + `1,715` `train`-only `aug`; 0 cross-class MD5 collisions) |
| `yolo_mixed_images.zip` | 521 MB | `labeled_yolo/` (**6,657** unique imgs, **32,571** bboxes, **54 classes**, 80/10/10 stratified) + `unlabeled_raw_mixed/` (**287** visually verified raw multi-ingredient photos) |
| `Final_recipe_Images.zip` | ~693 MB | **2,723** matching images for `data/recipes/cuisine_updated.csv` |

### Backups & Original Source Archives
| Asset | Size | Description |
| :--- | :---: | :--- |
| `yolo_mixed_images_orig_backup.zip` | 167 MB | Original unfiltered 1,048 Google Images mixed download |
| `ds_top50.zip` | 561 MB | Raw extracted 40 classes from Groups 2–5 Colab Apify run |
| `Group-1-Downloaded.zip` | ~116 MB | Raw downloaded cache for the 9 Group 1 classes (`1,253` real images) |
| `Final_recipe_removed_gt45.zip` | ~467 MB | Backup of removed `> 45` min recipes (`cuisine_updated_full_backup.csv` = 4,466 rows, `removed_gt45.csv` = 1,743 rows, `Images/` = 1,743 files) |
| `FOOD-INGREDIENTS-dataset.v1i.yolo26.zip` | 508 MB | Original Roboflow export (`v1i`, 9,780 files / 1,153 unique base stems) |
| `FOOD-INGREDIENTS-dataset.v4i.yolo26.zip` | 639 MB | Original Roboflow export (`v4i`, 9,734 files / 1,136 duplicate base stems of `v1i`) |
| `Fruits-and-vegetables.v2i.yolo26.zip` | 802 MB | Original Roboflow export (`v2i`, 9,956 files / 7,288 unique base stems) |

## Quick Notes
- **`almonds`** (`raw almonds whole badam`) is the 1 remaining pending class from the Top 50 (Apify max charge limit hit right after row 59 of `shallots`).
- Inside `yolo_mixed_images.zip/labeled_yolo/`, **181 / 6,657** images have 2+ different classes; the rest are single-class multi-instance bbox images (useful with YOLO `mosaic=1.0` + synthetic mixed collages from the 113-class zip).
- All class names follow standardized **lowercase spaces with no underscores**.
