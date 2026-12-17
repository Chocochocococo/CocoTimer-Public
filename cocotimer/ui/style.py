"""整個程式用的 Qt 風格：Fusion，加上兩個在元件建立時掛上的修正。

- 數字欄位：Qt 6.12.0 和 6.11.3 的樣式表在計算數字欄位（QSpinBox、QTimeEdit…）的文字區時有錯
  （QTBUG-151308，6.12.1 修正）：左邊內距被忽略，隱藏上下按鈕的欄位寬度只剩 1px，數字完全看不見。
  文字區被放錯時改回正確的位置；沒有這個問題的 Qt 版本不會有任何改變。
- 對話框：Windows 的「永遠在最上層」視窗自成一層，蓋在所有一般視窗上面，就算是它自己開的對話框也一樣。
  側邊停靠時主視窗永遠在最上層，對話框如果不是，就會被主視窗蓋住，主視窗又因為對話框開著而收不回去。
  所以對話框打開時，主人是「永遠在最上層」的話，對話框也跟著放到最上層（對話框再開的對話框也一樣）。
"""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QDateTimeEdit, QDialog, QLineEdit, QProxyStyle

from cocotimer.theme import INPUT_BORDER, INPUT_PADDING_X, SPIN_BUTTON_WIDTH

INSET = INPUT_BORDER + INPUT_PADDING_X


class _EditFieldFix(QObject):
    def eventFilter(self, edit, event):
        if event.type() in (QEvent.Resize, QEvent.Move):
            spin = edit.parentWidget()
            rect = edit.geometry()
            popup = isinstance(spin, QDateTimeEdit) and spin.calendarPopup()  # 有下拉月曆的日期欄位不受影響
            # 出錯的版本會把文字區的左邊放在 0；用了樣式表的欄位，正確的左邊是框線加內距
            if rect.left() == 0 and not popup and spin.style().metaObject().className() == "QStyleSheetStyle":
                buttons = 0 if spin.buttonSymbols() == QAbstractSpinBox.NoButtons else SPIN_BUTTON_WIDTH
                rect.setLeft(INSET)
                rect.setRight(spin.width() - 1 - INSET - buttons)
                edit.setGeometry(rect)
        return False


def owner_stays_on_top(dialog) -> bool:
    """對話框的主人（開它的那個視窗）是不是永遠在最上層。看的是原生視窗的設定，所以對話框再開的對話框也算得到。"""
    parent = dialog.parentWidget()
    handle = parent.window().windowHandle() if parent is not None else None
    return bool(handle is not None and handle.flags() & Qt.WindowStaysOnTopHint)


class _DialogAboveOwner(QObject):
    def eventFilter(self, dialog, event):
        if event.type() == QEvent.Show and dialog.isWindow() and owner_stays_on_top(dialog):
            handle = dialog.windowHandle()
            if handle is not None and not handle.flags() & Qt.WindowStaysOnTopHint:
                handle.setFlag(Qt.WindowStaysOnTopHint, True)
        return False


class AppStyle(QProxyStyle):
    def __init__(self):
        super().__init__("Fusion")
        self._fix = _EditFieldFix(self)
        self._dialogs = _DialogAboveOwner(self)

    def polish(self, target):
        result = super().polish(target)
        if isinstance(target, QDialog) and not target.property("aboveOwner"):
            target.setProperty("aboveOwner", True)
            target.installEventFilter(self._dialogs)
        if isinstance(target, QAbstractSpinBox):
            edit = target.findChild(QLineEdit)
            if edit is not None and not edit.property("editFieldFix"):
                edit.setProperty("editFieldFix", True)
                edit.installEventFilter(self._fix)
        return result
