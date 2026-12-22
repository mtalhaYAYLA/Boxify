# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Labelapp'in açtığı klasör: görseller, sınıflar, eğitim için dışa aktarma."""

import os
import json
import re
import shutil
import yaml
from typing import List, Optional
from .annotation import ImageAnnotation
from ....adaptorler import gorsel
from ....cekirdek import etiket, veri_yaml
from ....cekirdek.bolme import bolumlere_dagit, grup_anahtarlari
from ....cekirdek.dosya import (AdUretici, bos_klasor, gorsel_mi, govde,
                                on_ekli_govde)

# (kırmızı, yeşil, mavi) — ekran rengi nesnesi arayüzün işi
DEFAULT_COLORS = [
    (255, 80, 80), (80, 200, 80), (80, 120, 255), (255, 165, 0),
    (180, 80, 255), (0, 200, 200), (255, 60, 180), (0, 180, 100),
    (255, 220, 0), (100, 180, 255),
]


class LabelClass:
    def __init__(self, name: str, color: tuple):
        self.name = name
        self.color = tuple(color)


class Dataset:
    def __init__(self):
        self.folder: Optional[str] = None
        self.images: List[ImageAnnotation] = []
        self.label_classes: List[LabelClass] = []
        self.current_index: int = 0

    def load_folder(self, folder: str):
        self.folder = os.path.normpath(folder)
        self.images = []
        self.label_classes = []       # önceki klasörün sınıfları buraya taşınmasın
        skip_dirs = {'labels', '__pycache__', '.git'}
        for root, dirs, files in os.walk(self.folder):
            # Alt klasör listesini filtrele (labels ve gizli klasörler atlanır)
            dirs[:] = sorted(d for d in dirs if d not in skip_dirs and not d.startswith('.'))
            for fname in sorted(files):
                if gorsel_mi(fname):
                    img_path = os.path.join(root, fname)
                    self.images.append(
                        ImageAnnotation(image_path=img_path, root_folder=self.folder)
                    )
        self.current_index = 0

    @property
    def current_image(self) -> Optional[ImageAnnotation]:
        if 0 <= self.current_index < len(self.images):
            return self.images[self.current_index]
        return None

    def add_class(self, name: str, color: tuple):
        self.label_classes.append(LabelClass(name, color))

    def class_usage(self, index: int) -> int:
        """Bu sınıfla etiketlenmiş kutu sayısı (bütün dosyalarda)."""
        return sum(s.sinif == index for img in self.images
                   for s in etiket.oku(img._find_label_file()) if not s.hata)

    def remove_class(self, index: int) -> int:
        """Sınıfı ve kutularını sil, sonraki sınıfların numarasını bir azalt.

        Etiket dosyasında ad değil sıra numarası yazar. Yalnızca listeden
        silmek, sonraki bütün sınıfların kutularını bir komşu sınıfa geçirirdi.
        → değişen dosya sayısı. Kaydedilmemiş değişiklik kalmamış olmalı.
        """
        if not 0 <= index < len(self.label_classes):
            return 0
        yazilan = []
        try:
            for img in self.images:
                yol = img._find_label_file()
                satirlar = etiket.oku(yol)
                if any(not s.hata and s.sinif >= index for s in satirlar):
                    etiket.yaz(yol, [
                        s.ham if s.hata or s.sinif < index
                        else etiket.sinif_degistir(s, s.sinif - 1)
                        for s in satirlar if s.hata or s.sinif != index])
                    yazilan.append((yol, satirlar))
        except OSError:
            # Yarısı eski yarısı yeni numaralı bir set, hiç silmemekten kötü
            for yol, satirlar in yazilan:
                etiket.yaz(yol, [s.ham for s in satirlar])
            raise
        for img in self.images:
            if img.bboxes:
                img.load()
        self.label_classes.pop(index)
        return len(yazilan)

    def rename_class(self, index: int, new_name: str):
        if 0 <= index < len(self.label_classes):
            self.label_classes[index].name = new_name

    def recolor_class(self, index: int, color):
        if 0 <= index < len(self.label_classes):
            self.label_classes[index].color = tuple(color)

    def _classes_path(self) -> str:
        # Sınıf bilgisi labels/ klasörünün içine kaydedilir
        return os.path.join(self.folder, 'labels', 'labelapp_classes.json')

    def save_classes(self):
        if not self.folder:
            return
        path = self._classes_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = [
            {'name': lc.name, 'color': list(lc.color)}
            for lc in self.label_classes
        ]
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load_classes(self):
        if not self.folder:
            return
        candidates = [
            self._classes_path(),
            os.path.join(self.folder, 'labelapp_classes.json'),
        ]
        path = next((c for c in candidates if os.path.exists(c)), None)
        if path is None:
            return
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        self.label_classes = []
        for item in data:
            self.label_classes.append(LabelClass(item['name'], item['color'][:3]))

    def _siniflari_kur(self, adlar: dict) -> bool:
        """{id: ad} → sınıf listesi. Arada boş kalan numara `class_N` olur."""
        for i in range(max(adlar, default=-1) + 1):
            self.label_classes.append(LabelClass(
                adlar.get(i, f"class_{i}"), DEFAULT_COLORS[i % len(DEFAULT_COLORS)]))
        return bool(adlar)

    def auto_detect_classes(self) -> bool:
        """
        Klasörde data.yaml, classes.txt vb. varsa sınıfları otomatik yükle.
        Zaten sınıf varsa dokunma. Bulunduysa True döner.
        """
        if self.label_classes or not self.folder:
            return bool(self.label_classes)

        # Klasör + üstündeki üç seviye. İndirilen veri setlerinde görseller
        # <kök>/images/<bölüm>/ altındadır, sınıf dosyası ise kökte durur —
        # yalnızca bir üste bakmak onu ıskalıyordu.
        if self._siniflari_kur(veri_yaml.siniflari_bul(self.folder, ust_seviye=3)):
            return True

        # Sınıf dosyası hiç yok: etiketlerdeki en büyük id'den türet. Bu yöntem
        # zaten vardı ama hiçbir yerden çağrılmıyordu; coco128 gibi yalnızca
        # görsel + etiket getiren setlerde sınıf paneli boş kalıyor, 1-9
        # kısayolları çalışmıyor ve kutular renksiz görünüyordu.
        return self.auto_detect_classes_from_labels()

    def auto_detect_classes_from_labels(self) -> bool:
        """
        data.yaml / classes.txt bulunamazsa label dosyalarını tarayarak
        kaç sınıf olduğunu tespit et ve generic isimler ata.
        """
        if self.label_classes:
            return True
        siniflar = {s.sinif for img in self.images
                    for s in etiket.oku(img._find_label_file()) if not s.hata}
        return self._siniflari_kur({c: f"class_{c}" for c in siniflar})

    def find_existing_yaml(self) -> Optional[str]:
        """Klasörde (veya alt klasörlerde) kullanılabilir data.yaml varsa döner."""
        if not self.folder:
            return None
        for root, dirs, files in os.walk(self.folder):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for fname in ('data.yaml', 'data.yml'):
                p = os.path.join(root, fname)
                if os.path.exists(p):
                    return p
        return None

    def build_fixed_yaml(self, src_yaml: str, out_path: str):
        """
        src_yaml'daki göreli / kırık yolları mutlak yola çevirerek out_path'e yazar.
        Roboflow veri setlerinde ../train/images gibi kırık relative path'ler olabilir;
        bunları yaml'ın bulunduğu klasörden de dener, yoksa train yolunu fallback kullanır.
        """
        yaml_dir = os.path.dirname(os.path.abspath(src_yaml))

        with open(src_yaml, encoding='utf-8') as f:
            data = yaml.safe_load(f)

        def resolve(rel_path: str) -> Optional[str]:
            if not rel_path:
                return None
            if os.path.isabs(rel_path) and os.path.exists(rel_path):
                return rel_path
            candidates = [
                # 1. Standart: yaml_dir + rel_path
                os.path.normpath(os.path.join(yaml_dir, rel_path)),
                # 2. Roboflow: "../train/images" → yaml_dir + "train/images" (.. atla)
                os.path.normpath(os.path.join(yaml_dir, re.sub(r'^(\.\./)+', '', rel_path))),
            ]
            return next((c for c in candidates if os.path.exists(c)), None)

        resolved = {}
        for key in ('train', 'val', 'test'):
            r = resolve(str(data.get(key, '') or ''))
            if r:
                resolved[key] = r

        # val yoksa train'i kullan (YOLO val zorunlu)
        if 'train' in resolved:
            resolved.setdefault('val', resolved['train'])
            resolved.setdefault('test', resolved['train'])

        data.update(resolved)
        data['path'] = yaml_dir  # YOLO'nun base path'i

        if self.label_classes:
            data['nc'] = len(self.label_classes)
            data['names'] = [lc.name for lc in self.label_classes]

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, 'w', encoding='utf-8') as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
        return out_path

    def export(self, out_dir: str, train_r: float, val_r: float, test_r: float,
               grupla: bool = True, hash_esik: int = 5, ilerleme=None) -> str:
        """Etiketli görselleri train/val/test olarak dışa aktarır.

        `grupla` açıkken bölme, yakın-kopya karelerini gruplayarak yapılır:
        aynı sahnenin tekrar eden kareleri hep aynı bölüme düşer. Bu kareler
        video karelerinden geldiği için komşu kareler birbirinin neredeyse
        aynısıdır; rastgele bölünürse aynı an hem train'e hem val'e girer ve
        val ölçümü gerçekte olduğundan iyi çıkar. Dağıtım Veri Denetçi ile
        aynı koddan gelir (boxify/cekirdek/bolme.py).

        `out_dir`de daha önce aktarılmış bir set varsa üstüne yazılmaz, içinde
        yeni bir klasör açılır (bkz. dosya.bos_klasor).
        """
        out_dir = bos_klasor(out_dir)
        for split in ('train', 'val', 'test'):
            os.makedirs(os.path.join(out_dir, 'images', split), exist_ok=True)

        # Boyutları bilinmeyen resimleri disk'ten oku, label dosyasını yükle
        labeled = []
        for img in self.images:
            if not img.is_labeled:
                continue
            if img.img_width == 0:
                img.img_width, img.img_height = gorsel.boyut(img.image_path)
            if img.img_width == 0:
                continue  # resim okunamadı, atla
            # Bboxes belleğe yüklenmemişse disk'ten bul ve yükle
            if not img.bboxes:
                img.load()
            if img.satirlar(yalniz_kutu=True):
                labeled.append(img)

        if grupla:
            izler = []
            for i, a in enumerate(labeled, 1):
                izler.append(gorsel.parmak_izi(a.image_path))
                if ilerleme is not None:
                    ilerleme(i, len(labeled))
            anahtarlar = grup_anahtarlari(izler, hash_esik)
        else:
            anahtarlar = [f"tek{i}" for i in range(len(labeled))]

        kova = bolumlere_dagit(anahtarlar, (train_r, val_r, test_r))
        splits = {ad: [labeled[i] for i in idxs] for ad, idxs in kova.items()}
        self.son_grup_sayisi = len(set(anahtarlar))

        adlar = AdUretici()
        for split_name, imgs in splits.items():
            for ann in imgs:
                # İki kamera klasöründe de `kare_001.jpg` olabilir
                ad = adlar.al(govde(ann.image_path),
                              on_ekli_govde(ann.image_path, self.folder))
                uzanti = os.path.splitext(ann.image_path)[1]
                shutil.copy2(ann.image_path,
                             os.path.join(out_dir, 'images', split_name, ad + uzanti))
                etiket.yaz(os.path.join(out_dir, 'labels', split_name, ad + '.txt'),
                           ann.satirlar(yalniz_kutu=True))

        return veri_yaml.yaz(os.path.join(out_dir, 'dataset.yaml'),
                             [lc.name for lc in self.label_classes],
                             train='images/train', val='images/val',
                             test='images/test')
