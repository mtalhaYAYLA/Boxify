# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""İş sürerken pencere kapatma.

`QThread.wait(ms)` süre dolunca False döner ve iş sürmeye devam eder. Araçlar
bu sonuca bakmadan kapanıyordu: iş yarım kalıyor, ebeveyni olan iş parçacığı
ise "Destroyed while thread is still running" ile programı çökertiyordu.

Kullanım:

    def closeEvent(self, olay):
        if not kapanabilir(self, self._worker):
            olay.ignore()
            return
        super().closeEvent(olay)

İş kısa sürede durmazsa pencere açık kalır ve iş bitince kendiliğinden kapanır.
"""

import time

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox

BEKLE_MS = 2000      # arayüz en çok bu kadar bekletilir
YOKLAMA_MS = 200


def suruyor(isci) -> bool:
    try:
        return isci is not None and isci.isRunning()
    except RuntimeError:     # Qt nesnesi silinmiş: iş çoktan bitti
        return False


def kapanis_bekliyor(pencere) -> bool:
    """Kapatma istendi, işin durması bekleniyor."""
    return getattr(pencere, "_kapanis_saati", None) is not None


def kapanabilir(pencere, *isciler) -> bool:
    """İşçileri durdurur; pencere şimdi kapanabilirse True döner."""
    surenler = [i for i in isciler if suruyor(i)]
    if surenler and kapanis_bekliyor(pencere):
        # İkinci kapatma isteği: takılan bir iş kullanıcıyı içeride tutmasın
        if QMessageBox.question(
                pencere, "İş sürüyor",
                "İş henüz durmadı; bitince pencere kendiliğinden kapanacak.\n"
                "Beklemeden kapatılsın mı? (Çıktı yarım kalabilir.)",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return False
        for isci in surenler:
            if suruyor(isci):
                # Ebeveyniyle birlikte silinirse Qt programı çökertir
                isci.setParent(None)
        surenler = []

    for isci in surenler:
        for ad in ("iptal", "cancel", "stop", "durdur"):
            if hasattr(isci, ad):
                getattr(isci, ad)()
                break
    son = time.monotonic() + BEKLE_MS / 1000
    for isci in surenler:
        isci.wait(max(0, int((son - time.monotonic()) * 1000)))
    if any(suruyor(i) for i in surenler):
        _bitince_kapat(pencere, surenler)
        return False

    saat = getattr(pencere, "_kapanis_saati", None)
    if saat is not None:
        saat.stop()
        pencere._kapanis_saati = None
    return True


def _bitince_kapat(pencere, surenler):
    for p in {pencere, pencere.window()}:
        if isinstance(p, QMainWindow):
            p.statusBar().showMessage("İş durduruluyor; bitince pencere kapanacak…")
    saat = QTimer(pencere)

    def yokla():
        # Açık bir uyarı varsa kullanıcı onu okuyup kapatana kadar bekle
        kutu = QApplication.activeModalWidget()
        if any(suruyor(i) for i in surenler) or kutu not in (None, pencere.window()):
            return
        saat.stop()
        pencere._kapanis_saati = None
        # Araç Boxify kabuğunun içindeyse kapatılmak istenen kabuktur
        pencere.window().close()

    saat.timeout.connect(yokla)
    saat.start(YOKLAMA_MS)
    pencere._kapanis_saati = saat
