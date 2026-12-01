"""SalaryDay — phiếu lương CÔNG NHẬT (1 phiếu / người / tháng, mã PLC…).

Trước 01/12/2026 là custom DocType tạo tay trên Desk (module Projects), công thức nằm trong Client Script — chỉ chạy khi mở
phiếu trên Desk và bấm Lưu. Từ 01/12/2026 thuộc app ns: định nghĩa ở tệp JSON cạnh đây (chép nguyên từ site — giữ đúng
tên, field, bảng con, cách đặt tên; scripts/nap_salaryday.py), tiền tính ở MÁY CHỦ mỗi lần phiếu được lưu từ bất cứ đâu
(Desk, /chamcong2, /chamcong, /luong, API). Công thức: ns.salaryday.tinh_lai — port y nguyên Client Script, kiểm bằng chính
JS của site (scripts/test-p1.py); khác có chủ đích duy nhất: ngày lễ tính như Chủ nhật (docstring ns/salaryday.py).
Lương cơ bản / bảo hiểm / hỗ trợ / tài khoản ngân hàng lấy từ hồ sơ qua fetch_from trước khi validate chạy.
"""
import frappe
from frappe import _
from frappe.model.document import Document

from ns.salaryday import tinh_lai


class SalaryDay(Document):
    def validate(self):
        # Không chặn lưu khi công thức gặp dữ liệu lạ: /chamcong2 ghi công hằng ngày qua frappe.client.save — chặn là mất
        # công đã chấm. Ghi Error Log + báo trên form để phòng lương xem; tiền giữ số của lần tính trước.
        try:
            tinh_lai(self)
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"SalaryDay {self.name}: không tính được lương")
            frappe.msgprint(_("Không tính được lương của phiếu này — tiền giữ số cũ. Xem Error Log."), indicator="orange",
                            alert=True)
