"""Doğruluk Kıyası — iki ya da daha fazla .pt modelini etiketli veride ölçer.

Model Karşılaştır aynı videoda modelleri yan yana gösterir ama etiket
kullanmaz: "hangisi daha çok tespit etti" sorusunu cevaplar, "hangisi
doğru tespit etti" sorusunu cevaplayamaz. Bu araç ikinci soru için.

Akış: data.yaml + bölüm (val/test) + istenen sayıda model → Başlat. Her model
sırayla ultralytics'in `val()` çağrısıyla aynı veride, aynı ayarla ölçülür.
Sonuç:

  * Özet tablosu   — mAP50, mAP50-95, kesinlik, duyarlılık, F1, çıkarım süresi;
                     her sütunun en iyisi vurgulanır.
  * Sınıf bazında  — her sınıf için model başına mAP50-95: "genelde iyi ama
                     şu sınıfta kötü" durumunu tek bakışta gösterir.
  * Rapor          — metin özet; çıktı klasörüne CSV ve TXT olarak da yazılır.

MLflow kutusu işaretliyse her model ayrı bir tur olarak "boxify-dogruluk-kiyasi"
deneyine yazılır. Ayrı tur, çünkü MLflow'un kıyas ekranı turları yan yana koyar.
Aynı koşudan çıkan turlar ortak bir `kiyas_id` etiketi taşır; MLflow'da
`tags.kiyas_id = "…"` ile süzülüp birlikte seçilebilir.

Sınıf uyumu: model başka sınıf listesiyle eğitildiyse (sayı ya da sıra farklı)
ölçüm anlamsız olur — sınıf 0'ın adı modelde "kamyon", veride "tır" olabilir.
Bu durum koşu durdurulmadan tabloya ve rapora uyarı olarak yazılır.

Bağımlılık: PyQt5, ultralytics, PyYAML. MLflow isteğe bağlı.
"""
import csv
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
from .mlflow_kayit import (onay_kutusu, kaydet as mlflow_kaydet, mlflow_var,
                           izleme_adresi, kayit_ipucu)
from .model_bilgi import cihaz_combo_doldur

DENEY = "boxify-dogruluk-kiyasi"

# (anahtar, başlık, büyük-olan-iyi-mi)
SUTUNLAR = [
    ("map50", "mAP50", True),
    ("map", "mAP50-95", True),
    ("kesinlik", "Kesinlik", True),
    ("duyarlilik", "Duyarlılık", True),
    ("f1", "F1", True),
    ("cikarim_ms", "Çıkarım (ms/görsel)", False),
]
VURGU = "#dbe8f5"


# ─────────────────────────────────────────────── saf yardımcılar (Qt'siz)

def veri_siniflari(yaml_yolu: str) -> dict:
    """data.yaml'daki sınıf adları → {id: ad}. Okunamazsa boş sözlük."""
    try:
        import yaml
        with open(yaml_yolu, encoding="utf-8") as f:
            veri = yaml.safe_load(f) or {}
    except Exception:
        return {}
    adlar = veri.get("names") or {}
    if isinstance(adlar, list):
        return {i: str(a) for i, a in enumerate(adlar)}
    if isinstance(adlar, dict):
        try:
            return {int(k): str(v) for k, v in adlar.items()}
        except (TypeError, ValueError):
            return {}
    return {}


def sinif_uyumu(model_siniflari: dict, veri_siniflari_: dict) -> str:
    """Boş metin = uyumlu. Değilse kullanıcıya gösterilecek kısa uyarı."""
    if not model_siniflari or not veri_siniflari_:
        return ""
    m = [model_siniflari[k] for k in sorted(model_siniflari)]
    v = [veri_siniflari_[k] for k in sorted(veri_siniflari_)]
    if m == v:
        return ""
    if sorted(m) == sorted(v):
        return "sınıf sırası veriden farklı — ölçüm güvenilmez"
    if len(m) != len(v):
        return f"sınıf sayısı farklı (model {len(m)}, veri {len(v)})"
    return "sınıf adları veriden farklı"


def etiketler_uret(yollar: list) -> list:
    """Model yollarından okunur, birbirinden ayrılan etiketler üretir.

    Eğitim çıktıları hep `…/<koşu>/weights/best.pt` adını taşıdığından
    yalnızca dosya adı ("best") kıyasta işe yaramaz; aynı ad tekrar ederse
    koşu klasörünün adı da eklenir ("egitim3/best").
    """
    kok = [os.path.splitext(os.path.basename(y))[0] for y in yollar]
    out = []
    for y, ad in zip(yollar, kok):
        if kok.count(ad) > 1:
            ust = os.path.dirname(os.path.abspath(y))
            if os.path.basename(ust) == "weights":
                ust = os.path.dirname(ust)
            ad = f"{os.path.basename(ust)}/{ad}"
        out.append(ad)
    # hâlâ çakışan varsa sıra numarası ekle
    gorulen, sonuc = {}, []
    for ad in out:
        gorulen[ad] = gorulen.get(ad, 0) + 1
        sonuc.append(ad if gorulen[ad] == 1 else f"{ad} ({gorulen[ad]})")
    return sonuc


def _f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if (p + r) > 0 else 0.0


def metrikleri_cikar(metrics) -> dict:
    """ultralytics DetMetrics → düz sözlük (Qt ve MLflow için)."""
    box = metrics.box
    p, r = float(box.mp), float(box.mr)
    hiz = dict(getattr(metrics, "speed", None) or {})
    names = dict(getattr(metrics, "names", None) or {})
    adetler = getattr(metrics, "nt_per_class", None)
    sinif = {}
    indeksler = getattr(box, "ap_class_index", None)   # numpy dizisi: `or` kullanma
    for j, c in enumerate([] if indeksler is None else list(indeksler)):
        cp, cr, ap50, ap = (float(x) for x in box.class_result(j))
        ad = str(names.get(int(c), int(c)))
        sinif[ad] = {"kesinlik": cp, "duyarlilik": cr, "map50": ap50, "map": ap}
        if adetler is not None and int(c) < len(adetler):
            sinif[ad]["ornek"] = int(adetler[int(c)])
    return {
        "map50": float(box.map50),
        "map": float(box.map),
        "kesinlik": p,
        "duyarlilik": r,
        "f1": _f1(p, r),
        "onisleme_ms": float(hiz.get("preprocess", 0.0)),
        "cikarim_ms": float(hiz.get("inference", 0.0)),
        "sonislem_ms": float(hiz.get("postprocess", 0.0)),
        "sinif": sinif,
    }


def en_iyiler(sonuclar: list) -> dict:
    """Her sütun için en iyi modelin etiketi. Hatalı sonuçlar sayılmaz."""
    gecerli = [s for s in sonuclar if not s.get("hata")]
    out = {}
    for anahtar, _b, buyuk_iyi in SUTUNLAR:
        adaylar = [s for s in gecerli if s.get(anahtar) is not None]
        if len(adaylar) < 2:
            continue
        sec = max if buyuk_iyi else min
        out[anahtar] = sec(adaylar, key=lambda s: s[anahtar])["etiket"]
    return out


def csv_yaz(sonuclar: list, yol: str):
    """Özet + sınıf bazında satırlar tek CSV'de (Excel'de süzülebilsin diye)."""
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "sinif", "map50", "map50_95", "kesinlik",
                    "duyarlilik", "f1", "cikarim_ms", "uyari", "yol"])
        for s in sonuclar:
            if s.get("hata"):
                w.writerow([s["etiket"], "", "", "", "", "", "", "",
                            "HATA: " + s["hata"], s["yol"]])
                continue
            w.writerow([s["etiket"], "(tümü)", f"{s['map50']:.4f}", f"{s['map']:.4f}",
                        f"{s['kesinlik']:.4f}", f"{s['duyarlilik']:.4f}",
                        f"{s['f1']:.4f}", f"{s['cikarim_ms']:.2f}",
                        s.get("uyari", ""), s["yol"]])
            for ad, d in s.get("sinif", {}).items():
                w.writerow([s["etiket"], ad, f"{d['map50']:.4f}", f"{d['map']:.4f}",
                            f"{d['kesinlik']:.4f}", f"{d['duyarlilik']:.4f}",
                            f"{_f1(d['kesinlik'], d['duyarlilik']):.4f}", "", "", ""])


def rapor_metni(sonuclar: list, cfg: dict) -> str:
    L = ["═══ DOĞRULUK KIYASI RAPORU ═══",
         f"Veri: {cfg['veri']}   bölüm: {cfg['bolum']}",
         f"Ayar: imgsz={cfg['imgsz']}  batch={cfg['batch']}  conf={cfg['conf']:g}  "
         f"iou={cfg['iou']:g}  cihaz={cfg['cihaz_metin']}" + ("  FP16" if cfg.get("half") else ""),
         ""]
    gecerli = sorted([s for s in sonuclar if not s.get("hata")],
                     key=lambda s: -s["map"])
    L.append(f"{'sıra':<5s}{'model':<24s}{'mAP50':>8s}{'mAP50-95':>10s}{'P':>8s}"
             f"{'R':>8s}{'F1':>8s}{'ms/görsel':>11s}")
    for i, s in enumerate(gecerli, 1):
        L.append(f"{i:<5d}{s['etiket'][:23]:<24s}{s['map50']:>8.3f}{s['map']:>10.3f}"
                 f"{s['kesinlik']:>8.3f}{s['duyarlilik']:>8.3f}{s['f1']:>8.3f}"
                 f"{s['cikarim_ms']:>11.1f}")
    if len(gecerli) >= 2:
        bas, iki = gecerli[0], gecerli[1]
        L += ["", f"En iyi (mAP50-95): {bas['etiket']} — ikinciden "
                  f"{(bas['map'] - iki['map']) * 100:+.1f} puan önde."]
        if abs(bas["map"] - iki["map"]) < 0.005:
            L.append("Fark 0.5 puanın altında: bu veri büyüklüğünde gürültü "
                     "sayılabilir; hız ya da sınıf bazındaki farka göre seç.")
        hizli = min(gecerli, key=lambda s: s["cikarim_ms"])
        if hizli is not bas and hizli["cikarim_ms"] > 0:
            L.append(f"En hızlı: {hizli['etiket']} ({hizli['cikarim_ms']:.1f} ms/görsel, "
                     f"en iyiden {bas['cikarim_ms'] / hizli['cikarim_ms']:.1f}× hızlı).")

        # Sınıf bazında kazananlar: genel sıralamayla çelişen sınıfları göster
        siniflar = sorted({ad for s in gecerli for ad in s.get("sinif", {})})
        celisen = []
        for ad in siniflar:
            olan = [s for s in gecerli if ad in s.get("sinif", {})]
            if len(olan) < 2:
                continue
            kaz = max(olan, key=lambda s: s["sinif"][ad]["map"])
            if kaz is not bas:
                celisen.append(f"  {ad}: {kaz['etiket']} "
                               f"({kaz['sinif'][ad]['map']:.3f} > "
                               f"{bas['sinif'].get(ad, {}).get('map', 0):.3f})")
        if celisen:
            L += ["", "En iyi modelin geride kaldığı sınıflar (mAP50-95):"] + celisen

    uyarilar = [s for s in sonuclar if s.get("uyari")]
    hatalar = [s for s in sonuclar if s.get("hata")]
    if uyarilar or hatalar:
        L += ["", "Notlar:"]
        L += [f"  ⚠ {s['etiket']}: {s['uyari']}" for s in uyarilar]
        L += [f"  ✗ {s['etiket']}: {s['hata']}" for s in hatalar]
    return "\n".join(L)


def bos_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


# ─────────────────────────────────────────────── iş parçacığı

class KiyasWorker(QThread):
    """Modelleri sırayla aynı veride `val()` ile ölçer."""
    model_bitti = pyqtSignal(dict)       # tek modelin sonucu
    ilerleme = pyqtSignal(int, int)      # biten, toplam
    log = pyqtSignal(str)

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self._iptal = False

    def iptal(self):
        self._iptal = True

    def _val_ayarlari(self, gecici: str, ad: str) -> dict:
        cfg = self.cfg
        kw = dict(data=cfg["veri"], split=cfg["bolum"], imgsz=cfg["imgsz"],
                  batch=cfg["batch"], conf=cfg["conf"], iou=cfg["iou"],
                  plots=False, save_json=False,
                  verbose=False, project=gecici, name=ad, exist_ok=True)
        # half yalnız istenince: yeni ultralytics kapalıyken bile verilmesini
        # "eskidi" uyarısıyla karşılıyor
        if cfg.get("half"):
            kw["half"] = True
        if cfg.get("cihaz") is not None:
            kw["device"] = cfg["cihaz"]
        return kw

    def _isit(self, YOLO, gecici: str):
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
            YOLO(self.cfg["modeller"][0][1]).val(**self._val_ayarlari(gecici, "isinma"))
        except Exception:
            pass

    def run(self):
        cfg = self.cfg
        try:
            from ultralytics import YOLO
        except Exception as e:
            for etiket, yol in cfg["modeller"]:
                self.model_bitti.emit({"etiket": etiket, "yol": yol,
                                       "hata": f"ultralytics yüklenemedi: {e}"})
            return
        veri_adlari = veri_siniflari(cfg["veri"])
        gecici = tempfile.mkdtemp(prefix="boxify_kiyas_")
        try:
            self._isit(YOLO, gecici)
            toplam = len(cfg["modeller"])
            for i, (etiket, yol) in enumerate(cfg["modeller"]):
                if self._iptal:
                    self.log.emit("İptal edildi; kalan modeller ölçülmedi.")
                    break
                self.log.emit(f"[{i + 1}/{toplam}] {etiket} ölçülüyor…")
                self.ilerleme.emit(i, toplam)
                sonuc = {"etiket": etiket, "yol": yol}
                t0 = time.time()
                try:
                    model = YOLO(yol)
                    adlar = {int(k): str(v) for k, v in (model.names or {}).items()}
                    uyari = sinif_uyumu(adlar, veri_adlari)
                    if uyari:
                        sonuc["uyari"] = uyari
                        self.log.emit(f"  ⚠ {uyari}")
                    kw = self._val_ayarlari(gecici, f"m{i}")
                    metrics = model.val(**kw)
                    sonuc.update(metrikleri_cikar(metrics))
                    self.log.emit(f"  mAP50-95={sonuc['map']:.3f}  mAP50={sonuc['map50']:.3f}  "
                                  f"({time.time() - t0:.1f} sn)")
                except Exception as e:
                    sonuc["hata"] = f"{type(e).__name__}: {e}"
                    self.log.emit(f"  ✗ {sonuc['hata']}")
                self.model_bitti.emit(sonuc)
            self.ilerleme.emit(toplam, toplam)
        finally:
            shutil.rmtree(gecici, ignore_errors=True)


# ─────────────────────────────────────────────── pencere

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Doğruluk Kıyası — etiketli veride birden çok model")
        self.setMinimumSize(1100, 700)
        self._out_dir = ""
        self._worker = None
        self._sonuclar = []
        self._cfg = {}
        self._kiyas_id = ""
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
            "data.yaml seç, en az iki model ekle ve Başlat'a bas.")

    def _build_center(self) -> QWidget:
        self.tabs = QTabWidget()

        self.ozet_tablo = QTableWidget(0, len(SUTUNLAR) + 2)
        self.ozet_tablo.setHorizontalHeaderLabels(
            ["Model"] + [b for _a, b, _i in SUTUNLAR] + ["Not"])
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

        # ── veri
        grp = QGroupBox("Etiketli veri")
        g = QVBoxLayout(grp)
        self.veri_edit = QLineEdit()
        self.veri_edit.setPlaceholderText("data.yaml")
        g.addLayout(self._dosya_satiri(self.veri_edit, self._veri_sec))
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
        self.veri_bilgi = QLabel("Sınıflar: —")
        self.veri_bilgi.setWordWrap(True)
        self.veri_bilgi.setStyleSheet("color:#6b7686; font-size:11px;")
        g.addWidget(self.veri_bilgi)
        v.addWidget(grp)

        # ── modeller
        grp = QGroupBox("Modeller")
        g = QVBoxLayout(grp)
        self.model_list = QListWidget()
        self.model_list.setMinimumHeight(140)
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

        # ── ölçüm ayarları
        grp = QGroupBox("Ölçüm ayarları")
        g = QVBoxLayout(grp)
        self.imgsz_spin = QSpinBox()
        self.imgsz_spin.setRange(64, 4096)
        self.imgsz_spin.setSingleStep(32)
        self.imgsz_spin.setValue(640)
        g.addLayout(self._satir("imgsz", self.imgsz_spin))
        self.batch_spin = QSpinBox()
        self.batch_spin.setRange(1, 256)
        self.batch_spin.setValue(16)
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
        self.klasor_btn = QPushButton("Klasörü Aç")
        self.klasor_btn.clicked.connect(self._klasor_ac)
        h.addWidget(self.klasor_btn)
        self.mlflow_btn = QPushButton("MLflow'da Aç")
        self.mlflow_btn.setToolTip(
            "Çıktı klasöründeki MLflow deposuyla yerel bir 'mlflow ui' başlatır\n"
            "ve tarayıcıda açar. Kıyas için turları seçip 'Compare'e bas.")
        self.mlflow_btn.clicked.connect(self._mlflow_ac)
        h.addWidget(self.mlflow_btn)
        sv.addLayout(h)

        self.start_btn = QPushButton("▶  Kıyası Başlat")
        self.start_btn.setMinimumHeight(38)
        self.start_btn.setStyleSheet(
            "background:#2e6da4; color:#f5f8fb; font-weight:bold; font-size:13px;"
            "border:1px solid #275b8c; border-radius:4px; padding:8px 12px;")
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
        b.setFixedWidth(60)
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
        for etiket, slot in (("data.yaml Seç…", self._veri_sec),
                             ("Model Ekle…", self._model_ekle),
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

    def _veri_ayarla(self, yol: str):
        self.veri_edit.setText(yol)
        adlar = veri_siniflari(yol)
        if adlar:
            ozet = ", ".join(adlar[k] for k in sorted(adlar)[:30])
            self.veri_bilgi.setText(f"{len(adlar)} sınıf: {ozet}")
        else:
            self.veri_bilgi.setText("data.yaml'da sınıf listesi (names) bulunamadı")
        if not self._out_dir:
            self._out_dir = os.path.join(os.path.dirname(yol), "dogruluk_kiyasi")
            self.out_edit.setText(self._out_dir)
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
                self.model_list.addItem(it)
                mevcut.add(y)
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
            self._out_dir = d
            self.out_edit.setText(d)
            self._tazele()

    def _tazele(self):
        calisiyor = self._worker is not None
        n = self.model_list.count()
        self.start_btn.setEnabled(
            not calisiyor and n >= 1 and bool(self.veri_edit.text()) and bool(self._out_dir))
        self.kaldir_btn.setEnabled(not calisiyor and n > 0)
        self.cancel_btn.setEnabled(calisiyor)
        db = izleme_adresi(self._out_dir)[len("sqlite:///"):] if self._out_dir else ""
        self.mlflow_btn.setEnabled(mlflow_var() and bool(db) and os.path.exists(db))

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
        self._cfg = {
            "veri": self.veri_edit.text(),
            "bolum": self.bolum_combo.currentData(),
            "imgsz": self.imgsz_spin.value(),
            "batch": self.batch_spin.value(),
            "conf": self.conf_spin.value(),
            "iou": self.iou_spin.value(),
            "cihaz": self.cihaz_combo.currentData(),
            "cihaz_metin": self.cihaz_combo.currentText(),
            "half": self.half_chk.isChecked(),
            "modeller": list(zip(etiketler_uret(yollar), yollar)),
        }
        self._sonuclar = []
        self._kiyas_id = time.strftime("%Y%m%d_%H%M%S")
        self.ozet_tablo.setRowCount(0)
        self.sinif_tablo.clear()
        self.sinif_tablo.setRowCount(0)
        self.sinif_tablo.setColumnCount(0)
        self.rapor_kutu.clear()
        self.progress.setValue(0)
        self.tabs.setCurrentIndex(0)

        self._worker = KiyasWorker(self._cfg)
        self._worker.model_bitti.connect(self._model_bitti)
        self._worker.ilerleme.connect(self._ilerleme)
        self._worker.log.connect(self._log)
        self._worker.finished.connect(self._bitti)
        self._worker.start()
        self._tazele()
        self.status.showMessage("Ölçülüyor…")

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
        self._mlflowa_yaz(sonuc)

    def _bitti(self):
        self._worker = None
        self._sinif_doldur()
        if self._sonuclar:
            metin = rapor_metni(self._sonuclar, self._cfg)
            self.rapor_kutu.setPlainText(metin)
            try:
                taban = os.path.join(self._out_dir, f"kiyas_{self._kiyas_id}")
                csv_yaz(self._sonuclar, taban + ".csv")
                with open(taban + ".txt", "w", encoding="utf-8") as f:
                    f.write(metin + "\n")
                self._log(f"Rapor yazıldı → {taban}.csv / .txt")
            except OSError as e:
                self._log(f"Rapor yazılamadı: {e}")
        self._tazele()
        self.status.showMessage("Bitti.")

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
            for c, (anahtar, _b, _i) in enumerate(SUTUNLAR, 1):
                if s.get("hata"):
                    t.setItem(r, c, self._hucre("—"))
                    continue
                deger = s[anahtar]
                metin = f"{deger:.1f}" if anahtar.endswith("_ms") else f"{deger:.3f}"
                t.setItem(r, c, self._hucre(metin, deger, en.get(anahtar) == s["etiket"]))
            notu = ("✗ " + s["hata"]) if s.get("hata") else (
                ("⚠ " + s["uyari"]) if s.get("uyari") else "")
            t.setItem(r, len(SUTUNLAR) + 1, self._hucre(notu))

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

    # ── MLflow
    def _mlflowa_yaz(self, s: dict):
        if not (self.mlflow_chk.isChecked() and self.mlflow_chk.isEnabled()):
            return
        if s.get("hata"):
            return
        metrikler = {
            "map50": s["map50"], "map50_95": s["map"],
            "kesinlik": s["kesinlik"], "duyarlilik": s["duyarlilik"], "f1": s["f1"],
            "onisleme_ms": s["onisleme_ms"], "cikarim_ms": s["cikarim_ms"],
            "sonislem_ms": s["sonislem_ms"],
        }
        for ad, d in s.get("sinif", {}).items():
            metrikler[f"sinif/{ad}/map50_95"] = d["map"]
            metrikler[f"sinif/{ad}/map50"] = d["map50"]
        c = self._cfg
        notu = mlflow_kaydet(
            self._out_dir, DENEY, f"{self._kiyas_id}_{s['etiket']}",
            parametreler={"model": s["etiket"], "model_yolu": s["yol"],
                          "veri": c["veri"], "bolum": c["bolum"], "imgsz": c["imgsz"],
                          "batch": c["batch"], "conf": c["conf"], "iou": c["iou"],
                          "cihaz": c["cihaz_metin"], "half": c["half"]},
            metrikler=metrikler,
            etiketler={"arac": "dogruluk_kiyasi", "kiyas_id": self._kiyas_id,
                       **({"uyari": s["uyari"]} if s.get("uyari") else {})})
        if notu:
            self._log(notu)

    def _mlflow_ac(self):
        if not self._out_dir:
            return
        if self._mlflow_ui is not None and self._mlflow_ui[0].poll() is None:
            QDesktopServices.openUrl(QUrl(f"http://127.0.0.1:{self._mlflow_ui[1]}"))
            return
        port = bos_port()
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "mlflow", "ui",
                 "--backend-store-uri", izleme_adresi(self._out_dir),
                 "--host", "127.0.0.1", "--port", str(port)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True)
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
        if self._out_dir and os.path.isdir(self._out_dir):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._out_dir))

    def closeEvent(self, ev):
        if self._worker:
            self._worker.iptal()
            self._worker.wait(5000)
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
