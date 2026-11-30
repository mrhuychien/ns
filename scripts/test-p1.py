"""P1 — tính lương công nhật phía máy chủ (ns.salaryday.tinh_lai) ra ĐÚNG như Client Script đang chạy trên site.

Bật P1 là bỏ "mở từng phiếu bấm Lưu" — máy chủ tính ngay mỗi lần phiếu được lưu (cả lúc /chamcong2 ghi công). Chỉ bật
được khi chắc chắn máy chủ ra đúng từng đồng như công thức kế toán đã xác nhận. Bài này chạy NGUYÊN Client Script của
site (scripts/fixtures/salaryday-client-script.js — người dùng gửi 30/11/2026, chép từ Desk) bằng Node, mô phỏng Desk
(hai frappe.call tra công tháng trước trả về SAU khi validate xong → bấm Lưu lần 2), rồi so TỪNG Ô với tinh_lai trên
cùng phiếu: hàng nghìn phiếu ngẫu nhiên phủ mọi nhánh — Chủ nhật, mùng 1/1, tháng 2, nửa công, làm thêm ≤ 3 / > 3 giờ,
ăn ca tối, Bình Dương, HR-EMP-00035 / 00045, sát ngưỡng chuyên cần / hỗ trợ ngày công (ngày SX lẻ nửa ngày), thâm niên
(qua năm), phạt, bảng chấm công trống.
Khác biệt có chủ đích (SPEC §7, đã duyệt): thâm niên mà THIẾU phiếu tháng trước — JS ra NaN, máy chủ coi tháng thiếu là
0 công. Cùng file: lệnh tinh_lai_nhap (tính lại phiếu nháp một lượt lúc bật P1) và cảnh báo tham số SX Settings khác JS.
Chạy: python3 scripts/test-p1.py   (không có Node → BỎ QUA phần so với JS, vẫn chạy phần còn lại)
"""
import json
import os
import random
import shutil
import subprocess
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

F.cai()
SD = F.nap("ns.salaryday")
TS = SD.tham_so()                         # không có app sx → giá trị gõ cứng trong Client Script
GOC = os.path.dirname(os.path.abspath(__file__))

hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


O_TIEN = ["month", "year", "congngay", "lamthem", "luongngaycong", "luonglamthem", "anca", "chuyencan",
          "hotrongaycong", "tienphat", "tongkhautru", "thamnienthangnay", "thamnienthangtruoc",
          "thamnienthangtruocnua", "thuongthamnien", "tongtien", "luongthucnhan"]


def lui(m, y, n):
    for _ in range(n):
        m -= 1
        if m <= 0:
            m, y = 12, y - 1
    return m, y


def phieu_ngau_nhien(rd, i):
    thang = rd.randint(1, 12)
    nam = rd.choice([2025, 2026])
    so_ngay = (date(nam + (thang == 12), thang % 12 + 1, 1) - date(nam, thang, 1)).days
    rows = []
    di_du = rd.random() < 0.2                               # đi đủ cả tháng → chạm chuyên cần mức cao (ngày SX > 29)
    if rd.random() > 0.02:                                  # 2% bảng chấm công trống
        p_co = rd.choice([0.6, 0.85, 1.0])
        for d in range(1, so_ngay + 1):
            if di_du or rd.random() < p_co:
                rows.append({"ngaycc": date(nam, thang, d).isoformat(),
                             "congngay": 1 if di_du else rd.choice([0, 0.5, 1, 1, 1, 1, 1]),
                             "themgio": rd.choice([0, 0, 0, 0, 1, 2, 2.5, 3, 3.5, 4, 8.5])})
        rd.shuffle(rows)
    tong_cong = sum(r["congngay"] for r in rows)
    # ngày SX sát số công đã làm (± nửa ngày) để chạm đủ ngưỡng chuyên cần / hỗ trợ ngày công, kể cả > 29
    ngaysx = max(0.0, rd.choice([tong_cong + rd.choice([-1.5, -1, -0.5, 0, 0.5, 1, 2]), rd.choice([0, 20, 21.5, 22, 26,
                                                                                                    29.5, 30, 31])]))
    emp = rd.choice(["HR-EMP-1", "HR-EMP-1", "HR-EMP-00035", "HR-EMP-00045"])
    doc = {
        "name": f"PLC-{i}", "employee": emp, "ngay": date(nam, thang, rd.randint(1, 28)).isoformat(),
        "department": rd.choice(["Văn phòng - HGC", "Văn phòng - HGC", "Bình Dương - HGC", "Kho - HGC"]),
        "luongcoban": rd.choice([5_200_000, 6_500_000, 7_150_000, 9_000_000, 6_500_010]),
        "ngaysanxuat": ngaysx, "baohiem": rd.choice([0, 0, 525_000]), "hotro": rd.choice([0, 300_000]),
        "thuongkhac": rd.choice([0, 100_000]), "ancatoi": rd.choice([0, 0, 1]),
        "tinhthuongthamnien": rd.choice([0, 1]), "thuongthamnien": 0, "thamnienthangnay": 0,
        "thamnienthangtruoc": 0, "thamnienthangtruocnua": 0, "month": 0, "year": 0,
        "chamcong": rows,
        "bangghiloiphat": [{"soluong": rd.choice([1, 2, 3]), "giatien": rd.choice([10_000, 20_000, 50_000])}
                           for _j in range(rd.choice([0, 0, 1, 3]))],
    }
    cong_cu = {}
    if doc["tinhthuongthamnien"]:                            # có đủ phiếu 2 tháng trước (thiếu → kiểm riêng bên dưới)
        for n in (1, 2):
            m, y = lui(thang, nam, n)
            cong_cu[f"{emp}|{m}|{y}"] = rd.choice([0, 12, 22.5, 24, 26, 27.25])
    return {"doc": doc, "cong_cu": cong_cu}


def tinh_server(muc):
    """tinh_lai THẬT trên bản sao phiếu; công tháng trước lấy từ "DB" giả giống hệt dữ liệu đưa cho JS."""
    F.DB["SalaryDay"] = {}
    for k, v in muc["cong_cu"].items():
        emp, m, y = k.split("|")
        F.them("SalaryDay", f"CU-{k}", employee=emp, month=int(m), year=int(y), congngay=v)
    doc = F.Document("SalaryDay", json.loads(json.dumps(muc["doc"])))
    SD.tinh_lai(doc, TS)
    return doc


def chay_js(ds, tz="Asia/Ho_Chi_Minh"):
    r = subprocess.run(["node", os.path.join(GOC, "p1-js.mjs")], input=json.dumps(ds), capture_output=True, text=True,
                       env=dict(os.environ, TZ=tz), timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-2000:])
    return json.loads(r.stdout)


def lech(doc, js):
    out = []
    for f in O_TIEN:
        a, b = doc.get(f), js.get(f)
        if a is None and b is None:                  # cả hai không ghi ô đó (bảng chấm công trống)
            continue
        if b is None or a is None or abs(float(a) - float(b)) > 1e-6:
            out.append((f, a, b))
    for i, (pa, pb) in enumerate(zip(doc.get("bangghiloiphat") or [], js.get("bangghiloiphat") or [])):
        if abs(float(pa.get("thanhtienphat") or 0) - float(pb.get("thanhtienphat") or 0)) > 1e-6:
            out.append((f"phat[{i}]", pa.get("thanhtienphat"), pb.get("thanhtienphat")))
    return out


print("-- tham số: không có SX Settings → đúng số gõ cứng trong Client Script --")
kiem("ăn ca 20.000 · ăn đêm 10.000 · hệ số 1,2 · chuyên cần 200.000 / 300.000 / 1.000.000 · chuẩn 22 · hỗ trợ 70.000 "
     "· thâm niên 5% · tháng cao điểm 11, 12, 1",
     (TS["AN_CA"], TS["AN_DEM"], TS["HE_SO_LE"], TS["CC_DAT"], TS["CC_DU"], TS["CC_DU_CAO_DIEM"], TS["CHUAN"],
      TS["HO_TRO_NGAY"], TS["TY_LE"], SD._thang_cao_diem(TS)) == (20_000, 10_000, 1.2, 200_000, 300_000, 1_000_000, 22,
                                                                  70_000, 0.05, {11, 12, 1}), str(TS))
kiem("… không tham số nào khác JS", SD.tham_so_khac_js(TS) == [])
kiem("SX Settings đặt khác JS (vd ăn ca 25.000 cho lương khoán) → đối chiếu cảnh báo rõ khoá + hai số",
     SD.tham_so_khac_js(dict(TS, AN_CA=25_000.0, THANG_CAO_DIEM="12,1")) == [("AN_CA", 25_000.0, 20_000.0),
                                                                           ("THANG_CAO_DIEM", "12,1", "11,12,1")],
     str(SD.tham_so_khac_js(dict(TS, AN_CA=25_000.0, THANG_CAO_DIEM="12,1"))))

if not shutil.which("node"):
    print("-- so với Client Script thật: BỎ QUA (máy này không có Node) --")
else:
    print("\n-- so TỪNG Ô với Client Script thật (Node, mô phỏng Desk) --")
    rd = random.Random(20261130)
    ds = [phieu_ngau_nhien(rd, i) for i in range(2000)]
    js = chay_js(ds)
    sai, nhanh = [], set()
    for muc, kq in zip(ds, js):
        doc = tinh_server(muc).as_dict()
        lc = lech(doc, kq["lan2"])
        if lc:
            sai.append((muc["doc"]["name"], lc[:3]))
        d = muc["doc"]
        thang = int(d["ngay"][5:7])
        nhanh.add((d["department"] == "Bình Dương - HGC", d["employee"], d["ancatoi"], d["tinhthuongthamnien"],
                   thang == 1, thang == 2))
    kiem(f"{len(ds)} phiếu: máy chủ = Client Script sau lần Lưu thứ 2 ở MỌI ô tiền (công, làm thêm, lương ngày công, "
         "làm thêm, ăn ca, chuyên cần, hỗ trợ ngày công, phạt, khấu trừ, thâm niên ×4, tổng, thực nhận)",
         not sai, f"{len(sai)} phiếu lệch, vd {sai[:2]}")
    kiem("… phủ các tổ hợp nhánh (Bình Dương × mã đặc biệt × ăn ca tối × thâm niên × tháng 1 / tháng 2)", len(nhanh) >= 70,
         str(len(nhanh)))
    muc_cc = {}
    for m, k in zip(ds, js):
        if k["lan2"].get("chuyencan"):
            t = int(m["doc"]["ngay"][5:7])
            muc_cc.setdefault(k["lan2"]["chuyencan"], set()).add(t)
    kiem("… chạm đủ ba mức chuyên cần: 200.000, 300.000 (tháng thường) và 1.000.000 ở CẢ ba tháng cao điểm 11, 12, 1",
         {200_000, 300_000, 1_000_000} <= set(muc_cc) and {11, 12, 1} <= muc_cc.get(1_000_000, set())
         and not ({11, 12, 1} & muc_cc.get(300_000, set())), str({k: sorted(v) for k, v in muc_cc.items()}))
    kiem("… chạm hỗ trợ ngày công (ngày SX < 22) cả nhánh lệch nửa ngày",
         sum(1 for k in js if k["lan2"].get("hotrongaycong")) >= 20, str(sum(1 for k in js if k["lan2"].get("hotrongaycong"))))
    co = [(m, k) for m, k in zip(ds, js) if m["doc"]["tinhthuongthamnien"] and m["doc"]["chamcong"]]
    kiem("thâm niên: lần Lưu 1 trên Desk tổng tiền CHƯA gồm thưởng thâm niên (frappe.call về sau) — lý do phải bấm Lưu 2 "
         "lần; máy chủ ra ngay kết quả lần Lưu 2",
         any(abs(k["lan1"]["tongtien"] - k["lan2"]["tongtien"]) > 1 for _m, k in co)
         and all(abs(float(tinh_server(m).get("tongtien")) - k["lan2"]["tongtien"]) < 1e-6 for m, k in co[:50]))
    rong = [(m, k) for m, k in zip(ds, js) if not m["doc"]["chamcong"]]
    kiem("bảng chấm công trống: cả hai chỉ đặt tháng / năm, không tính tiền", rong and all(
        not lech(tinh_server(m).as_dict(), k["lan2"]) and k["lan2"].get("tongtien") is None
        and k["lan2"]["month"] == int(m["doc"]["ngay"][5:7]) for m, k in rong),
         str(len(rong)))
    js_utc = chay_js(ds[:300], tz="UTC")
    kiem("trình duyệt múi giờ khác (UTC) vẫn ra như trên — Chủ nhật / 1-1 không lệch ngày",
         all(not lech(tinh_server(m).as_dict(), k["lan2"]) for m, k in zip(ds[:300], js_utc)))

    print("\n-- khác biệt có chủ đích (SPEC §7) --")
    rd2 = random.Random(7)
    thieu = phieu_ngau_nhien(rd2, 9999)
    thieu["doc"].update(tinhthuongthamnien=1, employee="HR-EMP-1")
    thieu["cong_cu"] = {}                                         # không có phiếu tháng trước
    k = chay_js([thieu])[0]["lan2"]
    s = tinh_server(thieu)
    kiem("thâm niên mà THIẾU phiếu tháng trước: Client Script ra NaN (tổng tiền / thực nhận hỏng); máy chủ coi tháng "
         "thiếu là 0 công — tổng tiền là số thật", k["tongtien"] is None and k["luongthucnhan"] is None
         and float(s.get("tongtien")) > 0 and float(s.get("thamnienthangtruoc")) == 0, str((k["tongtien"], s.get("tongtien"))))

print("\n-- tinh_lai_nhap: tính lại một lượt phiếu NHÁP lúc bật P1 --")
F.don_dep()
D = date


def nhap(ten, **kw):
    d = dict(employee="HR-EMP-1", department="Văn phòng - HGC", month=11, year=2026, ngay="2026-11-15",
             luongcoban=6_500_000, ngaysanxuat=26, baohiem=0, hotro=0, thuongkhac=0, ancatoi=0, tinhthuongthamnien=0,
             docstatus=0, luongngaycong=1_000_000, luonglamthem=0, anca=80_000, chuyencan=0, hotrongaycong=0,
             thuongthamnien=0, tongtien=1_080_000, tongkhautru=0, luongthucnhan=1_080_000,
             chamcong=[dict(ngaycc=D(2026, 11, d), congngay=1, themgio=0) for d in (2, 3, 4, 5, 6)], bangghiloiphat=[])
    d.update(kw)
    F.them("SalaryDay", ten, **d)


nhap("CU")                                              # tiền tính tới 4 ngày, bảng đã có 5 ngày (/chamcong2 ghi thêm)
nhap("DUNG", luongngaycong=1_250_000, anca=100_000, tongtien=1_350_000, luongthucnhan=1_350_000)   # đã đúng
nhap("DUYET", docstatus=1)                              # đã duyệt — không đụng
nhap("THANG10", month=10, ngay="2026-10-15", chamcong=[dict(ngaycc=D(2026, 10, 1), congngay=1, themgio=0)])
nhap("HONG")
goc_save = F.Document.save


def save_co_loi(self, ignore_permissions=None):
    if self.name == "HONG":
        raise F.ValidationError("Phiếu đang bị khoá bởi người khác")
    return goc_save(self, ignore_permissions)


F.Document.save = save_co_loi
r = SD.tinh_lai_nhap(11, 2026, in_bang=False)
kiem("xem trước (mặc định): liệt kê phiếu sẽ đổi + ô đổi, KHÔNG ghi gì",
     [x["name"] for x in r["doi"]] == ["CU", "HONG"] and not r["da_luu"] and r["khong_doi"] == 1
     and F.bang("SalaryDay")["CU"]["tongtien"] == 1_080_000, str([x["name"] for x in r["doi"]]))
kiem("… ô đổi đúng: lương ngày công 1.000.000 → 1.250.000, ăn ca 80.000 → 100.000",
     ("luongngaycong", 1_000_000, 1_250_000, 250_000) in r["doi"][0]["diff"]
     and ("anca", 80_000, 100_000, 20_000) in r["doi"][0]["diff"], str(r["doi"][0]["diff"]))
r = SD.tinh_lai_nhap(11, 2026, luu=1, in_bang=False)
kiem("lưu thật khi P1 CHƯA bật → từ chối, không ghi gì (phải đối chiếu + bật trước)",
     "P1 chưa bật" in r.get("loi_chung", "") and F.bang("SalaryDay")["CU"]["tongtien"] == 1_080_000)
F.CONF["ns_tinh_lai_salaryday"] = 1
r = SD.tinh_lai_nhap(11, 2026, luu=1, in_bang=False)
cu = F.bang("SalaryDay")["CU"]
kiem("P1 bật + lưu: phiếu nháp được tính lại và LƯU (tổng tiền 1.350.000)",
     r["da_luu"] and (cu["luongngaycong"], cu["anca"], cu["tongtien"], cu["luongthucnhan"])
     == (1_250_000, 100_000, 1_350_000, 1_350_000), str({k: cu[k] for k in ("luongngaycong", "anca", "tongtien")}))
kiem("… phiếu đã duyệt / tháng khác không đụng", F.bang("SalaryDay")["DUYET"]["tongtien"] == 1_080_000
     and F.bang("SalaryDay")["THANG10"]["tongtien"] == 1_080_000)
kiem("… phiếu lỗi khi lưu: in ra, các phiếu khác vẫn lưu", [x["name"] for x in r["loi"]] == ["HONG"]
     and "khoá" in r["loi"][0]["loi"] and [x["name"] for x in r["doi"]] == ["CU"])
F.Document.save = goc_save
r = SD.tinh_lai_nhap(11, 2026, luu=1, in_bang=False)
kiem("chạy lại: chỉ còn phiếu chưa lưu được, phiếu đã đúng không lưu lại", [x["name"] for x in r["doi"]] == ["HONG"]
     and r["khong_doi"] == 2)

print("P1-OK" if not hong else f"P1: {hong} HỎNG")
sys.exit(1 if hong else 0)
