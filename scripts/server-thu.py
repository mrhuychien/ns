"""Server THỬ cho bài test trình duyệt (scripts/test-giaodien.mjs) — chạy API THẬT của ns trên Frappe giả.

Không cần bench: phục vụ
  · GET  /ns-assets/<phiên bản>/*  → renderer THẬT khai ở hooks.py (ns/asset_renderer.py)
  · GET  /assets/ns/ns/*           → ns/public/ns/* (bỏ ?v=), giữ một năm như nginx của bench
  · GET  /ns, /phieuluong          → render CHÍNH www/*.html bằng jinja2 (templates/web.html giả tối thiểu) với context
                                     của CHÍNH www/*.py — asset_base, NS_CONTEXT, build handshake là bản thật
  · GET  /vaoluong                 → trang link đăng nhập một chạm (tự chứa — không kế thừa web.html)
  · POST /api/method/<dotted>      → gọi hàm Python thật; lỗi trả như Frappe (403 PermissionError, 417 ValidationError,
                                     404 DoesNotExist, 401 AuthenticationError, 429 rate limit, kèm _server_messages)
                                     để lib/api.js đọc đúng như production. Như Frappe: Guest chỉ gọi được hàm
                                     allow_guest; phiên đã đăng nhập phải gửi đúng X-Frappe-CSRF-Token (400 nếu sai);
                                     hàm đổi người đăng nhập (login_as) → Set-Cookie sid mới
  · POST /api/method/logout        → xoá cookie
  · GET  /__test/dang_nhap?u=…      → đặt cookie phiên (người dùng giả); /__test/goi → nhật ký lượt gọi API
Người dùng của request = cookie `sid`. Một luồng (HTTPServer, không Threading): state frappe giả là biến toàn cục.

Chạy: python3 -B scripts/server-thu.py <port>   (test-giaodien.mjs tự bật / tắt)
"""
import json
import os
import sys
import traceback
import types
from datetime import date
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asset_gia  # noqa: E402
import fakefrappe as F  # noqa: E402

import jinja2  # noqa: E402

fr = F.cai()
asset_gia.cai()                                  # ns.py, phieuluong.py lấy asset_base ở đây
# SX Settings của site TRƯỚC khi ghi số quy chế 09/TB-HGC (ns.quy_che.kiem sua=1): ăn ca 20.000 / ăn đêm 10.000 — giữ số
# trên lịch như các kịch bản cũ; số theo quy chế (30.000 / 15.000) kiểm ở scripts/test-quyche.py, test-phieuluong.py.
_sx, _sxu = types.ModuleType("sx"), types.ModuleType("sx.utils")
_sx.__path__ = []
_sxu.get_settings = lambda: F.Doc(tien_an_ca=20000, tien_an_dem=10000)
sys.modules["sx"], sys.modules["sx.utils"] = _sx, _sxu
HONG_GHI = set()   # tên phiếu mà lượt GHI giá sẽ hỏng (như savepoint lùi bên sx) — /__test/gia-hong?ten=… đặt
BANG_GIA = {}      # "bảng đơn giá" GIẢ cho nút Tính lại giá: mã hàng → giá (âm = bảng không tra ra giá). /__test/gia đặt.


def _tinh_lai_gia(names, ghi=False, chenh=None):
    """Bản GIẢ của sx.api.tinhlaigia.tinh_lai — trả đúng SHAPE kết quả để thử GIAO DIỆN của ns. Luật thật (bảng hiệu
    lực theo ngày, cách làm, giá tạm, validate của phiếu, bảng ghi hộp, savepoint) kiểm ở repo sx: test-tinhlaigia.py."""
    ra = {"ghi": bool(ghi), "so_xet": 0, "phieu": [], "da_duyet": [], "bo_qua": [], "loi": [], "da_ghi": 0, "ma": [],
          "khong_gia": [], "no_gia": []}
    viec = []
    for n in names:
        d = F.bang("SX Phieu Luong").get(n)
        if not d:
            ra["loi"].append({"name": n, "loi": "Không tìm thấy phiếu."})
            continue
        if d["docstatus"] == 2:
            ra["bo_qua"].append({"name": n, "ly_do": "Đã huỷ"})
            continue
        ai = {"name": n, "employee": d.get("employee"), "ten": d.get("ten_nhan_vien") or d.get("employee")}
        doi = []
        for r in d.get("chi_tiet") or []:
            sp, cu, moi = r.get("san_pham"), r.get("don_gia") or 0, BANG_GIA.get(r.get("san_pham"))
            if not sp or r.get("theo_gio"):
                continue
            x = {"san_pham": sp, "ten": r.get("ten_san_pham") or sp, "cach_lam": r.get("cach_lam") or "",
                 "so_luong": r.get("so_luong") or 0}
            if not cu:
                if d["docstatus"] == 0:
                    ra["no_gia"].append(dict(x, co_gia=bool(moi and moi > 0), so_phieu=1))
            elif moi is None:
                continue
            elif moi < 0:
                if d["docstatus"] == 0:
                    ra["khong_gia"].append(dict(x, gia=cu, so_phieu=1))
            elif moi != cu:
                doi.append((r, dict(x, gia_cu=cu, gia_moi=moi, so_ngay=1, chenh=(moi - cu) * x["so_luong"])))
        c = sum(x["chenh"] for _r, x in doi)
        if d["docstatus"] == 1:
            if doi:
                ra["da_duyet"].append(dict(ai, so_dong=len(doi), doi=[x for _r, x in doi], chenh_sp=c))
            continue
        ra["so_xet"] += 1
        if not doi:
            continue
        e = dict(ai, so_dong=len(doi), doi=[x for _r, x in doi], luong_sp_cu=d.get("luong_san_pham") or 0,
                 luong_sp_moi=(d.get("luong_san_pham") or 0) + c, thuc_nhan_cu=d.get("luong_thuc_nhan") or 0,
                 thuc_nhan_moi=(d.get("luong_thuc_nhan") or 0) + c, chenh=c, da_ghi=0, loi=None)
        ra["phieu"].append(e)
        ra["ma"] += [dict({k: v for k, v in x.items() if k != "so_ngay"}, so_phieu=1) for _r, x in doi]
        viec.append((d, doi, e, c))
    ra["tong_chenh"] = int(sum(e["chenh"] for e in ra["phieu"]))
    if not ghi:
        return ra
    if chenh is None or int(float(chenh)) != ra["tong_chenh"]:
        fr.throw(f"Số tính lại đã khác lúc xem trước (chênh thực nhận lúc xem {chenh} đ, bây giờ {ra['tong_chenh']} đ) — "
                 "bảng đơn giá hoặc phiếu vừa đổi. Chưa ghi gì; bấm Tính lại giá để xem lại.")
    for d, doi, e, c in viec:
        if e["name"] in HONG_GHI:
            e["loi"] = "phiếu hỏng lúc lưu (thử)"
            continue
        for r, x in doi:
            r["don_gia"], r["thanh_tien"] = x["gia_moi"], x["gia_moi"] * x["so_luong"]
        for k in ("luong_san_pham", "tong_tien", "luong_thuc_nhan"):
            d[k] = (d.get(k) or 0) + c
        e["da_ghi"] = 1
        ra["da_ghi"] += 1
    return ra


_sxa, _sxt = types.ModuleType("sx.api"), types.ModuleType("sx.api.tinhlaigia")
_sxa.__path__ = []
_sxt.tinh_lai = _tinh_lai_gia
sys.modules["sx.api"], sys.modules["sx.api.tinhlaigia"] = _sxa, _sxt
M = F.nap_ns()
W_NS = F.nap("ns.www.ns", os.path.join(F.GOC, "ns", "www", "ns.py"))
W_PL = F.nap("ns.www.phieuluong", os.path.join(F.GOC, "ns", "www", "phieuluong.py"))
W_VL = F.nap("ns.www.vaoluong", os.path.join(F.GOC, "ns", "www", "vaoluong.py"))
W_IN = F.nap("ns.www.inphieuluong", os.path.join(F.GOC, "ns", "www", "inphieuluong.py"))
PUB = os.path.join(F.GOC, "ns", "public", "ns")
GOI = []

WEB_HTML = """<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>{% block title %}{% endblock %}</title>
{% block head_include %}{% endblock %}</head><body>
{% block navbar %}<nav class="navbar navbar-light">NAVBAR ERPNext</nav>{% endblock %}
<main class="page-content">{% block page_content %}{% endblock %}</main>
{% block footer %}<footer class="web-footer">FOOTER</footer>{% endblock %}</body></html>"""
ENV = jinja2.Environment(loader=jinja2.ChoiceLoader([
    jinja2.DictLoader({"templates/web.html": WEB_HTML}),
    jinja2.FileSystemLoader(os.path.join(F.GOC, "ns", "www")),
]), autoescape=False)


def seed_thong():
    """sx D248 — Đào Quang Thông: CÔNG NHẬT được thêm vào bảng ghi hộp công khoán → hai phiếu một tháng.
    T11/2026 (đã duyệt): công nhật trừ bảo hiểm 525.000 + khoán bảo hiểm 0. T12/2026 (nháp): mới có phiếu khoán."""
    D = date
    F.them_user("thong@x", [], full_name="Đào Quang Thông")
    F.them("Employee", "HR-EMP-00078", employee_name="Đào Quang Thông", status="Active", department="Công nhật - HGC",
           ns_tai_khoan="thong@x", date_of_joining="2024-05-01", **{"custom_bảo_hiểm": 525_000})
    F.them("SX Cong Nhat Ghi Hop", "them-1", parent="SX Settings", parenttype="SX Settings",
           parentfield="them_ghi_hop", employee="HR-EMP-00078", ten_nhan_vien="Đào Quang Thông")
    F.them("SalaryDay", "PLC-0078", employee="HR-EMP-00078", month=11, year=2026, docstatus=1, status="",
           ngaysanxuat=26, congngay=24, lamthem=0, luongcoban=6_500_000, luongngaycong=6_000_000, anca=480_000,
           tongtien=6_480_000, baohiem=525_000, tienphat=0, tongkhautru=525_000, luongthucnhan=5_955_000,
           chamcong=[], bangghiloiphat=[])
    for thang, ds, tien in ((11, 1, 800_000), (12, 0, 300_000)):
        F.them("SX Phieu Luong", f"PL-2026-{thang}-HR-EMP-00078", employee="HR-EMP-00078",
               ten_nhan_vien="Đào Quang Thông", thang=thang, nam=2026, docstatus=ds,
               trang_thai="Đã duyệt" if ds else "Nháp", ngay_cong=0, ngay_san_xuat=26, luong_san_pham=tien,
               tien_an=0, tong_tien=tien, bao_hiem=0, tien_phat=0, tong_khau_tru=0, luong_thuc_nhan=tien,
               chi_tiet=[dict(ngay=D(2026, thang, 5), san_pham="TP-SEN", ten_san_pham="Bánh đậu xanh sen",
                              cach_lam="Máy", so_luong=tien // 1000, don_gia=1000, thanh_tien=tien)],
               dong=[dict(ngay=D(2026, thang, 5), thu="", an_ca=0, an_dem=0, tien_an=0, luong_sp=tien, he_so=1,
                          thu_nhap_ngay=tien)], phat=[])


def seed_dai():
    """Phiếu khoán DÀI (26 ngày, 3–4 sản phẩm / ngày, tên dài) của An tháng 9/2026 — bản in phải sang trang hai mà không
    mất ngày nào (bảng Từng ngày hai cột, tự ngắt trang)."""
    sp = [("Bánh đậu xanh Rồng Vàng Hoàng Gia hộp 200g", "Máy", 1200), ("Bánh đậu xanh hộp 310g đặc biệt", "Tay", 1850),
          ("Bánh khảo nhân đậu xanh 250g", "Máy", 950), ("Kẹo lạc vừng thanh 180g", "Tay", 1400),
          ("Dán tem + bọc màng co hộp quà loại lớn", "", 300)]
    thu = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
    ct, dong, tong = [], [], 0
    for d in range(1, 27):
        ng, lsp = date(2026, 9, d), 0
        for i in range(3 + d % 2):
            ten, cl, gia = sp[(d + i) % len(sp)]
            sl = 50 + (d * 37 + i * 91) % 250
            ct.append(dict(ngay=ng, san_pham=f"SP{(d + i) % len(sp)}", ten_san_pham=ten, cach_lam=cl, so_luong=sl,
                           don_gia=gia, thanh_tien=sl * gia))
            lsp += sl * gia
        hs = 1.2 if ng.weekday() == 6 else 1
        dong.append(dict(ngay=ng, thu=thu[ng.weekday()], an_ca=1, an_dem=0, tien_an=20_000, luong_sp=lsp, he_so=hs,
                         thu_nhap_ngay=round(lsp * hs) + 20_000))
        tong += round(lsp * hs)
    F.them("SX Phieu Luong", "PL-2026-9-HR-EMP-00001", employee="HR-EMP-00001", ten_nhan_vien="Nguyễn Thị An",
           thang=9, nam=2026, docstatus=1, trang_thai="Đã duyệt", ngay_cong=26, ngay_san_xuat=26, luong_san_pham=tong,
           tien_an=520_000, chuyen_can=200_000, tong_tien=tong + 720_000, bao_hiem=0, tien_phat=0, tong_khau_tru=0,
           luong_thuc_nhan=tong + 720_000, chi_tiet=ct, dong=dong, phat=[])


def seed_vp():
    """Người ĐÃ CÓ tài khoản phần mềm (báo lỗi 05/12/2026) — thêm lên trên seed():
    · Lê Kế Toán: tài khoản Desk kt@cty.vn (không SĐT), hồ sơ ghi User ID, CHƯA cấp xem lương;
    · Vũ Thủ Quỹ: tài khoản Desk tq@cty.vn, hồ sơ ghi User ID, nhưng xem lương lại gắn tài khoản công nhân tạo thêm
      theo SĐT (đúng tình trạng bị báo: đăng nhập tq@cty.vn không xem được lương);
    · Đỗ Thị Văn Thư: tài khoản Desk vt@cty.vn, hồ sơ KHÔNG ghi gì → phải tìm tài khoản theo tên."""
    F.them("Role", "NS Cong Nhan", role_name="NS Cong Nhan", desk_access=0, home_page="phieuluong")
    F.them_user("kt@cty.vn", ["HR User"], full_name="Lê Kế Toán")
    F.them_user("tq@cty.vn", ["HR User"], full_name="Vũ Thủ Quỹ")
    F.them_user("vt@cty.vn", ["HR User"], full_name="Đỗ Thị Văn Thư")
    F.them_user("0977777777@ns.local", ["NS Cong Nhan"], username="0977777777", mobile_no="0977777777",
                full_name="Vũ Thủ Quỹ")
    F.them("Employee", "HR-EMP-00021", employee_name="Lê Kế Toán", status="Active", department="Văn phòng - HGC",
           cell_number="0955555555", user_id="kt@cty.vn")
    F.them("Employee", "HR-EMP-00022", employee_name="Vũ Thủ Quỹ", status="Active", department="Văn phòng - HGC",
           cell_number="0977777777", user_id="tq@cty.vn", ns_tai_khoan="0977777777@ns.local")
    F.them("Employee", "HR-EMP-00023", employee_name="Đỗ Thị Văn Thư", status="Active", department="Văn phòng - HGC",
           cell_number="0933000111")


def seed():
    """Dữ liệu mẫu: một công nhân khoán (An), một công nhật (Bình), một người chưa có tài khoản (Cường)."""
    F.don_dep()
    D = date
    for r, d in (("System Manager", 1), ("HR Manager", 1), ("HR User", 1), ("SX Vao Hop", 0)):
        F.them("Role", r, role_name=r, desk_access=d)
    F.CONF["ns_in_ten_cong_ty"] = "Công ty Cổ phần Hoàng Giang"       # tên in trên đầu phiếu lương (/inphieuluong)
    F.them_user("ql@x", ["HR Manager"], full_name="Chị Quản Lý")
    F.them_user("hr@x", ["HR User"], full_name="Anh Nhân Sự")
    F.them_user("an@x", ["SX Vao Hop"], username="0912345678", mobile_no="0912345678", full_name="Nguyễn Thị An")
    F.them_user("binh@x", [], username="0987654321", mobile_no="0987654321", full_name="Trần Văn Bình")
    F.them_user("lac@x", [], full_name="Tài khoản lạc")
    F.them("Employee", "HR-EMP-00001", employee_name="Nguyễn Thị An", status="Active", department="Công khoán - HGC",
           cell_number="0912345678", ns_tai_khoan="an@x", date_of_joining="2024-03-01")
    F.them("Employee", "HR-EMP-00002", employee_name="Trần Văn Bình", status="Active", department="Văn phòng - HGC",
           cell_number="0987654321", ns_tai_khoan="binh@x", date_of_joining="2023-01-10")
    F.them("Employee", "HR-EMP-00003", employee_name="Lê Văn Cường", status="Active", department="Công khoán - HGC",
           cell_number="0901 234 567", date_of_joining="2025-06-01")
    F.them("Employee", "HR-EMP-00004", employee_name="Phạm Không Số", status="Active", department="Văn phòng - HGC",
           cell_number=None)
    F.bang("NS Ma Dang Nhap")                                   # site đã migrate DocType link đăng nhập
    F.them("Department", "Công khoán - HGC", is_group=0)
    F.them("Department", "Văn phòng - HGC", is_group=0)

    # Phiếu khoán T11 của An (đã duyệt) — đúng bộ dữ liệu của test-phieuluong.mjs bên app sx (D234)
    F.them("SX Phieu Luong", "PL-2026-11-HR-EMP-00001", employee="HR-EMP-00001", ten_nhan_vien="Nguyễn Thị An",
           thang=11, nam=2026, docstatus=1, trang_thai="Đã duyệt", ngay_cong=2.5, ngay_san_xuat=0,
           luong_san_pham=15_772_400, tien_an=50_000, chuyen_can=0, ho_tro_ngay_cong=0, thuong_tham_nien=0,
           ho_tro=0, tien_phat=0, bao_hiem=0, tong_tien=15_822_400, tong_khau_tru=0, luong_thuc_nhan=15_822_400,
           ghi_chu="",
           chi_tiet=[
               dict(ngay=D(2026, 11, 1), san_pham="TP-SEN", ten_san_pham="Bánh đậu xanh sen", cach_lam="Máy",
                    so_luong=110, don_gia=1200, thanh_tien=132_000),
               dict(ngay=D(2026, 11, 1), theo_gio=1, so_gio=2.5, ten_san_pham="Làm theo giờ", don_gia=33_000,
                    thanh_tien=82_500),
               dict(ngay=D(2026, 11, 2), san_pham="TP-TT", ten_san_pham="Bánh TT", cach_lam="Tay", so_luong=5,
                    don_gia=0, thanh_tien=0),
               dict(ngay=D(2026, 11, 2), theo_gio=1, so_gio=3, ten_san_pham="Làm theo giờ", don_gia=30_000,
                    thanh_tien=90_000),
               dict(ngay=D(2026, 11, 4), san_pham="TP-DB",
                    ten_san_pham="Bánh trung thu nhân đậu xanh sầu riêng trứng muối đặc biệt hộp bốn cái",
                    cach_lam="Máy hỗ trợ", so_luong=1234, don_gia=12_500, thanh_tien=15_425_000),
               dict(ngay=D(2026, 11, 4), san_pham="TP-LA", ten_san_pham="Bánh <i>lạ</i>", cach_lam=None,
                    so_luong=10, don_gia=1250, thanh_tien=12_500)],
           dong=[
               dict(ngay=D(2026, 11, 1), thu="Chủ nhật", an_ca=1, an_dem=0, tien_an=20_000, luong_sp=214_500,
                    he_so=1.2, thu_nhap_ngay=277_400),
               dict(ngay=D(2026, 11, 2), thu="Thứ 2", an_ca=0, an_dem=0, tien_an=0, luong_sp=90_000, he_so=1,
                    thu_nhap_ngay=90_000),
               dict(ngay=D(2026, 11, 3), thu="Thứ 3", an_ca=1, an_dem=1, tien_an=30_000, luong_sp=0, he_so=1,
                    thu_nhap_ngay=30_000),
               dict(ngay=D(2026, 11, 4), thu="Thứ 4", an_ca=0, an_dem=0, tien_an=0, luong_sp=15_437_500, he_so=1,
                    thu_nhap_ngay=15_437_500)],
           phat=[])
    F.them("SX Phieu Luong", "PL-2026-10-HR-EMP-00001", employee="HR-EMP-00001", ten_nhan_vien="Nguyễn Thị An",
           thang=10, nam=2026, docstatus=1, ngay_cong=24, luong_san_pham=7_000_000, tien_an=480_000,
           chuyen_can=300_000, tong_tien=7_780_000, bao_hiem=500_000, tien_phat=20_000, tong_khau_tru=520_000,
           luong_thuc_nhan=7_260_000, chi_tiet=[], dong=[],
           phat=[dict(ly_do="Hộp móp", so_luong=2, gia_tien=10_000, thanh_tien=20_000)])
    F.them("SX Phieu Luong", "PL-2026-12-HR-EMP-00001", employee="HR-EMP-00001", ten_nhan_vien="Nguyễn Thị An",
           thang=12, nam=2026, docstatus=0, luong_thuc_nhan=1_000_000, tong_tien=1_000_000, chi_tiet=[], dong=[],
           phat=[])                                                        # nháp — công nhân không thấy
    F.them("SalaryDay", "PLC-0010", employee="HR-EMP-00002", month=10, year=2026, docstatus=1, status="",
           ngaysanxuat=26, congngay=24, lamthem=1.5, luongcoban=6_500_000, luongngaycong=6_000_000,
           luonglamthem=450_000, anca=480_000, chuyencan=200_000, hotro=300_000, thuongkhac=100_000,
           tongtien=7_530_000, baohiem=550_000, tienphat=30_000, tongkhautru=580_000, luongthucnhan=6_950_000,
           luongck=5_000_000,
           # Chấm công KHỚP công thức tháng (ns.salaryday.tinh_lai): 23 ngày thường đủ công + 2 nửa công (3, 17/10) =
           # 24 công → 6.000.000; Chủ nhật 4/10 + 4 giờ làm thêm (2 + 2) = 1,5 × 250.000 × 1,2 = 450.000; ăn ca 24 ×
           # 20.000 = 480.000 — lịch tiền ước tính từng ngày cộng lại ĐÚNG ba khoản đó (✓)
           chamcong=[dict(ngaycc=D(2026, 10, d), congngay=0.5 if d in (3, 17) else 1, themgio=2 if d in (1, 2) else 0)
                     for d in range(1, 30) if d not in (11, 18, 25)],
           bangghiloiphat=[dict(noidung="Đi muộn", soluong=3, giatien=10_000, thanhtienphat=30_000)])
    # Công nhật tạm tính T11 của Bình (nháp): /chamcong2 đã ghi tới 12/11 nhưng tiền mới tính tới lần kế toán lưu trước
    F.them("SalaryDay", "PLC-0011", employee="HR-EMP-00002", month=11, year=2026, docstatus=0, status="",
           ngaysanxuat=0, congngay=8, lamthem=0, luongcoban=6_500_000, luongngaycong=2_000_000, anca=160_000,
           tongtien=2_160_000, tongkhautru=0, luongthucnhan=2_160_000, luongck=0,
           # 24/11 (thứ Ba) là ngày lễ tính như Chủ nhật (SX Settings mặc định 01/01, 27/07, 24/11)
           chamcong=[dict(ngaycc=D(2026, 11, d), congngay=1, themgio=0) for d in [*range(2, 13), 24] if d != 8],
           bangghiloiphat=[])


# Màn hồ sơ gọi nhan_vien.chi_tiet (cả bộ cảnh báo / bổ sung) — ngoài phạm vi test này nên trả mẫu đúng SHAPE thật.
def _chi_tiet_mau(name):
    e = F.DB["Employee"][name]
    return {"name": name, "employee_name": e["employee_name"], "department": e["department"], "status": "Active",
            "loai_luong": "Khoán" if "khoán" in e["department"] else "Nhật", "tham_nien_nam": 2.7, "canh_bao": [],
            "thieu": [], "pct_du": 100, "field_co": ["first_name"], "tuy_chon": {}, "ns_giay_to": [],
            "first_name": e["employee_name"], "image": None}


GIA = {
    "ns.api.nhan_vien.chi_tiet": lambda name: _chi_tiet_mau(name),
    "ns.api.viec.tong_hop": lambda: {"co_do": False, "nhom": []},
}


def goi_ham(dotted, args):
    if dotted in GIA:
        return GIA[dotted](**args)
    mod, _, ten = dotted.rpartition(".")
    if not mod.startswith("ns.api."):
        raise F.PermissionError(f"Không được gọi {dotted}")
    m = F.nap(mod)
    return getattr(m, ten)(**args)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _user(self):
        c = SimpleCookie(self.headers.get("Cookie") or "")
        return unquote(c["sid"].value) if "sid" in c and c["sid"].value else "Guest"

    def _gui(self, code, body, ctype="text/html; charset=utf-8", them=None):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        for k, v in (them or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if p.startswith("/assets/ns/ns/"):
            f = os.path.normpath(os.path.join(PUB, p[len("/assets/ns/ns/"):]))
            if not f.startswith(PUB) or not os.path.isfile(f):
                return self._gui(404, "404")
            ct = "text/javascript" if f.endswith(".js") else "text/css" if f.endswith(".css") else "text/plain"
            return self._gui(200, open(f, "rb").read(), ct + "; charset=utf-8", {"Cache-Control": "max-age=31536000"})
        if p.startswith("/ns-assets/"):
            r = asset_gia.tra(p, dict(self.headers))
            if r is None:                         # hooks.py không khai renderer nào nhận địa chỉ này
                return self._gui(404, "404")
            dau = {k: v for k, v in r.headers.items() if k.lower() not in ("content-type", "content-length")}
            return self._gui(r.status_code, asset_gia.than(r), r.headers["Content-Type"], dau)
        if p == "/__test/dang_nhap":
            return self._gui(200, "ok", them={"Set-Cookie": f"sid={q.get('u', '')}; Path=/"})
        if p == "/__test/goi":
            return self._gui(200, json.dumps(GOI), "application/json")
        if p == "/__test/seed":
            seed()
            GOI.clear()
            BANG_GIA.clear()
            HONG_GHI.clear()
            return self._gui(200, "ok")
        if p == "/__test/gia-hong":
            HONG_GHI.add(q.get("ten") or "")
            return self._gui(200, "ok")
        if p == "/__test/gia":                    # "bảng đơn giá" giả: /__test/gia?TP-SEN=1200&TP-LA=-1 (âm = mất giá)
            BANG_GIA.update({k: int(v) for k, v in q.items()})
            return self._gui(200, json.dumps(BANG_GIA), "application/json")
        if p == "/__test/thong":                  # thêm bộ dữ liệu sx D248 (công nhật có cả phiếu khoán) lên trên seed
            if "nhat12" in q:                     # ?nhat12=<bảo hiểm>: phiếu công nhật NHÁP tháng 12 của Thông
                F.bang("SalaryDay").pop("PLC-0078-T12", None)
                F.them("SalaryDay", "PLC-0078-T12", employee="HR-EMP-00078", month=12, year=2026, docstatus=0,
                       status="", congngay=3, luongngaycong=750_000, tongtien=750_000, baohiem=int(q["nhat12"]),
                       tongkhautru=int(q["nhat12"]), luongthucnhan=750_000 - int(q["nhat12"]), chamcong=[],
                       bangghiloiphat=[])
            else:
                seed_thong()
            return self._gui(200, "ok")
        if p == "/__test/vp":                     # thêm ba người văn phòng đã có tài khoản phần mềm
            seed_vp()
            return self._gui(200, "ok")
        if p == "/__test/dai":                    # thêm phiếu khoán dài 26 ngày (bản in nhiều trang)
            seed_dai()
            return self._gui(200, "ok")
        if p == "/__test/conf":                   # đặt site_config giả: /__test/conf?ns_cong_nhan_xem_nhap=0
            for k, v in q.items():                # ?xoa=<khoá> → bỏ khoá đó (về mặc định)
                if k == "xoa":
                    F.CONF.pop(v, None)
                else:
                    F.CONF[k] = int(v)
            return self._gui(200, json.dumps(F.CONF), "application/json")
        if p == "/__test/sua":                    # sửa thẳng ô SỐ của một bản ghi: /__test/sua?dt=…&name=…&<ô>=<số>
            d = F.DB[q.pop("dt")][q.pop("name")]
            d.update({k: int(v) for k, v in q.items()})
            return self._gui(200, "ok")
        if p == "/__test/db":
            return self._gui(200, json.dumps(F.DB.get(q["dt"], {}).get(q["name"]), default=str), "application/json")
        if p in ("/ns", "/phieuluong"):
            F.dang_nhap(self._user())
            fr.form_dict = F.Doc(q)
            fr.local.flags.redirect_location = None
            ctx = F.Doc()
            try:
                (W_NS if p == "/ns" else W_PL).get_context(ctx)
            except F.Redirect:
                return self._gui(302, "", them={"Location": fr.local.flags.redirect_location})
            html = ENV.get_template("ns.html" if p == "/ns" else "phieuluong.html").render(
                frappe=fr, **ctx)
            return self._gui(200, html)
        if p == "/inphieuluong":                  # trang in phiếu lương (tự chứa)
            F.dang_nhap(self._user())
            fr.form_dict = F.Doc(q)
            fr.local.flags.redirect_location = None
            ctx = F.Doc()
            try:
                W_IN.get_context(ctx)
            except F.Redirect:
                return self._gui(302, "", them={"Location": fr.local.flags.redirect_location})
            except F.PermissionError as e:
                return self._gui(403, f"<!doctype html><title>403</title><h1 id='cam'>{e}</h1>")
            return self._gui(200, ENV.get_template("inphieuluong.html").render(frappe=fr, **ctx))
        if p == "/vaoluong":
            F.dang_nhap(self._user())
            fr.form_dict = F.Doc(q)
            ctx = F.Doc()
            W_VL.get_context(ctx)
            return self._gui(200, ENV.get_template("vaoluong.html").render(frappe=fr, **ctx))
        if p == "/__test/link":                   # link hiện tại của một tài khoản (đọc thẳng "__Auth" giả)
            ma = F.AUTH.get(("NS Ma Dang Nhap", q.get("u", ""), "ma"))
            return self._gui(200, json.dumps({"ma": ma}), "application/json")
        if p == "/login":
            return self._gui(200, "<!doctype html><title>Đăng nhập</title><h1 id='login'>Đăng nhập</h1>")
        return self._gui(404, "404")

    def do_POST(self):
        p = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if p == "/api/method/logout":
            GOI.append({"method": "logout", "user": self._user(), "csrf": self.headers.get("X-Frappe-CSRF-Token")})
            return self._gui(200, json.dumps({}), "application/json", {"Set-Cookie": "sid=; Path=/; Max-Age=0"})
        if not p.startswith("/api/method/"):
            return self._gui(404, "404")
        dotted = p[len("/api/method/"):]
        try:
            args = json.loads(raw or b"{}")
        except ValueError:
            args = {}
        user = self._user()
        F.dang_nhap(user)
        csrf = self.headers.get("X-Frappe-CSRF-Token")
        GOI.append({"method": dotted, "args": args, "user": user, "csrf": csrf})
        if user != "Guest" and csrf != "csrf-test":        # frappe.auth.validate_csrf_token
            return self._gui(400, json.dumps({"exc_type": "CSRFTokenError", "_server_messages": json.dumps(
                [json.dumps({"message": "Invalid Request"})])}), "application/json")
        try:
            if user == "Guest" and dotted not in GIA:          # Frappe: Guest chỉ gọi được hàm allow_guest
                mod, _, ten = dotted.rpartition(".")
                fn = getattr(F.nap(mod), ten, None) if mod.startswith("ns.api.") else None
                if not (getattr(fn, "whitelist", None) or {}).get("allow_guest"):
                    raise F.PermissionError("Not permitted")
            kq = goi_ham(dotted, args)
            them = {"Set-Cookie": f"sid={F.NGUOI['u']}; Path=/"} if F.NGUOI["u"] != user else None   # login_as
            return self._gui(200, json.dumps({"message": kq}, default=str), "application/json", them)
        except F.Loi as e:
            code = (403 if isinstance(e, F.PermissionError) else 404 if isinstance(e, F.DoesNotExistError)
                    else 401 if isinstance(e, F.AuthenticationError) else 429 if isinstance(e, F.TooManyRequestsError)
                    else 417)
            msg = json.dumps([json.dumps({"message": str(e)})])
            return self._gui(code, json.dumps({"exc_type": type(e).__name__, "_server_messages": msg}),
                             "application/json")
        except Exception as e:  # lỗi code thật → 500 + traceback để test in ra
            traceback.print_exc()
            return self._gui(500, json.dumps({"exc_type": type(e).__name__, "exception": str(e)}), "application/json")


if __name__ == "__main__":
    seed()
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8124
    srv = HTTPServer(("127.0.0.1", port), H)
    print(f"server-thu: http://127.0.0.1:{port}", flush=True)
    srv.serve_forever()
