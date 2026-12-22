# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Raporlarda ve alanlarda kullanılan metin biçimleri: süre, boyut, çubuk."""

import os


def ms_metin(ms: int) -> str:
    """90500 → '01:30.500'"""
    ms = max(0, int(ms))
    return f"{ms // 60000:02d}:{(ms % 60000) // 1000:02d}.{ms % 1000:03d}"


def metin_ms(metin: str) -> int:
    """'13.5', '13,5', '00:13.500', '1:02:03.250' → ms. Geçersizse -1."""
    try:
        parcalar = metin.strip().replace(",", ".").split(":")
        if len(parcalar) > 3:
            return -1
        saniye = float(parcalar[-1])
        ust = [int(p) for p in parcalar[:-1]]
        if saniye < 0 or any(p < 0 for p in ust):
            return -1
        for carpan, deger in zip((60, 3600), reversed(ust)):
            saniye += carpan * deger
        return int(round(saniye * 1000))
    except (ValueError, OverflowError, AttributeError):
        return -1


def ms_ffmpeg(ms: int) -> str:
    """ffmpeg'in -ss / -t biçimi: 'SS:DD:ss.mmm'"""
    ms = max(0, int(ms))
    return (f"{ms // 3600000:02d}:{(ms % 3600000) // 60000:02d}:"
            f"{(ms % 60000) // 1000:02d}.{ms % 1000:03d}")


def dosya_boyutu(yol: str) -> str:
    """'12.4 MB' — okunamazsa '?'"""
    try:
        n = os.path.getsize(yol)
    except OSError:
        return "?"
    if n < 1024:
        return f"{n} B"
    for birim in ("KB", "MB", "GB"):
        n /= 1024.0
        if n < 1024 or birim == "GB":
            return f"{n:.1f} {birim}"


def cubuk(n: int, en_cok: int, genislik: int = 22) -> str:
    """Metin raporlarında yatay çubuk: '████····'"""
    dolu = int(round(genislik * n / max(1, en_cok)))
    return "█" * dolu + "·" * (genislik - dolu)
