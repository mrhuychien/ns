// Phiếu lương — dựng HTML từ view model của ns.api.phieu_luong. Port thẻ Phiếu lương của app sx (D110) + từng
// ngày (D234), thêm LỊCH từng ngày và mục KHẤU TRỪ (yêu cầu 30/11/2026). Thứ tự như phiếu giấy:
//   Thu nhập (các khoản → Tổng thu nhập) → Khấu trừ (bảo hiểm xã hội, các khoản phạt kèm từng lỗi, tổng khấu trừ)
//   → Thực nhận → Lịch từng ngày (bấm một ngày → cuộn tới đúng ngày đó ở bảng Từng ngày; 02/12/2026: chuyển từ dưới
//   Tổng thu nhập xuống dưới Thực nhận — đọc liền một mạch thu nhập → khấu trừ → thực nhận rồi mới tới chi tiết ngày)
//   → Sản phẩm trong tháng → Từng ngày → Ghi chú.
//
// Dùng chung ba chỗ: tab Công & lương của hồ sơ, bảng lương tháng (nút Xem), trang công nhân /phieuluong.
// Mọi số lấy NGUYÊN từ server — component không tự nhân / cộng lại tiền (hai nơi tính là hai con số).
// Trả HTML thuần; sự kiện DUY NHẤT là bấm lịch / "↑ Lịch": một listener ủy quyền trên document (gắn một lần khi nạp
// module), tìm đích TRONG CÙNG phiếu (.ns-pl) — không dùng id toàn trang, hai phiếu cùng màn không cuộn nhầm nhau.
import { escapeHtml as esc, formatNumber } from '../lib/format.js';

const so = (n) => formatNumber(Math.round(n || 0));
const dong = (n) => `${so(n)} đ`;
const tru = (n) => `− ${dong(n)}`;
const ngayThang = (iso) => (iso ? `${String(iso).slice(8, 10)}/${String(iso).slice(5, 7)}` : '');
// Ô lịch hẹp (≈ 40px ở màn 360px): tiền viết gọn — 312.500 → "312,5k", 15.437.500 → "15,4tr". Số đủ ở bảng Từng ngày.
const gon = (n) => {
    const a = Math.abs(n || 0);
    if (a >= 1e6) return `${formatNumber(Math.round(n / 1e5) / 10, 1)}tr`;
    if (a >= 1e3) return `${formatNumber(Math.round(n / 100) / 10, 1)}k`;
    return formatNumber(n);
};

/** Nhãn trạng thái. Trang công nhân gọi phiếu nháp là "Tạm tính" — số còn đổi được. */
export function nhanTrangThai(p, { congNhan = false } = {}) {
    if (p.docstatus === 2) return '<span class="ns-badge ns-badge-danger">Đã huỷ</span>';
    if (p.docstatus === 1) return '<span class="ns-badge ns-badge-success">Đã duyệt</span>';
    return `<span class="ns-badge ns-badge-warning">${congNhan ? 'Tạm tính' : 'Nháp'}</span>`;
}

function hang(trai, phai, { phu = '', lop = '' } = {}) {
    return `<div class="ns-pl-row ${lop}"><div class="ns-pl-row-ten">${trai}${phu ? `<div class="ns-pl-phu">${phu}</div>` : ''}</div>
        <div class="ns-pl-row-so">${phai}</div></div>`;
}

// ─────────────────────────────────────────────────────────────────── lịch ──

const NGAY_MS = 86400000;
const THU_NGAN = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const msCua = (iso) => {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ''));
    return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : null;
};
const isoCua = (ms) => new Date(ms).toISOString().slice(0, 10);
const thuCua = (ms) => (new Date(ms).getUTCDay() + 6) % 7; // 0 = Thứ 2 … 6 = Chủ nhật
// Ngày tính như Chủ nhật (ngày lễ — SX Settings → "Ngày tính như Chủ nhật"): khoán ghi hệ số số (1,2) lên dòng ngày, công
// nhật ghi cờ he_so (ns.salaryday.tien_tung_ngay). Chủ nhật thật xét riêng theo thứ.
const laNgayLe = (x) => !!x && x.thu !== 'Chủ nhật' && (x.he_so === true || Number(x.he_so) > 1);

/** Một ô ngày. Công khoán: THU NHẬP NGÀY của phiếu (thu_nhap_ngay = lương SP × hệ số + tiền ăn, nguyên số). Công nhật:
 * TIỀN ƯỚC TÍNH của ngày (server tách bằng đúng công thức tháng — ns.salaryday.tien_tung_ngay) + giờ làm thêm; server
 * chưa có ước tính (bản cũ / phiếu chưa có lương cơ bản) thì ghi CÔNG + giờ như trước. Ngày có dòng ở bảng Từng ngày →
 * ô là NÚT, bấm thì cuộn tới dòng đó. */
function oNgay(p, ms, x) {
    const d = new Date(ms);
    const iso = isoCua(ms);
    const nhan = d.getUTCMonth() + 1 === p.thang ? String(d.getUTCDate()) : `${d.getUTCDate()}/${d.getUTCMonth() + 1}`;
    const cn = thuCua(ms) === 6 || laNgayLe(x) ? ' ns-pl-lich-cn' : '';
    let giua = '';
    let lop = '';
    let moTa = '';
    if (x && p.loai === 'khoan') {
        const thieuGia = (x.sp || []).some((r) => !r.theo_gio && !r.don_gia);
        giua = `<span class="ns-pl-lich-tien">${thieuGia && !x.thu_nhap ? '⚠' : esc(gon(x.thu_nhap))}</span>`;
        lop = thieuGia ? ' ns-pl-lich-canh' : '';
        moTa = `${dong(x.thu_nhap)}${thieuGia ? ', có sản phẩm chưa có giá' : ''}`;
    } else if (x && (x.cong || x.them_gio)) {
        const gio = x.them_gio ? `<span class="ns-pl-lich-gio">+${formatNumber(x.them_gio, 1)}h</span>` : '';
        const cong = [x.cong ? `${formatNumber(x.cong, 2)} công` : '', x.them_gio ? `${formatNumber(x.them_gio, 2)} giờ làm thêm` : '']
            .filter(Boolean).join(', ');
        if (p.uoc_tinh && x.tien !== undefined) {
            giua = `<span class="ns-pl-lich-tien">${esc(gon(x.tien))}</span>${gio}`;
            moTa = `khoảng ${dong(x.tien)} (${cong})`;
        } else {
            giua = `${x.cong ? `<span class="ns-pl-lich-tien">${formatNumber(x.cong, 2)}</span>` : ''}${gio}`;
            moTa = cong;
        }
    }
    if (!giua) return `<div class="ns-pl-lich-o${cn}"><span class="ns-pl-lich-so">${esc(nhan)}</span></div>`;
    return `<button type="button" class="ns-pl-lich-o ns-pl-lich-co${cn}${lop}" data-pl-den="${iso}"
        aria-label="${esc(`Ngày ${ngayThang(iso)}: ${moTa} — xem chi tiết`)}"><span class="ns-pl-lich-so">${esc(nhan)}</span>${giua}</button>`;
}

/** Lịch tháng của một phiếu (T2 → CN). Rỗng khi phiếu không có ngày nào. */
export function lichHtml(p) {
    const khoan = p.loai === 'khoan';
    const theoNgay = new Map();
    (p.ngay || []).forEach((x) => {
        const ms = msCua(x.ngay);
        if (ms !== null) theoNgay.set(ms, x);
    });
    if (!theoNgay.size || !p.thang || !p.nam) return '';
    let tu = Date.UTC(p.nam, p.thang - 1, 1);
    let den = Date.UTC(p.nam, p.thang, 0);
    // Ngày lệch tháng (kỳ lương vắt tháng) vẫn có ô — nới tối đa 40 ngày: một ngày gõ nhầm năm không kéo lịch dài ra
    // hàng trăm ô (ngày đó vẫn có ở bảng Từng ngày).
    for (const ms of theoNgay.keys()) {
        if (ms < tu && tu - ms <= 40 * NGAY_MS) tu = ms;
        if (ms > den && ms - den <= 40 * NGAY_MS) den = ms;
    }
    const o = THU_NGAN.map((t, i) => `<div class="ns-pl-lich-thu${i === 6 ? ' ns-pl-lich-cn' : ''}">${t}</div>`);
    for (let i = thuCua(tu); i > 0; i--) o.push('<div class="ns-pl-lich-o ns-pl-lich-trong" aria-hidden="true"></div>');
    for (let ms = tu; ms <= den; ms += NGAY_MS) o.push(oNgay(p, ms, theoNgay.get(ms)));
    const u = !khoan && p.uoc_tinh;
    const ten = khoan ? 'Lịch thu nhập từng ngày' : u ? 'Lịch thu nhập từng ngày (ước tính)' : 'Lịch công từng ngày';
    const coLe = [...theoNgay.values()].some(laNgayLe);
    const chu = khoan ? 'Số trong ô: k = nghìn đồng, tr = triệu đồng (312,5k = 312.500 đ).'
        : u ? 'Số trong ô: tiền ước tính của ngày = ngày công + làm thêm + ăn ca, theo bảng chấm công (k = nghìn đồng). Chuyên cần, hỗ trợ, thưởng… tính theo tháng.'
            : 'Số trong ô là công · giờ làm thêm. Tiền công nhật tính cả tháng (Lương ngày công, Lương làm thêm ở trên).';
    return `<div class="ns-pl-muc">${ten}</div>
        <div class="ns-pl-lich" role="group" aria-label="${esc(ten)} tháng ${esc(p.thang)}/${esc(p.nam)}">${o.join('')}</div>
        <div class="ns-pl-lich-chu">${chu}${coLe ? ' Số đỏ: Chủ nhật và ngày lễ tính như Chủ nhật.' : ''} Bấm một ngày để xem chi tiết ngày đó.</div>
        ${u ? tongUocTinh(u) : ''}`;
}

/** Công nhật: "Cộng các ngày" (ước tính) so với ba khoản theo ngày TRÊN PHIẾU — khớp thì đánh dấu ✓, lệch thì nói rõ
 * số trên phiếu mới là số được trả (phiếu chưa tính lại theo chấm công mới / có điều chỉnh tay). */
function tongUocTinh(u) {
    return `<div class="ns-pl-lich-tong ${u.khop ? 'ns-pl-khop' : 'ns-pl-lech'}">Cộng các ngày: <b>${esc(dong(u.tong))}</b>${u.khop
        ? ' = lương ngày công + làm thêm + ăn ca trên phiếu ✓'
        : ` · phiếu đang ghi <b>${esc(dong(u.phieu))}</b> cho ba khoản này (chưa tính lại theo chấm công mới, hoặc có điều chỉnh tay) — tiền được trả là số trên phiếu.`}</div>`;
}

/** Cách ước tính tiền một ngày công nhật — đơn giá của CHÍNH phiếu này, công nhân tự nhẩm lại được. */
function cachUocTinh(u) {
    return `<div class="ns-pl-lich-chu">Cách ước tính: 1 công = <b>${esc(dong(u.don_gia_cong))}</b> (lương cơ bản ÷ 26)${
        u.binh_duong ? '' : ` · Chủ nhật, ngày lễ × ${formatNumber(u.he_so_le, 2)}`} · 1 giờ làm thêm = <b>${esc(dong(u.gio_them))}</b>${
        u.an_ca ? ` · ăn ca ${esc(dong(u.an_ca))} ${u.binh_duong ? 'mỗi công nguyên' : 'ngày đủ 1 công'}` : ''}${
        u.an_dem ? ` · ăn đêm ${esc(dong(u.an_dem))} khi làm thêm trên ${formatNumber(u.gio_an_dem || 3, 2)} giờ` : ''}.</div>`;
}

/** Bấm ô lịch → cuộn tới ngày đó (nháy sáng); bấm "↑ Lịch" ở đầu một ngày → cuộn về lịch. */
function bamLich(e) {
    const b = e.target instanceof Element ? e.target.closest('[data-pl-den]') : null;
    const phieu = b && b.closest('.ns-pl');
    if (!phieu) return;
    const den = b.dataset.plDen;
    const dich = den === 'lich' ? phieu.querySelector('.ns-pl-lich')
        : [...phieu.querySelectorAll('[data-pl-ngay]')].find((el) => el.dataset.plNgay === den);
    if (!dich) return;
    e.preventDefault();
    const it = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    dich.scrollIntoView({ behavior: it ? 'auto' : 'smooth', block: 'start' });
    // Safari dưới 14.5 chưa hiểu scroll-margin-top (shell.css), chỗ vừa nhảy tới nằm khuất sau đầu trang / đầu cột → tự lùi lại.
    if (!('scrollMarginTop' in document.documentElement.style)) {
        const hop = dich.closest('.ns-modal-content');
        const le = hop ? (den === 'lich' ? 8 : 42) : (den === 'lich' ? 68 : 104);
        const khuat = (hop ? hop.getBoundingClientRect().top : 0) + le - dich.getBoundingClientRect().top;
        if (khuat > 0) { if (hop) hop.scrollTop -= khuat; else window.scrollBy(0, -khuat); }
    }
    if (den === 'lich') return;
    const sang = dich.closest('.ns-pl-ngay-nhom') || dich;
    sang.classList.remove('ns-pl-sang');
    void sang.offsetWidth; // bấm lại đúng ngày đó: chạy lại hiệu ứng
    sang.classList.add('ns-pl-sang');
    clearTimeout(sang.nsPlHen);
    sang.nsPlHen = setTimeout(() => sang.classList.remove('ns-pl-sang'), 2200);
}
if (typeof document !== 'undefined' && !document.nsPlLich) {
    document.nsPlLich = true;
    document.addEventListener('click', bamLich);
}

// ────────────────────────────────────────────────────────────── từng ngày ──

/** Một ngày công khoán (D234): đầu ngày (ngày · thứ · chấm ăn), mỗi sản phẩm một dòng (làm theo giờ: số giờ × đơn
 * giá / giờ), rồi CỘNG NGÀY = thu nhập ngày của phiếu. Có hệ số (Chủ nhật / 1-1) hay tiền ăn thì ghi phép tính:
 * lương SP × hệ số + tiền ăn. `coLich`: có lịch phía trên → đầu ngày có nút "↑ Lịch". */
export function veNgayKhoan(x, coLich = false) {
    const an = [x.an_ca ? 'ăn ca' : '', x.an_dem ? 'ăn đêm' : ''].filter(Boolean).join(' · ');
    const phepTinh = x.he_so > 1 || x.tien_an ? [
        x.luong_sp ? `lương SP ${so(x.luong_sp)}${x.he_so > 1 ? ` × ${formatNumber(x.he_so, 2)}` : ''}` : '',
        x.tien_an ? `tiền ăn ${so(x.tien_an)}` : '',
    ].filter(Boolean).join(' + ') : '';
    return `<tbody class="ns-pl-ngay-nhom">
        <tr class="ns-pl-ngay-dau"${x.ngay ? ` data-pl-ngay="${esc(x.ngay)}"` : ''}><td colspan="4">${
    coLich === true ? '<button type="button" class="ns-pl-ve-lich" data-pl-den="lich" aria-label="Về lịch">↑ Lịch</button>' : ''}<b>${
    esc(ngayThang(x.ngay))}${x.thu ? ` · ${esc(x.thu)}` : ''}</b>${laNgayLe(x) ? ' <span class="ns-pl-le">· tính như Chủ nhật</span>' : ''}${
    an ? ` <span class="ns-pl-phu">· ${esc(an)}</span>` : ''}</td></tr>
        ${(x.sp || []).map((r) => `<tr>
            <td>${esc(r.ten || '')}${r.cach_lam ? ` <span class="ns-pl-phu">· ${esc(r.cach_lam)}</span>` : ''}</td>
            <td>${r.theo_gio ? `${formatNumber(r.so_luong, 2)}&nbsp;giờ` : formatNumber(r.so_luong)}</td>
            <td>${r.don_gia ? formatNumber(r.don_gia) : '<span class="ns-pl-canh">⚠ chưa có giá</span>'}</td>
            <td>${so(r.thanh_tien)}</td></tr>`).join('')}
        <tr class="ns-pl-ngay-cong"><td colspan="3">Cộng ngày${phepTinh ? ` <span class="ns-pl-phu">(${esc(phepTinh)})</span>` : ''}</td>
            <td><b>${so(x.thu_nhap)}</b></td></tr>
    </tbody>`;
}

/** Bảng chấm công một tháng công nhật: ngày · công · thêm giờ (số gốc của bảng chấm công) + TIỀN ƯỚC TÍNH của ngày khi
 * server có ước tính (u = p.uoc_tinh), kèm dòng cách ước tính bên dưới. */
function bangChamCong(ngay, u) {
    return `<table class="ns-pl-ngay ns-pl-cc"><thead><tr><th>Ngày</th><th>Công</th><th>Thêm giờ</th>${u ? '<th>Tiền ước tính</th>' : ''}</tr></thead><tbody>
        ${ngay.map((x) => `<tr class="${x.thu === 'Chủ nhật' || laNgayLe(x) ? 'ns-pl-cn' : ''}${!x.cong && !x.them_gio ? ' ns-pl-trong' : ''}"${
    x.ngay ? ` data-pl-ngay="${esc(x.ngay)}"` : ''}>
            <td><b>${esc(ngayThang(x.ngay))}</b>${x.thu ? ` <span class="ns-pl-phu">· ${esc(x.thu)}</span>` : ''}${
    laNgayLe(x) ? ' <span class="ns-pl-le">· như Chủ nhật</span>' : ''}</td>
            <td>${x.cong ? formatNumber(x.cong, 2) : '–'}</td>
            <td>${x.them_gio ? `${formatNumber(x.them_gio, 2)}&nbsp;giờ` : '–'}</td>${
    u ? `<td>${x.tien ? `${so(x.tien)}${x.he_so ? ` <span class="ns-pl-phu">×${formatNumber(u.he_so_le, 2)}</span>` : ''}` : '–'}</td>` : ''}</tr>`).join('')}
    </tbody></table>${u ? cachUocTinh(u) : ''}`;
}

// ─────────────────────────────────────────────────────────────── khấu trừ ──

// Server chưa restart sau cập nhật (còn bản cũ) chỉ trả p.tru — đọc lại từ đó, mục Khấu trừ không ghi nhầm 0 đồng.
const tuTru = (p, re) => ((p.tru || []).find((x) => re.test(x.ten)) || {}).tien || 0;

/**
 * Dòng chữ nhỏ dưới "Bảo hiểm xã hội 0 đ". sx D248 — công nhật được thêm vào bảng ghi hộp có hai phiếu một tháng, bảo
 * hiểm trừ ở phiếu CÔNG NHẬT: phiếu khoán của họ ghi rõ điều đó (kèm số đã trừ nếu phiếu công nhật đã có) thay vì
 * "Tháng này không trừ".
 */
function chuBaoHiem0(p) {
    if (!p.bh_o_phieu_nhat) return 'Tháng này không trừ';
    return p.bh_phieu_nhat > 0 ? `Đã trừ ${dong(p.bh_phieu_nhat)} ở phiếu lương công nhật` : 'Trừ ở phiếu lương công nhật';
}

/** Mục Khấu trừ — LUÔN có (kể cả 0 đồng): bảo hiểm xã hội, các khoản phạt (từng lỗi ngay bên dưới), tổng khấu trừ. */
function khauTruHtml(p) {
    const bh = p.bao_hiem !== undefined ? p.bao_hiem : tuTru(p, /bảo hiểm/i);
    const tp = p.tien_phat !== undefined ? p.tien_phat : tuTru(p, /phạt/i);
    const khac = p.khau_tru_khac || 0;
    const phat = p.phat || [];
    return [
        hang('Bảo hiểm xã hội', esc(bh ? tru(bh) : dong(0)), { lop: bh ? 'ns-pl-row-tru' : 'ns-pl-row-0', phu: bh ? '' : esc(chuBaoHiem0(p)) }),
        hang('Các khoản phạt', esc(tp ? tru(tp) : dong(0)), { lop: tp ? 'ns-pl-row-tru' : 'ns-pl-row-0', phu: phat.length ? '' : 'Không có lỗi phạt' }),
        ...phat.map((x) => hang(esc(x.ly_do || 'Lỗi phạt'), esc(tru(x.tien)), {
            lop: 'ns-pl-row-con',
            phu: x.so_luong ? `${formatNumber(x.so_luong, 2)} × ${formatNumber(x.gia_tien)} đ` : '',
        })),
        khac ? hang('Khấu trừ khác', esc(khac > 0 ? tru(khac) : `+ ${dong(-khac)}`), { lop: 'ns-pl-row-tru', phu: 'Phần chênh giữa tổng khấu trừ trên phiếu và các khoản trên' }) : '',
        hang('Tổng khấu trừ', esc(p.tong_khau_tru ? tru(p.tong_khau_tru) : dong(0)), { lop: `ns-pl-row-tong${p.tong_khau_tru ? ' ns-pl-row-tru' : ''}` }),
    ].join('');
}

/**
 * HTML một phiếu lương.
 * @param p view model (ns.api.phieu_luong.xem_doc)
 * @param opts.congNhan  trang công nhân: nháp gọi là "Tạm tính" + dòng nhắc
 * @param opts.xemThay   phòng nhân sự đang xem như công nhân: phiếu tạm tính công nhân CHƯA thấy (p.cong_nhan_thay
 *                       === false) được ghi rõ — HR thấy cả phiếu tạm tính, công nhân chỉ thấy phiếu đã duyệt
 * @param opts.hienTen   ghi tên người trên đầu phiếu (modal của bảng lương)
 */
export function phieuLuongHtml(p, { congNhan = false, hienTen = false, xemThay = false } = {}) {
    const khoan = p.loai === 'khoan';
    const congChu = p.ngay_san_xuat ? `${formatNumber(p.ngay_cong, 2)}/${formatNumber(p.ngay_san_xuat, 2)}` : formatNumber(p.ngay_cong, 2);
    const tong = [
        `<div class="ns-pl-tong-chinh"><span class="ns-pl-nhan">Thực nhận</span><b>${esc(dong(p.thuc_nhan))}</b></div>`,
        `<div><span class="ns-pl-nhan">Ngày công${p.ngay_san_xuat ? ' / ngày SX' : ''}</span><b>${esc(congChu)}</b></div>`,
        !khoan && p.lam_them ? `<div><span class="ns-pl-nhan">Làm thêm</span><b>${formatNumber(p.lam_them, 2)} công</b></div>` : '',
        !khoan && p.luong_co_ban ? `<div><span class="ns-pl-nhan">Lương cơ bản</span><b>${esc(dong(p.luong_co_ban))}</b></div>` : '',
    ].join('');

    const thuNhap = [
        ...(p.cong || []).map((x) => hang(esc(x.ten), esc(dong(x.tien)))),
        hang('Tổng thu nhập', esc(dong(p.tong_tien)), { lop: 'ns-pl-row-tong' }),
    ].join('');
    // Phòng nhân sự: phiếu NHÁP chưa trừ bảo hiểm mà hồ sơ có mức trừ → nhắc trước khi duyệt (công nhân không thấy)
    const bh = p.bao_hiem !== undefined ? p.bao_hiem : tuTru(p, /bảo hiểm/i);
    // sx D248 (p.bh_o_phieu_nhat): bảo hiểm của người này trừ ở phiếu công nhật — phiếu công nhật cùng tháng đã trừ thì
    // không nhắc; chưa có phiếu công nhật / phiếu đó cũng chưa trừ thì nhắc đúng chỗ cần kiểm.
    const canNhacBh = !congNhan && p.docstatus === 0 && !bh && p.bhxh_ho_so > 0;
    const nhacBh = !canNhacBh ? '' : !p.bh_o_phieu_nhat
        ? `<div class="ns-risk-bar ns-warn-bar ns-pl-bao"><span>Hồ sơ ghi trừ bảo hiểm <b>${esc(dong(p.bhxh_ho_so))}</b>/tháng nhưng phiếu này chưa trừ (ô Bảo hiểm = 0) — kiểm lại trước khi duyệt.</span></div>`
        : p.bh_phieu_nhat > 0 ? ''
            : `<div class="ns-risk-bar ns-warn-bar ns-pl-bao"><span>Hồ sơ ghi trừ bảo hiểm <b>${esc(dong(p.bhxh_ho_so))}</b>/tháng. Bảo hiểm của người này trừ ở phiếu lương <b>công nhật</b>, nhưng tháng này ${p.bh_phieu_nhat === 0 ? 'phiếu công nhật cũng chưa trừ' : 'chưa có phiếu công nhật'} — kiểm lại trước khi duyệt.</span></div>`;
    const thucNhan = [
        hang('Thực nhận', esc(dong(p.thuc_nhan)), { lop: 'ns-pl-row-tong ns-pl-row-thuc', phu: 'Tổng thu nhập − tổng khấu trừ' }),
        !khoan && p.chuyen_khoan ? hang('Trong đó chuyển khoản', esc(dong(p.chuyen_khoan)), { lop: 'ns-pl-row-phu' }) : '',
    ].join('');

    // D225: dòng "Làm theo giờ" — số lượng là số GIỜ
    const sanPham = (p.san_pham || []).map((x) => hang(
        `${esc(x.ten)}${x.cach_lam ? ` <span class="ns-pl-phu">· ${esc(x.cach_lam)}</span>` : ''}`,
        esc(dong(x.thanh_tien)),
        { phu: `${x.theo_gio ? `${formatNumber(x.so_luong, 2)} giờ` : formatNumber(x.so_luong)} × ${
            x.don_gia ? `${formatNumber(x.don_gia)} đ` : '<span class="ns-pl-canh">⚠ chưa có giá</span>'}` },
    )).join('');

    const ngay = p.ngay || [];
    const lich = lichHtml(p);
    const tungNgay = !ngay.length ? '' : khoan
        ? `<div class="ns-pl-muc">Từng ngày (đồng)</div>
           <table class="ns-pl-ngay"><thead><tr><th>Sản phẩm</th><th>SL</th><th>Đơn giá</th><th>Thành tiền</th></tr></thead>
           ${ngay.map((x) => veNgayKhoan(x, !!lich)).join('')}</table>`
        : `<div class="ns-pl-muc">Chấm công từng ngày</div>${bangChamCong(ngay, p.uoc_tinh)}`;

    return `<section class="ns-pl" data-pl="${esc(p.name)}">
        <div class="ns-pl-dau">
            <div><div class="ns-pl-loai">${esc(p.loai_ten || (khoan ? 'Lương công khoán' : 'Lương công nhật'))} · T${esc(p.thang)}/${esc(p.nam)}</div>
                ${hienTen ? `<div class="ns-pl-phu">${esc(p.ten || '')} · ${esc(p.employee || '')}</div>` : ''}</div>
            <div class="ns-pl-nhan-tt">${nhanTrangThai(p, { congNhan })}${!khoan && p.trang_thai ? ` <span class="ns-badge ns-badge-muted">${esc(p.trang_thai)}</span>` : ''}</div>
        </div>
        ${congNhan && p.docstatus === 0 ? `<div class="ns-risk-bar ns-warn-bar ns-pl-bao"><span>Phiếu chưa duyệt — số đang <b>tạm tính</b>, còn có thể thay đổi.${
    p.tien_cho_cap_nhat ? ` Tiền công nhật được tính lại khi phòng lương cập nhật phiếu — có thể chưa gồm những ngày công mới chấm.${
        p.uoc_tinh ? ' Lịch bên dưới đã ước tính tiền theo bảng chấm công mới nhất.' : ''}` : ''}${
    xemThay && p.cong_nhan_thay === false ? ' Công nhân <b>chưa thấy</b> phiếu này — chỉ hiện với công nhân sau khi duyệt.' : ''}</span></div>` : ''}
        ${p.chua_gia ? `<div class="ns-risk-bar ns-warn-bar ns-pl-bao"><span>⚠ ${p.chua_gia} dòng sản phẩm chưa có đơn giá (đang tính 0 đồng)${congNhan ? ' — phòng lương đang cập nhật.' : ' — chưa duyệt được.'}</span></div>` : ''}
        <div class="ns-pl-tong">${tong}</div>
        <div class="ns-pl-muc">Thu nhập</div><div class="ns-pl-list">${thuNhap}</div>
        <div class="ns-pl-muc">Khấu trừ</div>${nhacBh}<div class="ns-pl-list ns-pl-list-tru">${khauTruHtml(p)}</div>
        <div class="ns-pl-list ns-pl-list-thuc">${thucNhan}</div>
        ${lich}
        ${sanPham ? `<div class="ns-pl-muc">Sản phẩm trong tháng</div><div class="ns-pl-list">${sanPham}</div>` : ''}
        ${tungNgay}
        ${p.ghi_chu ? `<div class="ns-pl-muc">Ghi chú</div><div class="ns-pl-ghichu">${esc(p.ghi_chu)}</div>` : ''}
    </section>`;
}
