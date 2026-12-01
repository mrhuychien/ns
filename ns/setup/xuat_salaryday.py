"""Xuất NGUYÊN cấu trúc phiếu lương công nhật đang nằm trong DB — bước 1 của "viết lại phiếu lương công nhật vào app ns"
(yêu cầu 01/12/2026).

`SalaryDay` hiện là custom DocType tạo tay trên Desk (module Projects): định nghĩa, bảng con, quyền, mẫu in, Client Script
chỉ có trong database — không app nào chứa. Muốn ns "nhận" DocType này (giữ nguyên tên, dữ liệu, mã PLC-…, /chamcong2)
thì tệp DocType trong ns phải khớp ĐÚNG từng field đang chạy: thiếu một field là field đó biến khỏi phiếu sau migrate.
Lệnh này gom đủ những gì cần, CHỈ ĐỌC (không ghi gì vào DB), KHÔNG có dữ liệu lương — chỉ cấu trúc + số đếm:

    bench --site site1.local execute ns.setup.xuat_salaryday.run

→ tệp `<bench>/salaryday_export.json` (đường dẫn in ra cuối lệnh) — gửi tệp đó lại.

Gồm: DocType SalaryDay + mọi bảng con (đệ quy, đủ field / quyền / naming / link) + DocType TẠO TAY mà chúng trỏ tới qua
ô Link (vd danh mục lỗi phạt SalaryLoiPhat — SalaryPhat.loiphat trỏ tới; cũng chỉ có trong DB; cả bảng con của nó, cả
DocType tạo tay mà nó lại trỏ tới) — DocType của app (Employee, Company…) chỉ ghi tên; cột đang có trong bảng DB, Custom
Field / Property Setter / Custom DocPerm của các DocType đó, Print Format, Client Script, Server Script, Notification,
Workflow, Report gắn chúng; Web Page dùng chúng (vd /chamcong2) — CHỈ tên, route và các field mà trang đó dùng, KHÔNG
xuất mã trang (có thể chứa địa chỉ / mật khẩu máy chấm công); thống kê (số phiếu theo trạng thái, khoảng tháng, vài mã
phiếu đầu / cuối để biết cách đặt tên; số bản ghi của DocType trỏ tới — chỉ đếm).
"""
import os
import re

import frappe
from frappe.utils import cint, get_bench_path, now_datetime

DT = "SalaryDay"
TEP = "salaryday_export.json"
# Ô chứa mã của Web Page (tên ô khác nhau giữa các bản Frappe — ô nào có thì đọc)
O_MA_TRANG = ("main_section", "main_section_md", "main_section_html", "javascript", "css", "context_script",
              "header", "insert_code")


def _bang_con(dt, da_co=None):
    """Mọi DocType bảng con của `dt`, đệ quy (bảng con của bảng con), theo thứ tự gặp."""
    da_co = [] if da_co is None else da_co
    for df in frappe.get_meta(dt).get_table_fields():
        if df.options and df.options not in da_co:
            da_co.append(df.options)
            _bang_con(df.options, da_co)
    return da_co


def _co_dt(dt):
    try:
        return bool(frappe.db.exists("DocType", dt))
    except Exception:
        return False


def _tao_tay(dt):
    """DocType tạo tay trên Desk (custom = 1) — chỉ có trong DB, không app nào chứa."""
    try:
        return bool(cint(frappe.db.get_value("DocType", dt, "custom")))
    except Exception:
        return False


def _cot(dt):
    """Cột đang có trong bảng DB; DocType không có bảng (Single, ảo) → ghi chú, không vỡ cả lệnh."""
    try:
        return frappe.db.get_table_columns(dt)
    except Exception as e:
        return {"_loi": f"{type(e).__name__}: {e}"}


def _dem(dt):
    try:
        return frappe.db.count(dt)
    except Exception:
        return None


def _lien_ket(goc):
    """DocType mà họ SalaryDay (`goc`) trỏ tới qua ô Link. DocType nào TẠO TAY trên site thì xuất kèm định nghĩa — cùng
    bảng con của nó, cùng DocType tạo tay mà nó lại trỏ tới — để app ns nhận cùng SalaryDay (vd danh mục lỗi phạt
    SalaryLoiPhat). Trả (tên DocType xuất kèm theo thứ tự gặp, [{name, tu, co, custom, module, xuat_kem}])."""
    ds, tu = list(goc), {}
    i = 0
    while i < len(ds):
        for df in frappe.get_meta(ds[i]).fields:
            o = df.options
            if df.fieldtype != "Link" or not o or o in goc:
                continue
            tu.setdefault(o, []).append(f"{ds[i]}.{df.fieldname}")
            if o not in ds and _co_dt(o) and _tao_tay(o):
                ds.append(o)
                for c in _bang_con(o):
                    if c not in ds:
                        ds.append(c)
        i += 1
    kem = ds[len(goc):]
    ra = []
    for o, nguon in tu.items():
        co = _co_dt(o)
        x = {"name": o, "tu": nguon, "co": co, "custom": int(co and _tao_tay(o)),
             "module": frappe.db.get_value("DocType", o, "module") if co else None, "xuat_kem": o in kem}
        if x["xuat_kem"]:
            x["so_ban_ghi"] = _dem(o)          # chỉ đếm — không dữ liệu
        ra.append(x)
    return kem, ra


def _docs(dt, filters):
    """Bản đầy đủ (as_dict, kèm bảng con) mọi bản ghi `dt` khớp bộ lọc; DocType / cột không có → ghi lỗi, làm tiếp."""
    if not _co_dt(dt):
        return {"_khong_co": dt}
    try:
        return [frappe.get_doc(dt, n).as_dict() for n in frappe.get_all(dt, filters=filters, pluck="name",
                                                                          limit_page_length=0)]
    except Exception as e:
        return {"_loi": f"{type(e).__name__}: {e}"}


def _dong(dt, filters):
    if not _co_dt(dt):
        return {"_khong_co": dt}
    try:
        return frappe.get_all(dt, filters=filters, fields=["*"], limit_page_length=0)
    except Exception as e:
        return {"_loi": f"{type(e).__name__}: {e}"}


def _web_page_dung(ten_dt, ten_field):
    """Web Page có nhắc tới SalaryDay / bảng con: tên, route, đang publish, và field nào của SalaryDay xuất hiện trong mã —
    đủ để giữ tương thích /chamcong2 mà không xuất mã trang."""
    if not _co_dt("Web Page"):
        return {"_khong_co": "Web Page"}
    try:
        cot = set(frappe.db.get_table_columns("Web Page"))
        o = [c for c in O_MA_TRANG if c in cot]
        ra = []
        for w in frappe.get_all("Web Page", fields=["name", "route", "published"] + o, limit_page_length=0):
            ma = "\n".join(str(w.get(c) or "") for c in o)
            dt_dung = [d for d in ten_dt if d in ma]
            if not dt_dung:
                continue
            ra.append({"name": w.name, "route": w.route, "published": cint(w.published), "doctype_nhac": dt_dung,
                       "field_dung": sorted(f for f in ten_field if re.search(rf"\b{re.escape(f)}\b", ma)),
                       "do_dai_ma": len(ma)})
        return ra
    except Exception as e:
        return {"_loi": f"{type(e).__name__}: {e}"}


def _thong_ke():
    """Số đếm (không dữ liệu lương): phiếu theo docstatus, khoảng tháng, tháng rác (0), vài mã đầu / cuối."""
    tk = {"so_phieu": frappe.db.count(DT),
          "theo_docstatus": {"nhap": frappe.db.count(DT, {"docstatus": 0}), "da_duyet": frappe.db.count(DT, {"docstatus": 1}),
                             "da_huy": frappe.db.count(DT, {"docstatus": 2})}}
    meta = frappe.get_meta(DT)
    if meta.has_field("month") and meta.has_field("year"):
        thang = [r for r in frappe.get_all(DT, fields=["year", "month"], filters={"year": (">", 0)},
                                           order_by="year asc, month asc", limit_page_length=0)]
        if thang:
            tk["tu_thang"] = f"{thang[0].month}/{thang[0].year}"
            tk["den_thang"] = f"{thang[-1].month}/{thang[-1].year}"
        tk["phieu_thang_0"] = frappe.db.count(DT, {"month": 0})
    tk["ma_dau"] = frappe.get_all(DT, pluck="name", order_by="creation asc", limit_page_length=3)
    tk["ma_cuoi"] = frappe.get_all(DT, pluck="name", order_by="creation desc", limit_page_length=3)
    return tk


def run(path=None):
    """Xuất cấu trúc SalaryDay ra tệp JSON. Chỉ đọc. Trả đường dẫn tệp."""
    if not _co_dt(DT):
        print(f"Site không có DocType {DT} — không có gì để xuất.")
        return None
    goc = [DT] + _bang_con(DT)
    kem, lien_ket = _lien_ket(goc)
    ten = goc + kem
    doctype = [frappe.get_doc("DocType", n).as_dict() for n in ten]
    ten_field = sorted({f.fieldname for n in ten for f in frappe.get_meta(n).fields if f.fieldname})
    try:
        phien_ban = {a: getattr(frappe.get_module(a), "__version__", None) for a in frappe.get_installed_apps()}
    except Exception:
        phien_ban = {"frappe": getattr(frappe, "__version__", None)}
    out = {
        "_": "Cấu trúc phiếu lương công nhật (SalaryDay) để đưa vào code app ns — KHÔNG có dữ liệu lương",
        "xuat_luc": str(now_datetime()),
        "site": getattr(frappe.local, "site", None),
        "phien_ban": phien_ban,
        "doctype": doctype,
        "lien_ket": lien_ket,
        "cot_db": {n: _cot(n) for n in ten},
        "custom_field": _dong("Custom Field", {"dt": ("in", ten)}),
        "property_setter": _dong("Property Setter", {"doc_type": ("in", ten)}),
        "custom_docperm": _dong("Custom DocPerm", {"parent": ("in", ten)}),
        "print_format": _docs("Print Format", {"doc_type": ("in", ten)}),
        "client_script": _docs("Client Script", {"dt": ("in", ten)}),
        "server_script": _docs("Server Script", {"reference_doctype": ("in", ten)}),
        "notification": _docs("Notification", {"document_type": ("in", ten)}),
        "workflow": _docs("Workflow", {"document_type": ("in", ten)}),
        "report": _dong("Report", {"ref_doctype": ("in", ten)}),
        "web_page_dung": _web_page_dung(ten, ten_field),
        "thong_ke": _thong_ke(),
    }
    path = os.path.abspath(path or os.path.join(get_bench_path(), TEP))
    with open(path, "w", encoding="utf-8") as f:
        f.write(frappe.as_json(out, ensure_ascii=False))
    dem = lambda k: len(out[k]) if isinstance(out[k], list) else 0   # noqa: E731
    tro = [f"{x['name']} (từ {', '.join(x['tu'])})" for x in lien_ket if x["xuat_kem"] and x["tu"]]
    print(f"Đã xuất DocType {', '.join(ten)} ({len(ten_field)} field)"
          + (f" — gồm DocType tạo tay được trỏ tới: {'; '.join(tro)}" if tro else "") + " · "
          f"{dem('print_format')} mẫu in · "
          f"{dem('client_script')} Client Script · {dem('server_script')} Server Script · "
          f"{dem('web_page_dung')} Web Page dùng chúng · {out['thong_ke']['so_phieu']} phiếu (chỉ đếm, không dữ liệu)")
    print(f"→ {path}")
    print("Gửi tệp này lại để dựng DocType SalaryDay trong app ns. Lệnh này không ghi gì vào database.")
    return path
