# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Bütün araçlar: iş sürerken kapatma (bkz. boxify/araclar/ortak/kapanis.py).

Her araca, durdurma isteğini dinlemeyen kısa bir sahte iş verilir. Pencere iş
sürerken kapanmamalı, iş bitince kendiliğinden kapanmalı.
"""

import importlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import yolu_kur, gecici, gecici_ayar, sil, Rapor   # noqa: E402

yolu_kur(sahte_ultralytics=True)

ARACLAR = [
    ("video_kirpici", "MainWindow", "_worker"),
    ("veri_denetci", "MainWindow", "_worker"),
    ("veri_denetci", "MainWindow", "_split_worker"),
    ("veri_ice_aktar", "IceAktarDialog", "_worker"),
    ("veri_birlestir", "BirlestirDialog", "_worker"),
    ("dogruluk_kiyasi", "MainWindow", "_worker"),
    ("model_karsilastir", "MainWindow", "_worker"),
    ("model_karsilastir", "MainWindow", "_sinif_yukleyiciler"),
    ("hata_analizi", "MainWindow", "_worker"),
    ("hata_analizi", "MainWindow", "_sinif_yukleyici"),
    ("model_export", "MainWindow", "_worker"),
    ("oto_label", "MainWindow", "_worker"),
    ("oto_label", "MainWindow", "_sinif_yukleyici"),
    ("egitim", "MainWindow", "_worker"),
    ("egitim", "MainWindow", "_denetim"),
    ("labelapp.ui.main_window", "MainWindow", "_kucuk_isci"),
]


def main() -> int:
    from PyQt5.QtCore import QThread
    from PyQt5.QtWidgets import QApplication, QMessageBox, QWidget
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    _ayar, geri_al = gecici_ayar()
    from boxify.araclar.ortak import kapanis
    r = Rapor("Araçlar: iş sürerken kapatma")
    kok = gecici("kapanis_arac")
    eski = kapanis.BEKLE_MS, kapanis.YOKLAMA_MS, QMessageBox.question, QMessageBox.critical
    kapanis.BEKLE_MS, kapanis.YOKLAMA_MS = 50, 20
    cevap, sorular, uyarilar = [QMessageBox.Yes], [], []
    QMessageBox.question = staticmethod(lambda *a, **k: sorular.append(a[1]) or cevap[0])
    QMessageBox.critical = staticmethod(lambda *a, **k: uyarilar.append(a[2]))
    isler = []

    class Inatci(QThread):
        def __init__(self, sure=0.4, parent=None):
            super().__init__(parent)
            self.sure, self.istek = sure, 0
            isler.append(self)

        def cancel(self):
            self.istek += 1

        def durdur(self):       # etiketleyici kapanırken bir kez daha çağırıyor
            pass

        def run(self):
            time.sleep(self.sure)

    def bekle(kosul, sn=5.0):
        son = time.monotonic() + sn
        while not kosul() and time.monotonic() < son:
            app.processEvents()
            time.sleep(0.01)
        return kosul()

    try:
        for modul, sinif, alan in ARACLAR:
            w = getattr(importlib.import_module("boxify.araclar." + modul), sinif)()
            w.show()
            isci = Inatci()
            if alan == "_sinif_yukleyiciler":
                w._sinif_yukleyiciler["m"] = isci
            else:
                setattr(w, alan, isci)
            isci.start()
            kapandi = w.close()
            acik_kaldi = not kapandi and w.isVisible() and isci.isRunning()
            sonunda = bekle(lambda: not w.isVisible()) and not isci.isRunning()
            r.kontrol(acik_kaldi and sonunda and isci.istek == 1,
                      f"{modul} {alan}", str((acik_kaldi, sonunda, isci.istek)))

        # Kapat düğmesi / Esc
        from boxify.araclar.veri_birlestir import BirlestirDialog
        d = BirlestirDialog()
        d.show()
        d._worker = Inatci()
        d._worker.start()
        d.reject()
        r.kontrol(d.isVisible() and bekle(lambda: not d.isVisible()),
                  "iletişim kutusunda Esc de işi bekliyor")

        # Takılan iş kullanıcıyı içeride tutmamalı
        from boxify.araclar.oto_label import MainWindow as OL
        w = OL()
        w.show()
        w._worker = Inatci(1.0, w)
        w._worker.start()
        w.close()
        cevap[0] = QMessageBox.No
        kaldi = not w.close()
        cevap[0] = QMessageBox.Yes
        r.kontrol(kaldi and w.close() and isler[-1].isRunning() and isler[-1].parent() is None,
                  "ikinci kapatma soruyor, Evet denince beklemeden kapanıyor")

        # Etiketleyicinin eğitim penceresi
        from boxify.araclar.labelapp.ui.training_dialog import TrainingDialog

        class Veri:
            images, son_grup_sayisi = [], 0

            def __getattr__(self, ad):
                return lambda *a, **k: None if ad == "find_existing_yaml" else []
        d = TrainingDialog(Veri())
        d.show()
        d._thread = Inatci()
        d._thread.start()
        cevap[0] = QMessageBox.No
        d.close()
        kaldi = d.isVisible() and d._thread.istek == 0
        cevap[0] = QMessageBox.Yes
        d.close()
        r.kontrol(kaldi and d._thread.istek == 1 and bekle(lambda: not d.isVisible()),
                  "etiketleyici eğitimi: Hayır sürdürüyor, Evet durdurup kapatıyor")

        # Kabuk
        from boxify.ana_pencere import AnaPencere

        class Sayfa(QWidget):
            izin = True

            def closeEvent(self, olay):
                olay.accept() if self.izin else olay.ignore()
        kabuk = AnaPencere()
        kabuk.show()
        ilk, ikinci = Sayfa(kabuk), Sayfa(kabuk)
        for s in (ilk, ikinci):
            s.show()
        ikinci.izin = False
        kabuk._arac_sayfalari = {"a": ilk, "b": ikinci}
        r.kontrol(not kabuk.close() and ilk.isVisible(),
                  "kabuk: kapatmaktan vazgeçince önceki araç boş kalmıyor")
        ol = OL(kabuk) if OL.__init__.__code__.co_argcount > 1 else OL()
        ol.setParent(kabuk)
        ol.show()
        ol._worker = Inatci()
        ol._worker.start()
        kabuk._arac_sayfalari = {"oto_label": ol}
        r.kontrol(not kabuk.close() and kabuk.isVisible()
                  and bekle(lambda: not kabuk.isVisible(), 20),
                  "kabuk: araçtaki iş bitince Boxify kapanıyor")

        # Gerçek işçi: iptal edilen kırpma, pencere kapanınca hata kutusu açmamalı
        if os.name != "nt":
            with open(os.path.join(kok, "ffmpeg"), "w") as f:
                f.write("#!/bin/sh\nexec sleep 5\n")
            os.chmod(os.path.join(kok, "ffmpeg"), 0o755)
            eski_yol = os.environ["PATH"]
            os.environ["PATH"] = kok + os.pathsep + eski_yol
            try:
                from boxify.araclar import video_kirpici as vk
                w = vk.MainWindow()
                w.show()
                kapanis.BEKLE_MS = 2000
                w._worker = vk.ClipWorker("x.mp4", os.path.join(kok, "y.mp4"), 0, 1000, True)
                w._worker.error.connect(w._on_clip_error)
                w._worker.finished.connect(w._on_worker_finished)
                w._worker.start()
                bekle(lambda: w._worker._proc is not None)
                surec, uyarilar[:] = w._worker._proc, []
                kapandi = w.close()
                bekle(lambda: False, .2)
                r.kontrol(kapandi and surec.poll() is not None and not uyarilar,
                          "video kırpıcı: ffmpeg duruyor, kapanıştan sonra hata kutusu yok",
                          str((kapandi, uyarilar)))
            finally:
                os.environ["PATH"] = eski_yol
    finally:
        for i in isler:
            i.wait()
        (kapanis.BEKLE_MS, kapanis.YOKLAMA_MS,
         QMessageBox.question, QMessageBox.critical) = eski
        geri_al()
        sil(kok)
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
