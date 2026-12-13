"""A stack count must never be silently replaced by Qt's previous valid value."""

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QSpinBox


class QuantityInput(QSpinBox):
    limit = 99

    def configure(self, value: int, limit: int):
        # A legacy stack (e.g. 999 Dumplings in SC) can be kept as-is.
        self.limit = max(1, limit)
        self.setRange(1, max(value, self.limit))
        self.setValue(value)

    def validate(self, text, pos):
        # Intermediate keeps the complete draft visible. Rejecting only the
        # last keystroke would turn a typed 100 into a valid batch of 10.
        state = QValidator.State.Intermediate
        if text.isdecimal() and len(text) <= 9:
            value = int(text)
            if 1 <= value <= self.limit or value == self.maximum():
                state = QValidator.State.Acceptable
        return state, text, pos

    def valueFromText(self, text):
        return int(text) if self.validate(text, 0)[0] == QValidator.State.Acceptable else self.value()

    def event(self, event):
        # Qt can replace a draft with the previous value before a click,
        # minimize or regional format change reaches the main window.
        kind = event.type()
        if kind not in (
            QEvent.Type.FocusOut,
            QEvent.Type.Hide,
            QEvent.Type.Show,
            QEvent.Type.LocaleChange,
        ):
            return super().event(event)
        if self.hasAcceptableInput():
            if kind == QEvent.Type.LocaleChange:
                self.interpretText()
            return super().event(event)
        draft = self.text()
        result = super().event(event)
        if self.text() != draft:
            self.lineEdit().setText(draft)
        return result

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not self.hasAcceptableInput():
            event.accept()
            return
        super().keyPressEvent(event)

    def stepEnabled(self):
        if self.isReadOnly() or not self.hasAcceptableInput():
            return self.StepEnabledFlag.StepNone
        # With keyboard tracking off, value() can still be the old count.
        value = self.valueFromText(self.text())
        flags = self.StepEnabledFlag.StepNone
        if value < self.limit:
            flags |= self.StepEnabledFlag.StepUpEnabled
        if value > 1:
            flags |= self.StepEnabledFlag.StepDownEnabled
        return flags

    def stepBy(self, steps):
        if not steps or not self.hasAcceptableInput():
            return
        self.interpretText()
        if self.value() > self.limit and steps > 0:
            return
        self.setValue(min(self.limit, max(1, self.value() + steps)))
        self.selectAll()
