"""Dựng DocType SalaryDay (+ bảng con) và danh mục lỗi phạt SalaryLoiPhat của app ns từ tệp xuất của site — "đưa phiếu
lương công nhật vào code ns" (01/12/2026). Tệp xuất: `bench --site site1.local execute ns.setup.xuat_salaryday.run`.

    python3 scripts/nap_salaryday.py <salaryday_export.json>

Chỉ nhận DocType trong NHAN (cùng bảng con của chúng); DocType khác có trong tệp (tạo tay, được trỏ tới) → in "bỏ qua".
Ghi `ns/ns/doctype/<scrub>/<scrub>.json` theo ĐÚNG cách Frappe tự xuất DocType ra tệp (DocType.before_export +
strip_default_fields của frappe/modules/export_file.py): bỏ ô rỗng / 0 (danh sách thì giữ), bỏ ô mặc định của dòng con
(name, parent, idx, owner…), field_order theo thứ tự field. Chỉ đổi đúng ba chỗ: custom 1 → bỏ (0), module Projects → NS,
modified → MOC (sau mốc của site — migrate mới nạp lại). Thêm controller .py / __init__.py nếu chưa có (không ghi đè).
Cập nhật `scripts/fixtures/salaryday-doctype-site.json` — bản gốc của site (định nghĩa, cột DB, field các Web Page dùng) để
scripts/test-salaryday-doctype.py so tệp của ns với nó từng thuộc tính.
DocType trên site đổi (thêm field…) → xuất lại → chạy lại lệnh này → test.
"""
import json
import os
import re
import sys

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCTYPE_DIR = os.path.join(GOC, "ns", "ns", "doctype")
FIXTURE = os.path.join(GOC, "scripts", "fixtures", "salaryday-doctype-site.json")
MOC = "2026-12-01 14:00:00.000000"          # modified của tệp ns — phải sau modified trên site
MODULE = "NS"
O_MAC_DINH = ("doctype", "name", "owner", "creation", "modified", "modified_by", "docstatus", "idx")   # frappe.model.default_fields
O_DONG_CON = ("parent", "parentfield", "parenttype")                                                 # child_table_fields
BANG_CON = ("fields", "permissions", "actions", "links", "states")
NHAN = ("SalaryDay", "SalaryLoiPhat")      # DocType ns nhận từ site (kèm bảng con của chúng)
KIEU_BANG = ("Table", "Table MultiSelect")


def scrub(ten):
    """frappe.scrub: chữ thường, khoảng trắng / gạch ngang → gạch dưới."""
    return ten.replace(" ", "_").replace("-", "_").lower()


def ten_lop(ten):
    """Tên class controller Frappe tìm (frappe.model.base_document.get_controller)."""
    return ten.replace(" ", "").replace("-", "")


def _bo_rong(o):
    """DocType.before_export → remove_null_fields: bỏ khoá có giá trị rỗng / 0 / False, danh sách thì giữ (kể cả rỗng)."""
    if isinstance(o, dict):
        return {k: _bo_rong(v) for k, v in o.items() if isinstance(v, list) or v}
    if isinstance(o, list):
        return [_bo_rong(x) for x in o]
    return o


def doctype_ns(d):
    """Một DocType trong tệp xuất (as_dict) → nội dung tệp JSON của app ns."""
    d = {k: v for k, v in d.items() if not k.startswith("_") and k not in ("migration_hash", "custom")}
    for bang in BANG_CON:
        d[bang] = [{k: v for k, v in r.items() if k not in O_MAC_DINH + O_DONG_CON} for r in d.get(bang) or []]
    d["module"] = MODULE
    d["modified"] = MOC
    d["field_order"] = [f["fieldname"] for f in d["fields"]]
    return _bo_rong(d)


def controller(ten, la_bang_con):
    if ten != "SalaryDay" and not la_bang_con:
        return f'''from frappe.model.document import Document


class {ten_lop(ten)}(Document):
    """Danh mục dùng cho phiếu lương công nhật (lỗi phạt — dòng SalaryPhat của phiếu trỏ tới) — định nghĩa chép nguyên từ
    site (scripts/nap_salaryday.py). Không tính gì: tiền phạt của phiếu là số lượng × giá tiền trên dòng phiếu."""

    pass
'''
    if la_bang_con:
        return f'''from frappe.model.document import Document


class {ten_lop(ten)}(Document):
    """Dòng bảng con của SalaryDay — định nghĩa chép nguyên từ site (scripts/nap_salaryday.py). Tiền tính ở SalaryDay."""

    pass
'''
    return f'''"""SalaryDay — phiếu lương CÔNG NHẬT (1 phiếu / người / tháng, mã PLC…).

Trước 01/12/2026 là custom DocType tạo tay trên Desk (module Projects), công thức nằm trong Client Script — chỉ chạy khi mở
phiếu trên Desk và bấm Lưu. Từ 01/12/2026 thuộc app ns: định nghĩa ở tệp JSON cạnh đây (chép nguyên từ site — giữ đúng
tên, field, bảng con, cách đặt tên; scripts/nap_salaryday.py), tiền tính ở MÁY CHỦ mỗi lần phiếu được lưu từ bất cứ đâu
(Desk, /chamcong2, /chamcong, /luong, API). Công thức: ns.salaryday.tinh_lai — port y nguyên Client Script, kiểm bằng chính
JS của site (scripts/test-p1.py); khác có chủ đích duy nhất: ngày lễ tính như Chủ nhật (docstring ns/salaryday.py).
Lương cơ bản / bảo hiểm / hỗ trợ / tài khoản ngân hàng lấy từ hồ sơ qua fetch_from trước khi validate chạy.
"""
import frappe
from frappe import _
from frappe.model.document import Document

from ns.salaryday import tinh_lai


class {ten_lop(ten)}(Document):
    def validate(self):
        # Không chặn lưu khi công thức gặp dữ liệu lạ: /chamcong2 ghi công hằng ngày qua frappe.client.save — chặn là mất
        # công đã chấm. Ghi Error Log + báo trên form để phòng lương xem; tiền giữ số của lần tính trước.
        try:
            tinh_lai(self)
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"SalaryDay {{self.name}}: không tính được lương")
            frappe.msgprint(_("Không tính được lương của phiếu này — tiền giữ số cũ. Xem Error Log."), indicator="orange",
                            alert=True)
'''


def chon(ds_xuat):
    """DocType sẽ nhận: NHAN + bảng con của chúng (đệ quy), theo thứ tự trong tệp xuất. Trả (nhận, bỏ qua, thiếu)."""
    theo_ten = {d["name"]: d for d in ds_xuat}
    nhan = []

    def them(n):
        if n in nhan or n not in theo_ten:
            return
        nhan.append(n)
        for f in theo_ten[n]["fields"]:
            if f.get("fieldtype") in KIEU_BANG and f.get("options"):
                them(f["options"])

    for n in NHAN:
        them(n)
    return ([d for d in ds_xuat if d["name"] in nhan], [d["name"] for d in ds_xuat if d["name"] not in nhan],
            [n for n in NHAN if n not in theo_ten])


def main(tep):
    J = json.load(open(tep, encoding="utf-8"))
    if not J.get("doctype") or J["doctype"][0]["name"] != "SalaryDay":
        sys.exit("Tệp không phải bản xuất SalaryDay (ns.setup.xuat_salaryday.run).")
    ds, bo, thieu = chon(J["doctype"])
    if thieu:
        print(f"⚠ tệp xuất không có: {', '.join(thieu)} — xuất lại bằng bản ns mới (lấy kèm DocType được trỏ tới)")
    if bo:
        print(f"bỏ qua (không nhận vào ns): {', '.join(bo)}")
    ten_nhan = [d["name"] for d in ds]
    for d in ds:
        thu_muc = os.path.join(DOCTYPE_DIR, scrub(d["name"]))
        os.makedirs(thu_muc, exist_ok=True)
        with open(os.path.join(thu_muc, f"{scrub(d['name'])}.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(doctype_ns(d), indent=1, sort_keys=True, ensure_ascii=False) + "\n")
        for ten, noi_dung in (("__init__.py", ""), (f"{scrub(d['name'])}.py", controller(d["name"], d.get("istable")))):
            p = os.path.join(thu_muc, ten)
            if not os.path.exists(p):
                with open(p, "w", encoding="utf-8") as f:
                    f.write(noi_dung)
        print(f"{d['name']}: {len(d['fields'])} field → {os.path.relpath(thu_muc, GOC)}")
    # Bản gốc của site cho test: định nghĩa nguyên văn, cột DB, field mà các Web Page dùng (không mã trang)
    goc = {"_": "Định nghĩa SalaryDay + bảng con + SalaryLoiPhat CHÉP NGUYÊN từ site (ns.setup.xuat_salaryday.run) — test so "
                "tệp ns với nó",
           "xuat_luc": J.get("xuat_luc"), "doctype": ds, "cot_db": {n: J["cot_db"][n] for n in ten_nhan},
           "web_page_dung": [{k: w.get(k) for k in ("name", "route", "published", "field_dung")}
                             for w in J.get("web_page_dung") or [] if isinstance(w, dict)],
           "client_script": [{k: c.get(k) for k in ("name", "dt", "view", "enabled")}
                             for c in J.get("client_script") or [] if isinstance(c, dict)],
           "custom_docperm_role": {n: sorted({p.get("role") for p in J.get("custom_docperm") or []
                                              if isinstance(p, dict) and p.get("parent") == n})
                                   for n in ten_nhan},
           "lien_ket": [{k: x.get(k) for k in ("name", "tu", "custom", "module")} for x in J.get("lien_ket") or []
                        if isinstance(x, dict)],
           # DocType tạo tay mà tệp ns trỏ tới nhưng ns KHÔNG nhận (còn nằm trong DB của site)
           "link_ngoai": sorted({f["options"] for d in ds for f in d["fields"]
                                 if f.get("fieldtype") == "Link" and f.get("options") and
                                 re.match(r"^Salary", f["options"]) and f["options"] not in ten_nhan}
                                | {x["name"] for x in J.get("lien_ket") or []
                                   if isinstance(x, dict) and x.get("custom") and x.get("name") not in ten_nhan})}
    with open(FIXTURE, "w", encoding="utf-8") as f:
        f.write(json.dumps(goc, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    print(f"bản gốc của site → {os.path.relpath(FIXTURE, GOC)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
