"""Server THỬ cho bài test "iPhone cũ" (scripts/test-maycu.mjs): /ns, /phieuluong và trang in /inphieuluong.

Là scripts/server-thu.py (trang thật, API phiếu lương / tài khoản thật trên Frappe giả, /ns-assets/ qua renderer thật) thêm:
  · phần CSS nền của Frappe (website.bundle.css) mà khung hai trang dựa vào
  · import map bị vô hiệu: iPhone dưới iOS 16.4 không hiểu nó
  · câu trả lời mẫu cho các màn mà Frappe giả không tính nổi (danh sách, hồ sơ, bổ sung, việc cần làm): bài này soi KHUNG và
    cách nạp tệp, không soi số liệu

Đứng ở bản chép nào thì phục vụ mã của bản chép đó (đường dẫn tính theo chỗ của tệp này) — test-maycu.mjs chép ns/ và
scripts/ ra thư mục tạm rồi sửa mã ngay trong đó để giả một lần cập nhật.

Chạy: python3 -B scripts/server-maycu.py [cổng]
"""
import importlib.util
import os
import sys
import threading
from http.server import ThreadingHTTPServer

_sp = importlib.util.spec_from_file_location("server_thu", os.path.join(os.path.dirname(os.path.abspath(__file__)), "server-thu.py"))
T = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(T)

NEN = """<style>*, ::before, ::after { box-sizing: border-box; } body { margin: 0; } p, ul { margin: 0 0 1rem; }
label { display: inline-block; margin-bottom: .5rem; } button, input, select, textarea { margin: 0; font: inherit; }</style>"""
T.ENV.loader.loaders[0].mapping["templates/web.html"] = T.WEB_HTML.replace("</title>", "</title>" + NEN, 1)

NGUOI = [("HR-EMP-00001", "Nguyễn Thị An", "Công khoán - HGC", "Khoán"), ("HR-EMP-00002", "Trần Văn Bình", "Văn phòng - HGC", "Nhật"),
         ("HR-EMP-00003", "Lê Văn Cường", "Công khoán - HGC", "Khoán"), ("HR-EMP-00021", "Lê Kế Toán", "Văn phòng - HGC", "Nhật")]
CANH_BAO = [{"ma": ma, "ten": ten, "muc": muc, "chi_tiet": ct} for ma, ten, muc, ct in (
    ("hd_het_han", "Hợp đồng hết hạn / sắp hết hạn", "do", "quá 3 ngày"), ("kham_sk_het_han", "Giấy khám sức khỏe sắp hết hạn", "vang", "còn 12 ngày"),
    ("thieu_cccd", "Thiếu CCCD", "vang", None), ("thieu_ma_may", "Thiếu mã máy chấm công", "vang", None),
    ("sinh_nhat", "Sinh nhật tháng này", "xanh", "15/11"), ("bhxh_chua_muc", "Đóng BHXH nhưng chưa có mức trừ", "vang", None))]
COT = [{"field": f, "label": lb, "fieldtype": ft, "options": op, "nhom": nhom, "ap_dung": "tat_ca"} for f, lb, ft, op, nhom in (
    ("custom_cccd", "CCCD", "Data", None, "Cá nhân"), ("date_of_birth", "Ngày sinh", "Date", None, "Cá nhân"),
    ("gender", "Giới tính", "Link", ["Female", "Male"], "Cá nhân"), ("vn_contract_type", "Loại HĐ", "Select", ["Có thời hạn", "Không thời hạn"], "Công việc"),
    ("ns_dong_bhxh", "Đóng BHXH", "Check", None, "BHXH"), ("vn_insurance_salary", "Lương đóng BH", "Currency", None, "BHXH"))]
GT = [{"ma": "gt_cccd", "label": "Giấy tờ: CCCD"}, {"ma": "gt_hdld", "label": "Giấy tờ: HĐLĐ còn hạn"}]


def _danh_sach(tab="bhxh", department=None, q=None):
    return {"tab": tab, "tong_so": {"bhxh": 31, "khong_bhxh": 12, "tam_nghi": 1, "da_nghi": 8}, "dong": [
        {"name": f"{ma}-{i}" if i else ma, "employee_name": ten, "department": bp, "loai_luong": loai, "status": "Active", "date_of_joining": "2024-03-01",
         "tham_nien_nam": 2.7, "bao_hiem": 525000 if i % 2 else 0, "ns_dong_bhxh": i % 3, "luong_cb": 6500000, "cell_number": f"09000000{i:02d}",
         "image": None, "pct_du": 60 + i, "canh_bao": CANH_BAO[:i % 7]} for i in range(8) for ma, ten, bp, loai in NGUOI]}


def _chi_tiet(name=None, **_k):
    ten, bp, loai = next(((t, b, x) for ma, t, b, x in NGUOI if ma == name), NGUOI[0][1:])
    return {
        "name": name, "employee_name": ten, "first_name": ten, "department": bp, "loai_luong": loai, "status": "Active", "tham_nien_nam": 2.7, "image": None,
        "canh_bao": CANH_BAO, "pct_du": 62, "thieu": ["custom_cccd", "bank_ac_no", "permanent_address", "gt_hdld", "gt_ksk"],
        "thieu_label": {"custom_cccd": "CCCD", "bank_ac_no": "Số TK", "permanent_address": "Thường trú"}, "ns_dong_bhxh": 1, "custom_lương_cơ_bản": 6500000,
        "field_co": ["first_name", "gender", "date_of_birth", "custom_cccd", "cell_number", "current_address", "permanent_address", "department",
                     "date_of_joining", "vn_contract_type", "status", "custom_lương_cơ_bản", "ns_dong_bhxh", "bank_name", "bank_ac_no"],
        "tuy_chon": {"gender": ["Female", "Male"], "department": [bp], "vn_contract_type": ["Có thời hạn"], "status": ["Active", "Left"], "bank_name": ["Ngân hàng Mẫu"]},
        "ns_giay_to": [{"loai": loai, "so": f"GT-{i}", "ngay_cap": "2025-01-10", "noi_cap": "Nơi cấp mẫu", "ngay_het_han": han, "tep": "/files/x.pdf", "ghi_chu": ""}
                       for i, (loai, han) in enumerate((("CCCD", None), ("Hợp đồng lao động", "2026-11-20"), ("Giấy khám sức khỏe", "2026-01-01")))],
    }


def _o(i):
    return {c["field"]: {"gia_tri": None if (i + j) % 3 == 0 else {"Date": "1990-05-01", "Check": 1, "Currency": 5000000}.get(c["fieldtype"], "012345678901"),
                         "ap_dung": (i + j) % 5 != 4, "thieu": (i + j) % 3 == 0} for j, c in enumerate(COT)}


def _luoi(department=None, chi_thieu=1):
    return {"cot": COT, "giay_to": GT, "dong": [
        {"name": ma, "employee_name": ten, "department": bp, "o": _o(i), "giay_to": {"gt_cccd": i % 2, "gt_hdld": 0}, "pct_du": 60 + i,
         "thieu": [c["field"] for c in COT[i % 3::3]] + ["gt_hdld"]} for i, (ma, ten, bp, _l) in enumerate(NGUOI)]}


T.GIA.update({
    "ns.api.nhan_vien.danh_sach": _danh_sach,
    "ns.api.nhan_vien.chi_tiet": _chi_tiet,
    "ns.api.nhan_vien.luu": _chi_tiet,
    "ns.api.nhan_vien.tao": lambda data=None: _chi_tiet(NGUOI[0][0]),
    "ns.api.bo_sung.tong_quan": lambda department=None: {"cot": COT, "giay_to": GT, "dong": [], "tong_hop": {
        "so_nv": 43, "so_du": 12, "trung_binh_pct": 71, "thieu_theo_field": [{"field": c["field"], "label": c["label"], "so_luong": 3 + j} for j, c in enumerate(COT)]
        + [{"field": g["ma"], "label": g["label"], "so_luong": 20} for g in GT]}},
    "ns.api.bo_sung.luoi": _luoi,
    "ns.api.bo_sung.luu_o": lambda employee, field, gia_tri=None: dict(_luoi()["dong"][0], name=employee),
    "ns.api.bo_sung.xem_truoc_excel": lambda file_url=None: {"so_dong_loi": 1, "so_nv_thay_doi": 2, "dong": [
        {"employee": ma, "employee_name": ten, "loi": None, "thay_doi": [{"field": "custom_cccd", "label": "CCCD", "cu": None, "moi": "012345678901", "loi": loi}]}
        for (ma, ten, _b, _l), loi in zip(NGUOI, (None, None, "CCCD phải đúng 12 chữ số"))]},
    "ns.api.viec.tong_hop": lambda: {"co_do": True, "so_do": 2, "nhom": [
        {"ma": c["ma"], "ten": c["ten"], "muc": c["muc"], "so_luong": n, "dong": [
            {"name": NGUOI[i % 4][0], "employee_name": NGUOI[i % 4][1], "department": NGUOI[i % 4][2], "muc": c["muc"], "chi_tiet": c["chi_tiet"]} for i in range(n)]}
        for c, n in zip(CANH_BAO, (2, 12, 4, 1, 3, 2))]},
    "upload_file": lambda: {"file_url": "/private/files/mau.xlsx", "name": "mau"},
})


KHOA = threading.Lock()                 # Frappe giả nhớ người đang đăng nhập ở một biến chung: mỗi lúc chỉ trả lời một yêu cầu


class H(T.H):
    """Nhận nhiều kết nối một lúc: Chromium hay mở sẵn kết nối rồi để đó, máy chủ một luồng sẽ đứng chờ nó."""

    def do_GET(self):
        with KHOA:
            super().do_GET()

    def do_POST(self):
        with KHOA:
            super().do_POST()

    def _gui(self, code, body, ctype="text/html; charset=utf-8", them=None):
        if ctype.startswith("text/html") and isinstance(body, str):
            body = body.replace('type="importmap"', 'type="khong-hieu"')
        return super()._gui(code, body, ctype, them)


if __name__ == "__main__":
    for nap in (T.seed, T.seed_thong, T.seed_vp, T.seed_dai):
        nap()
    s = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 0), H)
    print(f"server-maycu: http://127.0.0.1:{s.server_address[1]}", flush=True)
    s.serve_forever()
