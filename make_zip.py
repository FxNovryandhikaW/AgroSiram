"""Pengemas arsip pengumpulan UAS_Sispak_Kelompok2_B_AgroSiram.zip.

Menyertakan seluruh kode sumber, konfigurasi Streamlit, aset gambar, dokumen
luaran, berkas dependensi, README.md, dan DEPLOY.md; mengecualikan cache,
lingkungan virtual, serta berkas .zip itu sendiri.

Jalankan dengan:
    python make_zip.py
"""

from __future__ import annotations

import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ARCHIVE_NAME = "UAS_Sispak_Kelompok2_B_AgroSiram.zip"
ARCHIVE_PATH = BASE_DIR / ARCHIVE_NAME

EXCLUDED_DIRS: set[str] = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".git",
    ".idea",
    ".vscode",
    "venv",
    "env",
}
EXCLUDED_SUFFIXES: set[str] = {".pyc", ".pyo", ".pyd", ".zip"}


def _should_exclude(rel_path: Path) -> bool:
    """Kembalikan True apabila berkas/folder tidak boleh masuk arsip."""
    for part in rel_path.parts:
        if part in EXCLUDED_DIRS or part.startswith(".venv"):
            return True
    if rel_path.name.startswith("~$") or rel_path.name in {"Thumbs.db", ".DS_Store"}:
        return True
    if rel_path.as_posix() == ".streamlit/secrets.toml":
        return True
    return rel_path.suffix.lower() in EXCLUDED_SUFFIXES


def build_zip(out_path: Path = ARCHIVE_PATH) -> Path:
    """Bangun arsip ZIP dengan akar folder AgroSiram_Kelompok2_B/."""
    root_prefix = BASE_DIR.name
    files_to_pack = sorted(
        p for p in BASE_DIR.rglob("*")
        if p.is_file() and not _should_exclude(p.relative_to(BASE_DIR))
    )

    with zipfile.ZipFile(out_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for file_path in files_to_pack:
            arcname = f"{root_prefix}/{file_path.relative_to(BASE_DIR).as_posix()}"
            zf.write(file_path, arcname=arcname)
    return out_path


if __name__ == "__main__":
    created = build_zip()
    with zipfile.ZipFile(created, "r") as archive:
        entries = archive.infolist()
    print(f"[OK] Arsip dibuat: {created.name} ({created.stat().st_size:,} byte, {len(entries)} berkas)")
    for info in entries:
        print(f"  - {info.filename} ({info.file_size:,} byte)")
