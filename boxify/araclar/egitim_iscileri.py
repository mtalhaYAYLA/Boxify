# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Eğitim aracının arka plan işçileri: ön denetim, sınıflandırma bölme, eğitim.

Pencere (`egitim.py`) yalnızca seçim ve gösterimle ilgilenir; süren iş burada.
"""

import os
import shutil
import time
import traceback

from PyQt5.QtCore import QThread, pyqtSignal

from ..adaptorler import gorsel, yolo_ac
from ..adaptorler.cikarim import bellek_bosalt
from ..adaptorler.mlflow_kayit import depo_yolu, egitim_kaydini_ayarla, kayit_ipucu
from ..cekirdek import on_denetim, veri_yaml
from ..cekirdek.bolme import bolumlere_dagit, group_duplicates, grup_anahtarlari
from ..cekirdek.dosya import AdUretici, govde, gorselleri_listele
from ..cekirdek.egitim_plani import (CESITLENDIRME, addan_gorev, hata_acikla,
                                     skor_sutunlari)


class DenetimIscisi(QThread):
    """Eğitimden önce: veri eğitime uygun mu, train ile val aynı sahneyi mi
    paylaşıyor?

    Aynı karenin (ya da neredeyse aynısının) hem train'e hem val'e düşmesi
    doğrulama skorunu şişirir. Bir yakın-kopya grubu iki tarafta birden
    görünüyorsa sızıntı vardır.
    """

    progress = pyqtSignal(int, int)
    done = pyqtSignal(dict)

    def __init__(self, veri: str, model: str, sizinti: bool = True,
                 esik: int = 5, en_fazla: int = 4000):
        super().__init__()
        self.veri, self.model, self.sizinti = veri, model, sizinti
        self.esik, self.en_fazla = esik, en_fazla
        self._iptal = False

    def iptal(self):
        self._iptal = True

    def run(self):
        try:
            sonuc = self._calistir()
        except Exception as e:
            sonuc = {"hatalar": [f"Veri denetlenemedi: {type(e).__name__}: {e}"],
                     "uyarilar": [], "gorev": "detect"}
        self.done.emit({"iptal": True} if self._iptal else sonuc)

    def _gorev(self) -> str:
        # Kendi modelinin adı görevi söylemez ("best.pt"); dosyaya bakılır
        if os.path.isfile(self.model):
            try:
                return getattr(yolo_ac(self.model), "task", None) or "detect"
            except Exception as e:
                raise RuntimeError(f"model açılamadı ({e})") from e
        return addan_gorev(self.model)

    def _calistir(self) -> dict:
        gorev = self._gorev()
        s = on_denetim.denetle(self.veri, gorev, lambda: self._iptal,
                               self.progress.emit)
        s.update(gorev=gorev, sizan=None, ornekler=[])
        if self.sizinti and not s["hatalar"] and not self._iptal:
            self._sizinti_ara(s)
        return s

    def _bolum(self, ad: str) -> list:
        if os.path.isdir(self.veri):
            return [g for gg in on_denetim.siniflandirma_bolumu(self.veri, ad).values()
                    for g in gg]
        return veri_yaml.bolum_gorselleri(self.veri, ad)

    def _ornekle(self, liste: list) -> list:
        """Çok büyük sette her kareyi okumak pahalı; eşit aralıkla örnekle."""
        if len(liste) <= self.en_fazla:
            return liste
        adim = len(liste) / self.en_fazla
        return [liste[int(i * adim)] for i in range(self.en_fazla)]

    def _sizinti_ara(self, s: dict):
        train, val = self._ornekle(self._bolum("train")), self._ornekle(self._bolum("val"))
        tumu, sinir, izler = train + val, len(train), []
        for i, yol in enumerate(tumu):
            if self._iptal:
                return
            izler.append(gorsel.parmak_izi(yol))
            if i % 25 == 0:
                self.progress.emit(i, len(tumu))
        s["sizan"], s["orneklenen"] = 0, len(tumu)
        for grup in group_duplicates(izler, self.esik):
            t = next((i for i in grup if i < sinir), None)
            v = next((i for i in grup if i >= sinir), None)
            if t is not None and v is not None:
                s["sizan"] += 1
                if len(s["ornekler"]) < 5:
                    s["ornekler"].append((os.path.basename(tumu[t]),
                                          os.path.basename(tumu[v])))


class SinifBolIscisi(QThread):
    """Sınıf klasörlerini (kedi/, kopek/) sızıntısız train/val diye kopyala.

    ultralytics bölünmemiş klasörü rastgele böler; ardışık video karelerinde
    bu, aynı anı iki tarafa birden koyar. Kaynak klasöre dokunulmaz.
    """

    progress = pyqtSignal(int, int)
    done = pyqtSignal(str, str)          # yeni klasör, hata

    def __init__(self, kaynak: str, hedef: str, val_orani: float = 0.2):
        super().__init__()
        self.kaynak, self.hedef, self.val_orani = kaynak, hedef, val_orani
        self._iptal = False

    def iptal(self):
        self._iptal = True

    def run(self):
        try:
            tamam = self._bol()
        except Exception as e:
            tamam = False
            hata = f"Klasör bölünemedi: {e}"
        else:
            hata = "" if tamam else "İptal edildi."
        if not tamam:                    # yarım bölme eğitime girmesin
            shutil.rmtree(self.hedef, ignore_errors=True)
        self.done.emit(self.hedef if tamam else "", hata)

    def _bol(self) -> bool:
        siniflar = {}
        for ad in sorted(os.listdir(self.kaynak)):
            yollar = gorselleri_listele(os.path.join(self.kaynak, ad))
            if yollar and not ad.startswith("."):
                siniflar[ad] = yollar
        toplam, yapilan = sum(map(len, siniflar.values())), 0
        os.makedirs(self.hedef)          # varsa hata: eskisinin üstüne yazma
        for ad, yollar in siniflar.items():
            izler = [gorsel.parmak_izi(y) for y in yollar]
            kova = bolumlere_dagit(grup_anahtarlari(izler),
                                   (1 - self.val_orani, self.val_orani, 0))
            adlar = AdUretici()
            for bolum in ("train", "val"):
                klasor = os.path.join(self.hedef, bolum, ad)
                os.makedirs(klasor, exist_ok=True)
                for i in kova[bolum]:
                    if self._iptal:
                        return False
                    y = yollar[i]
                    shutil.copy2(y, os.path.join(
                        klasor, adlar.al(govde(y)) + os.path.splitext(y)[1]))
                    yapilan += 1
                    self.progress.emit(yapilan, toplam)
        return True


class EgitimIscisi(QThread):
    """ultralytics eğitimini arka planda koşturur, epoch başına metrik yollar."""

    log = pyqtSignal(str)
    epoch = pyqtSignal(dict)          # {"epoch", "epochs", "loss", "map50", "map"}
    failed = pyqtSignal(str)
    done = pyqtSignal(dict)           # {"best", "last", "dizin", "sure", "epoch"}

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self._iptal = False
        self._trainer = None
        self._son_epoch = 0

    def iptal(self):
        """Bir sonraki epoch sınırında dur; ultralytics kendi durma bayrağını
        `trainer.stop` ile okuyor, yani süreci öldürmeye gerek yok — o ana
        kadarki en iyi ağırlık diske yazılmış olarak kalır."""
        self._iptal = True
        if self._trainer is not None:
            self._trainer.stop = True

    def _mlflow_kur(self, cfg: dict):
        acik = bool(cfg.get("mlflow"))
        egitim_kaydini_ayarla(acik, cfg["proje"], cfg["ad"])
        if acik:
            self.log.emit(f"MLflow kaydı açık → {depo_yolu(cfg['proje'])}")
            self.log.emit("İncelemek için:  " + kayit_ipucu(cfg["proje"]))

    def run(self):
        cfg = self.cfg
        t0 = time.time()
        self._mlflow_kur(cfg)

        try:
            model = yolo_ac(cfg["baslangic"])
        except Exception as e:
            self.failed.emit(f"Model açılamadı ({cfg['baslangic']}):\n{e}")
            return

        def kaydet_trainer(trainer):
            self._trainer = trainer
            if self._iptal:
                trainer.stop = True

        def epoch_sonu(trainer):
            self._trainer = trainer
            if self._iptal:
                trainer.stop = True
                return
            m = dict(getattr(trainer, "metrics", {}) or {})
            kayip = None
            try:
                tl = trainer.label_loss_items(trainer.tloss)
                kayip = float(sum(v for v in tl.values() if v is not None))
            except Exception:
                kayip = None

            ana, ikinci = skor_sutunlari(m)

            def al(anahtar):
                return None if m.get(anahtar) is None else float(m[anahtar])

            # Eğitim bitince ultralytics best.pt'yi bir kez daha doğruluyor ve bu
            # da aynı geri çağrımı tetikliyor. O turda trainer.epoch son epoch'ta
            # kalır, yani numara toplam epoch'u bir aşar: yeni bir epoch değil,
            # aynı sonucun tekrarı. Eğriye ikinci kez nokta koymamak için elenir.
            no = int(getattr(trainer, "epoch", 0)) + 1
            toplam = int(getattr(trainer, "epochs", cfg["epochs"]))
            if no > toplam or no <= self._son_epoch:
                return
            self._son_epoch = no

            self.epoch.emit({
                "epoch": no,
                "epochs": toplam,
                "loss": kayip,
                "map50": al(ikinci),
                "map": al(ana),
                "fitness": float(getattr(trainer, "fitness", 0.0) or 0.0),
            })

        model.add_callback("on_train_start", kaydet_trainer)
        model.add_callback("on_fit_epoch_end", epoch_sonu)

        veri = cfg["data"]
        if os.path.isfile(veri):
            try:
                veri = veri_yaml.egitime_hazirla(
                    veri, os.path.join(cfg["proje"], cfg["ad"] + "_data.yaml"))
            except OSError as e:
                self.failed.emit(f"data.yaml hazırlanamadı: {e}")
                return
            if veri != cfg["data"]:
                self.log.emit("Veri seti taşınmış; yollar şimdiki yerine göre "
                              f"düzeltildi → {veri}")

        kw = dict(
            data=veri,
            epochs=cfg["epochs"],
            batch=cfg["batch"],
            imgsz=cfg["imgsz"],
            patience=cfg["patience"],
            project=cfg["proje"],
            name=cfg["ad"],
            exist_ok=True,
            workers=cfg["workers"],
            seed=cfg["seed"],
            optimizer=cfg["optimizer"],
            lr0=cfg["lr0"],
            val=True,
            plots=cfg["plots"],
            verbose=True,
        )
        kw.update(CESITLENDIRME[cfg.get("cesitlendirme") or "standart"][1])
        if cfg["device"] is not None:
            kw["device"] = cfg["device"]
        if cfg["freeze"]:
            kw["freeze"] = cfg["freeze"]
        if cfg["resume"]:
            kw["resume"] = True
        if cfg["save_period"] > 0:
            kw["save_period"] = cfg["save_period"]

        ayar = ", ".join(f"{k}={v}" for k, v in sorted(kw.items())
                         if k not in ("data", "project"))
        self.log.emit(f"Başlangıç ağırlığı: {cfg['baslangic']}")
        self.log.emit(f"Veri: {cfg['data']}")
        self.log.emit(f"Ayarlar: {ayar}")

        try:
            model.train(**kw)
        except Exception as e:
            if self._iptal:
                self.log.emit("Eğitim iptal edildi.")
            else:
                ayrinti = f"{type(e).__name__}: {e}"
                self.log.emit(traceback.format_exc())
                sade = hata_acikla(ayrinti)
                self.failed.emit(f"{sade}\n\n{ayrinti}" if sade else ayrinti)
                self._trainer = model = None
                bellek_bosalt()
                return

        tr = self._trainer
        dizin = str(getattr(tr, "save_dir", "") or
                    os.path.join(cfg["proje"], cfg["ad"]))
        best = os.path.join(dizin, "weights", "best.pt")
        last = os.path.join(dizin, "weights", "last.pt")
        siniflar = self._sinif_sonuclari(getattr(tr, "validator", None))
        epoch = int(getattr(tr, "epoch", 0)) + 1 if tr is not None else 0
        # Eğitilen modelin tuttuğu ekran kartı belleği sıradaki araca kalsın
        self._trainer = tr = model = None
        bellek_bosalt()
        test = {} if self._iptal or not os.path.exists(best) else \
            self._test_olc(best, veri, dizin)
        self.done.emit({
            "siniflar": siniflar,
            "test": test,
            "best": best if os.path.exists(best) else "",
            "last": last if os.path.exists(last) else "",
            "dizin": dizin,
            "sure": time.time() - t0,
            "epoch": epoch,
            "iptal": self._iptal,
        })

    @staticmethod
    def _sinif_sonuclari(olcen) -> list:
        """best.pt'nin sınıf bazında sonucu → [{"Class":…, "mAP50-95":…}, …]"""
        try:
            return list(olcen.metrics.summary())
        except Exception:
            return []

    def _test_olc(self, best: str, veri: str, dizin: str) -> dict:
        """Test bölümü varsa ölç. En iyi epoch val'e bakılarak seçildiği için
        val skoru hafif iyimserdir; dürüst sayı test'tir."""
        test_var = (os.path.isdir(os.path.join(veri, "test")) if os.path.isdir(veri)
                    else bool(veri_yaml.bolum_gorselleri(veri, "test")))
        if not test_var:
            return {}
        self.log.emit("Test bölümü ölçülüyor…")
        try:
            ek = {} if self.cfg["device"] is None else {"device": self.cfg["device"]}
            m = yolo_ac(best).val(data=veri, split="test", imgsz=self.cfg["imgsz"],
                                  batch=self.cfg["batch"], workers=self.cfg["workers"],
                                  project=dizin, name="test", exist_ok=True,
                                  plots=self.cfg["plots"], verbose=False, **ek)
            sonuc = dict(m.results_dict)
            ana, ikinci = skor_sutunlari(sonuc)
            return {"map": float(sonuc[ana]), "map50": float(sonuc[ikinci])}
        except Exception as e:
            self.log.emit(f"Test bölümü ölçülemedi: {e}")
            return {}
        finally:
            bellek_bosalt()
