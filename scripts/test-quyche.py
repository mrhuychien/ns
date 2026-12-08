"""Quy chế lương 09/TB-HGC (áp dụng 01/11/2026) — lệnh kiểm tham số + tính lại cả tháng (ns/quy_che.py) và hai chỗ
công thức công nhật sửa theo quy chế (ns/salaryday.py): tiền ăn trưa 30.000 / tối 15.000, ăn tối khi làm thêm TỪ 4 giờ.

Canh:
  · kiem: so ĐÚNG số hai loại lương đang dùng (công nhật: ns.salaryday.tham_so; khoán: chính _cau_hinh của app sx — nạp
    mã sx thật nếu có cạnh repo) với quy chế; ô SX Settings trống / 0 / số cũ → lệch; "11, 12, 1" có khoảng trắng vẫn
    khớp; KHÔNG ghi gì khi chưa sua=1; sua=1 chỉ ghi ô lệch, in cũ → mới, xoá cache (sx đọc bằng get_cached_doc), sau
    đó cả hai loại lương theo số mới; site không có app sx → công nhật dùng số quy chế trong code;
  · tinh_lai_thang: xem trước KHÔNG ghi gì (cả công nhật lẫn khoán), luu=1 lưu đúng phiếu nháp của tháng (bằng
    controller thật của sx cho phiếu khoán), không đụng phiếu đã duyệt / tháng khác; phiếu lỗi in ra, làm tiếp; báo phiếu
    chưa nhập Ngày sản xuất;
  · công thức công nhật: ăn tối khi làm thêm ≥ 4 giờ (3,5 giờ: quy chế không, Client Script cũ có); không có SX Settings
    → 30.000 / 15.000.
Chạy: python3 scripts/test-quyche.py
"""
import importlib.util
import io
import os
import sys
import types
from contextlib import redirect_stdout
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

GOC = F.GOC
SX_GOC = os.path.join(os.path.dirname(GOC), "sx")
SX_PL = os.path.join(SX_GOC, "sx", "sx", "doctype", "sx_phieu_luong", "sx_phieu_luong.py")
hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


fr = F.cai()
fr.utils.formatdate = str
fr.clear_cache = lambda **k: None
XOA_CACHE = []
fr.clear_document_cache = lambda dt, n=None: XOA_CACHE.append((dt, n))
mm, md = types.ModuleType("frappe.model"), types.ModuleType("frappe.model.document")
mm.__path__ = []
md.Document = F.Document
sys.modules["frappe.model"], sys.modules["frappe.model.document"] = mm, md
F.Document.run_method = lambda self, m, *a, **k: getattr(self, m)(*a, **k)

# ── SX Settings giả: một dict, frappe.get_single / sx.utils.get_settings (get_cached_doc) cùng đọc ──
O_SX = ["tien_an_ca", "tien_an_dem", "he_so_ngay_le", "ngay_nhu_chu_nhat", "chuyen_can_dat", "chuyen_can_du",
        "chuyen_can_du_cao_diem", "thang_cao_diem", "ngay_cong_chuan", "ho_tro_ngay_cong", "ty_le_tham_nien"]
CU = {"tien_an_ca": 20000.0, "tien_an_dem": 10000.0, "he_so_ngay_le": 1.2, "ngay_nhu_chu_nhat": "01/01, 27/07, 24/11",
      "chuyen_can_dat": 200000.0, "chuyen_can_du": 300000.0, "chuyen_can_du_cao_diem": 1000000.0,
      "thang_cao_diem": "11, 12, 1", "ngay_cong_chuan": 22.0, "ho_tro_ngay_cong": 70000.0, "ty_le_tham_nien": 0.05}
SX = dict(CU)
GHI = []


class CaiDat(F.Doc):
    pass


def get_single(dt):
    assert dt == "SX Settings", dt
    d = CaiDat(SX)
    d["meta"] = F.Meta("SX Settings")
    return d


def set_single_value(dt, f, v):
    assert dt == "SX Settings", dt
    GHI.append((f, v))
    SX[f] = v


fr.get_single = get_single
fr.db.set_single_value = set_single_value
F.META_FIELDS["SX Settings"] = set(O_SX)
_sx, _sxu = types.ModuleType("sx"), types.ModuleType("sx.utils")
_sx.__path__ = []
_sxu.get_settings = lambda: F.Doc(SX)
sys.modules["sx"], sys.modules["sx.utils"] = _sx, _sxu

# ── mã lương khoán THẬT của app sx (nếu repo sx nằm cạnh) ──
PL = None
if os.path.exists(SX_PL):
    for g in ("sx.sx", "sx.sx.doctype", "sx.sx.doctype.sx_phieu_luong"):
        m = types.ModuleType(g)
        m.__path__ = []
        sys.modules[g] = m
    sp = importlib.util.spec_from_file_location("sx.sx.doctype.sx_phieu_luong.sx_phieu_luong", SX_PL)
    PL = importlib.util.module_from_spec(sp)
    sys.modules[sp.name] = PL
    sp.loader.exec_module(PL)

SD = F.nap("ns.salaryday")
QC = F.nap("ns.quy_che")


def chay(ham, *a, **k):
    out = io.StringIO()
    with redirect_stdout(out):
        r = ham(*a, **k)
    return r, out.getvalue()


print("-- kiem: site còn số cũ (ăn ca 20.000 / ăn đêm 10.000) --")
r, o = chay(QC.kiem)
cot = {d["khoa"]: d for d in r["tham_so"]}
kiem("lệch ĐÚNG hai ô tiền ăn; mọi tham số khác khớp quy chế (\"11, 12, 1\" có khoảng trắng vẫn khớp)",
     r["lech"] == ["AN_CA", "AN_DEM"], str(r["lech"]))
kiem("… bảng ghi đủ: quy chế / SX Settings / công nhật / khoán, dòng lệch đánh ✗",
     cot["AN_CA"]["quy_che"] == 30000 and cot["AN_CA"]["sx_settings"] == 20000 and cot["AN_CA"]["cong_nhat"] == 20000
     and "✗ LỆCH" in o and "30.000" in o and "20.000" in o, o[-600:])
if PL:
    kiem("… số khoán lấy từ CHÍNH mã sx (_cau_hinh): ăn ca 20.000", cot["AN_CA"]["khoan"] == 20000)
kiem("chưa sua=1 → không ghi gì, chỉ chỉ cách sửa", not GHI and "'sua':1" in o)
kiem("in luôn ngưỡng ăn đêm của công nhật (TRÊN 3 giờ — ghi rõ là quyết định 08/12/2026, quy chế ghi từ 4 giờ), Tháng cao điểm do người dùng chọn (hết đợt ghi 0), nhắc nhập "
     "Ngày sản xuất; KHÔNG còn nhắc đơn giá +5% / tích thâm niên (người dùng tự cài — xác nhận 01/12/2026)",
     "công nhật TRÊN 3 giờ (chủ xưởng quyết định 08/12/2026" in o and "Tháng cao điểm" in o and "ghi 0" in o and "Ngày sản xuất" in o and "5%" not in o
     and "Tính thưởng thâm niên" not in o, o[-500:])

print("\n-- kiem sua=1: ghi số của quy chế vào SX Settings --")
r, o = chay(QC.kiem, sua=1)
kiem("chỉ ghi hai ô lệch, đúng số quy chế; in cũ → mới; xoá cache SX Settings",
     GHI == [("tien_an_ca", 30000), ("tien_an_dem", 15000)] and ("SX Settings", "SX Settings") in XOA_CACHE
     and r["da_sua"] == [{"o": "tien_an_ca", "cu": 20000.0, "moi": 30000}, {"o": "tien_an_dem", "cu": 10000.0,
                                                                             "moi": 15000}], str(GHI))
r, o = chay(QC.kiem)
kiem("sau khi ghi: cả công nhật lẫn khoán dùng 30.000 / 15.000, không còn lệch",
     not r["lech"] and SD.tham_so()["AN_CA"] == 30000 and SD.tham_so()["AN_DEM"] == 15000
     and (not PL or PL._cau_hinh()["an_ca"] == 30000) and "Mọi tham số khớp quy chế" in o, str(r["lech"]))
GHI.clear()
r, o = chay(QC.kiem, sua=1)
kiem("chạy lại sua=1 khi đã khớp → không ghi gì", not GHI and not r["da_sua"])

print("\n-- ô trống / 0 --")
for o_ in ("tien_an_ca", "tien_an_dem"):
    SX[o_] = None
r, o = chay(QC.kiem)
kiem("ô tiền ăn TRỐNG: công nhật dùng số quy chế trong code (30.000 / 15.000)",
     (cot := {d["khoa"]: d for d in r["tham_so"]})["AN_CA"]["cong_nhat"] == 30000
     and cot["AN_DEM"]["cong_nhat"] == 15000, str(cot["AN_CA"]))
if PL:
    kiem("… nhưng lương khoán (sx) dùng mặc định cũ 20.000 / 10.000 → vẫn báo lệch, sua=1 ghi ô cho cả hai",
         r["lech"] == ["AN_CA", "AN_DEM"] and cot["AN_CA"]["khoan"] == 20000)
SX["tien_an_dem"] = 0.0
SX["tien_an_ca"] = 30000.0
r, o = chay(QC.kiem)
kiem("ăn tối = 0 (vd để bên lương tự quy đổi) → công nhật cũng 0 → báo lệch quy chế",
     r["lech"] == ["AN_DEM"] and {d["khoa"]: d for d in r["tham_so"]}["AN_DEM"]["cong_nhat"] == 0, str(r["lech"]))
SX.update(tien_an_ca=30000.0, tien_an_dem=15000.0, chuyen_can_du_cao_diem=500000.0, thang_cao_diem="12,1")
r, o = chay(QC.kiem)
kiem("chuyên cần đặc biệt đổi khác quy chế → báo lệch; Tháng cao điểm là tháng NGƯỜI DÙNG CHỌN → chỉ hiện, không lệch",
     r["lech"] == ["CC_DU_CAO_DIEM"] and "người dùng chọn" in o and "(chọn)" in o, str(r["lech"]))
GHI.clear()
r, o = chay(QC.kiem, sua=1)
kiem("… sua=1 trả chuyên cần đặc biệt về 1.000.000, KHÔNG ghi đè tháng người dùng đã chọn (\"12,1\")",
     GHI == [("chuyen_can_du_cao_diem", 1000000)] and SX["thang_cao_diem"] == "12,1", str(GHI))
SX["thang_cao_diem"] = "0"
r, o = chay(QC.kiem)
kiem("… hết đợt ghi 0 → vẫn không báo lệch", not r["lech"], str(r["lech"]))
SX["thang_cao_diem"] = "11, 12, 1"

print("\n-- site không có app sx --")
F.META_FIELDS.pop("SX Settings")
_luu = sys.modules.pop("sx.utils"), sys.modules.pop("sx.sx.doctype.sx_phieu_luong.sx_phieu_luong", None)
r, o = chay(QC.kiem, sua=1)
kiem("không có SX Settings: công nhật theo số quy chế trong code → khớp, không ghi gì, nói rõ",
     not r["lech"] and not r["co_sx"] and "không có app sx" in o and not r["da_sua"], o[-300:])
sys.modules["sx.utils"] = _luu[0]
if _luu[1]:
    sys.modules["sx.sx.doctype.sx_phieu_luong.sx_phieu_luong"] = _luu[1]
F.META_FIELDS["SX Settings"] = set(O_SX)

print("\n-- công thức công nhật theo quy chế --")
D = date


def phieu(**kw):
    d = dict(name="PLC-T", employee="HR-EMP-7", department="Xưởng - HGC", ngay="2026-11-20", luongcoban=6_500_000,
             ngaysanxuat=25, baohiem=0, hotro=0, thuongkhac=0, ancatoi=0, tinhthuongthamnien=0, bangghiloiphat=[],
             chamcong=[dict(ngaycc=D(2026, 11, 2), congngay=1, themgio=3), dict(ngaycc=D(2026, 11, 3), congngay=1,
                                                                               themgio=3.5)])
    d.update(kw)
    return F.Document("SalaryDay", d)


QCTS = dict(SD.FALLBACK)
for k in QCTS:
    if k not in SD.CHU:
        QCTS[k] = float(QCTS[k])
p = phieu()
SD.tinh_lai(p, QCTS)
j = phieu()
SD.tinh_lai(j, SD.tham_so_js())
kiem("ăn đêm khi làm thêm TRÊN 3 giờ (chủ xưởng quyết định 08/12/2026): 3 giờ đúng CHƯA có, 3,5 giờ có → 2 ăn trưa × "
     "30.000 + 1 ăn đêm × 15.000 = 75.000", p.get("anca") == 75_000, str(p.get("anca")))
kiem("… Client Script cũ (chế độ JS — chỉ để kiểm port): cùng quy tắc giờ, mức tiền cũ: 2 × 20.000 + 1 × 10.000",
     j.get("anca") == 50_000, str(j.get("anca")))
p4 = phieu(chamcong=[dict(ngaycc=D(2026, 11, 2), congngay=1, themgio=4), dict(ngaycc=D(2026, 11, 3), congngay=0.5,
                                                                             themgio=3.25)])
SD.tinh_lai(p4, QCTS)
kiem("… 4 giờ vẫn có như trước; nửa công mà làm thêm 3,25 giờ: không ăn trưa nhưng CÓ ăn đêm → 30.000 + 2 × 15.000",
     p4.get("anca") == 60_000, str(p4.get("anca")))
pt = phieu(ancatoi=1)
SD.tinh_lai(pt, QCTS)
kiem("… phiếu tích 'Ăn ca tối tại công ty' → không tính ăn đêm ngày nào: 2 × 30.000", pt.get("anca") == 60_000,
     str(pt.get("anca")))
tn = SD.tien_tung_ngay(phieu(), QCTS)
kiem("tiền từng ngày (lịch công nhân) cùng quy tắc: 02/11 (3 giờ) ăn 30.000, 03/11 (3,5 giờ) ăn 45.000; trả ngưỡng 3 giờ "
     "cho dòng 'cách ước tính'", [x["an"] for x in tn["ngay"]] == [30_000, 45_000] and tn["gio_an_dem"] == 3,
     str([x["an"] for x in tn["ngay"]]))
kiem("không có SX Settings → mặc định: 30.000 / 15.000 / TRÊN 3 giờ (3 không, 3,01 có, 3,5 có, 4 có; 0 và 2,99 không)",
     (SD.FALLBACK["AN_CA"], SD.FALLBACK["AN_DEM"], SD.FALLBACK["GIO_AN_DEM"]) == (30000, 15000, 3)
     and [SD.co_an_dem(g, SD.FALLBACK) for g in (0, 2.99, 3, 3.01, 3.5, 4)] == [False, False, False, True, True, True]
     and SD.co_an_dem(3.5, SD.tham_so_js()) and not SD.co_an_dem(3, SD.tham_so_js())
     and SD.co_an_dem(3.5, {}) and not SD.co_an_dem(3, {}))

print("\n-- chuyên cần công nhật theo quy chế §2 (chủ xưởng xác nhận 01/12/2026) --")
import calendar as _cal  # noqa: E402


def cc_nhat(thang=11, nam=2026, ngay_sx=30, nghi=(), nua=(), ts=None):
    """Chuyên cần của phiếu đi làm MỌI ngày trong tháng, trừ ngày `nghi` và ngày `nua` (½ công)."""
    so = _cal.monthrange(nam, thang)[1]
    rows = [dict(ngaycc=D(nam, thang, d), congngay=0.5 if d in nua else 1, themgio=0)
            for d in range(1, so + 1) if d not in nghi]
    p = phieu(ngay=f"{nam}-{thang:02d}-15", ngaysanxuat=ngay_sx, chamcong=rows)
    SD.tinh_lai(p, ts or QCTS)
    return p.get("chuyencan")


# 11/2026: 30 ngày; Chủ nhật 1, 8, 15, 22, 29 + 24/11 (thứ Ba) tính như Chủ nhật; tháng cao điểm.
kiem("xưởng chạy cả tháng 11, đi đủ → 1.000.000", cc_nhat() == 1_000_000, str(cc_nhat()))
kiem("… nghỉ 1 ngày Chủ nhật (29/11) → 300.000 (Client Script cũ: 200.000)",
     cc_nhat(nghi=(29,)) == 300_000 and cc_nhat(nghi=(29,), ts=SD.tham_so_js()) == 200_000, str(cc_nhat(nghi=(29,))))
kiem("… nghỉ ngày tính như Chủ nhật (24/11) → 300.000", cc_nhat(nghi=(24,)) == 300_000)
kiem("… nghỉ 1 ngày thường → 200.000; nghỉ Chủ nhật + ½ ngày thường → 200.000; nghỉ 2 Chủ nhật → 200.000",
     (cc_nhat(nghi=(3,)), cc_nhat(nghi=(29,), nua=(3,)), cc_nhat(nghi=(22, 29))) == (200_000, 200_000, 200_000))
kiem("… nghỉ 1 Chủ nhật + ½ Chủ nhật khác (thiếu 1,5 công, ngày thường đủ) → 200.000 — chỉ tha đúng 1 ngày",
     cc_nhat(nghi=(29,), nua=(22,)) == 200_000, str(cc_nhat(nghi=(29,), nua=(22,))))
kiem("… nghỉ ½ ngày thường → vẫn 1.000.000 (như cũ)", cc_nhat(nua=(3,)) == 1_000_000)
kiem("tháng thường 10/2026 (31 ngày), xưởng chạy 31: đi đủ 300.000; nghỉ 1 Chủ nhật vẫn 300.000; nghỉ 1 ngày thường "
     "200.000", (cc_nhat(10, ngay_sx=31), cc_nhat(10, ngay_sx=31, nghi=(25,)), cc_nhat(10, ngay_sx=31, nghi=(5,)))
     == (300_000, 300_000, 200_000))
kiem("xưởng chạy ≤ 29 ngày → không áp (nghỉ 1 Chủ nhật vẫn 200.000)", cc_nhat(ngay_sx=29, nghi=(29,)) == 200_000)
kiem("đếm ngày như Chủ nhật: 11/2026 = 6; tháng hỏng → None",
     SD.so_ngay_nhu_chu_nhat(11, 2026, SD.ngay_le_cua(QCTS)) == 6
     and SD.so_ngay_nhu_chu_nhat(0, 2026, SD.ngay_le_cua(QCTS)) is None)
if PL:
    kiem("cùng quy tắc với lương khoán (sx D246): hàm đếm ngày của hai app ra cùng số trên 24 tháng",
         all(SD.so_ngay_nhu_chu_nhat(m, y, SD.ngay_le_cua(QCTS)) == PL.so_ngay_he_so(m, y, PL._cau_hinh()["ngay_he_so"])
             for y in (2026, 2027) for m in range(1, 13)))

print("\n-- tinh_lai_thang: phiếu nháp cả công nhật + khoán --")
F.bang("DocType").update({"SalaryDay": {"name": "SalaryDay", "module": "NS", "custom": 0}})
SD_CU = dict(luongngaycong=500_000, luonglamthem=0, anca=40_000, chuyencan=0, hotrongaycong=0, thuongthamnien=0,
             tongtien=540_000, tongkhautru=0, luongthucnhan=540_000)
for ten, kw in (("PLC-N1", dict(month=11, year=2026, docstatus=0, ngaysanxuat=25)),
                ("PLC-N0", dict(month=11, year=2026, docstatus=0, ngaysanxuat=0)),
                ("PLC-DUYET", dict(month=11, year=2026, docstatus=1, ngaysanxuat=25)),
                ("PLC-T10", dict(month=10, year=2026, docstatus=0, ngaysanxuat=25, ngay="2026-10-20",
                                 chamcong=[dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=0)]))):
    d = phieu(**kw).as_dict()
    d.update(SD_CU, name=ten)
    if "ngay" not in kw:
        d["ngay"] = "2026-11-20"
    F.them("SalaryDay", ten, **{k: v for k, v in d.items() if k != "name"})
if PL:

    class Khoan(PL.SXPhieuLuong):
        def save(self, ignore_permissions=None):
            self.validate()
            return F.Document.save(self, ignore_permissions)

    goc_get_doc = fr.get_doc

    def get_doc(dt, name=None, **k):
        d = goc_get_doc(dt, name, **k)
        return Khoan(dt, d.as_dict()) if dt == "SX Phieu Luong" else d

    fr.get_doc = get_doc
    PL.frappe.get_doc = get_doc
    KH = dict(employee="HR-EMP-9", ten_nhan_vien="Lê Văn Khoán", thang=11, nam=2026, ngay_san_xuat=25, ho_tro=0,
              bao_hiem=0, bao_hiem_tay=1, tinh_thuong_tham_nien=0, phat=[], tien_an=40_000, luong_san_pham=400_000,
              tong_tien=440_000, luong_thuc_nhan=440_000,
              chi_tiet=[dict(ngay=D(2026, 11, 2), san_pham="BANH", so_luong=100, don_gia=2000, theo_gio=0),
                        dict(ngay=D(2026, 11, 3), san_pham="BANH", so_luong=100, don_gia=2000, theo_gio=0)],
              dong=[dict(ngay=D(2026, 11, 2), an_ca=1, an_dem=0), dict(ngay=D(2026, 11, 3), an_ca=1, an_dem=0)])
    F.them("SX Phieu Luong", "PL-2026-11-HR-EMP-9", docstatus=0, **KH)
    F.them("SX Phieu Luong", "PL-2026-11-HR-EMP-8", docstatus=1, **dict(KH, employee="HR-EMP-8"))
    F.them("SX Phieu Luong", "PL-2026-11-LOI", docstatus=0, **dict(KH, employee="HR-EMP-6", ngay_san_xuat=0,
                                                                    dong=[dict(ngay=D(2026, 12, 1), an_ca=1, an_dem=0)]))
truoc = {dt: {n: dict(v) for n, v in F.bang(dt).items()} for dt in ("SalaryDay", "SX Phieu Luong")}
r, o = chay(QC.tinh_lai_thang, 11, 2026)
kiem("xem trước: KHÔNG ghi gì (cả công nhật lẫn khoán)",
     {dt: {n: dict(v) for n, v in F.bang(dt).items()} for dt in truoc} == truoc and not r["da_luu"])
kiem("… công nhật: đúng 2 phiếu NHÁP tháng 11 sẽ đổi (bỏ phiếu đã duyệt, phiếu tháng 10)",
     sorted(x["name"] for x in r["cong_nhat"]["doi"]) == ["PLC-N0", "PLC-N1"], str(r["cong_nhat"]["doi"])[:300])
kiem("… báo phiếu chưa nhập Ngày sản xuất (chuyên cần / hỗ trợ việc làm tính theo ô này)",
     r["thieu_ngay_sx"]["cong_nhat"] == ["PLC-N0"] and "chưa nhập Ngày sản xuất" in o and "PLC-N0" in o, o[-400:])
if PL:
    kh = r["khoan"]
    kiem("… khoán: phiếu nháp tính lại bằng controller THẬT của sx — tiền ăn 2 ca × 30.000 = 60.000 (đang ghi 40.000)",
         [x["name"] for x in kh["doi"]] == ["PL-2026-11-HR-EMP-9"]
         and ("tien_an", 40_000, 60_000, 20_000) in kh["doi"][0]["diff"], str(kh["doi"])[:400])
    kiem("… phiếu khoán lỗi (dòng lạc tháng) → in lỗi, không chặn phiếu khác; phiếu đã duyệt không đụng",
         [x["name"] for x in kh["loi"]] == ["PL-2026-11-LOI"] and "LỖI PL-2026-11-LOI" in o
         and kh["so_phieu"] == 2, str(kh)[:300])
    kiem("… khoán chưa nhập Ngày sản xuất cũng báo", r["thieu_ngay_sx"]["khoan"] == ["PL-2026-11-LOI"])
r, o = chay(QC.tinh_lai_thang, 11, 2026, luu=1)
b = F.bang("SalaryDay")
kiem("luu=1: phiếu nháp tháng 11 lưu số theo quy chế (2 ăn trưa 30.000 + 1 ăn tối 15.000); phiếu đã duyệt, tháng 10 "
     "giữ nguyên", b["PLC-N1"]["anca"] == 75_000 and b["PLC-DUYET"]["anca"] == 40_000 and b["PLC-T10"]["anca"] == 40_000
     and r["da_luu"], str(b["PLC-N1"]["anca"]))
if PL:
    k = F.bang("SX Phieu Luong")
    kiem("… khoán lưu tiền ăn 60.000 + tổng mới; phiếu đã duyệt giữ 40.000; phiếu lỗi không lưu",
         k["PL-2026-11-HR-EMP-9"]["tien_an"] == 60_000 and k["PL-2026-11-HR-EMP-9"]["tong_tien"] == 460_000
         and k["PL-2026-11-HR-EMP-8"]["tien_an"] == 40_000 and k["PL-2026-11-LOI"]["tien_an"] == 40_000,
         str((k["PL-2026-11-HR-EMP-9"]["tien_an"], k["PL-2026-11-HR-EMP-9"]["tong_tien"])))
else:
    print("  (bỏ qua phần lương khoán — không thấy mã app sx cạnh repo ns)")
r, o = chay(QC.tinh_lai_thang, 11, 2026)
kiem("chạy lại sau khi lưu: không còn phiếu nào đổi", not r["cong_nhat"]["doi"] and not r["khoan"]["doi"],
     str(r["khoan"]["doi"])[:200])

print("QUYCHE-OK" if not hong else f"QUYCHE: {hong} HỎNG")
sys.exit(1 if hong else 0)
