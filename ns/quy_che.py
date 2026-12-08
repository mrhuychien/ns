"""Quy chế lương — thưởng 2026: Thông báo 09/TB-HGC ngày 02/11/2026, áp dụng từ 01/11/2026 "đến khi có thông báo mới".

Rà soát 01/12/2026 (chủ xưởng gửi bản quy chế: "rà soát lại xem hiện tại thực hiện đúng chưa, nếu chưa thì cập nhật") —
từng mục ↔ chỗ tính trong code: README mục "Quy chế lương 09/TB-HGC". Các CON SỐ của quy chế (tiền ăn, chuyên cần, hỗ
trợ việc làm, thâm niên, hệ số làm thêm) nằm ở SX Settings, dùng CHUNG cho lương công nhật (ns.salaryday) và lương khoán
(app sx, SX Phieu Luong) — đổi một chỗ, cả hai theo; site không có ô / để trống thì công nhật dùng số của quy chế
(ns.salaryday.FALLBACK). Chủ xưởng xác nhận 01/12/2026: giá (đơn giá khoán, lương cơ bản) do người dùng tự cài; "Tháng
cao điểm" là chỗ NGƯỜI DÙNG CHỌN tháng có chuyên cần đặc biệt (hết đợt ghi 0) — `kiem` chỉ hiện, không báo lệch, không
ghi đè. Lương thật vẫn chỉ tính trong hai controller; ở đây chỉ có lệnh kiểm và lệnh tính lại:

    bench --site site1.local execute ns.quy_che.kiem
        → từng tham số: quy chế / ô SX Settings / công nhật đang dùng / khoán đang dùng — chỗ nào lệch. Không ghi gì.
    bench --site site1.local execute ns.quy_che.kiem --kwargs "{'sua':1}"
        → ghi số của quy chế vào SX Settings cho các ô đang lệch (in cũ → mới).
    bench --site site1.local execute ns.quy_che.tinh_lai_thang --kwargs "{'thang':11,'nam':2026}"
        → XEM TRƯỚC: phiếu NHÁP công nhật + công khoán của tháng đổi số thế nào theo tham số đang có; phiếu chưa nhập
          "Ngày sản xuất" (chuyên cần / hỗ trợ việc làm tính theo ô này). Không ghi gì.
    bench --site site1.local execute ns.quy_che.tinh_lai_thang --kwargs "{'thang':11,'nam':2026,'luu':1}"
        → tính lại + LƯU. Phiếu đã duyệt / huỷ không đụng.
"""
import frappe
from frappe.utils import cint, flt

from ns import salaryday

QUY_CHE = "09/TB-HGC ngày 02/11/2026 (áp dụng từ 01/11/2026)"
# (khoá ns.salaryday, ô SX Settings, khoá cấu hình lương khoán của sx, nhãn, số của quy chế, mục)
THAM_SO = (
    ("AN_CA", "tien_an_ca", "an_ca", "Ăn trưa / ngày", 30000, "§5"),
    ("AN_DEM", "tien_an_dem", "an_dem", "Ăn tối / ngày (làm thêm trên 3 giờ)", 15000, "§5, §6"),
    ("HE_SO_LE", "he_so_ngay_le", "he_so_le", "Hệ số làm Chủ nhật, làm thêm giờ (+20%)", 1.2, "§6"),
    ("CC_DAT", "chuyen_can_dat", "cc_dat", "Chuyên cần: đủ 26 ngày / xưởng chạy < 26 ngày mà đi đủ", 200000, "§2"),
    ("CC_DU", "chuyen_can_du", "cc_du", "Chuyên cần: xưởng chạy cả tháng, đi đủ 100%", 300000, "§2"),
    ("CC_DU_CAO_DIEM", "chuyen_can_du_cao_diem", "cc_du_cao_diem", "Chuyên cần đặc biệt (đủ 100% cả Chủ nhật)",
     1000000, "§2"),
    ("THANG_CAO_DIEM", "thang_cao_diem", "thang_cao_diem", "Tháng có chuyên cần đặc biệt", "11,12,1", "§2"),
    ("CHUAN", "ngay_cong_chuan", "ngay_cong_chuan", "Ngày công công ty đảm bảo / tháng", 22, "§4"),
    ("HO_TRO_NGAY", "ho_tro_ngay_cong", "ho_tro_moi_ngay", "Hỗ trợ việc làm mỗi ngày thiếu", 70000, "§4"),
    ("TY_LE", "ty_le_tham_nien", "tham_nien", "Thưởng thâm niên (× lương ngày công)", 0.05, "§3"),
)
NGUOI_CHON = ("THANG_CAO_DIEM",)        # người dùng chọn ở SX Settings — chỉ hiện, không so với quy chế
DT_KHOAN = "SX Phieu Luong"
O_TIEN_KHOAN = ("tien_an", "luong_san_pham", "chuyen_can", "ho_tro_ngay_cong", "thuong_tham_nien", "bao_hiem",
                "tong_tien", "luong_thuc_nhan")


def _thang(v):
    if isinstance(v, (set, frozenset, list, tuple)):
        return {cint(x) for x in v}
    return {cint(x) for x in str(v or "").replace(";", ",").split(",") if str(x).strip()}


def _khop(khoa, a, b):
    if khoa == "THANG_CAO_DIEM":
        return _thang(a) == _thang(b)
    return a not in (None, "") and abs(flt(a) - flt(b)) < 1e-9


def _so(khoa, v):
    if v in (None, ""):
        return "(trống)"
    if khoa == "THANG_CAO_DIEM":
        return ", ".join(str(x) for x in sorted(_thang(v)))
    if khoa in ("HE_SO_LE", "TY_LE"):
        return f"{flt(v):g}"
    return f"{flt(v):,.0f}".replace(",", ".")


def _sx_settings():
    """Bản SX Settings (Single) của site — None nếu site không có app sx."""
    try:
        if not frappe.db.exists("DocType", "SX Settings"):
            return None
        return frappe.get_single("SX Settings")
    except Exception:
        return None


def _cau_hinh_khoan():
    """Tham số lương khoán đúng như app sx đang dùng (sx _cau_hinh); không có app sx → None."""
    try:
        from sx.sx.doctype.sx_phieu_luong.sx_phieu_luong import _cau_hinh  # type: ignore

        return _cau_hinh()
    except Exception:
        return None


def kiem(sua=0, in_bang=True):
    """So tham số đang chạy với quy chế 09/TB-HGC. sua=1: ghi số của quy chế vào các ô SX Settings đang lệch."""
    sua = cint(sua)
    s = _sx_settings()
    ts = salaryday.tham_so()
    cf = _cau_hinh_khoan()
    dong = []
    for khoa, o, kk, nhan, qc, muc in THAM_SO:
        co_o = s is not None and s.meta.has_field(o)
        cn = ts.get(khoa)
        kh = cf.get(kk) if cf else None
        chon = khoa in NGUOI_CHON
        dong.append({"khoa": khoa, "o": o, "nhan": nhan, "muc": muc, "quy_che": qc, "nguoi_chon": chon,
                     "sx_settings": s.get(o) if co_o else None, "co_o": co_o, "cong_nhat": cn, "khoan": kh,
                     "dung": chon or (_khop(khoa, cn, qc) and (cf is None or _khop(khoa, kh, qc)))})
    sai = [d for d in dong if not d["dung"]]
    da_sua = []
    if sua and s is not None:
        for d in sai:
            if not d["co_o"]:
                continue
            frappe.db.set_single_value("SX Settings", d["o"], d["quy_che"])
            da_sua.append({"o": d["o"], "cu": d["sx_settings"], "moi": d["quy_che"]})
        if da_sua:
            try:
                frappe.clear_document_cache("SX Settings", "SX Settings")    # sx đọc bằng get_cached_doc
            except Exception:
                pass
            frappe.db.commit()
    gio = salaryday.FALLBACK["GIO_AN_DEM"]
    if in_bang:
        print(f"\n=== Quy chế lương {QUY_CHE} — tham số đang chạy trên site ===")
        print(f"{'Mục':7s} {'Tham số':58s} {'Quy chế':>11s} {'SX Settings':>12s} {'Công nhật':>11s} {'Khoán':>11s}")
        for d in dong:
            print(f"{d['muc']:7s} {d['nhan']:58s} {('(chọn)' if d['nguoi_chon'] else _so(d['khoa'], d['quy_che'])):>11s} "
                  f"{(_so(d['khoa'], d['sx_settings']) if d['co_o'] else '(không có)'):>12s} "
                  f"{_so(d['khoa'], d['cong_nhat']):>11s} {(_so(d['khoa'], d['khoan']) if cf else '—'):>11s}  "
                  f"{'người dùng chọn' if d['nguoi_chon'] else '✓' if d['dung'] else '✗ LỆCH'}")
        print(f"§6     Ăn đêm khi làm thêm trong ngày: công nhật TRÊN {gio:g} giờ (chủ xưởng quyết định 08/12/2026 — "
              f"quy chế ghi \"từ 4 giờ\") · khoán: QC chấm \"ăn đêm\" trên bảng vào hộp (không theo giờ)")
        if s is None:
            print("Site không có app sx (SX Settings): công nhật dùng số của quy chế gõ trong code (ns.salaryday).")
        if da_sua:
            print("\nĐÃ GHI vào SX Settings:")
            for x in da_sua:
                print(f"  {x['o']}: {x['cu']} → {x['moi']}")
            print("Phiếu NHÁP tính lại theo số mới ở lần lưu kế tiếp — tính ngay cả tháng: "
                  "bench --site <site> execute ns.quy_che.tinh_lai_thang --kwargs \"{'thang':11,'nam':2026}\"")
        elif sai:
            print(f"\n{len(sai)} tham số lệch quy chế. Ghi số của quy chế vào SX Settings: "
                  "bench --site <site> execute ns.quy_che.kiem --kwargs \"{'sua':1}\"")
        else:
            print("\nMọi tham số khớp quy chế.")
        print("Tháng cao điểm (chuyên cần 1.000.000): chọn ở SX Settings — hết đợt ghi 0 (để trống = mặc định 11,12,1). "
              "Cần người nhập đúng: \"Ngày sản xuất\" của từng phiếu (chuyên cần §2, hỗ trợ việc làm §4 tính theo ô "
              "này).")
    return {"quy_che": QUY_CHE, "tham_so": dong, "lech": [d["khoa"] for d in sai], "da_sua": da_sua,
            "gio_an_dem": gio, "co_sx": s is not None}


def _thieu_ngay_sx(dt, f_thang, f_nam, f_ngay_sx, thang, nam):
    """Phiếu nháp của tháng chưa nhập Ngày sản xuất (trống hoặc 0)."""
    try:
        if not frappe.db.exists("DocType", dt):
            return []
        rows = frappe.get_all(dt, filters={"docstatus": 0, f_thang: thang, f_nam: nam}, fields=["name", f_ngay_sx],
                              order_by="name asc", limit_page_length=0)
        return [r.name for r in rows if flt(r.get(f_ngay_sx)) <= 0]
    except Exception:
        return []


def _tinh_lai_khoan(thang, nam, luu):
    """Phiếu NHÁP lương khoán (app sx) của tháng: tính lại bằng chính controller của sx (validate) — xem trước thì
    tính trong bộ nhớ rồi bỏ, luu=1 thì lưu. Trả (số phiếu, đổi, lỗi, đã đúng)."""
    if not frappe.db.exists("DocType", DT_KHOAN):
        return 0, [], [], 0
    names = frappe.get_all(DT_KHOAN, filters={"docstatus": 0, "thang": thang, "nam": nam}, pluck="name",
                           order_by="employee asc", limit_page_length=0)
    doi, loi, khong_doi = [], [], 0
    for n in names:
        doc = frappe.get_doc(DT_KHOAN, n)
        truoc = {f: flt(doc.get(f)) for f in O_TIEN_KHOAN}
        try:
            if luu:
                doc.flags.ignore_permissions = True
                doc.save()
            else:
                doc.run_method("validate")
        except Exception as e:       # một phiếu hỏng không chặn cả tháng
            loi.append({"name": n, "employee": doc.get("employee"), "loi": str(e)})
            continue
        sau = {f: flt(doc.get(f)) for f in O_TIEN_KHOAN}
        diff = [(f, truoc[f], sau[f], sau[f] - truoc[f]) for f in O_TIEN_KHOAN if abs(sau[f] - truoc[f]) > 0.005]
        if diff:
            doi.append({"name": n, "employee": doc.get("employee"), "diff": diff})
        else:
            khong_doi += 1
    return len(names), doi, loi, khong_doi


def tinh_lai_thang(thang, nam, luu=0, in_bang=True):
    """Tính lại mọi phiếu NHÁP của tháng — công nhật (ns.salaryday.tinh_lai_nhap) + công khoán (controller của sx) —
    theo tham số đang có (đổi SX Settings bằng `kiem` sua=1 TRƯỚC). Mặc định xem trước, luu=1 mới lưu."""
    thang, nam, luu = cint(thang), cint(nam), cint(luu)
    k = kiem(in_bang=False)
    if in_bang and k["lech"]:
        print(f"⚠ Tham số còn lệch quy chế: {', '.join(k['lech'])} — xem: bench --site <site> execute ns.quy_che.kiem")
    nhat = salaryday.tinh_lai_nhap(thang, nam, luu=luu, in_bang=in_bang)
    so_khoan, doi, loi, khong_doi = _tinh_lai_khoan(thang, nam, luu)
    if luu:
        frappe.db.commit()
    else:
        frappe.db.rollback()          # xem trước: chắc chắn không ghi gì
    thieu = {"cong_nhat": _thieu_ngay_sx("SalaryDay", "month", "year", "ngaysanxuat", thang, nam),
             "khoan": _thieu_ngay_sx(DT_KHOAN, "thang", "nam", "ngay_san_xuat", thang, nam)}
    if in_bang:
        if frappe.db.exists("DocType", DT_KHOAN):
            print(f"\n=== Phiếu NHÁP lương khoán T{thang}/{nam}: {so_khoan} phiếu · "
                  f"{'ĐÃ LƯU' if luu else 'sẽ đổi'} {len(doi)} · đã đúng {khong_doi} · lỗi {len(loi)} ===")
            for r in doi:
                for f, a, b, d in r["diff"]:
                    print(f"{r['name']:24s} {r['employee'] or '':14s} {f:18s} {a:16,.2f} → {b:16,.2f} ({d:+,.2f})")
            for r in loi:
                print(f"LỖI {r['name']} {r['employee'] or ''}: {r['loi']}")
        for loai, ten in (("cong_nhat", "công nhật"), ("khoan", "khoán")):
            if thieu[loai]:
                print(f"\n⚠ {len(thieu[loai])} phiếu {ten} chưa nhập Ngày sản xuất — chuyên cần / hỗ trợ việc làm "
                      f"tính theo ô này (trống = 0 → sai): {', '.join(thieu[loai][:20])}"
                      + (" …" if len(thieu[loai]) > 20 else ""))
        if not luu:
            print("\nXem trước — chưa ghi gì. Lưu thật: thêm 'luu':1 vào --kwargs.")
    return {"thang": thang, "nam": nam, "lech_quy_che": k["lech"], "cong_nhat": nhat,
            "khoan": {"so_phieu": so_khoan, "doi": doi, "loi": loi, "khong_doi": khong_doi}, "thieu_ngay_sx": thieu,
            "da_luu": bool(luu)}
