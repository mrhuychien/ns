"""In phiếu lương công nhật + công khoán (yêu cầu 01/12/2026: "thêm chức năng in phiếu lương công nhật và công khoán —
mẫu tự thiết kế sao cho chuyên nghiệp nhất có thể"). Trang /inphieuluong (ns/www/inphieuluong.*) dựng từ đây.

Số liệu lấy từ CÙNG view-model công nhân thấy ở /phieuluong và phòng nhân sự thấy ở /ns (ns.api.phieu_luong.xem_doc) —
in ra không thể khác số trên màn hình. Ở đây chỉ định dạng: số tiền kiểu Việt (6.950.000), số tiền bằng chữ, dòng
giải thích từng khoản, bảng sản lượng khoán (đối chiếu phần phụ trội Chủ nhật / ngày lễ để cộng ra đúng lương sản phẩm),
bảng từng ngày (khổ A4). Phiếu nháp ghi TẠM TÍNH.
"""
import frappe
from frappe import _
from frappe.utils import flt, now_datetime

from ns.api.phieu_luong import xem_doc

CHU_SO = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
DON_VI = ("", " nghìn", " triệu", " tỷ", " nghìn tỷ", " triệu tỷ")


def _doc_ba_so(n, day_du):
    """Đọc một nhóm 3 chữ số (0..999). day_du: nhóm không đứng đầu → đọc cả "không trăm", "lẻ"."""
    tram, chuc, dv = n // 100, n // 10 % 10, n % 10
    ra = []
    if tram or day_du:
        ra.append(f"{CHU_SO[tram]} trăm")
    if chuc == 0:
        if dv and (tram or day_du):
            ra.append("lẻ")
    elif chuc == 1:
        ra.append("mười")
    else:
        ra.append(f"{CHU_SO[chuc]} mươi")
    if dv:
        if dv == 1 and chuc >= 2:
            ra.append("mốt")
        elif dv == 5 and chuc >= 1:
            ra.append("lăm")
        else:
            ra.append(CHU_SO[dv])
    return " ".join(ra)


def doc_so(so_tien):
    """Số tiền bằng chữ: 6950000 → "Sáu triệu chín trăm năm mươi nghìn đồng" (làm tròn tới đồng; âm → "Âm …")."""
    n = int(round(flt(so_tien)))
    am, n = n < 0, abs(n)
    if n == 0:
        return "Không đồng"
    nhom = []
    while n:
        nhom.append(n % 1000)
        n //= 1000
    if len(nhom) > len(DON_VI):
        return f"{so_tien} đồng"
    phan = []
    for i in range(len(nhom) - 1, -1, -1):
        g = nhom[i]
        if g == 0:
            continue
        phan.append(_doc_ba_so(g, day_du=i < len(nhom) - 1) + DON_VI[i])
    chu = " ".join(phan) + " đồng"
    if am:
        chu = "âm " + chu
    return chu[0].upper() + chu[1:]


def dong(v):
    """6950000 → "6.950.000"; âm giữ dấu."""
    n = int(round(flt(v)))
    return ("-" if n < 0 else "") + f"{abs(n):,}".replace(",", ".")


def so(v):
    """Số công / giờ: 24 → "24", 1.5 → "1,5", 2.25 → "2,25"."""
    f = flt(v)
    if f == int(f):
        return str(int(f))
    return f"{f:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _ngay_vn(d):
    if not d:
        return ""
    s = str(d)[:10]
    return f"{s[8:10]}/{s[5:7]}" if len(s) == 10 else s


def cong_ty():
    """Tên, địa chỉ, MST, điện thoại, logo của công ty mặc định — thiếu gì bỏ đó. site_config ns_in_ten_cong_ty ghi đè
    tên in trên phiếu (vd tên đầy đủ "Công ty Cổ phần Hoàng Giang" khi tên Company trên site viết tắt)."""
    from ns.api import common

    ra = {"ten": "", "dia_chi": "", "mst": "", "dien_thoai": "", "logo": ""}
    try:
        ten = common.company_mac_dinh()
        if ten:
            c = frappe.db.get_value("Company", ten, ["company_name", "tax_id", "phone_no", "company_logo"],
                                    as_dict=True) or {}
            ra.update(ten=c.get("company_name") or ten, mst=c.get("tax_id") or "", dien_thoai=c.get("phone_no") or "",
                      logo=c.get("company_logo") or "")
            dc = frappe.get_all("Dynamic Link", filters={"link_doctype": "Company", "link_name": ten,
                                                         "parenttype": "Address"}, pluck="parent", limit_page_length=1)
            if dc:
                a = frappe.db.get_value("Address", dc[0], ["address_line1", "address_line2", "city"], as_dict=True) or {}
                ra["dia_chi"] = ", ".join(x for x in (a.get("address_line1"), a.get("address_line2"), a.get("city")) if x)
    except Exception:
        pass
    if frappe.conf.get("ns_in_ten_cong_ty"):
        ra["ten"] = frappe.conf.get("ns_in_ten_cong_ty")
    return ra


def _nhan_vien(employee):
    try:
        return frappe.db.get_value("Employee", employee, ["department", "designation", "bank_ac_no", "bank_name"],
                                   as_dict=True) or {}
    except Exception:
        return {}


def phieu_in(doc):
    """Document SalaryDay / SX Phieu Luong → dữ liệu một phiếu in (chuỗi đã định dạng; template chỉ việc đặt vào)."""
    vm = xem_doc(doc)
    nhat = vm["loai"] == "nhat"
    nv = _nhan_vien(vm["employee"])
    bo_phan = (doc.get("department") if nhat else None) or nv.get("department") or ""

    # Thu nhập: đúng các khoản view-model (khoản 0 đồng đã bỏ) + một dòng giải thích ngắn
    giai_thich = {}
    if nhat:
        giai_thich = {"Lương ngày công": f"{so(vm['ngay_cong'])} công", "Lương làm thêm": f"{so(vm['lam_them'])} công",
                      "Hỗ trợ": "Trách nhiệm / độc hại / xăng xe"}
    else:
        giai_thich = {"Lương sản phẩm": "Theo bảng sản lượng"}
    thu_nhap = [{"ten": x["ten"], "chu": giai_thich.get(x["ten"], ""), "tien": dong(x["tien"])} for x in vm["cong"]]
    ly_do_phat = "; ".join(f"{p['ly_do']}{' ×' + so(p['so_luong']) if flt(p['so_luong']) > 1 else ''}"
                           for p in vm.get("phat") or [] if p.get("ly_do"))
    khau_tru = [{"ten": x["ten"], "chu": ly_do_phat if x["ten"] == "Các khoản phạt" else "", "tien": dong(x["tien"])}
                for x in vm["tru"]]
    # sx D248: phiếu khoán của công nhật được thêm vào bảng ghi hộp — bảo hiểm trừ ở phiếu công nhật. Bản in ghi rõ
    # một dòng 0 đồng (kèm số đã trừ nếu phiếu công nhật đã có) để công nhân cầm hai phiếu không tưởng bị sót / bị trừ đôi.
    if vm.get("bh_o_phieu_nhat"):
        da_tru = flt(vm.get("bh_phieu_nhat"))
        khau_tru.insert(0, {"ten": "Bảo hiểm xã hội", "tien": dong(0),
                            "chu": (f"Đã trừ {dong(da_tru)} đ ở phiếu lương công nhật" if da_tru > 0
                                    else "Trừ ở phiếu lương công nhật")})

    if nhat:
        chi_so = [("Ngày sản xuất", so(vm["ngay_san_xuat"]) if flt(vm["ngay_san_xuat"]) else "—"),
                  ("Ngày công", so(vm["ngay_cong"])), ("Làm thêm (công)", so(vm["lam_them"])),
                  ("Lương cơ bản", dong(vm["luong_co_ban"]) if flt(vm["luong_co_ban"]) else "—")]
    else:
        so_ma = sum(1 for g in vm["san_pham"] if not g.get("theo_gio"))
        chi_so = [("Ngày sản xuất", so(vm["ngay_san_xuat"]) if flt(vm["ngay_san_xuat"]) else "—"),
                  ("Ngày công", so(vm["ngay_cong"])), ("Số mã hàng", str(so_ma)),
                  ("Lương sản phẩm", dong(doc.get("luong_san_pham")))]

    # Khoán: bảng sản lượng cả tháng. Thành tiền các dòng là giá gốc; ngày Chủ nhật / ngày lễ nhân hệ số → phần
    # chênh ghi riêng một dòng để cộng ra ĐÚNG lương sản phẩm trên phiếu.
    san_pham, phu_troi = [], 0.0
    if not nhat:
        for g in vm["san_pham"]:
            san_pham.append({"ten": g["ten"], "cach_lam": g.get("cach_lam") or "",
                             "so_luong": (f"{so(g['so_luong'])} giờ" if g.get("theo_gio") else dong(g["so_luong"])),
                             "don_gia": dong(g["don_gia"]) + ("/giờ" if g.get("theo_gio") else ""),
                             "thanh_tien": dong(g["thanh_tien"]), "chua_gia": not g.get("theo_gio")
                             and not flt(g["don_gia"])})
        phu_troi = flt(doc.get("luong_san_pham")) - sum(flt(g["thanh_tien"]) for g in vm["san_pham"])

    # Từng ngày (khổ A4): công nhật — công / giờ làm thêm; khoán — ăn ca, lương SP, hệ số, thu nhập ngày
    ngay = []
    for r in vm.get("ngay") or []:
        if nhat:
            ngay.append({"ngay": _ngay_vn(r["ngay"]), "thu": r.get("thu") or "", "cong": so(r["cong"]) if r["cong"] else "",
                         "them": so(r["them_gio"]) if r["them_gio"] else "", "he_so": bool(r.get("he_so"))})
        else:
            ngay.append({"ngay": _ngay_vn(r["ngay"]), "thu": r.get("thu") or "",
                         "an": " + ".join(x for x in ("ca" if r["an_ca"] else "", "đêm" if r["an_dem"] else "") if x),
                         "luong_sp": dong(r["luong_sp"]) if r["luong_sp"] else "",
                         "he_so": bool(flt(r["he_so"]) > 1), "thu_nhap": dong(r["thu_nhap"]) if r["thu_nhap"] else ""})

    ck = flt(vm.get("chuyen_khoan")) if nhat else 0.0
    stk = (doc.get("taikhoan") if nhat else None) or nv.get("bank_ac_no") or ""
    ngan_hang = (doc.get("nganhang") if nhat else None) or nv.get("bank_name") or ""
    return {
        "name": vm["name"], "loai": vm["loai"], "loai_ten": vm["loai_ten"], "thang": vm["thang"], "nam": vm["nam"],
        "tam_tinh": not vm["da_duyet"], "trang_thai": "Đã duyệt" if vm["da_duyet"] else "Tạm tính",
        "ten": vm["ten"] or vm["employee"], "employee": vm["employee"], "bo_phan": bo_phan,
        "chuc_danh": nv.get("designation") or "", "chi_so": chi_so,
        "thu_nhap": thu_nhap, "khau_tru": khau_tru, "tong_thu_nhap": dong(vm["tong_tien"]),
        "tong_khau_tru": dong(vm["tong_khau_tru"]), "thuc_nhan": dong(vm["thuc_nhan"]),
        "bang_chu": doc_so(vm["thuc_nhan"]),
        "chuyen_khoan": dong(ck) if ck > 0 else "", "tien_mat": dong(flt(vm["thuc_nhan"]) - ck) if ck > 0 else "",
        "stk": stk, "ngan_hang": ngan_hang, "chu_tk": (doc.get("chutaikhoan") if nhat else None) or "",
        "san_pham": san_pham, "phu_troi": dong(phu_troi) if abs(phu_troi) >= 1 else "",
        "luong_sp": dong(doc.get("luong_san_pham")) if not nhat else "",
        "cong_san_luong": dong(sum(flt(g["thanh_tien"]) for g in vm["san_pham"])) if not nhat else "",
        "ngay": ngay, "ghi_chu": vm.get("ghi_chu") or "",
    }


def du_lieu_in(loai, names, kho="a4"):
    """Mọi thứ trang in cần. Người gọi đã kiểm quyền. Phiếu không có / sai loại → ghi vào `thieu`, không vỡ cả trang."""
    from ns.api.phieu_luong import lay_doc
    from ns.api.xu_ly_luong import LOAI, TOI_DA, _ten

    dt = LOAI.get(loai)
    if not dt:
        frappe.throw(_("Loại lương phải là nhat hoặc khoan."))
    ds = _ten(names)[:TOI_DA]
    phieu, thieu = [], []
    for n in ds:
        try:
            phieu.append(phieu_in(lay_doc(dt, n)))
        except frappe.DoesNotExistError:
            thieu.append(n)
    return {"phieu": phieu, "thieu": thieu, "kho": "a5" if kho == "a5" else "a4", "cong_ty": cong_ty(),
            "so_tam_tinh": sum(1 for p in phieu if p["tam_tinh"]), "loai": loai,
            "ngay_in": now_datetime().strftime("%d/%m/%Y %H:%M"), "so_phieu": len(phieu)}
