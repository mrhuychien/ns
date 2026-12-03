"""Phiếu lương dựng chung (ns/api/phieu_luong.py) — port thẻ Phiếu lương app sx (D110 + D234) sang ns.

Là TIỀN LƯƠNG: sai thì sai kiểu người ta tin và đọc to cho công nhân. Canh:
  · khoán: gộp sản phẩm theo mã + cách làm + đơn giá (tháng và từng ngày, không cộng hai lần), làm theo giờ mỗi mức
    một dòng, thứ tự trong ngày, dòng chưa có giá, ngày chỉ chấm ăn, số lấy NGUYÊN từ phiếu (cùng ca với
    sx/scripts/test-luong.py — hai app phải ra một kết quả);
  · nhật: các khoản cộng ĐỦ thành phần của tongtien (Client Script), bảng chấm công xếp theo ngày + thứ, lý do phạt
    đọc mềm, phần chuyển khoản;
  · quyền: chỉ HR xem qua `xem`; tab Công & lương trả view model cho cả hai loại.
Chạy: python3 scripts/test-phieuluong.py
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

F.cai()
M = F.nap_ns()
PL = M["phieu_luong"]
CL = M["cong_luong"]

hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


def thu(fn):
    try:
        return fn(), None
    except F.Loi as e:
        return None, f"{type(e).__name__}: {e}"


def nap_du_lieu():
    F.don_dep()
    F.them_user("hr@x", ["HR User"])
    F.them_user("cn@x", ["NS Cong Nhan"])
    F.them("Employee", "HR-EMP-1", employee_name="Nguyễn Thị An", status="Active", department="Công khoán - HGC")
    F.them("Employee", "HR-EMP-2", employee_name="Trần Văn Bình", status="Active", department="Văn phòng - HGC",
           **{"custom_bảo_hiểm": 550_000})
    D = date
    # Phiếu khoán CỐ Ý lộn xộn như sau khi sửa tay trên Desk / chốt lại ngày cũ (cùng dữ liệu PL-4 của sx test-luong)
    F.them("SX Phieu Luong", "PL-2026-8-HR-EMP-1", employee="HR-EMP-1", ten_nhan_vien="Nguyễn Thị An", thang=8,
           nam=2026, docstatus=0, trang_thai="Nháp", ngay_cong=2.5, ngay_san_xuat=0, luong_san_pham=214_500,
           tien_an=50_000, chuyen_can=0, ho_tro_ngay_cong=0, thuong_tham_nien=10_725, ho_tro=0, tien_phat=20_000,
           bao_hiem=0, tong_tien=275_225, tong_khau_tru=20_000, luong_thuc_nhan=255_225, ghi_chu="",
           chi_tiet=[
               dict(ngay=D(2026, 8, 3), theo_gio=1, so_gio=2, san_pham=None, ten_san_pham="Làm theo giờ", cach_lam=None,
                    so_luong=0, don_gia=30_000, thanh_tien=60_000),
               dict(ngay=D(2026, 8, 3), san_pham="TP-SEN", ten_san_pham="Bánh sen", cach_lam="Máy", so_luong=40,
                    don_gia=900, thanh_tien=36_000),
               dict(ngay=D(2026, 8, 4), san_pham="TP-TT", ten_san_pham="Bánh TT", cach_lam="Tay", so_luong=30,
                    don_gia=0, thanh_tien=0),
               dict(ngay=D(2026, 8, 4), san_pham="TP-TT", ten_san_pham="Bánh TT", cach_lam="Máy", so_luong=12,
                    don_gia=0, thanh_tien=0),
               dict(ngay=D(2026, 8, 3), theo_gio=1, so_gio=1.5, san_pham=None, ten_san_pham="Làm theo giờ",
                    cach_lam=None, so_luong=0, don_gia=33_000, thanh_tien=49_500),
               dict(ngay=D(2026, 8, 3), san_pham="TP-TT", ten_san_pham="Bánh TT", cach_lam="Tay", so_luong=30,
                    don_gia=2_000, thanh_tien=60_000),
               dict(ngay=D(2026, 8, 3), san_pham="TP-SEN", ten_san_pham="Bánh sen", cach_lam="Máy", so_luong=10,
                    don_gia=900, thanh_tien=9_000)],
           dong=[
               dict(ngay=D(2026, 8, 4), thu="Thứ 3", an_ca=0, an_dem=0, tien_an=0, luong_sp=0, he_so=1,
                    thu_nhap_ngay=0),
               dict(ngay=D(2026, 8, 2), thu="Chủ nhật", an_ca=1, an_dem=1, tien_an=30_000, luong_sp=0, he_so=1.2,
                    thu_nhap_ngay=30_000),
               dict(ngay=D(2026, 8, 3), thu="Thứ 2", an_ca=1, an_dem=0, tien_an=20_000, luong_sp=214_500, he_so=1,
                    thu_nhap_ngay=234_500)],
           phat=[dict(ly_do="Hộp móp", so_luong=2, gia_tien=10_000, thanh_tien=20_000)])
    # SalaryDay: số khớp đúng công thức tongtien của Client Script (ns/salaryday.py)
    F.them("SalaryDay", "PLC-0001", employee="HR-EMP-2", month=10, year=2026, docstatus=1, status="Đã thanh toán",
           ngaysanxuat=26, congngay=24, lamthem=1.5, luongcoban=6_500_000, luongngaycong=6_000_000,
           luonglamthem=450_000, anca=480_000, chuyencan=200_000, hotrongaycong=0, hotro=300_000, thuongkhac=100_000,
           thuongthamnien=0, tongtien=7_530_000, baohiem=550_000, tienphat=30_000, tongkhautru=580_000,
           luongthucnhan=6_950_000, luongck=5_000_000, ghichu="Tăng ca kiểm kê",
           chamcong=[dict(ngaycc=D(2026, 10, 4), congngay=1, themgio=0),       # Chủ nhật
                     dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=2.5),
                     dict(ngaycc=D(2026, 10, 2), congngay=0.5, themgio=0),
                     dict(ngaycc=D(2026, 10, 3), congngay=0, themgio=0)],
           bangghiloiphat=[dict(noidung="Đi muộn", soluong=3, giatien=10_000, thanhtienphat=30_000)])


nap_du_lieu()
F.dang_nhap("hr@x")

print("-- công khoán: từng ngày làm những gì, đơn giá, thành tiền (D234) --")
p = PL.xem_khoan(F.get_doc("SX Phieu Luong", "PL-2026-8-HR-EMP-1"))
ng = {x["ngay"]: x for x in p["ngay"]}
dong_sp = lambda d: [(x["ten"], x["cach_lam"], x["so_luong"], x["don_gia"], x["thanh_tien"], bool(x.get("theo_gio")))
                     for x in ng[d]["sp"]]
kiem("ngày 03/08: sản phẩm của ĐÚNG ngày đó; cùng mã + cách làm + đơn giá gộp một dòng (40 + 10); sản phẩm giữ thứ "
     "tự ghi, làm theo giờ sau (giá cao trước) dù dòng giờ 30.000 ghi đầu tiên",
     dong_sp("2026-08-03") == [("Bánh sen", "Máy", 50, 900.0, 45_000.0, False),
                               ("Bánh TT", "Tay", 30, 2_000.0, 60_000.0, False),
                               ("Làm theo giờ", "", 1.5, 33_000.0, 49_500.0, True),
                               ("Làm theo giờ", "", 2.0, 30_000.0, 60_000.0, True)], str(dong_sp("2026-08-03")))
kiem("… cộng thành tiền các dòng của ngày = lương SP ngày trên phiếu (214.500)",
     sum(x["thanh_tien"] for x in ng["2026-08-03"]["sp"]) == ng["2026-08-03"]["luong_sp"] == 214_500)
kiem("… tiền ăn + thu nhập ngày lấy NGUYÊN từ phiếu", (ng["2026-08-03"]["tien_an"], ng["2026-08-03"]["thu_nhap"])
     == (20_000, 234_500), str(ng["2026-08-03"]))
kiem("… số giờ của ngày cộng mọi mức (2 + 1,5)", ng["2026-08-03"]["so_gio"] == 3.5, str(ng["2026-08-03"]["so_gio"]))
kiem("ngày 04/08: dòng chưa có giá vẫn hiện (0 đồng); cùng mã cùng giá khác cách làm là HAI dòng",
     dong_sp("2026-08-04") == [("Bánh TT", "Tay", 30, 0.0, 0.0, False), ("Bánh TT", "Máy", 12, 0.0, 0.0, False)],
     str(dong_sp("2026-08-04")))
kiem("ngày 02/08 chỉ chấm ăn: không dòng sản phẩm, thu nhập = tiền ăn, hệ số Chủ nhật giữ nguyên",
     ng["2026-08-02"]["sp"] == [] and ng["2026-08-02"]["thu_nhap"] == 30_000 and ng["2026-08-02"]["he_so"] == 1.2)
kiem("ngày xếp theo thứ tự ngày dù dòng ngày trên phiếu lộn xộn", list(ng) == ["2026-08-02", "2026-08-03",
                                                                             "2026-08-04"], str(list(ng)))
sen = [x for x in p["san_pham"] if x["ten"] == "Bánh sen"]
kiem("sản phẩm trong tháng KHÔNG bị cộng hai lần khi tách thêm theo ngày (sen 50, không 100)",
     [(x["so_luong"], x["thanh_tien"]) for x in sen] == [(50, 45_000.0)], str(sen))
kiem("… tổng thành tiền cả tháng = tổng các ngày = lương SP",
     sum(x["thanh_tien"] for x in p["san_pham"]) == sum(x["thanh_tien"] for d in p["ngay"] for x in d["sp"])
     == p["cong"][0]["tien"] == 214_500)
kiem("… sản phẩm trong tháng xếp theo thành tiền giảm dần",
     [x["thanh_tien"] for x in p["san_pham"]] == sorted([x["thanh_tien"] for x in p["san_pham"]], reverse=True))
gio = sorted((x["so_luong"], x["don_gia"]) for x in p["san_pham"] if x["theo_gio"])
kiem("làm theo giờ: mỗi mức một dòng, số lượng là số GIỜ (D225/D233)", gio == [(1.5, 33_000), (2.0, 30_000)], str(gio))
kiem("đếm dòng chưa có giá (Bánh TT Tay + Máy = 2)", p["chua_gia"] == 2, str(p["chua_gia"]))
kiem("chỉ hiện khoản khác 0, đúng thứ tự phiếu giấy", [x["ten"] for x in p["cong"]]
     == ["Lương sản phẩm", "Tiền ăn ca + ăn đêm", "Thưởng thâm niên"], str(p["cong"]))
kiem("khấu trừ tách riêng, thực nhận = số trên phiếu", p["tru"] == [{"ten": "Các khoản phạt", "tien": 20_000}]
     and p["thuc_nhan"] == 255_225 and p["tong_tien"] == 275_225, str(p["tru"]))
kiem("mục Khấu trừ LUÔN có đủ hai khoản (BHXH 0 đồng vẫn trả) — đúng số trên phiếu, không lệch tổng",
     (p["bao_hiem"], p["tien_phat"], p["khau_tru_khac"], p["tong_khau_tru"]) == (0, 20_000, 0, 20_000),
     str({k: p[k] for k in ("bao_hiem", "tien_phat", "khau_tru_khac", "tong_khau_tru")}))
kiem("mức trừ bảo hiểm trên hồ sơ: chưa nhập → None (màn nhân sự không nhắc)", p["bhxh_ho_so"] is None, str(p["bhxh_ho_so"]))
kiem("Σ khoản cộng = tổng thu nhập trên phiếu (không sót thành phần nào)",
     sum(x["tien"] for x in p["cong"]) == p["tong_tien"])
kiem("lỗi phạt đọc đúng ô ly_do của SX Phieu Luong Phat (bản cũ đọc nhầm noi_dung → rỗng)",
     p["phat"] == [{"ly_do": "Hộp móp", "so_luong": 2.0, "gia_tien": 10_000.0, "tien": 20_000.0}], str(p["phat"]))
kiem("thông tin đầu phiếu", (p["loai"], p["thang"], p["nam"], p["da_duyet"], p["ten"], p["ngay_cong"])
     == ("khoan", 8, 2026, False, "Nguyễn Thị An", 2.5), str({k: p[k] for k in ("loai", "thang", "nam", "ten")}))

print("\n-- công nhật (SalaryDay) --")
n = PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))
kiem("các khoản theo thứ tự, bỏ khoản 0 (hỗ trợ ngày công, thâm niên)", [x["ten"] for x in n["cong"]] == [
    "Lương ngày công", "Lương làm thêm", "Tiền ăn ca", "Chuyên cần", "Hỗ trợ", "Thưởng khác"], str(n["cong"]))
kiem("Σ khoản cộng = tongtien của phiếu (đủ 8 thành phần như Client Script)",
     sum(x["tien"] for x in n["cong"]) == n["tong_tien"] == 7_530_000)
kiem("khấu trừ: bảo hiểm xã hội + các khoản phạt; thực nhận nguyên số phiếu", n["tru"] == [
    {"ten": "Bảo hiểm xã hội", "tien": 550_000}, {"ten": "Các khoản phạt", "tien": 30_000}]
     and n["thuc_nhan"] == 6_950_000, str(n["tru"]))
kiem("… tách riêng bao_hiem / tien_phat, cộng đúng tổng khấu trừ (khác = 0)",
     (n["bao_hiem"], n["tien_phat"], n["khau_tru_khac"], n["tong_khau_tru"]) == (550_000, 30_000, 0, 580_000))
kiem("mức trừ bảo hiểm trên hồ sơ (custom_bảo_hiểm) đi kèm để màn nhân sự đối chiếu", n["bhxh_ho_so"] == 550_000,
     str(n["bhxh_ho_so"]))
F.bang("SalaryDay")["PLC-0001"]["tongkhautru"] = 600_000      # phiếu cũ sửa tay: tổng lệch hai khoản
kiem("tổng khấu trừ trên phiếu lệch hai khoản → phần lệch thành 'khấu trừ khác' (không sửa số phiếu)",
     PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))["khau_tru_khac"] == 20_000)
F.bang("SalaryDay")["PLC-0001"]["tongkhautru"] = 580_000
F.META_FIELDS["Employee"] = {"employee_name", "status", "department"}     # site chưa có field custom_bảo_hiểm
kiem("site không có field custom_bảo_hiểm → bhxh_ho_so None, phiếu vẫn dựng được",
     PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))["bhxh_ho_so"] is None)
del F.META_FIELDS["Employee"]
kiem("phần chuyển khoản, lương cơ bản, ngày công / làm thêm lấy từ phiếu",
     (n["chuyen_khoan"], n["luong_co_ban"], n["ngay_cong"], n["ngay_san_xuat"], n["lam_them"])
     == (5_000_000, 6_500_000, 24, 26, 1.5))
kiem("bảng chấm công xếp theo ngày, kèm thứ (04/10/2026 là Chủ nhật)",
     [(x["ngay"], x["thu"], x["cong"], x["them_gio"]) for x in n["ngay"]] == [
         ("2026-10-01", "Thứ 5", 1.0, 2.5), ("2026-10-02", "Thứ 6", 0.5, 0.0), ("2026-10-03", "Thứ 7", 0.0, 0.0),
         ("2026-10-04", "Chủ nhật", 1.0, 0.0)], str(n["ngay"]))
kiem("lý do phạt đọc mềm (ô noidung)", n["phat"] == [{"ly_do": "Đi muộn", "so_luong": 3.0, "gia_tien": 10_000.0,
                                                      "tien": 30_000.0}], str(n["phat"]))
kiem("tên nhân viên tra từ Employee khi phiếu không có ô tên", n["ten"] == "Trần Văn Bình", n["ten"])
kiem("trạng thái của phiếu (status) + đã duyệt", n["trang_thai"] == "Đã thanh toán" and n["da_duyet"])
kiem("ghi chú", n["ghi_chu"] == "Tăng ca kiểm kê")
print("\n-- công nhật: tiền ước tính TỪNG NGÀY (yêu cầu 30/11/2026) --")
tn = {x["ngay"]: x for x in n["ngay"]}
kiem("mỗi ngày kèm tiền ước tính theo công thức tháng: 01/10 = 250.000 + làm thêm 2,5 giờ 93.750 + ăn trưa 30.000 "
     "(quy chế 09/TB-HGC; 2,5 giờ chưa có ăn tối)",
     (tn["2026-10-01"]["tien"], tn["2026-10-01"]["tien_cong"], tn["2026-10-01"]["tien_them"], tn["2026-10-01"]["tien_an"])
     == (373_750, 250_000, 93_750, 30_000), str(tn["2026-10-01"]))
kiem("… Chủ nhật 04/10 × 1,2 (300.000 + ăn trưa); nửa công 02/10 = 125.000 không ăn ca; ngày 0 công = 0",
     (tn["2026-10-04"]["tien"], tn["2026-10-04"]["he_so"], tn["2026-10-02"]["tien"], tn["2026-10-03"]["tien"])
     == (330_000, True, 125_000, 0), str([tn[d]["tien"] for d in sorted(tn)]))
u = n["uoc_tinh"]
kiem("phiếu ghi số KHÁC công thức (dữ liệu mẫu cố ý lệch) → khop=False, kèm cả hai con số để màn hình nói rõ",
     (u["tong"], u["phieu"], u["khop"]) == (828_750, 6_930_000, False), str(u))
kiem("… kèm đơn giá cho dòng 'cách ước tính' (1 công, 1 giờ làm thêm, ăn trưa, ăn tối + từ mấy giờ, hệ số)",
     (u["don_gia_cong"], u["gio_them"], u["an_ca"], u["an_dem"], u["gio_an_dem"], u["he_so_le"], u["binh_duong"])
     == (250_000, 37_500, 30_000, 15_000, 4, 1.2, False), str(u))
SD = F.nap("ns.salaryday")
F.them("SalaryDay", "PLC-KHOP", employee="HR-EMP-2", month=10, year=2026, docstatus=0, luongcoban=6_500_010,
       ngaysanxuat=26, chamcong=[dict(ngaycc=date(2026, 10, d), congngay=1, themgio=0) for d in (5, 6, 7)])
dk = F.get_doc("SalaryDay", "PLC-KHOP")
SD.tinh_lai(dk)
F.bang("SalaryDay")["PLC-KHOP"].update({k: dk.get(k) for k in ("luongngaycong", "luonglamthem", "anca", "tongtien")})
nk = PL.xem_nhat(F.get_doc("SalaryDay", "PLC-KHOP"))
kiem("phiếu tính đúng công thức → khop=True (Σ các ngày = lương ngày công + làm thêm + ăn ca trên phiếu)",
     nk["uoc_tinh"]["khop"] and nk["uoc_tinh"]["tong"] == nk["uoc_tinh"]["phieu"] == 840_001, str(nk["uoc_tinh"]))
kiem("… 1 công lẻ đồng (6.500.010 ÷ 26 = 250.000,38): làm tròn từng ngày mà CỘNG TAY các ngày vẫn ra đúng tổng "
     "(làm tròn từng ngày riêng lẻ ra 840.000 — hụt 1 đồng)",
     [x["tien"] for x in nk["ngay"]] == [280_001, 280_000, 280_000] and sum(x["tien"] for x in nk["ngay"])
     == nk["uoc_tinh"]["tong"], str([x["tien"] for x in nk["ngay"]]))
F.bang("SalaryDay")["PLC-KHOP"]["luongcoban"] = 0
n0 = PL.xem_nhat(F.get_doc("SalaryDay", "PLC-KHOP"))
kiem("phiếu chưa có lương cơ bản → không ước tính (uoc_tinh None, ngày không có tiền) — không ghi 0 đồng giả",
     n0["uoc_tinh"] is None and all("tien" not in x for x in n0["ngay"]))
ham = SD.tien_tung_ngay
del SD.tien_tung_ngay                       # tiến trình chưa restart sau git pull: module cũ chưa có hàm
n1 = PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))
SD.tien_tung_ngay = ham
kiem("module tính lương bản cũ (chưa restart) → phiếu vẫn dựng đủ, chỉ thiếu tiền ước tính",
     n1["uoc_tinh"] is None and n1["thuc_nhan"] == 6_950_000 and len(n1["ngay"]) == 4)
SD.tien_tung_ngay = lambda doc, ts=None: 1 / 0
kiem("… hàm ước tính lỗi bất ngờ → phiếu vẫn dựng (ước tính chỉ là phần thêm)",
     PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))["uoc_tinh"] is None)
SD.tien_tung_ngay = ham

# Ô lý do tên lạ → lấy ô chữ đầu tiên của bảng con theo meta
F.META_CHI_TIET["SalaryDay"] = [("bangghiloiphat", "Table", "SalaryDay Phat")]
F.META_CHI_TIET["SalaryDay Phat"] = [("soluong", "Float", None), ("motaloi", "Data", None), ("giatien", "Currency", None)]
F.bang("SalaryDay")["PLC-0001"]["bangghiloiphat"] = [dict(motaloi="Làm vỡ cốc", soluong=1, giatien=5_000,
                                                          thanhtienphat=5_000)]
n2 = PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))
kiem("ô lý do tên lạ → ô chữ đầu tiên của bảng con (theo meta)", n2["phat"][0]["ly_do"] == "Làm vỡ cốc", str(n2["phat"]))
F.bang("SalaryDay")["PLC-0001"]["bangghiloiphat"] = [dict(soluong=1, giatien=5_000, thanhtienphat=5_000)]
kiem("không có ô chữ nào → lý do rỗng, không lỗi", PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))["phat"][0]["ly_do"] == "")
F.bang("SalaryDay")["PLC-0001"]["chamcong"].append(dict(ngaycc=None, congngay=1, themgio=0))
kiem("dòng chấm công thiếu ngày không làm vỡ cả phiếu", len(PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0001"))["ngay"]) == 5)

print("\n-- API: quyền + tab Công & lương --")
nap_du_lieu()
F.dang_nhap("cn@x")
kiem("công nhân KHÔNG gọi được xem (API của phòng nhân sự)",
     "PermissionError" in (thu(lambda: PL.xem("SalaryDay", "PLC-0001"))[1] or ""))
kiem("… cũng không gọi được Công & lương", "PermissionError" in (thu(lambda: CL.thang("HR-EMP-2", 10, 2026))[1] or ""))
F.dang_nhap("Guest")
kiem("Guest bị chặn", "PermissionError" in (thu(lambda: PL.xem("SalaryDay", "PLC-0001"))[1] or ""))
F.dang_nhap("hr@x")
kiem("HR xem được phiếu", PL.xem("SX Phieu Luong", "PL-2026-8-HR-EMP-1")["thuc_nhan"] == 255_225)
kiem("DocType lạ (không phải phiếu lương) → chặn, không mở doc tuỳ ý",
     thu(lambda: PL.xem("User", "hr@x"))[1] is not None and thu(lambda: PL.xem("Employee", "HR-EMP-1"))[1] is not None)
kiem("phiếu không có → DoesNotExistError", "DoesNotExist" in (thu(lambda: PL.xem("SalaryDay", "X"))[1] or ""))
del F.DB["SX Phieu Luong"]
kiem("site không có app sx (không có bảng SX Phieu Luong) → báo rõ, không vỡ",
     "chưa có bảng" in (thu(lambda: PL.xem("SX Phieu Luong", "PL-1"))[1] or ""))
nap_du_lieu()
F.dang_nhap("hr@x")
c = CL.thang("HR-EMP-2", 10, 2026)
kiem("Công & lương: mỗi phiếu kèm view model `xem` + link In / Desk",
     len(c["phieu"]) == 1 and c["phieu"][0]["xem"]["thuc_nhan"] == 6_950_000
     and c["phieu"][0]["in_url"] == "/inphieuluong?loai=nhat&names=PLC-0001&kho=a4"
     and c["phieu"][0]["desk_url"] == "/app/salaryday/PLC-0001", str(c["phieu"][0].get("in_url")))
c = CL.thang("HR-EMP-1", 8, 2026)
kiem("… phiếu khoán: In bằng trang in của app (như công nhật), Desk trỏ sx-phieu-luong",
     c["phieu"][0]["in_url"] == "/inphieuluong?loai=khoan&names=PL-2026-8-HR-EMP-1&kho=a4"
     and c["phieu"][0]["desk_url"] == "/app/sx-phieu-luong/PL-2026-8-HR-EMP-1" and c["phieu"][0]["xem"]["loai"] == "khoan")
kiem("tháng không có phiếu → danh sách rỗng", CL.thang("HR-EMP-1", 9, 2026)["phieu"] == [])

print("\n-- sx D248: công nhật được thêm vào bảng ghi hộp — hai phiếu một tháng, bảo hiểm trừ ở phiếu công nhật --")
THONG = "HR-EMP-00078"


def nap_thong(them=True, nhat=None, khoan_bh=0, tay=0, ds=0):
    """Thông: công nhật, hồ sơ trừ bảo hiểm 525.000; phiếu khoán T12 (bảo hiểm `khoan_bh`); `nhat` = bảo hiểm trên
    phiếu công nhật T12 (None = chưa có phiếu công nhật); `them` = có dòng ở SX Settings → Công nhật thêm vào bảng ghi hộp."""
    nap_du_lieu()
    F.them("Employee", THONG, employee_name="Đào Quang Thông", status="Active", department="Công nhật - HGC",
           **{"custom_bảo_hiểm": 525_000})
    F.them("SX Phieu Luong", "PL-2026-12-" + THONG, employee=THONG, ten_nhan_vien="Đào Quang Thông", thang=12,
           nam=2026, docstatus=ds, luong_san_pham=800_000, tong_tien=800_000, bao_hiem=khoan_bh, bao_hiem_tay=tay,
           tien_phat=0, tong_khau_tru=khoan_bh, luong_thuc_nhan=800_000 - khoan_bh, chi_tiet=[], dong=[], phat=[])
    if nhat is not None:
        F.them("SalaryDay", "PLC-0078", employee=THONG, month=12, year=2026, docstatus=0, congngay=20,
               luongngaycong=6_000_000, tongtien=6_000_000, baohiem=nhat, tienphat=0, tongkhautru=nhat,
               luongthucnhan=6_000_000 - nhat, chamcong=[], bangghiloiphat=[])
    if them:
        F.them("SX Cong Nhat Ghi Hop", "r1", parent="SX Settings", parenttype="SX Settings",
               parentfield="them_ghi_hop", employee=THONG, ten_nhan_vien="Đào Quang Thông")
        F.them("SX Cong Nhat Ghi Hop", "r0", parent="SX Settings", parenttype="SX Settings",
               parentfield="them_ghi_hop", employee=None)                  # dòng trống — không làm gãy
    F.dang_nhap("hr@x")
    return PL.xem_khoan(F.get_doc("SX Phieu Luong", "PL-2026-12-" + THONG))


def co(p):
    return p["bh_o_phieu_nhat"], p["bh_phieu_nhat"]


p = nap_thong(nhat=525_000)
kiem("phiếu khoán của Thông: cờ 'bảo hiểm trừ ở phiếu công nhật' + số phiếu công nhật cùng tháng đã trừ (525.000)",
     co(p) == (True, 525_000), str(co(p)))
kiem("… số trên phiếu khoán giữ NGUYÊN (bảo hiểm 0, thực nhận 800.000) — chỉ thêm chú thích, không tính lại",
     (p["bao_hiem"], p["tong_khau_tru"], p["thuc_nhan"], p["bhxh_ho_so"]) == (0, 0, 800_000, 525_000), str(p["bao_hiem"]))
kiem("… đọc được danh sách thêm của sx, bỏ dòng trống", PL.cong_nhat_ghi_hop() == {THONG}, str(PL.cong_nhat_ghi_hop()))
kiem("chưa có phiếu công nhật tháng đó → cờ bật, số None (màn nhân sự nhắc 'chưa có phiếu công nhật')",
     co(nap_thong(nhat=None)) == (True, None), str(co(nap_thong(nhat=None))))
kiem("phiếu công nhật có nhưng cũng chưa trừ → cờ bật, số 0 (nhắc 'phiếu công nhật cũng chưa trừ')",
     co(nap_thong(nhat=0)) == (True, 0), str(co(nap_thong(nhat=0))))
nap_thong(nhat=525_000)
F.them("SalaryDay", "PLC-0078-T11", employee=THONG, month=11, year=2026, docstatus=1, baohiem=999_000, chamcong=[],
       bangghiloiphat=[])
F.them("SalaryDay", "PLC-0002-T12", employee="HR-EMP-2", month=12, year=2026, docstatus=1, baohiem=777_000,
       chamcong=[], bangghiloiphat=[])
kiem("chỉ lấy phiếu công nhật CÙNG tháng của CHÍNH người đó (không lẫn tháng khác / người khác)",
     co(PL.xem_khoan(F.get_doc("SX Phieu Luong", "PL-2026-12-" + THONG))) == (True, 525_000))
F.them("SalaryDay", "PLC-0078-HUY", employee=THONG, month=12, year=2026, docstatus=2, baohiem=111_000, chamcong=[],
       bangghiloiphat=[])
F.bang("SalaryDay")["PLC-0078"]["docstatus"] = 2
kiem("phiếu công nhật đã HUỶ không tính là đã trừ", co(PL.xem_khoan(F.get_doc(
    "SX Phieu Luong", "PL-2026-12-" + THONG))) == (True, None))
kiem("người KHÔNG ở bảng thêm (công khoán thường, bảo hiểm 0) → không cờ: vẫn 'tháng này không trừ' + nhắc như cũ",
     co(nap_thong(them=False, nhat=525_000)) == (False, None))
p = nap_thong(nhat=525_000, khoan_bh=200_000, tay=1)
kiem("phiếu khoán CÓ số bảo hiểm (nhập tay) → không cờ, hiện đúng số trên phiếu", co(p) == (False, None)
     and p["bao_hiem"] == 200_000 and p["tru"] == [{"ten": "Bảo hiểm xã hội", "tien": 200_000}], str(p["tru"]))
kiem("tích 'Nhập tay bảo hiểm' mà gõ 0 (bộ phận lương quyết không trừ) → không cờ, không ghi 'trừ ở phiếu công nhật'",
     co(nap_thong(nhat=525_000, khoan_bh=0, tay=1)) == (False, None))
nap_thong(nhat=525_000)
del F.DB["SX Cong Nhat Ghi Hop"]
kiem("site chưa có bảng thêm của sx (sx chưa migrate D248) → không cờ, phiếu hiện như trước, không vỡ",
     co(PL.xem_khoan(F.get_doc("SX Phieu Luong", "PL-2026-12-" + THONG))) == (False, None)
     and PL.cong_nhat_ghi_hop() == set())
nap_thong(nhat=525_000)
del F.DB["SalaryDay"]
kiem("site không có bảng SalaryDay → cờ bật, số None, không vỡ",
     co(PL.xem_khoan(F.get_doc("SX Phieu Luong", "PL-2026-12-" + THONG))) == (True, None))
n = nap_thong(nhat=525_000) and PL.xem_nhat(F.get_doc("SalaryDay", "PLC-0078"))
kiem("phiếu CÔNG NHẬT của Thông không đổi: bảo hiểm 525.000, không có cờ", n["bao_hiem"] == 525_000
     and not n.get("bh_o_phieu_nhat"), str(n.get("bh_o_phieu_nhat")))
nap_du_lieu()
F.dang_nhap("hr@x")

print("PHIEULUONG-OK" if not hong else f"PHIEULUONG: {hong} HỎNG")
sys.exit(1 if hong else 0)
