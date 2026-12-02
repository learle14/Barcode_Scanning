import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import pymupdf 
from pyzbar import pyzbar
from pyzbar.pyzbar import ZBarSymbol

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}


def load_pages(path: Path, dpi: int) -> list[np.ndarray]:
    """Return a list of grayscale images. PDFs give one image per page; photos give one."""
    if path.suffix.lower() == ".pdf":
        pages = []
        with pymupdf.open(path) as doc:
            for page in doc:
                # render the page straight to grayscale, color doesn't help barcodes anyway
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
                pages.append(np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w))
        return pages

    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    return [img]


def otsu(img):
    # let Otsu pick the black/white cutoff for us, saves tuning a threshold by hand
    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def rotate(img, angle):
    # rotate around the center, but grow the canvas so the corners don't get chopped off
    h, w = img.shape[:2]
    center = (w / 2, h / 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos = abs(M[0, 0])
    sin = abs(M[0, 1])
    new_w = int(w * cos + h * sin)
    new_h = int(h * cos + w * sin)

    # shift so the image stays centered in the bigger canvas
    M[0, 2] += (new_w / 2) - center[0]
    M[1, 2] += (new_h / 2) - center[1]
    rotated = cv2.warpAffine(img, M, (new_w, new_h), borderValue=255)  # fill with white
    return rotated


def locate_candidates(gray, max_candidates=5):
    # barcodes are basically a pile of strong vertical edges, so look at the
    # gradient magnitude and see where that's dense
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.convertScaleAbs(cv2.magnitude(gx, gy))

    # blur it into blobs, then threshold
    mag = cv2.blur(mag, (9, 9))
    _, mask = cv2.threshold(mag, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # wide kernel glues the individual bars together into one solid rectangle,
    # then erode/dilate cleans up the small specks
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (31, 11))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.erode(mask, None, iterations=4)
    mask = cv2.dilate(mask, None, iterations=4)

    # biggest blobs first, no point checking a ton of tiny ones
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:max_candidates]

    boxes = []
    for c in contours:
        (cx, cy), (w, h), angle = cv2.minAreaRect(c)
        # make sure "w" is the long side so the angle makes sense
        if w < h:
            w, h = h, w
            angle += 90

        # barcodes are long and skinny, skip anything that's too square
        if h == 0 or w / h < 2:
            continue
        boxes.append(((cx, cy), (w, h), angle))
    return boxes


def decode_candidates(gray, debug_path=None):
    # shrink to a fixed width so the kernel sizes above behave the same on every image
    scale = 1500 / gray.shape[1]
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    boxes = locate_candidates(small)
    if debug_path:
        # draw the boxes we found so it's easy to see what the locator is doing
        vis = cv2.cvtColor(small, cv2.COLOR_GRAY2BGR)
        for box in boxes:
            pts = cv2.boxPoints(box).astype(int)
            cv2.drawContours(vis, [pts], 0, (0, 0, 255), 3)
        cv2.imwrite(debug_path, vis)

    for (cx, cy), (w, h), angle in boxes:
        # straighten the image so the barcode is horizontal
        M = cv2.getRotationMatrix2D((cx, cy), angle, 1.0)
        level = cv2.warpAffine(small, M, (small.shape[1], small.shape[0]), borderValue=255)

        # crop around the box with a bit of padding (the quiet zone matters for decoding)
        pad = 20
        y0, y1 = max(0, int(cy - h / 2 - pad)), int(cy + h / 2 + pad)
        x0, x1 = max(0, int(cx - w / 2 - pad)), int(cx + w / 2 + pad)
        crop = level[y0:y1, x0:x1]
        if crop.size == 0:
            continue

        # try the plain crop first, then a black/white version
        for name, img in (("located", crop), ("located_otsu", otsu(crop))):
            results = pyzbar.decode(img, symbols=[ZBarSymbol.CODE128])
            if results:
                return name, results
    return None, []


def preprocess_variants(gray: np.ndarray):
    # fallback: throw a bunch of different versions of the image at the decoder
    yield "original", gray
    yield "otsu", otsu(gray)
    # a few sizes and tilts, since pyzbar can be picky about both
    for target_w in (2000, 1500, 1000):
        scale = target_w / gray.shape[1]
        img = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        for angle in (-45, -30, -15, 15, 30, 45):
            yield f"s{scale}_rot{angle}_otsu", otsu(rotate(img, angle))


def to_dicts(results):
    return [{"data": r.data.decode("utf-8"), "type": r.type, "rect": tuple(r.rect)} for r in results]


def scan_image(gray: np.ndarray, debug_path=None) -> dict:
    """Try the locate-and-crop search once, then each preprocessing variant, until one decodes."""
    # the smart locator goes first, it's the one that usually works
    method, results = decode_candidates(gray, debug_path=debug_path)
    if results:
        return {"found": True, "method": method, "barcodes": to_dicts(results)}

    # if that missed, brute force through the variants
    for name, img in preprocess_variants(gray):
        results = pyzbar.decode(img, symbols=[ZBarSymbol.CODE128])
        if results:
            return {"found": True, "method": name, "barcodes": to_dicts(results)}
    return {"found": False, "method": None, "barcodes": []}


def main():
    parser = argparse.ArgumentParser(description="Scan barcodes from slips and photos.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--dpi", type=int, default=200, help="render DPI for PDFs")
    parser.add_argument("--debug", action="store_true", help="write debug_located.png (candidate boxes)")
    args = parser.parse_args()

    # fail with a readable message instead of a wall of traceback
    if not args.folder.is_dir():
        sys.exit(f"Folder not found: {args.folder.resolve()}\n"
                 "Run the script from the folder that contains it, or pass the full path.")

    files = sorted(p for p in args.folder.iterdir()
                   if p.suffix.lower() in IMAGE_EXTS | {".pdf"})
    if not files:
        sys.exit(f"No PDFs or images found in {args.folder}")

    hits = 0
    total = 0
    for path in files:
        # a PDF can have several pages, so each page counts as its own scan
        for page_num, gray in enumerate(load_pages(path, args.dpi), start=1):
            total += 1
            result = scan_image(gray, debug_path="debug_located.png" if args.debug else None)
            label = f"{path.name}" + (f" [p{page_num}]" if path.suffix.lower() == ".pdf" else "")
            if result["found"]:
                hits += 1
                values = ", ".join(f"{b['data']} ({b['type']})" for b in result["barcodes"])
                print(f"OK         {label:45s} {values}   via {result['method']}")
            else:
                print(f"NOT FOUND  {label:45s} size={gray.shape[1]}x{gray.shape[0]}")

    print(f"\nDecoded {hits}/{total} ({100 * hits / total:.0f}%)")


if __name__ == "__main__":
    main()