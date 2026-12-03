"""In phiếu lương công nhật + công khoán (ns/in_phieu.py, trang /inphieuluong) — yêu cầu 01/12/2026.

Phiếu in ra là giấy tờ trả lương: sai một chữ số, sai "bằng chữ", lẫn phiếu tạm tính với phiếu đã duyệt, hay lộ phiếu
cho người ngoài phòng nhân sự đều là chuyện thật. Canh:
  · số tiền bằng chữ tiếng Việt đúng quy tắc (mốt, lăm, lẻ, mười, không trăm …) trên hàng loạt số, kể cả âm / 0;
  · số trên phiếu in = view-model (cùng số màn hình /ns, /phieuluong): khoản thu nhập / khấu trừ, tổng, thực nhận, chuyển
    khoản + tiền mặt; khoán: bảng sản lượng + dòng phụ trội Chủ nhật / lễ cộng ra ĐÚNG lương sản phẩm;
  · phiếu nháp ghi TẠM TÍNH (cả dấu chìm), phiếu đã duyệt ghi Đã duyệt;
  · trang: khách → đăng nhập rồi quay lại đúng trang; người không có vai HR → 403; nhiều phiếu giữ đúng thứ tự, phiếu
    không có ghi riêng; khổ A4 có bảng từng ngày, A5 không; dữ liệu có thẻ HTML được thoát (không chạy được mã).
Chạy: python3 scripts/test-inphieu.py
"""
import os
import sys
from datetime import date

import jinja2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


fr = F.cai()
F.nap_ns()
F.nap("ns.salaryday")
IN = F.nap("ns.in_phieu")
W = F.nap("ns.www.inphieuluong", os.path.join(F.GOC, "ns", "www", "inphieuluong.py"))
ENV = jinja2.Environment(loader=jinja2.FileSystemLoader(os.path.join(F.GOC, "ns", "www")), autoescape=False)

print("-- số tiền bằng chữ --")
MAU = {
    0: "Không đồng", 5: "Năm đồng", 10: "Mười đồng", 11: "Mười một đồng", 15: "Mười lăm đồng",
    21: "Hai mươi mốt đồng", 24: "Hai mươi bốn đồng", 25: "Hai mươi lăm đồng", 101: "Một trăm lẻ một đồng",
    105: "Một trăm lẻ năm đồng", 110: "Một trăm mười đồng", 115: "Một trăm mười lăm đồng", 1000: "Một nghìn đồng",
    1005: "Một nghìn không trăm lẻ năm đồng", 1050: "Một nghìn không trăm năm mươi đồng",
    10_000: "Mười nghìn đồng", 105_000: "Một trăm lẻ năm nghìn đồng",
    1_000_000: "Một triệu đồng", 1_000_005: "Một triệu không trăm lẻ năm đồng",
    6_950_000: "Sáu triệu chín trăm năm mươi nghìn đồng",
    7_530_000: "Bảy triệu năm trăm ba mươi nghìn đồng",
    15_822_400: "Mười lăm triệu tám trăm hai mươi hai nghìn bốn trăm đồng",
    12_345_678: "Mười hai triệu ba trăm bốn mươi lăm nghìn sáu trăm bảy mươi tám đồng",
    1_000_000_000: "Một tỷ đồng", 2_001_500_000: "Hai tỷ không trăm lẻ một triệu năm trăm nghìn đồng",
    -285_000: "Âm hai trăm tám mươi lăm nghìn đồng", 999.6: "Một nghìn đồng",
}
sai = {k: IN.doc_so(k) for k, v in MAU.items() if IN.doc_so(k) != v}
kiem(f"{len(MAU)} số mẫu (mốt, lăm, lẻ, mười, không trăm, nghìn / triệu / tỷ, âm, làm tròn)", not sai, str(sai))
kiem("định dạng tiền 6.950.000 / -285.000; số công 24, 1,5, 2,25",
     (IN.dong(6_950_000), IN.dong(-285_000), IN.dong(0), IN.so(24), IN.so(1.5), IN.so(2.25))
     == ("6.950.000", "-285.000", "0", "24", "1,5", "2,25"))

print("\n-- dữ liệu một phiếu --")
D = date


def du_lieu():
    F.don_dep()
    for r in ("System Manager", "HR Manager", "HR User"):
        F.them("Role", r, role_name=r, desk_access=1)
    F.them_user("hr@x", ["HR User"])
    F.them_user("cn@x", [])
    F.CONF["ns_in_ten_cong_ty"] = "Công ty Cổ phần Hoàng Giang"
    F.them("Employee", "HR-EMP-00002", employee_name="Trần Văn Bình", department="Văn phòng - HGC",
           designation="Thủ kho", bank_ac_no="0011001", bank_name="Vietcombank")
    F.them("Employee", "HR-EMP-00001", employee_name="Nguyễn Thị <b>An</b>", department="Công khoán - HGC")
    F.them("SalaryDay", "PLC-0010", employee="HR-EMP-00002", department="Văn phòng - HGC", month=10, year=2026,
           docstatus=1, ngaysanxuat=26, congngay=24, lamthem=1.5, luongcoban=6_500_000, luongngaycong=6_000_000,
           luonglamthem=450_000, anca=480_000, chuyencan=200_000, hotro=300_000, thuongkhac=100_000, tongtien=7_530_000,
           baohiem=550_000, tienphat=30_000, tongkhautru=580_000, luongthucnhan=6_950_000, luongck=5_000_000,
           taikhoan="999888777", nganhang="BIDV", chutaikhoan="TRAN VAN BINH", ghichu="Tăng ca kiểm kê",
           chamcong=[dict(ngaycc=D(2026, 10, d), congngay=1, themgio=2 if d == 1 else 0) for d in range(1, 6)],
           bangghiloiphat=[dict(noidung="Đi muộn", soluong=3, giatien=10_000, thanhtienphat=30_000)])
    F.them("SalaryDay", "PLC-0011", employee="HR-EMP-00002", month=11, year=2026, docstatus=0, ngaysanxuat=0,
           congngay=8, luongcoban=6_500_000, luongngaycong=2_000_000, anca=160_000, tongtien=2_160_000,
           tongkhautru=0, luongthucnhan=2_160_000, chamcong=[], bangghiloiphat=[])
    F.them("SX Phieu Luong", "PL-2026-11-HR-EMP-00001", employee="HR-EMP-00001", ten_nhan_vien="Nguyễn Thị <b>An</b>",
           thang=11, nam=2026, docstatus=1, ngay_cong=2, ngay_san_xuat=30, luong_san_pham=256_900, tien_an=40_000,
           chuyen_can=0, tong_tien=296_900, bao_hiem=0, tien_phat=0, tong_khau_tru=0, luong_thuc_nhan=296_900,
           chi_tiet=[dict(ngay=D(2026, 11, 1), san_pham="TP-SEN", ten_san_pham="Bánh <script>x</script>",
                          cach_lam="Máy", so_luong=110, don_gia=1200, thanh_tien=132_000),
                     dict(ngay=D(2026, 11, 2), theo_gio=1, so_gio=3, ten_san_pham="Làm theo giờ", don_gia=33_000,
                          thanh_tien=99_000)],
           dong=[dict(ngay=D(2026, 11, 1), thu="Chủ nhật", an_ca=1, an_dem=0, tien_an=20_000, luong_sp=132_000,
                      he_so=1.2, thu_nhap_ngay=178_400),
                 dict(ngay=D(2026, 11, 2), thu="Thứ 2", an_ca=1, an_dem=1, tien_an=20_000, luong_sp=99_000, he_so=1,
                      thu_nhap_ngay=119_000)],
           phat=[])


du_lieu()
F.dang_nhap("hr@x")
n = IN.phieu_in(F.get_doc("SalaryDay", "PLC-0010"))
kiem("công nhật: thu nhập đúng các khoản trên phiếu (khoản 0 đồng bỏ), kèm giải thích công / làm thêm",
     [(x["ten"], x["tien"]) for x in n["thu_nhap"]] == [("Lương ngày công", "6.000.000"), ("Lương làm thêm", "450.000"),
                                                         ("Tiền ăn ca", "480.000"), ("Chuyên cần", "200.000"),
                                                         ("Hỗ trợ", "300.000"), ("Thưởng khác", "100.000")]
     and n["thu_nhap"][0]["chu"] == "24 công" and n["thu_nhap"][1]["chu"] == "1,5 công", str(n["thu_nhap"]))
kiem("… khấu trừ: BHXH + phạt (kèm lý do ×số lần); tổng / thực nhận / bằng chữ",
     [(x["ten"], x["tien"], x["chu"]) for x in n["khau_tru"]] == [("Bảo hiểm xã hội", "550.000", ""),
                                                                   ("Các khoản phạt", "30.000", "Đi muộn ×3")]
     and (n["tong_thu_nhap"], n["tong_khau_tru"], n["thuc_nhan"]) == ("7.530.000", "580.000", "6.950.000")
     and n["bang_chu"] == "Sáu triệu chín trăm năm mươi nghìn đồng", str(n["khau_tru"]))
kiem("… chuyển khoản 5.000.000 vào TK trên phiếu (BIDV), tiền mặt 1.950.000; đã duyệt", (
    n["chuyen_khoan"], n["tien_mat"], n["stk"], n["ngan_hang"], n["chu_tk"], n["tam_tinh"], n["trang_thai"])
     == ("5.000.000", "1.950.000", "999888777", "BIDV", "TRAN VAN BINH", False, "Đã duyệt"), str(n))
kiem("… chỉ số: ngày SX 26, công 24, làm thêm 1,5, lương cơ bản; bộ phận; từng ngày (Chủ nhật 4/10 tô)",
     n["chi_so"] == [("Ngày sản xuất", "26"), ("Ngày công", "24"), ("Làm thêm (công)", "1,5"),
                     ("Lương cơ bản", "6.500.000")] and n["bo_phan"] == "Văn phòng - HGC"
     and [(x["ngay"], x["cong"], x["them"], x["he_so"]) for x in n["ngay"]][:4]
     == [("01/10", "1", "2", False), ("02/10", "1", "", False), ("03/10", "1", "", False), ("04/10", "1", "", True)],
     str(n["ngay"][:4]))
t = IN.phieu_in(F.get_doc("SalaryDay", "PLC-0011"))
kiem("phiếu nháp: TẠM TÍNH; chưa nhập ngày SX → '—'; không chuyển khoản thì không dòng tiền mặt",
     t["tam_tinh"] and t["trang_thai"] == "Tạm tính" and t["chi_so"][0] == ("Ngày sản xuất", "—")
     and not t["chuyen_khoan"] and not t["tien_mat"])
k = IN.phieu_in(F.get_doc("SX Phieu Luong", "PL-2026-11-HR-EMP-00001"))
kiem("khoán: bảng sản lượng (mã hàng + làm theo giờ), cộng sản lượng 231.000 + phụ trội Chủ nhật 25.900 = lương SP "
     "256.900", [(g["ten"], g["so_luong"], g["don_gia"], g["thanh_tien"]) for g in k["san_pham"]]
     == [("Bánh <script>x</script>", "110", "1.200", "132.000"), ("Làm theo giờ", "3 giờ", "33.000/giờ", "99.000")]
     and (k["cong_san_luong"], k["phu_troi"], k["luong_sp"]) == ("231.000", "25.900", "256.900"), str(k["san_pham"]))
kiem("… từng ngày khoán: ăn ca / đêm, lương SP, hệ số Chủ nhật", [(x["ngay"], x["an"], x["luong_sp"], x["he_so"])
                                                              for x in k["ngay"]]
     == [("01/11", "ca", "132.000", True), ("02/11", "ca + đêm", "99.000", False)], str(k["ngay"]))

print("\n-- trang /inphieuluong --")


def trang(user, **q):
    F.dang_nhap(user)
    fr.form_dict = F.Doc(q)
    fr.local.flags.redirect_location = None
    ctx = F.Doc()
    W.get_context(ctx)
    return ctx, ENV.get_template("inphieuluong.html").render(frappe=fr, **ctx)


try:
    trang("Guest", loai="nhat", names="PLC-0010,PLC-0011", kho="a5")
    kiem("khách → đăng nhập", False)
except F.Redirect:
    kiem("khách → /login rồi quay lại ĐÚNG trang in (giữ loại, phiếu, khổ)", fr.local.flags.redirect_location
         == "/login?redirect-to=%2Finphieuluong%3Floai%3Dnhat%26names%3DPLC-0010%2CPLC-0011%26kho%3Da5",
         fr.local.flags.redirect_location)
try:
    trang("cn@x", loai="nhat", names="PLC-0010")
    kiem("người không có vai HR → 403", False)
except F.PermissionError:
    kiem("người không có vai HR (công nhân) → 403, không thấy phiếu của ai", True)
ctx, h = trang("hr@x", loai="nhat", names="PLC-0011,PLC-0010,PLC-KHONG")
kiem("nhiều phiếu: đúng thứ tự gửi lên; phiếu không có ghi riêng; đếm phiếu tạm tính",
     [p["name"] for p in ctx["phieu"]] == ["PLC-0011", "PLC-0010"] and ctx["thieu"] == ["PLC-KHONG"]
     and ctx["so_tam_tinh"] == 1 and ctx["kho"] == "a4" and h.index('data-phieu="PLC-0011"') < h.index('data-phieu="PLC-0010"'))
kiem("trang có đầu phiếu công ty, tiêu đề, tháng, thực nhận, bằng chữ, chữ ký 4 bên; nháp có dấu TẠM TÍNH",
     "CÔNG TY CỔ PHẦN HOÀNG GIANG" in h and "PHIẾU LƯƠNG" in h and "Tháng 10/2026" in h and "6.950.000" in h
     and "Bằng chữ: <i>Sáu triệu chín trăm năm mươi nghìn đồng.</i>" in h and h.count("Người nhận lương") == 2
     and 'class="phieu tam-tinh"' in h and "Không tìm thấy: PLC-KHONG" in h)
kiem("khổ A4 có bảng chấm công từng ngày; nút đổi khổ giữ danh sách phiếu",
     "CHẤM CÔNG TỪNG NGÀY" in h and ctx["url_a5"] == "/inphieuluong?loai=nhat&names=PLC-0011,PLC-0010,PLC-KHONG&kho=a5")
ctx, h5 = trang("hr@x", loai="nhat", names="PLC-0010", kho="a5")
kiem("khổ A5: không bảng từng ngày (2 phiếu / trang)", ctx["kho"] == "a5" and "CHẤM CÔNG TỪNG NGÀY" not in h5
     and 'class="giay a5"' in h5)
ctx, hk = trang("hr@x", loai="khoan", names="PL-2026-11-HR-EMP-00001", kho="lạ")
kiem("khoán: bảng sản lượng + phụ trội; khổ lạ → A4; dữ liệu có thẻ HTML được thoát (không chạy được mã)",
     "SẢN LƯỢNG TRONG THÁNG" in hk and "Phụ trội ngày Chủ nhật" in hk and ctx["kho"] == "a4"
     and "<script>x</script>" not in hk and "&lt;script&gt;" in hk and "<b>An</b>" not in hk and "&lt;b&gt;" in hk)
e = None
try:
    trang("hr@x", loai="xyz", names="PLC-0010")
except Exception as x:           # noqa: BLE001
    e = x
kiem("loại lương lạ → báo lỗi", e is not None)

print("\n-- sx D248: phiếu khoán của công nhật được thêm vào bảng ghi hộp — bản in ghi bảo hiểm trừ ở phiếu công nhật --")
F.them("Employee", "HR-EMP-00078", employee_name="Đào Quang Thông", department="Công nhật - HGC")
F.them("SX Phieu Luong", "PL-2026-11-HR-EMP-00078", employee="HR-EMP-00078", ten_nhan_vien="Đào Quang Thông",
       thang=11, nam=2026, docstatus=1, luong_san_pham=800_000, tong_tien=800_000, bao_hiem=0, tien_phat=20_000,
       tong_khau_tru=20_000, luong_thuc_nhan=780_000, chi_tiet=[], dong=[],
       phat=[dict(ly_do="Hộp móp", so_luong=2, gia_tien=10_000, thanh_tien=20_000)])
F.them("SalaryDay", "PLC-0078", employee="HR-EMP-00078", month=11, year=2026, docstatus=1, baohiem=525_000,
       tongkhautru=525_000, luongthucnhan=5_475_000, tongtien=6_000_000, chamcong=[], bangghiloiphat=[])
kt = lambda ten: [(x["ten"], x["tien"], x["chu"]) for x in IN.phieu_in(F.get_doc("SX Phieu Luong", ten))["khau_tru"]]
kiem("đối chứng — chưa ở bảng thêm: khấu trừ chỉ có khoản phạt (BHXH 0 đồng không in)",
     kt("PL-2026-11-HR-EMP-00078") == [("Các khoản phạt", "20.000", "Hộp móp ×2")], str(kt("PL-2026-11-HR-EMP-00078")))
F.them("SX Cong Nhat Ghi Hop", "r1", parent="SX Settings", parenttype="SX Settings", parentfield="them_ghi_hop",
       employee="HR-EMP-00078")
kiem("ở bảng thêm: dòng 'Bảo hiểm xã hội 0' ĐẦU mục khấu trừ, ghi số đã trừ ở phiếu công nhật; khoản phạt giữ nguyên",
     kt("PL-2026-11-HR-EMP-00078") == [("Bảo hiểm xã hội", "0", "Đã trừ 525.000 đ ở phiếu lương công nhật"),
                                        ("Các khoản phạt", "20.000", "Hộp móp ×2")], str(kt("PL-2026-11-HR-EMP-00078")))
k = IN.phieu_in(F.get_doc("SX Phieu Luong", "PL-2026-11-HR-EMP-00078"))
kiem("… tổng khấu trừ / thực nhận vẫn là số trên phiếu (20.000 / 780.000) — dòng chú thích không cộng thêm gì",
     (k["tong_khau_tru"], k["thuc_nhan"]) == ("20.000", "780.000"), str((k["tong_khau_tru"], k["thuc_nhan"])))
ctx, hk = trang("hr@x", loai="khoan", names="PL-2026-11-HR-EMP-00078")
kiem("… trang in có dòng chú thích trong bảng khấu trừ",
     'Bảo hiểm xã hội<div class="ghi">Đã trừ 525.000 đ ở phiếu lương công nhật</div>' in hk, hk[hk.find("khấu trừ"):][:400])
del F.DB["SalaryDay"]["PLC-0078"]
kiem("tháng đó chưa có phiếu công nhật → 'Trừ ở phiếu lương công nhật' (không bịa số)",
     kt("PL-2026-11-HR-EMP-00078")[0] == ("Bảo hiểm xã hội", "0", "Trừ ở phiếu lương công nhật"),
     str(kt("PL-2026-11-HR-EMP-00078")))
kiem("phiếu khoán của người khác (An) không có dòng này", all(x[0] != "Bảo hiểm xã hội"
                                                              for x in kt("PL-2026-11-HR-EMP-00001")))

print("INPHIEU-OK" if not hong else f"INPHIEU: {hong} HỎNG")
sys.exit(1 if hong else 0)
