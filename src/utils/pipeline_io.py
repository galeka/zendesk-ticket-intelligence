from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path


def get_week_suffix(year: int | None = None, week: int | None = None) -> str:
    now = datetime.now()
    iso_year, iso_week, _ = now.isocalendar()
    final_year = year if year is not None else iso_year
    final_week = week if week is not None else iso_week
    return f"{final_year}week{final_week:02d}"


def get_suffix_from_env(default_current: bool = True) -> str:
    suffix = os.getenv("PIPELINE_SUFFIX", "").strip()
    if suffix:
        return suffix
    if default_current:
        return get_week_suffix()
    raise ValueError("PIPELINE_SUFFIX belum di-set")


def build_output_path(base_name: str, suffix: str, extension: str = "csv") -> Path:
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir / f"{base_name}_{suffix}.{extension}"


def resolve_input_path(base_name: str, suffix: str, extension: str = "csv") -> Path:
    suffixed_path = build_output_path(base_name, suffix, extension)
    legacy_path = Path("outputs") / f"{base_name}.{extension}"

    if suffixed_path.exists():
        print(f"Pakai file suffix: {suffixed_path}")
        return suffixed_path

    if legacy_path.exists():
        print(f"File suffix tidak ada. Fallback ke file lama: {legacy_path}")
        return legacy_path

    raise FileNotFoundError(
        f"File tidak ditemukan untuk base_name='{base_name}'. "
        f"Coba cek: {suffixed_path} atau {legacy_path}"
    )
