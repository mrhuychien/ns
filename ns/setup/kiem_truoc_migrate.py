"""before_migrate: chặn `bench migrate` khi DocType mà app ns sắp NHẬN từ site đã bị sửa trên site sau lần xuất.

SalaryDay (+ bảng con) và danh mục lỗi phạt từng là DocType tạo tay trên Desk; ns nhận chúng bằng tệp JSON chép nguyên
từ tệp xuất (ns.setup.xuat_salaryday.run → scripts/nap_salaryday.py). Lúc migrate, Frappe THAY định nghĩa trên site bằng
tệp của ns: field nào site thêm SAU lần xuất sẽ biến khỏi form (cột dữ liệu vẫn còn), vai trò thêm tay trong form DocType
cũng mất — lặng lẽ. Hook này so trước khi Frappe đụng vào: DocType còn "tạo tay" (custom) trên site mà có field / vai trò
không có trong tệp của ns → dừng migrate, CHƯA ĐỔI GÌ, in rõ thiếu gì. DocType đã thuộc app (custom = 0) hoặc chưa có trên
site thì không kiểm. Quyền chỉnh ở Role Permission Manager (Custom DocPerm) không bị migrate đụng → không cần kiểm.

Cần migrate gấp và chấp nhận mất phần đó: bench --site <site> set-config ns_bo_kiem_doctype 1 (xong đặt lại 0).
"""
import json
import os

import frappe
from frappe.utils import cint

CONF = "ns_bo_kiem_doctype"


def tep_ns():
    """{tên DocType: (tập fieldname, tập vai trò)} của mọi DocType có tệp JSON trong ns/ns/doctype."""
    goc = frappe.get_app_path("ns", "ns", "doctype")
    ra = {}
    for thu_muc in sorted(os.listdir(goc)):
        p = os.path.join(goc, thu_muc, f"{thu_muc}.json")
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("doctype") != "DocType" or not d.get("name"):
            continue
        ra[d["name"]] = ({x["fieldname"] for x in d.get("fields") or [] if x.get("fieldname")},
                         {x["role"] for x in d.get("permissions") or [] if x.get("role")})
    return ra


def lech():
    """[(DocType, [field site có mà tệp ns thiếu], [vai trò site có mà tệp ns thiếu])] — chỉ DocType còn tạo tay."""
    ra = []
    for dt, (truong, vai) in tep_ns().items():
        if not cint(frappe.db.get_value("DocType", dt, "custom")):
            continue
        f_site = frappe.get_all("DocField", filters={"parent": dt, "parenttype": "DocType"}, pluck="fieldname")
        v_site = frappe.get_all("DocPerm", filters={"parent": dt, "parenttype": "DocType"}, pluck="role")
        tf = sorted({x for x in f_site if x} - truong)
        tv = sorted({x for x in v_site if x} - vai)
        if tf or tv:
            ra.append((dt, tf, tv))
    return ra


def run():
    ds = lech()
    if not ds:
        return
    dong = []
    for dt, tf, tv in ds:
        phan = ([f"field {', '.join(tf)}"] if tf else []) + ([f"vai trò {', '.join(tv)}"] if tv else [])
        dong.append(f"  · {dt}: {'; '.join(phan)}")
    msg = ("DocType trên site có phần mà bản trong app ns CHƯA có (site sửa DocType sau lần xuất) — migrate sẽ làm mất:\n"
           + "\n".join(dong)
           + "\nXuất lại: bench --site <site> execute ns.setup.xuat_salaryday.run → gửi tệp để cập nhật app ns.")
    if cint(frappe.conf.get(CONF)):
        print(f"⚠ {msg}\n(Vẫn migrate vì site_config {CONF} = 1.)")
        return
    print(f"✋ Dừng migrate — chưa đổi gì.\n{msg}\nChấp nhận mất phần đó: bench --site <site> set-config {CONF} 1")
    raise frappe.ValidationError(msg)
