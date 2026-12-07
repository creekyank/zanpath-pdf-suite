"""Zanpath PDF Suite Pro — Windows Desktop GUI & Batch CLI Engine.

Features:
- Batch Compress entire folders of PDFs (content stream compression + object dedup + metadata strip)
- Merge multiple PDFs or folders of PDFs in sorted order
- Split PDFs by page ranges (e.g. "1-3,5,8-10") with optional page rotation
- Convert folders of JPG/PNG/WebP images into multi-page PDF documents
- Generates CSV batch audit report with before/after KB & percentage saved

Usage (GUI):  python zanpath_pdf_pro.py
Usage (CLI):
  python zanpath_pdf_pro.py merge -o merged.pdf a.pdf b.pdf
  python zanpath_pdf_pro.py split -i input.pdf -o out.pdf --ranges "1-2,5" --rotate 90
  python zanpath_pdf_pro.py compress-dir -i ./raw_pdfs -o ./compressed_pdfs
  python zanpath_pdf_pro.py images-to-pdf -i ./photos -o album.pdf --quality 85
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Iterable

from PIL import Image
from pypdf import PdfReader, PdfWriter


def parse_ranges(spec: str, total_pages: int) -> list[int]:
    if not spec.strip():
        return list(range(total_pages))
    out: list[int] = []
    for part in spec.split(","):
        t = part.strip()
        if not t:
            continue
        if "-" in t:
            a_s, b_s = t.split("-", 1)
            a, b = int(a_s.strip()), int(b_s.strip())
            for p in range(max(1, a), min(total_pages, b) + 1):
                out.append(p - 1)
        else:
            p = int(t)
            if 1 <= p <= total_pages:
                out.append(p - 1)
    return out


def merge_pdfs(inputs: Iterable[Path], output_pdf: Path) -> dict[str, int]:
    writer = PdfWriter()
    files_merged = 0
    for p in inputs:
        reader = PdfReader(str(p))
        for page in reader.pages:
            writer.add_page(page)
        files_merged += 1
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with output_pdf.open("wb") as f:
        writer.write(f)
    return {"files": files_merged, "pages": len(writer.pages), "bytes": output_pdf.stat().st_size}


def split_pdf(input_pdf: Path, output_pdf: Path, ranges: str = "", rotate: int = 0) -> dict[str, int]:
    reader = PdfReader(str(input_pdf))
    indices = parse_ranges(ranges, len(reader.pages))
    writer = PdfWriter()
    for idx in indices:
        page = reader.pages[idx]
        if rotate % 360 != 0:
            page.rotate(rotate % 360)
        writer.add_page(page)
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with output_pdf.open("wb") as f:
        writer.write(f)
    return {"pages": len(writer.pages), "bytes": output_pdf.stat().st_size}


def compress_pdf(input_pdf: Path, output_pdf: Path, strip_metadata: bool = True, image_quality: int = 80) -> dict[str, float]:
    reader = PdfReader(str(input_pdf))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    for page in writer.pages:
        try:
            page.compress_content_streams()
        except Exception:
            pass
        for img in getattr(page, "images", []):
            try:
                img.replace(img.image, quality=image_quality)
            except Exception:
                pass
    if strip_metadata:
        writer.add_metadata({})
    try:
        writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
    except Exception:
        pass
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    with output_pdf.open("wb") as f:
        writer.write(f)
    before = input_pdf.stat().st_size
    after = output_pdf.stat().st_size
    saved_pct = round(max(0.0, (1.0 - after / max(before, 1)) * 100.0), 1)
    return {"before_bytes": before, "after_bytes": after, "saved_pct": saved_pct}


def batch_compress_dir(input_dir: Path, output_dir: Path, quality: int = 80) -> list[dict[str, object]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    for pdf in sorted(input_dir.rglob("*.pdf")):
        rel = pdf.relative_to(input_dir)
        dest = output_dir / rel
        stats = compress_pdf(pdf, dest, strip_metadata=True, image_quality=quality)
        rows.append({"file": str(rel), **stats})
    report = output_dir / "batch_compression_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["file", "before_bytes", "after_bytes", "saved_pct"])
        w.writeheader()
        w.writerows(rows)
    return rows


def images_to_pdf(input_dir: Path, output_pdf: Path, quality: int = 85) -> dict[str, int]:
    exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    img_paths = sorted(p for p in input_dir.iterdir() if p.suffix.lower() in exts)
    if not img_paths:
        raise ValueError(f"No images found in {input_dir}")
    rgb_imgs = [Image.open(p).convert("RGB") for p in img_paths]
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    rgb_imgs[0].save(str(output_pdf), save_all=True, append_images=rgb_imgs[1:], quality=quality)
    return {"pages": len(rgb_imgs), "bytes": output_pdf.stat().st_size}


def launch_gui() -> None:
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.title("Zanpath PDF Suite Pro (Windows Desktop Batch Edition)")
    root.geometry("680x440")
    root.configure(bg="#e0f2fe")

    tk.Label(root, text="Zanpath PDF Suite Pro — Windows Batch Desktop", font=("Segoe UI", 15, "bold"), bg="#e0f2fe", fg="#0c2d48").pack(pady=(16, 4))
    tk.Label(root, text="100% Offline Local PDF Merge · Split · Folder Batch Compress · Images to PDF", font=("Segoe UI", 10), bg="#e0f2fe", fg="#3d6480").pack(pady=(0, 14))

    status_var = tk.StringVar(value="Ready — choose a local PDF batch operation below.")

    def do_batch_compress() -> None:
        src = filedialog.askdirectory(title="Select Folder Containing PDFs")
        if not src:
            return
        dst = filedialog.askdirectory(title="Select Output Folder")
        if not dst:
            return
        rows = batch_compress_dir(Path(src), Path(dst))
        status_var.set(f"Compressed {len(rows)} PDFs -> {dst}/batch_compression_report.csv")
        messagebox.showinfo("Done", f"Batch compressed {len(rows)} PDF file(s)!")

    def do_merge() -> None:
        files = filedialog.askopenfilenames(title="Select PDFs to Merge", filetypes=[("PDF files", "*.pdf")])
        if len(files) < 2:
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not out:
            return
        res = merge_pdfs([Path(f) for f in files], Path(out))
        status_var.set(f"Merged {res['files']} PDFs ({res['pages']} pages) -> {out}")
        messagebox.showinfo("Merged", f"Merged {res['pages']} pages cleanly!")

    def do_img2pdf() -> None:
        src = filedialog.askdirectory(title="Select Folder of Images")
        if not src:
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not out:
            return
        res = images_to_pdf(Path(src), Path(out))
        status_var.set(f"Converted {res['pages']} images -> {out}")
        messagebox.showinfo("Done", f"Created {res['pages']}-page PDF!")

    frame = tk.Frame(root, bg="#ffffff", bd=1, relief="solid", padx=20, pady=20)
    frame.pack(padx=24, fill="both", expand=True)
    for label, cmd in [
        ("Batch Compress Folder of PDFs (+ CSV Audit Report)", do_batch_compress),
        ("Merge Multiple PDFs into One File", do_merge),
        ("Convert Folder of Images (JPG/PNG/WebP) to PDF", do_img2pdf),
    ]:
        tk.Button(frame, text=label, command=cmd, bg="#0284c7", fg="#ffffff", font=("Segoe UI", 11, "bold"), relief="flat", pady=10, cursor="hand2").pack(fill="x", pady=7)

    tk.Label(root, textvariable=status_var, bg="#e0f2fe", fg="#0369a1", font=("Segoe UI", 9, "bold")).pack(pady=10)
    root.mainloop()


def main() -> None:
    ap = argparse.ArgumentParser(description="Zanpath PDF Suite Pro CLI & GUI")
    sub = ap.add_subparsers(dest="cmd")

    p_m = sub.add_parser("merge")
    p_m.add_argument("-o", "--output", required=True)
    p_m.add_argument("inputs", nargs="+")

    p_s = sub.add_parser("split")
    p_s.add_argument("-i", "--input", required=True)
    p_s.add_argument("-o", "--output", required=True)
    p_s.add_argument("--ranges", default="")
    p_s.add_argument("--rotate", type=int, default=0)

    p_c = sub.add_parser("compress-dir")
    p_c.add_argument("-i", "--input-dir", required=True)
    p_c.add_argument("-o", "--output-dir", required=True)
    p_c.add_argument("--quality", type=int, default=80)

    p_i = sub.add_parser("images-to-pdf")
    p_i.add_argument("-i", "--input-dir", required=True)
    p_i.add_argument("-o", "--output", required=True)
    p_i.add_argument("--quality", type=int, default=85)

    args = ap.parse_args()
    if not args.cmd:
        launch_gui()
    elif args.cmd == "merge":
        print(merge_pdfs([Path(x) for x in args.inputs], Path(args.output)))
    elif args.cmd == "split":
        print(split_pdf(Path(args.input), Path(args.output), args.ranges, args.rotate))
    elif args.cmd == "compress-dir":
        print({"compressed": len(batch_compress_dir(Path(args.input_dir), Path(args.output_dir), args.quality))})
    elif args.cmd == "images-to-pdf":
        print(images_to_pdf(Path(args.input_dir), Path(args.output), args.quality))


if __name__ == "__main__":
    main()
