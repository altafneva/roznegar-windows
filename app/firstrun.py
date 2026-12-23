"""First-run questions (1.5, Altaf 2026-12-22): the place for prayer times and the calculation method.

Shown once (settings flag setup15), also on the first start after an update. Leva Institute, Qom is preselected, and
the prayer times shown by default are Subh, Tulu, Zohr, Ghurub, Maghrib and Nime-shab (Settings.prayer_shown).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QRadioButton, QVBoxLayout, QWidget)

from . import look, prayer
from .i18n import tr
from .look import Card, Header, button
from .util import resource_path


class FirstRunDialog(QDialog):
    done_ = Signal()

    def __init__(self, ss, parent=None):
        super().__init__(parent)
        self.ss = ss
        s = ss.data
        look.window(self, tr("به مواقیت خوش آمدید", "Welcome to Mawaqit"), 560, 700)
        v = look.page(self, Header(tr("به مواقیت خوش آمدید", "Welcome to Mawaqit")))
        top = QHBoxLayout()
        top.setSpacing(14)
        logo = QLabel()
        pm = QPixmap(str(resource_path("assets/icon.png"))).scaled(
            128, 128, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(2)
        logo.setPixmap(pm)
        top.addWidget(logo)
        hello = QLabel(tr("برای اوقات شرعی، مکان و روش محاسبه را انتخاب کنید. بعداً در تنظیمات هم می‌توانید آن‌ها را تغییر دهید.",
                          "Choose your place and the calculation method for prayer times. You can change them later "
                          "in Settings."))
        hello.setWordWrap(True)
        top.addWidget(hello, 1)
        v.addLayout(top)

        g1 = Card(tr("مکان", "Place"))
        form = QFormLayout(g1)
        self.city = QComboBox()
        for i in range(len(prayer.CITIES)):
            self.city.addItem(prayer.city_name(i), i)
        self.city.addItem(tr("مکان دلخواه (مختصات)…", "Other place (enter coordinates)…"), -1)
        self.city.setEditable(True)                      # type to search the list
        self.city.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.city.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.city.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.city.setCurrentIndex(self.city.count() - 1 if s.prayer_city < 0
                                  else max(0, min(s.prayer_city, len(prayer.CITIES) - 1)))
        form.addRow(tr("شهر:", "City:"), self.city)
        self.custom = QWidget()
        cf = QFormLayout(self.custom)
        cf.setContentsMargins(0, 0, 0, 0)
        self.pname = QLineEdit(s.prayer_custom_name)
        self.pname.setPlaceholderText(tr("نام مکان", "Place name"))
        self.plat = QDoubleSpinBox(); self.plat.setRange(-66, 66); self.plat.setDecimals(4); self.plat.setValue(s.prayer_lat)
        self.plng = QDoubleSpinBox(); self.plng.setRange(-180, 180); self.plng.setDecimals(4); self.plng.setValue(s.prayer_lng)
        self.ptz = QDoubleSpinBox(); self.ptz.setRange(-12, 14); self.ptz.setDecimals(2); self.ptz.setSingleStep(0.25)
        self.ptz.setValue(s.prayer_tz)
        for w in (self.plat, self.plng, self.ptz):
            w.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        cf.addRow(tr("نام:", "Name:"), self.pname)
        cf.addRow(tr("عرض جغرافیایی:", "Latitude:"), self.plat)
        cf.addRow(tr("طول جغرافیایی:", "Longitude:"), self.plng)
        cf.addRow(tr("اختلاف ساعت با گرینویچ:", "UTC offset (hours):"), self.ptz)
        form.addRow(self.custom)
        v.addWidget(g1)
        self.city.currentIndexChanged.connect(self._city)
        self._city()

        g2 = Card(tr("روش محاسبه‌ی اوقات شرعی", "Prayer time calculation method"))
        mv = QVBoxLayout(g2)
        self.methods = QButtonGroup(self)
        for i, key in enumerate(prayer.METHODS):
            rb = QRadioButton(prayer.method_name(key))
            rb.setProperty("key", key)
            rb.setChecked(key == "qom")                  # Altaf: Leva Institute, Qom preselected
            self.methods.addButton(rb, i)
            mv.addWidget(rb)

        v.addWidget(g2)
        v.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)
        start = button(tr("شروع", "Start"), "check", primary=True)
        start.setDefault(True)
        start.clicked.connect(self.accept)
        row.addWidget(start)
        v.addLayout(row)

    def _city(self, *_):
        self.custom.setVisible(self.city.currentData() == -1)

    def _save(self):
        s = self.ss.data
        c = self.city.currentData()
        s.prayer_city = int(c) if c is not None else 0
        if s.prayer_city < 0:
            s.prayer_custom_name = self.pname.text().strip()
            s.prayer_lat, s.prayer_lng, s.prayer_tz = self.plat.value(), self.plng.value(), self.ptz.value()
        b = self.methods.checkedButton()
        s.prayer_method = b.property("key") if b is not None else "qom"
        s.show_prayer = True
        s.setup15 = True
        self.ss.save()
        self.done_.emit()

    def accept(self):
        self._save()
        super().accept()

    def reject(self):                                    # closed with the X: keep the preselected answers
        self._save()
        super().reject()
