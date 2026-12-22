# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Tek görselin etiketi: kutular, dosyadaki yeri, okuma ve kaydetme.

Kural: **bakmak dosyayı değiştirmez.** Kare kare gezerken dosya ancak kutular
gerçekten değiştiyse yazılır; değişmeyen kutunun koordinatı da dosyada yazdığı
gibi kalır. Boxify'ın gösteremediği satırlar (poligon, bozuk satır) atılmaz,
kaydederken aynen geri yazılır.
"""

import os
from dataclasses import dataclass, field
from typing import List, Optional

from ....cekirdek import etiket
from ....cekirdek.dosya import ayna_etiket_yolu


@dataclass
class BBox:
    x1: int
    y1: int
    x2: int
    y2: int
    class_id: int

    def to_yolo(self, img_w: int, img_h: int):
        xc = (self.x1 + self.x2) / 2 / img_w
        yc = (self.y1 + self.y2) / 2 / img_h
        w  = abs(self.x2 - self.x1) / img_w
        h  = abs(self.y2 - self.y1) / img_h
        return xc, yc, w, h

    @classmethod
    def from_yolo(cls, class_id, xc, yc, w, h, img_w, img_h):
        # En yakın piksele yuvarlanır; kesmek kutuyu hep sola/yukarı kaydırırdı
        return cls(round((xc - w / 2) * img_w), round((yc - h / 2) * img_h),
                   round((xc + w / 2) * img_w), round((yc + h / 2) * img_h),
                   class_id)

    @property
    def koseler(self):
        return self.x1, self.y1, self.x2, self.y2


@dataclass
class ImageAnnotation:
    image_path: str
    root_folder: str = ""
    img_width: int = 0
    img_height: int = 0
    bboxes: List[BBox] = field(default_factory=list)
    # Etiketin okunduğu dosya; kaydederken aynı yere yazılsın diye tutulur
    _yuklenen_yol: Optional[str] = None
    # Dosyadaki hâl: kutular, onların yazıldığı koordinatlar, gösterilemeyenler
    _dosyadaki: list = field(default_factory=list)
    _koordinat: dict = field(default_factory=dict)
    _korunan: List[etiket.Satir] = field(default_factory=list)

    def label_path(self) -> str:
        """Yeni etiketin yazılacağı yol.

        Aynalama düzenindeki bir veri setinde (indirilen setlerin hepsi öyle)
        etiket, setin kendi `labels/` ağacına yazılır. Aksi hâlde okuduğu yerden
        başka bir yere yazmış olurduk: aynı görselin iki etiket dosyası olur ve
        eğitim eskisini okumaya devam ederdi.
        """
        ayna = ayna_etiket_yolu(self.image_path)
        if ayna and os.path.isdir(os.path.dirname(ayna)):
            return ayna
        if self.root_folder:
            rel     = os.path.relpath(self.image_path, self.root_folder)
            rel_txt = os.path.splitext(rel)[0] + '.txt'
            return os.path.join(self.root_folder, 'labels', rel_txt)
        img_dir = os.path.dirname(self.image_path)
        fname   = os.path.splitext(os.path.basename(self.image_path))[0] + '.txt'
        return os.path.join(img_dir, 'labels', fname)

    def _candidate_paths(self) -> List[str]:
        """
        Label dosyası için olası tüm konumlar.
        Dış araçlarla (Roboflow, LabelImg, CVAT vb.) labellanmış klasörler
        farklı yapılarda olabilir — hepsini dene.
        """
        img_dir  = os.path.dirname(self.image_path)
        fname    = os.path.basename(self.image_path)
        name_txt = os.path.splitext(fname)[0] + '.txt'

        paths = []

        # 1. Bizim birincil format: root/labels/...
        paths.append(self.label_path())

        # 2. Resimle aynı klasörde (LabelImg inline)
        paths.append(os.path.join(img_dir, name_txt))

        # 3. Resim klasörünün içindeki labels/ (YOLO standart)
        paths.append(os.path.join(img_dir, 'labels', name_txt))

        # 4. Resim klasörünün kardeşi olan labels/ (Roboflow / ultralytics)
        parent = os.path.dirname(img_dir)
        paths.append(os.path.join(parent, 'labels', name_txt))

        # 5. YOLO aynalama düzeni: .../images/<bölüm>/ ↔ .../labels/<bölüm>/
        ayna = ayna_etiket_yolu(self.image_path)
        if ayna:
            paths.append(ayna)

        # 6. root_folder'ın üstündeki labels/
        if self.root_folder:
            rel     = os.path.relpath(self.image_path, self.root_folder)
            rel_txt = os.path.splitext(rel)[0] + '.txt'
            above   = os.path.join(
                os.path.dirname(os.path.normpath(self.root_folder)),
                'labels', rel_txt
            )
            paths.append(above)

        # Tekrar edenleri çıkar, sırayı koru
        seen, unique = set(), []
        for p in paths:
            np_ = os.path.normpath(p)
            if np_ not in seen:
                seen.add(np_)
                unique.append(p)
        return unique

    def _find_label_file(self) -> Optional[str]:
        """Var olan ve boş olmayan ilk label dosyasını döner."""
        for c in self._candidate_paths():
            if os.path.exists(c) and os.path.getsize(c) > 0:
                return c
        return None

    @property
    def etiket_dosyasi(self) -> str:
        """Etiketin okunduğu dosya; okunmadıysa yazılacağı yer."""
        return self._yuklenen_yol or self._find_label_file() or self.label_path()

    def _hal(self) -> list:
        return [(*b.koseler, b.class_id) for b in self.bboxes]

    @property
    def degisti(self) -> bool:
        """Kutular dosyadakinden farklı mı?"""
        return self._hal() != self._dosyadaki

    @property
    def korunan_satir(self) -> int:
        """Gösterilemeyen ama dosyada korunan satır sayısı (ör. poligon)."""
        return len(self._korunan)

    def satirlar(self, yalniz_kutu: bool = False) -> List[str]:
        """Etiket dosyasına yazılacak satırlar.

        yalniz_kutu: eğitime aktarırken poligon saran kutusuna çevrilir, bozuk
        satır atılır. Aynı dosyada kutu ile poligon bir arada olunca
        ultralytics hepsini poligon sanıyor.
        """
        cikan = []
        for b in self.bboxes:
            eski = self._koordinat.get(b.koseler)
            cikan.append(f"{b.class_id} {eski}" if eski else etiket.satir_yaz(
                b.class_id, *b.to_yolo(self.img_width, self.img_height)))
        if yalniz_kutu:
            return cikan + [etiket.satir_yaz(s.sinif, *s.kutu)
                            for s in self._korunan if not s.hata]
        return cikan + [s.ham for s in self._korunan]

    def save(self, bos_da: bool = False) -> bool:
        """Değişiklik varsa kaydet. → dosya yazıldı mı

        bos_da: etiketi hiç olmayan görsel için boş dosya da oluştur. Boş dosya
        "bu karede nesne yok" demektir ve eğitime negatif örnek olarak girer;
        o yüzden yalnızca kullanıcı açıkça kaydedince yazılır.
        """
        # Etiket okunduysa onun üstüne yaz. Yoksa aynı görselin iki etiket
        # dosyası olur ve hangisinin geçerli olduğu dosya adına değil, arama
        # sırasına kalırdı.
        path = self._yuklenen_yol or self.label_path()
        # Dosya dışarıdan silinmişse kutular yine de kaybolmasın
        eksik = not os.path.exists(path) and (bos_da or self.bboxes)
        if not self.degisti and not eksik:
            return False
        etiket.yaz(path, self.satirlar())
        self._dosyadaki = self._hal()
        return True

    def load(self):
        self.bboxes, self._dosyadaki = [], []
        self._koordinat, self._korunan = {}, []
        path = self._find_label_file()
        self._yuklenen_yol = path
        for s in etiket.oku(path):
            if s.hata or s.poligon:
                self._korunan.append(s)
                continue
            b = BBox.from_yolo(s.sinif, *s.kutu, self.img_width, self.img_height)
            self.bboxes.append(b)
            self._koordinat[b.koseler] = s.koordinat_metni
        self._dosyadaki = self._hal()

    @property
    def is_labeled(self) -> bool:
        if self.bboxes:
            return True
        return self._find_label_file() is not None
