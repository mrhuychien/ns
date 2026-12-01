"""Lệnh xuất cấu trúc SalaryDay (ns/setup/xuat_salaryday.py) — bước 1 của việc đưa phiếu lương công nhật vào app ns.

Tệp xuất ra được gửi đi khỏi máy chủ, và là nguồn để dựng DocType trong ns. Canh:
  · đủ: SalaryDay + MỌI bảng con (cả bảng con lồng nhau), cột DB, mẫu in, Client Script…;
  · CHỈ ĐỌC: không ghi gì vào DB (mọi hàm ghi của frappe giả đều nổ nếu bị gọi);
  · KHÔNG lộ: không có dữ liệu lương (chỉ số đếm), không có mã Web Page (/chamcong2 có thể chứa mật khẩu máy chấm công)
    — chỉ tên trang + field SalaryDay trang đó dùng;
  · DocType tuỳ chọn không có trên site (Notification…) → ghi chú, không vỡ; site không có SalaryDay → không tạo tệp.
Chạy: python3 scripts/test-xuat.py
"""
import importlib.util
import json
import os
import sys
import tempfile
import types

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + ct) if ct and not dk else ''}")


class D(dict):
    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return self.get(k)


class Ghi(Exception):
    pass


def cam_ghi(*a, **k):
    raise Ghi("lệnh xuất KHÔNG được ghi gì vào DB")


# ── "site" giả ──
F = lambda n, t="Data", o=None: D(fieldname=n, fieldtype=t, options=o)   # noqa: E731
META = {
    "SalaryDay": [F("employee", "Link", "Employee"), F("ngay", "Date"), F("month", "Int"), F("year", "Int"),
                  F("luongthucnhan", "Currency"), F("chamcong", "Table", "SalaryDay ChamCong"),
                  F("bangghiloiphat", "Table", "SalaryDay Phat")],
    "SalaryDay ChamCong": [F("ngaycc", "Date"), F("congngay", "Float"), F("themgio", "Float")],
    "SalaryDay Phat": [F("noidung"), F("soluong", "Float"), F("anh", "Table", "SalaryDay Phat Anh")],
    "SalaryDay Phat Anh": [F("tep", "Attach")],
}
CO = set(META) | {"Custom Field", "Property Setter", "Custom DocPerm", "Print Format", "Client Script", "Server Script",
                  "Workflow", "Report", "Web Page"}                     # KHÔNG có Notification (site cắt bớt)
PHIEU = [D(name=f"PLC-{i:04d}", docstatus=i % 3, month=(i % 12) or 0, year=2026 if i % 12 else 0,
           luongthucnhan=6_950_000 + i, creation=f"2026-0{1 + i % 9}-01") for i in range(1, 41)]
BAN_GHI = {
    "Print Format": [D(name="Phiếu lương công nhật", doc_type="SalaryDay", html="<p>{{ doc.luongthucnhan }}</p>")],
    "Client Script": [D(name="SalaryDay", dt="SalaryDay", script='frappe.ui.form.on("SalaryDay", "validate", …)')],
    "Server Script": [], "Workflow": [], "Report": [D(name="Lương công nhật", ref_doctype="SalaryDay")],
    "Custom Field": [D(name="SalaryDay-ghichu", dt="SalaryDay", fieldname="ghichu")],
    "Property Setter": [], "Custom DocPerm": [D(parent="SalaryDay", role="HR Manager", read=1)],
    "Web Page": [D(name="chamcong2", route="chamcong2", published=1,
                   main_section="<script>frappe.call('frappe.client.save', {doc: {doctype:'SalaryDay', chamcong:[{ngaycc:d,"
                                " congngay:1, themgio:2}]}}); var may='http://192.168.1.9'; var matkhau='Hik@12345';"
                                "</script>", javascript=""),
                 D(name="gioi-thieu", route="gioi-thieu", published=1, main_section="<p>Xưởng bánh</p>", javascript="")],
}


def khop(r, f):
    for k, v in (f or {}).items():
        if isinstance(v, tuple) and v[0] == "in":
            if r.get(k) not in v[1]:
                return False
        elif isinstance(v, tuple) and v[0] == ">":
            if not (r.get(k) or 0) > v[1]:
                return False
        elif r.get(k) != v:
            return False
    return True


def get_all(dt, filters=None, fields=None, pluck=None, order_by=None, limit_page_length=None, **k):
    rows = PHIEU if dt == "SalaryDay" else BAN_GHI.get(dt, [])
    rows = [r for r in rows if khop(r, filters)]
    if order_by:
        for phan in reversed(order_by.split(",")):
            f, *chieu = phan.split()
            rows = sorted(rows, key=lambda r: (r.get(f) is None, r.get(f)), reverse=bool(chieu and chieu[0] == "desc"))
    if limit_page_length:
        rows = rows[:limit_page_length]
    if pluck:
        return [r[pluck] for r in rows]
    if fields and fields != ["*"]:
        return [D({f: r.get(f) for f in fields}) for r in rows]
    return [D(r) for r in rows]


class Meta:
    def __init__(self, dt):
        self.fields = META.get(dt, [])

    def get_table_fields(self):
        return [f for f in self.fields if f.fieldtype == "Table"]

    def has_field(self, f):
        return any(x.fieldname == f for x in self.fields)


class Doc:
    def __init__(self, dt, name):
        self.dt, self.name = dt, name

    def as_dict(self):
        if self.dt == "DocType":
            return {"doctype": "DocType", "name": self.name, "custom": 1, "module": "Projects",
                    "fields": [dict(f) for f in META[self.name]], "permissions": [{"role": "HR User", "read": 1}]}
        return dict(next(r for r in BAN_GHI[self.dt] if r.name == self.name))

    save = insert = submit = delete = db_set = cam_ghi


fr = types.ModuleType("frappe")
fr.local = types.SimpleNamespace(site="site1.local")
fr.get_meta = Meta
fr.get_doc = Doc
fr.get_all = fr.get_list = get_all
fr.get_installed_apps = lambda: ["frappe", "ns"]
fr.get_module = lambda a: types.SimpleNamespace(__version__="16.16.0" if a == "frappe" else "0.1.0")
fr.as_json = lambda o, indent=1, ensure_ascii=True: json.dumps(o, indent=indent, ensure_ascii=ensure_ascii, default=str)
fr.db = types.SimpleNamespace(
    exists=lambda dt, n=None: (n in CO) if dt == "DocType" else False,
    get_table_columns=lambda dt: ["name", "route", "published", "main_section", "javascript", "css"] if dt == "Web Page"
    else ["name", "docstatus"] + [f.fieldname for f in META.get(dt, []) if f.fieldtype != "Table"]
    + (["cot_mo_coi"] if dt == "SalaryDay" else []),
    count=lambda dt, f=None: len([r for r in PHIEU if khop(r, f)]),
    set_value=cam_ghi, sql=cam_ghi, delete=cam_ghi, commit=cam_ghi, set_single_value=cam_ghi)
fu = types.ModuleType("frappe.utils")
fu.cint = lambda v: int(float(v or 0))
fu.now_datetime = lambda: "2026-12-01 09:00:00"
TMP = tempfile.mkdtemp()
fu.get_bench_path = lambda: TMP
fr.utils = fu
sys.modules["frappe"], sys.modules["frappe.utils"] = fr, fu

sp = importlib.util.spec_from_file_location("xuat", os.path.join(GOC, "ns", "setup", "xuat_salaryday.py"))
X = importlib.util.module_from_spec(sp)
sp.loader.exec_module(X)

print("-- xuất đủ, chỉ đọc --")
import io  # noqa: E402
from contextlib import redirect_stdout  # noqa: E402
out = io.StringIO()
with redirect_stdout(out):
    try:
        p = X.run()
        loi = None
    except Ghi as e:
        p, loi = None, str(e)
kiem("chạy không ghi gì vào DB (hàm ghi của frappe giả không bị gọi)", loi is None, loi or "")
kiem("tệp mặc định ở thư mục bench: salaryday_export.json", p == os.path.join(TMP, "salaryday_export.json")
     and os.path.exists(p), str(p))
J = json.load(open(p, encoding="utf-8"))
kiem("đủ DocType: SalaryDay + bảng con + bảng con LỒNG NHAU", [d["name"] for d in J["doctype"]]
     == ["SalaryDay", "SalaryDay ChamCong", "SalaryDay Phat", "SalaryDay Phat Anh"], str([d["name"] for d in J["doctype"]]))
kiem("… mỗi DocType nguyên định nghĩa (field, quyền, custom, module)", J["doctype"][0]["custom"] == 1
     and J["doctype"][0]["module"] == "Projects" and len(J["doctype"][0]["fields"]) == 7 and J["doctype"][0]["permissions"])
kiem("cột đang có trong bảng DB (thấy cả cột mồ côi không còn trong định nghĩa)", "cot_mo_coi" in J["cot_db"]["SalaryDay"]
     and J["cot_db"]["SalaryDay ChamCong"] == ["name", "docstatus", "ngaycc", "congngay", "themgio"])
kiem("mẫu in, Client Script, Report, Custom Field, Custom DocPerm gắn SalaryDay",
     [x["name"] for x in J["print_format"]] == ["Phiếu lương công nhật"] and J["client_script"][0]["dt"] == "SalaryDay"
     and J["report"][0]["name"] == "Lương công nhật" and J["custom_field"][0]["fieldname"] == "ghichu"
     and J["custom_docperm"][0]["role"] == "HR Manager")
kiem("DocType tuỳ chọn không có trên site (Notification) → ghi chú, không vỡ", J["notification"] == {"_khong_co": "Notification"})
kiem("Web Page dùng SalaryDay: chỉ tên + route + field dùng (ngaycc, congngay, themgio, chamcong); trang không liên quan "
     "thì không có", J["web_page_dung"] == [{"name": "chamcong2", "route": "chamcong2", "published": 1,
                                            "doctype_nhac": ["SalaryDay"], "field_dung": ["chamcong", "congngay", "ngaycc",
                                                                                         "themgio"],
                                            "do_dai_ma": J["web_page_dung"][0]["do_dai_ma"]}], str(J["web_page_dung"]))
raw = open(p, encoding="utf-8").read()
kiem("KHÔNG xuất mã Web Page (mật khẩu / địa chỉ máy chấm công không có trong tệp)",
     "Hik@12345" not in raw and "192.168.1.9" not in raw and "frappe.client.save" not in raw)
kiem("KHÔNG có dữ liệu lương: không số thực nhận nào của bất kỳ phiếu nào có trong tệp (chỉ số đếm)",
     all(str(r.luongthucnhan) not in raw for r in PHIEU))
t = J["thong_ke"]
kiem("thống kê: số phiếu theo trạng thái, khoảng tháng, phiếu tháng 0 (rác), mã đầu / cuối",
     t["so_phieu"] == 40 and t["theo_docstatus"] == {"nhap": 13, "da_duyet": 14, "da_huy": 13}
     and t["phieu_thang_0"] == 3 and t["tu_thang"] == "1/2026" and t["den_thang"] == "11/2026"
     and len(t["ma_dau"]) == 3 and len(t["ma_cuoi"]) == 3, str(t))
kiem("in tóm tắt + đường dẫn + nhắc không ghi DB", "→ " + p in out.getvalue() and "không ghi gì vào database"
     in out.getvalue() and "SalaryDay, SalaryDay ChamCong" in out.getvalue(), out.getvalue())

print("\n-- site không có SalaryDay --")
CO.discard("SalaryDay")
out = io.StringIO()
p2 = os.path.join(TMP, "khong.json")
with redirect_stdout(out):
    r = X.run(p2)
kiem("báo không có, không tạo tệp", r is None and not os.path.exists(p2) and "không có DocType SalaryDay" in out.getvalue())

print("XUAT-OK" if not hong else f"XUAT: {hong} HỎNG")
sys.exit(1 if hong else 0)
