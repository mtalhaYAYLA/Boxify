# SPDX-FileCopyrightText: 2026 Muhammed Talha YAYLA
# SPDX-License-Identifier: AGPL-3.0-only
"""Açılır listelerin (QComboBox) ortak düzeltmesi."""

from PyQt5.QtCore import QEvent, QObject, Qt
from PyQt5.QtWidgets import QComboBox


class _TiklayincaAc(QObject):
    """Yazılabilir listede metne tıklamak da listeyi açar.

    Qt'de yazılabilir liste yalnızca okundan açılır; metne tıklayan kişi hiçbir
    şey olmayınca listeyi boş sanıyordu. Elle yazmak için Esc yeter: liste
    kapanır, imleç metinde kalır.
    """

    def __init__(self, combo: QComboBox):
        super().__init__(combo)
        self._combo = combo
        combo.lineEdit().installEventFilter(self)

    def eventFilter(self, nesne, olay):
        if (olay.type() == QEvent.MouseButtonRelease
                and olay.button() == Qt.LeftButton and self._combo.isEnabled()
                and not self._combo.lineEdit().hasSelectedText()):
            self._combo.showPopup()
        return False


def liste_hazirla(combo: QComboBox):
    """Öğeler dolduktan sonra çağır: açılan liste en uzun adı tam gösterir."""
    combo.view().setMinimumWidth(combo.view().sizeHintForColumn(0) + 32)
    if combo.isEditable() and combo.findChild(_TiklayincaAc) is None:
        _TiklayincaAc(combo)
