"""P1 (§7) — tính lại SalaryDay phía server.

Port Y NGUYÊN Client Script `SalaryDay` (công thức đã được kế toán xác nhận), kể cả
ngoại lệ theo mã nhân viên và hằng số. KHÔNG "sửa cho hợp lý", KHÔNG gộp,
KHÔNG đổi thứ tự điều kiện. Chỗ nào trông lạ: giữ nguyên + ghi chú
`# chép từ Client Script, giữ nguyên theo yêu cầu`.

Khác biệt kỹ thuật không tránh được: JS tra thâm niên BẤT ĐỒNG BỘ (2 lần frappe.call
trong validate) nên trên Desk `tongtien` chỉ gồm thưởng thâm niên ở lần Save thứ hai;
server tính đồng bộ → cho ngay kết quả của lần Save thứ hai. Số cuối cùng giống nhau,
chỉ bớt một lần bấm.

Bật hook: `bench --site <site> set-config ns_tinh_lai_salaryday 1` rồi `bench restart`
— CHỈ sau khi `doi_chieu` lệch = 0 trên mọi phiếu (xem README). Bật xong: `tinh_lai_nhap` tính lại một lượt mọi phiếu
nháp của tháng đang chạy (hook chỉ tính ở lần lưu kế tiếp của từng phiếu).

Đúng-như-JS được kiểm bằng cách chạy NGUYÊN Client Script của site (scripts/fixtures/salaryday-client-script.js) bằng
Node trên hàng nghìn phiếu ngẫu nhiên và so từng ô với tinh_lai — scripts/test-p1.py.

═══ KHÁC Client Script CÓ CHỦ ĐÍCH (yêu cầu 30/11/2026: "công nhật tính mấy ngày nghỉ lễ như Chủ nhật") ═══
JS chỉ coi Chủ nhật + mùng 1/1 (gõ cứng) là ngày làm thêm (công × hệ số). Máy chủ coi Chủ nhật + MỌI ngày trong
SX Settings → "Ngày tính như Chủ nhật" — CÙNG danh sách lương khoán dùng (sx D241; mặc định 01/01, 27/07, 24/11; dd/mm =
mọi năm, dd/mm/yyyy = riêng năm). Ngày đó tính đúng như một ngày Chủ nhật ở mọi chỗ của công thức. doi_chieu (kiểm port)
vẫn so theo quy tắc của JS (chỉ 1/1) để không lẫn hai chuyện.

═══ QUY CHẾ LƯƠNG 09/TB-HGC (02/11/2026, áp dụng từ 01/11/2026) — ns/quy_che.py đối chiếu từng mục ═══
Client Script gõ cứng ăn ca 20.000 / ăn đêm 10.000 và "làm thêm TRÊN 3 giờ có ăn đêm" (quy chế cũ). Quy chế mới: ăn trưa
30.000, ăn tối 15.000 (§5); §6 ghi ăn tối khi làm thêm "từ 4 giờ trở lên". Máy chủ: tiền ăn đọc SX Settings (thiếu thì
FALLBACK = số của quy chế). NGƯỠNG ĂN ĐÊM — chủ xưởng quyết định 08/12/2026: "Làm thêm trên 3h thì có ăn đêm, mức
15.000" → GIO_AN_DEM = 3, so LỚN HƠN (3 giờ đúng: chưa có; 3,5 giờ: có) — tức giữ quy tắc giờ của Client Script cũ, chỉ
đổi mức tiền theo quy chế. (01/12 → 08/12/2026 máy chủ từng tính "từ 4 giờ" theo chữ của §6.) Chuyên cần §2 "nghỉ 01 ngày vào chủ nhật … vẫn được
thưởng chuyên cần" (chủ xưởng xác nhận 01/12/2026): xưởng chạy cả tháng (ngày SX > 29) mà chỉ nghỉ 1 ngày Chủ nhật / ngày
tính như Chủ nhật, ngày thường đủ → 300.000 cả tháng cao điểm (JS: 200.000) — cùng quy tắc lương khoán (sx D246). Số +
quy tắc của JS giữ ở JS — chỉ để kiểm port (doi_chieu, scripts/test-p1.py chạy máy chủ ở chế độ JS: tham_so_js()).
"""
import calendar
import math
import re
from datetime import date

import frappe
from frappe.utils import cint, flt, getdate

# Mặc định khi SX Settings không có ô / để trống — theo QUY CHẾ 09/TB-HGC (áp dụng 01/11/2026; ns/quy_che.py)
FALLBACK = {
    "AN_CA": 30000,          # §5 ăn trưa 30.000 / người
    "AN_DEM": 15000,         # §5 ăn tối 15.000 / người · §6 làm thêm từ 4 giờ: ăn ca 15.000
    "HE_SO_LE": 1.2,         # §6 làm Chủ nhật, làm thêm giờ: cộng 20% lương cơ bản
    "CC_DAT": 200000,        # §2 đủ 26 ngày / xưởng chạy < 26 ngày mà đi đủ 100%
    "CC_DU": 300000,         # §2 xưởng chạy cả tháng, đi đủ 100%
    "CC_DU_CAO_DIEM": 1000000,   # §2 đặc biệt 11/2026, 12/2026, 1/2027: đi đủ 100% cả Chủ nhật
    "CHUAN": 22,             # §4 công ty không đảm bảo đủ 22 ngày công
    "HO_TRO_NGAY": 70000,    # §4 … mỗi ngày hỗ trợ 70.000
    "TY_LE": 0.05,           # §3 thâm niên 5% lương ngày công
    "THANG_CAO_DIEM": "11,12,1",
    # Không có trong JS (JS gõ cứng mùng 1/1) — danh sách chung với lương khoán, xem docstring đầu tệp
    "NGAY_NHU_CHU_NHAT": "01/01, 27/07, 24/11",
    "GIO_AN_DEM": 3,         # 08/12/2026 (chủ xưởng): làm thêm TRÊN 3 giờ trong ngày thì có ăn đêm — co_an_dem so >
}
# Số + quy tắc GÕ CỨNG trong Client Script `SalaryDay` (trước quy chế 09/TB-HGC) — CHỈ để kiểm port (doi_chieu,
# scripts/test-p1.py so với chính JS của site). Lương thật tính theo tham_so().
JS = dict(FALLBACK, AN_CA=20000, AN_DEM=10000,
          NGAY_NHU_CHU_NHAT="01/01",          # ngoài Chủ nhật chỉ có mùng 1/1
          GIO_AN_DEM=3,                       # ăn đêm khi làm thêm TRÊN 3 giờ — từ 08/12/2026 máy chủ cũng vậy
          CHUYEN_CAN_JS=1)                    # nghỉ 1 Chủ nhật khi xưởng chạy cả tháng → 200.000 (không tha)
CO_JS = ("CHUYEN_CAN_JS",)                   # cờ chế độ JS — không phải tham số
JS_NGAY_LE = JS["NGAY_NHU_CHU_NHAT"]
CHU = ("THANG_CAO_DIEM", "NGAY_NHU_CHU_NHAT")      # tham số dạng chữ (không ép số)
MAP_SX = {
    "AN_CA": "tien_an_ca",
    "AN_DEM": "tien_an_dem",
    "HE_SO_LE": "he_so_ngay_le",
    "CC_DAT": "chuyen_can_dat",
    "CC_DU": "chuyen_can_du",
    "CC_DU_CAO_DIEM": "chuyen_can_du_cao_diem",
    "CHUAN": "ngay_cong_chuan",
    "HO_TRO_NGAY": "ho_tro_ngay_cong",
    "TY_LE": "ty_le_tham_nien",
    "THANG_CAO_DIEM": "thang_cao_diem",
    "NGAY_NHU_CHU_NHAT": "ngay_nhu_chu_nhat",
}
FIELD_TIEN = [
    "luongngaycong", "luonglamthem", "anca", "chuyencan", "hotrongaycong",
    "thuongthamnien", "tongtien", "tongkhautru", "luongthucnhan",
]
FIELD_THAM_NIEN = ["thuongthamnien", "tongtien", "luongthucnhan"]


def tham_so():
    """Đọc SX Settings qua sx.utils.get_settings(); thiếu app sx / thiếu field → FALLBACK (số của quy chế 09/TB-HGC).
    Ngưỡng ăn đêm GIO_AN_DEM không có ô ở SX Settings → luôn là số trong FALLBACK (trên 3 giờ)."""
    out = dict(FALLBACK)
    try:
        from sx.utils import get_settings  # type: ignore

        s = get_settings()
    except Exception:
        s = None
    if s is not None:
        for k, sx_key in MAP_SX.items():
            v = s.get(sx_key) if hasattr(s, "get") else getattr(s, sx_key, None)
            if v is not None and str(v).strip():
                out[k] = str(v).strip() if k in CHU else v
    for k in out:
        if k not in CHU:
            out[k] = flt(out[k])
    return out


def tham_so_js():
    """Đúng số + quy tắc của Client Script (JS) — chỉ để kiểm port: doi_chieu, scripts/test-p1.py."""
    return {k: (v if k in CHU else flt(v)) for k, v in JS.items()}


def co_an_dem(them, ts):
    """Làm thêm `them` giờ trong ngày thì có ăn đêm không: TRÊN GIO_AN_DEM (3) giờ — 3 giờ đúng chưa có, 3,5 giờ có
    (chủ xưởng quyết định 08/12/2026; trùng quy tắc của Client Script cũ)."""
    gio = flt(ts.get("GIO_AN_DEM") or FALLBACK["GIO_AN_DEM"])
    return flt(them) > gio


def _doc_ngay_le_ns(chuoi):
    """Bản chép của sx `doc_ngay_he_so` (D241) — chỉ dùng khi app sx không có hàm đó (bản cũ / không cài).
    scripts/test-p1.py so hai bản trên nhiều chuỗi khi có mã nguồn sx bên cạnh."""
    hang_nam, rieng, sai = set(), set(), []
    for muc in re.split(r"[,;\s]+", str(chuoi or "")):
        if not muc:
            continue
        m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}))?", muc)
        try:
            if not m:
                raise ValueError(muc)
            ngay, thang = int(m[1]), int(m[2])
            if m[3]:
                rieng.add(date(int(m[3]), thang, ngay))
            else:
                date(2000, thang, ngay)          # ngày có thật không — năm 2000 nhuận nên 29/02 qua
                hang_nam.add((ngay, thang))
        except ValueError:
            sai.append(muc)
    return hang_nam, rieng, sai


def doc_ngay_le(chuoi):
    """Ô "Ngày tính như Chủ nhật" → (mọi năm {(ngày, tháng)}, riêng năm {date}, mục sai). Dùng ĐÚNG hàm đọc ô của app sx
    (lương khoán) để hai loại lương hiểu ô giống hệt nhau; app sx chưa có hàm → bản chép trong ns."""
    try:
        from sx.sx.doctype.sx_phieu_luong.sx_phieu_luong import doc_ngay_he_so  # type: ignore
    except Exception:
        doc_ngay_he_so = _doc_ngay_le_ns
    return doc_ngay_he_so(chuoi)


def ngay_le_cua(ts):
    """Danh sách ngày tính như Chủ nhật của bộ tham số (đọc sẵn một lần cho cả phiếu)."""
    return doc_ngay_le(ts.get("NGAY_NHU_CHU_NHAT") or FALLBACK["NGAY_NHU_CHU_NHAT"])


def so_ngay_nhu_chu_nhat(month, year, ngay_le):
    """Số ngày Chủ nhật + ngày tính như Chủ nhật trong tháng (lịch). Tháng / năm hỏng → None."""
    try:
        so = calendar.monthrange(cint(year), cint(month))[1]
        ds = [date(cint(year), cint(month), d) for d in range(1, so + 1)]
    except Exception:
        return None
    return sum(1 for dd in ds if dd.weekday() == 6 or la_ngay_nhu_chu_nhat(dd, ngay_le))


def nghi_chi_chu_nhat(congngay, ngaysanxuat, month, year, ngay_le):
    """Phần công thiếu nằm hết ở Chủ nhật / ngày tính như Chủ nhật: công ngày thường ≥ ngày SX − số ngày đó trong tháng
    (xưởng chạy cả tháng thì chạy cả các ngày đó). Quy chế §2 — cùng cách lương khoán (sx D246)."""
    n = so_ngay_nhu_chu_nhat(month, year, ngay_le)
    return n is not None and congngay >= ngaysanxuat - n


def la_ngay_nhu_chu_nhat(dd, ngay_le):
    """Ngày (không tính Chủ nhật — Chủ nhật xét riêng như JS) có trong danh sách ngày tính như Chủ nhật không."""
    hang_nam, rieng, _sai = ngay_le
    return (dd.day, dd.month) in hang_nam or dd in rieng


def _quy_tac_an_dem(ts):
    return f"> {flt(ts.get('GIO_AN_DEM') or FALLBACK['GIO_AN_DEM']):g} giờ"


def tham_so_khac_js(ts=None):
    """Tham số đang dùng KHÁC số / quy tắc gõ cứng trong Client Script (JS) — vd tiền ăn theo quy chế 09/TB-HGC, ngày
    lễ thêm ở SX Settings: máy chủ tính khác Client Script cũ đúng ở các chỗ này. [(khoá, đang dùng, JS)]; rỗng = y như
    JS."""
    ts = ts or tham_so()
    js = tham_so_js()
    out = []
    for k, v in ts.items():
        if k in ("GIO_AN_DEM",) + CO_JS:
            continue
        if k == "THANG_CAO_DIEM":
            if _thang_cao_diem(ts) != _thang_cao_diem(js):
                out.append((k, v, js[k]))
        elif k == "NGAY_NHU_CHU_NHAT":
            if ngay_le_cua(ts)[:2] != doc_ngay_le(JS_NGAY_LE)[:2]:
                out.append((k, v, js[k]))
        elif abs(flt(v) - js[k]) > 1e-9:
            out.append((k, v, js[k]))
    if _quy_tac_an_dem(ts) != _quy_tac_an_dem(js):
        out.append(("GIO_AN_DEM", _quy_tac_an_dem(ts), _quy_tac_an_dem(js)))
    if bool(cint(ts.get("CHUYEN_CAN_JS"))) != bool(cint(js.get("CHUYEN_CAN_JS"))):
        out.append(("CHUYEN_CAN", "nghỉ 1 Chủ nhật (xưởng chạy cả tháng) vẫn mức cả tháng",
                    "nghỉ 1 Chủ nhật → mức thường"))
    return out


def _thang_cao_diem(ts):
    return {cint(x) for x in str(ts.get("THANG_CAO_DIEM") or "").replace(";", ",").split(",") if str(x).strip()}


def _lui_thang(month, year, lui):
    m, y = cint(month), cint(year)
    for _ in range(lui):
        m -= 1
        if m <= 0:
            m, y = 12, y - 1
    return m, y


def _congngay_thang(employee, month, year):
    """Tra y như JS: frappe.db.get_value("SalaryDay", {employee, month, year}, "congngay")
    — bản mới sửa nhất, không lọc docstatus; không có → 0."""
    v = frappe.db.get_value("SalaryDay", {"employee": employee, "month": month, "year": year}, "congngay",
                            order_by="modified desc")
    return flt(v)


def _set(doc, field, value):
    if doc.meta.has_field(field):
        doc.set(field, value)


def tinh_lai(doc, ts=None):
    """Tính lại toàn bộ tiền trên doc SalaryDay (in-memory, không save)."""
    ts = ts or tham_so()
    AN_CA, AN_DEM, HE_SO_LE = ts["AN_CA"], ts["AN_DEM"], ts["HE_SO_LE"]
    CC_DAT, CC_DU, CC_DU_CAO_DIEM = ts["CC_DAT"], ts["CC_DU"], ts["CC_DU_CAO_DIEM"]
    CHUAN, HO_TRO_NGAY, TY_LE = ts["CHUAN"], ts["HO_TRO_NGAY"], ts["TY_LE"]
    THANG_CAO_DIEM = _thang_cao_diem(ts)

    rows = doc.get("chamcong") or []
    phat = doc.get("bangghiloiphat") or []
    if doc.get("ngay"):
        d = getdate(doc.ngay)
        doc.month = d.month
        doc.year = d.year
    month = cint(doc.get("month"))
    year = cint(doc.get("year"))
    if not rows:
        return  # không tính gì, giống JS

    congngay = lamthemgio = anchinh = anthem = conglamthem = congchunhat = congbd = 0.0
    ngay_le = ngay_le_cua(ts)
    for row in rows:
        cn = le = False
        if row.get("ngaycc"):
            dd = getdate(row.ngaycc)
            cn = dd.weekday() == 6  # Chủ nhật
            # JS: mùng 1/1 gõ cứng. Từ 30/11/2026: mọi ngày ở SX Settings → "Ngày tính như Chủ nhật" (docstring đầu tệp)
            le = la_ngay_nhu_chu_nhat(dd, ngay_le)
        cong = flt(row.get("congngay"))
        them = flt(row.get("themgio"))
        congbd += math.floor(cong)
        if cn or le:
            conglamthem += cong
            congchunhat += cong
        else:
            congngay += cong
        lamthemgio += them
        if cong == 1:
            anchinh += 1
        if co_an_dem(them, ts):      # làm thêm TRÊN 3 giờ (08/12/2026)
            anthem += 1
    tienphat = 0.0
    for p in phat:
        p.thanhtienphat = flt(p.get("soluong")) * flt(p.get("giatien"))
        tienphat += p.thanhtienphat

    ngaysanxuat = flt(doc.get("ngaysanxuat"))
    luongcoban = flt(doc.get("luongcoban"))
    baohiem = flt(doc.get("baohiem"))
    hotro = flt(doc.get("hotro"))
    thuongkhac = flt(doc.get("thuongkhac"))

    chuyencan = 0.0
    if (congngay < ngaysanxuat and congngay + congchunhat > 25) or congngay > ngaysanxuat:
        chuyencan = CC_DAT
    if congngay + congchunhat >= ngaysanxuat - 0.5:
        chuyencan = CC_DAT
    if ngaysanxuat > 29 and ngaysanxuat - congngay - congchunhat < 1:
        chuyencan = CC_DU_CAO_DIEM if month in THANG_CAO_DIEM else CC_DU
    elif (not cint(ts.get("CHUYEN_CAN_JS")) and ngaysanxuat > 29 and ngaysanxuat - congngay - congchunhat <= 1
          and nghi_chi_chu_nhat(congngay, ngaysanxuat, month, year, ngay_le)):
        # Quy chế §2 (chủ xưởng xác nhận 01/12/2026): xưởng chạy cả tháng, chỉ nghỉ 1 ngày Chủ nhật → mức cả tháng
        # (300.000) — cả tháng cao điểm: 1.000.000 đòi đủ 100% cả Chủ nhật. JS: rơi xuống 200.000.
        chuyencan = CC_DU

    hotrongaycong = 0.0
    if ngaysanxuat < CHUAN and ngaysanxuat - congngay < 1 and congngay + conglamthem < CHUAN:
        thieu = CHUAN - congngay - conglamthem - (0.5 if ngaysanxuat - congngay == 0.5 else 0)
        hotrongaycong = thieu * HO_TRO_NGAY
    if cint(doc.get("ancatoi")):
        anthem = 0

    if (doc.get("department") or "") == "Bình Dương - HGC":
        tienanca = congbd * AN_CA
        congngay = congngay + conglamthem + lamthemgio / 8
        conglamthem = lamthemgio = hotrongaycong = chuyencan = 0.0
    else:
        tienanca = anchinh * AN_CA + anthem * AN_DEM

    luongngaycong = luongcoban / 26 * congngay
    luonglamthem = luongcoban / 26 * (conglamthem + lamthemgio / 8) * HE_SO_LE
    tongkhautru = baohiem + tienphat
    if doc.get("employee") == "HR-EMP-00035":  # chép từ Client Script, giữ nguyên theo yêu cầu
        tienanca = 0.0
        chuyencan = 0.0
    if doc.get("employee") == "HR-EMP-00045":  # chép từ Client Script, giữ nguyên theo yêu cầu
        luonglamthem = luongcoban / 26 * (conglamthem + lamthemgio / 8.5) * HE_SO_LE
    if month == 2:
        hotrongaycong = 0.0

    if cint(doc.get("tinhthuongthamnien")):
        m1, y1 = _lui_thang(month, year, 1)
        m2, y2 = _lui_thang(month, year, 2)
        congngay_thang_1 = _congngay_thang(doc.get("employee"), m1, y1)
        congngay_thang_2 = _congngay_thang(doc.get("employee"), m2, y2)
        thamnienthangnay = luongcoban / 26 * congngay * TY_LE
        thamnienthangtruoc = luongcoban / 26 * congngay_thang_1 * TY_LE
        thamnienthangtruocnua = luongcoban / 26 * congngay_thang_2 * TY_LE
        thuongthamnien = thamnienthangnay + thamnienthangtruoc + thamnienthangtruocnua
    else:
        thamnienthangnay = thamnienthangtruoc = thamnienthangtruocnua = thuongthamnien = 0.0

    _set(doc, "luongngaycong", luongngaycong)
    _set(doc, "congngay", congngay)
    if doc.get("employee") == "HR-EMP-00035":  # chép từ Client Script, giữ nguyên theo yêu cầu
        _set(doc, "lamthem", conglamthem + lamthemgio / 8.5)
    else:
        _set(doc, "lamthem", conglamthem + lamthemgio / 8)
    _set(doc, "luonglamthem", luonglamthem)
    _set(doc, "anca", tienanca)
    _set(doc, "tongkhautru", tongkhautru)
    _set(doc, "hotrongaycong", hotrongaycong)
    _set(doc, "tienphat", tienphat)
    _set(doc, "chuyencan", chuyencan)
    _set(doc, "thamnienthangnay", thamnienthangnay)
    _set(doc, "thamnienthangtruoc", thamnienthangtruoc)
    _set(doc, "thamnienthangtruocnua", thamnienthangtruocnua)
    _set(doc, "thuongthamnien", thuongthamnien)
    tongtien = luongngaycong + luonglamthem + tienanca + chuyencan + hotrongaycong + hotro + thuongkhac + thuongthamnien
    _set(doc, "tongtien", tongtien)
    _set(doc, "luongthucnhan", tongtien - tongkhautru)
    return doc


def tien_tung_ngay(doc, ts=None):
    """Tách ba khoản THEO NGÀY của phiếu — lương ngày công + lương làm thêm + tiền ăn ca — ra TỪNG DÒNG chấm công,
    theo ĐÚNG công thức tinh_lai ở trên (cùng hằng số SX Settings, cùng ngoại lệ Bình Dương / ăn ca tối / mã nhân
    viên). Σ các dòng = luongngaycong + luonglamthem + anca do tinh_lai tính — scripts/test-tienngay.py canh trên hàng
    trăm phiếu ngẫu nhiên: sửa công thức ở tinh_lai mà quên ở đây (hay ngược lại) là đỏ.

    Chỉ để HIỂN THỊ "tiền từng ngày (ước tính)" trên lịch phiếu lương công nhân (yêu cầu 30/11/2026) — tiền được trả
    là số trên phiếu. Không chia chuyên cần / hỗ trợ / thưởng / thâm niên: các khoản đó tính theo tháng.
    Tách theo cách công nhân hiểu: `luong` = tiền NGÀY CÔNG của ngày (Chủ nhật, mùng 1/1 đã × hệ số — tinh_lai dồn
    phần này vào luonglamthem), `lam_them` = tiền GIỜ LÀM THÊM, `an` = ăn ca + ăn đêm.
    Trả None khi phiếu không có dòng chấm công hoặc chưa có lương cơ bản (không ước tính được)."""
    rows = doc.get("chamcong") or []
    luongcoban = flt(doc.get("luongcoban"))
    if not rows or luongcoban <= 0:
        return None
    ts = ts or tham_so()
    AN_CA, AN_DEM, HE_SO_LE = ts["AN_CA"], ts["AN_DEM"], ts["HE_SO_LE"]
    emp = doc.get("employee")
    binh_duong = (doc.get("department") or "") == "Bình Dương - HGC"
    an_dem = 0.0 if cint(doc.get("ancatoi")) else AN_DEM          # tinh_lai: ancatoi → anthem = 0
    khong_an = emp == "HR-EMP-00035"                               # chép từ Client Script: tienanca = 0
    gio_chuan = 8.5 if emp == "HR-EMP-00045" else 8.0              # chép từ Client Script: lamthemgio / 8.5
    don_gia = luongcoban / 26
    ngay_le = ngay_le_cua(ts)
    ngay = []
    for row in rows:
        cn = le = False
        if row.get("ngaycc"):
            dd = getdate(row.ngaycc)
            cn = dd.weekday() == 6
            le = la_ngay_nhu_chu_nhat(dd, ngay_le)
        cong = flt(row.get("congngay"))
        them = flt(row.get("themgio"))
        if binh_duong:
            # tinh_lai: congngay += conglamthem + lamthemgio / 8, không hệ số; ăn ca = công nguyên × AN_CA
            luong, lam_them = don_gia * cong, don_gia * them / 8
            an = math.floor(cong) * AN_CA
        else:
            luong = don_gia * cong * (HE_SO_LE if (cn or le) else 1)
            lam_them = don_gia * them / gio_chuan * HE_SO_LE
            an = (AN_CA if cong == 1 else 0.0) + (an_dem if co_an_dem(them, ts) else 0.0)
        if khong_an:
            an = 0.0
        ngay.append({"luong": luong, "lam_them": lam_them, "an": an, "tong": luong + lam_them + an,
                     "he_so": bool((cn or le) and not binh_duong)})
    return {
        "ngay": ngay, "don_gia_cong": don_gia, "gio_chuan": 8.0 if binh_duong else gio_chuan,
        "he_so_le": 1.0 if binh_duong else HE_SO_LE, "an_ca": 0.0 if khong_an else AN_CA,
        "an_dem": 0.0 if (khong_an or binh_duong) else an_dem, "binh_duong": binh_duong,
        "gio_an_dem": flt(ts.get("GIO_AN_DEM") or FALLBACK["GIO_AN_DEM"]),
        "tong": sum(x["tong"] for x in ngay),
    }


def bat_hook():
    """Chế độ cũ P1: site_config ns_tinh_lai_salaryday = 1 (trước khi SalaryDay thuộc app ns)."""
    return bool(cint(frappe.conf.get("ns_tinh_lai_salaryday")))


CONTROLLER = "ns.ns.doctype.salaryday.salaryday"


def la_cua_ns():
    """DocType SalaryDay đã thuộc app ns chưa (01/12/2026: sau `bench migrate` nạp ns/ns/doctype/salaryday — module NS,
    controller tính lương lúc validate)."""
    try:
        return frappe.db.get_value("DocType", "SalaryDay", "module") == "NS"
    except Exception:
        return False


def may_chu_tinh():
    """Máy chủ có tính tiền mỗi lần phiếu SalaryDay được lưu không: DocType đã thuộc ns, hoặc còn chế độ cũ P1 bật."""
    return la_cua_ns() or bat_hook()


def validate_hook(doc, method=None):
    """doc_events SalaryDay.validate — chế độ cũ P1 (site_config ns_tinh_lai_salaryday = 1), cho khoảng giữa lúc kéo code
    và lúc migrate. DocType đã thuộc ns thì controller ns/ns/doctype/salaryday đã tính → bỏ qua (không tính hai lần).
    Không throw: lỗi tính toán ghi Error Log, không chặn /chamcong2 lưu công."""
    if type(doc).__module__ == CONTROLLER or not bat_hook():
        return
    try:
        tinh_lai(doc)
    except Exception:
        frappe.log_error(frappe.get_traceback(), f"ns.salaryday.tinh_lai {doc.name}")


def doi_chieu(thang, nam, in_bang=True):
    """bench --site site1.local execute ns.salaryday.doi_chieu --kwargs "{'thang':9,'nam':2026}"

    Với mọi SalaryDay docstatus=1 của tháng: chạy tinh_lai trên bản trong bộ nhớ (không save),
    so từng field tiền, in bảng lệch. Phiếu tinhthuongthamnien=1 chỉ lệch đúng phần thâm niên
    được liệt kê riêng để mrhuychien kiểm.
    Kiểm PORT nên so theo đúng số + quy tắc của Client Script (tham_so_js: ngoài Chủ nhật chỉ mùng 1/1, ăn ca 20.000 /
    ăn đêm 10.000, ăn đêm khi làm thêm trên 3 giờ) — ngày lễ thêm (30/11/2026) và quy chế 09/TB-HGC là đổi có chủ đích,
    không tính là lệch; in riêng ở cuối (tham_so_khac_js)."""
    thang, nam = cint(thang), cint(nam)
    ts = tham_so_js()
    names = frappe.get_all("SalaryDay", filters={"docstatus": 1, "month": thang, "year": nam}, pluck="name",
                           order_by="employee asc", limit_page_length=0)
    lech, lech_tham_nien, khop = [], [], 0
    for n in names:
        doc = frappe.get_doc("SalaryDay", n)
        truoc = {f: flt(doc.get(f)) for f in FIELD_TIEN}
        tinh_lai(doc, ts)
        sau = {f: flt(doc.get(f)) for f in FIELD_TIEN}
        diff = [(f, truoc[f], sau[f], sau[f] - truoc[f]) for f in FIELD_TIEN if abs(sau[f] - truoc[f]) > 0.005]
        if not diff:
            khop += 1
            continue
        chi_tham_nien = (
            cint(doc.get("tinhthuongthamnien")) == 1
            and all(f in FIELD_THAM_NIEN for f, *_ in diff)
            and len({round(d, 2) for _f, _a, _b, d in diff}) == 1
        )
        rec = {"name": n, "employee": doc.get("employee"), "diff": diff}
        (lech_tham_nien if chi_tham_nien else lech).append(rec)
    frappe.db.rollback()  # chắc chắn không ghi gì
    if in_bang:
        print(f"\n=== Đối chiếu SalaryDay T{thang}/{nam}: {len(names)} phiếu submitted · khớp {khop} · lệch {len(lech)} · chỉ lệch thâm niên {len(lech_tham_nien)} ===")
        for nhan, ds in (("LỆCH (phải báo, KHÔNG tự sửa công thức)", lech), ("CHỈ LỆCH THÂM NIÊN (kế toán mới Save 1 lần?)", lech_tham_nien)):
            if not ds:
                continue
            print(f"\n-- {nhan} --")
            print(f"{'Phiếu':22s} {'Employee':14s} {'Field':16s} {'JS':>16s} {'Server':>16s} {'Chênh':>14s}")
            for r in ds:
                for f, a, b, d in r["diff"]:
                    print(f"{r['name']:22s} {r['employee'] or '':14s} {f:16s} {a:16,.2f} {b:16,.2f} {d:14,.2f}")
        print(f"\n(Đối chiếu theo quy tắc JS: ngày tính như Chủ nhật = Chủ nhật + {JS_NGAY_LE}, ăn ca "
              f"{ts['AN_CA']:,.0f} / ăn đêm {ts['AN_DEM']:,.0f}, ăn đêm khi làm thêm {_quy_tac_an_dem(ts)}.)")
        for k, v, js in tham_so_khac_js(tham_so()):
            print(f"Máy chủ tính KHÁC Client Script: {k} = {v} (JS: {js}) — SX Settings / quy chế 09/TB-HGC")
    return {"thang": thang, "nam": nam, "so_phieu": len(names), "khop": khop, "lech": lech, "lech_tham_nien": lech_tham_nien,
            "tham_so": ts, "tham_so_khac_js": tham_so_khac_js(tham_so())}


def tinh_lai_nhap(thang, nam, luu=0, in_bang=True):
    """Tính lại một lượt mọi phiếu NHÁP của tháng — dùng lúc BẬT P1.

    bench --site site1.local execute ns.salaryday.tinh_lai_nhap --kwargs "{'thang':11,'nam':2026}"
        → XEM TRƯỚC: in phiếu nào sẽ đổi số, đổi ô nào (không ghi gì).
    bench --site site1.local execute ns.salaryday.tinh_lai_nhap --kwargs "{'thang':11,'nam':2026,'luu':1}"
        → tính lại + LƯU thật.

    Máy chủ chỉ tính lại một phiếu ở lần lưu kế tiếp của nó (chấm công trên /chamcong2, bấm Lưu trên Desk); lệnh này
    đưa cả tháng về số đúng ngay để lưới lương ở /ns và trang công nhân /phieuluong thấy luôn — chạy một lần sau khi
    migrate SalaryDay vào ns (phiếu nháp đang mang số của Client Script cũ). Chỉ phiếu nháp (docstatus 0) — phiếu đã
    duyệt / huỷ không đụng. Lưu thật đòi máy chủ ĐANG tính (`may_chu_tinh`: SalaryDay đã thuộc ns, hoặc P1 cũ bật) —
    không thì lần lưu sau trên Desk Client Script lại ghi đè. Phiếu lỗi khi lưu: in ra, làm tiếp phiếu khác."""
    thang, nam, luu = cint(thang), cint(nam), cint(luu)
    if luu and not may_chu_tinh():
        msg = ("Máy chủ chưa tính lương SalaryDay: site chưa migrate bản ns có DocType SalaryDay (và P1 cũ chưa bật) — "
               "`bench --site … migrate` + `bench restart`, sau đó mới lưu. Không ghi gì.")
        if in_bang:
            print(msg)
        return {"thang": thang, "nam": nam, "loi_chung": msg, "doi": [], "loi": [], "da_luu": False}
    ts = tham_so()
    names = frappe.get_all("SalaryDay", filters={"docstatus": 0, "month": thang, "year": nam}, pluck="name",
                           order_by="employee asc", limit_page_length=0)
    doi, loi, khong_doi = [], [], 0
    for n in names:
        doc = frappe.get_doc("SalaryDay", n)
        truoc = {f: flt(doc.get(f)) for f in FIELD_TIEN}
        tinh_lai(doc, ts)
        sau = {f: flt(doc.get(f)) for f in FIELD_TIEN}
        diff = [(f, truoc[f], sau[f], sau[f] - truoc[f]) for f in FIELD_TIEN if abs(sau[f] - truoc[f]) > 0.005]
        if not diff:
            khong_doi += 1
            continue
        if luu:
            try:
                doc.flags.ignore_permissions = True
                doc.save()
            except Exception as e:       # một phiếu hỏng không chặn cả tháng — in ra để người xem
                loi.append({"name": n, "employee": doc.get("employee"), "loi": str(e)})
                continue
        doi.append({"name": n, "employee": doc.get("employee"), "diff": diff})
    if luu:
        frappe.db.commit()
    else:
        frappe.db.rollback()          # xem trước: chắc chắn không ghi gì
    if in_bang:
        print(f"\n=== Phiếu NHÁP SalaryDay T{thang}/{nam}: {len(names)} phiếu · {'ĐÃ LƯU' if luu else 'sẽ đổi'} "
              f"{len(doi)} · đã đúng {khong_doi} · lỗi {len(loi)} ===")
        for r in doi:
            for f, a, b, d in r["diff"]:
                print(f"{r['name']:22s} {r['employee'] or '':14s} {f:16s} {a:16,.2f} → {b:16,.2f} ({d:+,.2f})")
        for r in loi:
            print(f"LỖI {r['name']} {r['employee'] or ''}: {r['loi']}")
        if not luu and doi:
            print("\nXem trước — chưa ghi gì. Lưu thật: thêm 'luu':1 vào --kwargs.")
    return {"thang": thang, "nam": nam, "so_phieu": len(names), "doi": doi, "khong_doi": khong_doi, "loi": loi,
            "da_luu": bool(luu)}
