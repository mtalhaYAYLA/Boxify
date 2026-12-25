# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Boxify kabuğu: kenar çubuğu + sayfa yığını.

Araç pencereleri (her biri kendi modülünde bir QMainWindow) ilk açılışta
import edilip yığına gömülür; sonraki geçişler anındadır ve araçların
QThread işçileri sekme değişince çalışmaya devam eder.
"""

import importlib
import os
import sys
import traceback

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QFrame, QMessageBox, QApplication, QButtonGroup,
    QScrollArea,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap

from . import SURUM, YAZAR
from .araclar import ARACLAR, arac_bul
from .araclar.ortak.kapanis import kapanabilir
from .dil import tr, aktif_dil, dil_kaydet
from .tema import aktif_tema, tema_kaydet
from .sayfalar.anasayfa import AnaSayfa, IKON_YOLU
from .sayfalar.ipuclari import IpuclariSayfasi
from .sayfalar.sistem import SistemSayfasi


class ModulYukleyici(QThread):
    """Ağır araç importlarını arayüz olay döngüsünü durdurmadan yapar."""
    tamamlandi = pyqtSignal(dict, object, str)

    def __init__(self, arac: dict, parent=None):
        super().__init__(parent)
        self.arac = arac

    def run(self):
        try:
            modul = importlib.import_module(self.arac["modul"])
            self.tamamlandi.emit(self.arac, modul, "")
        except Exception:
            self.tamamlandi.emit(
                self.arac, None, traceback.format_exc(limit=6))


class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(
            f"Boxify {SURUM} — " + tr("Nesne Tespiti Veri ve Model Atölyesi")
            + f" — {YAZAR}")
        self.resize(1500, 920)

        self._sayfa_no = {}      # anahtar -> stack indeksi
        self._arac_sayfalari = {}  # anahtar -> aracın MainWindow'u
        self._nav_dugmeler = {}  # anahtar -> QPushButton
        self._modul_yukleyici = None
        self._istenen_arac = None
        self._bekleyen = {}      # araç anahtarı -> o araca verilecek veri
        self._kapaniyor = False

        kok = QWidget()
        yatay = QHBoxLayout(kok)
        yatay.setContentsMargins(0, 0, 0, 0)
        yatay.setSpacing(0)

        yatay.addWidget(self._kenar_cubugu_kur())

        self.yigin = QStackedWidget()
        self.anasayfa = AnaSayfa()
        self.anasayfa.arac_istendi.connect(self.arac_ac)
        self.yigin.addWidget(self.anasayfa)          # indeks 0
        self.yigin.addWidget(IpuclariSayfasi())      # indeks 1
        self.sistem_sayfasi = SistemSayfasi()
        self.yigin.addWidget(self.sistem_sayfasi)    # indeks 2
        self._sabit_sayfa = {"anasayfa": 0, "ipuclari": 1, "sistem": 2}
        yatay.addWidget(self.yigin, 1)

        self.setCentralWidget(kok)
        self.statusBar().showMessage(
            "Hoş geldin — soldaki çubuktan ya da kartlardan bir araç seç.")

    # ── Kenar çubuğu ─────────────────────────────────────────────────────
    def _kenar_cubugu_kur(self) -> QWidget:
        cubuk = QFrame()
        cubuk.setObjectName("KenarCubuk")
        cubuk.setFixedWidth(238)

        dikey = QVBoxLayout(cubuk)
        dikey.setContentsMargins(0, 16, 0, 8)
        dikey.setSpacing(2)

        # Logo + ad + sürüm rozeti
        logo_kutu = QHBoxLayout()
        logo_kutu.setContentsMargins(16, 0, 16, 8)
        logo_kutu.setSpacing(10)
        logo = QLabel()
        pix = QPixmap(IKON_YOLU)
        if not pix.isNull():
            logo.setPixmap(pix.scaledToHeight(40, Qt.SmoothTransformation))
        logo_kutu.addWidget(logo)
        ad_kutu = QVBoxLayout()
        ad_kutu.setSpacing(3)
        ad = QLabel("Boxify")
        ad.setObjectName("LogoAd")
        surum = QLabel(tr("sürüm") + f" {SURUM}  ·  {YAZAR}")
        surum.setObjectName("Surum")
        surum_kutu = QHBoxLayout()
        surum_kutu.addWidget(surum)
        surum_kutu.addStretch()
        ad_kutu.addWidget(ad)
        ad_kutu.addLayout(surum_kutu)
        logo_kutu.addLayout(ad_kutu)
        logo_kutu.addStretch()
        dikey.addLayout(logo_kutu)

        dikey.addWidget(self._ayrac())

        self._grup = QButtonGroup(self)
        self._grup.setExclusive(True)

        dikey.addWidget(self._nav_dugme("anasayfa", "⌂  Ana Sayfa", secili=True))
        dikey.addWidget(self._nav_dugme(
            "ipuclari", "✦  İpuçları",
            ipucu="Genel akış ve her aracın püf noktaları"))
        dikey.addWidget(self._nav_dugme(
            "sistem", "⚙  Sistem Denetimi",
            ipucu="Ekran kartı, PyTorch ve ffmpeg hazır mı; eksikse çözümü"))

        baslik = QLabel("ARAÇLAR")
        baslik.setObjectName("KenarBaslik")
        dikey.addWidget(baslik)

        for arac in ARACLAR:
            metin = f'{arac["amblem"]}  {arac["ad"]}'
            dugme = self._nav_dugme(arac["anahtar"], metin,
                                    ipucu=arac["ozet"])
            dikey.addWidget(dugme)

        dikey.addStretch()
        dikey.addWidget(self._ayrac())
        dikey.addLayout(self._dil_satiri())
        dikey.addLayout(self._tema_satiri())
        dip = QLabel("Nesne tespiti için veri seti,\netiketleme ve model atölyesi")
        dip.setObjectName("KenarDip")
        dip.setWordWrap(True)
        dikey.addWidget(dip)
        return cubuk

    # ── Dil (TR/EN) ──────────────────────────────────────────────────────
    def _dil_satiri(self):
        """Kenar çubuğu dibindeki TR/EN dil değiştirici."""
        satir = QHBoxLayout()
        satir.setContentsMargins(16, 8, 16, 0)
        satir.setSpacing(6)

        etiket = QLabel(tr("Arayüz dili"))
        etiket.setObjectName("DilEtiket")
        satir.addWidget(etiket)
        satir.addStretch()

        self._dil_dugmeler = {}
        for kod, yazi in (("tr", "TR"), ("en", "EN")):
            dugme = QPushButton(yazi)
            dugme.setObjectName("DilDugme")
            dugme.setCheckable(True)
            dugme.setChecked(aktif_dil() == kod)
            dugme.setFixedWidth(40)
            dugme.setCursor(Qt.PointingHandCursor)
            dugme.clicked.connect(lambda _, k=kod: self._dil_degistir(k))
            self._dil_dugmeler[kod] = dugme
            satir.addWidget(dugme)
        return satir

    def _dil_dugme_tazele(self):
        for kod, dugme in self._dil_dugmeler.items():
            dugme.setChecked(aktif_dil() == kod)

    def _dil_degistir(self, kod: str):
        if kod == aktif_dil():
            self._dil_dugme_tazele()
            return
        yanit = QMessageBox.question(
            self, tr("Dil değişikliği"),
            tr("Dil değişikliği için uygulama yeniden başlatılacak. "
               "Devam edilsin mi?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if yanit != QMessageBox.Yes:
            self._dil_dugme_tazele()
            return
        dil_kaydet(kod)
        # Araç pencereleri tembel yüklendiği için dilin her yere işlemesinin
        # tek güvenilir yolu temiz bir başlangıçtır
        os.execl(sys.executable, sys.executable, *sys.argv)

    # ── Tema (Açık/Koyu) ─────────────────────────────────────────────────
    def _tema_satiri(self):
        """Kenar çubuğu dibindeki açık/koyu tema değiştirici."""
        satir = QHBoxLayout()
        satir.setContentsMargins(16, 6, 16, 0)
        satir.setSpacing(6)

        etiket = QLabel(tr("Tema"))
        etiket.setObjectName("DilEtiket")
        satir.addWidget(etiket)
        satir.addStretch()

        self._tema_dugmeler = {}
        for kod, yazi in (("acik", "☀"), ("koyu", "☾")):
            dugme = QPushButton(yazi)
            dugme.setObjectName("DilDugme")
            dugme.setCheckable(True)
            dugme.setChecked(aktif_tema() == kod)
            dugme.setFixedWidth(40)
            dugme.setCursor(Qt.PointingHandCursor)
            dugme.setToolTip(tr("Açık tema") if kod == "acik" else tr("Koyu tema"))
            dugme.clicked.connect(lambda _, k=kod: self._tema_degistir(k))
            self._tema_dugmeler[kod] = dugme
            satir.addWidget(dugme)
        return satir

    def _tema_dugme_tazele(self):
        for kod, dugme in self._tema_dugmeler.items():
            dugme.setChecked(aktif_tema() == kod)

    def _tema_degistir(self, kod: str):
        if kod == aktif_tema():
            self._tema_dugme_tazele()
            return
        yanit = QMessageBox.question(
            self, tr("Tema değişikliği"),
            tr("Tema değişikliği için uygulama yeniden başlatılacak. "
               "Devam edilsin mi?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if yanit != QMessageBox.Yes:
            self._tema_dugme_tazele()
            return
        tema_kaydet(kod)
        # Dil değişiminde olduğu gibi: araçlar tembel yüklendiği ve stilleri
        # oluşturulurken bir kez uygulandığı için temanın her yere işlemesinin
        # tek güvenilir yolu temiz bir başlangıç.
        os.execl(sys.executable, sys.executable, *sys.argv)

    def _ayrac(self) -> QFrame:
        cizgi = QFrame()
        cizgi.setFrameShape(QFrame.HLine)
        cizgi.setStyleSheet("background:#b6c0cc; max-height:1px; border:none;")
        return cizgi

    def _nav_dugme(self, anahtar: str, metin: str,
                   secili: bool = False, ipucu: str = "") -> QPushButton:
        dugme = QPushButton(metin)
        dugme.setObjectName("NavDugme")
        dugme.setCheckable(True)
        dugme.setChecked(secili)
        dugme.setCursor(Qt.PointingHandCursor)
        if ipucu:
            dugme.setToolTip(ipucu)
        dugme.clicked.connect(lambda: self.arac_ac(anahtar))
        self._grup.addButton(dugme)
        self._nav_dugmeler[anahtar] = dugme
        return dugme

    # ── Sayfa yönetimi ───────────────────────────────────────────────────
    def arac_ac(self, anahtar: str):
        """Sayfayı göster; araçsa ilk istekte modülünü yükleyip yığına ekle."""
        if anahtar in self._sabit_sayfa:
            self._istenen_arac = None
            self.yigin.setCurrentIndex(self._sabit_sayfa[anahtar])
            self._nav_dugmeler[anahtar].setChecked(True)
            self.statusBar().showMessage(
                {"anasayfa": "Ana sayfa",
                 "ipuclari": "İpuçları — genel akış ve araç püf noktaları",
                 "sistem": "Sistem Denetimi"}[anahtar])
            return

        arac = arac_bul(anahtar)
        if anahtar not in self._sayfa_no:
            self._istenen_arac = anahtar
            if self._modul_yukleyici is None:
                self._arac_yukle(arac)
            else:
                self.statusBar().showMessage(
                    f'{arac["ad"]} sıraya alındı; mevcut araç yükleniyor…')
            return

        self.yigin.setCurrentIndex(self._sayfa_no[anahtar])
        self._istenen_arac = anahtar
        self._nav_dugmeler[anahtar].setChecked(True)
        self.statusBar().showMessage(tr(arac["ad"]) + " — " + tr(arac["ozet"]))

    def _araca_gonder(self, anahtar: str, veri: dict):
        """Bir aracın çıktısını sıradaki araca taşı (ör. best.pt → Hata Analizi).

        Araçlar birbirini tanımaz; anahtarı ve veriyi söylerler, aracı burası
        açar ve `disaridan_al(veri)` ile verir.
        """
        self._bekleyen[anahtar] = veri
        self.arac_ac(anahtar)
        self._teslim_et(anahtar)

    def _teslim_et(self, anahtar: str):
        pencere = self._arac_sayfalari.get(anahtar)
        if pencere is not None and anahtar in self._bekleyen:
            pencere.disaridan_al(self._bekleyen.pop(anahtar))

    def _arac_yukle(self, arac: dict):
        """Modülü arka planda yükle; QWidget'i ana iş parçacığında oluştur."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.statusBar().showMessage(f'{arac["ad"]} yükleniyor…')
        QApplication.processEvents()
        self._modul_yukleyici = ModulYukleyici(arac, self)
        self._modul_yukleyici.tamamlandi.connect(self._arac_yuklendi)
        self._modul_yukleyici.start()

    def _arac_yuklendi(self, arac: dict, modul, hata: str):
        yukleyici = self._modul_yukleyici
        self._modul_yukleyici = None
        QApplication.restoreOverrideCursor()

        # Pencere kapanırken gelen geç sinyal yıkılmış widget'lara dokunmasın
        if self._kapaniyor:
            if yukleyici is not None:
                yukleyici.deleteLater()
            return

        if hata:
            QMessageBox.critical(
                self, f'{arac["ad"]} açılamadı',
                tr("Araç yüklenirken hata oluştu (eksik bağımlılık olabilir):")
                + "\n\n" + hata)
        else:
            try:
                pencere = modul.MainWindow()

                kutu = QScrollArea()
                kutu.setWidgetResizable(True)
                kutu.setFrameShape(QFrame.NoFrame)

                # SIRA ÖNEMLİ: önce ebeveyn, sonra pencere bayrağı.
                # Araç kendi modülünde üst düzey bir QMainWindow olarak
                # doğuyor ve macOS'ta buna yerel bir pencere atanıyor.
                # setWindowFlags(Qt.Widget) widget hâlâ üst düzeyken
                # çağrılırsa o yerel pencere ayakta kalıyor; gömüldükten
                # sonra da konumunu kendi eski (çoğu zaman ikinci monitöre
                # düşen) koordinatlarından bildiriyor. Sonuç: araç doğru
                # yerde ÇİZİLİYOR ama fare isabeti yüzlerce piksel ötede
                # aranıyor, yani araç içindeki düğmeler tıklanamıyor.
                # Önce reparent edilince üst düzeylik bozuluyor ve bayrağı
                # temizlemek artık geometriyi etkilemiyor.
                kutu.setWidget(pencere)
                pencere.setWindowFlags(Qt.Widget)

                # Araçlar tek başına çalışırken kendilerine geniş bir alt sınır
                # koyar (ör. 1360x840); üstüne bir de iç düzenlerinin kendi
                # minimumu var. Bu alt sınır QStackedWidget üzerinden ana
                # pencereye taşınırsa her yeni araçta pencere zorla büyür ve
                # geçişler takılır. Kaydırma alanı zinciri koparıyor —
                # pencere küçük kalabilir, sığmayan araç kendi içinde kayar.
                pencere.setMinimumSize(0, 0)
                indeks = self.yigin.addWidget(kutu)
                self._sayfa_no[arac["anahtar"]] = indeks
                self._arac_sayfalari[arac["anahtar"]] = pencere
                if hasattr(pencere, "arac_istegi"):
                    pencere.arac_istegi.connect(self._araca_gonder)
                self._teslim_et(arac["anahtar"])
            except Exception:
                QMessageBox.critical(
                    self, f'{arac["ad"]} açılamadı',
                    tr("Araç arayüzü oluşturulurken hata oluştu:")
                    + "\n\n" + traceback.format_exc(limit=6))

        if yukleyici is not None:
            yukleyici.deleteLater()

        istenen = self._istenen_arac
        if istenen in self._sayfa_no:
            hedef = arac_bul(istenen)
            self.yigin.setCurrentIndex(self._sayfa_no[istenen])
            self._nav_dugmeler[istenen].setChecked(True)
            self.statusBar().showMessage(tr(hedef["ad"]) + " — " + tr(hedef["ozet"]))
        elif istenen and istenen != arac["anahtar"]:
            self._arac_yukle(arac_bul(istenen))
        else:
            self._nav_dugmeler["anasayfa"].setChecked(True)
            self.yigin.setCurrentIndex(0)

    # ── Kapanış ──────────────────────────────────────────────────────────
    def closeEvent(self, olay):
        """Açık araçların kendi kapanış onayları varsa onlara sor."""
        # Yığındaki widget kaydırma kutusudur; onay aracın kendisine sorulmalı
        kapananlar = []
        for sayfa in self._arac_sayfalari.values():
            if sayfa is not None and not sayfa.close():
                # Vazgeçildi: close() önceki araçları gizledi, geri getir
                for onceki in kapananlar:
                    onceki.show()
                olay.ignore()
                return
            if sayfa is not None:
                kapananlar.append(sayfa)
        # Onaylar geçildi: artık kapanıyoruz — yükleyiciyi burada bekle ki
        # araç "vazgeç" derse yarım kalan import boşuna beklenmesin
        self._kapaniyor = True
        if not kapanabilir(self, self._modul_yukleyici, self.sistem_sayfasi.isci()):
            olay.ignore()
            return
        olay.accept()
