# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Araçlarda aynı görünen "MLflow'a da kaydet" kutusu."""

from PyQt5.QtWidgets import QCheckBox

from ...adaptorler.mlflow_kayit import mlflow_var


def onay_kutusu(metin: str = "MLflow'a da kaydet"):
    """Araçlarda aynı görünen onay kutusu; mlflow yoksa kapalı ve açıklamalı."""
    kutu = QCheckBox(metin)
    if mlflow_var():
        kutu.setToolTip(
            "Ölçüm sonuçları çıktı klasörünün altındaki mlflow/ dizinine\n"
            "yazılır. Sunucu gerekmez; incelemek için:\n"
            "  mlflow ui --backend-store-uri sqlite:///<çıktı>/mlflow/mlflow.db")
    else:
        kutu.setEnabled(False)
        kutu.setToolTip(
            "MLflow kurulu değil. Kurmak için:  pip install mlflow\n"
            "Kurulu olmaması hiçbir aracı engellemez.")
    return kutu
