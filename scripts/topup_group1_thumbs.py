import csv
import hashlib
import io
import os
import time
import urllib.request
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image, ImageOps

warnings.filterwarnings("ignore")

CSV_FILES = [
    r"C:\Users\lenovo\.gemini\antigravity\brain\ae66ec73-1eba-4136-b402-6cfed8c9795a\.user_uploaded\media_1797954669287_8cc36744.csv",
    r"C:\Users\lenovo\.gemini\antigravity\brain\ae66ec73-1eba-4136-b402-6cfed8c9795a\.user_uploaded\media_1797954680190_0a6be0a3.csv",
]
OUT_DIR = r"C:\Users\lenovo\Downloads\ingredients\Group 1 Downloaded"
DS_ROOT = r"C:\Users\lenovo\Downloads\ingredients\Combined Recipe Ingredients Dataset"
TARGET_PER_CLASS = 150
TIMEOUT = 6
MIN_DIM = 200
MAX_HAMMING = 8

QUERY_MAP = {
    "whole brown coconut halved fresh": "coconut",
    "jaggery blocks gud india": "jaggery",
    "cinnamon sticks dalchini bark": "cinnamon stick",
    "green chilli fresh whole india": "green chilli",
    "whole cloves spice laung -garlic": "cloves",
    "raw cashew nuts whole kaju": "cashew nuts",
    "dried bay leaves tej patta": "bay leaf",
    "green cardamom pods elaichi whole": "cardamom",
    "shallots small sambar onions fresh": "shallots",
}
WATERMARK_DOMAINS = (
    "shutterstock.com", "istockphoto.com", "dreamstime.com", "alamy.com",
    "123rf.com", "vecteezy.com", "gettyimages.com", "stock.adobe.com",
    "depositphotos.com", "bigstockphoto.com", "freepik.com", "vectorstock.com",
    "pngtree.com", "clipart", "canstockphoto",
)


def compute_dhash_int(img):
    g = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(g.getdata())
    bits = 0
    for r in range(8):
        rs = r * 9
        for c in range(8):
            bits = (bits << 1) | (1 if px[rs + c] > px[rs + c + 1] else 0)
    return bits


def hamming(a, b):
    return (a ^ b).bit_count()


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 16), b""):
            h.update(ch)
    return h.hexdigest()


def is_watermarked(url):
    u = url.lower()
    return any(d in u for d in WATERMARK_DOMAINS)


def fetch_thumb(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or "svg" in ctype:
                return None
            data = resp.read(5 * 1024 * 1024)
        if len(data) < 2048:
            return None
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            if w < MIN_DIM or h < MIN_DIM:
                return None
            if max(w / h, h / w) > 3.5:
                return None
            dh = compute_dhash_int(im)
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=92, optimize=True)
            out_bytes = buf.getvalue()
        return (out_bytes, hashlib.md5(out_bytes).hexdigest(), dh)
    except Exception:
        return None


def main():
    t0 = time.time()
    # Load clean non-wm thumbnail URLs per class
    thumbs_by_cls = {cls: [] for cls in sorted(QUERY_MAP.values())}
    seen_t = {cls: set() for cls in sorted(QUERY_MAP.values())}
    for f in CSV_FILES:
        with open(f, "r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("error") or "").strip():
                    continue
                q = (row.get("query") or "").strip()
                cls = QUERY_MAP.get(q)
                if not cls:
                    continue
                img_u = (row.get("imageUrl") or "").strip()
                th_u = (row.get("thumbnailUrl") or "").strip()
                if not th_u.startswith("http") or is_watermarked(img_u):
                    continue
                if th_u in seen_t[cls]:
                    continue
                seen_t[cls].add(th_u)
                thumbs_by_cls[cls].append(th_u)

    # Index existing DS md5s quickly
    ex_files = []
    for split in ("train", "validation", "test"):
        sp = os.path.join(DS_ROOT, split)
        for cls in os.listdir(sp):
            cp = os.path.join(sp, cls)
            if os.path.isdir(cp):
                for e in os.scandir(cp):
                    if e.is_file():
                        ex_files.append(e.path)
    with ThreadPoolExecutor(max_workers=8) as ex:
        global_md5 = set(ex.map(file_md5, ex_files, chunksize=250))

    total_added = 0
    for i, cls in enumerate(sorted(thumbs_by_cls.keys()), 1):
        cls_dir = os.path.join(OUT_DIR, cls)
        existing = sorted(e.path for e in os.scandir(cls_dir) if e.is_file())
        saved = len(existing)
        seen_dh = []
        for fp in existing:
            with open(fp, "rb") as fh:
                b = fh.read()
            global_md5.add(hashlib.md5(b).hexdigest())
            with Image.open(io.BytesIO(b)) as im:
                seen_dh.append(compute_dhash_int(im))

        if saved >= TARGET_PER_CLASS:
            print(f"[{i}/9] {cls:16s}: already {saved}/{TARGET_PER_CLASS}", flush=True)
            continue

        added = 0
        dup_skip = 0
        fail_skip = 0
        pool = thumbs_by_cls[cls]
        with ThreadPoolExecutor(max_workers=16) as ex:
            idx = 0
            while idx < len(pool) and saved < TARGET_PER_CLASS:
                wave = pool[idx:idx + 40]
                idx += 40
                futs = [ex.submit(fetch_thumb, u) for u in wave]
                for fut in as_completed(futs):
                    res = fut.result()
                    if res is None:
                        fail_skip += 1
                        continue
                    out_bytes, md5, dh = res
                    if saved >= TARGET_PER_CLASS:
                        continue
                    if md5 in global_md5 or any(hamming(dh, old) <= MAX_HAMMING for old in seen_dh):
                        dup_skip += 1
                        continue
                    global_md5.add(md5)
                    seen_dh.append(dh)
                    saved += 1
                    added += 1
                    out_path = os.path.join(cls_dir, f"{cls} {saved:04d}.jpg")
                    with open(out_path, "wb") as out_f:
                        out_f.write(out_bytes)
        total_added += added
        print(f"[{i}/9] {cls:16s}: +{added:2d} thumbs -> {saved:3d}/{TARGET_PER_CLASS} (dup={dup_skip:3d}, fail={fail_skip:2d}) | {time.time()-t0:.1f}s", flush=True)

    print(f"\nDONE in {time.time()-t0:.1f}s! Added {total_added} unique non-watermarked thumbnails.")


if __name__ == "__main__":
    main()
