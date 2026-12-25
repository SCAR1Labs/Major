import os
import csv
import io
import time
import hashlib
import warnings
import urllib.request
import urllib.error
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image, ImageOps

warnings.filterwarnings("ignore")

APIFY_DIR = r"C:\Users\lenovo\Downloads\Apify_data"
OUT_DIR = r"C:\Users\lenovo\Downloads\ingredients\Apify Images Downloaded"
TARGET_PER_CLASS = 150
TIMEOUT = 8
MIN_DIM = 100

WATERMARK_DOMAINS = (
    "shutterstock.com", "istockphoto.com", "dreamstime.com", "alamy.com",
    "123rf.com", "vecteezy.com", "gettyimages.com", "stock.adobe.com",
    "depositphotos.com", "bigstockphoto.com", "freepik.com", "vectorstock.com",
    "pngtree.com", "clipart", "canstockphoto",
)

# Map Apify query -> standardized name (NO underscores, lowercase spaces)
QUERY_MAP = {
    'amaranth leaves': 'amaranth leaves',
    'thotakura amaranthus leaves': 'amaranth leaves',
    'amla fruit fresh': 'amla',
    'amla indian gooseberry': 'amla',
    'ash gourd': 'ash gourd',
    'ash gourd fresh whole vegetable': 'ash gourd',
    'banana blossom vegetable': 'banana flower',
    'banana flower': 'banana flower',
    'cluster beans': 'cluster beans',
    'gavar cluster beans fresh': 'cluster beans',
    'colocasia arbi': 'colocasia',
    'taro root fresh': 'colocasia',
    'coriander bunch fresh': 'coriander leaves',
    'coriander leaves fresh': 'coriander leaves',
    '"curry leaves" fresh bunch': 'curry leaves',
    'curry leaves': 'curry leaves',
    'custard apple': 'custard apple',
    'sitaphal fruit': 'custard apple',
    'drumstick vegetable moringa fresh -chicken': 'drumstick',
    'moringa drumstick pods': 'drumstick',
    'chicken eggs fresh': 'egg',
    'eggs white brown': 'egg',
    'fenugreek leaves fresh': 'fenugreek leaves',
    'methi leaves bunch': 'fenugreek leaves',
    'jamun fruit': 'jamun',
    'java plum fresh': 'jamun',
    # Skip litchi & sapota (0 recipes in cuisine_updated.csv)
    'mint leaves fresh': 'mint leaves',
    'pudina fresh bunch': 'mint leaves',
    'paneer block': 'paneer',
    'paneer cubes fresh': 'paneer',
    '"raw banana" fresh whole': 'raw banana',
    'raw banana': 'raw banana',
    'kathal raw jackfruit vegetable': 'raw jackfruit',
    'raw jackfruit': 'raw jackfruit',
    'green mango fresh whole': 'raw mango',
    'raw mango': 'raw mango',
    'dry red chilli': 'red chilli',
    'red chilli whole dried': 'red chilli',
    'ridge gourd': 'ridge gourd',
    'ridge gourd fresh vegetable': 'ridge gourd',
    'snake gourd': 'snake gourd',
    'snake gourd fresh vegetable': 'snake gourd',
    'spring onion': 'spring onion',
    'spring onion bunch fresh': 'spring onion',
    'tamarind fresh raw': 'tamarind',
    'tamarind pods': 'tamarind',
    'tindora fresh vegetable': 'tindora',
    'tindora ivy gourd': 'tindora',
    'fresh turmeric rhizome': 'turmeric root',
    'raw turmeric root': 'turmeric root',
    'elephant foot yam': 'yam',
    'elephant foot yam raw whole': 'yam',
    'suran yam vegetable': 'yam',
}

def compute_dhash(img):
    g = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(g.getdata())
    bits = 0
    for r in range(8):
        rs = r * 9
        for c in range(8):
            bits = (bits << 1) | (1 if px[rs + c] > px[rs + c + 1] else 0)
    return f"{bits:016x}"

def is_watermarked(url):
    u = url.lower()
    return any(d in u for d in WATERMARK_DOMAINS)

def fetch_and_validate(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or "svg" in ctype:
                return None
            data = resp.read(15 * 1024 * 1024)  # max 15 MB
        if len(data) < 2048:
            return None
        with Image.open(io.BytesIO(data)) as im:
            fmt = (im.format or "").upper()
            if fmt not in ("JPEG", "PNG", "WEBP", "MPO", "BMP"):
                return None
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            if w < MIN_DIM or h < MIN_DIM:
                return None
            # Reject extreme banners
            ratio = max(w / h, h / w)
            if ratio > 3.5:
                return None
            dh = compute_dhash(im)
            # Re-encode as clean RGB JPEG bytes (handles WEBP/PNG cleanly for YOLO!)
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=92)
            out_bytes = buf.getvalue()
        md5 = hashlib.md5(out_bytes).hexdigest()
        return (out_bytes, md5, dh, w, h)
    except Exception:
        return None

def load_candidates():
    by_cls = defaultdict(list)
    seen_urls = defaultdict(set)
    for fname in sorted(os.listdir(APIFY_DIR)):
        if not fname.endswith(".csv"):
            continue
        p = os.path.join(APIFY_DIR, fname)
        with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if (row.get("error") or "").strip():
                    continue
                q = (row.get("query") or "").strip()
                cls = QUERY_MAP.get(q)
                if not cls:
                    continue
                url = (row.get("imageUrl") or "").strip()
                if not url or not url.startswith("http"):
                    continue
                if url in seen_urls[cls]:
                    continue
                seen_urls[cls].add(url)
                by_cls[cls].append((url, (row.get("thumbnailUrl") or "").strip()))
    # Sort each class so non-watermarked URLs come first
    for cls in by_cls:
        clean = [x for x in by_cls[cls] if not is_watermarked(x[0])]
        wm = [x for x in by_cls[cls] if is_watermarked(x[0])]
        by_cls[cls] = clean + wm
    return by_cls

def download_class(cls, candidates):
    cls_dir = os.path.join(OUT_DIR, cls)
    os.makedirs(cls_dir, exist_ok=True)
    # Resume support: load existing files if any
    seen_md5 = set()
    seen_dh = set()
    saved = 0
    existing = sorted(os.listdir(cls_dir))
    for fn in existing:
        fp = os.path.join(cls_dir, fn)
        try:
            with open(fp, "rb") as f:
                data = f.read()
            seen_md5.add(hashlib.md5(data).hexdigest())
            with Image.open(io.BytesIO(data)) as im:
                seen_dh.add(compute_dhash(im))
            saved += 1
        except Exception:
            pass

    if saved >= TARGET_PER_CLASS:
        return saved, len(candidates), 0

    urls_clean = [u for u, _ in candidates if not is_watermarked(u)]
    urls_wm = [u for u, _ in candidates if is_watermarked(u)]
    failed = 0
    used_wm = 0

    def try_pool(pool, is_wm_pool=False):
        nonlocal saved, failed, used_wm
        if saved >= TARGET_PER_CLASS or not pool:
            return
        with ThreadPoolExecutor(max_workers=16) as ex:
            idx = 0
            # Submit in waves of 40 so we stop promptly once TARGET_PER_CLASS is hit
            while idx < len(pool) and saved < TARGET_PER_CLASS:
                wave = pool[idx:idx + 40]
                idx += 40
                futs = {ex.submit(fetch_and_validate, u): u for u in wave}
                for fut in as_completed(futs):
                    res = fut.result()
                    if res is None:
                        failed += 1
                        continue
                    out_bytes, md5, dh, w, h = res
                    if saved >= TARGET_PER_CLASS:
                        continue
                    if md5 in seen_md5 or dh in seen_dh:
                        continue
                    seen_md5.add(md5)
                    seen_dh.add(dh)
                    saved += 1
                    if is_wm_pool:
                        used_wm += 1
                    out_path = os.path.join(cls_dir, f"{cls}_{saved:04d}.jpg")
                    with open(out_path, "wb") as f:
                        f.write(out_bytes)

    try_pool(urls_clean, is_wm_pool=False)
    if saved < TARGET_PER_CLASS:
        try_pool(urls_wm, is_wm_pool=True)

    return saved, len(candidates), used_wm

def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    by_cls = load_candidates()
    print(f"Loaded {len(by_cls)} Apify classes (skipped litchi & sapota).", flush=True)
    total_saved = 0
    short = []
    for i, cls in enumerate(sorted(by_cls.keys()), start=1):
        cands = by_cls[cls]
        saved, n_cands, used_wm = download_class(cls, cands)
        total_saved += saved
        wm_note = f" (incl. {used_wm} wm)" if used_wm else ""
        print(f"[{i:2d}/{len(by_cls)}] {cls:20s}: {saved:3d}/{TARGET_PER_CLASS} saved from {n_cands:3d} URLs{wm_note} | {time.time()-t0:.1f}s", flush=True)
        if saved < TARGET_PER_CLASS:
            short.append((cls, saved))
    print(f"\nDONE in {time.time()-t0:.1f}s! Total saved={total_saved}, classes < {TARGET_PER_CLASS}: {short}", flush=True)

if __name__ == "__main__":
    main()
