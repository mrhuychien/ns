"""/ns và /phieuluong trên iPhone cũ — phần không cần trình duyệt (phần mở trang thật ở scripts/test-maycu.mjs).

Thay cho test-importmap.py: app không còn import map (iPhone dưới iOS 16.4 không hiểu, nên cập nhật xong máy đó vẫn chạy tệp
cũ trong bộ nhớ đệm).

A. CSS và JS không dùng thứ iOS 13.4 – 15 chưa hiểu mà thiếu là hỏng: `inset` (14.5) thì hộp thoại văng khỏi màn; một bộ chọn
   lạ trong danh sách thì trình duyệt bỏ cả luật; `gap` của khung flex (14.5) thì các ô dính liền nhau; `overflow-wrap:
   anywhere` (15.4) thì mã dài tràn khỏi ô. Soát cả <style> của trang in, của thẻ đăng nhập.
B. Phiên bản nằm trong đường dẫn: import nào cũng tương đối và trỏ tới tệp có thật, không import nào mang ?v= (sinh ra bản thứ
   hai của cùng một module), trang chỉ nạp tệp qua asset_base; mỗi màn khai trong shell.js có đúng một tệp. Trang công nhân
   chạy từ iOS 11.3: mã nó nạp không có cú pháp mới hơn, câu báo "máy quá cũ" của mỗi trang nói đúng số của trang đó.
C. ns/asset_renderer.py: nội dung, kiểu tệp, thời hạn giữ, 304, 404; phiên bản đổi khi và chỉ khi nội dung đổi; danh sách hook
   trong Redis còn của bản trước thì tự bỏ.
D. get_context thật của www/ns.py, www/phieuluong.py đưa đúng asset_base; dấu bản của trang khớp BUILD của tệp vào.

Chạy: python3 scripts/test-maycu.py
"""
import os
import re
import shutil
import sys
import tempfile

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(GOC, "scripts"))
import asset_gia  # noqa: E402
import fakefrappe as F  # noqa: E402

PUB, WWW = os.path.join(GOC, "ns", "public", "ns"), os.path.join(GOC, "ns", "www")
hong = 0


def kiem(ten, dk, ct=""):
    global hong
    if not dk:
        hong += 1
    print(f"  {'ok  ' if dk else 'HỎNG'} {ten}{(' — ' + str(ct)[:1200]) if ct and not dk else ''}")


def khong_co(ten, ds, them=True):
    """Đạt khi `ds` rỗng (và `them` đúng); không thì in vài mục đầu."""
    kiem(ten, not ds and them, f"{len(ds)} chỗ: " + " · ".join(map(str, ds[:8])))


def doc(tep):
    with open(tep, encoding="utf-8") as f:
        return f.read()


def ds_tep(*duoi):
    return sorted(os.path.join(d, t) for d, _con, ten in os.walk(PUB) for t in ten if t.endswith(duoi))


def ten(tep):
    return os.path.relpath(tep, PUB if tep.startswith(PUB) else WWW)


def bo_ghi_chu(s, js=False):
    """Bỏ lời ghi. JS: `//` ngay sau dấu hai chấm là địa chỉ web, không phải lời ghi."""
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"(?<![:\"'`])//[^\n]*", "", s) if js else s


def luat_css(css):
    """[(các @… bao ngoài, bộ chọn, {thuộc tính: giá trị cuối}, [(thuộc tính, giá trị)])]"""
    ra, ngan = [], []
    for m in re.finditer(r"([^{}]*)([{}])", bo_ghi_chu(css)):
        if m[2] == "{":
            ngan.append(m[1].split(";")[-1].strip())
            continue
        bo_chon = ngan.pop()
        khai = [(k, v.strip()) for k, v in re.findall(r"([\w-]+)\s*:((?:[^;()]|\([^()]*(?:\([^()]*\)[^()]*)*\))+)", m[1])]
        if khai:
            ra.append((list(ngan), " ".join(bo_chon.split()), dict(khai), khai))
    return ra


def tach(bo_chon):
    """Danh sách bộ chọn, cắt ở dấu phẩy ngoài ngoặc."""
    return [x.strip() for x in re.split(r",(?![^(]*\))", bo_chon)]


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("-- A. CSS, JS: không dùng thứ iPhone cũ chưa hiểu --")
CSS, JS = ds_tep(".css"), [t for t in ds_tep(".js") if "/vendor/" not in t]
HTML = sorted(os.path.join(WWW, t) for t in os.listdir(WWW) if t.endswith(".html"))
kiem("có đủ tệp để soát", len(CSS) == 1 and len(JS) >= 18 and len(HTML) == 4, f"{len(CSS)} CSS, {len(JS)} JS, {len(HTML)} trang")
INSET = r"(?<![\w-])inset(?:-(?:inline|block)(?:-(?:start|end))?)?\s*:|\.style\.inset"
khong_co("không nơi nào dùng inset: viết top / right / bottom / left",
         [f"{ten(t)}: {m[0]}" for t in CSS + JS + HTML for m in re.finditer(INSET, bo_ghi_chu(doc(t), t.endswith(".js")))])
kiem("… phép này nhận ra inset thật, bỏ qua env(safe-area-inset-…), box-shadow: inset", re.search(INSET, ".a{inset:0}") is not None
     and not re.search(INSET, "padding: env(safe-area-inset-bottom, 0px); box-shadow: inset 0 1px #fff"))

# Trang in, trang link đăng nhập và thẻ đăng nhập (lib/inthe.js) mang CSS của riêng nó trong <style>
NGUON = {ten(t): doc(t) for t in CSS}
NGUON.update({ten(t): "\n".join(khoi) for t in HTML + JS for khoi in [re.findall(r"<style>(.*?)</style>", doc(t), re.S)] if khoi})
LUAT = [(t, *x) for t, s in NGUON.items() for x in luat_css(s)]
kiem("đọc được các luật CSS, cả phần nằm trong trang", len(LUAT) > 400 and set(NGUON) == {"shell.css", "inphieuluong.html", "vaoluong.html", "lib/inthe.js"},
     f"{len(LUAT)} luật, {sorted(NGUON)}")
khong_co("không bộ chọn nào dùng :is() / :where() (iOS dưới 14 bỏ cả luật)", [f"{t}: {b}" for t, _bao, b, _d, _k in LUAT if re.search(r":(?:is|where)\(", b)])
RIENG = r":(?:has\(|focus-visible|fullscreen|modal)"
khong_co(":has(), :focus-visible đứng ở luật riêng, không kéo bộ chọn thường mất theo",
         [f"{t}: {b}" for t, _bao, b, _d, _k in LUAT if len({bool(re.search(RIENG, x)) for x in tach(b)}) > 1])
DON_VI = r"\d(?:[dsl]v[hw]|cq(?:w|h|i|b|min|max))\b"
khong_co("dvh, cqi …: ngay trước đó có dòng cùng thuộc tính viết bằng đơn vị cũ",
         [f"{t}: {b} {{ {k}: {v} }}" for t, _bao, b, _d, khai in LUAT for i, (k, v) in enumerate(khai)
          if re.search(DON_VI, v) and not any(k2 == k and not re.search(DON_VI, v2) for k2, v2 in khai[:i])])

CO = {"px": 1, "rem": 16, "em": 16, "mm": 3.78, "pt": 1.33}


def px(gia_tri):
    """gap → khe rộng nhất, đổi ra px."""
    return max([float(so) * CO[dv] for so, dv in re.findall(r"([\d.]+)(px|rem|em|mm|pt)", gia_tri)] or [0])


NGOAI = [x for x in LUAT if not any("@supports not" in b for b in x[1])]


def thay_the(dieu_kien):
    """{(nguồn, bộ chọn)} nằm trong @supports not (dieu_kien) — trang in không nạp shell.css nên phải có phần của riêng nó."""
    return {(t, x) for t, bao, b, _d, _k in LUAT if f"@supports not ({dieu_kien})" in bao for x in tach(b)}


MOT_O = {".ns-btn"}                    # chỉ chứa đúng một câu chữ: gap của nó không bao giờ dùng tới
FLEX = {(t, x) for t, _bao, b, d, _k in NGOAI if re.fullmatch(r"(?:inline-)?flex", d.get("display", "")) for x in tach(b)}
LUOI = {(t, x) for t, _bao, b, d, _k in NGOAI if d.get("display", "").endswith("grid") for x in tach(b)} - FLEX
thay = thay_the("margin-inline: 0")
# ".ns-app .ns-luong-chk" cũng là .ns-luong-chk: lề thay thế viết cho phần cuối của bộ chọn là đủ
goc = {(t, y.replace(" > ", " ")) for t, y in thay}
khong_co(f"khung flex nào có gap từ 4px cũng có lề thay thế trong @supports not (margin-inline: 0) của chính nơi đó — {len(thay)} bộ chọn",
         [f"{t}: {x} (gap {d['gap']})" for t, _bao, b, d, _k in NGOAI if px(d.get("gap", "0")) >= 4 for x in tach(b)
          if x not in MOT_O and not {(t, x), (t, x.split()[-1])} & LUOI
          and not any(t == t2 and y.startswith(f"{z} ") for t2, y in goc for z in {x.replace(" > ", " "), x.split()[-1]})], len(thay) > 90)
can = {(t, x) for t, _bao, b, d, _k in NGOAI if "anywhere" in d.get("overflow-wrap", "") for x in tach(b)}
khong_co(f"{len(can)} nơi dùng overflow-wrap: anywhere đều có phần thay thế trong @supports not (overflow-wrap: anywhere)",
         sorted(can - thay_the("overflow-wrap: anywhere")), len(can) >= 4)
khong_co("không ô nào trông vào aspect-ratio (15.0)", [f"{t}: {b}" for t, _bao, b, d, _k in NGOAI if "aspect-ratio" in d])
khong_co("JS và trang không viết thẳng khung flex có gap (viết ở CSS thì mới có lề thay thế)",
         [f"{ten(t)}: {m[0][:90]}" for t in JS + HTML for m in re.finditer(r"""style="[^"]*flex[^"]*"|cssText\s*=[^;]*flex[^;]*""", doc(t)) if re.search(r"(?<![\w-])gap:", m[0])])

JS_CAM = {  # cú pháp thì cả tệp không chạy, hàm thì hỏng giữa chừng
    "??= ||= &&= (14.0)": r"\?\?=|\|\|=|&&=",
    "await ngoài hàm (15.0)": r"(?m)^(?:(?:export )?(?:const|let|var) [^=\n]+= *)?await\b",
    "thuộc tính lớp (14.5), thành phần riêng của lớp, khối static (15.0, 16.4)": r"\bthis\.#\w|\bstatic\s*\{|\bstatic\s+\w+\s*[=;]",
    "nhìn lùi trong biểu thức chính quy (16.4)": r"\(\?<[=!]",
    ".at(), .findLast() (15.4), .toSorted() … (16.0)": r"\.(?:at|findLast|findLastIndex|toSorted|toReversed|toSpliced)\(",
    "Object.hasOwn, structuredClone, randomUUID (15.4), AbortSignal.timeout (16.0)": r"\bObject\.hasOwn\(|\bstructuredClone\(|\brandomUUID\(|\bAbortSignal\.(?:timeout|any)\(",
    "arrayBuffer() / text() thẳng trên tệp, replaceChildren (14.0)": r"\b(?:tep|file|blob|f)\.(?:arrayBuffer|text|stream)\(|\.replaceChildren\(",
    "focus({ preventScroll }) (15.5)": r"\bpreventScroll\b",
}
for nhan, mau in JS_CAM.items():
    khong_co(f"JS không dùng {nhan}", [f"{ten(t)}: {m[0]}" for t in JS for m in re.finditer(mau, bo_ghi_chu(doc(t), True))])
# scrollIntoView({ block: 'center' }) (14.0) và scroll-margin-top (14.5): hai nơi dùng tự lùi lại khi đích nằm khuất, test-maycu.mjs đo
cuon = {ten(t): n for t in JS for n in [len(re.findall(r"\.scrollIntoView\(", doc(t)))] if n}
kiem("chỉ hai nơi gọi scrollIntoView, cả hai có phần tự lùi cho máy cũ", cuon == {"components/phieu_luong.js": 1, "views/ho_so.js": 1}, str(cuon))

# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("-- B. Phiên bản nằm trong đường dẫn, không cần import map --")
TINH = r"""(?m)^[ \t]*(?:import|export)\b[^'"`;()]*?\bfrom\s*['"]([^'"]+)['"]|^[ \t]*import\s*['"]([^'"]+)['"]"""
DONG = r"""\bimport\(\s*(.*?)\)"""


def toi(t, x):
    return os.path.normpath(os.path.join(os.path.dirname(t), x))


def nap_tinh(t):
    return [m[1] or m[2] for m in re.finditer(TINH, bo_ghi_chu(doc(t), True))]


tinh = [(t, x) for t in ds_tep(".js") for x in nap_tinh(t)]
khong_co(f"cả {len(tinh)} câu import tĩnh đều tương đối và trỏ tới tệp có thật",
         [f"{ten(t)}: {x}" for t, x in tinh if not (x.startswith(("./", "../")) and os.path.isfile(toi(t, x)))], len(tinh) > 50)
dong = [(t, m[1]) for t in JS for m in re.finditer(DONG, bo_ghi_chu(doc(t), True))]
khong_co(f"… {len(dong)} câu import() cũng vậy", [f"{ten(t)}: import({x})" for t, x in dong
         if not (re.fullmatch(r"""['"]\.\.?/[^'"]+['"]""", x) and os.path.isfile(toi(t, x[1:-1])))], len(dong) >= 7)
shell = doc(f"{PUB}/shell.js")
man, tren_dia = set(re.findall(r"import\('\./views/(\w+\.js)'\)", shell)), set(os.listdir(f"{PUB}/views"))
kiem("mỗi màn khai trong shell.js có đúng một tệp, không tệp mồ côi", man == tren_dia and len(man) == 6, f"{sorted(man ^ tren_dia)}")
khong_co("màn và hai tệp vào không bị import tĩnh từ đâu cả", [f"{ten(t)} → {x}" for t, x in tinh if toi(t, x).startswith((f"{PUB}/views/", f"{PUB}/shell.js", f"{PUB}/cong_nhan.js"))])
khong_co("JS không gắn ?v=, không ghi đường dẫn tuyệt đối của app: gắn là một module chạy thành hai bản",
         [ten(t) for t in JS if re.search(r"""\?v=|['"`]/assets/ns/ns/""", bo_ghi_chu(doc(t), True))])

DAU = "{{ asset_base or '/assets/ns/ns' }}"
MOI = r"\?\?|\?\.(?!\d)"                        # ?? và ?. (13.4)
MOI_HON_11 = MOI + r"|\.(?:flat|flatMap|matchAll|replaceAll)\(|\bObject\.fromEntries\(|\bPromise\.(?:allSettled|any)\(|\bglobalThis\b|\b(?:Resize|Intersection)Observer\b|\bBigInt\b"
for trang, vao, ios, thu in (("ns.html", "shell.js", "13.4", "a?.b ?? c"), ("phieuluong.html", "cong_nhan.js", "11.3", "try { a = { ...b }; } catch { }")):
    s = re.sub(r"\{#.*?#\}|<!--.*?-->", "", doc(f"{WWW}/{trang}"), flags=re.S)
    kiem(f"{trang}: không import map, nạp shell.css và {vao} qua asset_base", "importmap" not in s and s.count(DAU) == 2 and all(f'"{DAU}/{x}"' in s for x in ("shell.css", vao))
         and "/assets/ns/ns" not in s.replace(DAU, "") and "?v=" not in s)
    can, cho = set(), [f"{PUB}/{vao}"]              # mọi tệp trang này nạp tới, đi theo import tĩnh và import()
    while cho:
        t = cho.pop()
        if t not in can and os.path.isfile(t):
            can.add(t)
            cho += [toi(t, x) for x in nap_tinh(t)] + [toi(t, x[1:-1]) for t2, x in dong if t2 == t]
    dung = {ten(t): m[0] for t in can for m in [re.search(MOI_HON_11 if ios == "11.3" else MOI, bo_ghi_chu(doc(t), True))] if m}
    kiem(f"{trang}: báo máy cũ cần iOS {ios}, thử bằng đúng cú pháp của đời đó; {len(can)} tệp trang nạp tới {'không' if ios == '11.3' else 'có'} dùng thứ mới hơn 11.3",
         f"iPhone cần iOS {ios} trở lên" in s and f"new Function('{thu}')" in s and bool(dung) == (ios == "13.4") and len(can) >= 4, f"{len(can)} tệp; {dung}")

# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("-- C. ns/asset_renderer.py --")
fr = F.cai()
AR = asset_gia.cai()
tra, than = asset_gia.tra, asset_gia.than
kiem("khai ở hooks.py, đúng lớp này", asset_gia.hook("page_renderer") == [AR.HOOK] and AR.HOOK == f"ns.asset_renderer.{AR.NSAssetRenderer.__name__}")
kiem("chỉ nhận /ns-assets/…, không đụng trang nào khác",
     all(tra(x) is None for x in ("/ns", "/phieuluong", "/ns-asset", "/bc-assets/1/shell.js", "/app/ns-assets/1/shell.js", "/login")))
base = AR.asset_base()
kiem("asset_base = /ns-assets/<12 ký tự băm>", re.fullmatch(r"/ns-assets/[0-9a-f]{12}", base) is not None and base.endswith(AR.asset_version()), base)
sai, tat_ca = [], ds_tep(".js", ".css")
for t in tat_ca:
    r = tra(f"{base}/{ten(t)}")
    with open(t, "rb") as f:
        if not (r.status_code == 200 and than(r) == f.read() and r.headers["Content-Type"] == ("text/css" if t.endswith(".css") else "application/javascript") + "; charset=utf-8"
                and r.headers["Cache-Control"] == "public, max-age=31536000, immutable" and r.headers.get("X-Content-Type-Options") == "nosniff" and r.headers.get("ETag")):
            sai.append((ten(t), r.status_code, dict(r.headers)))
khong_co(f"cả {len(tat_ca)} tệp .js, .css: đúng nội dung, đúng kiểu, được giữ một năm", sai, len(tat_ca) > 18)

goc_root, tam = AR.ROOT, tempfile.mkdtemp(prefix="ns-maycu-")
try:
    AR.ROOT = os.path.join(tam, "ns")
    os.makedirs(os.path.join(AR.ROOT, "lib"))

    def ghi(rel, chu):
        with open(os.path.join(AR.ROOT, rel), "w", encoding="utf-8") as f:
            f.write(chu)

    ghi("shell.js", "mot")
    ghi("lib/api.js", "hai")
    ghi("ghi-chu.md", "x")
    v1 = AR.asset_version()
    os.utime(os.path.join(AR.ROOT, "shell.js"), (1, 1))
    ghi("ghi-chu.md", "yy")
    kiem("phiên bản đứng yên khi chỉ giờ sửa đổi, khi tệp không phục vụ đổi", AR.asset_version() == v1)
    ban = {"đầu": v1}
    for viec, lam in {
        "sửa một tệp, cỡ không đổi": lambda: ghi("lib/api.js", "ba!"),
        "thêm tệp": lambda: ghi("lib/them.js", "x"),
        "đổi tên tệp": lambda: os.rename(os.path.join(AR.ROOT, "lib/them.js"), os.path.join(AR.ROOT, "lib/ten.js")),
        "đổi chỗ nội dung hai tệp": lambda: (ghi("shell.js", "ba!"), ghi("lib/api.js", "mot")),
        "xoá tệp": lambda: os.remove(os.path.join(AR.ROOT, "lib/ten.js")),
    }.items():
        cu = AR.asset_version()
        lam()
        ban[viec] = AR.asset_version()
        kiem(f"phiên bản đổi khi {viec}", ban[viec] != cu, ban[viec])
    kiem("… mỗi nội dung một phiên bản", len(set(ban.values())) == len(ban), str(ban))
    r = tra(f"/ns-assets/{v1}/lib/api.js")
    kiem("tab đang giữ phiên bản cũ: nhận nội dung đang có trên máy chủ, không được giữ lại",
         r.status_code == 200 and than(r) == b"mot" and r.headers["Cache-Control"] == "no-cache", str(dict(r.headers)))
    r = tra(f"/ns-assets/{AR.asset_version()}/lib/api.js")
    kiem("… phiên bản đang chạy: cùng nội dung, giữ một năm", than(r) == b"mot" and "immutable" in r.headers["Cache-Control"], str(dict(r.headers)))
    for etag in (r.headers["ETag"], f'W/{r.headers["ETag"]}'):
        b = tra(f"/ns-assets/{AR.asset_version()}/lib/api.js", {"If-None-Match": etag})
        kiem(f"máy khách đang giữ đúng bản đó ({etag[:4]}…) → 304, không gửi lại thân", b.status_code == 304 and not than(b), str(b.status_code))
    with open(os.path.join(tam, "ngoai.js"), "w") as f:
        f.write("bí mật")
    la = {}
    for x in ("khong-co.js", "../ngoai.js", "lib/../../ngoai.js", "/etc/passwd", f"{tam}/ngoai.js", "ghi-chu.md", "lib", "lib/", "", "SHELL.JS", "./shell.js"):
        r = tra(f"/ns-assets/{AR.asset_version()}/{x}")
        if r.status_code != 404 or "bí mật" in than(r).decode() or r.headers.get("Cache-Control") != "no-cache":
            la[x] = (r.status_code, than(r)[:40], r.headers.get("Cache-Control"))
    kiem("tệp không có, thoát khỏi thư mục, loại khác → 404, không được giữ lại", not la and tra("/ns-assets/shell.js").status_code == 404, str(la))

    # Tệp đổi đúng lúc đang trả, ngay trước hay ngay sau khi máy chủ hỏi phiên bản: nội dung mới không được nằm một năm dưới địa chỉ cũ
    bam, sai = AR.asset_version, []
    for luc in ("ngay trước", "ngay sau"):
        cu, v2 = doc(os.path.join(AR.ROOT, "shell.js")), bam()

        def chen(luc=luc):
            v = bam()
            ghi("shell.js", f"chen {luc}")
            return v if luc == "ngay sau" else bam()

        AR.asset_version = chen
        r = tra(f"/ns-assets/{v2}/shell.js")
        AR.asset_version = bam
        if than(r).decode() != cu and r.headers["Cache-Control"] != "no-cache":
            sai.append((luc, than(r), r.headers["Cache-Control"]))
    khong_co("tệp đổi đúng lúc đang trả: nội dung mới không được giữ lại dưới phiên bản cũ", sai)
finally:
    AR.ROOT = goc_root
    shutil.rmtree(tam)

lay_hook = fr.get_hooks
for nhan, ds, con in (("danh sách hook trong Redis chưa có renderer: tự bỏ nó và danh sách địa chỉ đã trả 404", ["bc.asset_renderer.BCAssetRenderer"], [None, None, "giu"]),
                      ("… đã có thì không đụng tới Redis", [AR.HOOK], ["a", "b", "giu"])):
    for k, v in (("app_hooks", "a"), ("website_404", "b"), ("khac", "giu")):
        fr.cache.set_value(k, v)
    fr.get_hooks = lambda *_a, ds=ds, **_k: ds
    d = AR.asset_base()
    sau = [fr.cache.get_value(k) for k in ("app_hooks", "website_404", "khac")]
    kiem(nhan, d == base and sau == con, str(sau))
fr.get_hooks = lay_hook

# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("-- D. get_context thật của www/ns.py, www/phieuluong.py --")
F.nap_ns()
F.them_user("ql@x", ["HR Manager"])
F.dang_nhap("ql@x")
for trang, vao in (("ns", "shell.js"), ("phieuluong", "cong_nhan.js")):
    W = F.nap(f"ns.www.{trang}", f"{WWW}/{trang}.py")
    ctx = F.Doc()
    W.get_context(ctx)
    dau = re.search(r"const BUILD = '([^']+)'", doc(f"{PUB}/{vao}"))[1]
    kiem(f"/{trang}: asset_base là phiên bản đang chạy; dấu bản của trang khớp BUILD trong {vao}", ctx.asset_base == base and ctx.shell_build == dau, f"{ctx.asset_base} {ctx.shell_build} ≠ {dau}")

print("MAYCU-OK" if not hong else f"MAYCU: {hong} HỎNG")
sys.exit(1 if hong else 0)
