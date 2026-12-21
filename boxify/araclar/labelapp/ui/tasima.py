"""Kutuları Taşı — yöntem seçimi, arka plan işçisi ve ilerleme penceresi."""

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLabel,
                             QProgressBar, QPushButton, QRadioButton, QSpinBox,
                             QVBoxLayout)

from ....adaptorler import gorsel, takip_sam
from ....adaptorler.takip_akis import KutuZinciri
from ....dil import tr


class TasimaDialog(QDialog):
    """Hangi yöntemle, kaç kareye taşınsın?"""

    VARSAYILAN = {"sam": 50, "akis": 8}

    def __init__(self, kalan: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kutuları Taşı")
        self.setMinimumWidth(460)
        self._kalan = kalan
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(6)

        def aciklama(metin):
            e = QLabel(metin)
            e.setWordWrap(True)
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

        self.sam_rb.toggled.connect(self._varsayilan_adet)
        (self.sam_rb if var else self.akis_rb).setChecked(True)
        self._varsayilan_adet()

    def _varsayilan_adet(self, *_):
        self.adet.setValue(min(self._kalan, self.VARSAYILAN[self.secim()[0]]))

    def secim(self):
        return ("sam" if self.sam_rb.isChecked() else "akis"), self.adet.value()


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
            if self.motor == "sam":
                self.durum.emit("Model yükleniyor…")
                self.ilerleme.emit(0, 0)
                zincir = takip_sam.SamZinciri(ilk, self.kutular)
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
