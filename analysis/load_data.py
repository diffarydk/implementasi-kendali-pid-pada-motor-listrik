"""Pembaca log CSV hasil firmware (metadata `# KEY=value` + tabel data)."""

from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd

NUMERIC_COLUMNS = [
    "t_ms",
    "setpoint",
    "rpm_l",
    "rpm_r",
    "pwm_l",
    "pwm_r",
    "err_l",
    "err_r",
]

_DATA_ROW_RE = re.compile(r"^\s*-?\d")


def parse_meta(lines: list[str]) -> dict[str, str]:
    """Ambil pasangan KEY=value dari baris komentar `# ...`."""
    meta: dict[str, str] = {}
    for raw in lines:
        line = raw.strip()
        if not line.startswith("#"):
            continue
        body = line.lstrip("#").strip()
        for token in body.split():
            if "=" not in token:
                continue
            key, value = token.split("=", 1)
            key = key.strip().upper()
            value = value.strip()
            if key:
                meta[key] = value
    return meta


def load_log(path: str | Path) -> tuple[pd.DataFrame, dict[str, str]]:
    """Muat satu file log.

    Toleran terhadap baris banner di awal, baris komentar `#`, dan baris
    non-data (mis. RUN_DONE/READY) setelah data. Header yang dicari adalah
    baris yang diawali `t_ms,`.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)

    raw_lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()

    header_index = None
    for i, line in enumerate(raw_lines):
        if line.strip().lower().startswith("t_ms,"):
            header_index = i
            break

    if header_index is None:
        raise ValueError(f"Header CSV 't_ms,...' tidak ditemukan di {path}")

    meta = parse_meta(raw_lines[:header_index])

    data_lines = [raw_lines[header_index].strip()]
    for line in raw_lines[header_index + 1 :]:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        if _DATA_ROW_RE.match(stripped):
            data_lines.append(stripped)
        # Baris non-data (mis. RUN_DONE / READY / pesan STATUS) diabaikan.

    if len(data_lines) < 2:
        raise ValueError(f"Tidak ada baris data di {path}")

    df = pd.read_csv(io.StringIO("\n".join(data_lines)), skipinitialspace=True)
    df.columns = [str(c).strip() for c in df.columns]

    if "event" not in df.columns:
        df["event"] = ""
    df["event"] = df["event"].fillna("").astype(str).str.strip()

    missing = [c for c in ["t_ms", "setpoint", "rpm_l", "rpm_r", "pwm_l", "pwm_r", "err_l", "err_r"] if c not in df.columns]
    if missing:
        raise ValueError(f"Kolom wajib tidak ditemukan di {path}: {missing}")

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["t_ms", "rpm_l", "rpm_r"]).reset_index(drop=True)
    return df, meta


def collect_csv(inputs: list[str]) -> list[Path]:
    """Kumpulkan file CSV dari daftar file/folder (urut nama)."""
    files: list[Path] = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            files.extend(sorted(p.glob("*.csv")))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(p)

    # Unik, urut berdasarkan nama file
    seen = set()
    unique: list[Path] = []
    for f in sorted(files, key=lambda x: x.name.lower()):
        key = str(f.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def meta_float(meta: dict[str, str], key: str, default: float = float("nan")) -> float:
    try:
        return float(meta.get(key.upper(), default))
    except (TypeError, ValueError):
        return default


def meta_int(meta: dict[str, str], key: str, default: int = 0) -> int:
    try:
        return int(round(float(meta.get(key.upper(), default))))
    except (TypeError, ValueError):
        return default


def time_seconds(df: pd.DataFrame) -> "pd.Series":
    return df["t_ms"].astype(float) / 1000.0
