import csv
import hashlib
import io
import os
import time
import urllib.error
import urllib.parse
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
TIMEOUT = 8
MIN_DIM = 200
MAX_SIDE = 1024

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
SKIP_DOMAINS = ("lookaside.instagram.com", "lookaside.fbsbx.com", "tiktok.com/api/img/")


def compute_dhash(img):
    g = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(g.getdata())
    bits = 0
    for r in range(8):
        rs = r * 9
        for c in range(8):
            bits = (bits << 1) | (1 if px[rs + c] > px[rs + c + 1] else 0)
    return f"{bits:016x}"


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 16), b""):
            h.update(ch)
    return h.hexdigest()


def is_watermarked(url):
    u = url.lower()
    return any(d in u for d in WATERMARK_DOMAINS)


def is_skipped(url):
    u = url.lower()
    return any(d in u for d in SKIP_DOMAINS)


def fetch_and_validate(url):
    # Encode spaces or non-ASCII safely if present
    try:
        parsed = urllib.parse.urlsplit(url)
        safe_url = urllib.parse.urlunsplit((
            parsed.scheme,
            parsed.netloc,
            urllib.parse.quote(parsed.path, safe="/%:@!$&'()*+,;=-._~"),
            urllib.parse.quote(parsed.query, safe="=&+%:@!$'()*,;-._~"),
            "",
        ))
    except Exception:
        safe_url = url

    req = urllib.request.Request(
        safe_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or "svg" in ctype or "xml" in ctype:
                return None
            data = resp.read(15 * 1024 * 1024)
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
            if max(w / h, h / w) > 3.5:
                return None
            if max(w, h) > MAX_SIDE:
                scale = MAX_SIDE / float(max(w, h))
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
            dh = compute_dhash(im)
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=92, optimize=True)
            out_bytes = buf.getvalue()
        md5 = hashlib.md5(out_bytes).hexdigest()
        return (out_bytes, md5, dh, rgb.size[0], rgb.size[1])
    except Exception:
        return None


def load_candidates():
    by_cls = {}
    for cls in sorted(QUERY_MAP.values()):
        by_cls[cls] = {"clean": [], "wm": [], "seen": set()}
    for f in CSV_FILES:
        with open(f, "r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                if (row.get("error") or "").strip():
                    continue
                q = (row.get("query") or "").strip()
                cls = QUERY_MAP.get(q)
                if not cls:
                    continue
                u = (row.get("imageUrl") or "").strip()
                if not u.startswith("http") or is_skipped(u):
                    continue
                if u in by_cls[cls]["seen"]:
                    continue
                by_cls[cls]["seen"].add(u)
                if is_watermarked(u):
                    by_cls[cls]["wm"].append(u)
                else:
                    by_cls[cls]["clean"].append(u)
    return by_cls


def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)

    # Index existing dataset MD5s to guarantee 0 collisions against all 104 existing classes
    ex_files = []
    for split in ("train", "validation", "test"):
        sp = os.path.join(DS_ROOT, split)
        for cls in os.listdir(sp):
            cp = os.path.join(sp, cls)
            if os.path.isdir(cp):
                for e in os.scandir(cp):
                    if e.is_file():
                        ex_files.append(e.path)
    print(f"Indexing {len(ex_files)} existing MD5s...", flush=True)
    with ThreadPoolExecutor(max_workers=8) as ex:
        global_md5 = set(ex.map(file_md5, ex_files, chunksize=250))

    by_cls = load_candidates()
    global_dh_by_cls = {}
    total_saved = 0
    report = []

    for i, cls in enumerate(sorted(by_cls.keys()), 1):
        cls_dir = os.path.join(OUT_DIR, cls)
        os.makedirs(cls_dir, exist_ok=True)
        seen_dh = set()
        saved = 0
        used_wm = 0

        # Resume support
        for fn in sorted(os.listdir(cls_dir)):
            fp = os.path.join(cls_dir, fn)
            if not os.path.isfile(fp):
                continue
            try:
                with open(fp, "rb") as fh:
                    b = fh.read()
                global_md5.add(hashlib.md5(b).hexdigest())
                with Image.open(io.BytesIO(b)) as im:
                    seen_dh.add(compute_dhash(im))
                saved += 1
            except Exception:
                pass

        failed = 0
        dups = 0

        def try_pool(pool, is_wm=False):
            nonlocal saved, failed, dups, used_wm
            if saved >= TARGET_PER_CLASS or not pool:
                return
            with ThreadPoolExecutor(max_workers=16) as ex:
                idx = 0
                while idx < len(pool) and saved < TARGET_PER_CLASS:
                    wave = pool[idx:idx + 35]
                    idx += 35
                    futs = [ex.submit(fetch_and_validate, u) for u in wave]
                    for fut in as_completed(futs):
                        res = fut.result()
                        if res is None:
                            failed += 1
                            continue
                        out_bytes, md5, dh, w, h = res
                        if saved >= TARGET_PER_CLASS:
                            continue
                        if md5 in global_md5 or dh in seen_dh:
                            dups += 1
                            continue
                        global_md5.add(md5)
                        seen_dh.add(dh)
                        saved += 1
                        if is_wm:
                            used_wm += 1
                        out_path = os.path.join(cls_dir, f"{cls} {saved:04d}.jpg")
                        with open(out_path, "wb") as out_f:
                            out_f.write(out_bytes)

        clean_pool = by_cls[cls]["clean"]
        wm_pool = by_cls[cls]["wm"]
        try_pool(clean_pool, is_wm=False)
        if saved < TARGET_PER_CLASS:
            try_pool(wm_pool, is_wm=True)

        global_dh_by_cls[cls] = len(seen_dh)
        total_saved += saved
        wm_note = f" (incl. {used_wm} wm)" if used_wm else ""
        print(
            f"[{i}/9] {cls:16s}: {saved:3d}/{TARGET_PER_CLASS} saved{wm_note} "
            f"| clean={len(clean_pool):3d}, wm={len(wm_pool):2d}, fail={failed:2d}, dup={dups:2d} | {time.time()-t0:.1f}s",
            flush=True,
        )
        report.append((cls, saved, used_wm, failed, dups))

    print(f"\nDONE in {time.time()-t0:.1f}s! Total saved: {total_saved}")
    short = [(c, s) for c, s, _, _, _ in report if s < TARGET_PER_CLASS]
    if short:
        print("Classes < 150:", short)


if __name__ == "__main__":
    main()
