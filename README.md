# ns — Quản lý người lao động RVHG (v1)

App Frappe/ERPNext/HRMS v16 cho site `site1.local` (a.rongvanghoanggia.com). Portal SPA tại **`/ns`**
(mobile-first, hash router, không build step) + hook server-side. Spec gốc: `SPEC_ns_v1.md`.

**Công nhân tự xem phiếu lương** tại **`/phieuluong`** (đăng nhập bằng số điện thoại + mật khẩu, chỉ thấy phiếu
của chính mình — cả phiếu **tạm tính** (chưa duyệt, ghi rõ "Tạm tính"). Phiếu lương trình bày theo thẻ Phiếu lương của app `sx` (D110 + từng ngày D234) — cùng
một component cho phòng nhân sự và công nhân. Xem mục [Phiếu lương](#phiếu-lương-port-từ-app-sx-d110--d234) và
[Công nhân đăng nhập xem phiếu lương](#công-nhân-đăng-nhập-xem-phiếu-lương-phieuluong).

Nguyên tắc: **không đổi schema** `SalaryDay` / `SX Phieu Luong` (chỉ đọc); chỉ thêm field/DocType
prefix `ns_`; mọi quyền kiểm ở server (`ns.api.guard`); tham số lương dùng chung `SX Settings`.

## Cài đặt & deploy

```bash
cd /home/frappe/frappe-bench
bench get-app ns https://github.com/mrhuychien/ns        # hoặc đã có sẵn trong apps/
bench --site site1.local install-app ns
bench --site site1.local migrate                          # Custom Field ns_* trên Employee + 3 DocType + role NS Cong Nhan
bench build --app ns                                      # đẩy public/ns ra /assets/ns/ns
bench restart
bench --site site1.local execute ns.setup.backfill.run    # backfill 1 lần (idempotent; thêm --kwargs "{'dry_run':1}" để xem trước)
```

### Cập nhật (mỗi lần pull code mới)

```bash
cd ~/frappe-bench/apps/ns && git pull && cd ~/frappe-bench
bench --site site1.local migrate      # CHỈ khi bản mới đổi Custom Field / DocType / patch / workspace / icon
bench restart                         # BẮT BUỘC — nạp lại code Python (web + worker, không đụng Redis)
```

- **Không có `bench restart` là chạy lẫn code cũ và mới**: tiến trình web giữ các module Python đã nạp, module nào
  nạp lần đầu sau `git pull` thì là bản mới. Triệu chứng: `cannot import name '…' from 'ns.api.…'`,
  `… is not whitelisted`, hoặc màn hình vẫn chạy cách cũ (đã gặp 15/11/2026: *Cấp lại mật khẩu* báo
  `cannot import name 'xem_nhap' from 'ns.api.cong_nhan'`). Chạy `bench restart` rồi thử lại.
- Không cần `bench build` mỗi lần: `/assets/ns` là liên kết tới `ns/public` (như app sx) — JS / CSS mới có ngay,
  địa chỉ tệp mang sẵn phiên bản nên máy nào cũng tự lấy bản mới. `bench build --app ns` chỉ cần lúc cài site mới.
- Chạy `bench restart` thành **một lệnh riêng** — đừng nối sau lệnh có thể lỗi (`a && bench restart`: `a` lỗi là
  bỏ qua restart).

Công nhân đăng nhập bằng **số điện thoại** → site phải bật một lần (Desk → System Settings → Login):
**Allow Login using Mobile Number** (hoặc *Allow Login using User Name*). Màn `#/tai-khoan` báo đỏ khi chưa bật.

Nghiệm thu nhanh: mở `https://a.rongvanghoanggia.com/ns` bằng user có role **HR User** → 4 tab đếm đúng
(Đóng BHXH ≈ 48 · Không đóng ≈ 30 · Tạm nghỉ 18 · Đã nghỉ 6). User chỉ có role `Employee` → trang
"Không có quyền"; gọi thẳng API → `PermissionError`. Guest → chuyển về `/login?redirect-to=/ns`.

Nghiệm thu phiếu lương công nhân: HR Manager vào `/ns#/tai-khoan` → **＋ Tạo tài khoản** cho 1 công nhân → màn kết quả
có **QR to** → công nhân quét bằng điện thoại của mình → **vào thẳng phiếu lương, không gõ gì**. Bấm **📋 Sao chép link**
→ dán vào Zalo gửi công nhân → công nhân bấm là vào. Thấy phiếu lương của người đó (tháng chưa duyệt ghi *Tạm tính*),
mục Khấu trừ, Thực nhận, rồi lịch thu nhập từng ngày (bấm một ngày → cuộn tới ngày đó); sửa địa chỉ thành
`/phieuluong?nv=<mã người khác>` → vẫn chỉ là phiếu của mình. Bấm link trên máy đang đăng nhập tài khoản phòng nhân sự
→ trang **hỏi trước** khi đổi tài khoản.

## Cấu trúc

```
ns/
  hooks.py                 doc_events Employee (validate/after_insert/on_update) · SalaryDay.validate (P1) · fixtures Custom Field ns_*
                           · add_to_apps_screen (ô "Nhân sự" trên màn Apps của Desk)
  desktop_icon/ns.json     icon NS trên trang chủ Desk kiểu lưới icon (migrate nạp; CHỈ tệp .json trong thư mục này)
  ns/workspace/ns/ns.json  trang chủ app trên Desk /desk/ns (workspace "NS", tiêu đề "Nhân sự")
  patches/them_icon_ns_vao_bo_cuc.py   thêm icon NS vào bố cục lưới đã lưu của người có quyền (chạy một lần)
  public/images/ns-logo.svg            logo NS (ô màn Apps + icon)
  api/                     mọi @frappe.whitelist(), dòng đầu guard()
    __init__.py            guard() / guard_quan_ly() — HR User | HR Manager | System Manager
    common.py              hằng số, whitelist field §4.1.1, validate, helper đọc Employee
    phieu.py               đọc MỀM SalaryDay / SX Phieu Luong (table_exists / has_column)
    canh_bao.py            §6 cảnh báo (dùng chung danh sách / hồ sơ / việc)
    phieu_luong.py         view model phiếu lương (port thẻ sx D110 + D234) cho SalaryDay + SX Phieu Luong · xem (HR)
    cong_nhan.py           công nhân tự xem: cac_thang · phieu — nhân viên suy từ phiên đăng nhập (ns_tai_khoan)
    tai_khoan.py           tài khoản xem lương: danh_sach · cua_nv · tim_tk · tao (tạo / gắn tài khoản sẵn có / đổi) ·
                           cap_lai · khoa · go · link · doi_link
    dang_nhap.py           link / QR đăng nhập một chạm: cap · xoa (gọi từ tai_khoan) · vao (allow_guest, chỉ POST)
    nhan_vien.py           danh_sach · chi_tiet · luu · tao
    su_kien.py · lich_su.py · cong_luong.py · luong.py · viec.py · bo_sung.py
    xu_ly_luong.py         bảng lương tháng: ngay_san_xuat (HR, phiếu nháp) · duyet · huy_duyet (chỉ quản trị viên)
  events/employee.py       đồng bộ ns_dong_bhxh ← custom_bảo_hiểm; sự kiện tự động (khoa_tu_dong idempotent)
  salaryday.py             P1: tinh_lai (port y nguyên Client Script) · validate_hook · doi_chieu
  in_phieu.py              dữ liệu trang in phiếu lương: số tiền bằng chữ, định dạng, bảng sản lượng / từng ngày,
                           khoán: khấu trừ + lịch + từng ngày từng sản phẩm như thẻ web; địa chỉ công ty
  quy_che.py               quy chế lương 09/TB-HGC: kiem (tham số site ↔ quy chế, sua=1 ghi SX Settings) · tinh_lai_thang (công nhật + khoán)
  setup/backfill.py        §3.5
  setup/install.py         dam_bao_role: tạo role NS Cong Nhan nếu thiếu (after_install / after_migrate)
  ns/doctype/ns_giay_to    bảng con Giấy tờ (Employee.ns_giay_to)
  ns/doctype/ns_su_kien    sự kiện timeline, NSSK-.#####
  ns/doctype/ns_ma_dang_nhap   mã link đăng nhập một chạm (mỗi tài khoản một bản ghi; mã mã hoá + SHA-256)
  ns/doctype/salaryday · salarydaydetail · salaryphat   phiếu lương công nhật (chép nguyên từ site 01/12/2026) — controller tính lương
  ns/doctype/salaryloiphat     danh mục lỗi phạt (dòng SalaryPhat trỏ tới; chép nguyên từ site 01/12/2026)
  fixtures/custom_field.json   11 Custom Field ns_* trên Employee (insert_after vn_province) — gồm ns_tai_khoan
  asset_renderer.py        phục vụ public/ns ở /ns-assets/<phiên bản>/… (phiên bản = băm nội dung các tệp)
  www/ns.py · www/ns.html  context bridge NS_CONTEXT + asset_base (phiên bản trong đường dẫn) + build handshake
  www/phieuluong.py/.html  trang công nhân /phieuluong (Guest → /login?redirect-to=/phieuluong)
  www/vaoluong.py/.html    đích của link / QR một chạm — trang tự chứa, JS POST mã (không đăng nhập bằng GET)
  www/inphieuluong.py/.html  trang IN phiếu lương công nhật + khoán (vai HR; khổ A4 / A5) — tự chứa
  public/ns/               shell.js · shell.css · lib/ · components/ · views/{danh_sach,ho_so,bo_sung,luong,viec,tai_khoan}.js
    cong_nhan.js           trang /phieuluong (BUILD khớp SHELL_BUILD của www/phieuluong.py)
    components/phieu_luong.js  HTML phiếu lương dùng chung (HR + công nhân) + lịch từng ngày (bấm → cuộn tới ngày)
    components/tai_khoan.js    tạo / cấp lại / khoá / gỡ / tạo hàng loạt + mật khẩu một lần + QR / link một chạm
    lib/inthe.js · vendor/qrcode.js   in thẻ đăng nhập (QR SVG, MIT — chép từ app sx)
scripts/                   verify.sh · fakefrappe.py · asset_gia.py · server-thu.py · server-maycu.py · test-*.py · test-giaodien.mjs ·
                           test-maycu.mjs (xem "Kiểm trước khi ship")
```

## Màn hình (`/ns`)

| Route | Nội dung |
|---|---|
| `#/` | Danh sách NLĐ: 4 tab, chip bộ phận (+ "Chưa có bộ phận"), tìm tên/CCCD/mã máy/mã NV, cảnh báo, % hồ sơ, **+ Thêm người** |
| `#/nv/:name` | Hồ sơ: Thông tin (4 nhóm, sửa trực tiếp) · Giấy tờ (badge hết hạn/≤30 ngày, upload) · Lịch sử (timeline + thêm sự kiện) · Công & lương (phiếu lương kiểu sx: các khoản, sản phẩm, từng ngày; ô 🔑 tài khoản xem lương; In / Mở ERPNext) |
| `#/bo-sung?bp=` | Tiến độ hồ sơ, chip đếm thiếu theo field, lưới NV × field sửa inline (Enter/blur lưu, Tab sang ô thiếu kế), Tải mẫu / Nhập Excel (xem diff → áp dụng) |
| `#/luong?t=&n=&loai=` | Bảng lương tháng nhật/khoán, dòng tổng, đỏ thiếu phiếu · cam trùng · xám nháp, Xuất Excel, Danh sách chuyển khoản; **🧾 Xem** mỗi dòng → phiếu đầy đủ (modal) |
| `#/viec` | Việc cần làm theo nhóm §6; là trang mặc định khi có việc đỏ |
| `#/tai-khoan` | Tài khoản xem lương: ai có / chưa, tạo (từng người / hàng loạt), cấp lại mật khẩu, khoá, gỡ, in thẻ, 👁 xem như công nhân. Desktop: mục trên thanh điều hướng; điện thoại: menu 👤 và nút trên màn Lương |
| `#/chamcong` | → `/chamcong2` |
| **`/phieuluong`** | **Trang công nhân** (ngoài `/ns`): chọn tháng ‹ ›, phiếu lương của chính mình; 👤 → Đổi mật khẩu / Đăng xuất |

Sau khi sửa code: `bench restart` (xem mục *Cập nhật*), refresh trình duyệt là đủ (địa chỉ của mọi tệp mang phiên bản,
xem mục dưới). Mỗi lần đổi route/shell: tăng `BUILD` trong `public/ns/shell.js` **và** `SHELL_BUILD` trong `www/ns.py`
(lệch → banner đỏ "bản cũ do cache"). Trang `/phieuluong` có cặp riêng: `BUILD` trong `public/ns/cong_nhan.js` ↔
`SHELL_BUILD` trong `www/phieuluong.py`. Thêm module mới không phải khai ở đâu nữa.

### Chạy đúng trên iPhone cũ (28/12/2026)

- **Hỏi**: các cổng Frappe phải chạy đúng trên iPhone cũ, theo cách đã làm ở cổng bc và pkd.
- **Trước đây hỏng gì**: `/ns`, `/phieuluong` dựa vào import map để lấy bản mới của các tệp dùng chung. iPhone dưới iOS 16.4
  không hiểu import map: cập nhật xong, máy đó chạy lẫn tệp mới với tệp cũ còn trong bộ nhớ đệm. Dưới iOS 14.5 thì hộp thoại
  không phủ màn hình (`inset`), các ô trong hàng dính liền nhau (`gap` của khung flex), bấm ô lịch thì ngày vừa tới nằm khuất
  sau đầu trang (`scroll-margin-top`).
- **Giờ thế nào**:
  - Phiên bản nằm trong **đường dẫn**: trang nạp mọi tệp từ `/ns-assets/<phiên bản>/…` (`ns/asset_renderer.py`), phiên bản là
    băm nội dung của chính các tệp đó. Import tương đối trong JS tự mang theo, nên cập nhật xong thì **lần mở đầu đã là bản
    mới** trên mọi máy; giữa hai lần cập nhật không phải tải lại tệp nào.
  - Hộp thoại, màn chờ, nút gạt viết bằng `top / right / bottom / left`. Khung flex có `gap` có thêm lề thay thế trong
    `@supports not (margin-inline: 0)` ở cuối `shell.css`; trang in và thẻ đăng nhập có phần của riêng nó. Chỉ máy cũ mới đọc,
    máy mới không đổi gì.
  - Bấm ô lịch, bấm mục còn thiếu của hồ sơ: máy cũ tự lùi lại cho đích hiện ra dưới đầu trang. Mã dài vẫn xuống dòng trên iOS
    dưới 15.4.
  - Máy quá cũ thì trang nói đúng lý do, không bảo tải lại nữa.
  - Màn *Việc* trên iPhone SE đời đầu (màn 320px): tên và bộ phận dài thì cắt bằng dấu …, không đẩy trang rộng quá màn.
- **Khi viết thêm mã**:
  - import luôn **tương đối** (`'../lib/dom.js'`), không gắn `?v=`: gắn là một module chạy thành hai bản.
  - Đừng dời tệp khỏi `ns/public/ns`: tab mở từ trước lần cập nhật còn xin tệp ở `/assets/ns/ns/…`.
  - Khung flex mới có `gap` thì thêm lề thay thế ở cuối `shell.css`; `test-maycu.py` nêu tên khung nào còn thiếu.
  - Trang công nhân (`cong_nhan.js` và các tệp nó nạp) đừng dùng `?.`, `??` hay thứ mới hơn iOS 11.3.
- **Giới hạn**: `/ns` cần iOS 13.4 trở lên; `/phieuluong` từ iOS 11.3.
- **Mã**: `ns/asset_renderer.py`, `page_renderer` trong `hooks.py`, `www/ns.py`, `www/phieuluong.py` (`asset_base`). Build
  **ns-r11**, **ns-cn11**.
- **Test**: `test-maycu.py` (thay `test-importmap.py`), `test-maycu.mjs` — xem *Kiểm trước khi ship*. Thử phá **73/73** kiểu phá
  đều làm test đỏ.
- **Chưa thử trên bench thật và iPhone thật.** Deploy: `git pull` → `bench restart` (không migrate, không build). Trang tự bỏ
  danh sách hook cũ trong Redis nên không cần `clear-cache`.

## P1 — tính lại `SalaryDay` phía server (§7)

> Từ 01/12/2026 `SalaryDay` thuộc app ns (mục trên): controller luôn tính, **không cần bật P1** — quy trình bật bên dưới
> chỉ còn ý nghĩa cho site chưa migrate. `doi_chieu` / `tinh_lai_nhap` vẫn dùng được.

**Vì sao**: công thức lương công nhật đang nằm trong Client Script — chỉ chạy khi mở phiếu trên Desk và bấm Lưu (thâm
niên còn phải bấm Lưu **2 lần**: hai `frappe.call` tra công tháng trước trả về sau khi lưu xong). `/chamcong2` ghi công
bằng `frappe.client.save` thì tiền trên phiếu không đổi theo → lưới lương / trang công nhân thấy số cũ.
**P1**: `ns/salaryday.py` port **y nguyên** Client Script, hook `SalaryDay.validate → ns.salaryday.validate_hook` — máy
chủ tính **mỗi lần phiếu được lưu** từ bất cứ đâu (Desk, `/chamcong2`, API), kể cả thâm niên ngay lần đầu. Hook **đã
đăng ký nhưng TẮT mặc định**: chỉ chạy khi `site_config.json` có `ns_tinh_lai_salaryday = 1`; lỗi tính toán chỉ ghi
Error Log, không chặn lưu công.

**Đúng như Client Script — đã kiểm bằng chính JS của site**: `scripts/fixtures/salaryday-client-script.js` là Client
Script chép nguyên từ Desk (người dùng gửi 30/11/2026); `scripts/test-p1.py` chạy NGUYÊN đoạn JS đó bằng Node (mô phỏng
Desk: `frappe.call` trả về sau → Lưu lần 2) trên 2.000 phiếu ngẫu nhiên phủ mọi nhánh (Chủ nhật, 1/1, tháng 2, nửa công,
làm thêm quanh 3 giờ, ăn ca tối, Bình Dương, HR-EMP-00035 / 00045, ba mức chuyên cần kể cả tháng cao điểm 11, 12, 1, hỗ
trợ ngày công, thâm niên qua năm, phạt, bảng trống, trình duyệt múi giờ khác) và so **từng ô tiền** với `tinh_lai`:
không lệch. Thử phá 13/13. Client Script trên site đổi thì chép lại vào fixture rồi chạy `python3 scripts/test-p1.py`.

**Khác Client Script có chủ đích** (chỉ hai chỗ):
- **Ngày lễ tính như Chủ nhật** (yêu cầu 30/11/2026): JS chỉ coi Chủ nhật + mùng 1/1 (gõ cứng) là ngày nhân hệ số. Máy chủ
  coi Chủ nhật + **mọi ngày ở SX Settings → "Ngày tính như Chủ nhật"** — CÙNG danh sách lương khoán dùng (app sx D241,
  mặc định `01/01, 27/07, 24/11`; `dd/mm` = mọi năm, `dd/mm/yyyy` = riêng năm, vd Tết `17/02/2026`). Ngày đó tính y như
  một Chủ nhật ở mọi chỗ của công thức: công vào *làm thêm* × hệ số (ngày lễ đi làm 1 công = 250.000 × 1,2 = 300.000 với
  lương cơ bản 6.500.000), các ngưỡng chuyên cần / hỗ trợ ngày công / thâm niên xét như Chủ nhật; Bình Dương - HGC
  không có hệ số Chủ nhật nên ngày lễ cũng không đổi tiền. Đọc ô bằng đúng hàm của app sx (hai loại lương hiểu ô giống
  hệt — test so bản chép trong ns với hàm sx trên 700 chuỗi). Thêm ngày lễ (30/04, 01/05, 02/09, Tết…) = sửa ô đó ở SX
  Settings, áp cho cả hai loại lương từ lần tính sau.
- Tích thâm niên mà **thiếu phiếu tháng trước** (SPEC §7): Client Script ra NaN (tổng tiền hỏng), máy chủ coi tháng thiếu
  là 0 công.

`doi_chieu` (kiểm port trước khi bật) so theo **quy tắc của JS** (chỉ 1/1) để ngày lễ mới không bị báo là lệch port.

**Tham số**: hằng số đọc từ `SX Settings` (cùng chỗ lương khoán); ô trống thì dùng số của **quy chế 09/TB-HGC** (mục
dưới: ăn trưa 30.000, ăn tối 15.000, hệ số 1,2, chuyên cần 200.000 / 300.000 / 1.000.000, chuẩn 22, hỗ trợ 70.000, thâm
niên 5%, cao điểm 11, 12, 1; ăn đêm khi làm thêm trên 3 giờ — 08/12/2026). Số gõ cứng trong JS (ăn ca 20.000, ăn đêm 10.000) giữ ở
`ns.salaryday.JS` chỉ để kiểm port: `doi_chieu` và scripts/test-p1.py chạy máy chủ ở chế độ JS (`tham_so_js()`), rồi in
các chỗ máy chủ tính khác Client Script cũ.

**Quy trình bật** (một lần):

```bash
# 1) Đối chiếu từng tháng đã duyệt (không ghi gì, chỉ in bảng lệch + cảnh báo tham số khác JS)
bench --site site1.local execute ns.salaryday.doi_chieu --kwargs "{'thang':9,'nam':2026}"
bench --site site1.local execute ns.salaryday.doi_chieu --kwargs "{'thang':10,'nam':2026}"
# 2) CHỈ khi lệch = 0 trên mọi phiếu (phiếu tinhthuongthamnien=1 chỉ lệch đúng phần thâm niên — kế toán mới Lưu 1 lần —
#    được liệt kê riêng để kiểm) → bật:
bench --site site1.local set-config ns_tinh_lai_salaryday 1
bench restart
# 3) Tính lại một lượt mọi phiếu NHÁP của tháng đang chạy (hook chỉ tính phiếu ở lần lưu kế tiếp của nó):
bench --site site1.local execute ns.salaryday.tinh_lai_nhap --kwargs "{'thang':11,'nam':2026}"          # xem trước
bench --site site1.local execute ns.salaryday.tinh_lai_nhap --kwargs "{'thang':11,'nam':2026,'luu':1}"  # lưu thật
# 4) Thử: sửa 1 ô công trên /chamcong2 → mở phiếu đó trên Desk: tiền đã đúng, không cần bấm Lưu.
# 5) Tắt Client Script: Desk → Client Script → SalaryDay → bỏ tích Enabled. (Để chạy song song vẫn vô hại — máy chủ tính
#    lại lúc lưu và số máy chủ là số được ghi — nhưng ngày lễ hai bên CỐ Ý khác nhau, form có thể hiện số của JS trước
#    khi bấm Lưu, dễ nhầm.)
```

`tinh_lai_nhap`: chỉ phiếu nháp của tháng (đã duyệt / huỷ không đụng); lưu thật đòi P1 đang bật; phiếu lỗi khi lưu được
in ra, các phiếu khác vẫn lưu; chạy lại vô hại. Có lệch ở bước 1 → **không tự sửa công thức**, gửi lại bảng lệch.

## Phiếu lương (port từ app sx: D110 + D234)

Một view model (`ns/api/phieu_luong.py`) + một component (`components/phieu_luong.js`) cho cả hai nguồn lương, dùng
ở tab **Công & lương** của hồ sơ, nút **🧾 Xem** của bảng lương và trang công nhân — HR và công nhân nhìn đúng một con số.
Thứ tự như phiếu giấy (thẻ Phiếu lương của sx):

- **Thực nhận** (to) · ngày công / ngày SX (+ làm thêm, lương cơ bản với công nhật).
- **Thu nhập**: các khoản cộng (chỉ khoản khác 0) → **Tổng thu nhập**.
- **Khấu trừ** — luôn có, kể cả 0 đồng: **Bảo hiểm xã hội** (`bao_hiem` / `baohiem` của phiếu), **Các khoản phạt** + từng
  lỗi ngay bên dưới (lý do, số lượng × giá), **Tổng khấu trừ**. Đúng hai khoản controller sx / Client Script cộng vào
  tổng khấu trừ; phiếu cũ sửa tay mà tổng lệch → phần lệch hiện thành *Khấu trừ khác* (không sửa số phiếu). Màn nhân sự
  (không phải công nhân): phiếu **nháp** chưa trừ bảo hiểm mà hồ sơ có *Bảo hiểm (mức trừ/tháng)* → nhắc kiểm trước khi
  duyệt.
- **Thực nhận** (= tổng thu nhập − tổng khấu trừ, số của phiếu). Công nhật thêm dòng *Trong đó chuyển khoản* (`luongck`).
- **Lịch từng ngày** (yêu cầu 30/11/2026; từ 02/12/2026 nằm **ngay dưới Thực nhận** — đọc liền thu nhập → khấu
  trừ → thực nhận rồi mới tới chi tiết ngày): lưới tháng T2 → CN. Khoán: mỗi ô ghi **thu nhập
  ngày** của phiếu, viết gọn (`277,4k`, `15,4tr`); ngày có sản phẩm chưa có giá tô vàng. Công nhật: ô ghi **tiền ước
  tính của ngày** (ngày công + làm thêm + ăn ca) + giờ làm thêm (`345k +2h`). Phiếu công nhật chỉ lưu tiền cả tháng → tách
  bằng **đúng công thức tháng** (`ns.salaryday.tien_tung_ngay`, đặt cạnh `tinh_lai`: cùng hằng số SX Settings, cùng ngoại
  lệ Bình Dương / ăn ca tối / mã nhân viên; `test-tienngay.py` canh Σ các ngày = lương ngày công + làm thêm + ăn ca của
  công thức trên 600 phiếu ngẫu nhiên). Làm tròn từng ngày mà cộng tay vẫn ra đúng tổng. Dưới lịch: **Cộng các ngày** —
  khớp phiếu thì ✓; lệch (phiếu chưa tính lại theo chấm công mới, hoặc sửa tay) thì ghi cả số trên phiếu và nói rõ **tiền
  được trả là số trên phiếu**. Bảng chấm công thêm cột **Tiền ước tính** (Chủ nhật ghi ×1,2) + dòng *Cách ước tính*
  (1 công = lương cơ bản ÷ 26, Chủ nhật / mùng 1/1 × hệ số, 1 giờ làm thêm, ăn ca / ăn đêm — số của chính phiếu). Phiếu
  chưa có lương cơ bản thì không ước tính (ghi công như cũ). Ô có số là nút: **bấm → cuộn tới đúng ngày đó** ở bảng Từng
  ngày / Chấm công (dừng ngay dưới đầu cột đang dính, nháy vàng); đầu mỗi ngày khoán có **↑ Lịch** để quay lên. Chạy cả
  trong modal Xem phiếu (khung cuộn riêng). Ngày lễ tính như Chủ nhật (khoán: hệ số trên dòng ngày; công nhật: theo P1)
  số đỏ như Chủ nhật, bảng ghi *tính như Chủ nhật*.
- **Sản phẩm trong tháng** (khoán): gộp theo mã + cách làm + đơn giá; làm theo giờ mỗi mức một dòng (số GIỜ × đơn giá).
- **Từng ngày** (khoán, D234): bảng *Sản phẩm · SL · Đơn giá · Thành tiền*, mỗi ngày một nhóm — đầu ngày (thứ, chấm ăn),
  sản phẩm của ngày (giữ thứ tự ghi, làm theo giờ xuống cuối, giá cao trước), **Cộng ngày** = thu nhập ngày của phiếu,
  có hệ số / tiền ăn thì ghi phép tính (`lương SP 214.500 × 1,2 + tiền ăn 20.000`). Dòng chưa có giá ghi **⚠ chưa có giá**.
- **Chấm công từng ngày** (công nhật): ngày · thứ (Chủ nhật tô nền) · công · thêm giờ — số gốc của bảng chấm công.
- Ghi chú.

Nguyên tắc giữ từ sx: **mọi số tiền lấy nguyên từ phiếu** (controller sx / Client Script SalaryDay đã tính) — ns chỉ
gộp dòng để trình bày, không tính lại. Đọc mềm: site thiếu app sx / thiếu cột → không vỡ. Bảng vừa màn 360px (không
kéo ngang), đầu cột dính khi cuộn (cả trong modal). Lý do phạt của SalaryDay đọc mềm (ô `loi`/`noidung`/… rồi ô chữ
đầu tiên của bảng con); phạt của khoán đọc đúng ô `ly_do` (bản trước đọc nhầm `noi_dung` → rỗng).

### Công nhật có cả phiếu khoán — hai phiếu một tháng (sx D248, 03/12/2026)

App sx cho thêm **công nhật vào bảng ghi hộp công khoán** (SX Settings → *Công nhật thêm vào bảng ghi hộp*; người đầu
tiên: Đào Quang Thông, HR-EMP-00078). Người đó một tháng có **hai phiếu**: công nhật (`SalaryDay`) và khoán (`SX Phieu
Luong`); phiếu khoán của họ sx để **bảo hiểm 0** vì mức trên hồ sơ đã trừ ở phiếu công nhật. Phần hiển thị:

- **Phiếu khoán — dòng Bảo hiểm xã hội 0 đ**: ghi *Đã trừ 525.000 đ ở phiếu lương công nhật* (số lấy từ phiếu công nhật
  cùng tháng của chính người đó; phiếu đã huỷ không tính) thay cho *Tháng này không trừ*. Tháng đó chưa có phiếu công
  nhật → *Trừ ở phiếu lương công nhật* (không bịa số). Áp dụng ở cả ba nơi dùng component + **bản in** (thêm một dòng
  0 đồng đầu mục khấu trừ, kèm chú thích).
- **Màn nhân sự — dòng nhắc bảo hiểm** trên phiếu khoán nháp của người này: phiếu công nhật cùng tháng đã trừ → **không
  nhắc** (trước đây báo động giả mỗi tháng: "hồ sơ có mức mà phiếu chưa trừ"); chưa có phiếu công nhật / phiếu công
  nhật cũng chưa trừ → nhắc đúng chỗ cần kiểm.
- **Trang công nhân**: tháng có hai phiếu thì đầu trang ghi *Tháng này có 2 phiếu lương (công nhật + công khoán). Tổng
  thực nhận: …* (có phiếu nháp thì ghi *tạm tính*) — công nhân khỏi tự cộng. Tháng một phiếu không thêm gì.
- Chỉ là **chú thích** — mọi số tiền vẫn nguyên từ phiếu. Điều kiện: nhân viên có dòng ở bảng của sx **và** ô Bảo hiểm
  phiếu khoán đang 0 **và** phiếu không tích *Nhập tay bảo hiểm* (bộ phận lương đã quyết số cho phiếu đó thì hiện như
  mọi phiếu). Đọc mềm bảng `SX Cong Nhat Ghi Hop` của sx: site chưa migrate sx D248 → phiếu hiện như trước.
- Bảng lương tháng, tab *Công & lương*, cảnh báo thiếu phiếu: vốn tính theo **phiếu** (không theo bộ phận) nên người
  này có mặt ở cả tab Công nhật lẫn Công khoán — không đổi.
- Test: `test-phieuluong.py` (cờ + số, cùng tháng / đúng người, phiếu huỷ, nhập tay, người ngoài bảng, site thiếu bảng),
  `test-inphieu.py` (dòng in, tổng không đổi), `test-giaodien.mjs` (Chromium: hai phiếu + dòng tổng ở 360px, chú thích,
  ba trạng thái nhắc ở màn nhân sự, bản in) — đột biến 15/15. Build trang công nhân **ns-cn7**.
- Deploy: `git pull` → `bench restart` (không migrate). Cần app sx bản D248 đã migrate thì chú thích mới hiện.

## Công nhân đăng nhập xem phiếu lương (`/phieuluong`)

**Quy trình HR:** `/ns#/tai-khoan` (HR Manager) → chọn người → **＋ Tạo tài khoản** (SĐT lấy từ hồ sơ, sửa được) hoặc
tích nhiều người → **Tạo tài khoản cho người đã chọn**. Màn kết quả: mật khẩu (**chỉ hiện một lần**) + **QR đăng nhập
một chạm** — công nhân đứng đó quét bằng điện thoại của mình là vào, không gõ gì — + **📋 Sao chép link** (dán Zalo) /
**↗ Gửi qua Zalo…** (điện thoại: bảng chia sẻ) + **🖨️ In thẻ** (tên, mã NV, QR đăng nhập, địa chỉ ngắn, SĐT, mật khẩu).
Sau này: nút **🔗 Link đăng nhập** ở mỗi dòng (và ô tài khoản trong hồ sơ) — lấy lại ĐÚNG link cũ để gửi lại, xem link đã
dùng mấy lần, **🔄 Đổi link** khi gửi nhầm người. Mất thẻ / quên → **Cấp lại mật khẩu** (mật khẩu mới + link / QR mới +
đăng xuất mọi máy). Công nhân không quét được thì vẫn đăng nhập SĐT + mật khẩu ở `/phieuluong`; 👤 → Đổi mật khẩu
(`/update-password`).

### Nút 🔄 Nạp dữ liệu — lấy số mới không cần tải lại trang (08/12/2026)

**Vì sao:** trang giữ phiếu đã tải trong bộ nhớ (`st.cache`) và chỉ hỏi danh sách tháng MỘT lần lúc mở. Phòng lương vừa
sửa / vừa duyệt phiếu thì công nhân đang mở trang vẫn thấy số cũ — chuyển tháng qua lại cũng không đổi — mà trên điện
thoại (nhất là mở từ biểu tượng ngoài màn hình chính, không có thanh địa chỉ) ít ai biết cách tải lại trang.

**Làm gì:** nút **🔄 Nạp dữ liệu** (cao ≥ 44px) nằm **cạnh tên công nhân**, bên phải, trên ô chọn tháng; ngay dưới
nút, cuối dòng mã NV · bộ phận, là dòng nhỏ "Đã nạp HH:MM". *(Bản đầu trong ngày đặt nút ở hàng riêng dưới ô chọn
tháng; cùng ngày có yêu cầu "chuyển nút nạp dữ liệu lên cạnh tên công nhân" → `.ns-cn-chao-1` = tên | nút,
`.ns-cn-chao-2` = mã NV | giờ nạp. Tên dài thì tên xuống dòng, nút giữ nguyên cỡ; dòng giờ nạp viết ngắn để ghi vào
không làm dòng mã NV xuống dòng — bấm xong màn không giật.)* Bấm → `napLai()` trong `public/ns/cong_nhan.js`:

- hỏi lại máy chủ **cả** `ns.api.cong_nhan.cac_thang` (tháng mới xuất hiện, "Tạm tính" vừa thành đã duyệt, tháng bị
  rút) **lẫn** `ns.api.cong_nhan.phieu` của tháng đang xem; xoá số đã giữ của MỌI tháng (sang tháng khác cũng là số mới);
- **giữ nguyên tháng đang xem**; tháng đó không còn trên máy chủ thì về tháng mới nhất và sửa luôn `#yyyy-mm` trên địa chỉ;
- nút tắt, ghi "Đang nạp…" tới khi phiếu vẽ xong (bấm liên tiếp chỉ gọi một lượt);
- danh sách tháng lỗi (mất mạng, máy chủ bận) → báo đỏ "Chưa nạp được dữ liệu mới: <lý do>", **phiếu đang hiện giữ
  nguyên**, nút bật lại; danh sách về mà phiếu lỗi → ô phiếu ghi lỗi, dòng "Đã nạp …" bị xoá (chưa nạp trọn);
- lượt tải phiếu cũ còn dở mà về SAU lượt nạp thì bỏ (`st.dot` đếm lượt) — không đè số mới, không lọt vào bộ nhớ;
- HR quét thẻ xem thay (`?the=`) bấm nút vẫn hỏi đúng chủ thẻ (`thamSo()`).

Nút cũng có ở màn **"Chưa có phiếu lương nào"** (chờ phòng lương lập phiếu rồi bấm) và ở màn **báo lỗi lúc mở trang**
(trước đây mở đúng lúc rớt mạng thì chỉ còn cách tải lại cả trang) — hai màn này không có tên công nhân nên nút đứng
hàng riêng, giữa màn (`hangNap()`). Không thêm API, không đổi quyền: vẫn hai method
cũ, máy chủ tự suy nhân viên từ phiên đăng nhập.

Build trang công nhân **ns-cn9** (`cong_nhan.js` ↔ `www/phieuluong.py`). Deploy: `git pull` → `bench restart`.
Test: `scripts/test-giaodien.mjs` mục *công nhân: nút "Nạp dữ liệu"* (29 kiểm, có ảnh `cn-nap-truoc` / `cn-nap-sau`;
vị trí đo bằng toạ độ: cùng hàng và bên phải CHỮ của tên, trên ô chọn tháng, tên dài không bóp / đẩy nút, ghi giờ nạp
không xô màn) + 2 kiểm ở mục HR quét thẻ và màn chưa có phiếu; `scripts/server-thu.py` thêm `/__test/sua` (sửa ô số của
một bản ghi để giả "phòng lương vừa sửa"). Đột biến 28/28 (hành vi nạp) + 10/10 (vị trí cạnh tên).

### Người ĐÃ CÓ tài khoản phần mềm: gắn đúng tài khoản đó (05/12/2026)

Báo lỗi: *"những người đã có tài khoản sẵn trên phần mềm khi gán xem lương vào vẫn không xem được, báo là đăng xuất để
đăng nhập tài khoản công nhân"*.

- **Nguyên nhân.** `tai_khoan.tao` chỉ tìm tài khoản sẵn có theo **số điện thoại** (username / mobile_no / email giả).
  Nhân viên văn phòng, quản lý đăng nhập bằng **email** — tài khoản không mang SĐT (hoặc ghi kiểu `+84 …`) — nên tìm
  không ra, màn Tài khoản lặng lẽ tạo THÊM một tài khoản công nhân theo SĐT và gắn cái đó. Người ấy vẫn đăng nhập tài
  khoản quen dùng → `/phieuluong` thấy tài khoản có vai nhân sự mà không gắn hồ sơ nào → màn *"Đăng xuất để đăng nhập tài
  khoản công nhân"*. Quyền xem lương đã cấp đúng người nhưng **sai tài khoản**.
- **Sửa (chỗ gán):**
  - tìm theo SĐT cả khi số trên tài khoản viết kiểu khác (`+84 912 345 678`, `0912.345.678`);
  - SĐT không ra thì xem **hồ sơ có ghi sẵn tài khoản không**: `Employee.user_id` (ô *User ID* của ERPNext), rồi tài
    khoản có email = email trên hồ sơ. Có → **hỏi** *"Người này đã có tài khoản phần mềm … — gắn tài khoản đó?"* (còn
    nút *Vẫn tạo tài khoản mới theo SĐT*); **không tự gắn, không tự tạo thêm**;
  - hộp thoại **＋ Tạo tài khoản** có thêm ô **tìm tài khoản sẵn có** (gõ tên / email / SĐT → **Gắn**) cho hồ sơ không
    ghi gì; tài khoản đang gắn hồ sơ khác hiện rõ của ai, không có nút Gắn;
  - mọi lối gắn tài khoản sẵn có đều qua bước xác nhận tên chủ tài khoản, và lần gọi gắn nêu ĐÚNG tài khoản vừa hiện
    (`tao(tai_khoan=…, xac_nhan=1)`).
- **Gỡ cho người đang kẹt** (đã lỡ gắn tài khoản công nhân tạo thêm):
  - màn Tài khoản có **thanh vàng** *"N người được cấp xem lương bằng tài khoản KHÁC tài khoản phần mềm họ đang dùng"* +
    lọc **Gắn lệch tài khoản**; mỗi dòng nêu tài khoản đang dùng và nút **Chuyển sang tài khoản này** (một lần bấm + xác
    nhận: gỡ tài khoản cũ — tài khoản riêng thì khoá, như nút Gỡ — rồi gắn tài khoản quen dùng; `tao(thay=1)`);
  - hồ sơ không ghi User ID / email thì máy không tự biết: bấm **⇄ Đổi tài khoản** ở dòng đó → tìm tài khoản → Gắn.
    (Nút này có ở mọi dòng đã có tài khoản.)
  - `/phieuluong` với tài khoản có vai nhân sự chưa gắn hồ sơ: màn báo nay ghi rõ cách gỡ (*nhờ quản lý vào Nhân sự →
    Tài khoản … gắn tài khoản đã có*), vẫn giữ nút đăng xuất cho người thử thẻ công nhân.
- **Vì sao không cho `Employee.user_id` tự có quyền xem lương:** quyền xem lương là thứ quản lý CẤP, phải thấy được và
  gỡ được ở màn Tài khoản (`Employee.ns_tai_khoan`). `user_id` chỉ được ĐỌC để gợi ý; app vẫn không ghi `user_id`
  (ERPNext sẽ tự cấp role Employee — xem docstring `tai_khoan.py`). Tài khoản Desk được gắn KHÔNG bị thêm role *NS Cong
  Nhan* (role có trang chủ `/phieuluong` sẽ kéo người Desk sang đó mỗi lần đăng nhập) — họ mở `/phieuluong` khi cần.
- Mã: `ns/api/tai_khoan.py` (`_tim_user`, `_tk_ho_so`, `_tim_tai_khoan`, `tim_tk`, `tao(tai_khoan, tao_moi, thay)`,
  `_go_tk`; `danh_sach` / `cua_nv` trả `tk_ho_so`, `tong_hop.gan_lech`), `components/tai_khoan.js` (`hoiTao`, `hoiGan`,
  `capTheo`, `doiTaiKhoan`, `tkHoSoHtml`), `views/tai_khoan.js`, `views/ho_so.js`, `www/phieuluong.html`. Không đổi
  DocType, không patch. Build marker `/ns`: `ns-r5`.
- Test: `test-taikhoan.py` (+33: tái hiện đúng tình trạng bị báo rồi sửa; User ID / email hồ sơ / SĐT viết kiểu khác;
  không tự gắn; đổi tài khoản không làm mất liên kết giữa chừng; tài khoản hệ thống, tài khoản của hồ sơ khác, người đã
  nghỉ; `tim_tk` chỉ quản lý; site thiếu cột), `test-giaodien.mjs` (+26, Chromium: màn báo, thanh vàng + lọc, Chuyển sang
  tài khoản này, quen tay bấm Tạo theo SĐT không sinh tài khoản trùng, tìm rồi gắn, Huỷ không gắn, HR User không có
  nút, 390px không kéo ngang); thử phá 46/46.
- **Deploy**: `git pull` → `bench restart` (không migrate, không build). Sau đó quản lý mở **Nhân sự → Tài khoản**, xử lý
  các dòng báo vàng; ai không được báo vàng mà vẫn kẹt thì **⇄ Đổi tài khoản**.

### Link / QR đăng nhập một chạm (`/vaoluong?k=…` — `ns/api/dang_nhap.py`, DocType `NS Ma Dang Nhap`)

| | |
|---|---|
| Ai có link | **Chỉ tài khoản riêng của app** (mọi role ⊆ {NS Cong Nhan}, không Desk). Tài khoản dùng chung (QC có tài khoản sx, văn phòng có Desk) **không bao giờ** có link — ai cầm link sẽ vào được cả chức năng kia; thẻ của họ giữ QR `/phieuluong?the=` + mật khẩu |
| Mã | 24 ký tự ngẫu nhiên (144 bit). Lưu **mã hoá** (ô Password → `__Auth`) để HR chép lại link cũ; tra bằng SHA-256 (`ma_bam`, unique). Không bảng nào có bản rõ |
| Đăng nhập | Trang `/vaoluong` **không đọc mã, không đăng nhập**: Zalo / Messenger tự mở link để dựng ô xem trước — đăng nhập bằng GET là máy chủ app chat nhận phiên của công nhân. JavaScript trên máy công nhân POST mã về `ns.api.dang_nhap.vao` (allow_guest, chỉ POST, giới hạn 120 lượt / 10 phút / IP — rộng vì cả xưởng chung một IP Wi-Fi) → `login_as` → `/phieuluong` (thay trang có mã trong lịch sử). Trang tự chứa, `no-referrer`, không tải gì từ máy chủ khác; `<head>` chung chung |
| Kiểm lại mỗi lần vào | Mã khớp + tài khoản đang bật + vẫn là tài khoản riêng (được thêm role sau này → link thôi dùng được) + vẫn gắn đúng hồ sơ. Sai bất cứ điều gì → một câu chung "link không còn dùng được" |
| Máy đang đăng nhập người khác | Trang **hỏi trước** ("Máy này đang đăng nhập tài khoản X — mở phiếu lương của Y?"); đồng ý mới bỏ phiên của X **trên máy đó** rồi vào |
| Thu hồi | **🔄 Đổi link** (gửi nhầm người): link + QR cũ chết ngay **và đăng xuất mọi máy** của tài khoản (người nhận nhầm đã bấm cũng bị đá ra), mật khẩu giữ nguyên. **Cấp lại mật khẩu**: đổi cả link + đăng xuất mọi máy (mất thẻ). **Khoá**: link không vào được (mở khoá thì dùng lại). **Gỡ**: xoá luôn link |
| Phiên | Phiên Frappe bình thường — hết hạn theo *System Settings → Session Expiry*; hết thì bấm lại link (link không hết hạn) |
| Xem / thu hồi trên Desk | `/desk/ns` → *Link đăng nhập công nhân* (System Manager): ai có link, dùng lần cuối, số lần; xoá bản ghi = thu hồi |

Site **chưa migrate** DocType mới: tạo tài khoản vẫn chạy như cũ (thẻ in QR `/phieuluong?the=`, đăng nhập bằng mật
khẩu); nút 🔗 báo chạy `migrate`.

**Thiết kế (kiểm ở server, test trong `scripts/`):**

| | |
|---|---|
| Gắn tài khoản ↔ hồ sơ | Custom Field **`Employee.ns_tai_khoan`** (Link User, unique, chỉ đọc trên Desk; cấp / gỡ ở `#/tai-khoan`). **Không dùng `Employee.user_id`**: ERPNext gắn user_id thì mỗi lần lưu hồ sơ tự cấp role `Employee` — role đang có quyền **ghi SalaryDay** (§8) và vào Desk |
| Role **`NS Cong Nhan`** | Không vào Desk → Website User; `home_page = phieuluong` (đăng nhập xong vào thẳng phiếu). Tạo khi thiếu ở after_install / after_migrate, **không sửa role đã có** (không ship qua fixtures — bài học sx D105). Quyền xem lương **không** dựa vào role mà dựa vào liên kết |
| Tài khoản | username = mobile_no = SĐT chuẩn hoá `0xxxxxxxxx`; email giả `{SĐT}@{tên miền}` — tên miền: `site_config ns_ten_mien_user` → `SX Settings.ten_mien_user` (cùng tài khoản app sx cấp) → `sx.local`/`ns.local`. Mật khẩu 8 ký tự đọc được (bỏ 0 O o 1 l I i) |
| SĐT đã có tài khoản | Không tự gắn: hiện tên chủ tài khoản, HR xác nhận mới gắn (SĐT gõ nhầm = lộ lương cho người khác). Tài khoản có Desk thì không thêm role (role có home_page sẽ kéo cả người dùng Desk sang `/phieuluong`) |
| Tài khoản dùng chung | (QC có tài khoản sx, văn phòng có Desk) chỉ **Gắn / Gỡ**; cấp lại mật khẩu / khoá chỉ với tài khoản riêng của app (mọi role ⊆ {NS Cong Nhan}) — không bao giờ đụng Administrator / tài khoản khác |
| Công nhân thấy gì | Chỉ hồ sơ gắn với **phiên đăng nhập** (trình duyệt không gửi mã nhân viên); tài khoản khoá / chưa gắn → chặn. Phiếu **đã duyệt** và phiếu **tạm tính** (nháp — khoán lẫn công nhật): tháng ghi *Tạm tính T12/2026*, phiếu ghi **Tạm tính** + "số còn có thể thay đổi". Phiếu huỷ không bao giờ |
| Phiếu khoán chạy thử | Phiếu **công khoán trước tháng 11/2026** là chạy thử (số chưa chính xác) → công nhân **không bao giờ** thấy: không có trong danh sách tháng, gọi thẳng API tháng đó cũng rỗng; màn *xem như công nhân* của phòng nhân sự cũng vậy (đúng màn công nhân thấy). Phòng nhân sự vẫn xem phiếu cũ ở `/ns` (hồ sơ → Công & lương, bảng lương). Công nhật không giới hạn. Trang công nhân khoán ghi "Phiếu lương khoán xem từ tháng 11/2026"; màn Tài khoản cũng báo. Đổi mốc: `bench --site site1.local set-config ns_cong_nhan_khoan_tu "12/2026"`; bỏ giới hạn: `… set-config ns_cong_nhan_khoan_tu 0`; gõ sai → về 11/2026 |
| Phiếu tạm tính | **Mặc định bật**. Tắt (công nhân chỉ thấy phiếu đã duyệt): `bench --site site1.local set-config ns_cong_nhan_xem_nhap 0`. Công nhật (SalaryDay) nháp khi P1 **chưa bật**: tiền chỉ được tính lại khi kế toán lưu phiếu trên Desk, còn bảng chấm công thì `/chamcong2` ghi ngay → phiếu ghi thêm *"Tiền công nhật được tính lại khi phòng lương cập nhật phiếu — có thể chưa gồm những ngày công mới chấm"* (bật P1 — `ns_tinh_lai_salaryday 1` — là hết). Số luôn lấy nguyên từ phiếu, không tự tính lại: HR ở `/ns` thấy cùng con số |
| Xem như công nhân | HR (HR User trở lên) mở `/phieuluong?nv=<mã NV>` (nút 👁 ở `#/tai-khoan` và hồ sơ) hoặc quét thẻ — thấy đúng màn công nhân đang thấy, kể cả phiếu tạm tính; nếu đã **tắt** cho công nhân xem tạm tính thì HR vẫn thấy phiếu tạm tính, có ghi **"Công nhân chưa thấy phiếu này — chỉ hiện với công nhân sau khi duyệt"**. Người không phải HR thêm `?nv=` thì bị bỏ qua |
| Quyền màn Tài khoản | Xem: HR User / HR Manager / System Manager. Tạo / cấp lại / khoá / gỡ: **HR Manager / System Manager** |
| Gỡ | Hết xem lương ngay; tài khoản riêng bị khoá luôn (không để tài khoản mồ côi), tài khoản dùng chung chỉ bỏ role NS |

QR trên thẻ: tài khoản riêng của app → **link đăng nhập một chạm** (quét là vào); tài khoản dùng chung → **địa chỉ
trang + mã NV chủ thẻ** `/phieuluong?the=<mã NV>`. Chữ in trên thẻ luôn là địa chỉ ngắn `…/phieuluong` để gõ tay (không
in mã). QR và mật khẩu đều là chìa khoá — thẻ dặn giữ kỹ, mất thẻ thì **Cấp lại** (đổi cả hai). HR cấp lại mật khẩu thì
Frappe gửi thông báo "mật khẩu đã đổi" tới email giả (không ai nhận) — đúng như tài khoản sx.

**Quét thẻ khi điện thoại đang đăng nhập sẵn** (Safari giữ phiên — hay gặp khi phòng nhân sự quét thử thẻ trên máy
mình; trước bản này ra "Tài khoản chưa gắn với hồ sơ nhân viên"):

| Đang đăng nhập bằng | Quét thẻ của X thì thấy |
|---|---|
| chưa đăng nhập | trang đăng nhập → đăng nhập xong **quay lại đúng thẻ** (`redirect-to` giữ `?the=`) |
| chính X | phiếu lương của X |
| tài khoản phòng nhân sự | phiếu của X ở chế độ **xem như công nhân** — có cả phiếu tạm tính — + thanh "Thẻ của X…" + nút **Đăng xuất để thử đăng nhập bằng thẻ** |
| người khác (không phải HR) | "Thẻ này không phải của tài khoản đang đăng nhập" + tên tài khoản đang đăng nhập + nút **Đăng xuất để đăng nhập bằng thẻ này** — không tải phiếu nào, không nói thẻ của ai (mã trên địa chỉ ai cũng gõ được) |

Thẻ in trước bản này (QR là `/phieuluong` trơn hoặc `?the=`) vẫn dùng bình thường (đăng nhập bằng mật khẩu); muốn
quét là vào thì in lại thẻ từ **🔗 Link đăng nhập → 🖨️ In thẻ** (thẻ không có mật khẩu — ghi "mật khẩu đang dùng"),
hoặc chỉ cần gửi link qua Zalo.

## Phiếu lương công nhật (`SalaryDay`) + danh mục lỗi phạt thuộc app ns (01/12/2026)

Yêu cầu: "viết lại phần phiếu lương công nhật vào app ns" (+ "đưa luôn vào" danh mục lỗi phạt). Trước đây `SalaryDay` (+ bảng
con `SalaryDayDetail` — chấm công, `SalaryPhat` — lỗi phạt) và danh mục lỗi phạt `SalaryLoiPhat` (dòng `SalaryPhat.loiphat`
trỏ tới) là custom DocType tạo tay trên Desk (module Projects), công thức nằm trong Client Script (chỉ chạy khi mở phiếu trên
Desk và bấm Lưu). Nay:

- **Định nghĩa trong code ns** (`ns/ns/doctype/salaryday`, `salarydaydetail`, `salaryphat`, `salaryloiphat`), **chép nguyên
  từ site**: dựng bằng `scripts/nap_salaryday.py` từ tệp xuất của `ns.setup.xuat_salaryday.run` (01/12/2026: 51 + 3 + 6 + 4
  field, 377 phiếu, 1 lỗi phạt). Chỉ đổi module Projects → NS và bỏ "custom"; tên, field, thứ tự, quyền, naming series
  `PLC`, nộp duyệt, các `fetch_from` từ hồ sơ (lương cơ bản, bảo hiểm, hỗ trợ, tài khoản ngân hàng) **giữ nguyên**. Dữ liệu
  ở nguyên bảng cũ — không chuyển dữ liệu. Quyền chỉnh ở Role Permission Manager (Custom DocPerm — SalaryDay 9 dòng, SalaryLoiPhat 4 dòng), mẫu in
  "Phiếu lương công nhật" giữ nguyên. Danh mục lỗi phạt giữ nguyên cách đặt tên (mã ngẫu nhiên, cho đổi tên) — chỉ là danh
  mục, không tính gì (tiền phạt trên phiếu = số lượng × giá tiền của dòng phiếu, như Client Script cũ).
- **Tiền luôn tính ở máy chủ**: controller `SalaryDay.validate` → `ns.salaryday.tinh_lai` mỗi lần phiếu được lưu từ bất cứ
  đâu (Desk, `/chamcong2`, `/chamcong`, `/luong`, API) — không cần mở phiếu bấm Lưu, thâm niên ra ngay lần lưu đầu, ngày lễ
  tính như Chủ nhật. Công thức đã kiểm bằng chính Client Script của site (mục P1 bên dưới). Gặp dữ liệu lạ thì **không chặn
  lưu công** (ghi Error Log + báo trên form). Không còn công tắc P1.
- **Client Script `SalaryDay` bị tắt** khi migrate (patch `ns.patches.salaryday_thanh_cua_ns` — chỉ tắt, không xoá; chỉ khi
  DocType đã chuyển xong).
- `/chamcong2`, `/chamcong`, `/luong` (Web Page trong DB) **giữ nguyên** — mọi field chúng dùng đều còn (test kiểm).
- Lệnh xuất lấy kèm mọi DocType TẠO TAY mà họ SalaryDay trỏ tới qua ô Link (cả bảng con, cả DocType tạo tay chúng lại
  trỏ tới — chỉ định nghĩa + số bản ghi, không dữ liệu; khoá `lien_ket` ghi ai trỏ tới đâu). Công cụ dựng chỉ nhận
  `NAP.NHAN` = SalaryDay + SalaryLoiPhat (kèm bảng con); DocType khác trong tệp → "bỏ qua". Hiện không còn DocType tạo tay
  nào ngoài ns được trỏ tới (Employee, Company, Department, User là của app).
- Desk → NS, thẻ **Lương**: Phiếu lương công nhật · Danh mục lỗi phạt.
- Từ nay DocType không sửa được trên Desk (đã là DocType của app): thêm field → Customize Form (Custom Field), hoặc sửa
  code ns. Site đổi DocType → xuất lại → `python3 scripts/nap_salaryday.py <tệp>` → test.
- **Chặn migrate khi site lệch** (`ns/setup/kiem_truoc_migrate.py`, hook `before_migrate`): migrate THAY định nghĩa trên
  site bằng tệp của ns — field / vai trò mà site thêm vào DocType tạo tay SAU lần xuất sẽ mất lặng lẽ. Trước khi Frappe
  đụng vào, hook so từng DocType ns ship mà site còn để "tạo tay": thấy field / vai trò tệp ns không có → **dừng migrate,
  chưa đổi gì**, in rõ thiếu gì + lệnh xuất lại. DocType đã thuộc app thì không kiểm. Cần migrate gấp, chấp nhận mất phần
  đó: `bench --site site1.local set-config ns_bo_kiem_doctype 1` (xong đặt lại 0).

**Cập nhật lên site:**

```bash
cd ~/frappe-bench/apps/ns && git pull && cd ~/frappe-bench
bench --site site1.local migrate      # nạp DocType (Projects → NS) + patch tắt Client Script
bench restart
# tính lại phiếu NHÁP tháng đang chạy theo công thức máy chủ — xem trước rồi lưu:
bench --site site1.local execute ns.salaryday.tinh_lai_nhap --kwargs "{'thang':12,'nam':2026}"
bench --site site1.local execute ns.salaryday.tinh_lai_nhap --kwargs "{'thang':12,'nam':2026,'luu':1}"
```

Kiểm: Desk → SalaryDay, SalaryLoiPhat → *Module* = NS; mở một phiếu nháp, sửa ô công trên `/chamcong2` → phiếu đã đúng
tiền không cần bấm Lưu. `scripts/test-salaryday-doctype.py` canh: tệp ns = định nghĩa site từng thuộc tính, mọi cột DB
còn field, field các Web Page dùng còn đủ, controller tính / không chặn lưu (danh mục lỗi phạt không tính gì), hook P1 cũ
nhường controller, patch chỉ tắt Client Script của SalaryDay khi DocType đã chuyển, công cụ dựng chỉ nhận đúng NHAN, chặn
migrate khi site lệch. `scripts/test-xuat.py` canh lệnh xuất: đủ, chỉ đọc, không lộ dữ liệu. Thử phá: 12/12 + 13/13 + 7/7.

## Bảng lương tháng: nhập Ngày sản xuất, duyệt, in phiếu (01/12/2026)

Yêu cầu: "nhập ngày sản xuất cho phiếu lương công nhật và công khoán; quản trị viên duyệt phiếu lương hàng loạt hoặc từng
phiếu trên app; in phiếu lương công nhật và công khoán — mẫu chuyên nghiệp". Tất cả ở `/ns` → **Bảng lương tháng**
(`views/luong.js`), máy chủ `ns/api/xu_ly_luong.py`, trang in `ns/www/inphieuluong.*` + `ns/in_phieu.py`.

- **Ngày sản xuất** (phòng nhân sự — mọi vai HR): gõ ở cột *Ngày SX* từng dòng, hoặc ô *Ngày sản xuất* phía trên → *Ghi
  cho phiếu nháp đang xem* (hỏi lại trước; tuỳ chọn *chỉ phiếu chưa nhập* — không ghi đè số đã có). Chỉ phiếu **nháp**;
  số nguyên từ 1 tới số ngày của tháng. Lưu qua controller của phiếu → chuyên cần, hỗ trợ việc làm tính lại ngay. Thẻ
  *Nháp* đếm phiếu chưa nhập; bộ lọc *Nháp chưa nhập ngày SX*.
- **Duyệt** (chỉ HR Manager / System Manager — máy chủ kiểm lại): nút *✅ Duyệt* từng dòng, trong phiếu (*Xem*), hoặc
  tick chọn nhiều dòng → *Duyệt N phiếu nháp* (không chọn = mọi phiếu nháp đang xem). Hỏi lại kèm số phiếu + tổng thực
  nhận. **Chặn**: phiếu chưa nhập Ngày sản xuất (trống = chuyên cần / hỗ trợ việc làm tính sai), một người hai phiếu một
  tháng (duyệt cả hai là trả hai lần), phiếu công nhật khi site chưa migrate SalaryDay vào ns; phiếu khoán còn nợ đơn giá
  bị chính app sx chặn (D99). Phiếu lỗi liệt kê từng phiếu + lý do, phiếu khác vẫn duyệt (mỗi phiếu một savepoint).
  Công nhật: *Trạng thái* "Dự thảo" → "Đã duyệt". Huỷ duyệt để sửa: mục 08/12/2026 bên dưới.
- **In** — trang `/inphieuluong?loai=nhat|khoan&names=…&kho=a4|a5` (vai HR; khách → đăng nhập rồi quay lại; công nhân →
  403). Nút *🖨️ In* ở từng dòng, trong phiếu, hồ sơ → *Công & lương* (cả khoán), hoặc tick chọn → *In N phiếu* (không
  chọn = mọi phiếu đang xem). Mẫu: đầu phiếu công ty (tên / MST / ĐT / logo từ Company mặc định; site_config
  `ns_in_ten_cong_ty` ghi đè tên in; địa chỉ — xem mục 03/12/2026 bên dưới) · PHIẾU LƯƠNG tháng, số phiếu, dấu *Đã duyệt* / *Tạm tính* · họ tên, mã, bộ phận,
  hình thức · 4 chỉ số (ngày SX, ngày công, làm thêm / số mã hàng, lương cơ bản / lương SP) · hai bảng *thu nhập* /
  *khấu trừ* (lý do phạt) + hai dòng tổng thẳng hàng · **THỰC NHẬN** + **bằng chữ** + chuyển khoản / tiền mặt · khoán:
  bảng sản lượng (mã, cách làm, số lượng, đơn giá, thành tiền; làm theo giờ; dòng chưa có giá tô đỏ) + dòng *phụ trội
  Chủ nhật / ngày lễ* để cộng ra đúng lương sản phẩm · khổ A4: chấm công / thu nhập từng ngày (3 cột, ngày Chủ nhật / lễ
  tô) · chữ ký Người lập biểu, Kế toán, Giám đốc, Người nhận lương · phiếu nháp có dấu chìm **TẠM TÍNH**. Khổ **A4** = 1
  phiếu / trang, đủ chi tiết; **A5** = 2 phiếu / tờ A4 (đường cắt), bản gọn. Số trên phiếu in lấy từ CÙNG view-model với
  `/ns` và `/phieuluong`.

Test: `scripts/test-xuly.py` (quyền, phiếu nháp / đã duyệt / huỷ, số sai, tháng 2, trùng, chưa migrate, lỗi từng phiếu
lùi savepoint), `scripts/test-inphieu.py` (bằng chữ 27 số mẫu, số liệu từng phiếu, trang: quyền, thứ tự, khổ, thoát
HTML), `scripts/test-giaodien.mjs` (gõ ngày SX từng dòng / cả tháng, chọn dòng, In mở đúng phiếu, Duyệt, HR User không
thấy nút Duyệt, công nhân 403; huỷ duyệt để sửa — mục dưới); in thử ra PDF bằng Chromium: A4 đúng 1 trang / phiếu, A5 đúng 2 phiếu / trang; thử phá
19/19.

### Huỷ duyệt để sửa — từng phiếu / hàng loạt (08/12/2026)

Hỏi: *"Phiếu lương khoán đã duyệt nhưng muốn thay đổi về giá sản phẩm hoặc hình thức làm (Tay / máy) có được không?"* →
*"làm cho tôi nút thực hiện hàng loạt như khi duyệt nữa"*.

- **Vì sao là "huỷ + bản sửa"** chứ không mở khoá phiếu: Frappe không cho chứng từ đã duyệt quay về nháp (docstatus 1 →
  0), và tiền trên phiếu được tính trong `validate` — thứ không chạy lại trên phiếu đã duyệt. Lối hợp lệ duy nhất là
  **Cancel + Amend** của Desk: phiếu cũ thành *Đã huỷ* (còn nguyên làm vết), bản **nháp** mới chép toàn bộ nội dung,
  nối `amended_from`, tên **`<tên cũ>-1`** (sửa lần nữa → `-2`). Nút này làm đúng hai bước đó trong một lần bấm, cho
  nhiều phiếu, và bắt ghi lý do. (`SalaryDay` còn không có quyền Cancel / Amend trên Desk — trước đây không huỷ được.)
- **Dùng** (chỉ HR Manager / System Manager; HR User không thấy nút, máy chủ kiểm lại):
  - **hàng loạt**: tick các phiếu *Đã duyệt* → **↩ Huỷ duyệt N phiếu đã chọn**. Khác nút Duyệt / In: **không tick thì
    nút tắt** — không có lối "không chọn = tất cả" cho việc mở lại lương đã chốt;
  - **từng phiếu**: nút **↩ Huỷ duyệt** trên dòng, hoặc **↩ Huỷ duyệt để sửa** trong hộp *Xem* phiếu;
  - hộp hỏi nêu số phiếu, tổng thực nhận, tên người + số phiếu, bốn hậu quả, và **ô lý do bắt buộc** (≥ 5 ký tự sau khi
    gộp khoảng trắng, ≤ 300) — nút đỏ chỉ bật khi có lý do; *Không huỷ* / ✕ / bấm nền = không làm gì;
  - bảng kết quả luôn hiện: tên bản nháp mới, **việc làm tiếp** theo loại lương, phiếu bị bỏ qua / lỗi (từng phiếu +
    lý do), và phiếu nào **dựng lại ra số khác số đã duyệt** (cấu hình / hồ sơ đã đổi từ lúc duyệt).
- **Sửa gì ở đâu sau khi huỷ duyệt**:
  - *khoán* — hình thức làm (tay / máy), sản lượng, người: sửa **bảng ghi hộp** của ngày đó bên app sx rồi lưu → phiếu
    nháp tự cập nhật (sx ghi theo người + tháng nên vào đúng bản `-1`). **Giá**: sửa bảng đơn giá rồi bấm **💱 Tính lại
    giá** ở bảng này (mục kế bên dưới — xem trước rồi ghi; ô đơn giá trên phiếu chỉ đọc). Cần app sx từ **D250** để
    việc gỡ ngày / áp giá đi theo bản nháp mới, **D251** cho nút Tính lại giá, **D252** để lưu lại bảng ghi hộp
    của một ngày khi những người làm cùng ngày vẫn có phiếu đã duyệt (ngày của họ không đổi thì sx bỏ qua họ; có đổi thì
    dừng và nêu chỗ khác — trước D252 phải huỷ duyệt phiếu của mọi người trong ngày);
  - *công nhật* — công: màn Chấm công; khoản khác: mở phiếu trong ERPNext;
  - xong thì **Duyệt lại** ở bảng này (các chặn của nút Duyệt vẫn áp dụng).
- **Máy chủ** `ns.api.xu_ly_luong.huy_duyet(loai, names, ly_do)`: `guard_quan_ly()` dòng đầu; mỗi phiếu một savepoint —
  huỷ phiếu, `frappe.copy_doc` + `amended_from` + `insert` (controller tính lại), ghi **bình luận lý do** (đã thoát HTML)
  lên CẢ phiếu cũ lẫn bản nháp; dựng bản nháp lỗi thì việc huỷ cũng lùi (không mất phiếu giữa chừng). Chỉ phiếu
  docstatus 1: nháp / đã huỷ → *bỏ qua* kèm lý do. **Chặn**: công nhật có *Trạng thái* "Đã chi trả" (tiền đã ra quỹ);
  công nhật khi máy chủ chưa tính SalaryDay; chứng từ khác đang trỏ vào phiếu (Frappe chặn huỷ — báo ở từng phiếu).
  Bản nháp công nhật có *Trạng thái* "Dự thảo"; khoán do controller sx tự ghi "Nháp".
- **Hệ quả đã cân nhắc** (hộp hỏi nói rõ cho người bấm):
  - công nhân thấy lại phiếu ở dạng **Tạm tính** tới khi duyệt lại; phiếu đã in / đã ký là theo số cũ;
  - app ketoan đọc phiếu sống (docstatus < 2) nên tự theo bản mới — nhưng **đã chi lương theo số cũ thì phải báo kế
    toán**, app không biết tiền đã chi hay chưa (ngoài ô "Đã chi trả" của công nhật);
  - link / báo cáo lưu tên phiếu cũ sẽ trỏ vào phiếu *Đã huỷ*; bản mới tìm theo người + tháng;
  - site đặt *Amend naming* của DocType thành "Default Naming" thì phiếu khoán (tên theo người + tháng) không tạo được
    bản sửa trùng tên → lỗi báo ở từng phiếu, phiếu **vẫn đã duyệt** (savepoint lùi). Mặc định Frappe là thêm đuôi `-1`.
- Mã: `ns/api/xu_ly_luong.py` (`huy_duyet`, `_huy_de_sua`), `views/luong.js` (`hoiLyDoHuy`, `huyDuyetPhieu`, nút
  `#l-huy-duyet` / `data-huy-duyet` / `data-huy-duyet-phieu`), `lib/api.js` (`luong.huyDuyet`). Không đổi DocType, không
  patch. Build marker `/ns`: `ns-r6`.
- Test: `test-xuly.py` (+25: quyền, lý do, nháp / đã huỷ / không có, Đã chi trả, tên `-1` → `-2`, bảng con chép đủ,
  bình luận hai phía + thoát HTML, dựng lỗi → lùi, bị chứng từ khác trỏ vào, đổi số, công nhật chưa tính ở máy chủ),
  `test-giaodien.mjs` (+26, Chromium: HR User không có nút ở cả ba chỗ; không tick thì nút tắt; hộp hỏi + lý do ngắn;
  Không huỷ / ✕ không gọi máy chủ; hàng loạt, trên dòng, trong hộp Xem; bảng tải lại ra bản nháp mới; khoán chỉ sang
  bảng ghi hộp / bảng đơn giá; bảng có hai phiếu đã duyệt — nút trên dòng chỉ đụng đúng dòng; tick lẫn nháp + đã duyệt —
  chỉ phiếu đã duyệt được gửi; 390px không kéo ngang); thử phá 33/33.
- **Chưa thử trên bench thật** — bài test chạy trên Frappe giả (đã đối chiếu `copy_doc`, `_set_amended_name`,
  `validate_amended_from` với mã Frappe v16). Lần đầu dùng: huỷ duyệt MỘT phiếu, xem bản `-1` rồi mới làm hàng loạt.
- **Deploy**: `git pull` → `bench restart` (không migrate, không build); cập nhật app **sx (D250)** cùng lúc.

### 💱 Tính lại giá — phiếu khoán nháp theo bảng đơn giá, có xem trước (08/12/2026)

Hỏi: *"Khi sửa đơn giá, phiếu lương nháp có tự cập nhật theo bảng giá mới không?"* — **Không** (bên app sx giá chốt vào
bảng ghi hộp lúc lưu từng ngày; sửa bảng đơn giá chỉ ảnh hưởng lần lưu sau) → *"làm thêm cho tôi nút đó"*.

- **Dùng** (chỉ HR Manager / System Manager; HR User không thấy nút, máy chủ kiểm lại): Bảng lương tháng → tab **Công
  khoán** → **💱 Tính lại giá**. Tick phiếu thì chỉ tính các phiếu đã tick; **không tick = mọi phiếu đang xem** (an toàn
  vì bước đầu chỉ là xem trước). Tab Công nhật không có nút (công nhật không theo bảng đơn giá).
- **Hai bước, không có lối tắt**:
  1. **Xem trước** — không ghi gì. Hộp hiện: số phiếu nháp sẽ đổi + **tổng chênh thực nhận** (có dấu +/−); bảng *Mã hàng
     đổi giá* (mã · cách làm, giá đang ghi → giá bảng, số lượng, số phiếu, chênh chưa hệ số); bảng *Từng người* (lương SP
     và thực nhận cũ → mới, chênh; dưới tên là số phiếu + mã nào đổi). Người không lệch giá không có dòng.
  2. **💾 Ghi giá mới cho N phiếu** — máy chủ tính lại lần nữa; ra **khác số vừa xem** (ai đó vừa sửa bảng giá / phiếu) thì
     **dừng, không ghi gì**, báo hai con số, bấm Tính lại giá để xem lại. *Không ghi* / ✕ = không làm gì.
- **Hộp cũng nói rõ những thứ KHÔNG đổi** (để không ai tưởng đã xong):
  - **phiếu ĐÃ DUYỆT đang lệch giá bảng** — liệt kê tên + chênh; muốn đổi thì **↩ Huỷ duyệt** trước rồi bấm lại;
  - dòng đang **0 đồng** (nợ đơn giá) mà bảng đã có giá → việc của nút **Áp giá** bên app sx (Quản lý → Nợ đơn giá);
  - mã mà bảng đơn giá **không còn giá** (xoá dòng / để giá tạm) → **giữ nguyên giá đang ghi**, nêu mã + số lượng;
  - phiếu không tính được (lỗi của riêng phiếu đó).
- **Giá nào được lấy**: đúng luật của bảng ghi hộp bên sx — bảng đơn giá **có hiệu lực cho ngày của từng dòng** (đổi giá
  từ ngày 15 thì thêm bảng mới hiệu lực từ 15, các ngày trước giữ giá cũ), ưu tiên giá riêng theo cách làm (tay / máy).
  Tiền trên phiếu do controller của phiếu tính lại (hệ số Chủ nhật / lễ, thâm niên…). Bảng ghi hộp của các ngày đó và
  tổng lương sản phẩm của ngày được sửa theo; mỗi phiếu có một bình luận ghi mã nào đổi, giá cũ → mới.
- **Máy chủ** `ns.api.xu_ly_luong.tinh_lai_gia(names, ghi=0, chenh=None)`: `guard_quan_ly()` dòng đầu (cả xem trước
  cũng chỉ quản trị viên — bản xem trước là tiền lương của nhiều người); gọn danh sách tên (bỏ trùng / rỗng, tối đa
  500); **không tự tính** — nạp mềm `sx.api.tinhlaigia.tinh_lai` (app sx **D251**) và trả nguyên kết quả. Site chưa có
  app sx / sx bản cũ → báo "cần bản D251", không nổ ImportError. `ghi` từ HTTP là chuỗi: `"0"` vẫn là xem trước.
- **Vì sao luật nằm bên sx**: giá, bảng hiệu lực, cách làm, giá tạm, bảng ghi hộp đều là của sx — ns tự tính sẽ thành
  hai bộ luật lệch nhau. ns chỉ giữ quyền + giao diện.
- Sau **↩ Huỷ duyệt** phiếu khoán, bảng kết quả nay chỉ sang nút này cho việc đổi giá (trước: "lưu lại bảng ghi hộp").
- Mã: `ns/api/xu_ly_luong.py` (`tinh_lai_gia`), `views/luong.js` (`tinhLaiGia`, `thanTinhGia`, nút `#l-tinh-gia`, hộp
  `#l-tg-*`), `lib/api.js` (`luong.tinhLaiGia`), `shell.css` (`.ns-xuong-dong` — ô tên + chú giải dài tự xuống dòng để
  bảng vừa khung). Không đổi DocType, không patch. Build marker `/ns`: `ns-r7`.
- Test: `test-xuly.py` (+12: quyền kể cả xem trước, tên gọn, `ghi` chuỗi, rỗng / quá 500, sx bản cũ / không có sx,
  site chưa có bảng, kiểm quyền trước khi nạp sx), `test-giaodien.mjs` (+22, Chromium, sx giả trả đúng dạng kết quả:
  HR User không có nút; ẩn ở tab Công nhật; phiếu đã duyệt → không có nút Ghi + nêu phiếu lệch; xem trước không ghi;
  Không ghi; bảng giá đổi giữa lúc xem và lúc ghi → từ chối; ghi → bảng kết quả → bảng lương tải lại số mới; tick một
  phiếu chỉ gửi phiếu đó; máy tính bảng vừa khung; 390px không kéo ngang); thử phá 36/36. Luật tính: test bên sx
  (`test-tinhlaigia.py`, 46 kiểm, đột biến 41/41).
- **Chưa thử trên bench thật.** Lần đầu: tick MỘT phiếu nháp → xem trước → ghi → mở phiếu đó đối chiếu, rồi mới làm cả
  bảng.
- **Deploy**: `git pull` → `bench restart` ở **cả hai app sx (D251) và ns** (không migrate, không build).

### 🔍 Tìm theo tên / mã nhân viên ngay trên bảng (08/12/2026)

Hỏi: *"app ns tab lương thêm phần tìm kiếm theo tên công nhân"*.

- **Dùng**: Bảng lương tháng (cả tab Công nhật và Công khoán; HR User cũng có) → ô **🔍 Tìm tên / mã nhân viên** ở đầu
  hàng lọc. Gõ tới đâu bảng lọc tới đó, không phải bấm Enter, không gọi lại máy chủ (lọc trên các dòng đã tải).
- **Luật khớp**: bỏ dấu, không phân biệt hoa / thường, bỏ khoảng trắng thừa; khớp **một đoạn liền** của "tên + mã nhân
  viên". `thong`, `THÔNG`, `Đào`, `dao quang`, `00078`, `hr-emp-00078` đều ra Đào Quang Thông. Gõ ngược thứ tự
  (`quang dao`) thì không ra — tên gõ theo thứ tự tự nhiên, khớp từng chữ rời sẽ ra thừa người (`van an` dính cả "Hoàn").
  Gõ không dấu `lan` ra cả Lan lẫn Lân (cố ý: thà thừa một dòng còn hơn gõ dấu sai mà không thấy ai).
- **Luôn thấy mình đang lọc**: ngay trên bảng có dòng *Tìm "thong": 1 / 3 người · ✕ Bỏ tìm*. Con số sau dấu gạch là số
  người **sau** các bộ lọc bộ phận / trạng thái. Không ai khớp → *Không có nhân viên nào khớp "…" trong N người đang
  xem* (không ghi "Không có dòng nào" như bảng trống thật). ✕ Bỏ tìm (hoặc xoá hết chữ trong ô) → về đủ bảng; bấm ✕ Bỏ tìm thì con trỏ ở lại ô tìm.
- **Khi đang tìm, "đang xem" = các dòng tìm thấy** — một luật cho mọi nút:
  - dòng **TỔNG (n)** cuối bảng cộng đúng các dòng tìm thấy;
  - **In / Duyệt / 💱 Tính lại giá / Ghi Ngày sản xuất** khi không tick chỉ đụng tới các dòng tìm thấy (số phiếu ghi
    ngay trên nút; phiếu nháp của người đang bị ẩn không bị duyệt / ghi ngày SX theo);
  - **tick của dòng bị ẩn thì bỏ** (như khi đổi lọc trạng thái) — không có phiếu "được chọn ngầm" mà không nhìn thấy.
    Muốn xử lý vài người: bỏ tìm rồi tick, hoặc tìm từng người và dùng nút ngay trên dòng (Xem / In / Duyệt / Huỷ duyệt);
  - **↩ Huỷ duyệt** vẫn chỉ theo phiếu được tick.
- **Không đổi theo ô tìm**: 4 thẻ số liệu phía trên (Tổng thực nhận, Đã duyệt, Nháp, Thiếu phiếu) là **cả tháng**;
  **⬇️ Xuất Excel** và **🏦 Danh sách chuyển khoản** vẫn xuất cả bảng (theo bộ phận) — dòng chú thích cuối trang có ghi.
- **Giữ chữ đang tìm** khi đổi tháng / đổi tab / đổi bộ phận / sau khi duyệt, ghi ngày SX (bảng tải lại vẫn lọc); chữ
  đang tìm nằm trong địa chỉ (`#/luong?...&q=thong`) nên tải lại trang hay gửi link vẫn đúng màn đang xem.
- **Bố cục**: màn rộng — ô tìm + lọc bộ phận + lọc trạng thái + nút xuất nằm chung **một hàng** (trước đây hai ô lọc mỗi
  ô chiếm trọn một hàng; thêm ô tìm mà bảng còn nhích lên); màn ≤ 720px — mỗi ô một hàng, rộng bằng nhau.
- **Không làm**: tìm phía máy chủ (bảng một tháng đã tải đủ, vài chục – vài trăm dòng); tìm theo số điện thoại / bộ
  phận (bộ phận đã có ô lọc riêng); khớp chữ rời / gần đúng; giữ tick qua các lần tìm.
- Mã: `views/luong.js` (`st.q`, `#l-q`, `#l-tim-tt`, lọc trong `draw()` sau bộ lọc trạng thái, trước `st.loc`),
  `lib/format.js` (`khongDau` — chuyển từ `views/tai_khoan.js` ra dùng chung, thêm gộp khoảng trắng), `shell.css`
  (`.ns-luong-loc`, `.ns-luong-tim`, `.ns-luong-tim-tt`). Không đổi máy chủ, DocType, patch. Build marker `/ns`: **ns-r9**.
- Test: `test-giaodien.mjs` (+30, Chromium: không dấu / có dấu / hoa / khoảng trắng / mã NV / ngược thứ tự; dòng "x / y
  người"; TỔNG; In, Duyệt, Tính lại giá, Ghi ngày SX khi đang tìm chỉ đụng phiếu tìm thấy — đối chiếu lời gọi máy chủ và
  DB; tick bị ẩn thì bỏ; lọc trạng thái + tìm; đổi tab; tải lại bằng địa chỉ có `q`; gõ từng phím giữ con trỏ; gõ mã
  HTML không chạy; không gọi máy chủ; 1280px một hàng, 600px, 360px không kéo ngang; HR User; màn Tài khoản vẫn tìm
  được). Thử phá 28/28.
- **Chưa thử trên bench thật** (bảng thật vài chục – vài trăm người, tên thật có thể lưu dạng Unicode tổ hợp — hàm bỏ
  dấu chuẩn hoá NFD nên cả hai dạng đều khớp, nhưng chưa nhìn tận mắt trên dữ liệu thật).
- **Deploy**: `git pull` → `bench restart` (không migrate, không build). Tab `/ns` đang mở thì tải lại trang (F5) mới
  có ô tìm.

### Bản in phiếu KHOÁN: đủ như web + bảng kê sản lượng từng ngày (03/12/2026)

Yêu cầu: "cập nhật mẫu in phiếu lương công khoán: địa chỉ công ty Đường An Lưu, Cụm công nghiệp Cẩm Thượng, phường
Thành Đông, thành phố Hải Phòng · phần sản lượng theo ngày cần in chi tiết ngày đó làm những sản phẩm gì, số lượng bao
nhiêu · toàn bộ phiếu lương cần thể hiện nội dung như khi công nhân vào xem phiếu lương trên web".

- **Địa chỉ** in trên đầu MỌI phiếu (khoán lẫn công nhật — cùng một đầu phiếu công ty) là dòng cố định
  `in_phieu.DIA_CHI_CONG_TY`; không lấy Address của Company trên site nữa. Công ty chuyển địa chỉ: đặt site_config
  `ns_in_dia_chi` (không phải sửa mã).
- **Khổ A4, phiếu khoán = phiếu lương + tờ BẢNG KÊ SẢN LƯỢNG kèm theo**:
  - *Trang 1 — phiếu lương* (luôn vừa một trang, chữ ký ở cuối trang): đầu phiếu, người lao động, 4 chỉ số · thu nhập ·
    **khấu trừ đủ dòng như web**: bảo hiểm xã hội và các khoản phạt LUÔN có (0 đồng ghi *Tháng này không trừ* / *Không có
    lỗi phạt*; sx D248 ghi *Đã trừ … ở phiếu lương công nhật*), TỪNG lỗi phạt một dòng con (số lần × mức phạt), *khấu
    trừ khác* nếu tổng trên phiếu lệch · thực nhận + bằng chữ · ghi chú · cảnh báo *N dòng sản phẩm chưa có đơn giá* ·
    chữ ký. (~~Lịch thu nhập từng ngày~~ — **đã bỏ khỏi bản in 08/12/2026**, xem cuối mục.)
  - *Tờ bảng kê* (trang mới, dài mấy trang cũng được): **sản lượng trong tháng** (gộp theo mã — bảng cũ, + dòng phụ
    trội Chủ nhật / lễ) rồi **sản lượng TỪNG NGÀY**: mỗi ngày một khối — đầu ngày (ngày · thứ · *tính như Chủ nhật* ·
    chấm ăn; dòng ghi gộp cả tháng của sx D249 ghi *ăn ca ×26*), **mỗi sản phẩm một dòng** (tên · cách làm, số lượng,
    đơn giá, thành tiền; làm theo giờ: số giờ; chưa có giá: ⚠), **cộng ngày** = thu nhập ngày của phiếu kèm phép tính
    *lương SP × hệ số + tiền ăn*. Đúng từng ô với bảng *Từng ngày* công nhân thấy ở `/phieuluong`. Hai cột báo; một ngày
    không gãy qua cột / trang; đầu bảng (tên người + tháng, *tạm tính*) lặp lại ở đầu mỗi cột, mỗi trang. Cuối bảng kê:
    lương sản phẩm + tiền ăn cả tháng (số của phiếu).
  - Vì sao tách tờ: đặt bảng ngày trước chữ ký thì phiếu nào vừa kín trang là chữ ký rơi một mình sang trang trắng, và
    trang có chữ ký không còn số tiền nào. Phiếu 26 ngày × 3–4 sản phẩm: 1 trang phiếu + 2 trang bảng kê.
  - Lề giấy A4 chuyển sang `@page` (10mm trên, 9mm dưới) — trang hai trở đi của bảng kê vẫn có lề; phiếu cao đúng một
    trang trừ lề (277mm). Phiếu công nhật A4 vẫn 1 trang, mẫu không đổi (ngoài địa chỉ).
- **Khổ A5** (2 phiếu / tờ) là **bản gọn**: không bảng kê từng ngày; khoán giữ bảng sản lượng trong tháng trên phiếu,
  khấu trừ đủ dòng. Nút in ở app mở sẵn khổ A4.
- **08/12/2026 — "bỏ lịch khỏi bản in"**: bản in (mọi khổ) không còn mục *Lịch thu nhập từng ngày*. Thu nhập từng ngày
  vẫn đọc được ở tờ bảng kê (dòng *cộng ngày* của mỗi ngày). **Lịch trên web** (`/phieuluong`, hộp Xem phiếu) **giữ
  nguyên**. Gỡ sạch: hàm `_lich_khoan`, khoá `lich` của dữ liệu phiếu in, khối mẫu và CSS `.lich*`.
- Mã: `ns/in_phieu.py` (`_khau_tru_khoan`, `_ngay_khoan` — port ĐÚNG các mục của thẻ web
  `components/phieu_luong.js`; sửa mục nào ở thẻ web thì sửa cả ở đây), mẫu `ns/www/inphieuluong.html` (macro
  `bang_thang`, `bang_ngay`, khối `.ke`). Không đổi view-model, không đổi DocType, không đổi giao diện app.
- Test: `test-inphieu.py` (địa chỉ + ghi đè, khấu trừ, từng ngày từng sản phẩm, phép tính, ngày lệch tháng, ngày lễ,
  chưa giá, gõ nhầm năm, **bản in không còn lịch**, bố cục phiếu / bảng kê, A5, thoát HTML), `test-giaodien.mjs`
  (Chromium: bảng từng ngày và bảng tháng trên giấy = trên web **từng ô**; mọi khoản thu nhập / khấu trừ của web có trên
  giấy; in ra PDF đếm trang: phiếu 4 ngày 2 trang, phiếu 26 ngày đủ 26 ngày 3–4 trang, công nhật 1 trang, A5 2 phiếu 1
  tờ; không ô nào tràn cột); thử phá 40/40.
- **Deploy**: chỉ đổi Python + template → `git pull` → `bench restart` (không migrate, không build; build marker giữ
  nguyên).

## Quy chế lương 09/TB-HGC (áp dụng 01/11/2026) — rà soát 01/12/2026

Yêu cầu: "đây là quy chế lương, rà soát lại xem hiện tại thực hiện đúng chưa, nếu chưa thì cập nhật" (Thông báo
09/TB-HGC ngày 02/11/2026). Từng mục ↔ chỗ tính — công nhật: `ns/salaryday.py` (`tinh_lai`); công khoán: app sx
`SX Phieu Luong` (`sx_phieu_luong.py`); con số ở **SX Settings**, dùng chung hai loại lương:

| Mục quy chế | Công nhật (ns) | Công khoán (sx) |
|---|---|---|
| §1 Lương cơ bản: văn phòng + công nhật xét từng người | ✓ ô "Lương cơ bản" trên hồ sơ → phiếu (fetch) — người dùng tự cài | — |
| §1 Công khoán tăng 5% | — | ✓ đơn giá khoán do người dùng tự cài (xác nhận 01/12/2026) |
| §2 Chuyên cần 200.000: đủ 26 ngày / xưởng chạy < 26 ngày mà đi đủ | ✓ (cho thiếu ½ ngày) | ✓ |
| §2 Chuyên cần 300.000: xưởng chạy cả tháng (Ngày SX > 29), đi đủ | ✓ (thiếu < 1 công) | ✓ |
| §2 Đặc biệt 1.000.000 tháng 11/2026, 12/2026, 1/2027 | ✓ người dùng CHỌN tháng ở SX Settings → Tháng cao điểm (11,12,1); hết đợt ghi **0** (để trống = mặc định 11,12,1) | ✓ như công nhật |
| §2 Nghỉ 1 Chủ nhật / ½ ngày thường vẫn được chuyên cần | ✓ ½ ngày thường; **Sửa** (xác nhận 01/12/2026): xưởng chạy cả tháng, chỉ nghỉ 1 ngày Chủ nhật / ngày như Chủ nhật → **300.000**, cả tháng cao điểm (Client Script cũ: 200.000) | **Sửa** như công nhật (sx D246) |
| §3 Thâm niên 5% lương ngày công, tháng 11 → Tết, ≥ 1 năm | ✓ 5% × (tháng này + 2 tháng trước) khi tích ô trên phiếu tháng chi trả; ≥ 1 năm: người tích (xác nhận: không cần tự kiểm) | ✓ 5% lương sản phẩm |
| §4 Hỗ trợ việc làm 70.000 / ngày thiếu so với 22, tự ý nghỉ thì không | ✓; tháng 2 không tính — vướng Tết nguyên đán (xác nhận 01/12/2026) | ✓ như công nhật |
| §5 Ăn trưa 30.000 / ăn tối 15.000 | **Sửa**: mặc định 30.000 / 15.000; site đang để số cũ → `ns.quy_che.kiem` | Theo SX Settings (mặc định của sx vẫn 20.000 / 10.000) → `kiem` |
| §6 Làm Chủ nhật / làm thêm giờ +20% | ✓ hệ số 1,2 | ✓ hệ số 1,2 (lương SP ngày Chủ nhật, ngày lễ) |
| §6 Làm thêm từ 4 giờ: ăn ca 15.000 | **Theo quyết định 08/12/2026: TRÊN 3 giờ**, mức 15.000 (01/12 → 08/12 từng tính "từ 4 giờ" theo chữ quy chế; Client Script cũ: trên 3 giờ, 10.000) — mục dưới bảng | QC chấm "ăn đêm" tay |

### Ăn đêm công nhật: làm thêm TRÊN 3 giờ, mức 15.000 (chủ xưởng quyết định 08/12/2026)

- **Hỏi**: *"kiểm tra cho anh bên công nhật cơ chế cho suất ăn đêm thế nào"* → đang là "làm thêm **từ 4 giờ** trở lên,
  15.000" (theo chữ của quy chế §6, áp từ 01/12/2026). → *"Sửa lại quy tắc. Làm thêm trên 3h thì có ăn đêm, mức 15.000."*
- **Quy tắc mới** (`ns.salaryday.co_an_dem`, `FALLBACK["GIO_AN_DEM"] = 3`, so **lớn hơn**): ngày nào giờ làm thêm **> 3**
  thì có 1 suất ăn đêm — **3 giờ đúng: chưa có; 3,25 / 3,5 / 4 giờ: có**. Tức quay về quy tắc GIỜ của Client Script cũ,
  giữ MỨC TIỀN của quy chế (15.000; Client Script cũ 10.000). Thay đổi thật sự so với một tuần qua: ngày làm thêm
  **trên 3 đến dưới 4 giờ** (vd 3,5 giờ) nay có thêm 15.000.
- **Không đổi**: mức tiền vẫn đọc ô *tiền ăn đêm* của SX Settings (trống → 15.000; **để 0 thì ra 0**; ô này dùng chung
  với ăn đêm QC chấm cho lương khoán); không phụ thuộc ăn ca (nửa công mà làm thêm trên 3 giờ vẫn có ăn đêm); phiếu tích
  **Ăn ca tối tại công ty** → không tính ăn đêm; **Bình Dương - HGC** không có ăn đêm; HR-EMP-00035 tiền ăn 0. Ngưỡng
  3 giờ nằm trong mã (không có ô cài đặt). Lương khoán không liên quan (QC chấm "ăn đêm" tay).
- **Phiếu nào đổi số**:
  - phiếu **NHÁP** (tháng 12, và tháng 11 nếu còn nháp): tính lại ở **lần lưu kế tiếp** (chấm công ở `/chamcong2`, bấm
    Lưu trên Desk). Tính ngay cả tháng: xem trước `bench --site <site> execute ns.quy_che.tinh_lai_thang --kwargs
    "{'thang':12,'nam':2026}"`, thêm `'luu':1` để ghi;
  - phiếu **ĐÃ DUYỆT** (vd tháng 11): **KHÔNG tự cập nhật** — Frappe không chạy lại công thức trên phiếu đã duyệt, và
    `tinh_lai_thang` chỉ đụng phiếu nháp (test canh: phiếu đã duyệt giữ nguyên tiền ăn). Muốn áp quy tắc mới cho tháng
    11: Bảng lương tháng → tick phiếu → **↩ Huỷ duyệt** (ghi lý do) → bản nháp `-1` được tính lại NGAY theo quy tắc
    đang chạy; bảng kết quả nêu phiếu nào *ra số khác số đã duyệt* → **Duyệt lại**. Lưu ý: huỷ duyệt tính lại **cả
    phiếu** theo mọi tham số hiện hành (không riêng ăn đêm), phiếu *Đã chi trả* bị chặn, và tiền đã chi theo số cũ thì
    phải báo kế toán (mục *Huỷ duyệt để sửa*). Chỉ người có ngày làm thêm trên 3 đến dưới 4 giờ mới đổi số (+15.000
    mỗi ngày như vậy).
- **Chỗ hiển thị**: dòng *Cách ước tính* dưới lịch phiếu công nhật ghi *"ăn đêm 15.000 đ khi làm thêm trên 3 giờ"*
  (trước: "ăn tối … từ 4 giờ"); lịch ước tính từng ngày dùng cùng hàm nên khớp phiếu. `ns.quy_che.kiem` in *"công nhật
  TRÊN 3 giờ (chủ xưởng quyết định 08/12/2026 — quy chế ghi "từ 4 giờ")"*.
- **Lệch với văn bản quy chế 09/TB-HGC §6** ("từ 4 giờ trở lên") là có chủ đích theo quyết định trên — nếu cần khớp
  giấy tờ thì sửa thông báo quy chế, không phải sửa mã.
- Mã: `ns/salaryday.py` (bỏ cờ `AN_DEM_JS`: máy chủ và chế độ kiểm port nay cùng quy tắc giờ), `ns/quy_che.py`,
  `ns/api/phieu_luong.py`, `components/phieu_luong.js`. Build marker `/ns` **ns-r8**, trang công nhân **ns-cn10**.
- Test: `test-quyche.py` (3 giờ đúng không / 3,01 – 3,5 – 4 có; nửa công; ăn ca tối tại công ty; phiếu đã duyệt giữ
  nguyên), `test-tienngay.py`, `test-p1.py`, `test-phieuluong.py`, `test-giaodien.mjs` (dòng cách ước tính); đột biến
  10/10. **Chưa thử trên bench thật.**
- **Deploy**: `git pull` → `bench restart` (không migrate, không build).

**Lệnh** (`ns/quy_che.py`):

```bash
bench --site site1.local execute ns.quy_che.kiem                       # bảng: quy chế / SX Settings / công nhật / khoán
bench --site site1.local execute ns.quy_che.kiem --kwargs "{'sua':1}"  # ghi số quy chế vào các ô SX Settings đang lệch
bench --site site1.local execute ns.quy_che.tinh_lai_thang --kwargs "{'thang':11,'nam':2026}"          # xem trước
bench --site site1.local execute ns.quy_che.tinh_lai_thang --kwargs "{'thang':11,'nam':2026,'luu':1}"  # lưu
```

`tinh_lai_thang` tính lại mọi phiếu NHÁP của tháng — công nhật (`tinh_lai_nhap`) + công khoán (chính controller của sx) —
và báo phiếu chưa nhập **Ngày sản xuất** (chuyên cần, hỗ trợ việc làm tính theo ô này: công nhật để trống = 0 thì mọi
người được chuyên cần 200.000 và hỗ trợ (22 − công) × 70.000). Phiếu đã duyệt / huỷ không đụng.

Lưu ý: `tien_an_dem` của SX Settings cũng là tiền "ăn đêm" QC chấm cho lương khoán — nếu bên lương đang để 0 và tự quy
đổi tay thì `sua=1` (15.000) làm phiếu khoán tự cộng tiền ăn đêm: thôi quy đổi tay. Ô để 0 thì công nhật cũng 0.
Chuyên cần nghỉ 1 Chủ nhật: xưởng chạy cả tháng (Ngày SX > 29), thiếu đúng 1 công và công ngày thường ≥ Ngày SX − số
Chủ nhật / ngày như Chủ nhật trong tháng (`so_ngay_nhu_chu_nhat`; cùng cách tính với sx D246) → 300.000. Nghỉ ngày
thường, Chủ nhật + ½ ngày, 1,5 Chủ nhật, xưởng chạy ≤ 29 ngày → như cũ. `kiem` coi Tháng cao điểm là ô người dùng chọn:
chỉ hiện, không báo lệch, `sua=1` không ghi đè.
`scripts/test-quyche.py` (chạy cả mã lương khoán thật của sx nếu repo sx nằm cạnh); thử phá 15/15 + 10/10.

## Icon NS ngoài trang chủ Desk

Trang chủ Desk (`/desk`) có icon **NS** (logo xanh) cạnh icon SX; màn Apps có ô **Nhân sự**. Bấm vào → trang chủ app
trên Desk **`/desk/ns`** (workspace "NS", tiêu đề "Nhân sự"):

- Lối tắt: **Mở trang Nhân sự** (`/ns`) · Việc cần làm · Bảng lương tháng · Bổ sung hồ sơ · Tài khoản xem lương ·
  Trang phiếu lương công nhân (`/phieuluong`) · Nhân viên · Sự kiện nhân sự.
- Tất cả chức năng: *Hồ sơ nhân sự* (Nhân viên, Sự kiện nhân sự) · *Danh mục* (Bộ phận, Chức danh). Chỉ link DocType
  chắc chắn có trên site (của ns / ERPNext) — link tới DocType không có làm Administrator mất sạch các card.
- **Ai thấy**: người dùng Desk có vai HR User / HR Manager / System Manager, và Administrator
  (`ns.api.co_quyen_app_desk`, một nguồn với guard của API). Công nhân (Website User) không thấy — họ vào `/phieuluong`.

Làm đủ ba lớp như app sx đã phải làm qua ba lần (D236 → D237 → D238) trên chính site này (Frappe 16.16.0):

| Lớp | Vì sao cần |
|---|---|
| `add_to_apps_screen` trong hooks.py — route `/desk/ns`, `has_permission` | Màn Apps đọc hook này lúc chạy; route `/desk/…` khớp mẫu Desk của v16 nên đăng nhập vẫn vào `/desk` (route ngoài Desk như `/ns` làm Frappe đẩy người dùng ra màn chọn app). Lưới icon cũng lấy quyền icon App từ `has_permission` này. Không khai `app_logo_url` (sẽ đổi logo thanh điều hướng của cả Desk) |
| `ns/desktop_icon/ns.json` (Desktop Icon loại App, nhãn = `app_title` "NS") | Lưới icon chỉ tự tạo icon **lúc cài app** — app đã cài thì phải ship tệp icon, migrate nạp. Tên tệp đúng `scrub(tên).json`, không thì bộ dọn icon thừa của Frappe xoá icon ở lần migrate sau |
| Patch `ns.patches.them_icon_ns_vao_bo_cuc` (post_model_sync, chạy một lần) | Frappe 16.16 vẽ trang chủ theo **bố cục đã lưu** của từng người (ai từng kéo thả lưới) và không tự thêm icon chuẩn mới vào đó. Patch thêm icon NS vào **cuối** bố cục của người có quyền, giữ nguyên sắp xếp cũ; người không có quyền không đụng |

**Cập nhật**: `git pull` → `bench --site site1.local migrate` → `bench restart` → tải lại Desk (Ctrl+Shift+R).
Vẫn không thấy icon (vd. người tạo bố cục sau khi patch đã chạy): ở trang chủ Desk bấm ảnh đại diện →
**Reset Desktop Layout** (mất sắp xếp riêng, lưới về mặc định có icon NS) — hoặc thêm icon NS vào lưới bằng tay.
Sửa bố cục workspace trên site (kéo thả, thêm khối) thì Frappe lưu bản tuỳ biến riêng, cập nhật app không mất.

## Việc làm tay trên Desk (§8 — ngoài code)

- [ ] **Đã duyệt:** `SalaryDay` → Role Permission Manager → xoá dòng role `Employee` (đang `write = 1`). Làm ngay.
- [ ] 3 `SalaryDay` có month=0/year=0 → xoá.
- [ ] Web Page `chamcong` (cũ) → unpublish. Web Page `chamcong2` → thêm link "← Nhân sự" về `/ns`.
- [ ] 14 user có `HR Manager` → rà lại.
- [x] ~~`SX Phieu Luong.bao_hiem` nhập tay~~ → app `sx` **D244**: phiếu khoán lấy bảo hiểm từ hồ sơ (`custom_bảo_hiểm`) mỗi
  lần tính, ô *Nhập tay bảo hiểm* cho tháng khác hồ sơ; patch sửa phiếu nháp. Cần `git pull` + `migrate` + `restart` app sx.
- [ ] **System Settings → Allow Login using Mobile Number** (cho công nhân đăng nhập bằng SĐT) — nếu chưa bật.
- [ ] Sau `migrate`: kiểm role **NS Cong Nhan** có *Home Page* = `phieuluong`, *Desk Access* tắt (Desk → Role).

## Kiểm trước khi ship (đã chạy 0 ERROR)

```bash
bash scripts/verify.sh        # → VERIFY-OK
```

Gồm: `py_compile` + `node --check`; validator của skill nextcode-build (`validate_fixtures`, `validate_shipped_docs`,
`check_doctype_json`, `lint_patches`); `test-maycu.py` (CSS / JS không dùng thứ iPhone cũ chưa hiểu, khung flex nào có
`gap` cũng có lề thay thế, mọi import tương đối và không `?v=`, renderer thật trả đúng tệp — Luật vàng #1; BUILD khớp —
Luật vàng #2); `test-phieuluong.py` (view model: gộp sản phẩm,
từng ngày, giờ, chưa có giá, Σ khoản = tổng thu nhập, tiền ước tính từng ngày công nhật — khớp / lệch phiếu, làm tròn
giữ tổng, quyền), `test-p1.py` (bản tính máy chủ = NGUYÊN Client Script của site chạy bằng Node, 2.000 phiếu ngẫu nhiên từng ô tiền;
`tinh_lai_nhap`; cảnh báo tham số khác JS), `test-tienngay.py` (tiền từng ngày công nhật = tách đúng công thức tháng `tinh_lai`: tính tay từng
nhánh + 600 phiếu ngẫu nhiên phủ 24 tổ hợp Bình Dương × mã đặc biệt × ăn ca tối × tháng 1), `test-congnhan.py` (rò rỉ: Guest / chưa gắn / bị khoá /
truyền mã người khác, phiếu tạm tính mặc định + tắt bằng site_config, dòng "tiền chờ cập nhật" khi P1 chưa bật, xem
như công nhân), `test-taikhoan.py` (tạo theo SĐT,
xác nhận gắn tài khoản sẵn có, người đã có tài khoản phần mềm — hồ sơ ghi User ID / email, tìm rồi gắn, đổi tài khoản,
đánh dấu gắn lệch —, không đụng tài khoản dùng chung / Administrator, khoá → đăng xuất, gỡ);
`test-dangnhap.py` (link một chạm: mã mã hoá — không bản rõ trong DB, link ổn định / đổi link / cấp lại → link cũ chết,
khoá / thêm role / gỡ hồ sơ → không vào, tài khoản dùng chung không bao giờ có link, máy đang đăng nhập người khác phải
hỏi, chỉ POST + rate limit, quyền, site chưa migrate);
`test-desk.py` (workspace nạp được — đúng chỗ, content ↔ card / shortcut, link chỉ tới DocType chắc có, URL trỏ màn
có thật; ô màn Apps — route khớp mẫu Desk, logo SVG, has_permission, không app_logo_url; icon — thư mục chỉ .json, tên
tệp = scrub(tên), nhãn = app_title, link = route; ai thấy; patch bố cục đã lưu — chỉ người có quyền, cuối hàng, giữ thứ
tự, ASCII, chạy lại không ghi); `test-giaodien.mjs` — Chromium thật ở màn 360px, chạy **API Python thật** trên Frappe giả (`scripts/server-thu.py`),
trang dựng từ chính `www/*.html`: bảng từng ngày đúng cột (port test D234 của sx), không kéo ngang, đầu cột dính,
không chèn HTML, chọn tháng / tải lại giữ tháng, trình duyệt không gửi mã nhân viên, đăng xuất, lịch từng ngày (đúng cột
thứ, ô gọn không tràn, bấm → đúng dòng ngay dưới đầu cột dính, cả trong modal; ↑ Lịch), mục Khấu trừ, màn Tài khoản
(tạo hàng loạt, QR trên màn = mã thật, Sao chép link, in thẻ QR = link, HR User không thấy nút sửa), bấm link trên máy
công nhân / máy xem trước không JS / máy đang đăng nhập HR (hỏi trước), Đổi link → link cũ chết, modal Xem phiếu, hồ sơ
→ Công & lương. `NS_SHOT=<thư mục>` để chụp ảnh; `test-maycu.mjs` — Chromium với CSS như iPhone cũ đọc được, không có import
map (`scripts/server-maycu.py`): cập nhật rồi lần mở đầu đã là bản mới, tab mở từ trước vẫn chạy, hộp thoại phủ màn và chạm
được, khe giữa các ô ở 15 màn × 3 cỡ máy, bấm ô lịch không khuất đích, máy quá cũ thì báo đúng lý do.

## Không làm v1 / v1.1

Tuyển dụng, đánh giá, đào tạo, nghỉ phép/ESS, báo tăng-giảm BHXH, thuế TNCN, báo cáo pháp định, in HĐ,
sửa `SX Phieu Luong`, port lại `/chamcong2`. **v1.1** (sau khi P1 ổn): sửa inline phiếu nháp trên lưới
lương (`ngaysanxuat` hàng loạt, `thuongkhac`, `ancatoi`).
