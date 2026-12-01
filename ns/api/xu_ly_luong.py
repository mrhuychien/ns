"""Bảng lương tháng (/ns → #/luong): NHẬP NGÀY SẢN XUẤT và DUYỆT phiếu lương — công nhật (SalaryDay) + công khoán
(SX Phieu Luong). Yêu cầu 01/12/2026: "nhập ngày sản xuất cho phiếu lương công nhật và công khoán", "quản trị viên có
thể duyệt phiếu lương hàng loạt hoặc duyệt từng phiếu trên app".

Ghi qua CHÍNH controller của phiếu (doc.save / doc.submit): lưu là tính lại chuyên cần, hỗ trợ việc làm theo Ngày sản
xuất; duyệt khoán vẫn bị sx chặn khi còn nợ đơn giá (D99). Kiểm quyền bằng guard của app rồi bỏ qua quyền DocType
(SX Phieu Luong chỉ mở cho SX Quan Ly — SPEC §4), như mọi chỗ ghi khác của ns.
  · Ngày sản xuất — phòng nhân sự (guard): chỉ phiếu NHÁP; số nguyên từ 1 tới số ngày của tháng; `chi_trong` = chỉ phiếu
    chưa nhập (không ghi đè số đã có).
  · Duyệt — chỉ HR Manager / System Manager (guard_quan_ly): chỉ phiếu NHÁP. Chặn: phiếu chưa nhập Ngày sản xuất (trống
    = chuyên cần / hỗ trợ việc làm tính sai), một người hai phiếu cùng tháng (duyệt cả hai là trả hai lần), phiếu công
    nhật khi máy chủ chưa tính (site chưa migrate SalaryDay vào ns — số trên phiếu chưa chắc theo công thức).
Mỗi phiếu một savepoint: phiếu lỗi lùi riêng, không chặn phiếu khác; trả danh sách đã làm / bỏ qua / lỗi từng phiếu.
"""
import calendar

import frappe
from frappe import _
from frappe.utils import cint, flt

from ns.api import common, guard, guard_quan_ly

DT_NHAT, DT_KHOAN = "SalaryDay", "SX Phieu Luong"
LOAI = {"nhat": DT_NHAT, "khoan": DT_KHOAN}
O_NGAY_SX = {DT_NHAT: "ngaysanxuat", DT_KHOAN: "ngay_san_xuat"}
O_KY = {DT_NHAT: ("month", "year"), DT_KHOAN: ("thang", "nam")}
O_THUC_NHAN = {DT_NHAT: "luongthucnhan", DT_KHOAN: "luong_thuc_nhan"}
TOI_DA = 500                 # số phiếu một lượt
SP = "ns_xu_ly_luong"        # tên savepoint


def _dt(loai):
    dt = LOAI.get(loai)
    if not dt:
        frappe.throw(_("Loại lương phải là nhat hoặc khoan."))
    if not frappe.db.table_exists(dt):
        frappe.throw(_("Site chưa có bảng {0}.").format(dt))
    return dt


def _ten(names):
    ds = []
    for n in common.parse_list(names):
        n = str(n or "").strip()
        if n and n not in ds:
            ds.append(n)
    if not ds:
        frappe.throw(_("Chưa chọn phiếu nào."))
    if len(ds) > TOI_DA:
        frappe.throw(_("Mỗi lần tối đa {0} phiếu.").format(TOI_DA))
    return ds


def so_ngay_cua_thang(thang, nam):
    try:
        return calendar.monthrange(cint(nam), cint(thang))[1]
    except Exception:
        return None


def _so_ngay_sx(v):
    try:
        f = float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        f = None
    if f is None or f != int(f) or not 1 <= f <= 31:
        frappe.throw(_("Ngày sản xuất phải là số nguyên từ 1 đến 31."))
    return int(f)


def _ky(doc):
    ft, fn = O_KY[doc.doctype]
    return cint(doc.get(ft)), cint(doc.get(fn))


def _tom_tat(doc):
    return {"name": doc.name, "employee": doc.get("employee"), "thuc_nhan": flt(doc.get(O_THUC_NHAN[doc.doctype]))}


def _mo(dt, n):
    try:
        if not frappe.db.exists(dt, n):
            return None
        return frappe.get_doc(dt, n)
    except frappe.DoesNotExistError:
        return None


def _lam(doc, viec):
    """Chạy `viec(doc)` trong savepoint riêng; lỗi → lùi đúng phiếu này, trả chuỗi lỗi."""
    frappe.db.savepoint(SP)
    try:
        doc.flags.ignore_permissions = True
        viec(doc)
        return None
    except Exception as e:
        frappe.db.rollback(save_point=SP)
        frappe.clear_messages()
        return str(e) or type(e).__name__


@frappe.whitelist(methods=["POST"])
def ngay_san_xuat(loai, names, ngay_sx, chi_trong=0):
    """Ghi Ngày sản xuất cho các phiếu NHÁP đã chọn rồi lưu (controller tính lại tiền)."""
    guard()
    dt = _dt(loai)
    ds = _ten(names)
    so = _so_ngay_sx(ngay_sx)
    o = O_NGAY_SX[dt]
    da, khong_doi, bo_qua, loi = [], [], [], []
    for n in ds:
        doc = _mo(dt, n)
        if doc is None:
            loi.append({"name": n, "loi": _("Không tìm thấy phiếu.")})
            continue
        if cint(doc.docstatus) != 0:
            bo_qua.append({"name": n, "ly_do": _("Phiếu đã duyệt") if cint(doc.docstatus) == 1 else _("Phiếu đã huỷ")})
            continue
        thang, nam = _ky(doc)
        toi_da = so_ngay_cua_thang(thang, nam)
        if not toi_da:
            loi.append({"name": n, "loi": _("Phiếu chưa có tháng / năm.")})
            continue
        if so > toi_da:
            loi.append({"name": n, "loi": _("Tháng {0}/{1} chỉ có {2} ngày.").format(thang, nam, toi_da)})
            continue
        cu = flt(doc.get(o))
        if cint(chi_trong) and cu > 0:
            bo_qua.append({"name": n, "ly_do": _("Đã có {0} ngày").format(f"{cu:g}")})
            continue
        if cu == so:
            khong_doi.append(n)
            continue
        e = _lam(doc, lambda d: (d.set(o, so), d.save()))
        if e:
            loi.append({"name": n, "loi": e})
        else:
            da.append(dict(_tom_tat(doc), cu=cu, moi=so))
    return {"ngay_sx": so, "da": da, "khong_doi": khong_doi, "bo_qua": bo_qua, "loi": loi}


def _trung(doc):
    """Phiếu khác (chưa huỷ) của cùng người, cùng tháng — duyệt cả hai là trả lương hai lần."""
    ft, fn = O_KY[doc.doctype]
    thang, nam = _ky(doc)
    return frappe.db.exists(doc.doctype, {"employee": doc.get("employee"), ft: thang, fn: nam, "docstatus": ("<", 2),
                                          "name": ("!=", doc.name)})


def _nop(doc):
    # Phiếu công nhật có ô Trạng thái (Dự thảo / Đã duyệt / Đã chi trả) không tự đổi — duyệt thì ghi "Đã duyệt"
    # (khoán: before_submit của sx tự ghi).
    if doc.doctype == DT_NHAT and doc.meta.has_field("status") and (doc.get("status") or "Dự thảo") == "Dự thảo":
        doc.status = "Đã duyệt"
    doc.submit()


@frappe.whitelist(methods=["POST"])
def duyet(loai, names):
    """Duyệt (submit) các phiếu NHÁP đã chọn — chỉ quản trị viên."""
    guard_quan_ly()
    dt = _dt(loai)
    ds = _ten(names)
    if dt == DT_NHAT:
        from ns import salaryday

        if not salaryday.may_chu_tinh():
            frappe.throw(_("Phiếu lương công nhật chưa tính ở máy chủ (site chưa migrate bản ns có SalaryDay) — "
                           "chưa duyệt từ app được."))
    o = O_NGAY_SX[dt]
    da, bo_qua, loi = [], [], []
    for n in ds:
        doc = _mo(dt, n)
        if doc is None:
            loi.append({"name": n, "loi": _("Không tìm thấy phiếu.")})
            continue
        if cint(doc.docstatus) != 0:
            bo_qua.append({"name": n, "ly_do": _("Đã duyệt") if cint(doc.docstatus) == 1 else _("Đã huỷ")})
            continue
        if flt(doc.get(o)) <= 0:
            loi.append({"name": n, "employee": doc.get("employee"),
                        "loi": _("Chưa nhập Ngày sản xuất — chuyên cần / hỗ trợ việc làm tính theo ô này.")})
            continue
        trung = _trung(doc)
        if trung:
            loi.append({"name": n, "employee": doc.get("employee"),
                        "loi": _("Trùng phiếu {0} cùng người, cùng tháng — xử lý phiếu trùng trước.").format(trung)})
            continue
        e = _lam(doc, _nop)
        if e:
            loi.append({"name": n, "employee": doc.get("employee"), "loi": e})
        else:
            da.append(_tom_tat(doc))
    return {"da": da, "bo_qua": bo_qua, "loi": loi, "tong_thuc_nhan": sum(x["thuc_nhan"] for x in da)}
