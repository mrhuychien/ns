"""01/12/2026 — SalaryDay (+ SalaryDayDetail, SalaryPhat) thành DocType của app ns.

Model sync của `bench migrate` đã nạp tệp JSON trong ns/ns/doctype/ (chép nguyên từ site): DocType đổi module Projects →
NS, hết "custom"; bảng dữ liệu, mã PLC…, Custom DocPerm (quyền chỉnh ở Role Permission Manager), mẫu in đều giữ nguyên.
Từ đây controller ns/ns/doctype/salaryday tính lương mỗi lần phiếu được lưu. Patch này chỉ:
  1. Kiểm DocType đã thuộc ns — chưa (sync lỗi) thì in cảnh báo, không làm gì.
  2. TẮT Client Script của SalaryDay / bảng con (enabled = 0 — KHÔNG xoá, muốn xem lại vẫn còn): máy chủ đã tính; để JS
     chạy thì form hiện số của JS (không biết ngày lễ tính như Chủ nhật) trước khi bấm Lưu — dễ nhầm.
  3. In lệnh tính lại phiếu NHÁP (xem trước → lưu). Không tự lưu: số tiền đổi là việc phòng lương xem trước.
Chạy lại vô hại.
"""
import frappe
from frappe.utils import cint, getdate, today

DT = ("SalaryDay", "SalaryDayDetail", "SalaryPhat")


def execute():
    if not frappe.db.exists("DocType", "SalaryDay"):
        return
    m = frappe.db.get_value("DocType", "SalaryDay", ["module", "custom"], as_dict=True) or {}
    if m.get("module") != "NS" or cint(m.get("custom")):
        print(f"⚠ SalaryDay chưa thuộc app ns (module {m.get('module')}, custom {m.get('custom')}) — kiểm lại bench migrate. "
              "Chưa tắt Client Script.")
        return
    tat = frappe.get_all("Client Script", filters={"dt": ("in", DT), "enabled": 1}, pluck="name")
    for ten in tat:
        frappe.db.set_value("Client Script", ten, "enabled", 0, update_modified=False)
    frappe.clear_cache(doctype="SalaryDay")
    d = getdate(today())
    print(f"SalaryDay thuộc app ns — máy chủ tính lương mỗi lần lưu. Đã tắt Client Script: {', '.join(tat) or '(không có)'}.")
    print("Tính lại phiếu nháp tháng này: bench --site <site> execute ns.salaryday.tinh_lai_nhap --kwargs "
          f"\"{{'thang':{d.month},'nam':{d.year}}}\"  (xem trước; thêm 'luu':1 để lưu)")
