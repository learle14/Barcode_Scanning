import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import pymupdf  # pip install pymupdf
from pyzbar import pyzbar

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}


def load_pages(path: Path, dpi: int) -> list[np.ndarray]:
    """Return a list of grayscale images. PDFs give one image per page; photos give one."""
    if path.suffix.lower() == ".pdf":
        pages = []
        with pymupdf.open(path) as doc:
            for page in doc:
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
                pages.append(np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w))
        return pages

    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    return [img]


def preprocess_variants(gray: np.ndarray):

    yield "original", gray
    # TODO: yield "resized", ...
    # TODO: yield "adaptive_thresh", ...


def scan_image(gray: np.ndarray) -> dict:
    """Try each preprocessing variant until one decodes. Return what was found and how."""
    for name, img in preprocess_variants(gray):
        results = pyzbar.decode(img)
        if results:
            return {
                "found": True,
                "method": name,
                "barcodes": [
                    {"data": r.data.decode("utf-8"), "type": r.type, "rect": tuple(r.rect)}
                    for r in results
                ],
            }
    return {"found": False, "method": None, "barcodes": []}


def main():
    parser = argparse.ArgumentParser(description="Scan barcodes from slips and photos.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--dpi", type=int, default=200, help="render DPI for PDFs")
    args = parser.parse_args()

    files = sorted(p for p in args.folder.iterdir()
                   if p.suffix.lower() in IMAGE_EXTS | {".pdf"})
    if not files:
        sys.exit(f"No PDFs or images found in {args.folder}")

    hits = 0
    total = 0
    for path in files:
        for page_num, gray in enumerate(load_pages(path, args.dpi), start=1):
            total += 1
            result = scan_image(gray)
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