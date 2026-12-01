from frappe.model.document import Document


class SalaryLoiPhat(Document):
    """Danh mục dùng cho phiếu lương công nhật (lỗi phạt — dòng SalaryPhat của phiếu trỏ tới) — định nghĩa chép nguyên từ
    site (scripts/nap_salaryday.py). Không tính gì: tiền phạt của phiếu là số lượng × giá tiền trên dòng phiếu."""

    pass
