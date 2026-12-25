# Recipe Ingredient Recognition Dataset — End-to-End Project Documentation

**Last updated:** 2026-12-25  
**Environment:** Windows (PowerShell 5.1, Python 3.14.0 with `PIL`, `cv2`, `numpy`, `hashlib`, `zipfile`)  
**Target use case:** Indian recipe ingredient recognition & eventual multi-ingredient **YOLO** object detection on **Google Colab** (matched against recipes in `cuisine_updated.csv`)

---

## 1. Executive Summary

| Metric | Current Value |
| :--- | :--- |
| **Final ingredient image dataset** | `C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset.zip` (**1,820.3 MB**, 16,298 entries) |
| **Total classes** | **113** (identical across `train/`, `validation/`, `test/`; 0 underscores) |
| **Total images** | **16,296** (**14,581 real** + **1,715 augmented** strictly in `train/`) |
| **Split breakdown (80 / 10 / 10, `seed=42`)** | `train/`: **13,379** · `validation/`: **1,457** (100% real) · `test/`: **1,460** (100% real) |
| **Data quality checks** | 0 zero-byte files · 0 `aug` leaks into val/test · 0 cross-class exact MD5 collisions · 0 legacy `_aug_` filenames |
| **Recipe dataset (filtered)** | `C:\Users\lenovo\Downloads\Recipies\Final_recipe\cuisine_updated.csv` (**2,723** rows; 2,711 with `prep_time <= 45` mins + 12 blank) |
| **Recipe images (filtered)** | `C:\Users\lenovo\Downloads\Recipies\Final_recipe\Images\` (**2,723** matching files, 0 missing) |
| **Non-visual / pantry UI ingredients list** | `C:\Users\lenovo\Downloads\ingredients\additional_ingredients.md` |
| **Pending class from Top 50** | **`almonds`** (`raw almonds whole badam`) — skipped when Apify hit its maximum charge limit |
| **Partial class from Group 1** | **`shallots`** — 53 real images (59 CSV rows returned before max charge limit) + 78 `aug` in `train/` |

---

## 2. End-to-End Pipeline Overview

```mermaid
flowchart TD
    D1["Dataset 1: Fruits and Vegetables Images (72,089 files, 50 logical classes)"] --> MERGE["Combine & Deduplicate (MD5 + dHash)"]
    D2["Dataset 2: Fruits and Vegetables Image Recognition (3,825 files, 36 classes)"] --> MERGE
    MERGE --> BASE49["Combined F&V Dataset (49 classes, 55,898 unique real images)"]

    AP1["Apify_data (5 CSVs, 28 Indian ingredients)"] --> DL1["download_apify.py (26 classes, 3,877 JPEGs; skipped litchi, sapota)"]

    REC["Original cuisine_updated.csv (4,466 recipes)"] --> FILT["Filter prep_time <= 45 mins (+1 image offset fix)"]
    FILT --> RECF["Final_recipe (2,723 recipes + 2,723 images)"]
    FILT --> RECB["Backup: Final_recipe_removed_gt45 (1,743 removed)"]

    BASE49 --> B64["build_final_71.py → Drop 5 zero-recipe + 7 rare → Base 64 classes (9,375 real)"]
    DL1 --> B64
    REC --> B64

    RECF --> TOP50["Top 50 Missing Ingredients (5 Groups x 10 classes)"]
    TOP50 --> G25["Groups 2–5: Colab Apify → ds_top50.zip (40 classes, 4,002 JPEGs)"]
    TOP50 --> G1["Group 1: 2 Uploaded Apify CSVs (9 OK + almonds error)"]

    G25 --> INT40["integrate_40.py (drop 49 colliding dupes, train-only aug to 120)"]
    B64 --> INT40
    INT40 --> D104["104 classes (14,965 images)"]

    G1 --> DLG1["download_group1.py + topup_group1_thumbs.py (1,253 real)"]
    DLG1 --> INTG1["integrate_group1.py (train-only aug for shallots, integrity checks)"]
    D104 --> INTG1
    INTG1 --> FINAL["FINAL ZIP: 113 classes, 16,296 images (1,820.3 MB)"]
```

---

## 3. Chronological Phase-by-Phase Work Log

### Phase 1 — Combining & Deduplicating Datasets 1 and 2
- **Sources inspected:**
  - `Fruits and Vegetables Images` — 72,089 files (5.06 GB), 50 logical classes (51 raw folders because of casing duplicate `Chilli Peper` vs `Chilli peper`).
  - `Fruits and Vegetables Image Recognition Dataset` — 3,825 files (2.02 GB), 36 classes.
- **Overlap & anomaly findings:**
  - **Dataset 2 was effectively a subset of Dataset 1:** **99.5%** exact MD5 overlap and **99.8%** `dHash` overlap.
  - All `86/86` `bell pepper` MD5s existed inside Dataset 1 `capsicum`.
  - `71/104` `sweetcorn` `dHash`es existed inside `corn`.
  - Found and handled 2 degenerate `1×1` px images: `Ginger/image_521.jpg` and `Orange/image_403.jpeg`.
- **Outputs created (earlier in the project):**
  - `Combined Fruits and Vegetables Dataset` — **49 classes**, **55,898 unique real images** across `train/validation/test`, deduplicated with split priority `validation > test > train`.
  - `Combined Fruits and Vegetables Dataset (80-10-10 Balanced)` — **56,290 images** (included 392 offline `_aug_` files in `train/`).
- **Later rename applied to both:** Renamed `eggplant` → `brinjal` across all 3 splits (801 filenames updated in each folder, `dataset_summary.csv` updated).

### Phase 2 — Balancing & Training Strategy Discussion
- Evaluated class imbalance impact and settled on a target of **150 images/class** (**120 `train` / 15 `validation` / 15 `test`**, stratified 80/10/10 with `seed=42`).
- Discussed **online augmentation during Google Colab GPU training** vs offline augmentation, why `validation/` and `test/` must remain **100% real** (no data leakage), and why **YOLO multi-ingredient object detection** requires bounding-box annotations (`.txt` labels) rather than classification folders alone.

### Phase 3 — Checking 28 Indian Ingredients & Downloading `Apify_data`
- Checked which of the 28 extra Indian ingredients were missing from the existing dataset:
  `drumstick`, `curry_leaves`, `banana_flower`, `raw_banana`, `ridge_gourd`, `snake_gourd`, `ash_gourd`, `coriander_leaves`, `mint_leaves`, `tindora`, `cluster_beans`, `fenugreek_leaves`, `amaranth_leaves`, `colocasia`, `yam`, `raw_mango`, `spring_onion`, `turmeric_root`, `red_chilli`, `tamarind`, `raw_jackfruit`, `custard_apple`, `sapota`, `jamun`, `amla`, `litchi`, `paneer`, `egg`.
- Located `C:\Users\lenovo\Downloads\Apify_data\` containing **5 CSVs** of Apify Google Images URLs:
  - `dataset_google-images_2026-12-19_07-49-55-687.csv` (2,211.5 KB, 3,589 rows, 25 queries)
  - `dataset_google-images_2026-12-19_08-24-07-536.csv` (735.9 KB, 1,193 rows, 8 queries)
  - `dataset_google-images_2026-12-19_08-28-36-177.csv` (747.8 KB, 1,200 rows, 8 queries)
  - `dataset_google-images_2026-12-19_08-30-20-590.csv` (714.9 KB, 1,168 rows, 8 queries)
  - `dataset_google-images_2026-12-19_08-32-32-046.csv` (706.4 KB, 1,144 rows, 8 queries)
- Built `download_apify.py`:
  - Prioritized non-watermarked domains first, fell back to watermarked stock domains only if `< 150`.
  - Validated `JPEG`/`PNG`/`WEBP`/`MPO`/`BMP`, EXIF transpose, `MIN_DIM = 100`, aspect ratio `<= 3.5`, re-encoded as RGB JPEG (quality 92), deduped by MD5 + `dHash`.
  - Downloaded **26 classes / 3,877 unique validated JPEGs** (`fenugreek leaves`: 148/150, `red chilli`: 129/150, other 24 classes: 150/150). Skipped `litchi` and `sapota` (0 recipes).

### Phase 4 — Recipe Dataset Audit & `additional_ingredients.md`
- Analyzed `C:\Users\lenovo\Downloads\Recipies\Final_recipe\cuisine_updated.csv` (original **4,466 rows**; English + Hindi).
  - Note on exact language count: `3,443` English / `1,023` Hindi via Devanagari character detection on `name + ingredients` (earlier regex/header filter reported `3,449` EN / `1,017` HI — 6-row difference due to mixed text).
- Separated **non-visual / pantry ingredients** (flours, spice powders, oils/fats, dairy liquids, salt/water/sugar/pastes, and borderline tiny seeds/dals) into `C:\Users\lenovo\Downloads\ingredients\additional_ingredients.md` so the app can present them as **UI checkboxes** instead of relying on camera detection.
- Fixed an initial regex overcounting bug in `parse_recipes.py` where `\bjeera\b` matched inside `"cumin (jeera) powder"` and `\belaichi\b` matched inside `"cardamom (elaichi) powder"`.

### Phase 5 — Filtering Recipes to `<= 45` Minutes & Verifying Image Mapping
- **Original `prep_time` distribution (4,466 rows):**
  - `<= 30` mins: **1,246** (27.9% — 663 `< 30`, 583 `= 30`)
  - `<= 45` mins: **2,711** (60.7% — 2,335 `< 45`, 376 `= 45`)
  - `> 45` mins: **1,743** (39.0%)
  - Blank `prep_time`: **12** (0.3%)
- **Image filename offset discovered & fixed:**
  - A naive tail-match gave 27 collisions (adjacent rows sharing an `image_url`), so the safety assertion aborted before modifying any files.
  - Exact scraper mapping verified **4,466 / 4,466** strict 1-to-1 unique match (0 mismatches): row `i` maps to filename index `i` for `i < 358` and `i + 1` for `i >= 358`.
- **Action performed:**
  - Removed all **1,743** recipes with `prep_time > 45` mins and moved their images into backup.
  - Kept **2,723** rows (`2,711` with `<= 45` mins + `12` blank) in `Final_recipe\cuisine_updated.csv` (added verified `image_file` column) and **2,723** matching files in `Final_recipe\Images\`.
  - Saved full backup to `C:\Users\lenovo\Downloads\Recipies\Final_recipe_removed_gt45\` (`cuisine_updated_full_backup.csv` = 4,466 rows, `removed_gt45.csv` = 1,743 rows, `Images/` = 1,743 files).

### Phase 6 — Building the Base 64-Class Dataset
- Built `build_final_71.py` (capped at 150 images/class, max `1024px` side JPEG quality 92, stratified 80/10/10 `seed=42`, 0 cross-class MD5 dupes, standardized lowercase spaces with **no underscores**).
- Combined **46 kept existing classes** (dropped 0-recipe `blackberry`, `blueberry`, `rambutan`) + **25 Apify classes** (dropped 0-recipe `litchi`, `sapota`) = **71 classes**.
  - Merged `chilli pepper` (existing fresh) + `red chilli` (Apify dried) **50/50** (`75 existing + 75 apify`) into **`red chilli`**.
- Per user request, dropped **7 rare classes**: `olive`, `pear`, `jalapeno` (from existing) and `turmeric root`, `jamun`, `banana flower`, `snake gourd` (from Apify).
- **Resulting Base 64 classes:**
  - `42` existing + `1` merged (`red chilli`) + `21` original Apify = **64 classes**
  - **9,375 real images** (`0` augmented): `train=7,499`, `validation=937`, `test=939`
  - Slightly below 150 real: `paprika` (81), `cabbage` (101), `beetroot` (109), `turnip` (114), `lettuce` (125), `fenugreek leaves` (148), `ridge gourd` (148), `yam` (149).

### Phase 7 — Top 50 Missing Ingredients & Google Colab Apify Script
- Recomputed missing ingredient frequencies on the filtered `<= 45` min English recipes and identified the **Top 50** visual/borderline ingredients to add.
- Divided them into **5 Groups of 10 classes** to manage the **\$5 Apify credit** budget safely.
- Wrote a full copy-paste Google Colab Apify script using Colab Secret `APIFY_NEW`, `maxItems=180` (1 query/class), resume-safe JSON caching (`/content/apify_cache/`), `build()`, and zip export for download.
- User ran Groups 2–5 in Colab and downloaded **`ds_top50.zip`** (561.4 MB, 40 folders, 4,042 entries) and **`apify_cache.zip`** (1.3 MB, 9 cached JSON files) into `C:\Users\lenovo\Downloads\`.

### Phase 8 — Integrating Groups 2–5 (64 → 104 Classes)
- User extracted all 40 class folders to `C:\Users\lenovo\Downloads\`.
- Ran `integrate_40.py`:
  - Indexed all existing MD5s to guarantee 0 collisions.
  - Scanned **4,002** JPEGs across **40 classes**; dropped **49 cross-class colliding duplicate files** (mostly shared dal comparison images across `chana dal`, `masoor dal`, `toor dal`, `urad dal`).
  - Stratified 80/10/10 split (`seed=42`); kept `validation/` and `test/` **100% real**.
  - Augmented **`train/` only** (flip, 85–96% crop, ±15° rotation with 88% corner-safe crop, brightness/contrast/color jitter), tagged `"{class} aug {k:04d}.jpg"` (no underscores), up to **120 train images/class**.
  - Added **3,953 real + 1,637 aug = 5,590 images** (`train=4,800`, `val=395`, `test=395`).
  - Rebuilt `Combined Recipe Ingredients Dataset.zip` (**104 classes / 14,965 images / 1,695.4 MB**).
  - Removed the 40 loose extracted folders from `Downloads\` after verification (kept `ds_top50.zip` and `apify_cache.zip` untouched).

### Phase 9 — Checking, Downloading, Topping Up & Integrating Group 1 (104 → 113 Classes)
- User uploaded **2 raw Apify Google Images CSVs** for Group 1:
  - CSV 1 (`media_1797954669287_8cc36744.csv`, 900 rows): `coconut` (180), `jaggery` (180), `cinnamon stick` (180), `green chilli` (180), `cloves` (180).
  - CSV 2 (`media_1797954680190_0a6be0a3.csv`, 600 rows): `cashew nuts` (180), `bay leaf` (180), `cardamom` (180), `shallots` (**59**), **`almonds` (1 error row: `"Not searched: this run's maximum charge was reached first."`)**.
- Ran **`download_group1.py`** (prioritized non-watermarked direct URLs, skipped gated `lookaside.instagram.com`/`lookaside.fbsbx.com`/`tiktok.com/api/img/`, `MIN_DIM=200`, `MAX_SIDE=1024`, aspect ratio `<= 3.5`, MD5 + `dHash` dedup against all 14,965 existing images):
  - Saved **821 full-res unique images** (many hotlinks blocked/403/timed out).
- Ran **`topup_group1_thumbs.py`** using non-watermarked Google `thumbnailUrl`s (~447×447 px) with strict perceptual dedup (`dHash` Hamming distance `<= 8`):
  - Added **432 unique non-watermarked thumbnails** in 43s.
  - Final Group 1 real counts: **8/9 classes hit 150/150 real**; `shallots` hit **53/150 real**.
- Ran **`integrate_group1.py`**:
  - **0** cross-class colliding duplicates dropped.
  - Stratified 80/10/10 (`seed=42`); augmented **`shallots` `train/` only** with **78 `aug`** images (42 real + 78 aug = 120 train; val = 5 real; test = 6 real).
  - Added **1,253 real + 78 aug = 1,331 images** (`train=1,080`, `val=125`, `test=126`).
  - Verified all checks and atomically rebuilt `Combined Recipe Ingredients Dataset.zip` (**113 classes, 16,296 images, 1,820.3 MB, 16,298 entries**).

#### Group 1 Per-Class Breakdown
| Class | CSV Query | CSV Rows | Full-Res | Non-WM Thumbs | Total Real | Train (Real + Aug) | Val | Test | Watermarked Stock Included |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `bay leaf` | `dried bay leaves tej patta` | 180 | 105 | 45 | 150 | 120 + 0 | 15 | 15 | 9 |
| `cardamom` | `green cardamom pods elaichi whole` | 180 | 89 | 61 | 150 | 120 + 0 | 15 | 15 | 3 |
| `cashew nuts` | `raw cashew nuts whole kaju` | 180 | 75 | 75 | 150 | 120 + 0 | 15 | 15 | 4 |
| `cinnamon stick` | `cinnamon sticks dalchini bark` | 180 | 90 | 60 | 150 | 120 + 0 | 15 | 15 | 4 |
| `cloves` | `whole cloves spice laung -garlic` | 180 | 88 | 62 | 150 | 120 + 0 | 15 | 15 | 0 |
| `coconut` | `whole brown coconut halved fresh` | 180 | 130 | 20 | 150 | 120 + 0 | 15 | 15 | **68** |
| `green chilli` | `green chilli fresh whole india` | 180 | 105 | 45 | 150 | 120 + 0 | 15 | 15 | 17 |
| `jaggery` | `jaggery blocks gud india` | 180 | 99 | 51 | 150 | 120 + 0 | 15 | 15 | 6 |
| `shallots` | `shallots small sambar onions fresh` | 59 | 40 | 13 | 53 | 42 + **78** | 5 | 6 | 8 |
| `almonds` | `raw almonds whole badam` | 1 (err) | — | — | — | **Pending** | — | — | — |

---

## 4. Key User Decisions & Standards Locked In

1. **`chilli pepper` = `red chilli`** (fresh + dried merged 50/50); **`green chilli`** is a separate class.
2. **Naming standard:** ALL class folders and filenames use **lowercase with spaces, NO underscores** (e.g., `cinnamon stick 0001.jpg`, `shallots aug 0001.jpg`).
3. **Recipe alignment:** Only keep ingredients that appear in `cuisine_updated.csv`.
4. **Non-visual pantry items:** Documented in `additional_ingredients.md` for app UI checkboxes (flours, spice powders, oils/fats, liquids, basic staples, optional tiny seeds/dals).
5. **Recipe prep time cutoff:** Kept `prep_time <= 45` mins (plus 12 blank rows); removed `> 45` mins into backup.
6. **Dataset balancing:** Target **150 total / 120 `train` images per class**, stratified **80/10/10** (`seed=42`).
7. **Augmentation rule:** Never augment `validation/` or `test/`. For newly added Apify batches with `< 120` real train images, augment **`train/` only** tagged `aug` (no underscores) up to `120`.
8. **Duplicate policy:** Zero cross-class exact MD5 collisions allowed across the entire dataset.
9. **Budget:** Divided the Top 50 Apify scraping into 5 Groups × 10 classes to manage the \$5 Apify credit.

---

## 5. Renamed, Merged, Dropped & Pending Classes

### Renamed / Fixed
- `eggplant` → `brinjal`
- `chilli pepper` → `red chilli` (merged 75 existing fresh + 75 Apify dried)
- `jalepeno` → `jalapeno` *(later dropped as rare)*
- `raddish` → `radish`
- `sweetpotato` → `sweet potato`

### Dropped Classes (12 total)
- **Zero recipes in `cuisine_updated.csv` (5):** `blackberry`, `blueberry`, `rambutan`, `litchi`, `sapota`
- **Rare classes dropped per user request (7):** `olive`, `pear`, `jalapeno`, `turmeric root`, `jamun`, `banana flower`, `snake gourd`

### Pending (1 class)
- **`almonds`** (`raw almonds whole badam`) — hit Apify max charge limit before starting.

---

## 6. Dataset Stage Totals & Complete 113-Class Breakdown

### Stage Totals (Verified from `Combined Recipe Ingredients Dataset.zip`)
| Stage | Classes | Real Images | Aug Images (`train` only) | Train | Validation | Test | Total |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Base 64 (original produce + Apify + `red chilli`) | 64 | 9,375 | 0 | 7,499 | 937 | 939 | 9,375 |
| Groups 2–5 (`ds_top50.zip`) | 40 | 3,953 | 1,637 | 4,800 | 395 | 395 | 5,590 |
| Group 1 (2 uploaded CSVs) | 9 | 1,253 | 78 | 1,080 | 125 | 126 | 1,331 |
| **GRAND TOTAL** | **113** | **14,581** | **1,715** | **13,379** | **1,457** | **1,460** | **16,296** |

### Complete 113-Class Table (Alphabetical)
| Class | Train | Validation | Test | Total | Source |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `ajwain` | 120 | 9 | 8 | 137 | apify (87 real + 50 aug) |
| `amaranth leaves` | 120 | 15 | 15 | 150 | apify |
| `amla` | 120 | 15 | 15 | 150 | apify |
| `apple` | 120 | 15 | 15 | 150 | existing |
| `ash gourd` | 120 | 15 | 15 | 150 | apify |
| `avocado` | 120 | 15 | 15 | 150 | existing |
| `banana` | 120 | 15 | 15 | 150 | existing |
| `bay leaf` | 120 | 15 | 15 | 150 | apify (150 real) |
| `beetroot` | 87 | 11 | 11 | 109 | existing |
| `bitter gourd` | 120 | 10 | 10 | 140 | apify (100 real + 40 aug) |
| `black cardamom` | 120 | 11 | 11 | 142 | apify (108 real + 34 aug) |
| `black peppercorns` | 120 | 6 | 7 | 133 | apify (64 real + 69 aug) |
| `bottle gourd` | 120 | 9 | 9 | 138 | apify (91 real + 47 aug) |
| `bread` | 120 | 11 | 12 | 143 | apify (114 real + 29 aug) |
| `brinjal` | 120 | 15 | 15 | 150 | existing |
| `broccoli` | 120 | 15 | 15 | 150 | existing |
| `cabbage` | 81 | 10 | 10 | 101 | existing |
| `capsicum` | 120 | 15 | 15 | 150 | existing |
| `cardamom` | 120 | 15 | 15 | 150 | apify (150 real) |
| `carrot` | 120 | 15 | 15 | 150 | existing |
| `cashew nuts` | 120 | 15 | 15 | 150 | apify (150 real) |
| `cauliflower` | 120 | 15 | 15 | 150 | existing |
| `chana dal` | 120 | 10 | 10 | 140 | apify (98 real + 42 aug) |
| `chicken` | 120 | 11 | 12 | 143 | apify (114 real + 29 aug) |
| `chickpeas` | 120 | 11 | 11 | 142 | apify (108 real + 34 aug) |
| `cinnamon stick` | 120 | 15 | 15 | 150 | apify (150 real) |
| `cloves` | 120 | 15 | 15 | 150 | apify (150 real) |
| `cluster beans` | 120 | 15 | 15 | 150 | apify |
| `coconut` | 120 | 15 | 15 | 150 | apify (150 real) |
| `colocasia` | 120 | 15 | 15 | 150 | apify |
| `coriander leaves` | 120 | 15 | 15 | 150 | apify |
| `coriander seeds` | 120 | 6 | 7 | 133 | apify (65 real + 68 aug) |
| `corn` | 120 | 15 | 15 | 150 | existing |
| `cucumber` | 120 | 15 | 15 | 150 | existing |
| `cumin seeds` | 120 | 8 | 8 | 136 | apify (81 real + 55 aug) |
| `curry leaves` | 120 | 15 | 15 | 150 | apify |
| `custard apple` | 120 | 15 | 15 | 150 | apify |
| `dates` | 120 | 15 | 15 | 150 | existing |
| `dill leaves` | 120 | 10 | 10 | 140 | apify (100 real + 40 aug) |
| `dragonfruit` | 120 | 15 | 15 | 150 | existing |
| `drumstick` | 120 | 15 | 15 | 150 | apify |
| `drumstick leaves` | 120 | 12 | 12 | 144 | apify (119 real + 25 aug) |
| `egg` | 120 | 15 | 15 | 150 | apify |
| `fennel seeds` | 120 | 9 | 9 | 138 | apify (88 real + 50 aug) |
| `fenugreek leaves` | 118 | 15 | 15 | 148 | apify |
| `fenugreek seeds` | 120 | 9 | 9 | 138 | apify (92 real + 46 aug) |
| `fig` | 120 | 15 | 15 | 150 | existing |
| `fish` | 120 | 12 | 11 | 143 | apify (117 real + 26 aug) |
| `garlic` | 120 | 15 | 15 | 150 | existing |
| `ginger` | 120 | 15 | 15 | 150 | existing |
| `grapes` | 120 | 15 | 15 | 150 | existing |
| `green beans` | 120 | 14 | 14 | 148 | apify (142 real + 6 aug) |
| `green chilli` | 120 | 15 | 15 | 150 | apify (150 real) |
| `guava` | 120 | 15 | 15 | 150 | existing |
| `horse gram` | 120 | 11 | 11 | 142 | apify (108 real + 34 aug) |
| `jaggery` | 120 | 15 | 15 | 150 | apify (150 real) |
| `kalonji` | 120 | 9 | 9 | 138 | apify (91 real + 47 aug) |
| `kiwi` | 120 | 15 | 15 | 150 | existing |
| `kokum` | 120 | 12 | 12 | 144 | apify (121 real + 23 aug) |
| `lemon` | 120 | 15 | 15 | 150 | existing |
| `lettuce` | 100 | 12 | 13 | 125 | existing |
| `mace` | 120 | 9 | 9 | 138 | apify (88 real + 50 aug) |
| `mango` | 120 | 15 | 15 | 150 | existing |
| `masoor dal` | 120 | 11 | 11 | 142 | apify (110 real + 32 aug) |
| `mint leaves` | 120 | 15 | 15 | 150 | apify |
| `moong dal` | 120 | 10 | 10 | 140 | apify (101 real + 39 aug) |
| `moong sprouts` | 120 | 11 | 12 | 143 | apify (114 real + 29 aug) |
| `mushroom` | 120 | 15 | 15 | 150 | existing |
| `mustard seeds` | 120 | 10 | 11 | 141 | apify (104 real + 37 aug) |
| `mutton` | 120 | 12 | 12 | 144 | apify (121 real + 23 aug) |
| `oats` | 120 | 13 | 13 | 146 | apify (131 real + 15 aug) |
| `okra` | 120 | 15 | 15 | 150 | existing |
| `onion` | 120 | 15 | 15 | 150 | existing |
| `orange` | 120 | 15 | 15 | 150 | existing |
| `paneer` | 120 | 15 | 15 | 150 | apify |
| `papaya` | 120 | 11 | 11 | 142 | apify (109 real + 33 aug) |
| `paprika` | 65 | 8 | 8 | 81 | existing |
| `peanuts` | 120 | 15 | 15 | 150 | existing |
| `peas` | 120 | 15 | 15 | 150 | existing |
| `pineapple` | 120 | 15 | 15 | 150 | existing |
| `pistachios` | 120 | 9 | 8 | 137 | apify (86 real + 51 aug) |
| `poha` | 120 | 6 | 5 | 131 | apify (57 real + 74 aug) |
| `pomegranate` | 120 | 15 | 15 | 150 | existing |
| `poppy seeds` | 120 | 4 | 5 | 129 | apify (43 real + 86 aug) |
| `potato` | 120 | 15 | 15 | 150 | existing |
| `prawns` | 120 | 13 | 12 | 145 | apify (127 real + 18 aug) |
| `pumpkin` | 120 | 15 | 15 | 150 | existing |
| `radish` | 120 | 15 | 15 | 150 | existing |
| `raisins` | 120 | 4 | 4 | 128 | apify (42 real + 86 aug) |
| `raw banana` | 120 | 15 | 15 | 150 | apify |
| `raw jackfruit` | 120 | 15 | 15 | 150 | apify |
| `raw mango` | 120 | 15 | 15 | 150 | apify |
| `red chilli` | 120 | 15 | 15 | 150 | 75 existing + 75 apify |
| `rice` | 120 | 12 | 12 | 144 | apify (120 real + 24 aug) |
| `ridge gourd` | 118 | 15 | 15 | 148 | apify |
| `saffron` | 120 | 8 | 8 | 136 | apify (81 real + 55 aug) |
| `sesame seeds` | 120 | 10 | 10 | 140 | apify (101 real + 39 aug) |
| `shallots` | 120 | 5 | 6 | 131 | apify (53 real + 78 aug) |
| `soy beans` | 120 | 15 | 15 | 150 | existing |
| `spinach` | 120 | 15 | 15 | 150 | existing |
| `spring onion` | 120 | 15 | 15 | 150 | apify |
| `star anise` | 120 | 8 | 7 | 135 | apify (75 real + 60 aug) |
| `strawberry` | 120 | 15 | 15 | 150 | existing |
| `sweet potato` | 120 | 15 | 15 | 150 | existing |
| `tamarind` | 120 | 15 | 15 | 150 | apify |
| `tindora` | 120 | 15 | 15 | 150 | apify |
| `tomato` | 120 | 15 | 15 | 150 | existing |
| `toor dal` | 120 | 10 | 10 | 140 | apify (100 real + 40 aug) |
| `turnip` | 91 | 11 | 12 | 114 | existing |
| `urad dal` | 120 | 12 | 12 | 144 | apify (120 real + 24 aug) |
| `vermicelli` | 120 | 12 | 11 | 143 | apify (115 real + 28 aug) |
| `watermelon` | 120 | 15 | 15 | 150 | existing |
| `yam` | 119 | 15 | 15 | 149 | apify |

---

## 7. Current Files & Folder Inventory on Disk (as of 2026-12-25)

### Active Project Files
- `C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset.zip` — **1,820.29 MB**, 16,298 entries (`16,296` JPEGs + `dataset_summary.csv` + `README.md`)
- `C:\Users\lenovo\Downloads\ingredients\Group 1 Downloaded\` — raw cached downloads for the 9 Group 1 classes (150 each except `shallots`: 53)
- `C:\Users\lenovo\Downloads\ingredients\additional_ingredients.md` — categorized UI checkbox / pantry list with English recipe counts
- `C:\Users\lenovo\Downloads\Recipies\Final_recipe\cuisine_updated.csv` — **6.50 MB**, **2,723 rows** (filtered `<= 45` mins + 12 blank, includes `image_file`)
- `C:\Users\lenovo\Downloads\Recipies\Final_recipe\Images\` — **2,723** matching recipe images
- `C:\Users\lenovo\Downloads\Recipies\Final_recipe_removed_gt45\` — backup of removed `> 45` min recipes (`cuisine_updated_full_backup.csv` = 4,466 rows / 11.12 MB, `removed_gt45.csv` = 1,743 rows / 4.83 MB, `Images/` = 1,743 files)
- `C:\Users\lenovo\Downloads\Apify_data\` — 5 original Apify CSVs (28 Indian ingredients)
- `C:\Users\lenovo\Downloads\ds_top50.zip` — **561.4 MB**, 4,042 entries (40 classes from Groups 2–5)
- `C:\Users\lenovo\Downloads\apify_cache.zip` — **1.3 MB**, 9 cached JSON files from the Colab Apify run

### Cleaned Up / No Longer on Disk Inside `ingredients\`
The earlier extracted folders (`Fruits and Vegetables Images`, `Fruits and Vegetables Image Recognition Dataset`, `Combined Fruits and Vegetables Dataset`, `Combined Fruits and Vegetables Dataset (80-10-10 Balanced)`, `Apify Images Downloaded`, and the extracted `Combined Recipe Ingredients Dataset/` folder) are no longer present in `C:\Users\lenovo\Downloads\ingredients\`. The complete verified final dataset is preserved intact inside **`Combined Recipe Ingredients Dataset.zip`**.

### Other Files Observed in `Downloads\` (Not Created/Modified by This Pipeline)
- `FOOD-INGREDIENTS dataset.v1i.yolo26.zip` (507.8 MB)
- `FOOD-INGREDIENTS dataset.v4i.yolo26.zip` (639.4 MB)
- `best_swin_food101_model.pth`

---

## 8. Python Scripts Created (Scratch Directory)

Location: `C:\Users\lenovo\.gemini\antigravity\brain\ae66ec73-1eba-4136-b402-6cfed8c9795a\scratch\`

| Script | Size | Purpose |
| :--- | :---: | :--- |
| `parse_recipes.py` | 4.5 KB | Parsed recipe ingredients from `cuisine_updated.csv` (strict exclusion regex for powders, etc.) |
| `check_all_77_in_recipes.py` | 10.4 KB | Checked presence of all candidate classes (English + Hindi) inside `cuisine_updated.csv` |
| `download_apify.py` | 9.2 KB | Downloaded, validated & deduplicated 26 Indian ingredient classes from `Apify_data` CSVs |
| `build_final_71.py` | 10.1 KB | Merged existing + Apify classes, standardized names, capped at 150/class, split 80/10/10, zipped |
| `integrate_40.py` | 10.6 KB | Integrated 40 Groups 2–5 classes from `Downloads\`, dropped 49 dupes, augmented train to 120, rebuilt zip |
| `download_group1.py` | 8.9 KB | Downloaded full-res Group 1 images from the 2 uploaded CSVs (MD5 + `dHash` dedup vs existing 14,965) |
| `topup_group1_thumbs.py` | 6.8 KB | Topped up Group 1 using non-watermarked Google `thumbnailUrl`s (Hamming `<= 8` dedup) |
| `integrate_group1.py` | 11.2 KB | Split 80/10/10, augmented `shallots` train to 120, verified integrity, atomically rebuilt zip (113 classes) |

---

## 9. Known Issues, Caveats & Fixes Applied

| Area | Issue | Resolution / Status |
| :--- | :--- | :--- |
| Recipe regex parsing | `\bjeera\b` / `\belaichi\b` matched inside powder names | Fixed with strict exclusion regex (`powder`, `garlic`, etc.) |
| Recipe image mapping | Naive tail-match hit 27 collisions on duplicate URLs | Fixed using exact `+1` scraper offset starting at row `358` (4,466/4,466 unique) |
| Dataset 1 & 2 dupes | 99.5% MD5 overlap; two `1×1` px images; `Chilli Peper` casing split | Merged & deduplicated cleanly (`validation > test > train`) |
| Groups 2–5 dupes | 49 files collided across classes (mostly dal comparison photos) | Dropped all 49 colliding files; verified 0 cross-class MD5 collisions |
| Group 1 Apify limit | Max charge limit stopped mid-way through `shallots` (59 rows) before `almonds` | `shallots` topped up with 13 thumbs + 78 `aug` in `train/`; **`almonds` still pending** |
| Watermarked stock images | `coconut` had 69/180 URLs from watermarked stock domains | `coconut` currently contains **68** watermarked stock images (other Group 1 classes: 0–17) |
| Tiny seeds / dals / powders | Hard to detect reliably from wide kitchen-counter photos | Listed in `additional_ingredients.md` as recommended UI checkboxes |
| Classification vs YOLO | `Combined Recipe Ingredients Dataset.zip` has **classification folders only** (no bounding-box `.txt` labels) | Needs bounding-box labeling (or YOLO-World / Grounding DINO / OWLv2 auto-labeling) for multi-ingredient detection |

---

## 10. Recommended Next Steps

1. **Finish `almonds` (and optionally top up `shallots`):**
   - Collect `raw almonds whole badam` (150 images) and optionally ~100 more `shallots` images via another Apify run or free image search in Colab → brings the dataset to **114 classes**.
2. **Optional `coconut` cleanup:**
   - Replace the 68 watermarked stock photos in `coconut` with clean non-watermarked images if you want strictly watermark-free training data.
3. **Prepare for multi-ingredient YOLO detection on Google Colab:**
   - Test zero-shot detection first using **YOLO-World** on real multi-ingredient countertop photos.
   - Or inspect the two YOLO-formatted zips already in `Downloads\` (`FOOD-INGREDIENTS dataset.v1i.yolo26.zip` and `v4i.yolo26.zip`) to see if their classes/annotations overlap with your 113-class list.
   - Generate bounding-box `.txt` labels on your dataset + real multi-ingredient scenes (e.g., **Grounding DINO** / **OWLv2** auto-labeling + quick manual spot-check), then train YOLOv8/YOLOv11 on Colab GPU with **online augmentation**.
4. **Integrate UI checkboxes in the app:**
   - Pair camera detection output (fresh produce, meats, paneer, eggs, whole spices) with quick-select pantry toggles from `additional_ingredients.md` (oils, salt, spice powders, flours, liquids) to match recipes in `Final_recipe\cuisine_updated.csv`.
