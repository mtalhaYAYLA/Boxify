# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Sistem Denetimi sayfası — eksik varsa ne olduğunu ve çözüm komutunu gösterir."""

from PyQt5.QtCore import QThread, Qt, pyqtSignal
from PyQt5.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
                             QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ..adaptorler import sistem
from ..dil import tr

ISARET = {sistem.TAMAM: ("✓", "#2e6da4"), sistem.UYARI: ("!", "#8a6d00"),
          sistem.HATA: ("✗", "#a33a2e")}


class _Isci(QThread):
    bitti = pyqtSignal(list)

    def run(self):
        try:
            self.bitti.emit(sistem.denetle())
        except Exception as e:
            self.bitti.emit([sistem.Madde("Denetim", sistem.HATA, str(e))])


class SistemSayfasi(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._maddeler, self._isci = [], None
        dis = QVBoxLayout(self)
        dis.setContentsMargins(28, 24, 28, 24)
        dis.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("Sistem Denetimi")
        baslik.setObjectName("SayfaBaslik")
        baslik.setStyleSheet("font-size:20px; font-weight:bold;")
        ust.addWidget(baslik)
        ust.addStretch()
        self.kopyala_btn = QPushButton("Raporu Kopyala")
        self.kopyala_btn.setToolTip("Destek isterken bu metni gönder; "
                                    "içinde dosya yolu ve kullanıcı adı yok")
        self.kopyala_btn.clicked.connect(self._kopyala)
        ust.addWidget(self.kopyala_btn)
        self.yenile_btn = QPushButton("Yeniden Denetle")
        self.yenile_btn.clicked.connect(self.denetle)
        ust.addWidget(self.yenile_btn)
        dis.addLayout(ust)

        self.ozet = QLabel("Bu bilgisayarın eğitime ve etiketlemeye hazır olup "
                           "olmadığını gösterir.")
        self.ozet.setWordWrap(True)
        dis.addWidget(self.ozet)

        kutu = QScrollArea()
        kutu.setWidgetResizable(True)
        kutu.setFrameShape(QFrame.NoFrame)
        ic = QWidget()
        self._liste = QVBoxLayout(ic)
        self._liste.setSpacing(10)
        self._liste.addStretch()
        kutu.setWidget(ic)
        dis.addWidget(kutu, 1)

    def showEvent(self, olay):
        super().showEvent(olay)
        if not self._maddeler:
            self.denetle()

    def denetle(self):
        if self._isci is not None:
            return
        self.yenile_btn.setEnabled(False)
        self.kopyala_btn.setEnabled(False)
        self.ozet.setText("Denetleniyor…")
        self._isci = _Isci(self)
        self._isci.bitti.connect(self._goster)
        self._isci.finished.connect(self._isci_bitti)
        self._isci.start()

    def _isci_bitti(self):
        self._isci = None
        self.yenile_btn.setEnabled(True)
        self.kopyala_btn.setEnabled(True)

    def isci(self):
        """Süren denetim (yoksa None); kapanışta kabuk bunu bekler."""
        return self._isci

    def _goster(self, maddeler: list):
        self._maddeler = maddeler
        while self._liste.count() > 1:
            w = self._liste.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for i, m in enumerate(maddeler):
            self._liste.insertWidget(i, self._satir(m))
        if any(m.durum == sistem.HATA for m in maddeler):
            self.ozet.setText("Düzeltilmesi gereken bir şey var; komutu terminalde "
                              "çalıştırıp Boxify'ı yeniden aç.")
        elif any(m.durum == sistem.UYARI for m in maddeler):
            self.ozet.setText("Boxify çalışır; işaretli maddeler bazı işleri kısıtlar.")
        else:
            self.ozet.setText("Her şey hazır.")

    def _satir(self, m) -> QWidget:
        w = QFrame()
        w.setObjectName("IpucuKart")
        v = QVBoxLayout(w)
        v.setContentsMargins(14, 10, 14, 10)
        h = QHBoxLayout()
        isaret, renk = ISARET[m.durum]
        im = QLabel(isaret)
        im.setFixedWidth(22)
        im.setStyleSheet(f"color:{renk}; font-size:16px; font-weight:bold;")
        h.addWidget(im)
        ad = QLabel(m.ad)
        ad.setStyleSheet("font-weight:bold;")
        ad.setFixedWidth(170)
        h.addWidget(ad)
        ayrinti = QLabel(m.ayrinti)
        ayrinti.setWordWrap(True)
        h.addWidget(ayrinti, 1)
        v.addLayout(h)
        if m.cozum:
            komut = QLabel(m.cozum)
            komut.setWordWrap(True)
            komut.setTextInteractionFlags(Qt.TextSelectableByMouse)
            komut.setStyleSheet("font-family:monospace; padding-left:26px;")
            v.addWidget(komut)
        return w

    def _kopyala(self):
        QApplication.clipboard().setText(sistem.metin(self._maddeler))
        self.ozet.setText(tr("Rapor panoya kopyalandı."))
