"""SalaryDay (+ bảng con) và danh mục lỗi phạt SalaryLoiPhat thuộc app ns (01/12/2026) — DocType chép NGUYÊN từ site,
controller tính lương, patch chuyển đổi, chặn migrate khi site lệch.

Đổi chủ một DocType đang chứa 377 phiếu lương: sai một thuộc tính là sau `bench migrate` field biến khỏi phiếu, bảng con
đổi kiểu cột, /chamcong2 ghi vào field không còn, hoặc tiền không ai tính. Canh:
  · tệp DocType của ns = định nghĩa trên site (scripts/fixtures/salaryday-doctype-site.json — xuất từ site 01/12/2026)
    từng field, từng thuộc tính, đúng thứ tự, đúng quyền, đúng cách đặt tên — chỉ khác module (Projects → NS), bỏ custom,
    modified mới hơn site (migrate mới nạp);
  · mọi cột dữ liệu đang có trong DB đều còn field; không field nào đẻ cột mới; field các Web Page (/chamcong2, /chamcong,
    /luong) đang dùng đều còn;
  · controller tính lương lúc validate (đúng tinh_lai), gặp dữ liệu lạ thì không chặn lưu công (ghi Error Log);
  · hook P1 cũ nhường controller (không tính hai lần); "tiền chờ cập nhật" tắt khi DocType đã thuộc ns;
  · patch: chỉ tắt Client Script của SalaryDay khi DocType đã thuộc ns; chưa thì cảnh báo, không đụng gì;
  · công cụ dựng (scripts/nap_salaryday.py) tái tạo đúng các tệp đang ship;
  · trước migrate (ns/setup/kiem_truoc_migrate.py): site sửa DocType sau lần xuất (thêm field / vai trò) → dừng, chưa
    đổi gì — migrate sẽ thay định nghĩa trên site bằng tệp ns và làm mất phần đó.
Chạy: python3 scripts/test-salaryday-doctype.py
"""
import importlib.util
import io
import json
import os
import sys
import types
from contextlib import redirect_stdout
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

GOC = F.GOC
hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


def nap_tep(ten, duong):
    sp = importlib.util.spec_from_file_location(ten, duong)
    m = importlib.util.module_from_spec(sp)
    sys.modules[ten] = m
    sp.loader.exec_module(m)
    return m


SITE = json.load(open(os.path.join(GOC, "scripts", "fixtures", "salaryday-doctype-site.json"), encoding="utf-8"))
NAP = nap_tep("nap_salaryday", os.path.join(GOC, "scripts", "nap_salaryday.py"))
SHIP = {d["name"]: json.load(open(os.path.join(GOC, "ns", "ns", "doctype", NAP.scrub(d["name"]),
                                               f"{NAP.scrub(d['name'])}.json"), encoding="utf-8"))
        for d in SITE["doctype"]}
MAC_DINH = set(NAP.O_MAC_DINH + NAP.O_DONG_CON)
BO_CUC = {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Fold", "Table", "Table MultiSelect"}
CHUAN = {"name", "creation", "modified", "modified_by", "owner", "docstatus", "idx", "parent", "parentfield",
         "parenttype", "_user_tags", "_comments", "_assign", "_liked_by", "_seen"}


def chuan_hoa(r):
    """Dòng con theo cách Frappe xuất: bỏ ô mặc định + ô rỗng / 0."""
    return {k: v for k, v in r.items() if k not in MAC_DINH and (isinstance(v, list) or v)}


print("-- tệp DocType của ns = định nghĩa trên site --")
kiem("đủ 4 DocType: SalaryDay + bảng con SalaryDayDetail (chấm công) + SalaryPhat (lỗi phạt) + danh mục SalaryLoiPhat",
     list(SHIP) == ["SalaryDay", "SalaryDayDetail", "SalaryPhat", "SalaryLoiPhat"], str(list(SHIP)))
for d in SITE["doctype"]:
    s = SHIP[d["name"]]
    kiem(f"{d['name']}: từng field, từng thuộc tính, đúng thứ tự ({len(d['fields'])} field)",
         [chuan_hoa(f) for f in d["fields"]] == s["fields"] and s["field_order"] == [f["fieldname"] for f in d["fields"]],
         str([f["fieldname"] for f in d["fields"] if chuan_hoa(f) not in s["fields"]]))
    kiem(f"{d['name']}: quyền giữ nguyên", [chuan_hoa(p) for p in d.get("permissions") or []] == s["permissions"])
    khac = {k for k in set(d) | set(s) if not k.startswith("_") and k not in NAP.BANG_CON + ("field_order",)
            and (d.get(k) or None) != (s.get(k) or None)}
    kiem(f"{d['name']}: chỉ khác module / custom / modified / migration_hash (cách đặt tên, nộp duyệt… giữ nguyên)",
         khac <= {"module", "custom", "modified", "migration_hash"} and s["module"] == "NS" and "custom" not in s
         and s["modified"] > d["modified"], str(khac))
sd = SHIP["SalaryDay"]
kiem("SalaryDay: vẫn nộp duyệt được, đặt tên theo naming series PLC (mã PLC00001… giữ nguyên)",
     sd.get("is_submittable") == 1 and sd.get("autoname") == "naming_series:"
     and next(f for f in sd["fields"] if f["fieldname"] == "naming_series")["options"] == "PLC")
kiem("bảng con vẫn là bảng con, trỏ đúng tên", SHIP["SalaryDayDetail"].get("istable") == 1
     and SHIP["SalaryPhat"].get("istable") == 1
     and {f["fieldname"]: f.get("options") for f in sd["fields"] if f["fieldtype"] == "Table"}
     == {"chamcong": "SalaryDayDetail", "bangghiloiphat": "SalaryPhat"})
kiem("lương cơ bản / bảo hiểm / hỗ trợ / chuyển khoản vẫn lấy từ hồ sơ (fetch_from giữ nguyên)",
     {f["fieldname"]: f.get("fetch_from") for f in sd["fields"] if f.get("fetch_from")} == {
         "employee_name": "employee.employee_name", "department": "employee.department",
         "luongcoban": "employee.custom_lương_cơ_bản", "luongck": "employee.custom_lương_tài_khoản",
         "taikhoan": "employee.bank_ac_no", "nganhang": "employee.bank_name", "chutaikhoan": "employee.custom_bankowner",
         "hotro": "employee.custom_hỗ_trợ", "baohiem": "employee.custom_bảo_hiểm"})

print("\n-- cột DB, trang đang dùng SalaryDay --")
for d in SITE["doctype"]:
    s = SHIP[d["name"]]
    cot = set(SITE["cot_db"][d["name"]]) - CHUAN
    du_lieu = {f["fieldname"] for f in s["fields"] if f["fieldtype"] not in BO_CUC}
    kiem(f"{d['name']}: mọi cột dữ liệu trong DB còn field (không cột nào thành mồ côi), không field nào đẻ cột mới",
         cot == du_lieu, f"DB thừa {sorted(cot - du_lieu)} · field mới {sorted(du_lieu - cot)}")
tat_ca = {f["fieldname"] for s in SHIP.values() for f in s["fields"]}
for w in SITE["web_page_dung"]:
    kiem(f"trang /{w['route']} ({w['name']}): mọi field SalaryDay trang dùng đều còn ({len(w['field_dung'])})",
         set(w["field_dung"]) <= tat_ca, str(sorted(set(w["field_dung"]) - tat_ca)))
kiem("SalaryPhat.loiphat vẫn trỏ danh mục SalaryLoiPhat — nay cũng thuộc ns: không còn DocType tạo tay nào ngoài ns được "
     "trỏ tới (DocType khác được trỏ tới đều của app: Employee, Company…)",
     SITE["link_ngoai"] == [] and next(f for f in SHIP["SalaryPhat"]["fields"]
                                       if f["fieldname"] == "loiphat")["options"] == "SalaryLoiPhat"
     and all(not x["custom"] for x in SITE["lien_ket"] if x["name"] not in SHIP), str(SITE["link_ngoai"]))
sl = SHIP["SalaryLoiPhat"]
kiem("SalaryLoiPhat: danh mục thường (không bảng con, không nộp duyệt), cách đặt tên giữ như site (không autoname → mã "
     "ngẫu nhiên như cũ), cho đổi tên; Lỗi phạt bắt buộc + hiện trong danh sách; Phạt tiền, Vô hiệu hóa, Ghi chú",
     not sl.get("istable") and not sl.get("is_submittable") and "autoname" not in sl and sl.get("allow_rename") == 1
     and [(f["fieldname"], f["fieldtype"], f.get("reqd"), f.get("in_list_view")) for f in sl["fields"]]
     == [("loiphat", "Data", 1, 1), ("phattien", "Currency", None, None), ("vohieuhoa", "Check", None, None),
         ("ghichu", "Data", None, None)], str([f["fieldname"] for f in sl["fields"]]))

print("\n-- công cụ dựng tái tạo đúng tệp đang ship --")
kiem("scripts/nap_salaryday.py dựng lại từ bản gốc ra ĐÚNG từng tệp JSON",
     all(NAP.doctype_ns(d) == SHIP[d["name"]] for d in SITE["doctype"]))
for d in SITE["doctype"]:
    p = os.path.join(GOC, "ns", "ns", "doctype", NAP.scrub(d["name"]), f"{NAP.scrub(d['name'])}.py")
    kiem(f"controller {NAP.scrub(d['name'])}.py có class {NAP.ten_lop(d['name'])} (Frappe tìm đúng tên này)",
         f"class {NAP.ten_lop(d['name'])}(Document)" in open(p, encoding="utf-8").read()
         and os.path.exists(os.path.join(os.path.dirname(p), "__init__.py")))
kiem("mẫu controller trong công cụ dựng = từng tệp controller đang ship (dựng lại không sinh bản khác)",
     all(NAP.controller(d["name"], d.get("istable")) == open(os.path.join(GOC, "ns", "ns", "doctype", NAP.scrub(d["name"]),
                                                                          f"{NAP.scrub(d['name'])}.py"),
                                                             encoding="utf-8").read() for d in SITE["doctype"]))
ct_lp = open(os.path.join(GOC, "ns", "ns", "doctype", "salaryloiphat", "salaryloiphat.py"), encoding="utf-8").read()
kiem("controller danh mục lỗi phạt KHÔNG tính lương (không validate, không gọi tinh_lai)",
     "tinh_lai" not in ct_lp and "def validate" not in ct_lp)
cn, bo, thieu = NAP.chon(SITE["doctype"] + [{"name": "SalaryKhac", "fields": []}])
kiem("công cụ dựng chỉ nhận SalaryDay + SalaryLoiPhat (cùng bảng con); DocType khác trong tệp xuất → bỏ qua",
     [d["name"] for d in cn] == list(SHIP) and bo == ["SalaryKhac"] and not thieu, f"{[d['name'] for d in cn]} {bo}")
kiem("… tệp xuất cũ (chưa có SalaryLoiPhat) → báo thiếu, không tự bỏ DocType đang ship",
     NAP.chon(SITE["doctype"][:3])[2] == ["SalaryLoiPhat"])

print("\n-- controller tính lương lúc validate --")
fr = F.cai()
LOG, MSG = [], []
fr.log_error = lambda *a, **k: LOG.append(a)
fr.msgprint = lambda *a, **k: MSG.append(a)
fr.clear_cache = lambda **k: None
mm, md = types.ModuleType("frappe.model"), types.ModuleType("frappe.model.document")
md.Document = F.Document
mm.__path__ = []
sys.modules["frappe.model"], sys.modules["frappe.model.document"] = mm, md
SD = F.nap("ns.salaryday")
M = F.nap_ns()
CN = M["cong_nhan"]
for g in ("ns.ns", "ns.ns.doctype", "ns.ns.doctype.salaryday", "ns.patches"):
    m = types.ModuleType(g)
    m.__path__ = []
    sys.modules[g] = m
CT = nap_tep(SD.CONTROLLER, os.path.join(GOC, "ns", "ns", "doctype", "salaryday", "salaryday.py"))
PA = nap_tep("ns.patches.salaryday_thanh_cua_ns", os.path.join(GOC, "ns", "patches", "salaryday_thanh_cua_ns.py"))


def phieu(cls=F.Document, **kw):
    d = dict(name="PLC00500", employee="HR-EMP-1", department="Văn phòng - HGC", ngay="2026-11-20", luongcoban=6_500_000,
             ngaysanxuat=26, baohiem=525_000, hotro=0, thuongkhac=0, ancatoi=0, tinhthuongthamnien=0,
             chamcong=[dict(ngaycc=date(2026, 11, d), congngay=1, themgio=0) for d in (2, 3, 4)], bangghiloiphat=[])
    d.update(kw)
    return cls("SalaryDay", d)


p = phieu(CT.SalaryDay)
p.validate()
mau = phieu()
SD.tinh_lai(mau)
kiem("validate của SalaryDay tính đủ như công thức (tháng / năm, công, tiền, khấu trừ, thực nhận)",
     all(p.get(k) == mau.get(k) for k in ("month", "year", "congngay", "luongngaycong", "anca", "tongtien",
                                          "tongkhautru", "luongthucnhan"))
     and (p.get("month"), p.get("luongngaycong"), p.get("luongthucnhan")) == (11, 750_000, 750_000 + 60_000 - 525_000),
     str({k: p.get(k) for k in ("month", "luongngaycong", "luongthucnhan")}))
x = phieu(CT.SalaryDay, chamcong=[dict(ngaycc="ngày-hỏng", congngay=1, themgio=0)], luongthucnhan=111)
try:
    x.validate()
    chan = None
except Exception as e:      # noqa: BLE001
    chan = e
kiem("dữ liệu lạ (ngày chấm công hỏng) → KHÔNG chặn lưu công, ghi Error Log + báo trên form, tiền giữ số cũ",
     chan is None and LOG and MSG and x.get("luongthucnhan") == 111, str(chan))

print("\n-- chuyển tiếp: hook P1 cũ, 'tiền chờ cập nhật', tính lại phiếu nháp --")
F.CONF["ns_tinh_lai_salaryday"] = 1
th = phieu(luongthucnhan=1)
SD.validate_hook(th)
kiem("P1 cũ còn bật + DocType chưa thuộc ns (chưa migrate) → hook vẫn tính", th.get("luongthucnhan") != 1)
ct = phieu(CT.SalaryDay, luongthucnhan=1)
SD.validate_hook(ct)
kiem("đã là controller của ns → hook BỎ QUA (controller đã tính, không tính hai lần)", ct.get("luongthucnhan") == 1)
F.CONF.clear()
kiem("chưa migrate, P1 tắt → máy chủ chưa tính: phiếu nháp công nhật còn ghi 'tiền chờ cập nhật'",
     not SD.may_chu_tinh() and CN.tien_cho_cap_nhat("nhat", 0) is True)
F.them("DocType", "SalaryDay", module="NS", custom=0)
kiem("DocType đã thuộc ns (sau migrate) → máy chủ tính → hết 'tiền chờ cập nhật', không cần P1",
     SD.la_cua_ns() and SD.may_chu_tinh() and CN.tien_cho_cap_nhat("nhat", 0) is False)
F.them("SalaryDay", "PLC-N1", **{k: v for k, v in phieu().as_dict().items() if k != "name"}, docstatus=0, month=11,
       year=2026)
r = SD.tinh_lai_nhap(11, 2026, luu=1, in_bang=False)
kiem("tinh_lai_nhap lưu được khi DocType thuộc ns (không cần bật P1)", r["da_luu"] and not r.get("loi_chung"), str(r)[:200])

print("\n-- patch chuyển đổi --")
F.bang("Client Script").update({"SalaryDay": {"name": "SalaryDay", "dt": "SalaryDay", "enabled": 1},
                                 "Employee-form": {"name": "Employee-form", "dt": "Employee", "enabled": 1},
                                 "LoiPhat-form": {"name": "LoiPhat-form", "dt": "SalaryLoiPhat", "enabled": 1}})
F.bang("DocType")["SalaryDay"]["module"] = "Projects"
out = io.StringIO()
with redirect_stdout(out):
    PA.execute()
kiem("DocType CHƯA thuộc ns (sync lỗi) → cảnh báo, không tắt Client Script nào",
     "chưa thuộc app ns" in out.getvalue() and F.bang("Client Script")["SalaryDay"]["enabled"] == 1)
F.bang("DocType")["SalaryDay"]["module"] = "NS"
out = io.StringIO()
with redirect_stdout(out):
    PA.execute()
kiem("đã thuộc ns → tắt Client Script SalaryDay (không xoá), không đụng Client Script khác — kể cả của danh mục lỗi "
     "phạt (không tính lương); in lệnh tính lại phiếu nháp",
     F.bang("Client Script")["SalaryDay"]["enabled"] == 0 and F.bang("Client Script")["Employee-form"]["enabled"] == 1
     and F.bang("Client Script")["LoiPhat-form"]["enabled"] == 1
     and "Đã tắt Client Script: SalaryDay" in out.getvalue() and "tinh_lai_nhap" in out.getvalue(), out.getvalue())
out = io.StringIO()
with redirect_stdout(out):
    PA.execute()
kiem("chạy lại vô hại", "(không có)" in out.getvalue())
pt = open(os.path.join(GOC, "ns", "patches.txt"), encoding="utf-8").read()
kiem("patch đăng ký ở [post_model_sync] (chạy SAU khi migrate nạp DocType)",
     pt.split("[post_model_sync]")[1].split().count("ns.patches.salaryday_thanh_cua_ns") == 1)

print("\n-- trước migrate: dừng khi site sửa DocType sau lần xuất (migrate sẽ làm mất phần đó) --")
fr.get_app_path = lambda app, *p: os.path.join(GOC, app, *p)
KT = F.nap("ns.setup.kiem_truoc_migrate")
hk = open(os.path.join(GOC, "ns", "hooks.py"), encoding="utf-8").read()
kiem("đăng ký before_migrate (chạy TRƯỚC khi Frappe nạp tệp DocType)",
     'before_migrate = ["ns.setup.kiem_truoc_migrate.run"]' in hk)
TN = KT.tep_ns()
kiem("đọc mọi DocType ns ship; SalaryDay + bảng con: đúng field / vai trò trong tệp",
     {"SalaryDay", "SalaryDayDetail", "SalaryPhat", "NS Ma Dang Nhap"} <= set(TN)
     and all(TN[n] == ({f["fieldname"] for f in SHIP[n]["fields"]}, {x["role"] for x in SHIP[n]["permissions"]})
             for n in SHIP), str(sorted(TN)))


def site_nhu_luc_xuat():
    """Site đúng như lúc xuất: các DocType tạo tay, DocField / DocPerm = bản gốc."""
    for b in ("DocType", "DocField", "DocPerm"):
        F.bang(b).clear()
    for d in SITE["doctype"]:
        F.them("DocType", d["name"], module="Projects", custom=1)
        for i, f in enumerate(d["fields"]):
            F.them("DocField", f"{d['name']}-{i}", parent=d["name"], parenttype="DocType", fieldname=f.get("fieldname"))
        for i, x in enumerate(d.get("permissions") or []):
            F.them("DocPerm", f"{d['name']}-p{i}", parent=d["name"], parenttype="DocType", role=x.get("role"))


def chay_kiem():
    out = io.StringIO()
    with redirect_stdout(out):
        try:
            KT.run()
            return None, out.getvalue()
        except Exception as e:      # noqa: BLE001
            return e, out.getvalue()


site_nhu_luc_xuat()
e, o = chay_kiem()
kiem("site đúng như lúc xuất → cho migrate, không in gì", e is None and not o, f"{e!r} {o}")
F.them("DocField", "SalaryDay-moi", parent="SalaryDay", parenttype="DocType", fieldname="ghichu_moi")
F.them("DocPerm", "SalaryPhat-moi", parent="SalaryPhat", parenttype="DocType", role="HR User")
F.them("DocField", "Khac-1", parent="NS Khac", parenttype="DocType", fieldname="x")       # DocType không ship — bỏ qua
e, o = chay_kiem()
kiem("site thêm field / vai trò SAU lần xuất → DỪNG migrate (lỗi), nói rõ DocType + field / vai trò, chỉ cách xuất lại",
     isinstance(e, F.ValidationError) and "SalaryDay: field ghichu_moi" in o and "SalaryPhat: vai trò HR User" in o
     and "Dừng migrate" in o and "xuat_salaryday.run" in o and "SalaryDayDetail" not in o and "NS Khac" not in o,
     f"{e!r} {o}")
F.CONF["ns_bo_kiem_doctype"] = 1
e, o = chay_kiem()
kiem("công tắc ns_bo_kiem_doctype = 1 → vẫn migrate, chỉ cảnh báo", e is None and "ghichu_moi" in o
     and "Vẫn migrate" in o, f"{e!r} {o}")
F.CONF.clear()
for n in SHIP:
    F.bang("DocType")[n]["custom"] = 0
e, o = chay_kiem()
kiem("DocType đã thuộc app (custom = 0 — sau migrate) → không kiểm nữa", e is None and not o, f"{e!r} {o}")
F.bang("DocType").clear()
e, o = chay_kiem()
kiem("site chưa có các DocType này → không kiểm", e is None and not o, f"{e!r} {o}")

print("SALARYDAY-DOCTYPE-OK" if not hong else f"SALARYDAY-DOCTYPE: {hong} HỎNG")
sys.exit(1 if hong else 0)
