"""Bảng lương tháng (/ns → #/luong): NHẬP NGÀY SẢN XUẤT, DUYỆT và HUỶ DUYỆT ĐỂ SỬA phiếu lương — công nhật (SalaryDay)
+ công khoán (SX Phieu Luong). Yêu cầu 01/12/2026: "nhập ngày sản xuất cho phiếu lương công nhật và công khoán", "quản
trị viên có thể duyệt phiếu lương hàng loạt hoặc duyệt từng phiếu trên app". Yêu cầu 08/12/2026: phiếu khoán đã duyệt
mà cần đổi giá sản phẩm / hình thức làm (tay, máy) → nút huỷ duyệt, "thực hiện hàng loạt như khi duyệt".

Ghi qua CHÍNH controller của phiếu (doc.save / doc.submit): lưu là tính lại chuyên cần, hỗ trợ việc làm theo Ngày sản
xuất; duyệt khoán vẫn bị sx chặn khi còn nợ đơn giá (D99). Kiểm quyền bằng guard của app rồi bỏ qua quyền DocType
(SX Phieu Luong chỉ mở cho SX Quan Ly — SPEC §4), như mọi chỗ ghi khác của ns.
  · Ngày sản xuất — phòng nhân sự (guard): chỉ phiếu NHÁP; số nguyên từ 1 tới số ngày của tháng; `chi_trong` = chỉ phiếu
    chưa nhập (không ghi đè số đã có).
  · Duyệt — chỉ HR Manager / System Manager (guard_quan_ly): chỉ phiếu NHÁP. Chặn: phiếu chưa nhập Ngày sản xuất (trống
    = chuyên cần / hỗ trợ việc làm tính sai), một người hai phiếu cùng tháng (duyệt cả hai là trả hai lần), phiếu công
    nhật khi máy chủ chưa tính (site chưa migrate SalaryDay vào ns — số trên phiếu chưa chắc theo công thức).
  · Huỷ duyệt để sửa — chỉ HR Manager / System Manager, bắt buộc có LÝ DO: chỉ phiếu ĐÃ DUYỆT. Frappe không lùi được
    docstatus 1 → 0, nên làm đúng lối Cancel + Amend của Desk: huỷ phiếu (docstatus 2, vẫn nằm đó làm vết) rồi chép
    thành bản NHÁP mới mang `amended_from` (Frappe đặt tên <tên cũ>-1). Lý do ghi thành bình luận trên cả hai phiếu.
    Bản nháp do chính controller dựng lại (tính lại theo cấu hình hiện tại) — trả thực nhận cũ / mới để quản trị thấy
    nếu số tự đổi. Chặn phiếu công nhật ghi "Đã chi trả". Sửa xong thì duyệt lại như phiếu nháp thường.
  · Tính lại giá (08/12/2026) — chỉ HR Manager / System Manager, chỉ phiếu KHOÁN: sửa bảng đơn giá thì phiếu nháp KHÔNG
    tự đổi (giá chốt vào bảng ghi hộp lúc lưu ngày đó). Nút này tra lại giá từng dòng theo bảng đơn giá hiện tại, cho XEM
    TRƯỚC rồi mới ghi. Luật tra giá và việc ghi là của app sx (`sx.api.tinhlaigia.tinh_lai` — sx D251): ns chỉ kiểm
    quyền rồi gọi; site có app sx bản cũ thì báo rõ, không tự tính bằng luật riêng.
Mỗi phiếu một savepoint: phiếu lỗi lùi riêng, không chặn phiếu khác; trả danh sách đã làm / bỏ qua / lỗi từng phiếu.
"""
import calendar

import frappe
from frappe import _
from frappe.utils import cint, escape_html, flt

from ns.api import common, guard, guard_quan_ly

DT_NHAT, DT_KHOAN = "SalaryDay", "SX Phieu Luong"
LOAI = {"nhat": DT_NHAT, "khoan": DT_KHOAN}
O_NGAY_SX = {DT_NHAT: "ngaysanxuat", DT_KHOAN: "ngay_san_xuat"}
O_KY = {DT_NHAT: ("month", "year"), DT_KHOAN: ("thang", "nam")}
O_THUC_NHAN = {DT_NHAT: "luongthucnhan", DT_KHOAN: "luong_thuc_nhan"}
TOI_DA = 500                 # số phiếu một lượt
LY_DO_NGAN, LY_DO_DAI = 5, 300   # lý do huỷ duyệt: đủ để người sau hiểu, vừa một dòng bình luận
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


def _huy_de_sua(doc, ly_do):
    """Huỷ phiếu ĐÃ DUYỆT rồi dựng bản NHÁP sửa đổi của nó — đúng lối Cancel + Amend của Desk (frappe.copy_doc +
    amended_from; Frappe đặt tên <tên cũ>-1 và tự kiểm phiếu gốc đã huỷ). Chạy trong savepoint của _lam: dựng bản nháp
    lỗi thì việc huỷ cũng lùi — không có chuyện mất phiếu giữa chừng. Trả bản nháp mới."""
    doc.cancel()
    moi = frappe.copy_doc(doc)
    moi.amended_from = doc.name
    moi.docstatus = 0
    if doc.doctype == DT_NHAT and moi.meta.has_field("status"):
        moi.status = "Dự thảo"            # khoán: validate của sx tự ghi "Nháp"
    moi.flags.ignore_permissions = True
    moi.insert()
    ld = escape_html(ly_do)
    doc.add_comment("Comment", _("Huỷ duyệt để sửa → bản nháp {0}. Lý do: {1}").format(moi.name, ld))
    moi.add_comment("Comment", _("Bản sửa của phiếu {0} (đã huỷ duyệt). Lý do: {1}").format(doc.name, ld))
    return moi


@frappe.whitelist(methods=["POST"])
def huy_duyet(loai, names, ly_do=None):
    """Huỷ duyệt ĐỂ SỬA các phiếu ĐÃ DUYỆT đã chọn — chỉ quản trị viên, bắt buộc có lý do. Mỗi phiếu: huỷ + tạo bản
    nháp sửa đổi (tên <tên cũ>-1). Trả {da: [{name (bản nháp mới), cu (phiếu vừa huỷ), thuc_nhan_cu, thuc_nhan}], …}."""
    guard_quan_ly()
    dt = _dt(loai)
    ds = _ten(names)
    ly_do = " ".join(str(ly_do or "").split())
    if len(ly_do) < LY_DO_NGAN:
        frappe.throw(_("Nhập lý do huỷ duyệt (ít nhất {0} ký tự) — lý do được ghi lại trên phiếu.").format(LY_DO_NGAN))
    if len(ly_do) > LY_DO_DAI:
        frappe.throw(_("Lý do dài quá {0} ký tự — ghi gọn lại.").format(LY_DO_DAI))
    if dt == DT_NHAT:
        from ns import salaryday

        if not salaryday.may_chu_tinh():
            frappe.throw(_("Phiếu lương công nhật chưa tính ở máy chủ (site chưa migrate bản ns có SalaryDay) — "
                           "chưa huỷ duyệt từ app được."))
    o = O_THUC_NHAN[dt]
    da, bo_qua, loi = [], [], []
    for n in ds:
        doc = _mo(dt, n)
        if doc is None:
            loi.append({"name": n, "loi": _("Không tìm thấy phiếu.")})
            continue
        if cint(doc.docstatus) != 1:
            bo_qua.append({"name": n, "ly_do": _("Đang là nháp — sửa được luôn") if cint(doc.docstatus) == 0
                           else _("Đã huỷ")})
            continue
        if dt == DT_NHAT and (doc.get("status") or "") == "Đã chi trả":
            loi.append({"name": n, "employee": doc.get("employee"),
                        "loi": _("Phiếu ghi Đã chi trả — không huỷ duyệt từ app (tiền đã ra khỏi quỹ).")})
            continue
        cu = flt(doc.get(o))
        ra = {}
        e = _lam(doc, lambda d: ra.update(moi=_huy_de_sua(d, ly_do)))
        if e:
            loi.append({"name": n, "employee": doc.get("employee"), "loi": e})
        else:
            da.append(dict(_tom_tat(ra["moi"]), cu=n, thuc_nhan_cu=cu))
    return {"da": da, "bo_qua": bo_qua, "loi": loi, "ly_do": ly_do,
            "doi_so": [x for x in da if x["thuc_nhan"] != x["thuc_nhan_cu"]]}


@frappe.whitelist(methods=["POST"])
def tinh_lai_gia(names, ghi=0, chenh=None):
    """Tính lại ĐƠN GIÁ trên các phiếu lương KHOÁN nháp đã chọn theo bảng đơn giá hiện tại — chỉ quản trị viên.
    ghi=0: xem trước (không ghi gì). ghi=1 + `chenh` (tổng chênh thực nhận đã thấy ở bản xem trước): ghi; số tính lại
    khác số đã xem thì app sx dừng, không ghi. Trả nguyên kết quả của sx.api.tinhlaigia.tinh_lai."""
    guard_quan_ly()
    _dt("khoan")
    ds = _ten(names)
    try:
        from sx.api.tinhlaigia import tinh_lai
    except ImportError:
        frappe.throw(_("App sx trên máy chủ chưa có chức năng tính lại giá (cần bản D251 trở lên) — cập nhật app sx "
                       "rồi thử lại."))
    return tinh_lai(ds, ghi=bool(cint(ghi)), chenh=chenh)
