"""In phiếu lương công nhật + công khoán (yêu cầu 01/12/2026: "thêm chức năng in phiếu lương công nhật và công khoán —
mẫu tự thiết kế sao cho chuyên nghiệp nhất có thể"). Trang /inphieuluong (ns/www/inphieuluong.*) dựng từ đây.

Số liệu lấy từ CÙNG view-model công nhân thấy ở /phieuluong và phòng nhân sự thấy ở /ns (ns.api.phieu_luong.xem_doc) —
in ra không thể khác số trên màn hình. Ở đây chỉ định dạng: số tiền kiểu Việt (6.950.000), số tiền bằng chữ, dòng
giải thích từng khoản, bảng sản lượng khoán (đối chiếu phần phụ trội Chủ nhật / ngày lễ để cộng ra đúng lương sản phẩm),
bảng từng ngày (khổ A4). Phiếu nháp ghi TẠM TÍNH.

Phiếu KHOÁN (yêu cầu 03/12/2026: "phần sản lượng theo ngày cần in chi tiết ngày đó làm những sản phẩm gì, số lượng bao
nhiêu; toàn bộ phiếu lương cần thể hiện nội dung như khi công nhân vào xem phiếu lương trên web"): bản in mang ĐÚNG các
mục của thẻ phiếu lương trên web (public/ns/components/phieu_luong.js) — khấu trừ luôn đủ dòng bảo hiểm + phạt + từng
lỗi, lịch thu nhập từng ngày, sản phẩm trong tháng, TỪNG NGÀY từng sản phẩm (số lượng × đơn giá = thành tiền, cộng
ngày). Sửa mục nào ở thẻ web thì sửa cả ở đây.
"""
import calendar
from datetime import date, timedelta

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from ns.api.phieu_luong import xem_doc

CHU_SO = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
DON_VI = ("", " nghìn", " triệu", " tỷ", " nghìn tỷ", " triệu tỷ")
# Địa chỉ in trên đầu phiếu lương (chủ xưởng đọc 03/12/2026). Công ty chuyển địa chỉ: site_config `ns_in_dia_chi`.
DIA_CHI_CONG_TY = "Đường An Lưu, Cụm công nghiệp Cẩm Thượng, phường Thành Đông, thành phố Hải Phòng"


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
    """Tên, MST, điện thoại, logo của công ty mặc định — thiếu gì bỏ đó. site_config ns_in_ten_cong_ty ghi đè tên in
    trên phiếu (vd tên đầy đủ "Công ty Cổ phần Hoàng Giang" khi tên Company trên site viết tắt). ĐỊA CHỈ là dòng cố
    định DIA_CHI_CONG_TY (03/12/2026 — không lấy Address của Company nữa: địa chỉ trên site ghi theo tên cũ trước sáp
    nhập); site_config ns_in_dia_chi ghi đè."""
    from ns.api import common

    ra = {"ten": "", "dia_chi": frappe.conf.get("ns_in_dia_chi") or DIA_CHI_CONG_TY, "mst": "", "dien_thoai": "",
          "logo": ""}
    try:
        ten = common.company_mac_dinh()
        if ten:
            c = frappe.db.get_value("Company", ten, ["company_name", "tax_id", "phone_no", "company_logo"],
                                    as_dict=True) or {}
            ra.update(ten=c.get("company_name") or ten, mst=c.get("tax_id") or "", dien_thoai=c.get("phone_no") or "",
                      logo=c.get("company_logo") or "")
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


def _khau_tru_khoan(vm):
    """Mục KHẤU TRỪ của phiếu khoán — đúng các dòng công nhân thấy trên web (khauTruHtml): bảo hiểm xã hội và các khoản
    phạt LUÔN có (0 đồng kèm lời giải thích — công nhân biết tháng này không bị trừ chứ không phải phiếu thiếu mục),
    từng lỗi phạt một dòng con (số lần × mức phạt), phần chênh so với tổng khấu trừ trên phiếu (nếu có)."""
    bh, tp, khac = flt(vm.get("bao_hiem")), flt(vm.get("tien_phat")), flt(vm.get("khau_tru_khac"))
    phat = vm.get("phat") or []
    if bh:
        chu_bh = ""
    elif not vm.get("bh_o_phieu_nhat"):
        chu_bh = "Tháng này không trừ"
    else:
        # sx D248: công nhật được thêm vào bảng ghi hộp — bảo hiểm trừ ở phiếu công nhật; ghi số đã trừ nếu đã có phiếu
        da_tru = flt(vm.get("bh_phieu_nhat"))
        chu_bh = f"Đã trừ {dong(da_tru)} đ ở phiếu lương công nhật" if da_tru > 0 else "Trừ ở phiếu lương công nhật"
    ra = [{"ten": "Bảo hiểm xã hội", "tien": dong(bh), "chu": chu_bh},
          {"ten": "Các khoản phạt", "tien": dong(tp), "chu": "" if phat else "Không có lỗi phạt"}]
    for x in phat:
        ra.append({"ten": x.get("ly_do") or "Lỗi phạt", "tien": dong(x.get("tien")), "con": True,
                   "chu": f"{so(x.get('so_luong'))} × {dong(x.get('gia_tien'))} đ" if flt(x.get("so_luong")) else ""})
    if khac:
        ra.append({"ten": "Khấu trừ khác", "tien": dong(khac),
                   "chu": "Phần chênh giữa tổng khấu trừ trên phiếu và các khoản trên"})
    return ra


def _suat(ten, n):
    """Chấm ăn của một ngày: 1 suất → "ăn ca"; dòng ghi gộp cả tháng (sx D249) nhiều suất → "ăn ca ×26"."""
    n = cint(n)
    return "" if n <= 0 else ten if n == 1 else f"{ten} ×{n}"


def _thieu_gia(g):
    return not g.get("theo_gio") and not flt(g.get("don_gia"))


def _ngay_khoan(r):
    """Một ngày của phiếu khoán như bảng Từng ngày trên web (veNgayKhoan): ngày · thứ · chấm ăn, MỖI SẢN PHẨM MỘT DÒNG
    (số lượng, đơn giá, thành tiền; làm theo giờ: số giờ × đơn giá / giờ), rồi cộng ngày = thu nhập ngày của phiếu —
    có hệ số (Chủ nhật / ngày lễ) hay tiền ăn thì ghi phép tính: lương SP × hệ số + tiền ăn."""
    he_so = flt(r.get("he_so"))
    phep = []
    if he_so > 1 or flt(r.get("tien_an")):
        if flt(r.get("luong_sp")):
            phep.append(f"lương SP {dong(r['luong_sp'])}" + (f" × {so(he_so)}" if he_so > 1 else ""))
        if flt(r.get("tien_an")):
            phep.append(f"tiền ăn {dong(r['tien_an'])}")
    return {
        "ngay": _ngay_vn(r.get("ngay")), "thu": r.get("thu") or "", "he_so": he_so > 1,
        "le": he_so > 1 and r.get("thu") != "Chủ nhật",
        "an": " · ".join(x for x in (_suat("ăn ca", r.get("an_ca")), _suat("ăn đêm", r.get("an_dem"))) if x),
        "sp": [{"ten": g.get("ten") or "", "cach_lam": g.get("cach_lam") or "", "chua_gia": _thieu_gia(g),
                "so_luong": f"{so(g['so_luong'])} giờ" if g.get("theo_gio") else dong(g["so_luong"]),
                # đơn giá để trơn như bảng trên web (chữ "giờ" đã nằm ở cột số lượng) — cột hẹp, thêm "/giờ" là tràn
                "don_gia": dong(g["don_gia"]), "thanh_tien": dong(g["thanh_tien"])} for g in r.get("sp") or []],
        "phep_tinh": " + ".join(phep), "thu_nhap": dong(r.get("thu_nhap")),
    }


def _lich_khoan(vm):
    """Lịch thu nhập từng ngày của phiếu khoán (Thứ 2 → Chủ nhật) như lịch trên web (lichHtml): mỗi ô một ngày của
    tháng, ngày có dòng ghi THU NHẬP NGÀY của phiếu (số đủ — giấy rộng, không viết gọn "312,5k" như ô điện thoại). Ngày
    lệch tháng (kỳ lương vắt tháng) vẫn có ô, nới tối đa 40 ngày. Trả các tuần, mỗi tuần 7 ô (None = ô trống)."""
    theo = {}
    for r in vm.get("ngay") or []:
        try:
            theo[date.fromisoformat(str(r.get("ngay"))[:10])] = r
        except ValueError:
            continue
    try:
        tu = date(vm["nam"], vm["thang"], 1)
        den = date(vm["nam"], vm["thang"], calendar.monthrange(vm["nam"], vm["thang"])[1])
    except (ValueError, TypeError, calendar.IllegalMonthError):
        return []
    if not theo:
        return []
    for d in theo:
        if d < tu and (tu - d).days <= 40:
            tu = d
        if d > den and (d - den).days <= 40:
            den = d
    o = [None] * tu.weekday()
    d = tu
    while d <= den:
        r = theo.get(d)
        thieu = bool(r) and any(_thieu_gia(g) for g in r.get("sp") or [])
        o.append({"so": str(d.day) if d.month == vm["thang"] else f"{d.day}/{d.month}",
                  "cn": d.weekday() == 6 or (bool(r) and flt(r.get("he_so")) > 1),
                  "tien": "" if not r else "⚠" if thieu and not flt(r.get("thu_nhap")) else dong(r.get("thu_nhap")),
                  "canh": thieu})
        d += timedelta(days=1)
    o += [None] * (-len(o) % 7)
    return [o[i:i + 7] for i in range(0, len(o), 7)]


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
    # Khoán: đủ dòng như thẻ web (bảo hiểm + phạt luôn có, từng lỗi một dòng). Công nhật: các khoản khác 0, lý do phạt
    # gộp một dòng (mẫu 01/12/2026 — khổ A5 hai phiếu một trang không đủ chỗ cho dòng 0 đồng).
    khau_tru = _khau_tru_khoan(vm) if not nhat else [
        {"ten": x["ten"], "chu": ly_do_phat if x["ten"] == "Các khoản phạt" else "", "tien": dong(x["tien"])}
        for x in vm["tru"]]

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

    # Từng ngày (khổ A4): công nhật — công / giờ làm thêm; khoán — từng sản phẩm của ngày + cộng ngày (như web)
    ngay = []
    for r in vm.get("ngay") or []:
        if nhat:
            ngay.append({"ngay": _ngay_vn(r["ngay"]), "thu": r.get("thu") or "", "cong": so(r["cong"]) if r["cong"] else "",
                         "them": so(r["them_gio"]) if r["them_gio"] else "", "he_so": bool(r.get("he_so"))})
        else:
            ngay.append(_ngay_khoan(r))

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
        "tien_an": dong(doc.get("tien_an")) if not nhat and flt(doc.get("tien_an")) else "",
        "cong_san_luong": dong(sum(flt(g["thanh_tien"]) for g in vm["san_pham"])) if not nhat else "",
        "ngay": ngay, "ghi_chu": vm.get("ghi_chu") or "",
        "lich": _lich_khoan(vm) if not nhat else [], "chua_gia": cint(vm.get("chua_gia")),
        # Khoán khổ A4: có sản lượng thì in tờ BẢNG KÊ SẢN LƯỢNG kèm theo (bảng tháng + từng ngày từng sản phẩm)
        "ke": bool(not nhat and (san_pham or ngay)),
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
