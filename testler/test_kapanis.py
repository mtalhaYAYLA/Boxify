# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Kare Alıcı iş sürerken kapatılırsa ne olur?

Eskiden 3 saniye bekleyip iş bitmese de kapanıyordu: ffmpeg arkada sürüyor,
kullanıcı da kare setinin yarım kaldığını öğrenmiyordu. Canlı yakalama ise hiç
beklenmiyordu. ffmpeg ve kamera burada sahte; gerçek kurulum gerekmez.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import yolu_kur, gecici, sil, Rapor   # noqa: E402

yolu_kur(sahte_ultralytics=True)


def yasiyor(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def main() -> int:
    if os.name == "nt":
        print("ATLANDI — sahte ffmpeg kabuk betiği, Windows'ta koşmaz")
        return 0
    from PyQt5.QtWidgets import QApplication, QMessageBox
    from boxify.araclar import kare_alici as ka
    app = QApplication.instance() or QApplication([])
    r = Rapor("Kare Alıcı: iş sürerken kapatma")
    kok = gecici("kapanis")
    eski_yol, eski_soru = os.environ["PATH"], QMessageBox.question
    eski_kritik, eski_kaynak = QMessageBox.critical, ka.kaynak_ac
    sorular, uyarilar, cevap = [], [], [QMessageBox.No]
    QMessageBox.question = staticmethod(lambda *a, **k: sorular.append(a[2]) or cevap[0])
    QMessageBox.critical = staticmethod(lambda *a, **k: uyarilar.append(a[2]))

    def bekle(kosul, sn=5.0):
        son = time.monotonic() + sn
        while not kosul() and time.monotonic() < son:
            app.processEvents()
            time.sleep(0.01)
        return kosul()

    def sahte_ffmpeg(govde):
        with open(os.path.join(kok, "ffmpeg"), "w") as f:
            f.write(f"#!/bin/sh\necho $$ > '{kok}/pid'\n{govde}\n")
        os.chmod(os.path.join(kok, "ffmpeg"), 0o755)

    def pencere_ac(govde):
        sahte_ffmpeg(govde)
        pid_yolu = os.path.join(kok, "pid")
        if os.path.exists(pid_yolu):
            os.remove(pid_yolu)
        w = ka.MainWindow()
        w._ffmpeg_eksik = []
        w._current_video = os.path.join(kok, "video.mp4")
        w.show()
        w._do_extract()
        bekle(lambda: os.path.exists(pid_yolu) and os.path.getsize(pid_yolu))
        return w, int(open(pid_yolu).read())

    try:
        os.environ["PATH"] = kok + os.pathsep + eski_yol

        w, pid = pencere_ac("exec sleep 8")
        cevap[0] = QMessageBox.No
        kapandi = w.close()
        r.kontrol(len(sorular) == 1 and not kapandi and yasiyor(pid),
                  "Hayır denince pencere açık kalıyor, iş sürüyor", str((sorular, kapandi)))
        cevap[0] = QMessageBox.Yes
        t = time.monotonic()
        kapandi = w.close()
        gecen = time.monotonic() - t
        r.kontrol(kapandi and gecen < 2.5, "Evet denince hemen kapanıyor", f"{kapandi} {gecen:.1f} sn")
        r.kontrol(not yasiyor(pid), "ffmpeg arkada kalmıyor")
        bekle(lambda: False, .2)
        r.kontrol(not uyarilar, "iptal, hata diye gösterilmiyor", str(uyarilar))

        # Durdurma isteğini dinlemeyen süreç de kapanışı kilitlememeli
        w, pid = pencere_ac("trap '' TERM\nwhile :; do sleep 0.1; done")
        t = time.monotonic()
        kapandi = w.close()
        r.kontrol(kapandi and not yasiyor(pid) and time.monotonic() - t < 8,
                  "inatçı ffmpeg zorla durduruluyor", f"{time.monotonic() - t:.1f} sn")

        sorular.clear()
        w, pid = pencere_ac("sleep 0.3")
        r.kontrol(bekle(lambda: "kare kaydedildi" in w.result_lbl.text() and w.extract_btn.isEnabled()),
                  "iş normal bitince sonuç yazılıyor, düğme açılıyor", w.result_lbl.text())
        r.kontrol(w.close() and not sorular, "iş yokken sormadan kapanıyor", str(sorular))

        # Canlı yakalama
        class Bilgi:
            ad, canli = "sahte kamera", True

        class Kamera:
            bilgi, kapandi = Bilgi, False

            def __enter__(self):
                return self

            def __exit__(self, *_):
                Kamera.kapandi = True

            def kareler(self):
                from types import SimpleNamespace
                while True:
                    time.sleep(0.02)
                    yield SimpleNamespace(indeks=0, goruntu=None)
        ka.kaynak_ac = lambda _a: Kamera()
        ka_yaz, ka.gorsel.yaz = ka.gorsel.yaz, lambda *_: True
        try:
            w = ka.MainWindow()
            w._canli_isci = ka.CanliYakalaIscisi("sahte", kok, 10 ** 6, 0.01)
            w._canli_isci.start()
            bekle(lambda: False, .2)
            kapandi = w.close()
            r.kontrol(len(sorular) == 1 and kapandi and Kamera.kapandi
                      and not w._canli_isci.isRunning(),
                      "canlı yakalama durdurulup kamera bırakılıyor",
                      str((sorular, kapandi, Kamera.kapandi)))
        finally:
            w._canli_isci.iptal()
            w._canli_isci.wait()
            ka.gorsel.yaz = ka_yaz
    finally:
        os.environ["PATH"] = eski_yol
        QMessageBox.question, QMessageBox.critical = eski_soru, eski_kritik
        ka.kaynak_ac = eski_kaynak
        sil(kok)
    return r.bitir()


if __name__ == "__main__":
    sys.exit(main())
