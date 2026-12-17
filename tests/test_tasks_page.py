import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QItemSelectionModel
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from cocotimer import theme
from cocotimer.data_manager import DataManager
from cocotimer.models import TaskItem, ThemeConfig
from cocotimer.ui.style import AppStyle
from cocotimer.ui.tasks_page import TaskPage


def _page(tmp_path, count=6):
    app = QApplication.instance() or QApplication([])
    app.setStyle(AppStyle())
    dm = DataManager(str(tmp_path))
    dm.save_tasks([TaskItem(id=f"t{i}", project_name="魔物獵人荒野DLC", title=f"Capcom | EXP | 350790{i} | Patch_XX.xlsx",
                            due_date=f"2026-11-{i + 1:02d}", due_time="18:00", client="獅橋", status="delivered",
                            completion=100, delivered_date="2026-11-01", payment_date="2027-01-22",
                            price_items=[{"name": "翻譯", "unit": "字", "unit_price": 2.5, "quantity": 1000 + i}])
                   for i in range(count)])
    holder = QWidget()
    holder.setStyleSheet(theme.stylesheet(ThemeConfig()))  # 跟主視窗一樣套用樣式表
    layout = QVBoxLayout(holder)
    page = TaskPage(dm, parent=holder)
    layout.addWidget(page)
    holder.resize(1460, 850)
    holder.show()
    app.processEvents()
    page._set_group("all")
    app.processEvents()
    return app, holder, page, dm


def _widths(page):
    return [page.table.columnWidth(c) for c in range(page.table.columnCount())]


def test_columns_keep_their_width_after_the_list_is_redrawn(tmp_path):
    """右鍵改狀態會重畫整張表；以前重畫時欄寬只剩標題那麼寬，欄位擠在一起。"""
    app, holder, page, _dm = _page(tmp_path)
    before = _widths(page)
    page._set_status(page._task_at(2), "invoiced")
    app.processEvents()
    assert _widths(page) == before
    assert before[3] > page.table.horizontalHeader().sectionSizeFromContents(3).width()  # 金額欄比標題寬
    holder.close()


def test_selected_tasks_change_status_together_and_can_be_undone(tmp_path, monkeypatch):
    app, holder, page, dm = _page(tmp_path)
    selection = page.table.selectionModel()
    for row in (0, 2, 3):
        selection.select(page.table.model().index(row, 0),
                         QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
    chosen = page._selected_tasks()
    ids = [t.id for t in chosen]
    undo = []
    monkeypatch.setattr(page, "_offer_undo", lambda before, status: undo.append((before, status)))
    page._set_status_many(chosen, "paid")
    saved = {t.id: t for t in dm.load_tasks()}
    assert [saved[i].status for i in ids] == ["paid"] * 3 and all(saved[i].paid_date for i in ids)
    assert sum(1 for t in saved.values() if t.status == "paid") == 3  # 沒選的不受影響
    before, status = undo[0]
    assert status == "paid" and set(before) == set(ids)  # 改完會提供復原
    holder.close()
