"""Tài khoản XEM LƯƠNG cho công nhân — màn /ns → Tài khoản và ô tài khoản ở hồ sơ → Công & lương.

Xưởng không có email → tài khoản định danh bằng SỐ ĐIỆN THOẠI, cùng cách app sx cấp tài khoản cho QC (sx D81):
username = mobile_no = SĐT chuẩn hoá 0xxxxxxxxx; email giả `{SĐT}@{tên miền}` chỉ để đủ chỗ Frappe đòi (không ai
gửi thư tới đó). Công nhân đăng nhập ở /login bằng SĐT + mật khẩu — site phải bật System Settings → "Allow Login
using Mobile Number" (hoặc "… User Name"); màn Tài khoản báo đỏ khi chưa bật.

═══ GẮN TÀI KHOẢN ↔ NHÂN VIÊN: Employee.ns_tai_khoan — KHÔNG dùng Employee.user_id ═══
ERPNext: Employee có user_id thì MỖI LẦN lưu hồ sơ tự cấp role "Employee" cho tài khoản đó (employee.py
update_user) — role đang có quyền GHI SalaryDay trên site (SPEC §8) và vào được Desk. Field riêng của app (unique,
chỉ đọc trên Desk) tránh hẳn chuyện đó, và chỉ màn này gắn / gỡ (có kiểm bên dưới).

═══ ROLE "NS Cong Nhan" ═══
Không vào Desk → Frappe tự xếp Website User. Trang vào sau đăng nhập = /phieuluong (Role.home_page). Tạo bởi
ns.setup.install.dam_bao_role (chỉ tạo khi thiếu, không sửa role đã có — bài học sx D105). Quyền xem lương KHÔNG
dựa vào role mà dựa vào liên kết ns_tai_khoan (ns.api.cong_nhan) — role chỉ để định trang chủ và nhận diện.

═══ CHỈ ĐỤNG TÀI KHOẢN CỦA APP NÀY ═══
Cấp lại mật khẩu / khoá / mở chỉ làm với tài khoản RIÊNG của app: mọi role ⊆ {NS Cong Nhan}. Tài khoản dùng chung
(QC đã có tài khoản sx, nhân viên văn phòng có Desk…) chỉ được GẮN / GỠ — mật khẩu, trạng thái quản ở nơi cấp.
Không có chặn này thì màn "tài khoản công nhân" đổi được mật khẩu của Administrator.

═══ GẮN VÀO TÀI KHOẢN SẴN CÓ PHẢI XÁC NHẬN ═══
SĐT trên hồ sơ gõ nhầm một số là trùng tài khoản của người khác → người đó đọc được lương của hồ sơ này. Tìm thấy
tài khoản sẵn có thì KHÔNG tự gắn: trả tên chủ tài khoản để HR nhìn rồi gọi lại với xac_nhan=1.

═══ NGƯỜI ĐÃ CÓ TÀI KHOẢN PHẦN MỀM (05/12/2026) ═══
Nhân viên văn phòng / quản lý đăng nhập bằng EMAIL: tài khoản không mang số điện thoại, tìm theo SĐT không ra → trước
đây màn này lặng lẽ tạo THÊM một tài khoản công nhân theo SĐT và gắn cái đó; người ấy vẫn đăng nhập bằng tài khoản quen
dùng → /phieuluong báo "chưa gắn hồ sơ" ("đăng xuất để đăng nhập tài khoản công nhân"). Nay:
  · tìm theo SĐT cả khi số ghi trên tài khoản viết kiểu khác (+84…, có dấu cách / dấu chấm);
  · SĐT không ra thì xem hồ sơ có ghi sẵn tài khoản không — Employee.user_id (ô "User ID" của ERPNext), rồi tài khoản
    có email = email trên hồ sơ — có thì HỎI gắn tài khoản đó (không tự gắn, không tự tạo cái mới);
  · quản lý tìm và chọn thẳng một tài khoản sẵn có (tim_tk → tao(tai_khoan=…)), kể cả ĐỔI cho hồ sơ đã lỡ gắn nhầm
    (thay=1: gỡ cái cũ + gắn cái mới trong một lần gọi);
  · danh sách đánh dấu hồ sơ đang gắn LỆCH (tk_ho_so) để phòng nhân sự thấy ai đang kẹt.
Employee.user_id chỉ được ĐỌC để gợi ý — quyền xem lương vẫn chỉ có khi quản lý bấm gắn (ns_tai_khoan), vẫn thấy được
và gỡ được ở màn này. Mọi lối gắn tài khoản sẵn có đều qua bước xác nhận tên chủ tài khoản.

═══ LINK / QR ĐĂNG NHẬP MỘT CHẠM (ns.api.dang_nhap) ═══
Tài khoản riêng của app có thêm một link /vaoluong?k=… — QR trên màn lúc tạo, QR trên thẻ in, chép gửi Zalo: bấm /
quét là vào thẳng phiếu lương, không gõ gì. Tài khoản dùng chung KHÔNG có link (xem docstring dang_nhap).

Mật khẩu chỉ hiện ĐÚNG MỘT LẦN (Frappe lưu băm). Mất thẻ → Cấp lại (mật khẩu mới + link mới + đăng xuất mọi máy).
Quyền: xem = guard() (HR User trở lên); tạo / cấp lại / khoá / gỡ = guard_quan_ly() (HR Manager, System Manager)
— cấp quyền đăng nhập là việc của quản lý.
"""
import re
import secrets
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import cint, get_url

from ns.api import guard, guard_quan_ly

ROLE_CN = "NS Cong Nhan"
F_TK = "ns_tai_khoan"
TK_HE_THONG = ("Administrator", "Guest")
# Chỗ hồ sơ ghi sẵn tài khoản phần mềm của người đó, theo thứ tự tin cậy: ô "User ID" của ERPNext rồi các ô email.
F_HO_SO = ("user_id", "company_email", "prefered_email", "personal_email")
TRANG_CN = "/phieuluong"

# Mật khẩu người ta CHÉP TAY từ thẻ: bỏ 0 O o, 1 l I i. Viết THẲNG từng bảng chữ (sx đã dính: .lower() của
# "…KLM…" đẻ lại đúng chữ l vừa loại).
CHU_HOA = "ABCDEFGHJKLMNPQRSTUVWXYZ"      # không I, không O
CHU_THUONG = "abcdefghjkmnpqrstuvwxyz"    # không i, l, o
CHU_SO = "23456789"                       # không 0, 1
KHO_KY_TU = CHU_HOA + CHU_THUONG + CHU_SO
DO_DAI_MK = 8                              # gõ trên điện thoại; 55^8 ≈ 8·10^13 tổ hợp, Frappe khoá sau 10 lần sai


# ──────────────────────────────────────────────────────────────── tiện ích ──


def chuan_sdt(sdt):
    """SĐT Việt Nam về dạng 0xxxxxxxxx, hoặc throw. Nhận '+84 912 345 678', '84912345678', '0912.345.678' —
    cùng một người phải ra cùng một tài khoản (giống sx.api.nguoidung.chuan_sdt)."""
    so = _so_long(sdt)
    if not so:
        if not str(sdt or "").strip():
            frappe.throw(_("Hồ sơ chưa có số điện thoại — nhập số để làm tên đăng nhập."))
        frappe.throw(_("Số điện thoại '{0}' không hợp lệ. Cần 10 số bắt đầu bằng 0 (ví dụ 0912345678).").format(sdt))
    return so


def _so_long(sdt):
    """SĐT về dạng 0xxxxxxxxx, không hợp lệ → None (KHÔNG throw) — để so với số ghi trên tài khoản sẵn có."""
    so = re.sub(r"[^0-9+]", "", str(sdt or ""))
    if so.startswith("+84"):
        so = "0" + so[3:]
    elif so.startswith("84") and len(so) >= 11:
        so = "0" + so[2:]
    so = so.lstrip("+")
    return so if re.fullmatch(r"0\d{9,10}", so) else None


def mat_khau_moi(n=DO_DAI_MK):
    """Mật khẩu ngẫu nhiên đọc được: đủ chữ hoa / thường / số (chính sách mật khẩu của site có thể đòi), không ký
    tự dễ nhìn nhầm, không ký tự đặc biệt (bàn phím điện thoại phải chuyển bảng)."""
    rd = secrets.SystemRandom()
    ds = [rd.choice(CHU_HOA), rd.choice(CHU_THUONG), rd.choice(CHU_SO)]
    ds += [rd.choice(KHO_KY_TU) for _i in range(max(0, n - len(ds)))]
    rd.shuffle(ds)
    return "".join(ds)


def _ten_mien():
    """Tên miền của email giả. site_config ns_ten_mien_user → SX Settings (cùng tên miền với tài khoản app sx cấp,
    để một SĐT không thành hai tài khoản) → ns.local. Đừng dùng tên miền thật đang nhận thư."""
    tm = (frappe.conf.get("ns_ten_mien_user") or "").strip().lstrip("@")
    if tm:
        return tm
    try:
        if frappe.db.exists("DocType", "SX Settings") and frappe.get_meta("SX Settings").has_field("ten_mien_user"):
            return (frappe.db.get_single_value("SX Settings", "ten_mien_user") or "").strip().lstrip("@") or "sx.local"
    except Exception:
        pass
    return "ns.local"


def _cong_nhan(ten):
    """Hàm `ten` của ns.api.cong_nhan, lấy LÚC CẦN — không `from ns.api.cong_nhan import …` ở đầu tệp.

    Sau `git pull` mà tiến trình web chưa `bench restart`, bộ nhớ có thể còn bản CŨ của cong_nhan (nạp từ trước) trong
    khi tệp này được nạp mới: import ở đầu tệp thì cả màn Tài khoản chết theo — tạo / cấp lại / khoá / gỡ đều báo
    "cannot import name …" (đã gặp 15/11/2026 khi cấp lại mật khẩu). Lấy lúc cần thì chỉ phần dùng hàm đó lùi về mặc
    định (None), việc chính vẫn chạy. Restart xong là đủ hàm."""
    from ns.api import cong_nhan

    return getattr(cong_nhan, ten, None)


def _dang_nhap(ten):
    """Hàm `ten` của ns.api.dang_nhap, lấy LÚC CẦN (cùng lý do với _cong_nhan)."""
    from ns.api import dang_nhap

    return getattr(dang_nhap, ten, None)


def _cap_link(user, employee, moi=False):
    """Link đăng nhập một chạm của tài khoản riêng ({link, moi, lan_cuoi, so_lan}) — None với tài khoản dùng chung
    hoặc site chưa migrate DocType NS Ma Dang Nhap (thẻ / màn hình lùi về QR mở trang + đăng nhập bằng mật khẩu)."""
    ham = _dang_nhap("cap")
    return ham(user, employee, moi=moi) if ham else None


def _dia_chi_the(employee):
    """Địa chỉ trong QR của thẻ (/phieuluong?the=<mã NV>) — xem ns.api.cong_nhan.dia_chi_the."""
    ham = _cong_nhan("dia_chi_the")
    return ham(employee) if ham else f"{TRANG_CN}?the={quote(employee, safe='')}"


def _xem_nhap():
    """Công nhân có thấy phiếu tạm tính không (chỉ để màn Tài khoản ghi đúng); không lấy được → None (màn hình không
    nói gì thêm)."""
    ham = _cong_nhan("xem_nhap")
    return ham() if ham else None


def _co_field():
    return frappe.get_meta("Employee").has_field(F_TK)


def _can_field():
    if not _co_field():
        frappe.throw(_("Employee chưa có field ns_tai_khoan — chạy bench migrate."))


def _tim_user(sdt):
    """Tài khoản sẵn có của SĐT: theo username, mobile_no, email giả; rồi mobile_no viết KIỂU KHÁC ("+84 912 345 678",
    "0912.345.678" — tài khoản tạo tay trên Desk): không so được bằng SQL nên chuẩn hoá từng số rồi so."""
    for loc in ({"username": sdt}, {"mobile_no": sdt}):
        u = frappe.db.get_value("User", loc, "name")
        if u:
            return u
    u = frappe.db.get_value("User", f"{sdt}@{_ten_mien()}", "name")
    if u:
        return u
    for r in frappe.get_all("User", filters={"mobile_no": ("is", "set")}, fields=["name", "mobile_no"],
                            order_by="name asc", limit_page_length=0):
        if _so_long(r.mobile_no) == sdt:                         # tài khoản hệ thống: tao() chặn ở bước sau
            return r.name
    return None


def _cot_ho_so():
    meta = frappe.get_meta("Employee")
    return [f for f in F_HO_SO if meta.has_field(f)]


def _tk_ho_so(ds):
    """{mã NV: tài khoản} — tài khoản phần mềm GHI SẴN trên hồ sơ (F_HO_SO), chỉ những tài khoản còn tồn tại và không
    phải tài khoản hệ thống. Chỉ ĐỌC để gợi ý: không cấp quyền gì, không ghi Employee.user_id. ds: dòng Employee có
    các cột _cot_ho_so()."""
    ung = {}
    for e in ds:
        ds_u = []
        for f in F_HO_SO:
            v = str(e.get(f) or "").strip()
            if v:
                ds_u += [v] if f == "user_id" else [v.lower(), v]     # User.name của Frappe là email viết thường
        ung[e.get("name")] = [u for u in ds_u if u not in TK_HE_THONG]
    tat = {u for l in ung.values() for u in l}
    co = set(frappe.get_all("User", filters={"name": ("in", list(tat))}, pluck="name", limit_page_length=0)) if tat \
        else set()
    return {nv: next((u for u in l if u in co), None) for nv, l in ung.items()}


def _tim_tai_khoan(chuoi):
    """Tài khoản quản lý GÕ / CHỌN: đúng email (tên tài khoản), tên đăng nhập, hoặc số điện thoại. Không có → None."""
    s = str(chuoi or "").strip()
    if not s:
        return None
    for ten in (s, s.lower()):
        if frappe.db.exists("User", ten):
            return ten
    u = frappe.db.get_value("User", {"username": s}, "name")
    if u:
        return u
    so = _so_long(s)
    return _tim_user(so) if so else None


def _nhan_dang_nhap(user, u=None):
    """Thứ người đó GÕ ở ô đăng nhập: số điện thoại / tên đăng nhập, không có thì email."""
    u = u or frappe.db.get_value("User", user, ["username", "mobile_no"], as_dict=True) or {}
    return u.get("username") or u.get("mobile_no") or user


def _roles(users):
    """{user: {role,...}} — role GÁN TRỰC TIẾP (Has Role), không tính All / Guest."""
    out = {u: set() for u in users}
    if users:
        for r in frappe.get_all("Has Role", filters={"parenttype": "User", "parent": ("in", list(users))},
                                fields=["parent", "role"], limit_page_length=0):
            out.setdefault(r.parent, set()).add(r.role)
    return out


def la_tk_rieng(user, roles=None):
    """Tài khoản riêng của app: không phải tài khoản hệ thống, mọi role ⊆ {NS Cong Nhan}."""
    if not user or user in ("Administrator", "Guest"):
        return False
    roles = _roles([user])[user] if roles is None else roles
    return roles <= {ROLE_CN}


def _co_desk(user):
    return frappe.db.get_value("User", user, "user_type") == "System User"


def _dang_nhap_sdt():
    """Site cho đăng nhập bằng SĐT chưa (Mobile Number hoặc User Name)?"""
    try:
        return bool(cint(frappe.get_system_settings("allow_login_using_mobile_number"))
                    or cint(frappe.get_system_settings("allow_login_using_user_name")))
    except Exception:
        return False


def _nv(employee):
    _can_field()
    e = frappe.db.get_value("Employee", employee, ["name", "employee_name", "cell_number", "status", "department",
                                                   F_TK] + _cot_ho_so(), as_dict=True)
    if not e:
        frappe.throw(_("Không có nhân viên {0}.").format(employee), frappe.DoesNotExistError)
    return e


def _gan(employee, user):
    # db.set_value: KHÔNG chạy validate / on_update của Employee (ERPNext) — chỉ ghi một ô của app.
    frappe.db.set_value("Employee", employee, F_TK, user, update_modified=False)


def _dat_bat(user, bat):
    """Khoá / mở qua User.save(): Frappe tự đăng xuất tài khoản vừa khoá (check_enable_disable) và xoá cache; ghi
    thẳng db.set_value thì phiên đang mở vẫn sống. Gọi thêm clear_sessions cho chắc."""
    doc = frappe.get_doc("User", user)
    if cint(doc.enabled) != cint(bat):
        doc.enabled = cint(bat)
        doc.flags.ignore_permissions = True
        doc.save()
    if not cint(bat):
        _dang_xuat_het(user)


def _dang_xuat_het(user):
    from frappe.sessions import clear_sessions

    clear_sessions(user=user, force=True)


def _can_role():
    """Role NS Cong Nhan phải có trước khi gán (deploy quên migrate vẫn chạy được) — chỉ tạo khi thiếu."""
    from ns.setup.install import dam_bao_role

    dam_bao_role()


def _the(e, user, mat_khau=None, link=None, **them):
    """Dữ liệu một thẻ đăng nhập (màn kết quả, màn in thẻ). `url` (ngắn) in thành chữ để gõ tay. `url_qr` là thứ nằm
    trong QR: tài khoản riêng → LINK ĐĂNG NHẬP MỘT CHẠM (quét là vào, không gõ gì); tài khoản dùng chung (không có link)
    → /phieuluong?the=<mã NV> — máy đang đăng nhập tài khoản khác thì trang biết thẻ là của ai (www/phieuluong.py)."""
    u = frappe.db.get_value("User", user, ["username", "mobile_no", "full_name", "enabled"], as_dict=True) or {}
    lk = (link or {}).get("link")
    return {
        "employee": e.name, "ten": e.employee_name or e.name, "user": user,
        "sdt": u.get("username") or u.get("mobile_no") or "", "dang_nhap": _nhan_dang_nhap(user, u),
        "mat_khau": mat_khau, "bat": bool(cint(u.get("enabled"))),
        "url": get_url(TRANG_CN), "url_qr": lk or get_url(_dia_chi_the(e.name)),
        "link": lk, "link_moi": bool((link or {}).get("moi")), "link_lan_cuoi": (link or {}).get("lan_cuoi"),
        "link_so_lan": cint((link or {}).get("so_lan")), **them,
    }


def _dong_tk(user, info, roles):
    if not user:
        return None
    i = info.get(user) or {}
    return {
        "user": user, "sdt": i.get("username") or i.get("mobile_no") or "", "ten": i.get("full_name") or user,
        "bat": bool(cint(i.get("enabled"))), "lan_cuoi": str(i.get("last_login")) if i.get("last_login") else None,
        "desk": i.get("user_type") == "System User", "rieng": la_tk_rieng(user, roles.get(user, set())),
        "co_that": bool(i),
    }


def _dong_ho_so(user, da_gan, info, roles, chu):
    """Gợi ý cho một dòng: hồ sơ ghi sẵn tài khoản `user` mà tài khoản xem lương đang gắn (`da_gan`) là cái KHÁC / chưa
    gắn gì → người đó đăng nhập bằng tài khoản quen dùng sẽ KHÔNG xem được lương. `chu`: {tài khoản: mã NV đang gắn} —
    tài khoản đã gắn cho hồ sơ khác thì không gợi ý (gắn sẽ bị chặn)."""
    if not user or user == da_gan or user not in info or chu.get(user):
        return None
    d = _dong_tk(user, info, roles)
    d["dang_nhap"] = _nhan_dang_nhap(user, info[user])
    return d


def _thong_tin_user(users):
    if not users:
        return {}
    return {u.name: u for u in frappe.get_all(
        "User", filters={"name": ("in", list(users))},
        fields=["name", "username", "mobile_no", "full_name", "enabled", "last_login", "user_type"],
        limit_page_length=0)}


# ──────────────────────────────────────────────────────────────────── đọc ──


@frappe.whitelist()
def danh_sach():
    """Mọi nhân viên đang làm + nhân viên đã nghỉ / tạm nghỉ còn tài khoản. Lọc / tìm ở trình duyệt (≈100 dòng)."""
    guard()
    co_field = _co_field()
    fields = ["name", "employee_name", "department", "status", "cell_number"] + (
        [F_TK] + _cot_ho_so() if co_field else [])
    nv = frappe.get_all("Employee", filters={"status": "Active"}, fields=fields, order_by="employee_name asc",
                        limit_page_length=0)
    if co_field:
        nv += frappe.get_all("Employee", filters={"status": ("!=", "Active"), F_TK: ("is", "set")}, fields=fields,
                             order_by="employee_name asc", limit_page_length=0)
    # Tài khoản phần mềm ghi sẵn trên hồ sơ — chỉ xét người ĐANG LÀM (người đã nghỉ thì việc cần làm là gỡ)
    ho_so = _tk_ho_so([e for e in nv if e.status == "Active"]) if co_field else {}
    chu = {e.get(F_TK): e.name for e in nv if e.get(F_TK)}
    users = set(chu) | {u for u in ho_so.values() if u}
    info, roles = _thong_tin_user(users), _roles(users)
    dong = []
    for e in nv:
        tk = _dong_tk(e.get(F_TK), info, roles)
        dong.append({"employee": e.name, "employee_name": e.employee_name, "department": e.department,
                     "status": e.status, "cell_number": e.cell_number, "tai_khoan": tk,
                     "tk_ho_so": _dong_ho_so(ho_so.get(e.name), e.get(F_TK), info, roles, chu)})
    active = [d for d in dong if d["status"] == "Active"]
    return {
        "co_field": co_field, "dang_nhap_sdt": _dang_nhap_sdt(), "url": get_url(TRANG_CN), "dong": dong,
        "cong_nhan_xem_nhap": _xem_nhap(),
        "cong_nhan_khoan_tu": (_cong_nhan("khoan_tu_chu") or (lambda: None))(),
        "tong_hop": {
            "so_nv": len(active),
            "co_tk": sum(1 for d in active if d["tai_khoan"]),
            "chua_tk": sum(1 for d in active if not d["tai_khoan"]),
            "bi_khoa": sum(1 for d in dong if d["tai_khoan"] and not d["tai_khoan"]["bat"]),
            "nghi_con_tk": sum(1 for d in dong if d["status"] != "Active" and d["tai_khoan"]
                               and d["tai_khoan"]["bat"]),
            # đã cấp xem lương nhưng bằng tài khoản KHÁC tài khoản phần mềm người đó đang dùng
            "gan_lech": sum(1 for d in active if d["tai_khoan"] and d["tk_ho_so"]),
        },
    }


@frappe.whitelist()
def cua_nv(employee):
    """Tài khoản của MỘT nhân viên (ô tài khoản trong hồ sơ)."""
    guard()
    if not _co_field():
        return {"co_field": False, "tai_khoan": None, "dang_nhap_sdt": _dang_nhap_sdt()}
    e = _nv(employee)
    user = e.get(F_TK)
    hs = _tk_ho_so([e]).get(e.name) if e.status == "Active" else None
    users = {u for u in (user, hs) if u}
    info, roles = _thong_tin_user(users), _roles(users)
    chu = {hs: frappe.db.get_value("Employee", {F_TK: hs, "name": ("!=", e.name)}, "name")} if hs else {}
    return {"co_field": True, "employee": e.name, "cell_number": e.cell_number, "dang_nhap_sdt": _dang_nhap_sdt(),
            "url": get_url(TRANG_CN), "tai_khoan": _dong_tk(user, info, roles),
            "tk_ho_so": _dong_ho_so(hs, user, info, roles, chu)}


@frappe.whitelist()
def tim_tk(q=None):
    """Tìm TÀI KHOẢN SẴN CÓ trên phần mềm để gắn vào một hồ sơ (hộp thoại Tạo / Đổi tài khoản): theo tên, email, tên
    đăng nhập, số điện thoại. Chỉ quản lý — đây là danh sách người dùng của cả site."""
    guard_quan_ly()
    q = str(q or "").strip()
    if len(q) < 2:
        return []
    like = f"%{q}%"
    ds = frappe.get_all(
        "User", filters={"name": ("not in", list(TK_HE_THONG))},
        or_filters=[["full_name", "like", like], ["name", "like", like], ["username", "like", like],
                    ["mobile_no", "like", like]],
        fields=["name", "username", "mobile_no", "full_name", "enabled", "last_login", "user_type"],
        order_by="full_name asc", limit_page_length=12)
    info = {u.name: u for u in ds}
    roles = _roles(set(info))
    chu = {}
    if info and _co_field():
        for r in frappe.get_all("Employee", filters={F_TK: ("in", list(info))}, fields=["name", "employee_name", F_TK],
                                limit_page_length=0):
            chu[r.get(F_TK)] = {"employee": r.name, "ten": r.employee_name}
    out = []
    for u in info:
        d = _dong_tk(u, info, roles)
        d.update({"dang_nhap": _nhan_dang_nhap(u, info[u]), "gan_cho": chu.get(u)})
        out.append(d)
    return out


# ─────────────────────────────────────────────────────────────────── ghi ──


@frappe.whitelist()
def tao(employee, sdt=None, xac_nhan=0, tai_khoan=None, tao_moi=0, thay=0):
    """Cấp tài khoản xem lương cho một nhân viên.

    - SĐT chưa có tài khoản → tạo tài khoản riêng (role NS Cong Nhan), trả mật khẩu (hiện một lần) để in thẻ.
    - SĐT đã có tài khoản → CHƯA gắn: trả {can_xac_nhan, ten_tai_khoan, …}; HR xác nhận thì gọi lại xac_nhan=1 →
      gắn, không đổi mật khẩu (người đó đăng nhập bằng mật khẩu đang dùng).
    - SĐT không ra tài khoản nào nhưng HỒ SƠ ghi sẵn tài khoản phần mềm (_tk_ho_so) → trả {can_xac_nhan, nguon:
      "ho_so"} và KHÔNG tạo gì, kể cả khi xac_nhan=1: muốn gắn thì gọi lại với tai_khoan=<tài khoản đó> (gắn đúng cái
      quản lý vừa nhìn thấy), muốn vẫn tạo tài khoản riêng theo SĐT thì tao_moi=1.
    - tai_khoan=<email / tên đăng nhập / SĐT của một tài khoản sẵn có> → gắn đúng tài khoản đó (vẫn qua xác nhận).
    - thay=1 (kèm tai_khoan): hồ sơ ĐÃ có tài khoản xem lương → gỡ cái cũ (như nút Gỡ) rồi gắn cái mới trong một lần.
    """
    guard_quan_ly()
    e = _nv(employee)
    cu = e.get(F_TK)
    chon = str(tai_khoan or "").strip()
    if cu and not (cint(thay) and chon):
        frappe.throw(_("{0} đã có tài khoản xem lương ({1}). Muốn đổi thì Gỡ trước.").format(e.employee_name, cu))
    so, nguon = None, "sdt"
    if chon:
        user, nguon = _tim_tai_khoan(chon), "chon"
        if not user:
            frappe.throw(_("Không có tài khoản '{0}' trên phần mềm — cần đúng email / tên đăng nhập / số điện thoại "
                           "của tài khoản đó.").format(chon))
        if user == cu:
            frappe.throw(_("{0} đang gắn đúng tài khoản {1} rồi.").format(e.employee_name, user))
    else:
        tho = sdt or e.cell_number
        so = chuan_sdt(tho) if str(tho or "").strip() else None
        user = _tim_user(so) if so else None
        if not user and not cint(tao_moi):
            user = _tk_ho_so([e]).get(e.name)
            if user and frappe.db.exists("Employee", {F_TK: user, "name": ("!=", e.name)}):
                user = None                          # tài khoản đó đang là của hồ sơ khác → không gợi ý
            nguon = "ho_so" if user else "sdt"
        if not user:
            so = chuan_sdt(tho)                      # sắp tạo tài khoản mới: bắt buộc có số hợp lệ
    if user:
        if user in TK_HE_THONG:
            frappe.throw(_("Không gắn được tài khoản hệ thống."))
        khac = frappe.db.get_value("Employee", {F_TK: user, "name": ("!=", e.name)}, ["name", "employee_name"],
                                   as_dict=True)
        if khac:
            if nguon == "sdt":
                frappe.throw(_("Số {0} là tài khoản đang gắn với hồ sơ {1} ({2}). Mỗi tài khoản chỉ xem lương của "
                               "một người — kiểm lại số điện thoại.").format(so, khac.employee_name, khac.name))
            frappe.throw(_("Tài khoản {0} đang gắn với hồ sơ {1} ({2}). Mỗi tài khoản chỉ xem lương của một người — "
                           "gỡ ở hồ sơ đó trước.").format(user, khac.employee_name, khac.name))
        u = frappe.db.get_value("User", user, ["full_name", "enabled", "user_type", "username", "mobile_no"],
                                as_dict=True) or {}
        rieng = la_tk_rieng(user)
        if not cint(xac_nhan) or nguon == "ho_so":
            return {"can_xac_nhan": True, "employee": e.name, "ten": e.employee_name, "sdt": so or "", "user": user,
                    "nguon": nguon, "dang_nhap": _nhan_dang_nhap(user, u), "thay": cu or None,
                    "ten_tai_khoan": u.get("full_name") or user, "bat": bool(cint(u.get("enabled"))),
                    "dung_chung": not rieng, "desk": u.get("user_type") == "System User"}
        if cu:
            _go_tk(e)                                            # thay=1: gỡ tài khoản đang gắn trước
        _gan(e.name, user)
        if rieng and not cint(u.get("enabled")):
            _dat_bat(user, 1)                                    # tài khoản riêng của app đang khoá → mở lại
        if u.get("user_type") != "System User":
            # Website User: thêm role để vào thẳng /phieuluong sau đăng nhập. Tài khoản Desk thì KHÔNG — role có
            # home_page sẽ kéo cả người dùng Desk sang /phieuluong mỗi lần đăng nhập.
            doc = frappe.get_doc("User", user)
            if ROLE_CN not in {r.role for r in doc.roles}:
                _can_role()
                doc.flags.ignore_permissions = True
                doc.add_roles(ROLE_CN)
        # Gắn cho hồ sơ MỚI → mã mới (link cũ của tài khoản — nếu còn — không đi theo sang người khác)
        return _the(e, user, None, link=_cap_link(user, e.name, moi=True) if rieng else None, lien_ket=True,
                    dung_chung=not rieng)

    _can_role()
    mk = mat_khau_moi()
    doc = frappe.get_doc({
        "doctype": "User",
        "email": f"{so}@{_ten_mien()}",
        "username": so,
        "mobile_no": so,
        "first_name": e.employee_name or so,
        "enabled": 1,
        # Không đặt user_type: Frappe tự tính lúc lưu (role không vào Desk → Website User).
        "send_welcome_email": 0,
        "new_password": mk,
        "roles": [{"role": ROLE_CN}],
    })
    doc.flags.ignore_permissions = True
    doc.insert()
    _gan(e.name, doc.name)
    return _the(e, doc.name, mk, link=_cap_link(doc.name, e.name, moi=True), lien_ket=False, dung_chung=False)


def _tk_cua(employee, rieng=True):
    e = _nv(employee)
    user = e.get(F_TK)
    if not user:
        frappe.throw(_("{0} chưa có tài khoản xem lương.").format(e.employee_name))
    if not frappe.db.exists("User", user):
        frappe.throw(_("Tài khoản {0} không còn trên hệ thống — bấm Gỡ rồi tạo lại.").format(user))
    if rieng and not la_tk_rieng(user):
        frappe.throw(_("Tài khoản {0} dùng chung với chức năng khác (app sx / Desk) — mật khẩu và khoá / mở quản "
                       "ở nơi cấp tài khoản đó. Ở đây chỉ Gỡ được.").format(user))
    return e, user


@frappe.whitelist()
def cap_lai(employee):
    """Mật khẩu mới + LINK / QR mới cho tài khoản riêng của app + đăng xuất mọi máy đang dùng (mất thẻ / quên mật
    khẩu): QR trên thẻ cũ cũng là chìa khoá nên đổi cùng lúc."""
    guard_quan_ly()
    e, user = _tk_cua(employee)
    mk = mat_khau_moi()
    doc = frappe.get_doc("User", user)
    doc.new_password = mk
    doc.flags.ignore_permissions = True
    doc.save()
    _dang_xuat_het(user)
    return _the(e, user, mk, link=_cap_link(user, e.name, moi=True), lien_ket=False, dung_chung=False)


def _tk_link(employee):
    """(hồ sơ, tài khoản) được có link một chạm — chỉ tài khoản riêng của app."""
    e, user = _tk_cua(employee, rieng=False)
    if not la_tk_rieng(user):
        frappe.throw(_("Tài khoản {0} dùng chung với chức năng khác (app sx / Desk) — không cấp link đăng nhập một "
                       "chạm (ai cầm link sẽ vào được cả chức năng đó). Người này đăng nhập bằng mật khẩu đang dùng."
                       ).format(user))
    return e, user


def _link_hoac_bao(e, user, moi):
    lk = _cap_link(user, e.name, moi=moi)
    if not lk:
        frappe.throw(_("Site chưa có bảng NS Ma Dang Nhap — chạy bench --site … migrate rồi bench restart."))
    return _the(e, user, None, link=lk, lien_ket=False, dung_chung=False)


@frappe.whitelist()
def link(employee):
    """Link đăng nhập một chạm của một công nhân (chép gửi Zalo / hiện QR cho quét). Đã có thì trả ĐÚNG link cũ —
    thẻ đã in, tin đã gửi vẫn dùng được; chưa có thì tạo."""
    guard_quan_ly()
    e, user = _tk_link(employee)
    return _link_hoac_bao(e, user, moi=False)


@frappe.whitelist()
def doi_link(employee):
    """Đổi link (gửi nhầm người / lộ link): link + QR cũ hết dùng ngay VÀ đăng xuất mọi máy đang dùng tài khoản này —
    người nhận nhầm đã bấm link cũ cũng bị đá ra (phiên Frappe sống tới hết hạn nếu không đăng xuất). Công nhân bấm
    link mới là vào lại. Mật khẩu giữ nguyên."""
    guard_quan_ly()
    e, user = _tk_link(employee)
    out = _link_hoac_bao(e, user, moi=True)
    _dang_xuat_het(user)
    return out


@frappe.whitelist()
def khoa(employee, khoa=1):
    """Khoá (khoa=1) / mở (khoa=0) tài khoản riêng của app. Khoá thì đăng xuất luôn mọi máy — Frappe không tự cắt
    phiên đang mở của tài khoản vừa bị khoá."""
    guard_quan_ly()
    _e, user = _tk_cua(employee)
    khoa = cint(khoa)
    _dat_bat(user, 0 if khoa else 1)
    return {"employee": employee, "user": user, "bat": not khoa}


@frappe.whitelist()
def go(employee):
    """Gỡ liên kết tài khoản ↔ hồ sơ: người đó hết xem được phiếu lương của hồ sơ này ngay lập tức.
    Tài khoản riêng của app thì khoá luôn (không còn việc gì để làm); tài khoản dùng chung chỉ bỏ role NS Cong Nhan."""
    guard_quan_ly()
    e = _nv(employee)
    if not e.get(F_TK):
        return {"employee": e.name, "user": None}
    return {"employee": e.name, "user": _go_tk(e)}


def _go_tk(e):
    """Việc của nút Gỡ cho hồ sơ `e` (đang có tài khoản). Trả tài khoản vừa gỡ. Không kiểm quyền — người gọi đã guard."""
    user = e.get(F_TK)
    _gan(e.name, None)
    xoa = _dang_nhap("xoa")
    if xoa:
        xoa(user)                                                # thu hồi link / QR một chạm
    if frappe.db.exists("User", user):
        rieng = la_tk_rieng(user)
        doc = frappe.get_doc("User", user)
        if ROLE_CN in {r.role for r in doc.roles} and not rieng:
            doc.flags.ignore_permissions = True
            doc.remove_roles(ROLE_CN)
        if rieng:
            _dat_bat(user, 0)
    return user
