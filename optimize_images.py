"""
Optimize & Convert Images to WebP
Recursively walks image subdirectories (default: ./Images), scales any image whose
largest dimension exceeds 1000px down to max 1000px while preserving aspect ratio
and alpha transparency, saves as .webp, and deletes converted .jpg/.jpeg/.png files.

Usage:
    python optimize_images.py                 # Process ./Images in-place
    python optimize_images.py --dry-run       # Preview changes without modifying files
    python optimize_images.py --max-size 1000 --quality 85 --dir Images
"""

import argparse
from pathlib import Path
from PIL import Image, ImageOps

SOURCE_EXTS = {".jpg", ".jpeg", ".png"}
ALL_RASTER_EXTS = SOURCE_EXTS | {".webp"}
EXCLUDED_DIRS = {"continents_hd"}


def is_excluded(path: Path) -> bool:
    """Skip full-detail protected map folders and *_HD image files."""
    if any(part.lower() in EXCLUDED_DIRS for part in path.parts):
        return True
    if path.stem.lower().endswith("_hd"):
        return True
    return False


def has_transparency(img: Image.Image) -> bool:
    if img.mode in ("RGBA", "LA"):
        return True
    if img.mode == "P" and "transparency" in img.info:
        return True
    return False


def optimize_directory(root_dir: Path, max_size: int = 1000, quality: int = 85, dry_run: bool = False):
    if not root_dir.exists():
        print(f"Directory not found: {root_dir}")
        return

    converted = 0
    resized_webp = 0
    skipped = 0
    deleted = 0
    errors = 0
    bytes_before = 0
    bytes_after = 0

    candidates = sorted(
        p for p in root_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in ALL_RASTER_EXTS and not is_excluded(p)
    )

    for src_path in candidates:
        ext = src_path.suffix.lower()
        target_path = src_path.with_suffix(".webp")

        try:
            with Image.open(src_path) as raw_img:
                img = ImageOps.exif_transpose(raw_img)
                orig_w, orig_h = img.size
                needs_resize = max(orig_w, orig_h) > max_size

                if ext == ".webp" and not needs_resize:
                    skipped += 1
                    continue

                if needs_resize:
                    img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
                new_w, new_h = img.size

                # Preserve alpha transparency if present; otherwise convert to RGB
                if has_transparency(img):
                    img = img.convert("RGBA")
                elif img.mode != "RGB":
                    img = img.convert("RGB")

                orig_bytes = src_path.stat().st_size
                bytes_before += orig_bytes

                rel_src = src_path.relative_to(root_dir)
                rel_dst = target_path.relative_to(root_dir)
                size_note = f"{orig_w}x{orig_h} -> {new_w}x{new_h}" if needs_resize else f"{orig_w}x{orig_h}"

                if dry_run:
                    action = "RESIZE WEBP" if ext == ".webp" else "CONVERT & DELETE"
                    print(f"[DRY RUN] {action}: {rel_src} -> {rel_dst} ({size_note}, mode={img.mode})")
                    if ext == ".webp":
                        resized_webp += 1
                    else:
                        converted += 1
                        deleted += 1
                    continue

                # Write via temporary file so in-place .webp updates are safe
                tmp_path = target_path.with_name(target_path.stem + ".__tmp__.webp")
                img.save(tmp_path, format="WEBP", quality=quality, method=6)

            if not tmp_path.exists() or tmp_path.stat().st_size == 0:
                raise RuntimeError(f"Failed to write valid WebP for {src_path}")

            tmp_path.replace(target_path)
            new_bytes = target_path.stat().st_size
            bytes_after += new_bytes

            if ext in SOURCE_EXTS:
                src_path.unlink()
                converted += 1
                deleted += 1
                print(f"CONVERTED & DELETED: {rel_src} -> {rel_dst} ({size_note}, {orig_bytes // 1024}KB -> {new_bytes // 1024}KB)")
            else:
                resized_webp += 1
                print(f"RESIZED WEBP:        {rel_src} ({size_note}, {orig_bytes // 1024}KB -> {new_bytes // 1024}KB)")

        except Exception as exc:
            errors += 1
            print(f"ERROR processing {src_path}: {exc}")

    print("\n--- Summary ---")
    print(f"Converted (.jpg/.png -> .webp): {converted}")
    print(f"Resized existing .webp:         {resized_webp}")
    print(f"Skipped (already <= {max_size}px webp): {skipped}")
    print(f"Deleted original .jpg/.png:     {deleted}")
    print(f"Errors:                         {errors}")
    if not dry_run and bytes_before > 0:
        saved_kb = (bytes_before - bytes_after) / 1024
        pct = ((bytes_before - bytes_after) / bytes_before) * 100
        print(f"Disk space saved:               {saved_kb:.1f} KB ({pct:.1f}%)")


def main():
    parser = argparse.ArgumentParser(
        description="Resize images to max 1000px, convert to .webp with transparency, and delete .jpg/.png originals."
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).resolve().parent / "Images",
        help="Root images directory to process recursively (default: ./Images)",
    )
    parser.add_argument(
        "--max-size",
        type=int,
        default=1000,
        help="Maximum width or height in pixels (default: 1000)",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=85,
        help="WebP encoding quality 1-100 (default: 85)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview actions without converting or deleting any files",
    )
    args = parser.parse_args()
    optimize_directory(args.dir, max_size=args.max_size, quality=args.quality, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
