// #/luong?t=&n=&loai= — Bảng lương tháng: xem, NHẬP NGÀY SẢN XUẤT, DUYỆT (quản trị viên), IN phiếu (yêu cầu 01/12/2026),
// HUỶ DUYỆT ĐỂ SỬA từng phiếu / hàng loạt (quản trị viên, bắt nhập lý do — yêu cầu 08/12/2026),
// TÍNH LẠI GIÁ phiếu khoán nháp theo bảng đơn giá hiện tại, có xem trước (quản trị viên — yêu cầu 08/12/2026),
// TÌM theo tên / mã nhân viên ngay trên bảng (không dấu cũng ra — yêu cầu 08/12/2026)
import { ns } from '../lib/api.js';
import { html, raw, skeleton, emptyState } from '../lib/dom.js';
import { escapeHtml, formatNumber, khongDau } from '../lib/format.js';
import { replaceQuery } from '../lib/router.js';
import { showToast, withLoading } from '../components/toast.js';
import { paged } from '../components/table.js';
import { showModal, closeModal, confirmModal, setModalCloseHandler } from '../components/modal.js';
import { phieuLuongHtml } from '../components/phieu_luong.js';

const DT = { nhat: 'SalaryDay', khoan: 'SX Phieu Luong' };
const O_NSX = { nhat: 'ngaysanxuat', khoan: 'ngay_san_xuat' };      // ô Ngày sản xuất
const O_TN = { nhat: 'luongthucnhan', khoan: 'luong_thuc_nhan' };   // ô thực nhận
const CTX = window.NS_CONTEXT || {};
const QUAN_LY = !!CTX.isManager;                                     // duyệt: HR Manager / System Manager (máy chủ kiểm lại)
const TEN_LOAI = { nhat: 'công nhật', khoan: 'công khoán' };

/** Trang in (tab mới) — một hoặc nhiều phiếu; khổ A4 mặc định, đổi A5 ngay trên trang in. */
export function urlIn(loai, names, kho = 'a4') {
    return `/inphieuluong?loai=${loai}&names=${names.map(encodeURIComponent).join(',')}&kho=${kho}`;
}

function soNgaySx(v) {
    const n = Number(String(v).trim().replace(',', '.'));
    return Number.isInteger(n) && n >= 1 && n <= 31 ? n : null;
}

/** Kết quả một lượt (duyệt / nhập ngày SX): toast khi trơn tru; có phiếu bỏ qua / lỗi thì mở bảng liệt kê từng phiếu. */
function ketQua(tieuDe, r, cau) {
    const loi = r.loi || []; const bo = r.bo_qua || [];
    if (!loi.length && !bo.length) { showToast(cau, 'success'); return; }
    showModal({
        title: tieuDe,
        body: `<p>${escapeHtml(cau)}</p>
            ${bo.length ? `<p class="ns-text-sm ns-text-muted">Bỏ qua ${bo.length} phiếu: ${bo.map((x) => escapeHtml(`${x.name} (${x.ly_do})`)).join(', ')}</p>` : ''}
            ${loi.length ? `<div class="ns-risk-bar">Không làm được ${loi.length} phiếu:</div>
            <ul class="ns-ds-loi">${loi.map((x) => `<li><b>${escapeHtml(x.name)}</b> — ${escapeHtml(x.loi)}</li>`).join('')}</ul>` : ''}`,
        footer: '<button class="ns-btn ns-btn-primary" data-ns-close>Đóng</button>',
    });
}

/** Duyệt các phiếu NHÁP trong `rows` (dòng bảng lương) — hỏi lại trước, máy chủ chặn phiếu thiếu ngày SX / trùng. */
async function duyetPhieu(loai, rows, sauKhi) {
    const nhap = rows.filter((r) => r.name && r.docstatus === 0);
    if (!nhap.length) { showToast('Không có phiếu nháp nào để duyệt.', 'warning'); return; }
    const tong = nhap.reduce((s, r) => s + (Number(r[O_TN[loai]]) || 0), 0);
    const thieu = nhap.filter((r) => !(Number(r[O_NSX[loai]]) > 0)).length;
    const ok = await confirmModal(`Duyệt ${nhap.length} phiếu lương ${TEN_LOAI[loai]}`,
        `Duyệt ${nhap.length} phiếu — tổng thực nhận ${formatNumber(tong)} đ. Phiếu đã duyệt không sửa được nữa (muốn sửa phải bấm Huỷ duyệt, có ghi lý do).${thieu ? ` ${thieu} phiếu chưa nhập Ngày sản xuất sẽ KHÔNG được duyệt.` : ''}`,
        { okLabel: `Duyệt ${nhap.length} phiếu` });
    if (!ok) return;
    let r;
    try { r = await withLoading(() => ns.luong.duyet({ loai, names: nhap.map((x) => x.name) }), 'Đang duyệt…'); } catch (e) { showToast(e.message, 'error'); return; }
    ketQua('Kết quả duyệt', r, `Đã duyệt ${r.da.length} phiếu${r.da.length ? ` — tổng thực nhận ${formatNumber(r.tong_thuc_nhan)} đ` : ''}.`);
    if (sauKhi) sauKhi();
}

const LY_DO_NGAN = 5;      // khớp LY_DO_NGAN ở ns/api/xu_ly_luong.py (máy chủ kiểm lại)

/** Hỏi lý do huỷ duyệt. Trả chuỗi lý do, hoặc null (Huỷ / ✕ / bấm nền). Nút đỏ chỉ bấm được khi lý do đủ dài. */
function hoiLyDoHuy(loai, ds, tong) {
    return new Promise((resolve) => {
        const dau = ds.slice(0, 6).map((r) => `${r.employee_name || r.name} (${r.name})`).join(', ');
        const c = showModal({
            title: `Huỷ duyệt ${ds.length} phiếu lương ${TEN_LOAI[loai]}`,
            body: `<div class="ns-risk-bar ns-warn-bar"><span>Mở lại <b>${ds.length} phiếu ĐÃ DUYỆT</b> để sửa — tổng thực nhận ${formatNumber(tong)} đ.</span></div>
                <p class="ns-text-sm" id="l-hd-ds">${escapeHtml(dau)}${ds.length > 6 ? ` … và ${ds.length - 6} phiếu nữa` : ''}</p>
                <ul class="ns-ds-loi">
                    <li>Mỗi phiếu bị <b>huỷ</b> (vẫn lưu lại làm vết) và tạo lại thành <b>bản NHÁP</b> — tên thêm đuôi <b>-1</b>.</li>
                    <li>Công nhân thấy lại phiếu ở dạng <b>Tạm tính</b> cho tới khi duyệt lại; phiếu đã in / đã ký là theo số cũ.</li>
                    <li>Kế toán đã chi lương theo số cũ thì <b>báo kế toán trước</b>.</li>
                    <li>Sửa xong phải <b>Duyệt lại</b> ở bảng này.</li>
                </ul>
                <div class="ns-field ns-mt-2"><label for="l-hd-lydo">Lý do huỷ duyệt * (ghi lại trên phiếu)</label>
                <textarea class="ns-input ns-textarea" id="l-hd-lydo" maxlength="300" rows="2" placeholder="vd: đổi giá bánh nướng từ 01/11; ghi nhầm làm tay thành làm máy ngày 12…"></textarea></div>`,
            footer: `<button class="ns-btn ns-btn-ghost" data-ns-close>Không huỷ</button><button class="ns-btn ns-btn-danger" id="l-hd-ok" disabled>↩ Huỷ duyệt ${ds.length} phiếu</button>`,
        });
        if (!c) { resolve(null); return; }
        setModalCloseHandler(() => resolve(null));
        const o = c.querySelector('#l-hd-lydo'); const ok = c.querySelector('#l-hd-ok');
        const gon = () => o.value.replace(/\s+/g, ' ').trim();
        o.oninput = () => { ok.disabled = gon().length < LY_DO_NGAN; };
        ok.onclick = () => { const v = gon(); setModalCloseHandler(null); closeModal(); resolve(v); };
        setTimeout(() => o.focus(), 50);
    });
}

/** Huỷ duyệt ĐỂ SỬA các phiếu ĐÃ DUYỆT trong `rows` (dòng bảng lương) — bắt nhập lý do; máy chủ huỷ phiếu + tạo bản nháp
 * sửa đổi (tên thêm -1). Luôn mở bảng kết quả: tên phiếu đã đổi và việc cần làm tiếp phải nói rõ. */
async function huyDuyetPhieu(loai, rows, sauKhi) {
    const ds = rows.filter((r) => r.name && r.docstatus === 1);
    if (!ds.length) { showToast('Không có phiếu đã duyệt nào được chọn.', 'warning'); return; }
    const lyDo = await hoiLyDoHuy(loai, ds, ds.reduce((s, r) => s + (Number(r[O_TN[loai]]) || 0), 0));
    if (lyDo === null) return;
    let r;
    try { r = await withLoading(() => ns.luong.huyDuyet({ loai, names: ds.map((x) => x.name), ly_do: lyDo }), 'Đang huỷ duyệt…'); } catch (e) { showToast(e.message, 'error', 6000); return; }
    const loi = r.loi || []; const bo = r.bo_qua || []; const doi = r.doi_so || [];
    showModal({
        title: 'Kết quả huỷ duyệt',
        body: `<p id="l-hd-kq">Đã huỷ duyệt <b>${r.da.length}</b> phiếu — giờ là <b>bản nháp</b>${r.da.length ? `: ${r.da.slice(0, 8).map((x) => escapeHtml(x.name)).join(', ')}${r.da.length > 8 ? '…' : ''}` : ''}.</p>
            ${r.da.length ? `<div class="ns-risk-bar ns-info-bar"><span id="l-hd-tiep">${loai === 'khoan'
        ? '<b>Sửa tiếp:</b> đổi hình thức làm (tay / máy), sản lượng → sửa <b>bảng ghi hộp</b> của ngày đó bên app sx rồi lưu, phiếu tự cập nhật. Đổi giá → sửa <b>bảng đơn giá</b> bên app sx rồi bấm <b>💱 Tính lại giá</b> ở bảng này. Xong thì <b>Duyệt lại</b> ở bảng này.'
        : '<b>Sửa tiếp:</b> công → Chấm công; khoản khác → mở phiếu trong ERPNext. Xong thì <b>Duyệt lại</b> ở bảng này.'}</span></div>` : ''}
            ${doi.length ? `<div class="ns-risk-bar ns-warn-bar">${doi.length} phiếu khi dựng lại ra số KHÁC số đã duyệt (cấu hình / hồ sơ đã đổi từ lúc duyệt):</div>
            <ul class="ns-ds-loi" id="l-hd-doi">${doi.map((x) => `<li><b>${escapeHtml(x.name)}</b> — ${formatNumber(x.thuc_nhan_cu)} → ${formatNumber(x.thuc_nhan)} đ</li>`).join('')}</ul>` : ''}
            ${bo.length ? `<p class="ns-text-sm ns-text-muted">Bỏ qua ${bo.length} phiếu: ${bo.map((x) => escapeHtml(`${x.name} (${x.ly_do})`)).join(', ')}</p>` : ''}
            ${loi.length ? `<div class="ns-risk-bar">Không làm được ${loi.length} phiếu:</div>
            <ul class="ns-ds-loi">${loi.map((x) => `<li><b>${escapeHtml(x.name)}</b> — ${escapeHtml(x.loi)}</li>`).join('')}</ul>` : ''}`,
        footer: '<button class="ns-btn ns-btn-primary" data-ns-close>Đóng</button>',
    });
    if (sauKhi) sauKhi();
}

const dau = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${formatNumber(Math.abs(Math.round(v)))}`;   // chênh có dấu
const tenMa = (x) => `${escapeHtml(x.ten || x.san_pham)}${x.cach_lam ? ` <span class="ns-text-muted">· ${escapeHtml(x.cach_lam)}</span>` : ''}`;

/** Thân hộp XEM TRƯỚC / KẾT QUẢ tính lại giá từ kết quả `r` của máy chủ (sx.api.tinhlaigia). */
function thanTinhGia(r, xong) {
    const ph = r.phieu || []; const ma = r.ma || []; const dd = r.da_duyet || []; const no = r.no_gia || []; const kg = r.khong_gia || [];
    const loi = [...(r.loi || []), ...ph.filter((x) => x.loi)];
    const doi = xong ? ph.filter((x) => x.da_ghi) : ph;
    const tong = doi.reduce((s, x) => s + (x.chenh || 0), 0);
    const noCo = no.filter((x) => x.co_gia); const noChua = no.filter((x) => !x.co_gia);
    return `${doi.length
        ? `<div class="ns-risk-bar ${xong ? 'ns-info-bar' : 'ns-warn-bar'}" id="l-tg-tom"><span>${xong ? 'Đã ghi giá mới cho' : 'Sẽ đổi giá trên'} <b>${doi.length} phiếu nháp</b> — tổng thực nhận <b>${dau(tong)} đ</b>.${xong ? '' : ' Chưa ghi gì — xem kỹ rồi bấm Ghi.'}</span></div>`
        : `<div class="ns-risk-bar ns-info-bar" id="l-tg-tom"><span>${xong ? 'Không ghi được phiếu nào.' : `Đã xét <b>${r.so_xet || 0} phiếu nháp</b>: giá trên phiếu đang khớp bảng đơn giá — không có gì để đổi.`}</span></div>`}
        ${ma.length && !xong ? `<div class="ns-field-label ns-mt-2">Mã hàng đổi giá</div>
        <div class="ns-table-wrap"><table class="ns-table" id="l-tg-ma"><thead><tr><th>Mã hàng</th><th class="ns-num">Giá đang ghi</th><th class="ns-num">Giá bảng</th><th class="ns-num">Số lượng</th><th class="ns-num">Phiếu</th><th class="ns-num">Chênh (chưa hệ số)</th></tr></thead>
        <tbody>${ma.map((x) => `<tr><td>${tenMa(x)}</td><td class="ns-num">${formatNumber(x.gia_cu)}</td><td class="ns-num"><b>${formatNumber(x.gia_moi)}</b></td><td class="ns-num">${formatNumber(x.so_luong)}</td><td class="ns-num">${x.so_phieu}</td><td class="ns-num">${dau(x.chenh)}</td></tr>`).join('')}</tbody></table></div>` : ''}
        ${doi.length ? `<div class="ns-field-label ns-mt-2">Từng người</div>
        <div class="ns-table-wrap"><table class="ns-table" id="l-tg-nguoi"><thead><tr><th>Nhân viên</th><th class="ns-num">Lương SP cũ</th><th class="ns-num">Lương SP mới</th><th class="ns-num">Thực nhận cũ</th><th class="ns-num">Thực nhận mới</th><th class="ns-num">Chênh</th></tr></thead>
        <tbody>${doi.map((x) => `<tr data-tg="${escapeHtml(x.name)}"><td class="ns-xuong-dong"><b>${escapeHtml(x.ten || x.employee)}</b><div class="ns-text-sm ns-text-muted">${escapeHtml(x.name)} · ${x.doi.map((m) => `${escapeHtml(m.ten || m.san_pham)}${m.cach_lam ? ` (${escapeHtml(m.cach_lam)})` : ''} ${formatNumber(m.gia_cu)} → ${formatNumber(m.gia_moi)}`).join('; ')}</div></td>
            <td class="ns-num">${formatNumber(x.luong_sp_cu)}</td><td class="ns-num">${formatNumber(x.luong_sp_moi)}</td><td class="ns-num">${formatNumber(x.thuc_nhan_cu)}</td><td class="ns-num"><b>${formatNumber(x.thuc_nhan_moi)}</b></td><td class="ns-num"><b>${dau(x.chenh)}</b></td></tr>`).join('')}</tbody></table></div>` : ''}
        ${dd.length ? `<div class="ns-risk-bar ns-warn-bar ns-mt-2" id="l-tg-duyet"><span><b>${dd.length} phiếu ĐÃ DUYỆT</b> đang lệch giá bảng — không tính lại. Cần đổi thì <b>↩ Huỷ duyệt</b> các phiếu này trước: ${dd.map((x) => `${escapeHtml(x.ten || x.employee)} (${escapeHtml(x.name)}, ${dau(x.chenh_sp)} đ)`).join('; ')}.</span></div>` : ''}
        ${noCo.length ? `<div class="ns-risk-bar ns-info-bar ns-mt-2" id="l-tg-no"><span>Dòng đang <b>0 đồng</b> (nợ đơn giá) không tính ở đây. Mã <b>đã có giá</b>: ${noCo.map((x) => `${tenMa(x)} (${formatNumber(x.so_luong)} sp)`).join('; ')} → bấm <b>Áp giá</b> ở app sx (Quản lý → Nợ đơn giá).</span></div>` : ''}
        ${noChua.length ? `<p class="ns-text-sm ns-text-muted" id="l-tg-chua">Còn nợ đơn giá, bảng chưa có giá: ${noChua.map((x) => `${tenMa(x)} (${formatNumber(x.so_luong)} sp)`).join('; ')}.</p>` : ''}
        ${kg.length ? `<div class="ns-risk-bar ns-mt-2" id="l-tg-mat"><span>Bảng đơn giá hiện <b>không có giá</b> (đã xoá dòng / đang để giá tạm) cho: ${kg.map((x) => `${tenMa(x)} — đang ghi ${formatNumber(x.gia)} đ, ${formatNumber(x.so_luong)} sp, ${x.so_phieu} phiếu`).join('; ')}. <b>Giữ nguyên giá đang ghi.</b></span></div>` : ''}
        ${loi.length ? `<div class="ns-risk-bar ns-mt-2">Không tính được ${loi.length} phiếu:</div>
        <ul class="ns-ds-loi" id="l-tg-loi">${loi.map((x) => `<li><b>${escapeHtml(x.name || '(trống)')}</b> — ${escapeHtml(x.loi)}</li>`).join('')}</ul>` : ''}`;
}

/** Tính lại ĐƠN GIÁ các phiếu khoán NHÁP trong `rows` theo bảng đơn giá hiện tại: gọi máy chủ XEM TRƯỚC, hiện từng mã /
 * từng người, bấm Ghi mới ghi — kèm tổng chênh đã thấy để máy chủ dừng nếu số đã đổi. */
async function tinhLaiGia(rows, ky, sauKhi) {
    const names = rows.filter((r) => r.name).map((r) => r.name);
    if (!names.length) { showToast('Không có phiếu nào để tính lại.', 'warning'); return; }
    let r;
    try { r = await withLoading(() => ns.luong.tinhLaiGia({ names, ghi: 0 }), 'Đang tính theo bảng đơn giá…'); } catch (e) { showToast(e.message, 'error', 6000); return; }
    const doi = (r.phieu || []).length;
    const c = showModal({
        title: `Tính lại giá theo bảng đơn giá — ${ky}`, wide: true,
        body: thanTinhGia(r, false),
        footer: `<button class="ns-btn ns-btn-ghost" data-ns-close>${doi ? 'Không ghi' : 'Đóng'}</button>${doi ? `<button class="ns-btn ns-btn-primary" id="l-tg-ghi">💾 Ghi giá mới cho ${doi} phiếu</button>` : ''}`,
    });
    const nut = c && c.querySelector('#l-tg-ghi');
    if (!nut) return;
    nut.onclick = async () => {
        closeModal();
        let k;
        try { k = await withLoading(() => ns.luong.tinhLaiGia({ names, ghi: 1, chenh: r.tong_chenh }), 'Đang ghi giá mới…'); } catch (e) { showToast(e.message, 'error', 8000); return; }
        showModal({ title: 'Kết quả tính lại giá', wide: true, body: thanTinhGia(k, true), footer: '<button class="ns-btn ns-btn-primary" data-ns-close>Đóng</button>' });
        if (sauKhi) sauKhi();
    };
}

/** Ghi Ngày sản xuất cho các phiếu NHÁP trong `rows`; máy chủ lưu bằng controller → tiền chuyên cần / hỗ trợ tính lại. */
async function datNgaySx(loai, rows, so, chiTrong, sauKhi, hoi = true) {
    const nhap = rows.filter((r) => r.name && r.docstatus === 0 && (!chiTrong || !(Number(r[O_NSX[loai]]) > 0)));
    if (!nhap.length) { showToast(chiTrong ? 'Mọi phiếu nháp đang xem đã có Ngày sản xuất.' : 'Không có phiếu nháp nào đang xem.', 'warning'); return; }
    if (hoi && !await confirmModal('Nhập Ngày sản xuất',
        `Ghi Ngày sản xuất = ${so} cho ${nhap.length} phiếu nháp ${TEN_LOAI[loai]}${chiTrong ? ' chưa nhập' : ''}. Chuyên cần và hỗ trợ việc làm của các phiếu này được tính lại.`,
        { okLabel: 'Ghi' })) return;
    let r;
    try { r = await withLoading(() => ns.luong.ngaySanXuat({ loai, names: nhap.map((x) => x.name), ngay_sx: so, chi_trong: chiTrong ? 1 : 0 }), 'Đang lưu…'); } catch (e) { showToast(e.message, 'error'); return; }
    ketQua('Nhập Ngày sản xuất', r, `Đã ghi Ngày sản xuất ${r.ngay_sx} cho ${r.da.length} phiếu${r.khong_doi.length ? ` (${r.khong_doi.length} phiếu vốn đã đúng)` : ''} — tiền đã tính lại.`);
    if (sauKhi) sauKhi();
}

/** Bấm "Xem" một dòng → phiếu lương đầy đủ (các khoản, sản phẩm, từng ngày) trong modal — như thẻ Phiếu lương sx. */
async function moPhieu(loai, name, nut, sauKhi) {
    let p;
    try { p = await withLoading(() => ns.phieuLuong.xem(DT[loai], name), 'Đang mở phiếu…'); } catch (e) { showToast(e.message, 'error'); return; }
    const deskUrl = `/app/${loai === 'nhat' ? 'salaryday' : 'sx-phieu-luong'}/${encodeURIComponent(p.name)}`;
    const c = showModal({
        title: `${p.ten} · T${p.thang}/${p.nam}`,
        body: phieuLuongHtml(p, { hienTen: true }),
        footer: `<a class="ns-btn" href="${escapeHtml(urlIn(loai, [p.name]))}" target="_blank" rel="noopener">🖨️ In phiếu</a>
            <a class="ns-btn" href="${escapeHtml(deskUrl)}" target="_blank">Mở trong ERPNext</a>
            ${QUAN_LY && p.docstatus === 0 ? '<button class="ns-btn ns-btn-primary" data-duyet-phieu>✅ Duyệt phiếu</button>' : ''}
            ${QUAN_LY && p.docstatus === 1 ? '<button class="ns-btn" data-huy-duyet-phieu>↩ Huỷ duyệt để sửa</button>' : ''}
            <button class="ns-btn" data-ns-close>Đóng</button>`,
    });
    const nutHuy = c && c.querySelector('[data-huy-duyet-phieu]');
    if (nutHuy) {
        nutHuy.onclick = () => {
            closeModal();
            huyDuyetPhieu(loai, [{ name: p.name, employee_name: p.ten, docstatus: 1, [O_TN[loai]]: p.thuc_nhan }], sauKhi);
        };
    }
    const nutDuyet = c && c.querySelector('[data-duyet-phieu]');
    if (nutDuyet) {
        nutDuyet.onclick = () => {
            closeModal();
            duyetPhieu(loai, [{ name: p.name, docstatus: 0, [O_TN[loai]]: p.thuc_nhan, [O_NSX[loai]]: p.ngay_san_xuat }], sauKhi);
        };
    }
    if (nut) nut.blur();
}

const SO = new Set(['ngaysanxuat', 'congngay', 'lamthem', 'luongngaycong', 'luonglamthem', 'anca', 'chuyencan', 'hotrongaycong', 'hotro', 'thuongkhac', 'thuongthamnien', 'tongtien', 'baohiem', 'tienphat', 'tongkhautru', 'luongthucnhan', 'luongck',
    'ngay_san_xuat', 'ngay_cong', 'luong_san_pham', 'tien_an', 'chuyen_can', 'ho_tro_ngay_cong', 'ho_tro', 'thuong_tham_nien', 'tong_tien', 'bao_hiem', 'tien_phat', 'tong_khau_tru', 'luong_thuc_nhan']);
const LE = new Set(['congngay', 'lamthem', 'ngay_cong', 'ngaysanxuat', 'ngay_san_xuat']);
const bpLabel = (d) => (d === '__none__' ? 'Chưa có bộ phận' : d || 'Tất cả');

export async function render({ container, query = {}, setHeader }) {
    const now = new Date();
    const st = { t: Number(query.t) || now.getMonth() + 1, n: Number(query.n) || now.getFullYear(), loai: query.loai === 'khoan' ? 'khoan' : 'nhat', bp: query.bp || '', tt: query.tt || '', q: query.q || '', data: null, loc: [], chon: new Set() };
    setHeader('Bảng lương tháng');
    container.innerHTML = html`
        <div class="ns-filters">
            <label class="ns-field"><span class="ns-field-label">Tháng</span><input class="ns-input" type="month" id="l-month" value="${st.n}-${String(st.t).padStart(2, '0')}"></label>
            <div class="ns-tabs" style="margin:0;flex:1"><button class="ns-tab ${st.loai === 'nhat' ? 'ns-active' : ''}" data-loai="nhat">Công nhật</button><button class="ns-tab ${st.loai === 'khoan' ? 'ns-active' : ''}" data-loai="khoan">Công khoán</button></div>
        </div>
        <div class="ns-filters ns-luong-loc">
            <div class="ns-search ns-luong-tim"><input id="l-q" type="search" autocomplete="off" placeholder="Tìm tên / mã nhân viên" aria-label="Tìm theo tên hoặc mã nhân viên" value="${st.q}"></div>
            <select class="ns-input" id="l-bp"><option value="">Mọi bộ phận</option>${raw((CTX.departments || []).map((d) => `<option value="${escapeHtml(d)}" ${st.bp === d ? 'selected' : ''}>${escapeHtml(bpLabel(d))}</option>`).join(''))}</select>
            <select class="ns-input" id="l-tt"><option value="">Mọi trạng thái</option><option value="duyet" ${st.tt === 'duyet' ? 'selected' : ''}>Đã duyệt</option><option value="nhap" ${st.tt === 'nhap' ? 'selected' : ''}>Nháp</option><option value="thieu" ${st.tt === 'thieu' ? 'selected' : ''}>Thiếu phiếu</option><option value="trung" ${st.tt === 'trung' ? 'selected' : ''}>Trùng</option><option value="chua_nsx" ${st.tt === 'chua_nsx' ? 'selected' : ''}>Nháp chưa nhập ngày SX</option></select>
            <div class="ns-actions"><button class="ns-btn ns-btn-sm" id="l-xlsx">⬇️ Xuất Excel</button><button class="ns-btn ns-btn-sm" id="l-ck" ${st.loai === 'nhat' ? '' : 'hidden'}>🏦 Danh sách chuyển khoản</button><a class="ns-btn ns-btn-sm" href="#/tai-khoan">🔑 Tài khoản xem lương</a></div>
        </div>
        <div class="ns-filters ns-luong-xl">
            <label class="ns-field"><span class="ns-field-label">Ngày sản xuất</span><input class="ns-input ns-nsx-tong" type="number" inputmode="numeric" min="1" max="31" step="1" id="l-nsx" placeholder="vd 26"></label>
            <label class="ns-luong-chk"><input type="checkbox" id="l-nsx-trong" checked> chỉ phiếu chưa nhập</label>
            <button class="ns-btn ns-btn-sm" id="l-nsx-ap">Ghi cho phiếu nháp đang xem</button>
            <span class="ns-luong-gian"></span>
            <span class="ns-text-sm ns-text-muted" id="l-chon-tt"></span>
            <button class="ns-btn ns-btn-sm" id="l-in">🖨️ In</button>
            ${raw(QUAN_LY ? '<button class="ns-btn ns-btn-sm ns-btn-primary" id="l-duyet">✅ Duyệt</button><button class="ns-btn ns-btn-sm" id="l-huy-duyet" disabled>↩ Huỷ duyệt</button>' : '')}
            ${raw(QUAN_LY ? `<button class="ns-btn ns-btn-sm" id="l-tinh-gia" title="Sửa bảng đơn giá xong: tính lại giá trên phiếu khoán nháp (có xem trước)" ${st.loai === 'khoan' ? '' : 'hidden'}>💱 Tính lại giá</button>` : '')}
        </div>
        <div id="l-kpi"></div>
        <div id="l-tim-tt" class="ns-luong-tim-tt" aria-live="polite" hidden></div>
        <div id="l-body">${raw(skeleton(300))}</div>
        <div class="ns-text-sm ns-text-muted ns-mt-2">Ngày sản xuất: gõ ở cột "Ngày SX" từng dòng, hoặc ô phía trên để ghi cho mọi phiếu nháp đang xem — chuyên cần, hỗ trợ việc làm tính theo ô này.
            ${raw(QUAN_LY ? 'Duyệt: tick chọn phiếu rồi bấm Duyệt (không chọn = mọi phiếu nháp đang xem); phiếu chưa nhập Ngày sản xuất / trùng không duyệt được. Phiếu đã duyệt cần sửa (đổi giá, đổi hình thức làm, chấm nhầm): tick chọn rồi bấm ↩ Huỷ duyệt — phải TICK từng phiếu, ghi lý do; phiếu thành bản nháp (tên thêm -1), sửa xong duyệt lại. Công khoán — sửa bảng đơn giá thì phiếu nháp KHÔNG tự đổi: bấm 💱 Tính lại giá (tick chọn phiếu, không chọn = mọi phiếu đang xem), xem trước từng mã / từng người rồi mới ghi; chỉ phiếu nháp.' : 'Duyệt / huỷ duyệt phiếu, tính lại giá: chỉ quản trị viên (HR Manager).')}
            In: tick chọn phiếu rồi bấm In (không chọn = mọi phiếu đang xem). Đang tìm tên thì "đang xem" là các dòng tìm thấy; Xuất Excel vẫn xuất cả bảng. Sửa công → <a href="/chamcong2">Chấm công</a>; sửa khoản khác → mở phiếu trong ERPNext. Đỏ = thiếu phiếu, cam = trùng, xám = nháp.</div>`;

    const body = container.querySelector('#l-body'); const kpi = container.querySelector('#l-kpi');
    const nutIn = container.querySelector('#l-in'); const nutDuyet = container.querySelector('#l-duyet'); const nutHuy = container.querySelector('#l-huy-duyet'); const chonTT = container.querySelector('#l-chon-tt');
    const oTim = container.querySelector('#l-q'); const timTT = container.querySelector('#l-tim-tt');
    function sync() { replaceQuery({ t: st.t, n: st.n, loai: st.loai, bp: st.bp, tt: st.tt, q: st.q.trim() }); }
    // Tìm ngay trên các dòng đã tải (không gọi máy chủ): gõ tới đâu lọc tới đó. Ô tìm giữ nguyên khi đổi tháng / tab / bộ phận
    // — chữ đang tìm luôn nằm trong ô và có dòng "Tìm … : x / y người" ngay trên bảng, nên không có bộ lọc ẩn.
    oTim.oninput = () => { st.q = oTim.value; sync(); draw(); };
    const xoaTim = () => { st.q = ''; oTim.value = ''; sync(); draw(); oTim.focus(); };
    container.querySelector('#l-month').onchange = (e) => { const [n, t] = e.target.value.split('-'); st.t = Number(t); st.n = Number(n); sync(); load(); };
    container.querySelectorAll('[data-loai]').forEach((b) => { b.onclick = () => { st.loai = b.dataset.loai; container.querySelectorAll('[data-loai]').forEach((x) => x.classList.toggle('ns-active', x === b)); container.querySelector('#l-ck').hidden = st.loai !== 'nhat'; const tg = container.querySelector('#l-tinh-gia'); if (tg) tg.hidden = st.loai !== 'khoan'; sync(); load(); }; });
    container.querySelector('#l-bp').onchange = (e) => { st.bp = e.target.value; sync(); load(); };
    container.querySelector('#l-tt').onchange = (e) => { st.tt = e.target.value; st.chon.clear(); sync(); draw(); };
    container.querySelector('#l-xlsx').onclick = async () => { try { await withLoading(() => ns.luong.xuatExcel({ thang: st.t, nam: st.n, loai: st.loai, department: st.bp || null }), 'Đang xuất…'); } catch (e) { showToast(e.message, 'error'); } };
    container.querySelector('#l-ck').onclick = async () => { try { await withLoading(() => ns.luong.chuyenKhoan({ thang: st.t, nam: st.n }), 'Đang xuất…'); } catch (e) { showToast(e.message, 'error'); } };

    /** Phiếu bấm nút sẽ tác động: đã chọn → các dòng đã chọn; chưa chọn gì → mọi dòng đang xem. */
    const dangChon = () => (st.chon.size ? st.loc.filter((r) => r.name && st.chon.has(r.name)) : st.loc.filter((r) => r.name));
    function capNhatNut() {
        const ds = dangChon(); const nhap = ds.filter((r) => r.docstatus === 0).length;
        chonTT.innerHTML = st.chon.size ? `Đã chọn ${st.chon.size} phiếu · <a href="javascript:void 0" id="l-bo-chon">bỏ chọn</a>` : '';
        const bo = chonTT.querySelector('#l-bo-chon'); if (bo) bo.onclick = () => { st.chon.clear(); draw(); };
        nutIn.textContent = `🖨️ In ${ds.length} phiếu`; nutIn.disabled = !ds.length;
        if (nutDuyet) { nutDuyet.textContent = `✅ Duyệt ${nhap} phiếu nháp`; nutDuyet.disabled = !nhap; }
        // Huỷ duyệt là mở lại lương đã chốt: CHỈ phiếu được TICK (không có lối "không chọn = tất cả" như Duyệt / In).
        if (nutHuy) {
            const daDuyet = st.chon.size ? ds.filter((r) => r.docstatus === 1).length : 0;
            nutHuy.textContent = daDuyet ? `↩ Huỷ duyệt ${daDuyet} phiếu đã chọn` : '↩ Huỷ duyệt';
            nutHuy.disabled = !daDuyet;
            nutHuy.title = daDuyet ? '' : 'Tick chọn phiếu ĐÃ DUYỆT cần sửa rồi bấm';
        }
    }
    nutIn.onclick = () => { const ds = dangChon(); if (ds.length) window.open(urlIn(st.loai, ds.map((r) => r.name)), '_blank', 'noopener'); };
    if (nutDuyet) nutDuyet.onclick = () => duyetPhieu(st.loai, dangChon(), load);
    if (nutHuy) nutHuy.onclick = () => { if (st.chon.size) huyDuyetPhieu(st.loai, dangChon(), load); };
    const nutGia = container.querySelector('#l-tinh-gia');
    if (nutGia) nutGia.onclick = () => { if (st.loai === 'khoan') tinhLaiGia(dangChon(), `tháng ${st.t}/${st.n}`, load); };
    container.querySelector('#l-nsx-ap').onclick = () => {
        const so = soNgaySx(container.querySelector('#l-nsx').value);
        if (!so) { showToast('Ngày sản xuất là số nguyên từ 1 đến 31.', 'warning'); container.querySelector('#l-nsx').focus(); return; }
        datNgaySx(st.loai, st.loc, so, container.querySelector('#l-nsx-trong').checked, load);
    };

    async function load() {
        body.innerHTML = skeleton(300); kpi.innerHTML = ''; st.chon.clear();
        try { st.data = await ns.luong.bang({ thang: st.t, nam: st.n, loai: st.loai, department: st.bp || null }); draw(); }
        catch (e) { body.innerHTML = `<div class="ns-risk-bar">${escapeHtml(e.message)}</div>`; }
    }
    function draw() {
        const d = st.data; if (!d) return;
        const thucNhan = O_TN[st.loai]; const oNsx = O_NSX[st.loai];
        const nhapThieu = d.dong.filter((r) => r.name && r.docstatus === 0 && !(Number(r[oNsx]) > 0)).length;
        kpi.innerHTML = `<div class="ns-kpi-grid ns-mb-3">
            <div class="ns-kpi-card"><div class="ns-kpi-label">Tổng thực nhận</div><div class="ns-kpi-value success">${formatNumber(d.tong[thucNhan])}</div><div class="ns-kpi-sub">T${d.thang}/${d.nam} · ${d.dong.length} người</div></div>
            <div class="ns-kpi-card"><div class="ns-kpi-label">Đã duyệt</div><div class="ns-kpi-value">${d.so_duyet}</div></div>
            <div class="ns-kpi-card"><div class="ns-kpi-label">Nháp</div><div class="ns-kpi-value ${d.so_nhap ? 'warning' : ''}">${d.so_nhap}</div>${nhapThieu ? `<div class="ns-kpi-sub" id="l-kpi-nsx">${nhapThieu} phiếu chưa nhập ngày SX</div>` : ''}</div>
            <div class="ns-kpi-card"><div class="ns-kpi-label">Thiếu phiếu</div><div class="ns-kpi-value ${d.so_thieu_phieu ? 'danger' : ''}">${d.so_thieu_phieu}</div></div></div>
            ${d.co_nguon ? '' : `<div class="ns-risk-bar">Site chưa có bảng ${st.loai === 'nhat' ? 'SalaryDay' : 'SX Phieu Luong'} — không đọc được phiếu.</div>`}`;
        let rows = d.dong;
        if (st.tt === 'duyet') rows = rows.filter((r) => r.docstatus === 1);
        if (st.tt === 'nhap') rows = rows.filter((r) => r.docstatus === 0);
        if (st.tt === 'thieu') rows = rows.filter((r) => r.thieu_phieu);
        if (st.tt === 'trung') rows = rows.filter((r) => r.trung);
        if (st.tt === 'chua_nsx') rows = rows.filter((r) => r.name && r.docstatus === 0 && !(Number(r[oNsx]) > 0));
        // Tìm tên: lọc SAU bộ lọc trạng thái. Từ đây "đang xem" = các dòng tìm thấy — nút In / Duyệt / Ghi ngày SX không tick
        // chỉ đụng tới chúng (số phiếu ghi ngay trên nút); tick của dòng bị ẩn thì bỏ (vòng for bên dưới), như các bộ lọc khác.
        const q = khongDau(st.q); const truocTim = rows.length;
        if (q) rows = rows.filter((r) => khongDau(`${r.employee_name || ''} ${r.employee || ''}`).includes(q));
        timTT.hidden = !q;
        timTT.innerHTML = q ? `Tìm “${escapeHtml(st.q.trim())}”: <b>${rows.length}</b> / ${truocTim} người · <a href="javascript:void 0" id="l-tim-xoa">✕ Bỏ tìm</a>` : '';
        const nutXoa = timTT.querySelector('#l-tim-xoa'); if (nutXoa) nutXoa.onclick = xoaTim;
        st.loc = rows;
        for (const n of [...st.chon]) if (!rows.some((r) => r.name === n)) st.chon.delete(n);
        capNhatNut();
        if (!rows.length) { body.innerHTML = emptyState('🧾', q && truocTim ? `Không có nhân viên nào khớp “${st.q.trim()}” trong ${truocTim} người đang xem` : 'Không có dòng nào'); return; }
        const cot = d.cot; const lb = d.label;
        const tong = {}; cot.forEach((c) => { if (SO.has(c)) tong[c] = rows.reduce((s, r) => s + (Number(r[c]) || 0), 0); });
        const coPhieu = rows.filter((r) => r.name);
        const het = coPhieu.length && coPhieu.every((r) => st.chon.has(r.name));
        const o = (r, c) => {
            if (c === oNsx && r.name && r.docstatus === 0) {
                return `<input class="ns-input ns-nsx" type="number" inputmode="numeric" min="1" max="31" step="1" value="${r[c] ? Number(r[c]) : ''}" data-nsx="${escapeHtml(r.name)}" aria-label="Ngày sản xuất ${escapeHtml(r.employee_name)}" placeholder="—">`;
            }
            return r[c] == null ? '' : SO.has(c) ? formatNumber(r[c], LE.has(c) ? 1 : 0) : escapeHtml(r[c]);
        };
        const renderSlice = (slice, start) => `<div class="ns-table-wrap"><table class="ns-table"><thead><tr><th><input type="checkbox" data-chon-het ${het ? 'checked' : ''} aria-label="Chọn mọi phiếu đang xem"></th><th>#</th><th class="ns-sticky">Nhân viên</th><th>Bộ phận</th><th>Phiếu</th>${cot.map((c) => `<th class="${SO.has(c) ? 'ns-num' : ''}">${escapeHtml(lb[c] || c)}</th>`).join('')}<th></th></tr></thead><tbody>
            ${slice.map((r, i) => `<tr class="${r.thieu_phieu ? 'ns-row-do' : r.trung ? 'ns-row-cam' : r.docstatus === 0 ? 'ns-row-xam' : ''}">
                <td>${r.name ? `<input type="checkbox" data-chon="${escapeHtml(r.name)}" ${st.chon.has(r.name) ? 'checked' : ''} aria-label="Chọn phiếu ${escapeHtml(r.employee_name)}">` : ''}</td>
                <td class="ns-text-muted">${start + i + 1}</td><td class="ns-sticky"><a href="#/nv/${escapeHtml(r.employee)}?tab=luong&t=${d.thang}&n=${d.nam}" style="font-weight:700">${escapeHtml(r.employee_name)}</a><div class="ns-sub">${escapeHtml(r.employee)}</div></td>
                <td>${escapeHtml(r.department || '—')}</td>
                <td>${r.thieu_phieu ? '<span class="ns-badge ns-badge-danger">Thiếu phiếu</span>' : `<span class="ns-badge ${r.docstatus === 1 ? 'ns-badge-success' : 'ns-badge-warning'}">${r.docstatus === 1 ? 'Đã duyệt' : 'Nháp'}</span>${r.trung ? ` <span class="ns-badge ns-badge-danger" title="${r.so_phieu} phiếu">Trùng</span>` : ''}`}</td>
                ${cot.map((c) => `<td class="${SO.has(c) ? 'ns-num' : ''}">${o(r, c)}</td>`).join('')}
                <td class="ns-actions">${r.name ? `<button class="ns-btn ns-btn-sm ns-btn-primary" data-xem="${escapeHtml(r.name)}">🧾 Xem</button><a class="ns-btn ns-btn-sm" href="${escapeHtml(urlIn(st.loai, [r.name]))}" target="_blank" rel="noopener" data-in="${escapeHtml(r.name)}">🖨️ In</a>${QUAN_LY && r.docstatus === 0 ? `<button class="ns-btn ns-btn-sm" data-duyet="${escapeHtml(r.name)}">✅ Duyệt</button>` : ''}${QUAN_LY && r.docstatus === 1 ? `<button class="ns-btn ns-btn-sm" data-huy-duyet="${escapeHtml(r.name)}" title="Mở lại phiếu đã duyệt để sửa">↩ Huỷ duyệt</button>` : ''}<a class="ns-btn ns-btn-sm" href="/app/${st.loai === 'nhat' ? 'salaryday' : 'sx-phieu-luong'}/${encodeURIComponent(r.name)}" target="_blank">Mở phiếu</a>` : ''}</td></tr>`).join('')}</tbody>
            <tfoot><tr><td></td><td></td><td class="ns-sticky">TỔNG (${rows.length})</td><td></td><td></td>${cot.map((c) => `<td class="${SO.has(c) ? 'ns-num' : ''}">${SO.has(c) ? formatNumber(tong[c], LE.has(c) ? 1 : 0) : ''}</td>`).join('')}<td></td></tr></tfoot></table></div>`;
        // paged gọi onDraw sau mỗi lần vẽ (cả khi chuyển trang) → gắn sự kiện cho các nút của trang đang hiện
        body.innerHTML = paged({ rows, pageSize: 50, render: renderSlice, onDraw: (el) => {
            el.querySelectorAll('[data-xem]').forEach((b) => { b.onclick = () => moPhieu(st.loai, b.dataset.xem, b, load); });
            el.querySelectorAll('[data-duyet]').forEach((b) => { b.onclick = () => duyetPhieu(st.loai, rows.filter((r) => r.name === b.dataset.duyet), load); });
            el.querySelectorAll('[data-huy-duyet]').forEach((b) => { b.onclick = () => huyDuyetPhieu(st.loai, rows.filter((r) => r.name === b.dataset.huyDuyet), load); });
            el.querySelectorAll('[data-chon]').forEach((c) => { c.onchange = () => { if (c.checked) st.chon.add(c.dataset.chon); else st.chon.delete(c.dataset.chon); capNhatNut(); }; });
            el.querySelectorAll('[data-chon-het]').forEach((c) => { c.onchange = () => { coPhieu.forEach((r) => (c.checked ? st.chon.add(r.name) : st.chon.delete(r.name))); draw(); }; });
            el.querySelectorAll('[data-nsx]').forEach((inp) => {
                inp.onchange = () => {
                    const so = soNgaySx(inp.value);
                    const r = rows.find((x) => x.name === inp.dataset.nsx);
                    if (!so) { showToast('Ngày sản xuất là số nguyên từ 1 đến 31.', 'warning'); inp.value = r && r[oNsx] ? Number(r[oNsx]) : ''; return; }
                    if (r) datNgaySx(st.loai, [r], so, false, load, false);
                };
            });
        } });
    }
    sync(); load();
    return () => {};
}
