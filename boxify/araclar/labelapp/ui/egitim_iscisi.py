# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Eğitimi ayrı bir Python sürecinde koşan işçi.

Ayrı süreç, çünkü "Durdur" eğitimi hemen kesebilsin ve GPU belleği geri
verilsin istiyoruz. Durdurulan eğitim o ana kadarki ağırlıkları diskte bırakır.
"""

import os
import re
import subprocess
import sys
import time
from PyQt5.QtCore import QThread, pyqtSignal


# Eğitim süreci boxify paketini bulabilsin diye
KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))))


class TrainerThread(QThread):
    log = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    bitti = pyqtSignal(bool, str)     # "finished" QThread'in kendi sinyalini gizler

    def __init__(self, yaml_path, model, epochs, batch, imgsz, out_dir):
        super().__init__()
        self.yaml_path = yaml_path
        self.model = model
        self.epochs = epochs
        self.batch = batch
        self.imgsz = imgsz
        self.out_dir = out_dir
        self._process = None
        self._durdu = False

    def run(self):
        # Metinler repr() ile gömülüyor: model artık bir dosya yolu da olabiliyor
        # ve r'...' biçimi, yolunda tek tırnak olan bir klasörde (Ali'nin kayitlari)
        # üretilen betiği sözdizimi hatasına düşürüyordu.
        script = f"""
import sys
sys.path.insert(0, {KOK!r})
from boxify.adaptorler import yolo_ac
model = yolo_ac({self.model!r})
model.train(
    data={self.yaml_path!r},
    epochs={int(self.epochs)},
    batch={int(self.batch)},
    imgsz={int(self.imgsz)},
    project={self.out_dir!r},
    name={time.strftime('egitim_%Y%m%d_%H%M%S')!r},
    exist_ok=True,
    verbose=True,
)
"""
        try:
            self._process = subprocess.Popen(
                [sys.executable, '-c', script],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            if self._durdu:      # süreç açılırken durdurulduysa
                self._process.terminate()
            for line in self._process.stdout:
                line = line.rstrip()
                if line:
                    self.log.emit(line)
                    m = re.search(r'\b(\d+)/' + str(self.epochs) + r'\b', line)
                    if m:
                        self.progress.emit(int(m.group(1)), self.epochs)

            self._process.wait()
            ok = self._process.returncode == 0
            self.bitti.emit(ok, "Eğitim tamamlandı!" if ok else f"Hata: kod {self._process.returncode}")
        except Exception as e:
            self.bitti.emit(False, str(e))

    def stop(self):
        self._durdu = True
        if self._process:
            self._process.terminate()
