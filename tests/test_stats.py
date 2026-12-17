import csv
from datetime import date, datetime

import pytest

from cocotimer import billing, stats
from cocotimer import tasks as svc
from cocotimer.models import Event, TaskItem, WorkRecord


def make(id, amount=1000, currency="NTD", **kw):
    base = dict(id=id, project_name="p", title=id, due_date="2026-10-03", due_time="18:00", currency=currency,
                price_items=[billing.new_item("x", "字", 1, amount)])
    base.update(kw)
    return TaskItem(**base)


def sample():
    a = make("a", client="星河", status=svc.PAID, delivered_date="2026-09-20", paid_date="2026-10-05",
             focus_log={"2026-09-18": 3600, "2026-10-01": 1800})
    b = make("b", 500, "USD", client="Lumen", status=svc.INVOICED, delivered_date="2026-10-02",
             payment_date="2026-10-31")
    c = make("c", 2000, client="星河", status=svc.DELIVERED, due_date="2026-07-31", delivered_date="2026-08-01",
             payment_date="2026-09-30")
    d = make("d", 300, client="星河", status=svc.PAID, due_date="2026-02-28", delivered_date="2026-03-01",
             paid_date="2026-03-10")
    e = make("e", 800, due_date="2026-10-20")  # 進行中
    return [a, b, c, d, e]


def test_period_and_income():
    assert stats.period("month", 2026, 2) == ("2026-02-01", "2026-02-28")
    assert stats.period("year", 2026, 7) == ("2026-01-01", "2026-12-31")
    tasks = sample()
    start, end = stats.period("month", 2026, 10)
    assert stats.income(tasks, start, end) == {"NTD": 1000.0}
    assert stats.expected(tasks, start, end) == {"USD": 500.0}
    total, late = stats.receivable(tasks, date(2026, 10, 3))
    assert total == {"USD": 500.0, "NTD": 2000.0} and late == {"NTD": 2000.0}
    assert stats.income_by_month(tasks, 2026, "NTD")[2] == 300 and stats.income_by_month(tasks, 2026, "NTD")[9] == 1000
    assert stats.primary_currency({"USD": 500.0}, {"NTD": 1000.0}) == "NTD"
    assert stats.currencies_used(tasks) == ["NTD", "USD"]


def test_period_tasks_clients_and_focus():
    tasks = sample()
    start, end = stats.period("month", 2026, 10)
    assert [t.id for t in stats.period_tasks(tasks, start, end)] == ["a", "b", "e"]
    assert stats.delivered_count(tasks, start, end) == 1
    assert stats.focus_total(tasks, start, end) == 1800
    rows = stats.client_rows(tasks, start, end)
    assert [r["name"] for r in rows] == ["星河", "Lumen"]
    assert rows[0]["paid"] == {"NTD": 1000.0} and rows[0]["focus"] == 1800 and rows[1]["delivered"] == 1


def test_work_seconds():
    records = {"2026-10-01": WorkRecord(date="2026-10-01", sessions=[
                   {"start": "2026-10-01T09:00:00", "end": "2026-10-01T11:30:00"},
                   {"start": "2026-10-01T13:00:00", "end": None}]),
               "2026-09-30": WorkRecord(date="2026-09-30", sessions=[{"start": "bad"}])}
    now = datetime(2026, 10, 1, 14, 0)
    days = dict(stats.work_by_day(records, "2026-09-30", "2026-10-02", now))
    assert days == {"2026-09-30": 0.0, "2026-10-01": 3.5 * 3600, "2026-10-02": 0.0}
    assert stats.work_by_month(records, 2026, now)[9] == 3.5 * 3600


def test_export_tables_and_csv(tmp_path):
    tasks = sample()
    events = [Event(id="e1", title="會議", date="2026-10-02", time="10:00"),
              Event(id="e2", title="舊", date="2025-01-01", time="10:00")]
    records = {"2026-10-01": WorkRecord(date="2026-10-01", sessions=[
        {"start": "2026-10-01T09:00:00", "end": "2026-10-01T10:00:00"}])}
    tables = stats.export_tables(tasks, events, records, *stats.period("month", 2026, 10))
    assert len(tables["任務"][1]) == 3 and len(tables["行程"][1]) == 1 and tables["工時"][1][0][3] == 60.0
    row_a = next(r for r in tables["任務"][1] if r[2] == "a")
    assert row_a[stats.TASK_HEADERS.index("番茄鐘專注（小時）")] == 1.5
    assert row_a[stats.TASK_HEADERS.index("時薪")] == 667
    summary = {r[0]: r for r in tables["總計"][1]}
    assert summary["NTD"][1] == 1000.0 and summary["USD"][2] == 500.0
    everything = stats.export_tables(tasks, events, records)
    assert len(everything["任務"][1]) == 5 and len(everything["行程"][1]) == 2
    files = stats.write_csv_files(str(tmp_path / "統計.csv"), tables)
    assert sorted(p.split("_")[-1] for p in files) == ["任務.csv", "工時.csv", "總計.csv", "行程.csv"]
    with open(tmp_path / "統計_任務.csv", encoding="utf-8-sig") as f:
        assert next(csv.reader(f))[0] == "建立日期"


def test_all_time_span_and_series():
    tasks = sample()
    records = {"2025-11-03": WorkRecord(date="2025-11-03", sessions=[
        {"start": "2025-11-03T09:00:00", "end": "2025-11-03T11:00:00"}])}
    start, end = stats.data_span(tasks, records, today=date(2026, 10, 5))
    assert (start, end) == ("2025-11-01", "2026-10-20")
    keys = stats.month_keys(start, end)
    assert keys[0] == "2025-11" and keys[-1] == "2026-10" and len(keys) == 12
    assert stats.year_keys(start, end) == ["2025", "2026"]
    by_month = dict(zip(keys, stats.income_by_key(tasks, keys, "NTD")))
    assert by_month["2026-03"] == 300 and by_month["2026-10"] == 1000
    assert stats.income_by_key(tasks, ["2025", "2026"], "NTD") == [0.0, 1300.0]
    assert stats.work_by_key(records, ["2025", "2026"]) == [7200.0, 0.0]
    assert stats.data_span([], {}, today=date(2026, 10, 5)) == ("2026-10-01", "2026-10-05")


def test_write_xlsx(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    path = str(tmp_path / "統計.xlsx")
    stats.write_xlsx(path, {"任務": (["名稱", "金額"], [["封面", 12000]]), "工時": (["日期"], [])})
    wb = openpyxl.load_workbook(path)
    assert wb.sheetnames == ["任務", "工時"]
    assert [c.value for c in wb["任務"][2]] == ["封面", 12000]


def test_xlsx_export_survives_control_characters_from_pasted_text(tmp_path):
    """從 Word、Email 貼上的備註常帶著 Excel 存不了的控制字元；以前只要有一個，整份匯出就會失敗。"""
    openpyxl = pytest.importorskip("openpyxl")
    tasks = [make("貼上的", description="第一行\x0b第二行\x07鈴聲\x00"), make("一般")]
    events = [Event(id="e1", title="會議\x1f", date="2026-12-01", time="10:00", description="議程\x0c")]
    tables = stats.export_tables(tasks, events, {})
    path = str(tmp_path / "全部.xlsx")
    stats.write_xlsx(path, tables)
    wb = openpyxl.load_workbook(path)
    notes = [r[stats.TASK_HEADERS.index("備註")] for r in wb["任務"].iter_rows(min_row=2, values_only=True)]
    assert "第一行\n第二行鈴聲" in notes  # Word 的換行保留成換行，其他控制字元拿掉
    assert [c.value for c in wb["行程"][2]][2:4] == ["會議", "議程"]


def test_table_summary_shows_counts_and_date_ranges():
    tasks = [make("早", due_date="2025-03-10"), make("晚", due_date="2026-12-30")]
    events = [Event(id="e1", title="會議", date="2026-11-02", time="10:00")]
    records = {"2026-10-01": WorkRecord(date="2026-10-01", sessions=[
        {"start": "2026-10-01T09:00:00", "end": "2026-10-01T10:00:00"},
        {"start": "2026-10-01T13:00:00", "end": "2026-10-01T14:00:00"}])}
    text = stats.table_summary(stats.export_tables(tasks, events, records))
    assert text == ("任務 2 筆（2025/03/10–2026/12/30）、行程 1 筆（2026/11/02–2026/11/02）、"
                    "打卡 1 天（2026/10/01–2026/10/01）")
