"""Đăng nhập MỘT CHẠM bằng link / mã QR — công nhân không phải gõ số điện thoại + mật khẩu.

Link có dạng https://<site>/vaoluong?k=<mã>: phòng nhân sự chép gửi Zalo, hoặc in thành QR trên thẻ / hiện QR trên màn
lúc tạo tài khoản. Công nhân bấm / quét → vào thẳng /phieuluong của chính mình.

═══ AN TOÀN ═══
  · Mã 24 ký tự ngẫu nhiên (secrets.token_urlsafe(18) = 144 bit) — đoán mò không nổi. Lưu MÃ HOÁ (ô Password của
    DocType NS Ma Dang Nhap → bảng __Auth) để phòng nhân sự chép lại link cũ khi công nhân xin; tra bằng SHA-256
    (`ma_bam`, unique) — không có cách tra theo ô mã hoá.
  · CHỈ tài khoản RIÊNG của app (mọi role ⊆ {NS Cong Nhan}, không Desk) mới có link. Tài khoản dùng chung (QC đã có
    tài khoản app sx, nhân viên văn phòng có Desk…) KHÔNG BAO GIỜ có: link một chạm mở được tài khoản có quyền rộng
    thì ai cầm link cũng vào được Desk. Kiểm lại LÚC ĐĂNG NHẬP (role có thể được thêm sau khi cấp link).
  · Lúc đăng nhập kiểm lại đủ: mã khớp, tài khoản đang bật, vẫn là tài khoản riêng, vẫn gắn đúng hồ sơ nhân viên
    (Employee.ns_tai_khoan). Sai bất cứ điều gì → MỘT câu chung, không nói sai chỗ nào.
  · KHÔNG đăng nhập bằng GET. Zalo (và mọi app chat) tự mở link để làm ô xem trước; trang /vaoluong chỉ là khung,
    JavaScript trên máy công nhân mới POST mã về `vao`. Máy đang đăng nhập tài khoản KHÁC → hỏi trước khi đổi (phòng
    nhân sự bấm thử link trên máy mình không bị văng khỏi tài khoản của mình).
  · Gửi nhầm người / lộ link → "Đổi link": link / QR cũ hết dùng ngay + đăng xuất mọi máy của tài khoản (người nhận
    nhầm đã bấm cũng bị đá ra). Mất thẻ → Cấp lại mật khẩu (đổi cả mật khẩu lẫn link). Khoá tài khoản → link không vào
    được; Gỡ tài khoản khỏi hồ sơ → xoá luôn link.
  · Giới hạn lượt thử theo IP (rate_limit) chỉ để chặn gõ dồn — cả xưởng dùng chung một IP Wi-Fi nên để rộng.
Đăng nhập xong là phiên Frappe bình thường (hết hạn theo System Settings → Session Expiry); hết phiên thì bấm lại
link. Nút "Đổi mật khẩu" trên trang phiếu lương không ảnh hưởng link.
"""
import hashlib
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, get_url, now_datetime
from frappe.utils.password import get_decrypted_password

DT = "NS Ma Dang Nhap"
TRANG_VAO = "/vaoluong"
TRANG_CN = "/phieuluong"
F_TK = "ns_tai_khoan"


def _bam(ma):
    return hashlib.sha256(str(ma).encode("utf-8")).hexdigest()


def co_bang():
    """Site đã migrate DocType NS Ma Dang Nhap chưa (chưa thì mọi chỗ dùng link lùi về đăng nhập bằng mật khẩu)."""
    return bool(frappe.db.table_exists(DT))


def dia_chi(ma):
    return get_url(f"{TRANG_VAO}?k={ma}")


def _la_tk_rieng(user):
    # Lấy lúc cần (xem ns.api.tai_khoan._cong_nhan: tiến trình chưa restart sau git pull)
    from ns.api.tai_khoan import la_tk_rieng

    return la_tk_rieng(user)


# ─────────────────────────────────────────── cấp / đổi / thu hồi (người gọi đã kiểm quyền) ──


def cap(user, employee, moi=False):
    """Link đăng nhập của `user` (đang gắn với hồ sơ `employee`): {link, moi, lan_cuoi, so_lan} hoặc None.

    Đã có mã và không đòi mới → trả lại ĐÚNG link cũ (thẻ đã in, tin Zalo đã gửi vẫn dùng được). `moi=True` (đổi link,
    cấp lại mật khẩu, gắn tài khoản cho hồ sơ khác) → mã mới, mã cũ hết dùng ngay.
    None khi site chưa migrate DocType hoặc tài khoản KHÔNG phải tài khoản riêng của app (không bao giờ cấp link cho
    tài khoản dùng chung). Người gọi (ns.api.tai_khoan) đã kiểm quyền quản lý nhân sự."""
    if not co_bang() or not user or not _la_tk_rieng(user):
        return None
    if frappe.db.exists(DT, user):
        doc = frappe.get_doc(DT, user)
        ma = None if moi else get_decrypted_password(DT, user, "ma", raise_exception=False)
    else:
        doc = frappe.new_doc(DT)
        doc.user = user
        ma = None
    moi = not ma      # chưa có / đòi mã mới / mã ở __Auth mất (đổi encryption_key của site…) → cấp mới
    if moi:
        ma = secrets.token_urlsafe(18)
        doc.ma = ma
        doc.ma_bam = _bam(ma)
        doc.so_lan = 0
        doc.lan_cuoi = None
    if moi or doc.employee != employee:
        doc.employee = employee
        doc.flags.ignore_permissions = True
        if doc.is_new():
            doc.insert()
        else:
            doc.save()
    return {"link": dia_chi(ma), "moi": bool(moi), "lan_cuoi": str(doc.lan_cuoi) if doc.lan_cuoi else None,
            "so_lan": cint(doc.so_lan)}


def xoa(user):
    """Thu hồi link của `user` (gỡ tài khoản khỏi hồ sơ)."""
    if user and co_bang() and frappe.db.exists(DT, user):
        frappe.delete_doc(DT, user, ignore_permissions=True, force=True)


# ─────────────────────────────────────────────────────────────── đăng nhập ──

LOI_CHUNG = "Link đăng nhập này không còn dùng được (đã đổi link, hoặc tài khoản đang khoá). Hãy xin phòng nhân sự link mới."


def tim(k):
    """(user, employee) của mã — hoặc throw MỘT câu chung (người cầm link lạ không dò được mã sai hay tài khoản
    khoá). Kiểm lại đủ điều kiện lúc dùng, không tin lúc cấp."""
    ma = str(k or "").strip()
    rec = None
    if ma and len(ma) <= 100 and co_bang():
        rec = frappe.db.get_value(DT, {"ma_bam": _bam(ma)}, ["name", "user"], as_dict=True)
    user = rec.user if rec else None
    emp = frappe.db.get_value("Employee", {F_TK: user}, "name") if user else None
    if not (user and emp and cint(frappe.db.get_value("User", user, "enabled")) and _la_tk_rieng(user)):
        frappe.throw(_(LOI_CHUNG), frappe.AuthenticationError)
    return user, emp


def _ten(user):
    return frappe.db.get_value("User", user, "full_name") or user


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=120, seconds=600)
def vao(k=None, doi=0):
    """Công nhân mở link → trang /vaoluong POST mã về đây.

    Trả {ok, chuyen} (đã đăng nhập, sang trang phiếu lương) hoặc {can_doi, dang_dung, ten} — máy đang đăng nhập tài
    khoản KHÁC: trang hỏi lại, đồng ý thì gọi lại với doi=1 (đăng xuất tài khoản đang dùng trên máy này rồi vào)."""
    user, emp = tim(k)
    hien = frappe.session.user
    if hien == user:
        return {"ok": True, "chuyen": TRANG_CN}
    if hien and hien != "Guest":
        if not cint(doi):
            return {"can_doi": True, "dang_dung": _ten(hien),
                    "ten": frappe.db.get_value("Employee", emp, "employee_name") or _ten(user)}
        # Chỉ bỏ PHIÊN TRÊN MÁY NÀY của tài khoản đang dùng (không đăng xuất máy khác của họ)
        from frappe.sessions import delete_session

        delete_session(frappe.session.sid, hien, reason="Đổi sang tài khoản xem lương bằng link đăng nhập")
    frappe.local.login_manager.login_as(user)
    frappe.db.set_value(DT, user, {"lan_cuoi": now_datetime(),
                                   "so_lan": cint(frappe.db.get_value(DT, user, "so_lan")) + 1},
                        update_modified=False)
    return {"ok": True, "chuyen": TRANG_CN}
