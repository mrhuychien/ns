"""In phiếu lương công nhật + công khoán (ns/in_phieu.py, trang /inphieuluong) — yêu cầu 01/12/2026.

Phiếu in ra là giấy tờ trả lương: sai một chữ số, sai "bằng chữ", lẫn phiếu tạm tính với phiếu đã duyệt, hay lộ phiếu
cho người ngoài phòng nhân sự đều là chuyện thật. Canh:
  · số tiền bằng chữ tiếng Việt đúng quy tắc (mốt, lăm, lẻ, mười, không trăm …) trên hàng loạt số, kể cả âm / 0;
  · số trên phiếu in = view-model (cùng số màn hình /ns, /phieuluong): khoản thu nhập / khấu trừ, tổng, thực nhận, chuyển
    khoản + tiền mặt; khoán: bảng sản lượng + dòng phụ trội Chủ nhật / lễ cộng ra ĐÚNG lương sản phẩm;
  · phiếu nháp ghi TẠM TÍNH (cả dấu chìm), phiếu đã duyệt ghi Đã duyệt;
  · trang: khách → đăng nhập rồi quay lại đúng trang; người không có vai HR → 403; nhiều phiếu giữ đúng thứ tự, phiếu
    không có ghi riêng; khổ A4 có bảng từng ngày, A5 không; dữ liệu có thẻ HTML được thoát (không chạy được mã).
  · phiếu KHOÁN (03/12/2026) in ĐỦ như thẻ phiếu lương công nhân xem trên web: địa chỉ công ty cố định; khấu trừ luôn có
    bảo hiểm + phạt (0 đồng kèm lời giải thích) và từng lỗi; lịch thu nhập từng ngày; TỪNG NGÀY từng sản phẩm (số lượng,
    đơn giá, thành tiền, cộng ngày kèm phép tính); sản phẩm chưa có giá được cảnh báo. Phiếu công nhật giữ mẫu cũ.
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
kiem("… từng ngày khoán: ngày · thứ · chấm ăn, Chủ nhật có hệ số (không gọi là 'tính như Chủ nhật' — đã là Chủ nhật)",
     [(x["ngay"], x["thu"], x["an"], x["he_so"], x["le"]) for x in k["ngay"]]
     == [("01/11", "Chủ nhật", "ăn ca", True, False), ("02/11", "Thứ 2", "ăn ca · ăn đêm", False, False)], str(k["ngay"]))
kiem("… MỖI NGÀY TỪNG SẢN PHẨM: tên, cách làm, số lượng, đơn giá, thành tiền (làm theo giờ: số giờ, giá / giờ)",
     [[(g["ten"], g["cach_lam"], g["so_luong"], g["don_gia"], g["thanh_tien"]) for g in x["sp"]] for x in k["ngay"]]
     == [[("Bánh <script>x</script>", "Máy", "110", "1.200", "132.000")],
         [("Làm theo giờ", "", "3 giờ", "33.000", "99.000")]], str([x["sp"] for x in k["ngay"]]))
kiem("… cộng ngày = thu nhập ngày CỦA PHIẾU, kèm phép tính: lương SP × hệ số + tiền ăn (ngày thường không ghi hệ số)",
     [(x["thu_nhap"], x["phep_tinh"]) for x in k["ngay"]]
     == [("178.400", "lương SP 132.000 × 1,2 + tiền ăn 20.000"), ("119.000", "lương SP 99.000 + tiền ăn 20.000")],
     str([(x["thu_nhap"], x["phep_tinh"]) for x in k["ngay"]]))
kiem("… khấu trừ khoán LUÔN có bảo hiểm + phạt như trên web: 0 đồng thì ghi 'Tháng này không trừ' / 'Không có lỗi phạt'",
     [(x["ten"], x["tien"], x["chu"]) for x in k["khau_tru"]]
     == [("Bảo hiểm xã hội", "0", "Tháng này không trừ"), ("Các khoản phạt", "0", "Không có lỗi phạt")], str(k["khau_tru"]))
L = k["lich"]
kiem("… lịch tháng 11/2026: 6 tuần × 7 ô, 01/11 là Chủ nhật (6 ô trống trước), 30/11 thứ Hai (6 ô trống sau)",
     len(L) == 6 and all(len(t) == 7 for t in L) and L[0][:6] == [None] * 6 and L[0][6]["so"] == "1"
     and L[5][0]["so"] == "30" and L[5][1:] == [None] * 6, str(L[0]) + str(L[5]))
kiem("… ô lịch ghi THU NHẬP NGÀY đủ số (không viết gọn 'k'); ngày không làm để trống; Chủ nhật tô riêng",
     (L[0][6]["tien"], L[0][6]["cn"]) == ("178.400", True) and (L[1][0]["so"], L[1][0]["tien"], L[1][0]["cn"])
     == ("2", "119.000", False) and (L[1][1]["tien"], L[1][6]["so"], L[1][6]["tien"], L[1][6]["cn"]) == ("", "8", "", True),
     str(L[1]))
kiem("… công nhật không có lịch thu nhập, không tờ bảng kê (mẫu công nhật giữ nguyên); khoán có sản lượng → có bảng kê",
     n["lich"] == [] and not n["chua_gia"] and n["ke"] is False and k["ke"] is True and k["tien_an"] == "40.000")

print("\n-- khoán: các trường hợp riêng --")
F.them("SX Phieu Luong", "PL-RIENG", employee="HR-EMP-00001", ten_nhan_vien="An", thang=11, nam=2026, docstatus=0,
       ngay_cong=3, luong_san_pham=500_000, tien_an=520_000, tong_tien=1_020_000, bao_hiem=100_000, tien_phat=30_000,
       tong_khau_tru=150_000, luong_thuc_nhan=870_000,
       chi_tiet=[dict(ngay=D(2026, 11, 24), san_pham="A", ten_san_pham="Bánh A", cach_lam="Tay", so_luong=1500,
                      don_gia=0, thanh_tien=0),
                 dict(ngay=D(2026, 11, 24), san_pham="B", ten_san_pham="Bánh B", cach_lam="Máy", so_luong=100,
                      don_gia=1000, thanh_tien=100_000),
                 dict(ngay=D(2026, 11, 25), san_pham="A", ten_san_pham="Bánh A", cach_lam="Tay", so_luong=7,
                      don_gia=0, thanh_tien=0),
                 dict(ngay=D(2026, 12, 2), san_pham="B", ten_san_pham="Bánh B", cach_lam="Máy", so_luong=380,
                      don_gia=1000, thanh_tien=380_000)],
       dong=[dict(ngay=D(2026, 11, 24), thu="Thứ 3", an_ca=0, an_dem=0, tien_an=0, luong_sp=100_000, he_so=1.2,
                  thu_nhap_ngay=120_000),
             dict(ngay=D(2026, 11, 25), thu="Thứ 4", an_ca=0, an_dem=0, tien_an=0, luong_sp=0, he_so=1, thu_nhap_ngay=0),
             dict(ngay=D(2026, 11, 30), thu="Thứ 2", an_ca=26, an_dem=2, tien_an=520_000, luong_sp=0, he_so=1,
                  thu_nhap_ngay=520_000),
             dict(ngay=D(2026, 12, 2), thu="Thứ 4", an_ca=0, an_dem=0, tien_an=0, luong_sp=380_000, he_so=1,
                  thu_nhap_ngay=380_000)],
       phat=[dict(ly_do="Hộp móp", so_luong=2, gia_tien=10_000, thanh_tien=20_000),
             dict(ly_do="", so_luong=0, gia_tien=0, thanh_tien=10_000)])
r = IN.phieu_in(F.get_doc("SX Phieu Luong", "PL-RIENG"))
kiem("khấu trừ: bảo hiểm có số thì không chú thích; TỪNG LỖI một dòng con (số lần × mức phạt; lỗi không tên → 'Lỗi "
     "phạt'); tổng trên phiếu lệch hai khoản → dòng 'Khấu trừ khác' để các dòng cộng ra đúng tổng",
     [(x["ten"], x["tien"], x["chu"], bool(x.get("con"))) for x in r["khau_tru"]]
     == [("Bảo hiểm xã hội", "100.000", "", False), ("Các khoản phạt", "30.000", "", False),
         ("Hộp móp", "20.000", "2 × 10.000 đ", True), ("Lỗi phạt", "10.000", "", True),
         ("Khấu trừ khác", "20.000", "Phần chênh giữa tổng khấu trừ trên phiếu và các khoản trên", False)],
     str(r["khau_tru"]))
kiem("ngày lễ rơi vào ngày thường (24/11, hệ số 1,2): ghi 'tính như Chủ nhật'; không ăn ca → không ghi chấm ăn, phép "
     "tính chỉ còn lương SP × 1,2", (r["ngay"][0]["le"], r["ngay"][0]["he_so"], r["ngay"][0]["an"], r["ngay"][0]["phep_tinh"])
     == (True, True, "", "lương SP 100.000 × 1,2"), str(r["ngay"][0]))
kiem("sản phẩm chưa có đơn giá: đánh dấu từng dòng (số lượng 1.500 có dấu chấm), đếm 1 mã cho dòng cảnh báo đầu phiếu",
     [(g["ten"], g["so_luong"], g["chua_gia"]) for g in r["ngay"][0]["sp"]] == [("Bánh A", "1.500", True),
                                                                             ("Bánh B", "100", False)]
     and r["chua_gia"] == 1, str(r["ngay"][0]["sp"]) + str(r["chua_gia"]))
kiem("ngày thường không hệ số, không tiền ăn → không ghi phép tính (cộng ngày chính là tổng các dòng)",
     r["ngay"][1]["phep_tinh"] == "" and r["ngay"][3]["phep_tinh"] == "", str(r["ngay"][1]))
kiem("dòng ghi GỘP cả tháng (sx D249): 26 suất → 'ăn ca ×26 · ăn đêm ×2', phép tính chỉ có tiền ăn",
     (r["ngay"][2]["an"], r["ngay"][2]["phep_tinh"], r["ngay"][2]["thu_nhap"])
     == ("ăn ca ×26 · ăn đêm ×2", "tiền ăn 520.000", "520.000"), str(r["ngay"][2]))
o = {x["so"]: x for t in r["lich"] for x in t if x}
kiem("lịch: ngày lệch tháng (02/12) vẫn có ô, ghi '1/12', '2/12'; ngày lễ 24/11 tô như Chủ nhật; ngày có sản phẩm "
     "chưa giá mà thu nhập 0 → ⚠, có thu nhập thì ghi số + đánh dấu",
     o["2/12"]["tien"] == "380.000" and o["1/12"]["tien"] == "" and o["24"]["cn"] and not o["25"]["cn"]
     and (o["25"]["tien"], o["25"]["canh"]) == ("⚠", True) and (o["24"]["tien"], o["24"]["canh"]) == ("120.000", True)
     and all(len(t) == 7 for t in r["lich"]) and r["lich"][-1][2]["so"] == "2/12", str(o["25"]) + str(o["24"]))
F.DB["SX Phieu Luong"]["PL-RIENG"].update(thang=13)
kiem("tháng hỏng trên phiếu → không lịch, phiếu vẫn in được", IN.phieu_in(F.get_doc("SX Phieu Luong", "PL-RIENG"))["lich"] == [])
F.DB["SX Phieu Luong"]["PL-RIENG"].update(thang=11)
F.them("SX Phieu Luong", "PL-XA", employee="HR-EMP-00001", thang=11, nam=2026, docstatus=1, tong_tien=1,
       luong_thuc_nhan=1, chi_tiet=[], phat=[],
       dong=[dict(ngay=D(2025, 1, 5), thu="Chủ nhật", an_ca=1, tien_an=20_000, he_so=1, thu_nhap_ngay=20_000)])
x = IN.phieu_in(F.get_doc("SX Phieu Luong", "PL-XA"))
kiem("một ngày gõ nhầm năm (cách tháng > 40 ngày) không kéo lịch dài hàng trăm ô — vẫn có ở bảng từng ngày",
     len(x["lich"]) == 6 and len(x["ngay"]) == 1, str(len(x["lich"])))

print("\n-- địa chỉ công ty --")
kiem("địa chỉ in trên phiếu: Đường An Lưu, Cụm công nghiệp Cẩm Thượng, phường Thành Đông, thành phố Hải Phòng",
     IN.cong_ty()["dia_chi"] == "Đường An Lưu, Cụm công nghiệp Cẩm Thượng, phường Thành Đông, thành phố Hải Phòng",
     IN.cong_ty()["dia_chi"])
F.CONF["ns_in_dia_chi"] = "Số 1 <b>Phố Mới</b>"
kiem("site_config ns_in_dia_chi ghi đè (công ty chuyển địa chỉ không phải sửa mã)", IN.cong_ty()["dia_chi"] == "Số 1 <b>Phố Mới</b>")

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
kiem("địa chỉ từ site_config được thoát HTML trên trang", "Số 1 &lt;b&gt;Phố Mới&lt;/b&gt;" in h and "<b>Phố Mới</b>" not in h)
del F.CONF["ns_in_dia_chi"]
ctx, h = trang("hr@x", loai="nhat", names="PLC-0011,PLC-0010,PLC-KHONG")
kiem("trang có đầu phiếu công ty, tiêu đề, tháng, thực nhận, bằng chữ, chữ ký 4 bên; nháp có dấu TẠM TÍNH",
     h.count("Đường An Lưu, Cụm công nghiệp Cẩm Thượng, phường Thành Đông, thành phố Hải Phòng") == 2 and
     "CÔNG TY CỔ PHẦN HOÀNG GIANG" in h and "PHIẾU LƯƠNG" in h and "Tháng 10/2026" in h and "6.950.000" in h
     and "Bằng chữ: <i>Sáu triệu chín trăm năm mươi nghìn đồng.</i>" in h and h.count("Người nhận lương") == 2
     and 'class="phieu tam-tinh"' in h and "Không tìm thấy: PLC-KHONG" in h)
kiem("khổ A4 có bảng chấm công từng ngày; nút đổi khổ giữ danh sách phiếu; công nhật không có lịch / bảng sản lượng ngày",
     "CHẤM CÔNG TỪNG NGÀY" in h and 'class="lich"' not in h and 'class="nct"' not in h and '<section class="ke"' not in h and ctx["url_a5"] == "/inphieuluong?loai=nhat&names=PLC-0011,PLC-0010,PLC-KHONG&kho=a5")
ctx, h5 = trang("hr@x", loai="nhat", names="PLC-0010", kho="a5")
kiem("khổ A5: không bảng từng ngày (2 phiếu / trang)", ctx["kho"] == "a5" and "CHẤM CÔNG TỪNG NGÀY" not in h5
     and 'class="giay a5"' in h5)
kiem("lề giấy: A4 đặt lề ở @page (phiếu khoán dài sang trang hai vẫn có lề) và phiếu cao ĐÚNG một trang trừ lề (277mm — "
     "để 296mm là mỗi phiếu tràn sang trang trắng); A5 hai phiếu một tờ giữ lề 0",
     "@page { size: A4 portrait; margin: 10mm 0 9mm; }" in h and "@page { size: A4 portrait; margin: 0; }" in h5
     and ".a4 .phieu { break-after: page; min-height: 277mm; padding-top: 2mm; padding-bottom: 0; }" in h)
ctx, hk = trang("hr@x", loai="khoan", names="PL-2026-11-HR-EMP-00001", kho="lạ")
kiem("khoán: bảng sản lượng + phụ trội; khổ lạ → A4; dữ liệu có thẻ HTML được thoát (không chạy được mã)",
     "SẢN LƯỢNG TRONG THÁNG" in hk and "Phụ trội ngày Chủ nhật" in hk and ctx["kho"] == "a4"
     and "<script>x</script>" not in hk and "&lt;script&gt;" in hk and "<b>An</b>" not in hk and "&lt;b&gt;" in hk)
gon = lambda t: " ".join(t.split())
hk1 = gon(hk)
kiem("khoán A4: đủ mục như web — lịch thu nhập từng ngày, sản lượng trong tháng, SẢN LƯỢNG TỪNG NGÀY",
     hk1.index("LỊCH THU NHẬP TỪNG NGÀY") < hk1.index("SẢN LƯỢNG TRONG THÁNG") < hk1.index("SẢN LƯỢNG TỪNG NGÀY")
     and 'class="lich"' in hk and hk.count('<tr class="nd">') == 2 and hk.count('<tr class="nc">') == 2,
     str(hk.count('<tr class="nd">')))
kiem("… bảng từng ngày: đầu ngày, dòng sản phẩm (tên · cách làm, SL, đơn giá, thành tiền), cộng ngày + phép tính; tên "
     "sản phẩm trong bảng ngày cũng được thoát HTML (2 chỗ: bảng tháng + bảng ngày)",
     '<tr class="nd"><td colspan="4"><b>01/11 · Chủ nhật</b> <span class="ghi">· ăn ca</span></td></tr>' in hk1
     and '<td class="ten">Bánh &lt;script&gt;x&lt;/script&gt; <span class="ghi">· Máy</span></td><td class="so">110</td>'
         '<td class="so">1.200</td><td class="so">132.000</td>' in hk1
     and '<td class="ten">Làm theo giờ</td><td class="so">3 giờ</td><td class="so">33.000</td><td class="so">99.000</td>' in hk1
     and 'Cộng ngày <span class="ghi">(lương SP 132.000 × 1,2 + tiền ăn 20.000)</span></td><td class="so"><b>178.400</b>' in hk1
     and hk.count("&lt;script&gt;x&lt;/script&gt;") == 2, hk1[hk1.find("SẢN LƯỢNG TỪNG NGÀY"):][:900])
kiem("… đầu bảng ngày ghi tên người + tháng (lặp lại ở đầu mỗi cột / trang khi bảng dài) — tên cũng được thoát; hai cột",
     '<th colspan="4" class="ai">Nguyễn Thị &lt;b&gt;An&lt;/b&gt; · tháng 11/2026</th>' in hk and 'class="nct-cot"' in hk)
kiem("… Chủ nhật tô riêng (tbody.cn), ngày thường không", '<tbody class="cn"> <tr class="nd"><td colspan="4"><b>01/11' in hk1
     and '<tbody> <tr class="nd"><td colspan="4"><b>02/11' in hk1)
kiem("… lịch: Chủ nhật 01/11 ghi 178.400 (ô tô đỏ), thứ Hai 02/11 ghi 119.000",
     '<td class="cn"><span class="lich-so">1</span><span class="lich-tien">178.400</span></td>' in hk
     and '<td class=""><span class="lich-so">2</span><span class="lich-tien">119.000</span></td>' in hk)
kiem("… khấu trừ in đủ hai dòng 0 đồng kèm giải thích (không còn 'Không có khoản khấu trừ')",
     'Bảo hiểm xã hội<div class="ghi">Tháng này không trừ</div>' in hk and 'Các khoản phạt<div class="ghi">Không có lỗi phạt</div>' in hk
     and "Không có khoản khấu trừ" not in hk)
dau, ke = hk.split('<section class="ke" data-ke="PL-2026-11-HR-EMP-00001">')
kiem("… BỐ CỤC: trang đầu là phiếu lương trọn vẹn (các khoản, thực nhận, lịch, CHỮ KÝ) — sản lượng nằm ở tờ BẢNG KÊ SẢN "
     "LƯỢNG kèm theo, sau phiếu: chữ ký không bao giờ bị bảng dài đẩy sang trang trắng",
     "Người nhận lương" in dau and "LỊCH THU NHẬP TỪNG NGÀY" in dau and "xem BẢNG KÊ SẢN LƯỢNG kèm theo phiếu này" in dau
     and 'class="sp"' not in dau and 'class="nct"' not in dau and dau.rstrip().endswith("</section>")
     and "BẢNG KÊ SẢN LƯỢNG</div>" in ke and 'class="sp"' in ke and 'class="nct"' in ke and "Người nhận lương" not in ke)
kiem("… bảng kê ghi rõ kèm phiếu nào, của ai (tên được thoát HTML), và dòng cả tháng lấy từ phiếu: lương SP 256.900 + tiền ăn 40.000",
     "Kèm phiếu lương tháng 11/2026 · Số phiếu: PL-2026-11-HR-EMP-00001" in ke and "<b>Nguyễn Thị &lt;b&gt;An&lt;/b&gt;</b>" in ke
     and "lương sản phẩm</span><b>256.900</b><span>+ tiền ăn</span><b>40.000</b>" in ke, ke[:600])
ctx, hk5 = trang("hr@x", loai="khoan", names="PL-2026-11-HR-EMP-00001", kho="a5")
kiem("khoán A5 (bản gọn 2 phiếu / tờ): không lịch, không bảng từng ngày, không tờ bảng kê; bảng sản lượng trong tháng "
     "nằm ngay trên phiếu + khấu trừ đủ dòng",
     'class="lich"' not in hk5 and 'class="nct"' not in hk5 and '<section class="ke"' not in hk5 and "kèm theo phiếu này" not in hk5
     and hk5.index("SẢN LƯỢNG TRONG THÁNG") < hk5.index("Người nhận lương") and "Tháng này không trừ" in hk5)
F.them("SX Phieu Luong", "PL-TRONG", employee="HR-EMP-00001", thang=11, nam=2026, docstatus=1, ho_tro=500_000,
       tong_tien=500_000, luong_thuc_nhan=500_000, chi_tiet=[], dong=[], phat=[])
ctx, h0 = trang("hr@x", loai="khoan", names="PL-TRONG,PL-2026-11-HR-EMP-00001")
kiem("phiếu khoán không có sản lượng (chỉ hỗ trợ): không in tờ bảng kê trống, không nhắc 'xem bảng kê'; phiếu sau vẫn có",
     h0.count('<section class="ke"') == 1 and h0.count("kèm theo phiếu này") == 1
     and h0.index('data-phieu="PL-TRONG"') < h0.index('data-phieu="PL-2026-11-HR-EMP-00001"') < h0.index('data-ke="PL-2026-11-HR-EMP-00001"'))
ctx, hr = trang("hr@x", loai="khoan", names="PL-RIENG")
hr1 = gon(hr)
kiem("phiếu nháp có sản phẩm chưa giá: dòng cảnh báo đầu phiếu, dòng sản phẩm ghi '⚠ chưa có giá', đầu bảng ngày ghi "
     "'tạm tính', ngày lễ ghi 'tính như Chủ nhật'",
     "⚠ 1 dòng sản phẩm chưa có đơn giá (đang tính 0 đồng)" in hr and
     '<tr class="chua-gia"><td class="ten">Bánh A <span class="ghi">· Tay</span></td><td class="so">1.500</td><td class="so chua">⚠ chưa có giá</td>' in hr1
     and "tháng 11/2026 · <i>tạm tính</i></th>" in hr and '<span class="le">· tính như Chủ nhật</span>' in hr
     and '<span class="ghi">· ăn ca ×26 · ăn đêm ×2</span>' in hr, hr1[hr1.find("SẢN LƯỢNG TỪNG NGÀY"):][:700])
kiem("… từng lỗi phạt là dòng con KHÔNG đánh số; 'Khấu trừ khác' đánh số tiếp 3 (không nhảy 5)",
     '<tr class="con"><td class="stt"></td><td>Hộp móp<div class="ghi">2 × 10.000 đ</div></td><td class="so">20.000</td></tr>' in hr
     and '<tr><td class="stt">3</td><td>Khấu trừ khác' in hr and '<td class="stt">5</td>' not in hr[hr.find("khấu trừ"):hr.find("THỰC NHẬN")])
ctx, hx = trang("hr@x", loai="khoan", names="PL-XA")
kiem("phiếu chỉ có MỘT ngày (ghi gộp cả tháng): bảng ngày một cột (hai cột thì đầu bảng nằm riêng một cột)",
     'class="nct-cot mot"' in hx and 'class="nct-cot mot"' not in hr)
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
PHAT78 = [("Các khoản phạt", "20.000", ""), ("Hộp móp", "20.000", "2 × 10.000 đ")]
kiem("đối chứng — chưa ở bảng thêm: bảo hiểm 0 đồng ghi 'Tháng này không trừ' (như mọi phiếu khoán)",
     kt("PL-2026-11-HR-EMP-00078") == [("Bảo hiểm xã hội", "0", "Tháng này không trừ")] + PHAT78,
     str(kt("PL-2026-11-HR-EMP-00078")))
F.them("SX Cong Nhat Ghi Hop", "r1", parent="SX Settings", parenttype="SX Settings", parentfield="them_ghi_hop",
       employee="HR-EMP-00078")
kiem("ở bảng thêm: dòng 'Bảo hiểm xã hội 0' ĐẦU mục khấu trừ, ghi số đã trừ ở phiếu công nhật; khoản phạt giữ nguyên",
     kt("PL-2026-11-HR-EMP-00078") == [("Bảo hiểm xã hội", "0", "Đã trừ 525.000 đ ở phiếu lương công nhật")] + PHAT78,
     str(kt("PL-2026-11-HR-EMP-00078")))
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
kiem("phiếu khoán của người khác (An) vẫn ghi 'Tháng này không trừ' — không nhắc phiếu công nhật",
     kt("PL-2026-11-HR-EMP-00001")[0] == ("Bảo hiểm xã hội", "0", "Tháng này không trừ"), str(kt("PL-2026-11-HR-EMP-00001")))

print("INPHIEU-OK" if not hong else f"INPHIEU: {hong} HỎNG")
sys.exit(1 if hong else 0)
