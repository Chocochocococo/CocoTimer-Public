import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDateEdit, QSpinBox, QTimeEdit, QVBoxLayout, QWidget

from cocotimer import theme
from cocotimer.models import ThemeConfig
from cocotimer.ui.billing_widgets import number_box
from cocotimer.ui.style import INSET, AppStyle


def test_number_fields_show_their_text():
    """Qt 6.12.0／6.11.3 的樣式表會把數字欄位的文字區縮成 1px（QTBUG-151308），AppStyle 要把它改回來。"""
    app = QApplication.instance() or QApplication([])
    app.setStyle(AppStyle())
    page = QWidget()
    page.setStyleSheet(theme.stylesheet(ThemeConfig()))
    layout = QVBoxLayout(page)
    price, spin, time = number_box(), QSpinBox(), QTimeEdit()
    date = QDateEdit()
    date.setCalendarPopup(True)
    for box in (price, spin, time, date):
        box.setFixedWidth(140)
        layout.addWidget(box)
    page.show()
    app.processEvents()
    buttons = theme.SPIN_BUTTON_WIDTH
    assert price.lineEdit().geometry().left() == INSET and price.lineEdit().width() == 140 - 2 * INSET
    for box in (spin, time):
        edit = box.lineEdit().geometry()
        # 文字區從內距後面開始，而且夠寬（6.12.1 起 Qt 會讓文字區一路延伸到上下按鈕旁邊，比 6.11 寬一點）
        assert edit.left() == INSET and edit.width() >= 140 - 2 * INSET - buttons
    assert date.lineEdit().width() > 60
    price.setFixedWidth(180)
    app.processEvents()
    assert price.lineEdit().width() == 180 - 2 * INSET  # 欄位變寬之後也正確
    page.close()


def test_dialogs_of_a_topmost_window_stay_on_top():
    """側邊停靠時主視窗永遠在最上層；它開的對話框（和對話框再開的對話框）也要在最上層，不然會被蓋住而卡住。"""
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import QDialog, QMessageBox

    app = QApplication.instance() or QApplication([])
    app.setStyle(AppStyle())
    panel = QWidget()
    panel.setWindowFlags(Qt.Window | Qt.Tool | Qt.WindowStaysOnTopHint)
    panel.show()
    normal = QWidget()
    normal.show()
    seen = {}

    def on_top(widget):
        return bool(widget.windowHandle().flags() & Qt.WindowStaysOnTopHint)

    def inner_check():
        box = QApplication.activeModalWidget()
        seen["nested"] = on_top(box)
        box.done(0)

    def outer_check():
        dialog = QApplication.activeModalWidget()
        seen["dialog"] = on_top(dialog)
        box = QMessageBox(dialog)
        box.setText("確認")
        QTimer.singleShot(0, inner_check)
        box.exec()
        dialog.reject()

    QTimer.singleShot(0, outer_check)
    QDialog(panel).exec()
    assert seen == {"dialog": True, "nested": True}

    def normal_check():
        dialog = QApplication.activeModalWidget()
        seen["normal"] = on_top(dialog)
        dialog.reject()

    QTimer.singleShot(0, normal_check)
    QDialog(normal).exec()
    assert seen["normal"] is False  # 一般視窗開的對話框不變
    panel.close()
    normal.close()
