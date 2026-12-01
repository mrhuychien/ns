"""Trang IN phiếu lương — /inphieuluong?loai=nhat|khoan&names=<tên phiếu, cách nhau dấu phẩy>&kho=a4|a5.

Mở từ /ns → Bảng lương tháng (nút In ở từng dòng, trong phiếu, hoặc in các phiếu đã chọn). Chỉ phòng nhân sự (vai HR của
app) — chưa đăng nhập thì về /login rồi quay lại đúng trang này. Dữ liệu + định dạng: ns/in_phieu.py.
"""
from urllib.parse import quote

import frappe
from frappe import _

from ns.api import co_quyen
from ns.in_phieu import du_lieu_in

no_cache = 1
sitemap = 0
THAM_SO = ("loai", "names", "kho")


def get_context(context):
    user = frappe.session.user
    fd = frappe.form_dict
    if not user or user == "Guest":
        tro_lai = "/inphieuluong?" + "&".join(f"{k}={quote(str(fd.get(k)), safe=',')}" for k in THAM_SO if fd.get(k))
        frappe.local.flags.redirect_location = "/login?redirect-to=" + quote(tro_lai, safe="")
        raise frappe.Redirect
    if not co_quyen(user):
        raise frappe.PermissionError(_("Chỉ phòng nhân sự in được phiếu lương."))
    context.no_cache = 1
    d = du_lieu_in(fd.get("loai"), fd.get("names"), fd.get("kho") or "a4")
    for k, v in d.items():
        context[k] = v
    context.title = f"In phiếu lương ({d['so_phieu']} phiếu)"
    goc = f"/inphieuluong?loai={quote(d['loai'])}&names={quote(str(fd.get('names') or ''), safe=',')}"
    context.url_a4 = goc + "&kho=a4"
    context.url_a5 = goc + "&kho=a5"
    return context
