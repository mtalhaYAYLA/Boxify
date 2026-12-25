# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Doğruluk Kıyası — iki ya da daha fazla .pt modelini kıyaslar, MLflow'a yazar.

Model Karşılaştır aynı videoda modelleri yan yana gösterir ama etiket
kullanmaz: "hangisi daha çok tespit etti" sorusunu cevaplar, "hangisi
doğru tespit etti" sorusunu cevaplayamaz. Bu araç ikinci soru için.

İki kip (ayrıntı: kiyas_cekirdek.py):

* **data.yaml seçili** — her model aynı veride, aynı ayarla `val()` ile
  ölçülür. Sınıf listesi veriden farklı olan modellerin etiketleri adla
  eşlenir; yoksa "Leke" ile "Makine_1" aynı numarayı paylaşıp ölçümü
  sessizce bozardı. Doğrulama grafikleri (karışıklık matrisi, PR eğrisi)
  saklanır.
* **data.yaml boş** — modellerin içine eğitimde yazılmış son sonuçlar ve
  epoch eğrileri kıyaslanır, hız veri gerekmeden ölçülür. Rapor bunun
  birebir kıyas olmadığını açıkça yazar.

Her koşu çıktı klasöründe `kiyas_<zaman>/` altında: tek dosyalık sunum raporu
(rapor.html, grafikler gömülü), CSV, TXT ve model başına grafikler.

MLflow kutusu işaretliyse her model "boxify-dogruluk-kiyasi" deneyine ayrı bir
tur olarak (epoch eğrileri adımlı metrik, grafikler ürün olarak) ve koşunun
tamamı bir "ÖZET" turu olarak (HTML rapor ürünüyle) yazılır. Aynı koşunun
turları ortak `kiyas_id` etiketini taşır.

Bağımlılık: PyQt5, ultralytics, PyYAML. MLflow isteğe bağlı.
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QSplitter, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QFrame, QStatusBar, QGroupBox,
    QMessageBox, QLineEdit, QAction, QComboBox, QProgressBar, QDoubleSpinBox,
    QSpinBox, QTextEdit, QTabWidget, QScrollArea, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QCheckBox
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QUrl
from PyQt5.QtGui import QColor, QFont, QDesktopServices

from ..tema import STYLE  # noqa: F401 — tek başına çalışırken tema buradan gelir
from ..adaptorler import yolo_ac
from ..adaptorler.mlflow_kayit import (kaydet as mlflow_kaydet, mlflow_var,
                                       izleme_adresi, kayit_ipucu)
from .ortak.mlflow_kutusu import onay_kutusu
from .ortak.model_bilgi import cihaz_combo_doldur
from .kiyas_cekirdek import (  # noqa: F401 — testler buradan da içe aktarıyor
    SUTUNLAR, KUNYE, veri_siniflari, sinif_uyumu, etiketler_uret, metrikleri_cikar,
    en_iyiler, csv_yaz, rapor_metni, html_rapor, model_kunyesi, egitim_kaydi,
    hiz_olc, eslemeli_veri_kur, grafikleri_kopyala, guvenli_ad)
from .ortak.kapanis import kapanabilir

DENEY = "boxify-dogruluk-kiyasi"
VURGU = "#dbe8f5"


def bos_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


# ─────────────────────────────────────────────── iş parçacığı

class KiyasWorker(QThread):
    """Modelleri sırayla ölçer (ya da eğitim kaydını okur), raporu yazar.

    MLflow yazımı da burada yapılıyor: epoch serileri ve grafik dosyalarıyla
    birlikte bir tur saniyeler sürebiliyor, arayüz iş parçacığında olsa
    pencere o sürede donardı.
    """
    model_bitti = pyqtSignal(dict)       # tek modelin sonucu
    ilerleme = pyqtSignal(int, int)      # biten, toplam
    log = pyqtSignal(str)
    raporlar = pyqtSignal(dict)          # {"metin", "html", "csv", "txt", "klasor"}

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self._iptal = False
        self.sonuclar = []

    def iptal(self):
        self._iptal = True

    # ── ayarlar
    def _val_ayarlari(self, gecici: str, ad: str, veri: str, imgsz: int,
                      grafik: bool = True) -> dict:
        cfg = self.cfg
        kw = dict(data=veri, split=cfg["bolum"], imgsz=imgsz,
                  batch=cfg["batch"], conf=cfg["conf"], iou=cfg["iou"],
                  plots=grafik, save_json=False,
                  verbose=False, project=gecici, name=ad, exist_ok=True)
        # half yalnız istenince: yeni ultralytics kapalıyken bile verilmesini
        # "eskidi" uyarısıyla karşılıyor
        if cfg.get("half"):
            kw["half"] = True
        if cfg.get("cihaz") is not None:
            kw["device"] = cfg["cihaz"]
        return kw

    def _isit(self, gecici: str):
        """Hız sütunu adil olsun diye ilk modelle bir kez boşa val koştur.

        GPU'da ilk doğrulama CUDA bağlamını, cuDNN'in batch/şekil seçimlerini
        ve veri yükleyiciyi kurar; bu maliyet listedeki ilk modelin süresine
        biner. Denendiğinde aynı mimarideki iki modelden hangisi başa
        konursa 7.6 ms, öteki 1.1 ms ölçüldü. Tek görselle predict ısıtması
        yetmedi (val'in batch şekillerini ısıtmıyor), o yüzden aynı ayarlı
        bir val turu atılıyor. Tek modelde kıyas olmadığından atlanır;
        başarısız olursa ölçüm yine de sürer.
        """
        if len(self.cfg["modeller"]) < 2:
            return
        self.log.emit("Isınma turu (hız ölçümü adil olsun diye, sonuç atılır)…")
        try:
            model = yolo_ac(self.cfg["modeller"][0][1])
            imgsz = self._imgsz(model_kunyesi(model, self.cfg["modeller"][0][1]))
            model.val(**self._val_ayarlari(gecici, "isinma", self.cfg["veri"], imgsz, False))
        except Exception:
            pass

    def _imgsz(self, kunye: dict) -> int:
        if self.cfg.get("model_imgsz") and kunye.get("imgsz_egitim"):
            return int(kunye["imgsz_egitim"])
        return int(self.cfg["imgsz"])

    # ── tek model
    def _bir_model(self, i: int, etiket: str, yol: str, gecici: str,
                   veri_adlari: dict) -> dict:
        cfg = self.cfg
        sonuc = {"etiket": etiket, "yol": yol}
        model = yolo_ac(yol)
        adlar = {int(k): str(v) for k, v in (model.names or {}).items()}
        sonuc["siniflar"] = [adlar[k] for k in sorted(adlar)]
        kunye = model_kunyesi(model, yol)
        sonuc.update(kunye)
        kayit = egitim_kaydi(getattr(model, "ckpt", None))
        if kayit.get("seriler"):
            sonuc["seriler"] = kayit["seriler"]
        imgsz = self._imgsz(kunye)
        sonuc["imgsz"] = imgsz

        if cfg["kip"] == "kayit":
            if not kayit.get("son"):
                raise ValueError("modelin içinde eğitim kaydı yok — ölçmek için data.yaml seç")
            sonuc.update(kayit["son"])
            sonuc["kaynak"] = "egitim_kaydi"
            veri = kunye.get("egitim_verisi")
            if veri:
                ad = os.path.basename(os.path.dirname(str(veri))) or str(veri)
                sonuc["not"] = f"eğitim kaydı · veri: {ad}"
            self.log.emit(f"  hız ölçülüyor (imgsz={imgsz})…")
            sonuc["cikarim_ms"] = hiz_olc(model, imgsz, cfg.get("cihaz"), cfg.get("half"))
            return sonuc

        veri_yaml = cfg["veri"]
        fark = sinif_uyumu(adlar, veri_adlari)
        if fark:
            try:
                veri_yaml, disarida = eslemeli_veri_kur(
                    cfg["veri"], cfg["bolum"], adlar, os.path.join(gecici, f"veri{i}"))
                notu = f"{fark}; sınıflar adla eşlendi"
                if disarida:
                    notu += f"; modelin bilmediği, değerlendirme dışı: {', '.join(disarida)}"
                sonuc["not"] = notu
                self.log.emit(f"  {notu}")
            except Exception as e:
                sonuc["uyari"] = f"{fark}; eşleme yapılamadı ({e}) — ölçüm güvenilmez"
                self.log.emit(f"  ⚠ {sonuc['uyari']}")
        metrics = model.val(**self._val_ayarlari(gecici, f"m{i}", veri_yaml, imgsz))
        sonuc.update(metrikleri_cikar(metrics))
        sonuc["kaynak"] = "olcum"
        kaynak = str(getattr(metrics, "save_dir", "") or os.path.join(gecici, f"m{i}"))
        sonuc["grafikler"] = grafikleri_kopyala(
            kaynak, os.path.join(cfg["kiyas_klasoru"], guvenli_ad(etiket)))
        return sonuc

    def run(self):
        cfg = self.cfg
        os.makedirs(cfg["kiyas_klasoru"], exist_ok=True)
        veri_adlari = veri_siniflari(cfg["veri"]) if cfg["kip"] == "olcum" else {}
        gecici = tempfile.mkdtemp(prefix="boxify_kiyas_")
        try:
            if cfg["kip"] == "olcum":
                self._isit(gecici)
            else:
                self.log.emit("data.yaml yok: modellerin içindeki eğitim kayıtları kıyaslanıyor.")
            toplam = len(cfg["modeller"])
            for i, (etiket, yol) in enumerate(cfg["modeller"]):
                if self._iptal:
                    self.log.emit("İptal edildi; kalan modeller ölçülmedi.")
                    break
                self.log.emit(f"[{i + 1}/{toplam}] {etiket}…")
                self.ilerleme.emit(i, toplam)
                t0 = time.time()
                try:
                    sonuc = self._bir_model(i, etiket, yol, gecici, veri_adlari)
                    self.log.emit(f"  mAP50-95={sonuc['map']:.3f}  mAP50={sonuc['map50']:.3f}  "
                                  f"{sonuc.get('cikarim_ms') or 0:.1f} ms/görsel  "
                                  f"({time.time() - t0:.1f} sn)")
                except Exception as e:
                    sonuc = {"etiket": etiket, "yol": yol, "hata": f"{type(e).__name__}: {e}"}
                    self.log.emit(f"  ✗ {sonuc['hata']}")
                self.sonuclar.append(sonuc)
                self.model_bitti.emit(sonuc)
                self._mlflow_model(sonuc)
            self.ilerleme.emit(toplam, toplam)
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
        self._raporla()

    # ── çıktılar
    def _raporla(self):
        cfg, klasor = self.cfg, self.cfg["kiyas_klasoru"]
        out = {"klasor": klasor, "metin": ""}
        if not self.sonuclar:
            self.raporlar.emit(out)
            return
        out["metin"] = rapor_metni(self.sonuclar, cfg)
        try:
            out["csv"] = os.path.join(klasor, "rapor.csv")
            csv_yaz(self.sonuclar, out["csv"])
            out["txt"] = os.path.join(klasor, "rapor.txt")
            with open(out["txt"], "w", encoding="utf-8") as f:
                f.write(out["metin"] + "\n")
            out["html"] = html_rapor(self.sonuclar, cfg, os.path.join(klasor, "rapor.html"))
            self.log.emit(f"Rapor yazıldı → {klasor}")
        except OSError as e:
            self.log.emit(f"Rapor yazılamadı: {e}")
        self._mlflow_ozet(out)
        self.raporlar.emit(out)

    def _mlflow_model(self, s: dict):
        cfg = self.cfg
        if not cfg.get("mlflow") or s.get("hata"):
            return
        metrikler = {"map50": s["map50"], "map50_95": s["map"], "kesinlik": s["kesinlik"],
                     "duyarlilik": s["duyarlilik"], "f1": s["f1"]}
        for k in ("cikarim_ms", "onisleme_ms", "sonislem_ms", "param_m", "boyut_mb"):
            if s.get(k) is not None:
                metrikler[k] = s[k]
        for ad, d in s.get("sinif", {}).items():
            metrikler[f"sinif/{ad}/map50_95"] = d["map"]
            metrikler[f"sinif/{ad}/map50"] = d["map50"]
        parametreler = {"model": s["etiket"], "model_yolu": s["yol"], "kip": cfg["kip"],
                        "imgsz": s.get("imgsz"), "sinif_sayisi": len(s.get("siniflar") or []),
                        "siniflar": ", ".join(s.get("siniflar") or [])}
        for k, ad in (("mimari", "mimari"), ("egitim_verisi", "egitim_verisi"),
                      ("tarih", "egitim_tarihi"), ("epoch", "egitim_epoch"),
                      ("imgsz_egitim", "egitim_imgsz")):
            if s.get(k):
                parametreler[ad] = s[k]
        if cfg["kip"] == "olcum":
            parametreler.update({"veri": cfg["veri"], "bolum": cfg["bolum"],
                                 "batch": cfg["batch"], "conf": cfg["conf"], "iou": cfg["iou"],
                                 "cihaz": cfg["cihaz_metin"], "half": cfg["half"]})
        etiketler = {"arac": "dogruluk_kiyasi", "kiyas_id": cfg["kiyas_id"],
                     "kaynak": s.get("kaynak", "")}
        if s.get("not"):
            etiketler["not"] = s["not"]
        if s.get("uyari"):
            etiketler["uyari"] = s["uyari"]
        notu = mlflow_kaydet(cfg["cikti"], DENEY, f"{cfg['kiyas_id']}_{s['etiket']}",
                             parametreler=parametreler, metrikler=metrikler,
                             etiketler=etiketler, dosyalar=s.get("grafikler"),
                             seriler=s.get("seriler"))
        if notu:
            self.log.emit(notu)

    def _mlflow_ozet(self, raporlar: dict):
        cfg = self.cfg
        gecerli = [s for s in self.sonuclar if not s.get("hata")]
        if not cfg.get("mlflow") or not gecerli:
            return
        en = max(gecerli, key=lambda s: s["map"])
        notu = mlflow_kaydet(
            cfg["cikti"], DENEY, f"{cfg['kiyas_id']}_OZET",
            parametreler={"kip": cfg["kip"], "model_sayisi": len(gecerli),
                          "modeller": ", ".join(s["etiket"] for s in gecerli),
                          "en_iyi_model": en["etiket"],
                          **({"veri": cfg["veri"], "bolum": cfg["bolum"]}
                             if cfg["kip"] == "olcum" else {})},
            metrikler={"en_iyi_map50_95": en["map"]},
            etiketler={"arac": "dogruluk_kiyasi", "kiyas_id": cfg["kiyas_id"], "tur": "ozet"},
            dosyalar=[raporlar.get(k) for k in ("html", "csv", "txt")])
        if notu:
            self.log.emit(notu)


# ─────────────────────────────────────────────── pencere

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Doğruluk Kıyası — birden çok modeli kıyasla")
        self.setMinimumSize(1100, 700)
        self._out_dir = ""
        self._worker = None
        self._sonuclar = []
        self._cfg = {}
        self._raporlar = {}
        self._mlflow_ui = None
        self._build_ui()
        self._build_menu()
        self._tazele()

    # ── UI
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        vbox = QVBoxLayout(root)
        vbox.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_center())
        splitter.addWidget(self._build_ayarlar())
        splitter.setSizes([900, 400])
        splitter.setStretchFactor(0, 1)
        vbox.addWidget(splitter, 1)
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage(
            "Model ekle ve Başlat'a bas. data.yaml seçersen modeller aynı veride ölçülür.")

    def _build_center(self) -> QWidget:
        self.tabs = QTabWidget()
        self.ozet_tablo = QTableWidget(0, 1 + len(SUTUNLAR) + len(KUNYE) + 1)
        self.ozet_tablo.setHorizontalHeaderLabels(
            ["Model"] + [b for _a, b, _i in SUTUNLAR] + [b for _a, b in KUNYE] + ["Not"])
        self._tablo_ayarla(self.ozet_tablo)
        self.tabs.addTab(self.ozet_tablo, "Özet")

        self.sinif_tablo = QTableWidget(0, 0)
        self._tablo_ayarla(self.sinif_tablo)
        self.tabs.addTab(self.sinif_tablo, "Sınıf bazında")

        self.rapor_kutu = QTextEdit()
        self.rapor_kutu.setReadOnly(True)
        self.rapor_kutu.setStyleSheet("font-family:monospace; font-size:12px;")
        self.tabs.addTab(self.rapor_kutu, "Rapor")

        self.log_kutu = QTextEdit()
        self.log_kutu.setReadOnly(True)
        self.log_kutu.setStyleSheet("font-family:monospace; font-size:11px;")
        self.tabs.addTab(self.log_kutu, "Günlük")
        return self.tabs

    def _tablo_ayarla(self, t: QTableWidget):
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setAlternatingRowColors(True)
        t.verticalHeader().setVisible(False)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)

    def _build_ayarlar(self) -> QWidget:
        dis = QWidget()
        dis_v = QVBoxLayout(dis)
        dis_v.setContentsMargins(0, 0, 0, 0)
        dis_v.setSpacing(6)
        dis.setMinimumWidth(350)
        dis.setMaximumWidth(470)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(10)

        # ── modeller (asıl girdi, en üstte)
        grp = QGroupBox("Modeller")
        g = QVBoxLayout(grp)
        self.model_list = QListWidget()
        self.model_list.setMinimumHeight(120)
        self.model_list.setToolTip("Sayı sınırı yok. Etiket, dosya adından üretilir.")
        g.addWidget(self.model_list)
        h = QHBoxLayout()
        ekle = QPushButton("+ Model Ekle…")
        ekle.clicked.connect(self._model_ekle)
        h.addWidget(ekle)
        self.kaldir_btn = QPushButton("Seçileni Kaldır")
        self.kaldir_btn.clicked.connect(self._model_kaldir)
        h.addWidget(self.kaldir_btn)
        g.addLayout(h)
        v.addWidget(grp)

        # ── veri (isteğe bağlı)
        grp = QGroupBox("Etiketli veri (isteğe bağlı)")
        g = QVBoxLayout(grp)
        self.veri_edit = QLineEdit()
        self.veri_edit.setPlaceholderText("data.yaml — boşsa eğitim kayıtları kıyaslanır")
        h = self._dosya_satiri(self.veri_edit, self._veri_sec)
        self.veri_temizle_btn = QPushButton("×")
        self.veri_temizle_btn.setFixedWidth(30)
        # temanın düğme iç boşluğu 30 px'lik düğmede metni tamamen kesiyordu
        self.veri_temizle_btn.setStyleSheet("padding:0px; font-size:15px;")
        self.veri_temizle_btn.setToolTip("data.yaml seçimini kaldır")
        self.veri_temizle_btn.clicked.connect(self._veri_temizle)
        h.addWidget(self.veri_temizle_btn)
        g.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel("Bölüm"))
        self.bolum_combo = QComboBox()
        self.bolum_combo.addItem("val", "val")
        self.bolum_combo.addItem("test", "test")
        self.bolum_combo.setToolTip(
            "Modellerin hiçbirinin eğitimde görmediği bölümü seç. Eğitimde\n"
            "erken durdurma 'val' bölümüne bakar; son karar için 'test' daha dürüsttür.")
        h.addWidget(self.bolum_combo, 1)
        g.addLayout(h)
        self.veri_bilgi = QLabel()
        self.veri_bilgi.setWordWrap(True)
        self.veri_bilgi.setStyleSheet("color:#6b7686; font-size:11px;")
        g.addWidget(self.veri_bilgi)
        v.addWidget(grp)

        # ── ölçüm ayarları
        grp = QGroupBox("Ölçüm ayarları")
        g = QVBoxLayout(grp)
        self.model_imgsz_chk = QCheckBox("Her modeli kendi eğitim boyutunda ölç")
        self.model_imgsz_chk.setChecked(True)
        self.model_imgsz_chk.setToolTip(
            "Açıkken her model eğitildiği imgsz ile ölçülür — sahada nasıl\n"
            "çalışacaksa öyle. 1280 ile eğitilmiş modeli 640'ta ölçmek onu\n"
            "haksız yere kötü gösterir. Kapalıyken aşağıdaki ortak imgsz kullanılır.")
        self.model_imgsz_chk.toggled.connect(self._tazele)
        g.addWidget(self.model_imgsz_chk)
        self.imgsz_spin = QSpinBox()
        self.imgsz_spin.setRange(64, 4096)
        self.imgsz_spin.setSingleStep(32)
        self.imgsz_spin.setValue(640)
        g.addLayout(self._satir("imgsz", self.imgsz_spin))
        self.batch_spin = QSpinBox()
        self.batch_spin.setRange(1, 256)
        self.batch_spin.setValue(8)
        g.addLayout(self._satir("Batch", self.batch_spin))
        self.conf_spin = QDoubleSpinBox()
        self.conf_spin.setDecimals(3)
        self.conf_spin.setRange(0.001, 0.99)
        self.conf_spin.setSingleStep(0.01)
        self.conf_spin.setValue(0.001)
        self.conf_spin.setToolTip(
            "mAP için düşük tutulmalı (0.001): eğri bütün eşiklerde çizilir.\n"
            "Yükseltmek mAP'i yapay olarak düşürür.")
        g.addLayout(self._satir("conf", self.conf_spin))
        self.iou_spin = QDoubleSpinBox()
        self.iou_spin.setDecimals(2)
        self.iou_spin.setRange(0.1, 0.95)
        self.iou_spin.setSingleStep(0.05)
        self.iou_spin.setValue(0.7)
        g.addLayout(self._satir("NMS IoU", self.iou_spin))
        self.cihaz_combo = cihaz_combo_doldur(QComboBox())
        g.addLayout(self._satir("Cihaz", self.cihaz_combo))
        self.half_chk = QCheckBox("FP16 (yalnız GPU)")
        g.addWidget(self.half_chk)
        v.addWidget(grp)
        v.addStretch()
        scroll.setWidget(w)
        dis_v.addWidget(scroll, 1)

        # ── kaydırmayan çalıştırma şeridi
        serit = QFrame()
        sv = QVBoxLayout(serit)
        sv.setContentsMargins(8, 6, 8, 8)
        sv.setSpacing(6)
        lbl = QLabel("Çıktı klasörü")
        lbl.setStyleSheet("font-weight:normal; font-size:11px;")
        sv.addWidget(lbl)
        self.out_edit = QLineEdit()
        self.out_edit.setPlaceholderText("raporun ve MLflow deposunun yazılacağı klasör")
        sv.addLayout(self._dosya_satiri(self.out_edit, self._cikti_sec))
        self.mlflow_chk = onay_kutusu()
        if mlflow_var():
            self.mlflow_chk.setChecked(True)
        sv.addWidget(self.mlflow_chk)

        h = QHBoxLayout()
        self.rapor_btn = QPushButton("Raporu Aç")
        self.rapor_btn.setToolTip(
            "Tek dosyalık sunum raporunu (rapor.html) tarayıcıda açar.\n"
            "Grafikler dosyanın içinde; e-postayla gönderilebilir.")
        self.rapor_btn.clicked.connect(self._rapor_ac)
        h.addWidget(self.rapor_btn)
        self.mlflow_btn = QPushButton("MLflow'da Aç")
        self.mlflow_btn.setToolTip(
            "Çıktı klasöründeki MLflow deposuyla yerel bir 'mlflow ui' başlatır\n"
            "ve tarayıcıda açar. Kıyas için turları seçip 'Compare'e bas.")
        self.mlflow_btn.clicked.connect(self._mlflow_ac)
        h.addWidget(self.mlflow_btn)
        self.klasor_btn = QPushButton("Klasör")
        self.klasor_btn.setToolTip("Çıktı klasörünü dosya yöneticisinde açar")
        self.klasor_btn.clicked.connect(self._klasor_ac)
        h.addWidget(self.klasor_btn)
        sv.addLayout(h)

        self.start_btn = QPushButton("▶  Kıyası Başlat")
        self.start_btn.setMinimumHeight(38)
        # :disabled ayrıca verilmeli — yoksa kapalı düğme de mavi görünüp
        # "basılabilir" sanılıyordu
        self.start_btn.setStyleSheet(
            "QPushButton{background:#2e6da4; color:#f5f8fb; font-weight:bold; font-size:13px;"
            "border:1px solid #275b8c; border-radius:4px; padding:8px 12px;}"
            "QPushButton:disabled{background:#eceff3; color:#9aa5b1; border-color:#c9d1da;}")
        self.start_btn.clicked.connect(self._baslat)
        sv.addWidget(self.start_btn)
        h = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        h.addWidget(self.progress, 1)
        self.cancel_btn = QPushButton("İptal")
        self.cancel_btn.setFixedWidth(70)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setToolTip("Ölçülmekte olan model bitince durur")
        self.cancel_btn.clicked.connect(self._iptal)
        h.addWidget(self.cancel_btn)
        sv.addLayout(h)
        dis_v.addWidget(serit)
        return dis

    def _dosya_satiri(self, edit: QLineEdit, slot) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setSpacing(6)
        edit.setReadOnly(True)
        edit.setStyleSheet("font-size:11px; font-family:monospace;")
        h.addWidget(edit, 1)
        b = QPushButton("Seç…")
        b.setFixedWidth(68)
        b.clicked.connect(slot)
        h.addWidget(b)
        return h

    def _satir(self, metin, widget) -> QHBoxLayout:
        h = QHBoxLayout()
        lb = QLabel(metin)
        lb.setStyleSheet("font-weight:normal;")
        h.addWidget(lb)
        h.addStretch()
        widget.setFixedWidth(130)
        h.addWidget(widget)
        return h

    def _build_menu(self):
        m = self.menuBar().addMenu("Dosya")
        for etiket, slot in (("Model Ekle…", self._model_ekle),
                             ("data.yaml Seç…", self._veri_sec),
                             ("Çıktı Klasörü…", self._cikti_sec)):
            a = QAction(etiket, self)
            a.triggered.connect(slot)
            m.addAction(a)
        m.addSeparator()
        a = QAction("Çıkış", self)
        a.triggered.connect(self.close)
        m.addAction(a)

    # ── seçimler
    def _veri_sec(self):
        yol, _ = QFileDialog.getOpenFileName(
            self, "data.yaml seç", "", "YAML (*.yaml *.yml)")
        if yol:
            self._veri_ayarla(yol)

    def disaridan_al(self, veri: dict):
        """Başka araçtan gelen model ve veri seti (`arac_istegi`)."""
        if veri.get("veri"):
            self._veri_ayarla(veri["veri"])
        if veri.get("model"):
            self.modelleri_ekle([veri["model"]])

    def _veri_ayarla(self, yol: str):
        self.veri_edit.setText(yol)
        if not self._out_dir:
            self._cikti_ayarla(os.path.join(os.path.dirname(yol), "dogruluk_kiyasi"))
        self._tazele()

    def _veri_temizle(self):
        self.veri_edit.clear()
        self._tazele()

    def _model_ekle(self):
        yollar, _ = QFileDialog.getOpenFileNames(
            self, "Model seç", "", "YOLO modeli (*.pt)")
        self.modelleri_ekle(yollar)

    def modelleri_ekle(self, yollar: list):
        mevcut = set(self._model_yollari())
        for y in yollar:
            if y and y not in mevcut:
                it = QListWidgetItem(y)
                it.setToolTip(y)
                it.setData(Qt.UserRole, y)
                self.model_list.addItem(it)
                mevcut.add(y)
        if yollar and not self._out_dir:
            self._cikti_ayarla(os.path.join(os.path.dirname(yollar[0]), "dogruluk_kiyasi"))
        self._etiketleri_tazele()
        self._tazele()

    def _model_kaldir(self):
        for it in self.model_list.selectedItems():
            self.model_list.takeItem(self.model_list.row(it))
        self._etiketleri_tazele()
        self._tazele()

    def _model_yollari(self) -> list:
        return [self.model_list.item(i).data(Qt.UserRole) or self.model_list.item(i).text()
                for i in range(self.model_list.count())]

    def _etiketleri_tazele(self):
        yollar = self._model_yollari()
        for i, (y, et) in enumerate(zip(yollar, etiketler_uret(yollar))):
            it = self.model_list.item(i)
            it.setData(Qt.UserRole, y)
            it.setText(et)

    def _cikti_sec(self):
        d = QFileDialog.getExistingDirectory(self, "Kıyas çıktı klasörü")
        if d:
            self._cikti_ayarla(d)
            self._tazele()

    def _cikti_ayarla(self, d: str):
        self._out_dir = d
        self.out_edit.setText(d)

    def _kip(self) -> str:
        return "olcum" if self.veri_edit.text() else "kayit"

    def _tazele(self):
        calisiyor = self._worker is not None
        n = self.model_list.count()
        self.start_btn.setEnabled(not calisiyor and n >= 1 and bool(self._out_dir))
        self.kaldir_btn.setEnabled(not calisiyor and n > 0)
        self.cancel_btn.setEnabled(calisiyor)
        self.imgsz_spin.setEnabled(not self.model_imgsz_chk.isChecked())
        veri_var = self._kip() == "olcum"
        self.veri_temizle_btn.setEnabled(veri_var and not calisiyor)
        self.bolum_combo.setEnabled(veri_var)
        for wdg in (self.batch_spin, self.conf_spin, self.iou_spin):
            wdg.setEnabled(veri_var)
        if veri_var:
            adlar = veri_siniflari(self.veri_edit.text())
            if adlar:
                ozet = ", ".join(adlar[k] for k in sorted(adlar)[:30])
                self.veri_bilgi.setText(f"{len(adlar)} sınıf: {ozet}")
            else:
                self.veri_bilgi.setText("data.yaml'da sınıf listesi (names) bulunamadı")
        else:
            self.veri_bilgi.setText(
                "Veri seçilmedi: modellerin içine eğitimde yazılmış sonuçlar ve epoch "
                "eğrileri kıyaslanır, hız ölçülür. Her model kendi val setinde "
                "ölçüldüğü için birebir kıyas değildir.")
        db = izleme_adresi(self._out_dir)[len("sqlite:///"):] if self._out_dir else ""
        self.mlflow_btn.setEnabled(mlflow_var() and bool(db) and os.path.exists(db))
        self.rapor_btn.setEnabled(bool(self._raporlar.get("html"))
                                  and os.path.exists(self._raporlar.get("html", "")))
        self.klasor_btn.setEnabled(bool(self._out_dir) and os.path.isdir(self._out_dir))

    # ── çalıştırma
    def _baslat(self):
        if self.model_list.count() < 2:
            if QMessageBox.question(
                    self, "Tek model",
                    "Tek model seçili: sonuç bir kıyas değil, o modelin ölçümü olur. "
                    "Yine de devam edilsin mi?") != QMessageBox.Yes:
                return
        os.makedirs(self._out_dir, exist_ok=True)
        yollar = self._model_yollari()
        kiyas_id = time.strftime("%Y%m%d_%H%M%S")
        self._cfg = {
            "kip": self._kip(),
            "veri": self.veri_edit.text(),
            "bolum": self.bolum_combo.currentData(),
            "model_imgsz": self.model_imgsz_chk.isChecked(),
            "imgsz": self.imgsz_spin.value(),
            "batch": self.batch_spin.value(),
            "conf": self.conf_spin.value(),
            "iou": self.iou_spin.value(),
            "cihaz": self.cihaz_combo.currentData(),
            "cihaz_metin": self.cihaz_combo.currentText(),
            "half": self.half_chk.isChecked(),
            "modeller": list(zip(etiketler_uret(yollar), yollar)),
            "cikti": self._out_dir,
            "kiyas_id": kiyas_id,
            "kiyas_klasoru": os.path.join(self._out_dir, f"kiyas_{kiyas_id}"),
            "mlflow": self.mlflow_chk.isChecked() and self.mlflow_chk.isEnabled(),
        }
        self._sonuclar = []
        self._raporlar = {}
        self.ozet_tablo.setRowCount(0)
        self.sinif_tablo.clear()
        self.sinif_tablo.setRowCount(0)
        self.sinif_tablo.setColumnCount(0)
        self.rapor_kutu.clear()
        self.log_kutu.clear()
        self.progress.setValue(0)
        self.tabs.setCurrentIndex(0)

        self._worker = KiyasWorker(self._cfg)
        self._worker.model_bitti.connect(self._model_bitti)
        self._worker.ilerleme.connect(self._ilerleme)
        self._worker.log.connect(self._log)
        self._worker.raporlar.connect(self._raporlar_geldi)
        self._worker.finished.connect(self._bitti)
        self._worker.start()
        self._tazele()
        self.status.showMessage("Ölçülüyor…" if self._cfg["kip"] == "olcum"
                                else "Eğitim kayıtları okunuyor, hız ölçülüyor…")

    def _iptal(self):
        if self._worker:
            self._worker.iptal()
            self.status.showMessage("Şu anki model bitince durulacak…")

    def _ilerleme(self, biten: int, toplam: int):
        self.progress.setValue(int(100 * biten / max(1, toplam)))

    def _log(self, metin: str):
        self.log_kutu.append(metin)

    def _model_bitti(self, sonuc: dict):
        self._sonuclar.append(sonuc)
        self._ozet_doldur()

    def _raporlar_geldi(self, raporlar: dict):
        self._raporlar = raporlar
        self.rapor_kutu.setPlainText(raporlar.get("metin", ""))

    def _bitti(self):
        self._worker = None
        self._sinif_doldur()
        self._tazele()
        self.status.showMessage("Bitti. Sunum raporu için 'Raporu Aç'.")

    # ── tablolar
    def _hucre(self, metin, sayi=None, vurgu=False) -> QTableWidgetItem:
        it = QTableWidgetItem(metin)
        if sayi is not None:
            it.setData(Qt.UserRole, sayi)
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if vurgu:
            f = QFont()
            f.setBold(True)
            it.setFont(f)
            it.setBackground(QColor(VURGU))
        return it

    def _ozet_doldur(self):
        en = en_iyiler(self._sonuclar)
        sirali = sorted(self._sonuclar,
                        key=lambda s: (bool(s.get("hata")), -s.get("map", 0)))
        t = self.ozet_tablo
        t.setRowCount(len(sirali))
        for r, s in enumerate(sirali):
            t.setItem(r, 0, self._hucre(s["etiket"]))
            t.item(r, 0).setToolTip(s["yol"])
            c = 1
            for anahtar, _b, _i in SUTUNLAR:
                deger = s.get(anahtar)
                if s.get("hata") or deger is None:
                    t.setItem(r, c, self._hucre("—"))
                else:
                    metin = f"{deger:.1f}" if anahtar.endswith("_ms") else f"{deger:.3f}"
                    t.setItem(r, c, self._hucre(metin, deger, en.get(anahtar) == s["etiket"]))
                c += 1
            for anahtar, _b in KUNYE:
                deger = s.get(anahtar)
                if deger is None:
                    t.setItem(r, c, self._hucre("—"))
                else:
                    metin = str(deger) if isinstance(deger, int) else f"{deger:.1f}" \
                        if anahtar == "boyut_mb" else f"{deger:.2f}"
                    t.setItem(r, c, self._hucre(metin, deger))
                c += 1
            notu = ("✗ " + s["hata"]) if s.get("hata") else "  ".join(
                x for x in (("⚠ " + s["uyari"]) if s.get("uyari") else "", s.get("not", "")) if x)
            t.setItem(r, c, self._hucre(notu))
            t.item(r, c).setToolTip(notu)

    def _sinif_doldur(self):
        gecerli = [s for s in self._sonuclar if not s.get("hata")]
        siniflar = []
        for s in gecerli:
            for ad in s.get("sinif", {}):
                if ad not in siniflar:
                    siniflar.append(ad)
        t = self.sinif_tablo
        t.clear()
        t.setColumnCount(len(gecerli) + 1)
        t.setHorizontalHeaderLabels(["Sınıf (mAP50-95)"] + [s["etiket"] for s in gecerli])
        t.setRowCount(len(siniflar))
        for r, ad in enumerate(siniflar):
            ornek = next((s["sinif"][ad].get("ornek") for s in gecerli
                          if ad in s["sinif"] and "ornek" in s["sinif"][ad]), None)
            t.setItem(r, 0, self._hucre(ad if ornek is None else f"{ad}  ({ornek})"))
            degerler = [s["sinif"].get(ad, {}).get("map") for s in gecerli]
            mevcut = [d for d in degerler if d is not None]
            en = max(mevcut) if len(mevcut) >= 2 else None
            for c, d in enumerate(degerler, 1):
                if d is None:
                    t.setItem(r, c, self._hucre("—"))
                else:
                    t.setItem(r, c, self._hucre(f"{d:.3f}", d, en is not None and d == en))

    # ── açma düğmeleri
    def _rapor_ac(self):
        yol = self._raporlar.get("html")
        if yol and os.path.exists(yol):
            QDesktopServices.openUrl(QUrl.fromLocalFile(yol))

    def _mlflow_ac(self):
        if not self._out_dir:
            return
        if self._mlflow_ui is not None and self._mlflow_ui[0].poll() is None:
            QDesktopServices.openUrl(QUrl(f"http://127.0.0.1:{self._mlflow_ui[1]}"))
            return
        port = bos_port()
        try:
            ortam = dict(os.environ, MLFLOW_DISABLE_AGENT_HINT="1")
            proc = subprocess.Popen(
                [sys.executable, "-m", "mlflow", "ui",
                 "--backend-store-uri", izleme_adresi(self._out_dir),
                 "--host", "127.0.0.1", "--port", str(port)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True, env=ortam)
        except OSError as e:
            QMessageBox.warning(self, "MLflow açılamadı",
                                f"{e}\n\nElle açmak için:\n{kayit_ipucu(self._out_dir)}")
            return
        self._mlflow_ui = (proc, port)
        self._log(f"MLflow arayüzü başlatıldı → http://127.0.0.1:{port}")
        self.status.showMessage("MLflow arayüzü açılıyor…")
        QTimer.singleShot(4000, lambda: QDesktopServices.openUrl(
            QUrl(f"http://127.0.0.1:{port}")))

    def _klasor_ac(self):
        hedef = self._raporlar.get("klasor") or self._out_dir
        if hedef and os.path.isdir(hedef):
            QDesktopServices.openUrl(QUrl.fromLocalFile(hedef))

    def closeEvent(self, ev):
        if not kapanabilir(self, self._worker):
            ev.ignore()
            return
        if self._mlflow_ui is not None and self._mlflow_ui[0].poll() is None:
            self._mlflow_ui[0].terminate()
        super().closeEvent(ev)


def main():
    app = QApplication(sys.argv)
    from .. import tema as _tema
    from .. import proje as _proje
    _tema.tema_yukle()
    _tema.yamalari_kur()
    _proje.yukle()
    _proje.yamalari_kur()
    app.setStyleSheet(_tema.stil())
    app.setApplicationName("Doğruluk Kıyası")
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
