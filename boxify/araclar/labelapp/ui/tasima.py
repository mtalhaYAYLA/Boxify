# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Kutuları Taşı — yöntem seçimi, arka plan işçisi ve ilerleme penceresi."""

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                             QHBoxLayout, QLabel, QMessageBox, QProgressBar,
                             QPushButton, QRadioButton, QSpinBox,
                             QVBoxLayout)

from ....adaptorler import gorsel, takip_sam
from ....adaptorler.takip_akis import KutuZinciri
from ....dil import tr

SAM_MOTORLARI = ("sam", "sam3")


class TasimaDialog(QDialog):
    """Hangi yöntemle, kaç kareye taşınsın?"""

    VARSAYILAN = {"sam": 50, "sam3": 50, "akis": 8}

    def __init__(self, kalan: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kutuları Taşı")
        self.setMinimumWidth(540)
        self._kalan = kalan
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(6)

        def aciklama(metin):
            e = QLabel(metin)
            e.setWordWrap(True)
            e.setOpenExternalLinks(True)
            e.setStyleSheet("color:#6b7785; margin-left:22px; margin-bottom:8px;")
            v.addWidget(e)

        var = takip_sam.kullanilabilir()
        self.sam_rb = QRadioButton("Akıllı takip (SAM 2) — önerilen")
        self.sam_rb.setEnabled(var)
        v.addWidget(self.sam_rb)
        aciklama("Nesneyi tanır: dönse, elle kapansa ya da kaybolup geri gelse "
                 "de izler. Ekran kartı varsa hızlıdır, yoksa yavaş çalışır.")
        if not var:
            aciklama("Bunun için ultralytics kurulu olmalı.")
        elif not takip_sam.model_hazir():
            aciklama("İlk kullanımda model bir kez indirilir (162 MB).")
        satir = QHBoxLayout()
        self.sam3_rb = QRadioButton("En güçlü takip (SAM 3)")
        satir.addWidget(self.sam3_rb, 1)
        self.sam3_btn = QPushButton("Dosyayı Seç…")
        self.sam3_btn.setEnabled(var)
        self.sam3_btn.setAutoDefault(False)
        self.sam3_btn.clicked.connect(self._sam3_sec)
        satir.addWidget(self.sam3_btn)
        v.addLayout(satir)
        aciklama("Kalabalık sahnede ve benzer nesnelerde daha güçlü; ekran kartı "
                 "ister. Meta, dosyayı (sam3.pt) izin isteyene veriyor: "
                 f'<a href="{takip_sam.SAM3_SAYFASI}">huggingface.co/facebook/sam3</a>')
        self.sam3_rb.setEnabled(var and bool(takip_sam.sam3_yolu()))
        self.akis_rb = QRadioButton("Hızlı takip (optik akış)")
        v.addWidget(self.akis_rb)
        aciklama("Model gerektirmez. Az hareketli nesnede birkaç kare için uygun.")

        self.adet = QSpinBox()
        self.adet.setRange(1, kalan)
        self.adet.setMinimumWidth(110)
        form = QFormLayout()
        form.addRow(tr("Kaç kareye taşınsın?"), self.adet)
        form.addRow(tr("Sonraki kare sayısı:"), QLabel(str(kalan)))
        v.addLayout(form)
        aciklama("Yalnızca kutusu olmayan karelere yazılır; kutusu olan kareye "
                 "gelince durur.")

        dugme = QDialogButtonBox()
        basla = dugme.addButton(tr("Taşı"), QDialogButtonBox.AcceptRole)
        dugme.addButton(tr("Vazgeç"), QDialogButtonBox.RejectRole)
        basla.setDefault(True)
        dugme.accepted.connect(self.accept)
        dugme.rejected.connect(self.reject)
        v.addWidget(dugme)

        self.akis_rb.toggled.connect(self._varsayilan_adet)
        (self.sam3_rb if self.sam3_rb.isEnabled() else self.sam_rb if var else self.akis_rb).setChecked(True)
        self._varsayilan_adet()
        # Qt kaydırılan yazıların yüksekliğini kendiliğinden hesaba katmıyor
        self.ensurePolished()
        self.setMinimumHeight(v.heightForWidth(self.minimumWidth()))

    def _varsayilan_adet(self, *_):
        self.adet.setValue(min(self._kalan, self.VARSAYILAN[self.secim()[0]]))

    def secim(self):
        motor = ("sam3" if self.sam3_rb.isChecked()
                 else "sam" if self.sam_rb.isChecked() else "akis")
        return motor, self.adet.value()

    def _sam3_sec(self):
        yol, _ = QFileDialog.getOpenFileName(
            self, "SAM 3 dosyasını seç", "", "PyTorch modeli (*.pt)")
        if not yol:
            return
        try:
            takip_sam.sam3_sec(yol)
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Dosya uygun değil", str(e))
            return
        self.sam3_rb.setEnabled(True)
        self.sam3_rb.setChecked(True)


class TasimaIscisi(QThread):
    """Takibi arka planda koşar. Dosyaya yazmaz; sonucu sinyalle verir."""

    durum = pyqtSignal(str)
    ilerleme = pyqtSignal(int, int)
    # sıra, en, boy, [(kutu indeksi, kutu)], şüpheli mi
    kare = pyqtSignal(int, int, int, object, bool)

    def __init__(self, motor, ilk_yol, kutular, yollar, parent=None):
        super().__init__(parent)
        self.motor, self.ilk_yol = motor, ilk_yol
        self.kutular, self.yollar = kutular, yollar
        self.sebep = ""
        self.hata_metni = ""
        self._iptal = False

    def iptal(self):
        self._iptal = True

    def run(self):
        zincir = None
        try:
            if self.motor == "sam" and not takip_sam.model_hazir():
                self.durum.emit("Model indiriliyor (yalnızca bir kez)…")
                takip_sam.model_indir(
                    lambda i, t: self.ilerleme.emit(i >> 20, t >> 20),
                    lambda: self._iptal)
            ilk = gorsel.oku(self.ilk_yol)
            if ilk is None:
                raise OSError("Bu karenin görseli okunamadı.")
            if self.motor in SAM_MOTORLARI:
                self.durum.emit("Model yükleniyor…")
                self.ilerleme.emit(0, 0)
                zincir = takip_sam.zincir_ac(self.motor, ilk, self.kutular)
            else:
                zincir = KutuZinciri(ilk, self.kutular)
            self.durum.emit("Kutular taşınıyor…")
            self._yuru(zincir)
        except InterruptedError:
            self.sebep = "kullanıcı durdurdu"
        except Exception as e:
            self.hata_metni = f"{type(e).__name__}: {e}"
        finally:
            if zincir is not None:
                zincir.birak()

    def _yuru(self, zincir):
        n = len(self.yollar)
        self.ilerleme.emit(0, n)
        for sira, yol in enumerate(self.yollar):
            if self._iptal:
                self.sebep = "kullanıcı durdurdu"
                return
            if not zincir.canli:
                self.sebep = zincir.son_sebep or "takip kayboldu"
                return
            goruntu = gorsel.oku(yol)
            if goruntu is None:
                self.sebep = f"{sira + 1}. kare okunamadı"
                return
            sonuc = zincir.adim(goruntu)
            if sonuc:
                boy, en = goruntu.shape[:2]
                # Bir nesne eksikse kare yarım etiketli demektir; eğitimde
                # "burada nesne yok" diye öğretir, mutlaka bakılmalı.
                suphe = (zincir.supheli
                         or len(sonuc) < len(self.kutular))
                self.kare.emit(sira, en, boy, [(i, k) for i, k, _g in sonuc], suphe)
            self.ilerleme.emit(sira + 1, n)
        if not zincir.canli:
            self.sebep = zincir.son_sebep or "takip kayboldu"


class IlerlemePenceresi(QDialog):
    """İşçi bitene kadar açık kalır; kapatmak işi durdurur."""

    def __init__(self, isci, toplam, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kutular taşınıyor")
        self.setMinimumWidth(420)
        self._isci = isci
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 14)
        self.yazi = QLabel("Hazırlanıyor…")
        self.cubuk = QProgressBar()
        self.cubuk.setRange(0, toplam)
        self.dur_btn = QPushButton("Durdur")
        self.dur_btn.clicked.connect(self.reject)
        for w in (self.yazi, self.cubuk, self.dur_btn):
            v.addWidget(w)
        isci.durum.connect(self._durum)
        isci.ilerleme.connect(self._ilerle)
        isci.finished.connect(self.accept)

    def exec_(self):
        self._isci.start()
        return super().exec_()

    def _durum(self, metin):
        if self.dur_btn.isEnabled():
            self.yazi.setText(metin)

    def _ilerle(self, simdi, toplam):
        self.cubuk.setRange(0, toplam)
        self.cubuk.setValue(simdi)

    def reject(self):
        # Pencere hemen kapanmaz: işçi elindeki kareyi bitirip durmalı
        self._isci.iptal()
        self.dur_btn.setEnabled(False)
        self.yazi.setText("Durduruluyor…")
