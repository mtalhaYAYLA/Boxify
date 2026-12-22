# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Bu bilgisayar Boxify için hazır mı?

İki yerden kullanılır: uygulamadaki Sistem Denetimi sayfası ve arayüz hiç
açılmıyorsa `python boxify.py --denetle`. Çıktıya kullanıcı adı ve dosya yolu
yazılmaz; destek isteyen kişi raporu düşünmeden paylaşabilsin.
"""

import importlib.metadata
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass

from .. import SURUM, proje
from . import ffmpeg

TAMAM, UYARI, HATA = "tamam", "uyari", "hata"
EN_AZ_DISK_GB = 10


@dataclass
class Madde:
    ad: str
    durum: str
    ayrinti: str
    cozum: str = ""


def _surum(paket: str) -> str:
    try:
        return importlib.metadata.version(paket)
    except importlib.metadata.PackageNotFoundError:
        return ""


def _paket(ad: str, paket: str, ne_icin: str) -> Madde:
    v = _surum(paket)
    return Madde(ad, TAMAM, v) if v else Madde(
        ad, HATA, f"kurulu değil — {ne_icin}", f"pip install {paket}")


def nvidia_kart() -> tuple:
    """(kart adı, sürücünün desteklediği CUDA) — kart yoksa ("", "")."""
    if not shutil.which("nvidia-smi"):
        return "", ""
    gizle = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        ad = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10, creationflags=gizle)
        tablo = subprocess.run(["nvidia-smi"], capture_output=True, text=True,
                               timeout=10, creationflags=gizle).stdout
    except (OSError, subprocess.SubprocessError):
        return "", ""
    if ad.returncode or not ad.stdout.strip():
        return "", ""
    cuda = tablo.split("CUDA Version:", 1)[1].split()[0] if "CUDA Version:" in tablo else ""
    return ad.stdout.strip().splitlines()[0], cuda


def torch_komutu(cuda: str) -> str:
    """Ekran kartını kullanan PyTorch'un kurulum komutu.

    Yeni kartlar (RTX 50) CUDA 12.8 ve üstünü ister; eski sürücü ise 13'ü
    çalıştıramaz. Sürücünün bildirdiği sürüm ikisini ayırıyor.
    """
    try:
        yeni = int(cuda.split(".")[0]) >= 13
    except ValueError:
        yeni = False
    return ("pip install --upgrade --force-reinstall torch torchvision --index-url "
            f"https://download.pytorch.org/whl/{'cu130' if yeni else 'cu126'}")


def _ekran_karti() -> Madde:
    ad = "Ekran kartı"
    if not _surum("torch"):
        return Madde(ad, HATA, "PyTorch kurulu değil", "pip install ultralytics")
    try:
        import torch
    except Exception as e:
        return Madde(ad, HATA, f"PyTorch açılamadı ({type(e).__name__})",
                     "pip install --upgrade --force-reinstall torch torchvision")
    if sys.platform == "darwin":
        if torch.backends.mps.is_available():
            return Madde(ad, TAMAM, "Apple MPS")
        return Madde(ad, UYARI, "MPS yok; işlemci kullanılacak, eğitim yavaş olur")
    kart, cuda = nvidia_kart()
    if torch.cuda.is_available():
        try:
            # Yeni kart + eski PyTorch'ta kart "var" görünür ama işlem patlar
            float((torch.ones(8, device="cuda") * 2).sum())
        except Exception:
            return Madde(ad, HATA, f"{kart}: kurulu PyTorch bu kartı çalıştıramıyor",
                         torch_komutu(cuda))
        gb = torch.cuda.get_device_properties(0).total_memory / 1024 ** 3
        return Madde(ad, TAMAM, f"{torch.cuda.get_device_name(0)}, {gb:.0f} GB, "
                                f"PyTorch {torch.__version__}")
    if kart:
        return Madde(ad, HATA, f"{kart} var ama PyTorch onu kullanmıyor; eğitim "
                               "işlemcide çok yavaş çalışır", torch_komutu(cuda))
    return Madde(ad, UYARI, "NVIDIA kart yok; etiketleme çalışır, eğitim yavaş olur")


def _yazma() -> Madde:
    ad, yol = "Ayar klasörü", os.path.join(proje.AYAR_DIZIN, ".deneme")
    try:
        os.makedirs(proje.AYAR_DIZIN, exist_ok=True)
        with open(yol, "w") as f:
            f.write("x")
        os.remove(yol)
    except OSError as e:
        return Madde(ad, HATA, f"yazılamıyor ({e.strerror})",
                     "Ev klasöründeki .config/boxify4 için yazma izni ver")
    return Madde(ad, TAMAM, "yazılabiliyor")


def _disk() -> Madde:
    bos = shutil.disk_usage(os.path.expanduser("~")).free / 1024 ** 3
    if bos < EN_AZ_DISK_GB:
        return Madde("Disk", UYARI, f"{bos:.0f} GB boş",
                     f"Eğitim için en az {EN_AZ_DISK_GB} GB yer aç")
    return Madde("Disk", TAMAM, f"{bos:.0f} GB boş")


def _ffmpeg() -> Madde:
    eksik = ffmpeg.eksik_olanlar()
    if eksik:
        return Madde("ffmpeg", UYARI, "yok — Video Kırpıcı ve Kare Alıcı kapalı",
                     ffmpeg.kurulum_ipucu().replace("Kurulum: ", ""))
    return Madde("ffmpeg", TAMAM, "kurulu")


def denetle() -> list:
    """Bütün maddeler. PyTorch yüklendiği için birkaç saniye sürebilir."""
    py = platform.python_version()
    maddeler = [
        Madde("Python", TAMAM, py) if sys.version_info >= (3, 9)
        else Madde("Python", HATA, py, "Python 3.9 ya da üstünü kur"),
        _paket("PyQt5", "PyQt5", "arayüz açılmaz"),
        _paket("ultralytics", "ultralytics", "eğitim ve otomatik etiketleme çalışmaz"),
        _ekran_karti(), _ffmpeg(), _disk(), _yazma(),
    ]
    mlflow = _surum("mlflow")
    maddeler.append(Madde("MLflow (isteğe bağlı)", TAMAM, mlflow or "kurulu değil"))
    return maddeler


def metin(maddeler: list) -> str:
    isaret = {TAMAM: "[ OK ]", UYARI: "[ ! ]", HATA: "[HATA]"}
    sat = [f"Boxify {SURUM} — {platform.system()} {platform.release()} "
           f"{platform.machine()}"]
    for m in maddeler:
        sat.append(f"{isaret[m.durum]:<7s}{m.ad}: {m.ayrinti}")
        if m.cozum:
            sat.append(f"         çözüm: {m.cozum}")
    return "\n".join(sat)
