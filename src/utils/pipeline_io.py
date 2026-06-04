from __future__ import annotations

import calendar
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import pandas as pd


def get_week_suffix(year: int | None = None, week: int | None = None) -> str:
    now = datetime.now()
    iso_year, iso_week, _ = now.isocalendar()
    final_year = year if year is not None else iso_year
    final_week = week if week is not None else iso_week
    return f"{final_year}week{final_week:02d}"


# ── Monthly helpers ───────────────────────────────────────────────────────────

WEEK_SUFFIX_PATTERN = re.compile(r"^(\d{4})week(\d{1,2})$")


def get_month_suffix(year: int | None = None, month: int | None = None) -> str:
    """Return canonical monthly suffix, e.g. '2026-04'.

    If year or month is omitted, defaults to the previous calendar month
    relative to today (typical case: monthly review covers the just-finished
    month).
    """
    now = datetime.now()
    if year is None or month is None:
        first_of_this_month = date(now.year, now.month, 1)
        prev_month_last_day = first_of_this_month - timedelta(days=1)
        final_year = year if year is not None else prev_month_last_day.year
        final_month = month if month is not None else prev_month_last_day.month
    else:
        final_year, final_month = year, month
    return f"{final_year}-{final_month:02d}"


def get_month_suffix_from_env(default_previous: bool = True) -> str:
    suffix = os.getenv("PIPELINE_MONTH_SUFFIX", "").strip()
    if suffix:
        return suffix
    if default_previous:
        return get_month_suffix()
    raise ValueError("PIPELINE_MONTH_SUFFIX belum di-set")


def parse_month_suffix(month_suffix: str) -> tuple[int, int]:
    """Parse '2026-04' → (2026, 4)."""
    try:
        year_str, month_str = month_suffix.split("-")
        return int(year_str), int(month_str)
    except Exception as exc:
        raise ValueError(
            f"Format month suffix tidak valid: '{month_suffix}'. Harus 'YYYY-MM'."
        ) from exc


def iso_week_monday(iso_year: int, iso_week: int) -> date:
    """Monday (start) of the given ISO year + ISO week."""
    # ISO 8601: weeks start on Monday; %G/%V/%u are ISO-aware.
    return datetime.strptime(f"{iso_year}-W{iso_week:02d}-1", "%G-W%V-%u").date()


def weekly_suffixes_in_month(
    year: int,
    month: int,
    outputs_dir: str | Path = "outputs",
    base_name: str = "ticket_clusters",
    extension: str = "csv",
) -> list[str]:
    """Find weekly pipeline suffixes whose work covers the given month.

    Strategy: a weekly suffix `YYYYweekWW` is considered to belong to a month
    if ANY day of that ISO week falls in (year, month). This means a week
    that spans two months will be included in both monthly reports — that's
    intentional, since the weekly report covers the whole week.

    Only suffixes whose `{base_name}_{suffix}.{extension}` actually exists in
    `outputs_dir` are returned, sorted ascending by (iso_year, iso_week).
    """
    outputs_path = Path(outputs_dir)
    if not outputs_path.exists():
        return []

    target_first = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    target_last = date(year, month, last_day)

    found: list[tuple[int, int, str]] = []
    glob_pattern = f"{base_name}_*.{extension}"
    for fp in outputs_path.glob(glob_pattern):
        stem = fp.stem  # e.g. ticket_clusters_2026week13
        suffix_part = stem[len(base_name) + 1 :] if stem.startswith(base_name + "_") else ""
        m = WEEK_SUFFIX_PATTERN.match(suffix_part)
        if not m:
            continue
        iso_year = int(m.group(1))
        iso_week = int(m.group(2))
        try:
            mon = iso_week_monday(iso_year, iso_week)
        except ValueError:
            continue
        sun = mon + timedelta(days=6)
        # Overlap test: week intersects target month?
        if mon <= target_last and sun >= target_first:
            found.append((iso_year, iso_week, suffix_part))

    found.sort(key=lambda t: (t[0], t[1]))
    return [s for _, _, s in found]


def list_all_weekly_suffixes(
    outputs_dir: str | Path = "outputs",
    base_name: str = "ticket_clusters",
    extension: str = "csv",
) -> list[str]:
    """Return ALL weekly suffixes that have a `{base_name}_*.{extension}` file.

    Sorted ascending by (iso_year, iso_week). Used by trend analysis when no
    explicit lookback is requested — we use everything that's available.
    """
    outputs_path = Path(outputs_dir)
    if not outputs_path.exists():
        return []

    found: list[tuple[int, int, str]] = []
    for fp in outputs_path.glob(f"{base_name}_*.{extension}"):
        stem = fp.stem
        suffix_part = stem[len(base_name) + 1 :] if stem.startswith(base_name + "_") else ""
        m = WEEK_SUFFIX_PATTERN.match(suffix_part)
        if not m:
            continue
        found.append((int(m.group(1)), int(m.group(2)), suffix_part))

    found.sort(key=lambda t: (t[0], t[1]))
    return [s for _, _, s in found]


def group_weekly_suffixes_by_month(
    weekly_suffixes: list[str],
) -> list[tuple[str, list[str]]]:
    """Group a list of weekly suffixes by calendar month.

    A week that overlaps two months will appear in BOTH months' groups
    (intentional — same rule as weekly_suffixes_in_month).

    Returns a list of (month_suffix, [weekly_suffix, ...]) tuples sorted
    chronologically.
    """
    from collections import defaultdict

    buckets: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    for suffix in weekly_suffixes:
        m = WEEK_SUFFIX_PATTERN.match(suffix)
        if not m:
            continue
        iso_year = int(m.group(1))
        iso_week = int(m.group(2))
        try:
            mon = iso_week_monday(iso_year, iso_week)
        except ValueError:
            continue
        # Add this suffix to every calendar month touched by the week
        for offset in range(7):
            d = mon + timedelta(days=offset)
            key = f"{d.year}-{d.month:02d}"
            entry = (iso_year, iso_week, suffix)
            if entry not in buckets[key]:
                buckets[key].append(entry)

    grouped: list[tuple[str, list[str]]] = []
    for month_key in sorted(buckets.keys()):
        entries = sorted(set(buckets[month_key]), key=lambda t: (t[0], t[1]))
        grouped.append((month_key, [s for _, _, s in entries]))
    return grouped


def get_suffix_from_env(default_current: bool = True) -> str:
    suffix = os.getenv("PIPELINE_SUFFIX", "").strip()
    if suffix:
        return suffix
    if default_current:
        return get_week_suffix()
    raise ValueError("PIPELINE_SUFFIX is not set")


def build_output_path(base_name: str, suffix: str, extension: str = "csv") -> Path:
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir / f"{base_name}_{suffix}.{extension}"


# ── Date range helpers ────────────────────────────────────────────────────────

def parse_date_arg(date_str: str) -> date:
    """Parse tanggal format YYYY-MM-DD, kembalikan objek date."""
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(
            f"Format tanggal tidak valid: '{date_str}'. Harus 'YYYY-MM-DD'."
        ) from exc


def get_date_range_from_env() -> tuple[Optional[date], Optional[date]]:
    """Baca FILTER_START_DATE dan FILTER_END_DATE dari environment variables.

    Kembalikan (start_date, end_date) sebagai objek date, atau None jika tidak di-set.
    """
    start_str = os.getenv("FILTER_START_DATE", "").strip()
    end_str = os.getenv("FILTER_END_DATE", "").strip()

    start_date = parse_date_arg(start_str) if start_str else None
    end_date = parse_date_arg(end_str) if end_str else None

    return start_date, end_date


def filter_by_date_range(
    df: pd.DataFrame,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    date_col: str = "created_at",
) -> pd.DataFrame:
    """Filter DataFrame berdasarkan kolom tanggal (created_at).

    - start_date : inklusif (>= start_date)
    - end_date   : inklusif (<= end_date), tiket dibuat SEBELUM tengah malam hari berikutnya

    Jika start_date dan end_date keduanya None, DataFrame dikembalikan utuh tanpa filter.
    Baris dengan tanggal tidak valid (NaT) dikeluarkan jika salah satu filter aktif.
    """
    if start_date is None and end_date is None:
        return df

    if date_col not in df.columns:
        print(f"[WARN] Kolom '{date_col}' tidak ada — date filter dilewati.")
        return df

    parsed = pd.to_datetime(df[date_col], errors="coerce", utc=True)
    mask = pd.Series([True] * len(df), index=df.index)

    if start_date is not None:
        start_ts = pd.Timestamp(
            datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)
        )
        mask &= parsed >= start_ts
        print(f"[DATE FILTER] start_date >= {start_date}")

    if end_date is not None:
        # end_date inklusif: ambil tiket hingga akhir hari end_date
        end_ts = pd.Timestamp(
            datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=timezone.utc)
        )
        mask &= parsed <= end_ts
        print(f"[DATE FILTER] end_date   <= {end_date}")

    filtered = df[mask].copy()
    print(f"[DATE FILTER] {len(df)} → {len(filtered)} tiket setelah filter tanggal.")
    return filtered


def format_date_range_label(start_date: Optional[date], end_date: Optional[date]) -> str:
    """Kembalikan label periode untuk ditampilkan di laporan.

    Contoh: '23 Apr 2026 – 17 May 2026' atau 'All time' jika tidak ada filter.
    """
    if start_date is None and end_date is None:
        return "All time"
    start_label = start_date.strftime("%-d %b %Y") if start_date else "..."
    end_label = end_date.strftime("%-d %b %Y") if end_date else "..."
    return f"{start_label} – {end_label}"


def resolve_input_path(base_name: str, suffix: str, extension: str = "csv") -> Path:
    suffixed_path = build_output_path(base_name, suffix, extension)
    legacy_path = Path("outputs") / f"{base_name}.{extension}"

    if suffixed_path.exists():
        print(f"Using suffixed file: {suffixed_path}")
        return suffixed_path

    if legacy_path.exists():
        print(f"Suffixed file not found. Falling back to legacy file: {legacy_path}")
        return legacy_path

    raise FileNotFoundError(
        f"No file found for base_name='{base_name}'. "
        f"Expected: {suffixed_path} or {legacy_path}"
    )
