"""Link / QR đăng nhập MỘT CHẠM (ns/api/dang_nhap.py + phần link của ns/api/tai_khoan.py + www/vaoluong.py).

Là CHÌA KHOÁ không cần mật khẩu — sai là ai cầm link cũng vào. Canh:
  · mã ngẫu nhiên đủ dài, lưu MÃ HOÁ (doc chỉ còn *****; tra bằng SHA-256) — không có bản rõ nào trong DB;
  · link ổn định (chép lại được, thẻ đã in vẫn dùng) — đổi link / cấp lại mật khẩu → link cũ chết NGAY;
  · CHỈ tài khoản riêng của app: tài khoản dùng chung (app sx / Desk) không bao giờ có link; được thêm role sau khi
    cấp link → link thôi dùng được; khoá → không vào; gỡ khỏi hồ sơ → thu hồi;
  · đăng nhập chỉ qua POST (allow_guest, rate limit theo IP — rộng vì cả xưởng chung một IP); trang /vaoluong không
    đọc mã; máy đang đăng nhập tài khoản KHÁC → hỏi trước, đồng ý mới bỏ phiên trên máy đó;
  · lỗi chỉ một câu chung (không lộ mã sai hay tài khoản khoá);
  · quyền: chỉ HR Manager lấy / đổi link; site chưa migrate thì tạo tài khoản vẫn chạy (lùi về QR mở trang).
Chạy: python3 scripts/test-dangnhap.py
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakefrappe as F  # noqa: E402

fr = F.cai()
M = F.nap_ns()
TK = M["tai_khoan"]
DN = M["dang_nhap"]
VL = F.nap("ns.www.vaoluong", os.path.join(F.GOC, "ns", "www", "vaoluong.py"))
DT = "NS Ma Dang Nhap"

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
    except F.Loi as e:
        return f"{type(e).__name__}: {e}"


def nap_du_lieu():
    F.don_dep()
    F.bang(DT)                                    # site đã migrate DocType NS Ma Dang Nhap
    F.them("Role", "System Manager", role_name="System Manager", desk_access=1)
    F.them("Role", "SX Vao Hop", role_name="SX Vao Hop", desk_access=0)
    F.them("Role", "HR User", role_name="HR User", desk_access=1)
    F.them_user("ql@x", ["HR Manager"], full_name="Chị Quản Lý")
    F.them_user("hr@x", ["HR User"], full_name="Anh Nhân Sự")
    F.them_user("0911111111@sx.local", ["SX Vao Hop"], username="0911111111", mobile_no="0911111111",
                full_name="Phạm QC")                                         # QC có tài khoản app sx
    F.them("Employee", "HR-EMP-1", employee_name="Nguyễn Thị An", status="Active", cell_number="0912345678")
    F.them("Employee", "HR-EMP-2", employee_name="Phạm QC", status="Active", cell_number="0911111111")
    F.them("Employee", "HR-EMP-3", employee_name="Lê Cường", status="Active", cell_number="0933333333")


def ma_cua(link):
    return link.split("?k=", 1)[1]


def vao_nhu(user, k, doi=0):
    """Một lượt POST /api/method/ns.api.dang_nhap.vao từ máy đang đăng nhập `user` (Guest = chưa đăng nhập)."""
    F.NGUOI["u"] = user
    F.DA_VAO.clear()
    try:
        return DN.vao(k=k, doi=doi), None
    except F.Loi as e:
        return None, e


nap_du_lieu()
F.dang_nhap("ql@x")

print("-- cấp link khi tạo tài khoản --")
r = TK.tao("HR-EMP-1", "0912345678")
user = r["user"]
k1 = ma_cua(r["link"] or "?k=")
kiem("tạo tài khoản → có link /vaoluong?k=<mã>, QR trên thẻ / màn = CHÍNH link đó (quét là vào)",
     r["link"].startswith("https://a.example.vn/vaoluong?k=") and r["url_qr"] == r["link"], json.dumps(r)[:300])
kiem("mã 24 ký tự url-safe (144 bit — đoán mò không nổi)", len(k1) == 24
     and all(c.isalnum() or c in "-_" for c in k1), k1)
kiem("… vẫn kèm địa chỉ ngắn + SĐT + mật khẩu (đăng nhập tay khi không quét được)",
     r["url"] == "https://a.example.vn/phieuluong" and r["sdt"] == "0912345678" and len(r["mat_khau"] or "") == 8)
rec = F.bang(DT).get(user) or {}
kiem("lưu MÃ HOÁ: doc chỉ còn *****, mã thật ở __Auth, tra bằng SHA-256",
     rec.get("ma") == "*" * 24 and F.AUTH.get((DT, user, "ma")) == k1
     and rec.get("ma_bam") == hashlib.sha256(k1.encode()).hexdigest() and rec.get("employee") == "HR-EMP-1", str(rec))
kiem("không bảng nào (ngoài __Auth) chứa mã ở dạng rõ", k1 not in json.dumps(F.DB, default=str))
kiem("tạo xong: không ai bị đăng nhập hộ", F.DA_VAO == [] and F.NGUOI["u"] == "ql@x")

print("\n-- chép lại / đổi link --")
l2 = TK.link("HR-EMP-1")
kiem("Lấy link lần nữa → ĐÚNG link cũ (thẻ đã in, tin Zalo đã gửi vẫn dùng được)", l2["link"] == r["link"]
     and not l2["link_moi"] and l2["bat"] and l2["mat_khau"] is None, json.dumps(l2)[:200])
vao_nhu("Guest", k1)                                   # người nhận nhầm đã bấm link → đang có phiên
F.dang_nhap("ql@x")
F.DA_DANG_XUAT.clear()
d = TK.doi_link("HR-EMP-1")
k2 = ma_cua(d["link"])
kiem("Đổi link → mã mới", k2 != k1 and d["link_moi"] and d["url_qr"] == d["link"])
kiem("… và đăng xuất MỌI máy của tài khoản (người nhận nhầm đã bấm link cũ bị đá ra)", F.DA_DANG_XUAT == [(user, True)]
     and F.PHIEN.get(user) == 0, str(F.DA_DANG_XUAT))
kq, e = vao_nhu("Guest", k1)
kiem("… link CŨ hết dùng ngay (một câu chung, không đăng nhập)", isinstance(e, F.AuthenticationError)
     and "không còn dùng được" in str(e) and F.DA_VAO == [], str(e))

print("\n-- công nhân bấm link --")
kq, e = vao_nhu("Guest", k2)
kiem("máy chưa đăng nhập: vào thẳng tài khoản của link → /phieuluong", e is None and kq == {"ok": True, "chuyen":
     "/phieuluong"} and F.DA_VAO == [user] and F.NGUOI["u"] == user, f"{kq} {e} {F.DA_VAO}")
kiem("… ghi số lần + lần cuối dùng (phòng nhân sự xem link đã được dùng chưa)",
     F.bang(DT)[user]["so_lan"] == 1 and str(F.bang(DT)[user]["lan_cuoi"]).startswith("2026-11-10"))
kq, e = vao_nhu(user, k2)
kiem("bấm lại khi đang đăng nhập đúng người: chuyển thẳng, không tạo phiên mới", kq == {"ok": True, "chuyen":
     "/phieuluong"} and F.DA_VAO == [])
F.XOA_PHIEN.clear()
kq, e = vao_nhu("hr@x", k2)
kiem("máy đang đăng nhập tài khoản KHÁC: KHÔNG đổi ngay — hỏi lại, kèm tên hai bên", e is None and kq.get("can_doi")
     and kq["dang_dung"] == "Anh Nhân Sự" and kq["ten"] == "Nguyễn Thị An" and F.DA_VAO == []
     and F.NGUOI["u"] == "hr@x" and F.XOA_PHIEN == [], str(kq))
kq, e = vao_nhu("hr@x", k2, doi=1)
kiem("… đồng ý (doi=1): bỏ ĐÚNG phiên trên máy này của tài khoản cũ rồi vào",
     kq == {"ok": True, "chuyen": "/phieuluong"} and F.XOA_PHIEN and F.XOA_PHIEN[0][:2] == ("sid-hr@x", "hr@x")
     and F.DA_VAO == [user], f"{kq} {F.XOA_PHIEN}")
for sai in ("", None, "x" * 24, k2 + "x", k2[:-1], "x" * 500, rec.get("ma_bam")):
    kq, e = vao_nhu("Guest", sai)
    if not (isinstance(e, F.AuthenticationError) and F.DA_VAO == []):
        kiem(f"mã sai {str(sai)[:30]!r} bị chặn", False, f"{kq} {e}")
        break
else:
    kiem("mã sai / rỗng / thiếu một ký tự / thừa / quá dài / đưa chính chuỗi băm → chặn, không đăng nhập", True)

print("\n-- điều kiện kiểm LẠI lúc đăng nhập --")
F.dang_nhap("ql@x")
TK.khoa("HR-EMP-1", 1)
_kq, e = vao_nhu("Guest", k2)
kiem("tài khoản bị khoá → link không vào (cùng câu chung)", isinstance(e, F.AuthenticationError)
     and "không còn dùng được" in str(e))
F.dang_nhap("ql@x")
TK.khoa("HR-EMP-1", 0)
kq, e = vao_nhu("Guest", k2)
kiem("mở khoá → link cũ dùng lại được (không phải phát lại)", e is None and kq["ok"])
F.bang("User")[user]["roles"].append({"role": "HR User"})                # ai đó cấp thêm quyền Desk sau này
kq, e = vao_nhu("Guest", k2)
kiem("tài khoản được thêm role khác (không còn là tài khoản riêng của app) → link THÔI dùng được",
     isinstance(e, F.AuthenticationError) and F.DA_VAO == [], str(kq))
F.dang_nhap("ql@x")
kiem("… và không lấy / đổi link được nữa", "dùng chung" in (loi(lambda: TK.link("HR-EMP-1")) or "")
     and "dùng chung" in (loi(lambda: TK.doi_link("HR-EMP-1")) or ""))
F.bang("User")[user]["roles"] = [x for x in F.bang("User")[user]["roles"] if x["role"] != "HR User"]
F.bang("Employee")["HR-EMP-1"]["ns_tai_khoan"] = None                     # hồ sơ bị gỡ tài khoản bằng tay
kq, e = vao_nhu("Guest", k2)
kiem("tài khoản không còn gắn hồ sơ nhân viên nào → link không vào", isinstance(e, F.AuthenticationError))
F.bang("Employee")["HR-EMP-1"]["ns_tai_khoan"] = user

print("\n-- cấp lại mật khẩu / gỡ --")
F.dang_nhap("ql@x")
c = TK.cap_lai("HR-EMP-1")
k3 = ma_cua(c["link"])
kiem("Cấp lại mật khẩu (mất thẻ) → đổi luôn link: QR trên thẻ cũ chết, QR thẻ mới vào được",
     k3 not in (k1, k2) and isinstance(vao_nhu("Guest", k2)[1], F.AuthenticationError)
     and vao_nhu("Guest", k3)[0] == {"ok": True, "chuyen": "/phieuluong"} and c["mat_khau"])
F.dang_nhap("ql@x")
TK.go("HR-EMP-1")
kiem("Gỡ tài khoản khỏi hồ sơ → xoá bản ghi link + mã ở __Auth; link không vào",
     user not in F.bang(DT) and (DT, user, "ma") not in F.AUTH and isinstance(vao_nhu("Guest", k3)[1],
                                                                              F.AuthenticationError))

print("\n-- tài khoản dùng chung (QC có tài khoản app sx) --")
F.dang_nhap("ql@x")
q = TK.tao("HR-EMP-2", "0911111111", 1)
kiem("gắn tài khoản dùng chung → KHÔNG có link; QR lùi về /phieuluong?the=<mã NV> (đăng nhập bằng mật khẩu)",
     q["link"] is None and q["url_qr"] == "https://a.example.vn/phieuluong?the=HR-EMP-2" and q["dung_chung"]
     and "0911111111@sx.local" not in F.bang(DT), json.dumps(q)[:200])
kiem("… lấy link cho tài khoản dùng chung → chặn, nói rõ lý do", "dùng chung" in (loi(lambda: TK.link("HR-EMP-2")) or ""))
kiem("… kể cả gọi thẳng hàm cấp (người sau quên kiểm) → không cấp", DN.cap("0911111111@sx.local", "HR-EMP-2") is None
     and not F.bang(DT))

print("\n-- quyền --")
F.dang_nhap("ql@x")
TK.tao("HR-EMP-1", "0912345678", 1)                                      # gắn lại An
F.dang_nhap("hr@x")
kiem("HR User (không phải quản lý) không lấy / đổi được link", "PermissionError" in (loi(lambda: TK.link("HR-EMP-1")) or "")
     and "PermissionError" in (loi(lambda: TK.doi_link("HR-EMP-1")) or ""))
F.dang_nhap("Guest")
kiem("Guest không lấy được link", "PermissionError" in (loi(lambda: TK.link("HR-EMP-1")) or ""))
kiem("vao: allow_guest, CHỈ POST (không đăng nhập bằng GET — Zalo mở link để xem trước)",
     DN.vao.whitelist == {"allow_guest": True, "methods": ["POST"]}, str(getattr(DN.vao, "whitelist", None)))
rl = getattr(DN.vao, "rate_limit", None) or {}
kiem("… giới hạn lượt theo IP, đủ rộng cho cả xưởng chung một IP (≥ 100 lượt / ≤ 1 giờ)",
     rl.get("ip_based") is True and rl.get("limit", 0) >= 100 and rl.get("seconds", 1e9) <= 3600, str(rl))
F.LUOT.clear()
dem = 0
for _i in range(rl.get("limit", 0) + 5):
    _kq, e = vao_nhu("Guest", "sai")
    if isinstance(e, F.TooManyRequestsError):
        break
    dem += 1
kiem("… quá hạn mức → TooManyRequests (gõ dồn mã bị chặn)", dem == rl.get("limit"), str(dem))
F.LUOT.clear()

print("\n-- mã mất / site chưa migrate --")
F.dang_nhap("ql@x")
cu = TK.link("HR-EMP-1")["link"]
F.AUTH.pop((DT, F.bang("Employee")["HR-EMP-1"]["ns_tai_khoan"], "ma"))   # vd. đổi encryption_key của site
moi = TK.link("HR-EMP-1")
kiem("mã ở __Auth mất (không giải mã được) → tự cấp mã mới, không vỡ", moi["link"] != cu and moi["link_moi"])
del F.DB[DT]
F.dang_nhap("ql@x")
z = TK.tao("HR-EMP-3", "0933333333")
kiem("site CHƯA migrate (chưa có bảng): tạo tài khoản vẫn chạy, không link, QR mở trang",
     z["link"] is None and z["url_qr"] == "https://a.example.vn/phieuluong?the=HR-EMP-3" and z["mat_khau"])
kiem("… lấy link → báo chạy migrate", "migrate" in (loi(lambda: TK.link("HR-EMP-3")) or ""))
kiem("… bấm link → câu chung, không lỗi máy chủ", isinstance(vao_nhu("Guest", k3)[1], F.AuthenticationError))

print("\n-- trang /vaoluong --")
ctx = F.Doc()
F.NGUOI["u"] = "Guest"
fr.form_dict = F.Doc(k="abc")
VL.get_context(ctx)
kiem("trang không đọc mã, không đăng nhập (Zalo mở link để xem trước)", F.DA_VAO == [] and ctx.no_cache == 1
     and VL.no_cache == 1 and ctx.csrf_token == "")
ctx = F.Doc()
F.NGUOI["u"] = "hr@x"
VL.get_context(ctx)
kiem("máy đang đăng nhập: trang mang CSRF token của phiên (để POST đổi tài khoản)", ctx.csrf_token == "csrf-test")
html = open(os.path.join(F.GOC, "ns", "www", "vaoluong.html"), encoding="utf-8").read()
kiem("trang tự chứa: không kế thừa web.html, không tải gì từ máy chủ khác, referrer no-referrer",
     "{% extends" not in html and "</body>" in html and '<meta name="referrer" content="no-referrer">' in html
     and not [x for x in __import__("re").findall(r'(?:src|href)="(https?:[^"]+)"', html)])
kiem("đầu trang chung chung (ô xem trước trong khung chat không lộ tên / số)",
     "{{" not in html.split("</head>")[0])

print("DANGNHAP-OK" if not hong else f"DANGNHAP: {hong} HỎNG")
sys.exit(1 if hong else 0)
