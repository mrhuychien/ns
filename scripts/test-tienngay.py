"""Tiền TỪNG NGÀY của phiếu công nhật (ns.salaryday.tien_tung_ngay) — tách ĐÚNG công thức tháng tinh_lai.

Lịch phiếu lương công nhật hiện tiền ước tính từng ngày (yêu cầu 30/11/2026). Sai là sai kiểu công nhân cầm máy cộng
lại rồi thắc mắc — nên canh: Σ các ngày = luongngaycong + luonglamthem + anca mà tinh_lai (port y nguyên Client
Script) tính, trên hàng trăm phiếu ngẫu nhiên phủ mọi nhánh: ngày thường / Chủ nhật / mùng 1/1, nửa công, làm thêm
dưới / từ 4 giờ (quy chế 09/TB-HGC — và quy tắc cũ của Client Script: trên 3 giờ), ăn ca tối tại công ty, Bình Dương - HGC, HR-EMP-00035 (không ăn ca), HR-EMP-00045 (giờ / 8,5), dòng
thiếu ngày, tham số SX Settings khác mặc định. Cộng thêm vài ca tính tay để đọc được.
Chạy: python3 scripts/test-tienngay.py
"""
import itertools
import os
import random
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

F.cai()
SD = F.nap("ns.salaryday")
TS = SD.tham_so()                         # không có app sx → số của quy chế: ăn trưa 30.000, ăn tối 15.000, hệ số 1,2

hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


def phieu(rows, **kw):
    d = dict(name="PLC-X", employee="HR-EMP-1", department="Văn phòng - HGC", month=10, year=2026,
             luongcoban=6_500_000, ancatoi=0, ngaysanxuat=26, hotro=0, thuongkhac=0, baohiem=0, tinhthuongthamnien=0,
             chamcong=rows, bangghiloiphat=[])
    d.update(kw)
    return F.Document("SalaryDay", d)


def ngay1(row, ts=TS, **kw):
    """Tiền của MỘT dòng chấm công (làm tròn đồng)."""
    t = SD.tien_tung_ngay(phieu([row], **kw), ts)["ngay"][0]
    return {k: round(t[k]) for k in ("luong", "lam_them", "an", "tong")}


def ba_khoan(doc, ts=TS):
    a = F.Document("SalaryDay", doc.as_dict())               # bản riêng: tinh_lai ghi đè tiền trên doc
    SD.tinh_lai(a, ts)
    return a.get("luongngaycong") or 0, a.get("luonglamthem") or 0, a.get("anca") or 0


print("-- tính tay (lương cơ bản 6.500.000 → 1 công = 250.000; hệ số 1,2; quy chế 09/TB-HGC: ăn trưa 30.000, ăn tối "
      "15.000 khi làm thêm từ 4 giờ) --")
D = date
kiem("ngày thường đủ công + 2 giờ làm thêm: 250.000 + 250.000 ÷ 8 × 2 × 1,2 + ăn trưa = 355.000",
     ngay1(dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=2))
     == {"luong": 250_000, "lam_them": 75_000, "an": 30_000, "tong": 355_000})
kiem("Chủ nhật đủ công: 250.000 × 1,2 + ăn trưa = 330.000", ngay1(dict(ngaycc=D(2026, 10, 4), congngay=1, themgio=0))
     == {"luong": 300_000, "lam_them": 0, "an": 30_000, "tong": 330_000})
kiem("mùng 1/1 (Thứ 5) tính như Chủ nhật", ngay1(dict(ngaycc=D(2026, 1, 1), congngay=1, themgio=0), month=1)["tong"]
     == 330_000)
kiem("ngày lễ trong danh sách (24/11/2026 — thứ Ba) tính như Chủ nhật: 300.000 + ăn trưa",
     ngay1(dict(ngaycc=D(2026, 11, 24), congngay=1, themgio=0), month=11)["tong"] == 330_000)
kiem("… theo quy tắc ngày lễ cũ của Client Script (chỉ 1/1) thì là ngày thường: 280.000",
     ngay1(dict(ngaycc=D(2026, 11, 24), congngay=1, themgio=0), dict(TS, NGAY_NHU_CHU_NHAT=SD.JS_NGAY_LE),
           month=11)["tong"] == 280_000)
kiem("nửa công: 125.000, KHÔNG ăn ca (ăn ca chỉ ngày đủ 1 công)",
     ngay1(dict(ngaycc=D(2026, 10, 3), congngay=0.5, themgio=0)) == {"luong": 125_000, "lam_them": 0, "an": 0,
                                                                    "tong": 125_000})
kiem("làm thêm trên 3 giờ: thêm ăn đêm (4 giờ → 250.000 + 150.000 + 30.000 + 15.000 = 445.000)",
     ngay1(dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=4))["tong"] == 445_000)
kiem("… làm thêm 3,5 giờ: CÓ ăn đêm; 3 giờ đúng: CHƯA có (08/12/2026: trên 3 giờ — như Client Script cũ, mức 15.000)",
     ngay1(dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=3.5))["an"] == 45_000
     and ngay1(dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=3))["an"] == 30_000
     and SD.tien_tung_ngay(phieu([dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=3.5)]), SD.tham_so_js())["ngay"][0][
         "an"] == 30_000 and SD.tien_tung_ngay(phieu([dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=3)]),
                                               SD.tham_so_js())["ngay"][0]["an"] == 20_000)
kiem("… phiếu đánh dấu ăn ca tối tại công ty → không ăn tối", ngay1(dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=4),
                                                                   ancatoi=1)["tong"] == 430_000)
kiem("Bình Dương - HGC: không hệ số Chủ nhật / làm thêm (giờ ÷ 8), ăn ca theo công nguyên",
     ngay1(dict(ngaycc=D(2026, 10, 4), congngay=1.5, themgio=4), department="Bình Dương - HGC")
     == {"luong": 375_000, "lam_them": 125_000, "an": 30_000, "tong": 530_000})
kiem("HR-EMP-00035: không ăn ca (chép từ Client Script)", ngay1(dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=4),
                                                               employee="HR-EMP-00035")["an"] == 0)
kiem("HR-EMP-00045: giờ làm thêm chia 8,5 (8,5 giờ = 1 công × 1,2 = 300.000)",
     ngay1(dict(ngaycc=D(2026, 10, 1), congngay=0, themgio=8.5), employee="HR-EMP-00045")["lam_them"] == 300_000)
ts2 = dict(TS, AN_CA=25_000.0, AN_DEM=12_000.0, HE_SO_LE=1.5)
kiem("tham số SX Settings khác (ăn ca 25.000, hệ số 1,5) → theo tham số",
     ngay1(dict(ngaycc=D(2026, 10, 4), congngay=1, themgio=4), ts2) == {"luong": 375_000, "lam_them": 187_500,
                                                                        "an": 37_000, "tong": 599_500})
kiem("chưa có lương cơ bản / không có dòng chấm công → None (không ước tính bừa)",
     SD.tien_tung_ngay(phieu([dict(ngaycc=D(2026, 10, 1), congngay=1)], luongcoban=0)) is None
     and SD.tien_tung_ngay(phieu([])) is None)
t = SD.tien_tung_ngay(phieu([dict(ngaycc=D(2026, 10, 4), congngay=1, themgio=0)]))
kiem("kèm đơn giá để màn hình ghi cách tính (1 công, hệ số, giờ chuẩn, ăn ca / ăn đêm)",
     (round(t["don_gia_cong"]), t["he_so_le"], t["gio_chuan"], t["an_ca"], t["an_dem"], t["binh_duong"])
     == (250_000, 1.2, 8.0, 30_000, 15_000, False) and t["ngay"][0]["he_so"] is True and t["gio_an_dem"] == 3, str(t))

print("\n-- Σ các ngày = đúng ba khoản tinh_lai tính, trên phiếu ngẫu nhiên --")
rd = random.Random(20261130)
sai, nhanh = [], set()
TO_HOP = list(itertools.product((False, True), ("HR-EMP-1", "HR-EMP-00035", "HR-EMP-00045"), (0, 1), (False, True)))
for bd, emp, ancatoi, thang1 in TO_HOP:        # Bình Dương × mã đặc biệt × ăn ca tối × tháng 1 (có mùng 1/1)
    for _i in range(25):
        thang = 1 if thang1 else rd.randint(2, 12)
        nam = rd.choice([2025, 2026])
        so_ngay = (date(nam + (thang == 12), thang % 12 + 1, 1) - date(nam, thang, 1)).days
        rows = [dict(ngaycc=date(nam, thang, d), congngay=rd.choice([0, 0.5, 1, 1, 1, 1.5]),
                     themgio=rd.choice([0, 0, 0, 1, 2, 2.5, 3, 3.25, 4, 5.5, 8.5]))
                for d in range(1, so_ngay + 1) if rd.random() < 0.8]
        if rd.random() < 0.1:
            rows.append(dict(ngaycc=None, congngay=1, themgio=rd.choice([0, 4])))        # dòng thiếu ngày
        rd.shuffle(rows)
        if not rows:
            continue
        doc = phieu(rows, month=thang, year=nam, employee=emp, ancatoi=ancatoi,
                    department="Bình Dương - HGC" if bd else rd.choice(["Văn phòng - HGC", "Công khoán - HGC", None]),
                    luongcoban=rd.choice([5_200_000, 6_500_000, 7_150_000, 9_000_000]))
        ts = rd.choice([TS, ts2, SD.tham_so_js(), dict(TS, NGAY_NHU_CHU_NHAT=SD.JS_NGAY_LE),
                        dict(ts2, NGAY_NHU_CHU_NHAT="27/07, 24/11/2026"), dict(ts2, GIO_AN_DEM=4), dict(ts2, GIO_AN_DEM=2.5)])
        lnc, llt, anca = ba_khoan(doc, ts)
        t = SD.tien_tung_ngay(doc, ts)
        ok = (len(t["ngay"]) == len(rows)
              and abs(sum(x["luong"] + x["lam_them"] for x in t["ngay"]) - (lnc + llt)) < 1e-6
              and abs(sum(x["an"] for x in t["ngay"]) - anca) < 1e-6
              and abs(t["tong"] - (lnc + llt + anca)) < 1e-6)
        if not ok:
            sai.append((bd, emp, ancatoi, thang, t["tong"], lnc + llt + anca))
        nhanh.add((bd, emp, ancatoi, thang1))
kiem(f"{len(TO_HOP) * 25} phiếu: Σ (ngày công + làm thêm) = luongngaycong + luonglamthem; Σ ăn = anca — không lệch "
     "một đồng", not sai, str(sai[:3]))
kiem("… phủ đủ 24 tổ hợp nhánh (Bình Dương × mã đặc biệt × ăn ca tối × tháng 1)", len(nhanh) == len(TO_HOP) == 24,
     str(len(nhanh)))

print("TIENNGAY-OK" if not hong else f"TIENNGAY: {hong} HỎNG")
sys.exit(1 if hong else 0)
