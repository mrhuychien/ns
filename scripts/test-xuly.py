"""Bảng lương tháng: NHẬP NGÀY SẢN XUẤT + DUYỆT phiếu lương (ns/api/xu_ly_luong.py) — yêu cầu 01/12/2026.

Ghi vào phiếu lương là ghi TIỀN: Ngày sản xuất đổi chuyên cần / hỗ trợ việc làm; duyệt là chốt phiếu công nhân được trả.
Canh:
  · quyền: nhập ngày SX — phòng nhân sự (HR User trở lên); duyệt — CHỈ quản trị viên (HR Manager / System Manager);
    khách / công nhân bị chặn;
  · ngày SX: số nguyên 1…31 và không quá số ngày của tháng phiếu (tháng 2 có 28 ngày); chỉ phiếu NHÁP (đã duyệt / huỷ →
    bỏ qua, nói rõ); "chỉ phiếu chưa nhập" không ghi đè số đã có; số không đổi thì không lưu lại; lưu qua doc.save()
    (controller tính lại tiền);
  · duyệt: chỉ phiếu NHÁP; chặn phiếu chưa nhập Ngày sản xuất, phiếu trùng (một người hai phiếu một tháng), phiếu công
    nhật khi máy chủ chưa tính; ô Trạng thái công nhật "Dự thảo" → "Đã duyệt" ("Đã chi trả" giữ nguyên); tổng thực nhận;
  · một phiếu lỗi (vd sx chặn vì nợ đơn giá) → lùi đúng savepoint của phiếu đó, phiếu khác vẫn xong;
  · tối đa 500 phiếu một lượt; danh sách trống → báo.
Chạy: python3 scripts/test-xuly.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


def loi(fn):
    try:
        fn()
        return None
    except Exception as e:      # noqa: BLE001
        return e


fr = F.cai()
SP = []                                                    # nhật ký savepoint / rollback
fr.db.savepoint = lambda ten: SP.append(("sp", ten))
fr.db.rollback = lambda save_point=None, **k: SP.append(("lui", save_point))
F.nap_ns()
SD = F.nap("ns.salaryday")
XL = F.nap("ns.api.xu_ly_luong")


def du_lieu():
    F.don_dep()
    SP.clear()
    for r in ("System Manager", "HR Manager", "HR User"):
        F.them("Role", r, role_name=r, desk_access=1)
    F.them_user("hr@x", ["HR User"])
    F.them_user("ql@x", ["HR Manager"])
    F.them_user("cn@x", [])
    F.them("DocType", "SalaryDay", module="NS", custom=0)        # đã migrate: máy chủ tính lương công nhật
    nhat = dict(month=11, year=2026, docstatus=0, status="Dự thảo", ngaysanxuat=0, luongthucnhan=5_000_000)
    F.them("SalaryDay", "PLC-1", employee="E1", **nhat)
    F.them("SalaryDay", "PLC-2", employee="E2", **dict(nhat, ngaysanxuat=26, luongthucnhan=6_000_000))
    F.them("SalaryDay", "PLC-3", employee="E3", **dict(nhat, docstatus=1, ngaysanxuat=26, status="Đã duyệt"))
    F.them("SalaryDay", "PLC-4", employee="E4", **dict(nhat, ngaysanxuat=26))
    F.them("SalaryDay", "PLC-5", employee="E4", **dict(nhat, ngaysanxuat=26))         # trùng PLC-4
    F.them("SalaryDay", "PLC-6", employee="E6", **dict(nhat, month=2, year=2026))      # tháng 2/2026: 28 ngày
    F.them("SalaryDay", "PLC-7", employee="E7", **dict(nhat, ngaysanxuat=26, status="Đã chi trả"))
    F.them("SalaryDay", "PLC-HUY", employee="E8", **dict(nhat, docstatus=2))
    khoan = dict(thang=11, nam=2026, docstatus=0, ngay_san_xuat=0, luong_thuc_nhan=7_000_000)
    F.them("SX Phieu Luong", "PL-1", employee="K1", **khoan)
    F.them("SX Phieu Luong", "PL-NO", employee="K2", **dict(khoan, ngay_san_xuat=25))


du_lieu()
print("-- quyền --")
F.dang_nhap("Guest")
kiem("khách: không nhập ngày SX, không duyệt", isinstance(loi(lambda: XL.ngay_san_xuat("nhat", ["PLC-1"], 26)),
                                                         F.PermissionError)
     and isinstance(loi(lambda: XL.duyet("nhat", ["PLC-2"])), F.PermissionError))
F.dang_nhap("cn@x")
kiem("công nhân (không vai HR): bị chặn", isinstance(loi(lambda: XL.ngay_san_xuat("nhat", ["PLC-1"], 26)), F.PermissionError))
F.dang_nhap("hr@x")
kiem("HR User: nhập được ngày SX nhưng KHÔNG duyệt được (chỉ quản trị viên)",
     loi(lambda: XL.ngay_san_xuat("nhat", ["PLC-1"], 26)) is None
     and isinstance(loi(lambda: XL.duyet("nhat", ["PLC-2"])), F.PermissionError)
     and F.bang("SalaryDay")["PLC-2"]["docstatus"] == 0)

print("\n-- nhập Ngày sản xuất --")
du_lieu()
F.dang_nhap("hr@x")
for sai in (0, 32, 2.5, "abc", "", None, -3):
    e = loi(lambda: XL.ngay_san_xuat("nhat", ["PLC-1"], sai))
    if not (e and "số nguyên từ 1 đến 31" in str(e)):
        kiem(f"số không hợp lệ {sai!r} → báo", False, str(e))
        break
else:
    kiem("số không hợp lệ (0, 32, 2,5, chữ, trống, âm) → báo, không ghi", F.bang("SalaryDay")["PLC-1"]["ngaysanxuat"] == 0)
kiem("loại lương lạ / danh sách trống / quá 500 phiếu → báo",
     loi(lambda: XL.ngay_san_xuat("xyz", ["PLC-1"], 26)) is not None
     and "Chưa chọn" in str(loi(lambda: XL.ngay_san_xuat("nhat", [], 26)))
     and "tối đa" in str(loi(lambda: XL.ngay_san_xuat("nhat", [f"P{i}" for i in range(501)], 26))))
r = XL.ngay_san_xuat("nhat", ["PLC-1", "PLC-2", "PLC-3", "PLC-HUY", "PLC-KHONG", "PLC-1"], "26")
kiem("ghi phiếu nháp (cũ 0 → 26), phiếu đã đúng không lưu lại, đã duyệt / đã huỷ bỏ qua có lý do, phiếu không có → lỗi; "
     "tên lặp chỉ một lần",
     [x["name"] for x in r["da"]] == ["PLC-1"] and r["da"][0]["cu"] == 0 and r["da"][0]["moi"] == 26
     and r["khong_doi"] == ["PLC-2"] and [(x["name"], x["ly_do"]) for x in r["bo_qua"]]
     == [("PLC-3", "Phiếu đã duyệt"), ("PLC-HUY", "Phiếu đã huỷ")]
     and [x["name"] for x in r["loi"]] == ["PLC-KHONG"] and F.bang("SalaryDay")["PLC-1"]["ngaysanxuat"] == 26, str(r))
kiem("… phiếu đã duyệt KHÔNG bị đổi", F.bang("SalaryDay")["PLC-3"]["ngaysanxuat"] == 26
     and F.bang("SalaryDay")["PLC-3"]["docstatus"] == 1)
F.bang("SalaryDay")["PLC-4"]["ngaysanxuat"] = 0
r = XL.ngay_san_xuat("nhat", ["PLC-1", "PLC-4"], 30, chi_trong=1)
kiem("'chỉ phiếu chưa nhập': phiếu đã có số (26) giữ nguyên, phiếu trống được ghi 30",
     [x["name"] for x in r["da"]] == ["PLC-4"] and r["bo_qua"] == [{"name": "PLC-1", "ly_do": "Đã có 26 ngày"}]
     and F.bang("SalaryDay")["PLC-1"]["ngaysanxuat"] == 26 and F.bang("SalaryDay")["PLC-4"]["ngaysanxuat"] == 30, str(r))
r = XL.ngay_san_xuat("nhat", ["PLC-6"], 30)
kiem("tháng 2/2026 chỉ có 28 ngày → 30 bị từ chối; 28 thì được",
     r["loi"] == [{"name": "PLC-6", "loi": "Tháng 2/2026 chỉ có 28 ngày."}] and not r["da"]
     and XL.ngay_san_xuat("nhat", ["PLC-6"], 28)["da"][0]["moi"] == 28, str(r))
r = XL.ngay_san_xuat("khoan", ["PL-1"], 25)
kiem("phiếu khoán: ghi vào ô ngay_san_xuat", [x["name"] for x in r["da"]] == ["PL-1"]
     and F.bang("SX Phieu Luong")["PL-1"]["ngay_san_xuat"] == 25, str(r))
goc_save = F.Document.save


def save_hong(self, ignore_permissions=None):
    if self.name == "PLC-2":
        raise F.ValidationError("Phiếu đang bị người khác sửa")
    return goc_save(self, ignore_permissions)


F.Document.save = save_hong
SP.clear()
r = XL.ngay_san_xuat("nhat", ["PLC-2", "PLC-7"], 27)
F.Document.save = goc_save
kiem("lưu một phiếu lỗi → lùi ĐÚNG savepoint của phiếu đó, báo lỗi; phiếu khác vẫn lưu",
     r["loi"] == [{"name": "PLC-2", "loi": "Phiếu đang bị người khác sửa"}] and [x["name"] for x in r["da"]] == ["PLC-7"]
     and ("lui", XL.SP) in SP and SP.count(("sp", XL.SP)) == 2 and F.bang("SalaryDay")["PLC-7"]["ngaysanxuat"] == 27,
     str((r, SP)))

print("\n-- duyệt --")
du_lieu()
F.dang_nhap("ql@x")
F.bang("SalaryDay")["PLC-1"]["ngaysanxuat"] = 0
r = XL.duyet("nhat", ["PLC-1", "PLC-2", "PLC-3", "PLC-4", "PLC-7", "PLC-KHONG"])
b = F.bang("SalaryDay")
kiem("duyệt phiếu nháp đủ điều kiện; tổng thực nhận đúng", [x["name"] for x in r["da"]] == ["PLC-2", "PLC-7"]
     and b["PLC-2"]["docstatus"] == 1 and b["PLC-7"]["docstatus"] == 1 and r["tong_thuc_nhan"] == 11_000_000, str(r))
kiem("… chặn phiếu CHƯA nhập Ngày sản xuất (trống = chuyên cần / hỗ trợ việc làm tính sai) — vẫn là nháp",
     any(x["name"] == "PLC-1" and "Ngày sản xuất" in x["loi"] for x in r["loi"]) and b["PLC-1"]["docstatus"] == 0)
kiem("… chặn phiếu TRÙNG (một người hai phiếu một tháng) — nêu tên phiếu kia",
     any(x["name"] == "PLC-4" and "PLC-5" in x["loi"] for x in r["loi"]) and b["PLC-4"]["docstatus"] == 0)
kiem("… phiếu đã duyệt bỏ qua; phiếu không có báo lỗi", r["bo_qua"] == [{"name": "PLC-3", "ly_do": "Đã duyệt"}]
     and any(x["name"] == "PLC-KHONG" for x in r["loi"]))
kiem("… Trạng thái công nhật 'Dự thảo' → 'Đã duyệt'; 'Đã chi trả' giữ nguyên",
     b["PLC-2"]["status"] == "Đã duyệt" and b["PLC-7"]["status"] == "Đã chi trả")
F.bang("DocType")["SalaryDay"]["module"] = "Projects"
e = loi(lambda: XL.duyet("nhat", ["PLC-5"]))
kiem("công nhật khi máy chủ CHƯA tính (chưa migrate) → không duyệt từ app (số trên phiếu chưa chắc đúng)",
     e is not None and "chưa tính ở máy chủ" in str(e) and b["PLC-5"]["docstatus"] == 0, str(e))
F.bang("DocType")["SalaryDay"]["module"] = "NS"


def chan_no_gia(doc):           # giả sx chan_duyet_phieu_luong (D99)
    if doc.name == "PL-NO":
        raise F.ValidationError("Phiếu còn 2 dòng nợ đơn giá — nhập giá trước khi duyệt")


F.NOP["SX Phieu Luong"] = chan_no_gia
F.bang("SX Phieu Luong")["PL-1"]["ngay_san_xuat"] = 25
SP.clear()
r = XL.duyet("khoan", ["PL-NO", "PL-1"])
kiem("khoán: sx chặn duyệt (nợ đơn giá) → lỗi đúng phiếu đó, lùi savepoint; phiếu khác vẫn duyệt",
     [x["name"] for x in r["da"]] == ["PL-1"] and r["loi"][0]["name"] == "PL-NO" and "nợ đơn giá" in r["loi"][0]["loi"]
     and F.bang("SX Phieu Luong")["PL-NO"]["docstatus"] == 0 and F.bang("SX Phieu Luong")["PL-1"]["docstatus"] == 1
     and ("lui", XL.SP) in SP, str((r, SP)))

print("XULY-OK" if not hong else f"XULY: {hong} HỎNG")
sys.exit(1 if hong else 0)
