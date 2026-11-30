from frappe.model.document import Document


class NSMaDangNhap(Document):
    """Mã đăng nhập một chạm (link / QR) của MỘT tài khoản xem lương — xem ns.api.dang_nhap.

    Chỉ ns.api.dang_nhap ghi bảng này (sau khi đã kiểm quyền quản lý nhân sự + tài khoản riêng của app). Mã thật
    nằm mã hoá ở __Auth (ô Password `ma`); `ma_bam` (SHA-256) để tra khi công nhân mở link. Xoá bản ghi = thu hồi
    link."""

    pass
