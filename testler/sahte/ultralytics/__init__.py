# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Testler icin sahte ultralytics: gercek YOLO API'sinin kullanilan kismi."""
import os
import numpy as np

__version__ = "0.0-fake"


class _Tensor:
    def __init__(self, arr): self._a = np.asarray(arr)
    def cpu(self): return self
    def numpy(self): return self._a
    def tolist(self): return self._a.tolist()
    def argsort(self): return self._a.argsort()
    def __len__(self): return len(self._a)
    def __getitem__(self, i): return self._a[i]


class _Boxes:
    def __init__(self, cls, conf, xyxy):
        self.cls = _Tensor(cls); self.conf = _Tensor(conf); self.xyxy = _Tensor(xyxy)
    def __len__(self): return len(self.cls)


class _Results:
    def __init__(self, frame, boxes, names):
        self._frame = frame; self.boxes = boxes; self.names = names
        self.orig_shape = frame.shape[:2]
    def plot(self, labels=True, conf=True, **kw):
        out = self._frame.copy()
        out[0:4, 0:4] = (0, 255, 0)   # ciziim yapildigini belli eden iz
        return out


class YOLO:
    """Model dosyasinin adina gore farkli sinif kumesi ve tespit sayisi uretir."""

    def __init__(self, path):
        self.path = path
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        taban = os.path.basename(path)
        if "iki" in taban:
            self.names = {0: "kamyon", 1: "tir"}
        elif "ters" in taban:
            self.names = {0: "tir", 1: "kamyon", 2: "dorse"}
        elif "bos" in taban:
            self.names = {}
        else:
            self.names = {0: "kamyon", 1: "tir", 2: "dorse"}
        self._sayac = 0
        iyi = "iki" in taban
        # Eğitim kaydı: ultralytics her .pt'ye son doğrulama sonucunu ve epoch
        # eğrilerini yazar. "kayitsiz" adlı model hazır ağırlık gibi kayıtsızdır.
        self.ckpt = {
            "date": "2026-12-15T04:52:35",
            "train_args": {"imgsz": 1280 if iyi else 640, "model": "yolo26n.pt",
                           "data": f"/sunucu/Egitim/{'veri_b' if iyi else 'veri_a'}/data.yaml",
                           "epochs": 3},
        }
        if "kayitsiz" not in taban:
            self.ckpt["train_metrics"] = {
                "metrics/precision(B)": 0.95 if iyi else 0.90,
                "metrics/recall(B)": 0.93 if iyi else 0.88,
                "metrics/mAP50(B)": 0.97 if iyi else 0.92,
                "metrics/mAP50-95(B)": 0.85 if iyi else 0.80}
            self.ckpt["train_results"] = {
                "epoch": [1, 2, 3],
                "metrics/mAP50-95(B)": [0.5, 0.7, 0.85 if iyi else 0.80],
                "metrics/mAP50(B)": [0.6, 0.8, 0.97 if iyi else 0.92],
                "train/box_loss": [1.5, 1.1, 0.9]}
        self.model = _Ag(2_400_000 if not iyi else 3_000_000)

    def predict(self, source=None, conf=0.25, iou=0.45, imgsz=640, device=None,
                max_det=300, classes=None, half=False, agnostic_nms=False,
                verbose=False, **kw):
        frame = source
        h, w = frame.shape[:2]
        self._sayac += 1
        mevcut = sorted(self.names) or [0]
        izin = [c for c in mevcut if classes is None or c in classes]
        n = 0 if not izin else (self._sayac % 3) + 1
        cls, cfs, xyxy = [], [], []
        for k in range(n):
            c = izin[k % len(izin)]
            skor = 0.4 + 0.1 * (k % 5)
            if skor < conf:
                continue
            cls.append(c); cfs.append(skor)
            xyxy.append([10 + k * 5, 10, 10 + k * 5 + w // 4, 10 + h // 4])
        return [_Results(frame, _Boxes(np.array(cls, dtype=float),
                                       np.array(cfs, dtype=float),
                                       np.array(xyxy, dtype=float).reshape(-1, 4)),
                         self.names)]

    def add_callback(self, ad, f):
        self.__dict__.setdefault("_geri", {}).setdefault(ad, []).append(f)

    def train(self, data=None, epochs=1, project=None, name=None, **kw):
        """Eğitim: best.pt ve results.csv yazar, geri çağrımları çalıştırır."""
        EGITIM_CAGRILARI.append(dict(data=data, epochs=epochs, name=name, **kw))
        t = self.trainer = _Egitici(os.path.join(project, name), epochs, self.names)
        for f in self._geri.get("on_train_start", []):
            f(t)
        satirlar = ["epoch,metrics/mAP50(B),metrics/mAP50-95(B)"]
        for t.epoch in range(epochs):
            satirlar.append(f"{t.epoch + 1},0.6,{0.3 + 0.1 * t.epoch:.2f}")
            t.metrics = {"metrics/mAP50(B)": 0.6, "metrics/mAP50-95(B)": 0.3 + 0.1 * t.epoch}
            for f in self._geri.get("on_fit_epoch_end", []):
                f(t)
        with open(os.path.join(t.save_dir, "results.csv"), "w") as f:
            f.write("\n".join(satirlar))
        for ad in ("best.pt", "last.pt"):
            open(os.path.join(t.save_dir, "weights", ad), "w").close()

    def val(self, data=None, split="val", project=None, name=None, **kw):
        """Doğrulama: dosya adına göre sabit, birbirinden farklı skorlar.

        "iki" adlı model genelde daha iyi ama "tir" sınıfında geride; "bozuk"
        adlı model hata fırlatır. Gerçek val gibi project/name klasörü açar.
        """
        if "bozuk" in os.path.basename(self.path):
            raise RuntimeError("bozuk model")
        kayit = os.path.join(project or ".", name or "val")
        os.makedirs(kayit, exist_ok=True)
        if kw.get("plots"):
            with open(os.path.join(kayit, "confusion_matrix_normalized.png"), "wb") as f:
                f.write(_PNG)
        self.son_val = dict(data=data, split=split, **kw)
        VAL_CAGRILARI.append(dict(model=os.path.basename(self.path), data=data, name=name, **kw))
        iyi = "iki" in os.path.basename(self.path)
        m = _DetMetrics(self.names, iyi)
        m.save_dir = kayit
        return m


class _Egitici:
    def __init__(self, dizin, epochs, names):
        os.makedirs(os.path.join(dizin, "weights"), exist_ok=True)
        self.save_dir, self.epochs, self.epoch, self.metrics = dizin, epochs, 0, {}
        self.stop, self.fitness, self.tloss = False, 0.5, 1.0
        self.validator = type("V", (), {"metrics": _DetMetrics(names, True)})()

    def label_loss_items(self, _t):
        return {"train/box_loss": 1.0}


VAL_CAGRILARI = []
EGITIM_CAGRILARI = []
# 1×1 şeffaf PNG — grafik dosyası yerine
_PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                     "1f15c4890000000d49444154789c6300010000000500010d0a2db40000"
                     "000049454e44ae426082")


class _Parametre:
    def __init__(self, n): self._n = n
    def numel(self): return self._n


class _Ag:
    def __init__(self, n): self._n = n
    def parameters(self): return [_Parametre(self._n)]


class _Metric:
    def __init__(self, siniflar, iyi):
        # sınıf başına (p, r, ap50, ap)
        self._satirlar = []
        for c in siniflar:
            taban = 0.8 if iyi else 0.5
            if c == 1:               # "tir": zayıf modelde daha iyi
                taban = 0.4 if iyi else 0.7
            self._satirlar.append((taban + 0.1, taban, taban + 0.2, taban))
        self.ap_class_index = np.array(siniflar, dtype=int)
        arr = np.array(self._satirlar) if self._satirlar else np.zeros((1, 4))
        self.mp, self.mr, self.map50, self.map = (float(x) for x in arr.mean(0))

    def class_result(self, i):
        return self._satirlar[i]


class _DetMetrics:
    def __init__(self, names, iyi):
        self.names = dict(names)
        self.box = _Metric(sorted(names), iyi)
        self.speed = {"preprocess": 0.5, "inference": 8.0 if iyi else 4.0,
                      "loss": 0.0, "postprocess": 1.0}
        self.results_dict = {"metrics/mAP50(B)": self.box.map50,
                             "metrics/mAP50-95(B)": self.box.map}
        self.nt_per_class = np.array([10 * (i + 1) for i in range(len(names))])

    def summary(self):
        return [{"Class": self.names[c], "Instances": 10, "Box-P": p, "Box-R": rr,
                 "mAP50": a, "mAP50-95": b}
                for c, (p, rr, a, b) in zip(sorted(self.names), self.box._satirlar)]


class _AcikSozluk(YOLO):
    """Metinle tespit eden modellerin sahtesi (YOLO-World / YOLOE).

    Gercek karsiliklari agirligi adindan indirebildigi icin, dosyanin diskte
    olmasi sart degil — sahte de ayni davraniyor.
    """

    def __init__(self, path):
        self.path = path
        self.names = {}
        self.verilen_siniflar = None
        self._sayac = 0

    def set_classes(self, classes, embeddings=None):
        self.verilen_siniflar = list(classes)
        self.names = {i: ad for i, ad in enumerate(classes)}
        self.verilen_gomme = embeddings


class YOLOWorld(_AcikSozluk):
    pass


class YOLOE(_AcikSozluk):
    def get_text_pe(self, classes):
        return [[0.0] * 4 for _ in classes]
