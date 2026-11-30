"""Trang /vaoluong?k=<mã> — đích của link / QR đăng nhập một chạm (ns.api.dang_nhap).

Trang KHÔNG đọc mã và KHÔNG đăng nhập: Zalo / Messenger… tự mở link để dựng ô xem trước — đăng nhập bằng GET thì máy
chủ của app chat nhận phiên của công nhân. Ở đây chỉ dựng khung; JavaScript trên máy công nhân POST mã về
ns.api.dang_nhap.vao rồi chuyển sang /phieuluong. Phần <head> chung chung (không tên, không số tiền) — ô xem trước
trong khung chat không lộ gì.
Trang TỰ CHỨA (không kế thừa templates/web.html): không tải gì từ máy chủ khác + referrer "no-referrer" — mã nằm trên
địa chỉ trang không rò sang ai qua header Referer.
"""
import frappe

no_cache = 1
sitemap = 0


def get_context(context):
    user = frappe.session.user
    context.no_cache = 1
    context.title = "Xem phiếu lương"
    # Máy đang đăng nhập (phòng nhân sự bấm thử link…): POST cần CSRF token của phiên đó. Guest không cần.
    context.csrf_token = frappe.sessions.get_csrf_token() if user and user != "Guest" else ""
    return context
