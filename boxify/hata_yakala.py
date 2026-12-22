# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Beklenmeyen hata uygulamayı kapatmasın.

PyQt5, bir düğmenin ya da iş parçacığının içinden yakalanmamış hata çıkınca
süreci düpedüz sonlandırır: kullanıcı yarım saatlik işin ortasında pencerenin
yok olduğunu görür, nedenini hiçbir yerde bulamaz. `kur()` bunun yerine hatayı
`~/.config/boxify4/hatalar.log` dosyasına yazar ve bir pencerede gösterir.

Bu bir emniyet ağıdır, hata yönetimi değil: beklenen hatalar (dosya yok, model
bozuk…) yine araçların içinde yakalanıp anlaşılır bir cümleyle söylenmeli.
"""

import os
import sys
import time
import traceback

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QMessageBox

from . import proje
from .dil import tr

EN_BUYUK = 1_000_000        # bayt; günlük bundan büyürse baştan başlar
_kopru = None               # tek örnek: silinirse sinyal de susar


def gunluk_yolu() -> str:
    return os.path.join(proje.AYAR_DIZIN, "hatalar.log")


def gunluge_yaz(metin: str):
    yol = gunluk_yolu()
    try:
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        buyuk = os.path.exists(yol) and os.path.getsize(yol) > EN_BUYUK
        with open(yol, "w" if buyuk else "a", encoding="utf-8") as f:
            f.write(time.strftime("── %Y-%m-%d %H:%M:%S ──\n") + metin + "\n")
    except OSError:
        pass                # günlük yazılamıyorsa hatanın kendisini gizleme


class _Kopru(QObject):
    """Hata başka iş parçacığında çıkmış olabilir; pencere yalnız arayüz iş
    parçacığında açılabilir. Sinyal bu geçişi kendiliğinden yapar."""

    hata = pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self._acik = False
        self.hata.connect(self._goster)

    def _goster(self, ozet: str, ayrinti: str):
        if self._acik:      # aynı hata her boyamada yinelenebilir
            return
        self._acik = True
        try:
            kutu = QMessageBox(
                QMessageBox.Critical, tr("Beklenmeyen hata"),
                tr("Bir şey ters gitti ama Boxify açık kaldı. Son yaptığın işin "
                   "sonucunu kontrol et."))
            kutu.setInformativeText(f"{ozet}\n\n{gunluk_yolu()}")
            kutu.setDetailedText(ayrinti)
            kutu.exec_()
        finally:
            self._acik = False


def _yakala(tur, deger, iz):
    if issubclass(tur, KeyboardInterrupt):
        sys.__excepthook__(tur, deger, iz)
        return
    ayrinti = "".join(traceback.format_exception(tur, deger, iz))
    if sys.stderr is not None:      # Windows'ta pythonw ile stderr yok
        sys.stderr.write(ayrinti)
    gunluge_yaz(ayrinti)
    _kopru.hata.emit(f"{tur.__name__}: {deger}", ayrinti)


def kur():
    """QApplication kurulduktan sonra, arayüz iş parçacığından bir kez çağır."""
    global _kopru
    if _kopru is None:
        _kopru = _Kopru()
    sys.excepthook = _yakala
