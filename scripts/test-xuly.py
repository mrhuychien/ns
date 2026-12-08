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
  · huỷ duyệt để sửa (08/12/2026): CHỈ quản trị viên, bắt buộc lý do; chỉ phiếu ĐÃ DUYỆT; phiếu cũ thành Đã huỷ (còn
    nguyên làm vết) + bản NHÁP mới mang amended_from, tên <cũ>-1 (sửa lần nữa → -2); lý do ghi bình luận (thoát HTML);
    công nhật "Đã chi trả" không huỷ được; dựng bản nháp lỗi → lùi cả việc huỷ; số tự đổi khi dựng lại → báo;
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

print("\n-- huỷ duyệt để sửa (08/12/2026) --")
du_lieu()
F.NOP.clear()
b, k = F.bang("SalaryDay"), F.bang("SX Phieu Luong")
F.them("SalaryDay", "PLC-8", employee="E9", month=11, year=2026, docstatus=1, status="Đã chi trả", ngaysanxuat=26,
       luongthucnhan=4_000_000)
khoan = dict(thang=11, nam=2026, docstatus=1, trang_thai="Đã duyệt", ngay_san_xuat=25)
F.them("SX Phieu Luong", "PL-D1", employee="K3", luong_thuc_nhan=7_000_000, ghi_chu="tháng 11", **khoan,
       chi_tiet=[{"name": "ct1", "ngay": "2026-11-03", "san_pham": "BANH-01", "cach_lam": "Tay", "so_luong": 100,
                  "don_gia": 500, "thanh_tien": 50_000}])
F.them("SX Phieu Luong", "PL-D2", employee="K4", luong_thuc_nhan=8_000_000, **khoan)
F.them("SX Phieu Luong", "PL-D3", employee="K5", luong_thuc_nhan=9_000_000, **khoan)
LD = "Đổi hình thức làm bánh nướng: tay → máy"
truoc = (dict(b["PLC-3"]), dict(k["PL-D1"]))
for u in ("Guest", "cn@x", "hr@x"):
    F.dang_nhap(u)
    kiem(f"{u}: KHÔNG huỷ duyệt được (chỉ quản trị viên)", isinstance(loi(lambda: XL.huy_duyet("khoan", ["PL-D1"], LD)), F.PermissionError)
         and isinstance(loi(lambda: XL.huy_duyet("nhat", ["PLC-3"], LD)), F.PermissionError))
F.dang_nhap("ql@x")
kiem("thiếu lý do / lý do 4 ký tự / toàn dấu cách / dài quá 300 → chặn, nói rõ cần lý do",
     all("lý do" in str(loi(lambda x=x: XL.huy_duyet("khoan", ["PL-D1"], x)) or "").lower() for x in (None, "", "sửa ", "   \n  ", "x" * 301)))
kiem("… các lần bị chặn ở trên không đụng phiếu nào, không sinh bản nháp, không ghi bình luận",
     (dict(b["PLC-3"]), dict(k["PL-D1"])) == truoc and "PL-D1-1" not in k and not F.bang("Comment"))
kiem("loại lương lạ / không chọn phiếu → chặn", loi(lambda: XL.huy_duyet("thang", ["PL-D1"], LD)) is not None
     and "Chưa chọn" in str(loi(lambda: XL.huy_duyet("khoan", [], LD))))

SP.clear()
r = XL.huy_duyet("nhat", ["PLC-3", "PLC-1", "PLC-HUY", "PLC-8", "PLC-KHONG"], "  Chấm nhầm   công\n ngày 12 ")
kiem("công nhật: phiếu ĐÃ DUYỆT → huỷ + bản nháp mới tên <cũ>-1; trả tên mới, tên cũ, thực nhận cũ / mới",
     r["da"] == [{"name": "PLC-3-1", "employee": "E3", "thuc_nhan": 5_000_000, "cu": "PLC-3", "thuc_nhan_cu": 5_000_000}]
     and r["doi_so"] == [], str(r["da"]))
kiem("… phiếu cũ thành ĐÃ HUỶ (docstatus 2) và còn nguyên số làm vết; bản mới là NHÁP, mang amended_from, chép đủ ô",
     b["PLC-3"]["docstatus"] == 2 and b["PLC-3"]["luongthucnhan"] == 5_000_000
     and (b["PLC-3-1"]["docstatus"], b["PLC-3-1"]["amended_from"], b["PLC-3-1"]["employee"], b["PLC-3-1"]["month"],
          b["PLC-3-1"]["year"], b["PLC-3-1"]["ngaysanxuat"]) == (0, "PLC-3", "E3", 11, 2026, 26), str(b.get("PLC-3-1")))
kiem("… ô Trạng thái của bản nháp công nhật về 'Dự thảo' (không mang 'Đã duyệt' sang phiếu nháp)", b["PLC-3-1"]["status"] == "Dự thảo")
kiem("… phiếu nháp / đã huỷ: bỏ qua, nói rõ; phiếu không có: báo lỗi",
     r["bo_qua"] == [{"name": "PLC-1", "ly_do": "Đang là nháp — sửa được luôn"}, {"name": "PLC-HUY", "ly_do": "Đã huỷ"}]
     and any(x["name"] == "PLC-KHONG" for x in r["loi"]) and b["PLC-1"]["docstatus"] == 0 and b["PLC-HUY"]["docstatus"] == 2)
kiem("… phiếu công nhật ghi 'Đã chi trả' KHÔNG huỷ duyệt được — vẫn đã duyệt, không sinh bản nháp",
     any(x["name"] == "PLC-8" and "Đã chi trả" in x["loi"] for x in r["loi"]) and b["PLC-8"]["docstatus"] == 1 and "PLC-8-1" not in b)
kiem("… mỗi phiếu thật sự xử lý một savepoint (phiếu bị chặn trước đó không mở savepoint)", SP == [("sp", XL.SP)], str(SP))
cm = sorted((c["reference_name"], c["content"], c["comment_by"]) for c in F.bang("Comment").values())
kiem("lý do (gọn dấu cách) ghi thành bình luận trên CẢ phiếu cũ lẫn bản nháp, kèm tên phiếu kia và người làm",
     r["ly_do"] == "Chấm nhầm công ngày 12" and len(cm) == 2
     and cm[0] == ("PLC-3", "Huỷ duyệt để sửa → bản nháp PLC-3-1. Lý do: Chấm nhầm công ngày 12", "ql@x")
     and cm[1] == ("PLC-3-1", "Bản sửa của phiếu PLC-3 (đã huỷ duyệt). Lý do: Chấm nhầm công ngày 12", "ql@x"), str(cm))
kiem("huỷ duyệt lần nữa chính phiếu vừa huỷ → bỏ qua 'Đã huỷ', không sinh bản nháp thứ hai",
     XL.huy_duyet("nhat", ["PLC-3"], LD)["bo_qua"] == [{"name": "PLC-3", "ly_do": "Đã huỷ"}] and len(b) == len(set(b))
     and "PLC-3-2" not in b and sum(1 for x in b.values() if x.get("amended_from") == "PLC-3") == 1)

F.bang("Comment").clear()
r = XL.huy_duyet("khoan", ["PL-D1", "PL-D2"], "<b>Đổi giá</b> bánh nướng")
kiem("công khoán HÀNG LOẠT: hai phiếu đã duyệt → hai bản nháp PL-D1-1, PL-D2-1; phiếu cũ đã huỷ",
     [(x["name"], x["cu"]) for x in r["da"]] == [("PL-D1-1", "PL-D1"), ("PL-D2-1", "PL-D2")] and not r["loi"] and not r["bo_qua"]
     and k["PL-D1"]["docstatus"] == 2 and k["PL-D2"]["docstatus"] == 2 and k["PL-D1-1"]["docstatus"] == 0
     and k["PL-D2-1"]["amended_from"] == "PL-D2", str(r))
ct = k["PL-D1-1"]["chi_tiet"][0]
kiem("… bản nháp khoán chép đủ dòng chi tiết (ngày, mã hàng, cách làm, số lượng, giá) — dòng là dòng MỚI (không trùng tên dòng cũ)",
     (ct["san_pham"], ct["cach_lam"], ct["so_luong"], ct["don_gia"], ct["ngay"]) == ("BANH-01", "Tay", 100, 500, "2026-11-03")
     and not ct.get("name") and k["PL-D1"]["chi_tiet"][0]["name"] == "ct1" and k["PL-D1-1"]["ghi_chu"] == "tháng 11")
kiem("… app ns không tự ghi ô Trạng thái của phiếu khoán (việc của controller sx)", "status" not in k["PL-D1-1"])
kiem("lý do có thẻ HTML → bình luận được THOÁT, không chèn thẻ vào trang phiếu",
     all("&lt;b&gt;Đổi giá&lt;/b&gt; bánh nướng" in c["content"] and "<b>" not in c["content"] for c in F.bang("Comment").values())
     and len(F.bang("Comment")) == 4)
k["PL-D1-1"]["ngay_san_xuat"] = 25
r = XL.duyet("khoan", ["PL-D1-1"])
kiem("sửa xong DUYỆT LẠI bản nháp như phiếu thường (phiếu cũ đã huỷ không bị coi là trùng)",
     [x["name"] for x in r["da"]] == ["PL-D1-1"] and k["PL-D1-1"]["docstatus"] == 1, str(r))
r = XL.huy_duyet("khoan", ["PL-D1-1"], LD)
kiem("huỷ duyệt LẦN HAI bản đã sửa → PL-D1-2 (tăng số cuối, không thành PL-D1-1-1), nối đúng chuỗi amended_from",
     [(x["name"], x["cu"]) for x in r["da"]] == [("PL-D1-2", "PL-D1-1")] and k["PL-D1-2"]["amended_from"] == "PL-D1-1"
     and k["PL-D1-1"]["docstatus"] == 2 and "PL-D1-1-1" not in k, str(r))


def tinh_lai(doc):              # giả validate của sx: dựng lại bản nháp thì tính lại theo cấu hình hiện tại
    if doc.employee == "K4":
        raise F.ValidationError("Ngày 2026-11-31 không thuộc tháng 11/2026.")
    doc.luong_thuc_nhan = 8_800_000


k["PL-D2-1"].update(docstatus=1)
F.CHEN["SX Phieu Luong"] = tinh_lai
SP.clear()
r = XL.huy_duyet("khoan", ["PL-D2-1", "PL-D3"], LD)
kiem("dựng bản nháp LỖI (controller chặn) → lỗi đúng phiếu đó + LÙI savepoint (việc huỷ cũng lùi, không mất phiếu); phiếu khác vẫn xong",
     r["loi"] == [{"name": "PL-D2-1", "employee": "K4", "loi": "Ngày 2026-11-31 không thuộc tháng 11/2026."}]
     and [x["name"] for x in r["da"]] == ["PL-D3-1"] and SP == [("sp", XL.SP), ("lui", XL.SP), ("sp", XL.SP)]
     and "PL-D2-2" not in k, str((r, SP)))
kiem("bản nháp dựng lại ra số KHÁC số đã duyệt → trả cả hai số và liệt kê riêng để quản trị thấy",
     r["da"][0]["thuc_nhan_cu"] == 9_000_000 and r["da"][0]["thuc_nhan"] == 8_800_000 and r["doi_so"] == r["da"], str(r["da"]))
F.CHEN.clear()


def chan_huy(doc):              # giả Frappe chặn huỷ vì còn chứng từ đang trỏ tới (LinkExistsError)
    raise F.ValidationError("Cannot cancel: linked with Journal Entry JV-1")


F.them("SX Phieu Luong", "PL-D4", employee="K6", luong_thuc_nhan=1_000_000, **khoan)
F.HUY["SX Phieu Luong"] = chan_huy
r = XL.huy_duyet("khoan", ["PL-D4"], LD)
kiem("Frappe chặn huỷ (còn chứng từ trỏ tới) → báo lỗi đúng phiếu, phiếu vẫn ĐÃ DUYỆT, không sinh bản nháp",
     r["da"] == [] and "linked with" in r["loi"][0]["loi"] and k["PL-D4"]["docstatus"] == 1 and "PL-D4-1" not in k, str(r))
F.HUY.clear()
F.bang("DocType")["SalaryDay"]["module"] = "Projects"
e = loi(lambda: XL.huy_duyet("nhat", ["PLC-8"], LD))
kiem("công nhật khi máy chủ CHƯA tính (chưa migrate) → không huỷ duyệt từ app", e is not None and "chưa tính ở máy chủ" in str(e))
F.bang("DocType")["SalaryDay"]["module"] = "NS"
src = open(os.path.join(F.GOC, "ns", "public", "ns", "lib", "api.js"), encoding="utf-8").read()
kiem("client gọi đúng method có thật: xu_ly_luong.huy_duyet", "ns.api.xu_ly_luong.huy_duyet" in src and callable(XL.huy_duyet))

print("\n-- tính lại giá phiếu khoán nháp theo bảng đơn giá (08/12/2026) — ns kiểm quyền rồi gọi app sx --")
import types  # noqa: E402

du_lieu()
F.them("SX Phieu Luong", "PL-G1", employee="K1", thang=11, nam=2026, docstatus=0, luong_thuc_nhan=1_000_000)
GOI_SX = []
KQ_SX = {"ghi": False, "so_xet": 1, "phieu": [{"name": "PL-G1", "chenh": 34000.0}], "tong_chenh": 34000}


def _sx_co(co_ham=True):
    for g in ("sx", "sx.api"):
        m = types.ModuleType(g)
        m.__path__ = []
        sys.modules[g] = m
    m = types.ModuleType("sx.api.tinhlaigia")
    if co_ham:
        m.tinh_lai = lambda names, ghi=False, chenh=None: (GOI_SX.append((names, ghi, chenh)), dict(KQ_SX, ghi=ghi))[1]
    sys.modules["sx.api.tinhlaigia"] = m


def _sx_khong():
    for g in ("sx.api.tinhlaigia", "sx.api", "sx"):
        sys.modules.pop(g, None)


_sx_co()
for u in ("Guest", "cn@x", "hr@x"):
    F.dang_nhap(u)
    kiem(f"{u}: KHÔNG tính lại giá được — kể cả chỉ xem trước (chỉ quản trị viên)",
         isinstance(loi(lambda: XL.tinh_lai_gia(["PL-G1"])), F.PermissionError)
         and isinstance(loi(lambda: XL.tinh_lai_gia(["PL-G1"], 1, 34000)), F.PermissionError) and GOI_SX == [])
F.dang_nhap("ql@x")
r = XL.tinh_lai_gia('["PL-G1", " PL-G1 ", "PL-G2", ""]')
kiem("quản trị viên xem trước: gọi sx với danh sách tên đã gọn (bỏ trùng / rỗng), ghi=False, không kèm số",
     GOI_SX == [(["PL-G1", "PL-G2"], False, None)] and r == dict(KQ_SX, ghi=False), str(GOI_SX))
GOI_SX.clear()
XL.tinh_lai_gia(["PL-G1"], "0")
XL.tinh_lai_gia(["PL-G1"], "1", "34000")
kiem('ghi="0" (chuỗi từ HTTP) vẫn là XEM TRƯỚC; ghi="1" mới ghi và chuyển nguyên số đã xem sang sx',
     GOI_SX == [(["PL-G1"], False, None), (["PL-G1"], True, "34000")], str(GOI_SX))
GOI_SX.clear()
e = loi(lambda: XL.tinh_lai_gia([]))
kiem("không chọn phiếu nào → báo, không gọi sx", e is not None and "Chưa chọn phiếu" in str(e) and GOI_SX == [])
e = loi(lambda: XL.tinh_lai_gia([f"PL-{i}" for i in range(501)], 1, 0))
kiem("quá 500 phiếu một lượt → báo, không gọi sx", e is not None and "tối đa 500" in str(e) and GOI_SX == [])
_sx_co(co_ham=False)
e = loi(lambda: XL.tinh_lai_gia(["PL-G1"]))
kiem("app sx bản cũ (chưa có tinh_lai) → báo rõ cần cập nhật sx (D251), không tự tính bằng luật riêng",
     e is not None and "D251" in str(e) and "cập nhật app sx" in str(e))
_sx_khong()
e = loi(lambda: XL.tinh_lai_gia(["PL-G1"]))
kiem("site không có app sx trong tiến trình → cùng lời báo, không nổ ImportError ra ngoài",
     e is not None and "D251" in str(e) and not isinstance(e, ImportError))
_sx_co()
bang_khoan = F.DB.pop("SX Phieu Luong")
e = loi(lambda: XL.tinh_lai_gia(["PL-G1"]))
F.DB["SX Phieu Luong"] = bang_khoan
kiem("site chưa có bảng SX Phieu Luong → báo, không gọi sx", e is not None and "chưa có bảng" in str(e) and GOI_SX == [])
_sx_khong()
src = open(os.path.join(F.GOC, "ns", "public", "ns", "lib", "api.js"), encoding="utf-8").read()
kiem("client gọi đúng method có thật: xu_ly_luong.tinh_lai_gia", "ns.api.xu_ly_luong.tinh_lai_gia" in src and callable(XL.tinh_lai_gia))
src_py = open(os.path.join(F.GOC, "ns", "api", "xu_ly_luong.py"), encoding="utf-8").read()
seg = src_py[src_py.index("def tinh_lai_gia"):]
kiem("tinh_lai_gia: kiểm quyền quản trị TRƯỚC mọi việc khác (kể cả nạp app sx)",
     seg.index("guard_quan_ly()") < seg.index("_dt(") < seg.index("from sx.api.tinhlaigia"))

print("XULY-OK" if not hong else f"XULY: {hong} HỎNG")
sys.exit(1 if hong else 0)
