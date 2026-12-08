"""Phiếu lương XEM NHANH — chỉ đọc. Port từ app sx: thẻ Phiếu lương (D110) + từng ngày (D234).

Một "view model" chung cho cả hai nguồn lương của RVHG:
  · Công khoán → `SX Phieu Luong` (app sx): các khoản, sản phẩm trong tháng gộp theo mã, TỪNG NGÀY làm những
    gì (số lượng, đơn giá, thành tiền, cộng ngày = lương SP × hệ số + tiền ăn), lỗi phạt.
  · Công nhật → `SalaryDay`: các khoản, bảng chấm công từng ngày (công, thêm giờ), lỗi phạt.

Dùng ở ba chỗ: tab Công & lương của hồ sơ, bảng lương tháng (nút Xem) và trang công nhân tự xem
`/phieuluong`. Cùng MỘT hàm dựng → phòng nhân sự và công nhân nhìn đúng một con số.

Nguyên tắc giữ từ sx: MỌI SỐ TIỀN LẤY NGUYÊN TỪ PHIẾU (controller của sx / Client Script SalaryDay đã tính lúc
lưu), không tính lại — hai nơi tính là hai con số. Ở đây chỉ GỘP dòng để trình bày (cùng mã + cách làm + đơn
giá trong một ngày / cả tháng); tổng sau gộp luôn bằng tổng các dòng gốc.

Đọc mềm (gotcha #22): app ns không đổi schema của SalaryDay / SX Phieu Luong; cột thiếu → .get() ra None.
Quyền: hàm dựng KHÔNG kiểm quyền — người gọi (whitelisted method) kiểm trước: `xem` dưới đây cho phòng nhân
sự (guard), `ns.api.cong_nhan` cho công nhân (khoá về đúng nhân viên của phiên đăng nhập).
"""
import math

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from ns.api import guard
from ns.api.common import F_BAO_HIEM

DT_NHAT = "SalaryDay"
DT_KHOAN = "SX Phieu Luong"
THU = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]

# Bảng lỗi phạt của SalaryDay (bangghiloiphat): ô số là soluong / giatien / thanhtienphat (đã đối chiếu với
# Client Script — xem salaryday.py); ô LÝ DO chưa có trong dump → thử các tên hay gặp rồi mới tới ô chữ đầu tiên.
O_LY_DO_PHAT = ("loi", "loiphat", "tenloi", "tenloiphat", "ly_do", "lydo", "noidung", "noi_dung", "ten",
                "mota", "mo_ta", "diengiai", "dien_giai", "ghichu", "ghi_chu")
KIEU_CHU = ("Data", "Small Text", "Text", "Long Text", "Link", "Select")


def _ngay(v):
    """'YYYY-MM-DD' hoặc None (ô ngày trống / hỏng không làm vỡ cả phiếu)."""
    if not v:
        return None
    try:
        return str(getdate(v))
    except Exception:
        return None


def _thu(ngay):
    try:
        return THU[getdate(ngay).weekday()] if ngay else ""
    except Exception:
        return ""


def _khoan(cap):
    """[(tên, tiền)] → chỉ khoản khác 0, đúng thứ tự trên phiếu giấy (như thẻ sx)."""
    return [{"ten": t, "tien": flt(v)} for t, v in cap if flt(v)]


def _docstatus(doc):
    return cint(doc.get("docstatus"))


def _ten_nv(employee):
    if not employee:
        return ""
    return frappe.db.get_value("Employee", employee, "employee_name") or employee


def _khau_tru(bao_hiem, tien_phat, tong_khau_tru):
    """Mục KHẤU TRỪ của phiếu: bảo hiểm xã hội + các khoản phạt — đúng hai khoản controller sx / Client Script cộng
    vào tổng khấu trừ (tong_khau_tru = tien_phat + bao_hiem). Luôn trả cả hai (kể cả 0 đồng): phiếu giấy luôn có
    dòng khấu trừ, công nhân thấy "BHXH 0 đ" thì biết tháng này không bị trừ chứ không phải phiếu thiếu mục.
    Tổng khấu trừ in trên phiếu lệch hai khoản (phiếu cũ sửa tay) → phần lệch thành "khấu trừ khác" để các dòng luôn
    cộng ra đúng con số trên phiếu — không tự sửa số của phiếu."""
    bh, phat, tong = flt(bao_hiem), flt(tien_phat), flt(tong_khau_tru)
    khac = round(tong - bh - phat)
    return {"bao_hiem": bh, "tien_phat": phat, "khau_tru_khac": float(khac) if abs(khac) >= 1 else 0.0}


def _bhxh_ho_so(employee):
    """Mức trừ bảo hiểm / tháng trên HỒ SƠ (Employee.custom_bảo_hiểm) — màn nhân sự nhắc khi phiếu nháp chưa trừ
    bảo hiểm mà hồ sơ có mức. Site không có field / không có nhân viên → None (không nhắc)."""
    try:
        if not employee or not frappe.get_meta("Employee").has_field(F_BAO_HIEM):
            return None
        v = frappe.db.get_value("Employee", employee, F_BAO_HIEM)
    except Exception:
        return None
    return flt(v) if v not in (None, "") else None


# sx D248 — công nhật được THÊM vào bảng ghi hộp công khoán (SX Settings → "Công nhật thêm vào bảng ghi hộp"): người đó
# có HAI phiếu một tháng (công nhật + khoán) và phiếu khoán của họ sx để bảo hiểm 0 — mức trên hồ sơ đã trừ ở phiếu
# công nhật. Không biết điều này thì phiếu khoán ghi "BHXH 0 đ — tháng này không trừ" (sai với công nhân) và màn nhân
# sự nhắc "hồ sơ có mức mà phiếu chưa trừ" (báo động giả mỗi tháng).
BANG_THEM_GHI_HOP = "SX Cong Nhat Ghi Hop"


def cong_nhat_ghi_hop():
    """Mã nhân viên công nhật được thêm vào bảng ghi hộp (sx D248). Đọc mềm bảng của app sx (gotcha #22): site chưa
    có bảng / lỗi đọc → rỗng (phiếu hiện như trước)."""
    try:
        if not frappe.db.table_exists(BANG_THEM_GHI_HOP):
            return set()
        return {x for x in frappe.get_all(
            BANG_THEM_GHI_HOP, filters={"parenttype": "SX Settings", "parentfield": "them_ghi_hop"},
            pluck="employee", limit_page_length=0, ignore_permissions=True) if x}
    except Exception:
        return set()


def _bh_phieu_nhat(employee, thang, nam):
    """Bảo hiểm trên phiếu CÔNG NHẬT cùng tháng của người đó (phiếu đã duyệt, không có thì nháp mới nhất);
    None = tháng đó chưa có phiếu công nhật."""
    from ns.api.phieu import chon_phieu, phieu_nhat

    try:
        p, _trung = chon_phieu(phieu_nhat(thang, nam, [employee]))
    except Exception:
        return None
    return flt(p.get("baohiem")) if p else None


def _bh_o_phieu_nhat(p):
    """Phiếu khoán `p` có thuộc diện "bảo hiểm trừ ở phiếu công nhật" không → (cờ, số đã trừ ở phiếu công nhật | None).
    Chỉ khi ô Bảo hiểm của phiếu khoán đang 0 và không nhập tay: phiếu có số (nhập tay, hoặc lập trước D248) thì hiện
    đúng số đó như mọi phiếu."""
    if flt(p.get("bao_hiem")) or cint(p.get("bao_hiem_tay")) or not p.get("employee"):
        return False, None
    if p.get("employee") not in cong_nhat_ghi_hop():
        return False, None
    return True, _bh_phieu_nhat(p.get("employee"), cint(p.get("thang")), cint(p.get("nam")))


# ─────────────────────────────────────────────────────────── công khoán ──


def _sp_cua_ngay(ds):
    """Dòng sản phẩm của MỘT ngày (D234): sản phẩm trước (giữ thứ tự ghi), làm theo giờ sau, giá cao trước."""
    return sorted(ds, key=lambda g: (1, -g["don_gia"]) if g.get("theo_gio") else (0, 0))


def xem_khoan(p):
    """SX Phieu Luong → view model. Cùng cách gộp với `sx.api.luong.chi_tiet` (D225 làm theo giờ, D233 mỗi mức giờ
    một dòng, D234 từng ngày)."""
    sp, gio_ngay, sp_ngay = {}, {}, {}
    for r in p.get("chi_tiet") or []:
        ngay = _ngay(r.get("ngay"))
        if cint(r.get("theo_gio")):
            # D225: làm theo giờ — gộp theo đơn giá / giờ, số lượng là số GIỜ
            k = ("", "gio", flt(r.get("don_gia")))
            moi = {"ten": _("Làm theo giờ"), "cach_lam": "", "theo_gio": True, "don_gia": flt(r.get("don_gia")),
                   "so_luong": 0.0, "thanh_tien": 0.0}
            sl = flt(r.get("so_gio"))
            gio_ngay[ngay] = gio_ngay.get(ngay, 0.0) + sl
        else:
            k = (r.get("san_pham") or "", r.get("cach_lam") or "", flt(r.get("don_gia")))
            moi = {"ten": r.get("ten_san_pham") or r.get("san_pham") or "", "cach_lam": r.get("cach_lam") or "",
                   "theo_gio": False, "don_gia": flt(r.get("don_gia")), "so_luong": 0, "thanh_tien": 0.0}
            sl = cint(r.get("so_luong"))
        # Cả tháng và từng ngày — mỗi bảng một bản riêng (dict(moi)), không cộng hai lần vào cùng một dòng
        for bang in (sp, sp_ngay.setdefault(ngay, {})):
            g = bang.setdefault(k, dict(moi))
            g["so_luong"] += sl
            g["thanh_tien"] += flt(r.get("thanh_tien"))

    ngay = []
    for r in sorted(p.get("dong") or [], key=lambda r: _ngay(r.get("ngay")) or ""):
        d = _ngay(r.get("ngay"))
        ngay.append({
            "ngay": d, "thu": r.get("thu") or _thu(d), "an_ca": cint(r.get("an_ca")), "an_dem": cint(r.get("an_dem")),
            "tien_an": flt(r.get("tien_an")), "luong_sp": flt(r.get("luong_sp")), "he_so": flt(r.get("he_so")),
            "so_gio": gio_ngay.get(d, 0.0), "thu_nhap": flt(r.get("thu_nhap_ngay")),
            "sp": _sp_cua_ngay(list(sp_ngay.get(d, {}).values())),
        })
    cong = [
        (_("Lương sản phẩm"), p.get("luong_san_pham")), (_("Tiền ăn ca + ăn đêm"), p.get("tien_an")),
        (_("Chuyên cần"), p.get("chuyen_can")), (_("Hỗ trợ ngày công"), p.get("ho_tro_ngay_cong")),
        (_("Thưởng thâm niên"), p.get("thuong_tham_nien")), (_("Hỗ trợ khác"), p.get("ho_tro")),
    ]
    tru = [(_("Bảo hiểm xã hội"), p.get("bao_hiem")), (_("Các khoản phạt"), p.get("tien_phat"))]
    bh_o_nhat, bh_nhat = _bh_o_phieu_nhat(p)
    return {
        "loai": "khoan", "loai_ten": _("Lương công khoán"), "doctype": DT_KHOAN, "name": p.name,
        "employee": p.get("employee"), "ten": p.get("ten_nhan_vien") or _ten_nv(p.get("employee")),
        "thang": cint(p.get("thang")), "nam": cint(p.get("nam")),
        "docstatus": _docstatus(p), "da_duyet": _docstatus(p) == 1, "trang_thai": p.get("trang_thai") or "",
        "ngay_cong": flt(p.get("ngay_cong")), "ngay_san_xuat": flt(p.get("ngay_san_xuat")),
        "cong": _khoan(cong), "tru": _khoan(tru),
        **_khau_tru(p.get("bao_hiem"), p.get("tien_phat"), p.get("tong_khau_tru")),
        "bhxh_ho_so": _bhxh_ho_so(p.get("employee")),
        # sx D248: bảo hiểm của người này trừ ở phiếu công nhật — kèm số phiếu công nhật cùng tháng đã trừ (None =
        # chưa có phiếu công nhật) để màn hình ghi đúng, và màn nhân sự chỉ nhắc khi CHƯA phiếu nào trừ.
        "bh_o_phieu_nhat": bh_o_nhat, "bh_phieu_nhat": bh_nhat,
        "tong_tien": flt(p.get("tong_tien")), "tong_khau_tru": flt(p.get("tong_khau_tru")),
        "thuc_nhan": flt(p.get("luong_thuc_nhan")),
        "san_pham": sorted(sp.values(), key=lambda g: -g["thanh_tien"]),
        "ngay": ngay,
        "phat": [{"ly_do": r.get("ly_do") or "", "so_luong": flt(r.get("so_luong")),
                  "gia_tien": flt(r.get("gia_tien")), "tien": flt(r.get("thanh_tien"))}
                 for r in p.get("phat") or []],
        "ghi_chu": p.get("ghi_chu") or "",
        # Dòng sản phẩm 0 đồng = chưa có đơn giá (sx D99: phiếu còn dòng này thì chưa duyệt được)
        "chua_gia": sum(1 for g in sp.values() if not g["theo_gio"] and not flt(g["don_gia"])),
    }


# ─────────────────────────────────────────────────────────── công nhật ──


def _o_ly_do(doc, fieldname):
    """Ô chữ đầu tiên của bảng con (theo thứ tự meta) — dự phòng khi không trúng tên nào trong O_LY_DO_PHAT."""
    try:
        con = doc.meta.get_field(fieldname).options
        return [df.fieldname for df in frappe.get_meta(con).fields if df.fieldtype in KIEU_CHU]
    except Exception:
        return []


def _ly_do_phat(r, du_phong):
    for f in O_LY_DO_PHAT + tuple(du_phong):
        v = r.get(f)
        if v not in (None, ""):
            return str(v)
    return ""


def _tien_ngay(p):
    """ns.salaryday.tien_tung_ngay lấy LÚC CẦN. Lỗi / chưa có hàm (tiến trình chưa restart sau git pull) → None:
    phiếu vẫn hiện đủ, chỉ thiếu tiền ước tính từng ngày."""
    try:
        from ns import salaryday

        ham = getattr(salaryday, "tien_tung_ngay", None)
        return ham(p) if ham else None
    except Exception:
        return None


def _lam_tron_giu_tong(ds):
    """Làm tròn từng số về đồng mà TỔNG các số đã làm tròn = tổng làm tròn (phần lẻ lớn nhất được +1): công nhân
    cộng tay tiền các ngày ra đúng con số "Cộng các ngày"."""
    san = [math.floor(x) for x in ds]
    du = round(sum(ds)) - sum(san)
    for i in sorted(range(len(ds)), key=lambda i: ds[i] - san[i], reverse=True)[:max(0, du)]:
        san[i] += 1
    return san


def xem_nhat(p):
    """SalaryDay → view model. Các khoản cộng đúng như Client Script tính `tongtien`:
    lương ngày công + lương làm thêm + ăn ca + chuyên cần + hỗ trợ ngày công + hỗ trợ + thưởng khác + thâm niên;
    khấu trừ = bảo hiểm + tiền phạt. Ngày công / làm thêm đọc từ phiếu (Chủ nhật, 1-1, Bình Dương… Client Script
    đã xử lý) — bảng ngày chỉ là bảng chấm công gốc, không suy ra tiền từng ngày."""
    cong = [
        (_("Lương ngày công"), p.get("luongngaycong")), (_("Lương làm thêm"), p.get("luonglamthem")),
        (_("Tiền ăn ca"), p.get("anca")), (_("Chuyên cần"), p.get("chuyencan")),
        (_("Hỗ trợ ngày công"), p.get("hotrongaycong")), (_("Hỗ trợ"), p.get("hotro")),
        (_("Thưởng khác"), p.get("thuongkhac")), (_("Thưởng thâm niên"), p.get("thuongthamnien")),
    ]
    tru = [(_("Bảo hiểm xã hội"), p.get("baohiem")), (_("Các khoản phạt"), p.get("tienphat"))]
    # Tiền TỪNG NGÀY (ước tính, yêu cầu 30/11/2026): phiếu công nhật chỉ lưu tiền cả tháng → tách bằng ĐÚNG công thức
    # tháng (ns.salaryday.tien_tung_ngay — Σ các ngày = lương ngày công + làm thêm + ăn ca của công thức). Phiếu khác
    # số đó (chưa tính lại theo chấm công mới / sửa tay) → uoc_tinh.khop = False, màn hình nói rõ số trên phiếu mới là
    # số được trả.
    rows = p.get("chamcong") or []
    tn = _tien_ngay(p)
    tien = _lam_tron_giu_tong([x["tong"] for x in tn["ngay"]]) if tn else [None] * len(rows)
    ngay = []
    for i, r in sorted(enumerate(rows), key=lambda x: _ngay(x[1].get("ngaycc")) or ""):
        d = _ngay(r.get("ngaycc"))
        x = {"ngay": d, "thu": _thu(d), "cong": flt(r.get("congngay")), "them_gio": flt(r.get("themgio"))}
        if tn:
            t = tn["ngay"][i]
            x.update(tien=tien[i], tien_cong=round(t["luong"]), tien_them=round(t["lam_them"]), tien_an=round(t["an"]),
                     he_so=t["he_so"])
        ngay.append(x)
    ba_khoan = flt(p.get("luongngaycong")) + flt(p.get("luonglamthem")) + flt(p.get("anca"))
    uoc_tinh = None if not tn else {
        "tong": round(tn["tong"]), "phieu": round(ba_khoan), "khop": abs(tn["tong"] - ba_khoan) < 2,
        "don_gia_cong": round(tn["don_gia_cong"]), "he_so_le": tn["he_so_le"], "gio_chuan": tn["gio_chuan"],
        "gio_them": round(tn["don_gia_cong"] / tn["gio_chuan"] * tn["he_so_le"]), "an_ca": tn["an_ca"],
        "an_dem": tn["an_dem"], "binh_duong": tn["binh_duong"], "gio_an_dem": tn.get("gio_an_dem") or 3,
    }
    du_phong = _o_ly_do(p, "bangghiloiphat") if p.get("bangghiloiphat") else []
    return {
        "loai": "nhat", "loai_ten": _("Lương công nhật"), "doctype": DT_NHAT, "name": p.name,
        "employee": p.get("employee"), "ten": p.get("employee_name") or _ten_nv(p.get("employee")),
        "thang": cint(p.get("month")), "nam": cint(p.get("year")),
        "docstatus": _docstatus(p), "da_duyet": _docstatus(p) == 1, "trang_thai": p.get("status") or "",
        "ngay_cong": flt(p.get("congngay")), "ngay_san_xuat": flt(p.get("ngaysanxuat")),
        "lam_them": flt(p.get("lamthem")), "luong_co_ban": flt(p.get("luongcoban")),
        "cong": _khoan(cong), "tru": _khoan(tru),
        **_khau_tru(p.get("baohiem"), p.get("tienphat"), p.get("tongkhautru")),
        "bhxh_ho_so": _bhxh_ho_so(p.get("employee")),
        "tong_tien": flt(p.get("tongtien")), "tong_khau_tru": flt(p.get("tongkhautru")),
        "thuc_nhan": flt(p.get("luongthucnhan")),
        "chuyen_khoan": flt(p.get("luongck")),
        "san_pham": [],
        "ngay": ngay,
        "uoc_tinh": uoc_tinh,
        "phat": [{"ly_do": _ly_do_phat(r, du_phong), "so_luong": flt(r.get("soluong")),
                  "gia_tien": flt(r.get("giatien")), "tien": flt(r.get("thanhtienphat"))}
                 for r in p.get("bangghiloiphat") or []],
        "ghi_chu": p.get("ghichu") or p.get("ghi_chu") or "",
        "chua_gia": 0,
    }


# ─────────────────────────────────────────────────────────────── chung ──


def xem_doc(doc):
    """Document SalaryDay / SX Phieu Luong → view model (không kiểm quyền — người gọi kiểm)."""
    return xem_khoan(doc) if doc.doctype == DT_KHOAN else xem_nhat(doc)


def lay_doc(doctype, name):
    """Mở một phiếu lương sau khi người gọi đã kiểm quyền. Chỉ nhận đúng hai DocType lương."""
    if doctype not in (DT_NHAT, DT_KHOAN):
        frappe.throw(_("Không phải phiếu lương: {0}").format(doctype))
    if not frappe.db.table_exists(doctype):
        frappe.throw(_("Site chưa có bảng {0}.").format(doctype))
    if not name or not frappe.db.exists(doctype, name):
        frappe.throw(_("Không tìm thấy phiếu {0}.").format(name or ""), frappe.DoesNotExistError)
    return frappe.get_doc(doctype, name)


@frappe.whitelist()
def xem(doctype, name):
    """Phòng nhân sự xem một phiếu (bảng lương tháng → Xem). Đọc sau guard, bỏ qua quyền DocType
    (SX Phieu Luong chỉ mở cho SX Quan Ly — SPEC §4)."""
    guard()
    return xem_doc(lay_doc(doctype, name))
