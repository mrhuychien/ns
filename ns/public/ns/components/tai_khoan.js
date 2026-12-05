// Tài khoản XEM LƯƠNG của công nhân — các bước dùng chung cho màn #/tai-khoan và ô tài khoản ở hồ sơ.
// Quyền thật ở server (ns.api.tai_khoan: tạo / cấp lại / khoá / gỡ / link chỉ HR Manager). Mật khẩu chỉ hiện MỘT lần.
// LINK ĐĂNG NHẬP MỘT CHẠM (ns.api.dang_nhap): tài khoản riêng của app có link /vaoluong?k=… — hiện QR ngay trên màn
// lúc tạo (công nhân quét bằng điện thoại của mình là vào), nút Sao chép / Gửi qua Zalo, QR trên thẻ in.
import { ns } from '../lib/api.js';
import { escapeHtml as esc, formatDateTime } from '../lib/format.js';
import { showToast, withLoading } from './toast.js';
import { showModal, closeModal, confirmModal, setModalCloseHandler } from './modal.js';
import { moTrangInTheDangNhap, veQR } from '../lib/inthe.js';

const CTX = window.NS_CONTEXT || {};
export const coQuyenSua = () => !!CTX.isManager;

/** Nhãn trạng thái tài khoản (cột / ô trong hồ sơ). */
export function tkHtml(tk) {
    if (!tk) return '<span class="ns-badge ns-badge-muted">Chưa có tài khoản</span>';
    if (!tk.co_that) return `<span class="ns-badge ns-badge-danger">Tài khoản ${esc(tk.user)} không còn</span>`;
    return `<span class="ns-badge ${tk.bat ? 'ns-badge-success' : 'ns-badge-danger'}">${tk.bat ? 'Đang dùng' : 'Đã khoá'}</span>
        <b>${esc(tk.sdt || tk.user)}</b>${tk.rieng ? '' : ' <span class="ns-badge ns-badge-primary" title="Tài khoản có thêm chức năng khác (app sx / Desk) — mật khẩu quản ở nơi cấp">dùng chung</span>'}
        <div class="ns-sub">${tk.lan_cuoi ? `đăng nhập lần cuối ${esc(formatDateTime(tk.lan_cuoi))}` : 'chưa đăng nhập lần nào'}</div>`;
}

/** Nhãn của một tài khoản sẵn có (kết quả tìm, gợi ý): Desk / dùng chung / riêng / đã khoá. */
function nhanTk(tk) {
    return `${tk.desk ? ' <span class="ns-badge ns-badge-primary">Desk</span>' : ''}${tk.rieng ? ' <span class="ns-badge ns-badge-muted">tài khoản công nhân</span>' : ''}${tk.bat ? '' : ' <span class="ns-badge ns-badge-danger">đang khoá</span>'}`;
}

/** Gợi ý dưới ô tài khoản: hồ sơ ghi sẵn một tài khoản phần mềm (server: tk_ho_so) mà quyền xem lương chưa gắn / đang
 * gắn tài khoản KHÁC — người đó đăng nhập như mọi ngày sẽ không xem được lương. */
export function tkHoSoHtml(nv) {
    const hs = nv.tk_ho_so;
    if (!hs) return '';
    const ai = `<b>${esc(hs.ten)}</b> (${esc(hs.dang_nhap)})`;
    const e = esc(nv.employee);
    if (!nv.tai_khoan) {
        return `<div class="ns-tk-goiy"><span>💡 Đã có tài khoản phần mềm: ${ai}</span>
            ${coQuyenSua() ? `<button class="ns-btn ns-btn-sm" data-tk-gan="${e}">Gắn tài khoản này</button>` : ''}</div>`;
    }
    return `<div class="ns-tk-goiy ns-tk-lech"><span>⚠ Người này đang dùng tài khoản phần mềm ${ai}, nhưng xem lương lại gắn tài khoản khác — đăng nhập bằng <b>${esc(hs.dang_nhap)}</b> sẽ <b>không xem được lương</b>.</span>
        ${coQuyenSua() ? `<button class="ns-btn ns-btn-sm ns-btn-primary" data-tk-gan="${e}">Chuyển sang tài khoản này</button>` : ''}</div>`;
}

/** Nút thao tác cho một nhân viên (data-tk-* để màn gọi bắt sự kiện). */
export function tkNutHtml(nv) {
    if (!coQuyenSua()) return '';
    const tk = nv.tai_khoan;
    const e = esc(nv.employee);
    if (!tk) return `<button class="ns-btn ns-btn-sm ns-btn-primary" data-tk-tao="${e}">＋ Tạo tài khoản</button>`;
    const nut = [];
    if (tk.rieng && tk.co_that) {
        nut.push(`<button class="ns-btn ns-btn-sm ns-btn-primary" data-tk-link="${e}" title="QR + link bấm là vào — gửi qua Zalo">🔗 Link đăng nhập</button>`);
        nut.push(`<button class="ns-btn ns-btn-sm" data-tk-caplai="${e}">Cấp lại mật khẩu</button>`);
        nut.push(tk.bat ? `<button class="ns-btn ns-btn-sm" data-tk-khoa="${e}">Khoá</button>`
            : `<button class="ns-btn ns-btn-sm" data-tk-mo="${e}">Mở khoá</button>`);
    }
    nut.push(`<button class="ns-btn ns-btn-sm ns-btn-ghost" data-tk-doi="${e}" title="Người này đã có tài khoản phần mềm khác (Desk, app sx…) — chuyển quyền xem lương sang tài khoản đó">⇄ Đổi tài khoản</button>`);
    nut.push(`<button class="ns-btn ns-btn-sm ns-btn-ghost" data-tk-go="${e}" title="Gỡ tài khoản khỏi hồ sơ này">Gỡ</button>`);
    return nut.join('');
}

/** Gắn sự kiện cho mọi nút data-tk-* trong root. timNv(employee) → dòng nhân viên; xong(): tải lại. */
export function ganNutTaiKhoan(root, timNv, xong) {
    root.querySelectorAll('[data-tk-tao]').forEach((b) => { b.onclick = () => taoTaiKhoan(timNv(b.dataset.tkTao), xong); });
    root.querySelectorAll('[data-tk-link]').forEach((b) => { b.onclick = () => moLink(timNv(b.dataset.tkLink), xong); });
    root.querySelectorAll('[data-tk-caplai]').forEach((b) => { b.onclick = () => capLai(timNv(b.dataset.tkCaplai), xong); });
    root.querySelectorAll('[data-tk-khoa]').forEach((b) => { b.onclick = () => khoaMo(timNv(b.dataset.tkKhoa), true, xong); });
    root.querySelectorAll('[data-tk-mo]').forEach((b) => { b.onclick = () => khoaMo(timNv(b.dataset.tkMo), false, xong); });
    root.querySelectorAll('[data-tk-go]').forEach((b) => { b.onclick = () => goTk(timNv(b.dataset.tkGo), xong); });
    root.querySelectorAll('[data-tk-doi]').forEach((b) => { b.onclick = () => doiTaiKhoan(timNv(b.dataset.tkDoi), xong); });
    root.querySelectorAll('[data-tk-gan]').forEach((b) => {
        b.onclick = () => { const nv = timNv(b.dataset.tkGan); if (nv && nv.tk_ho_so) capTheo(nv, { tai_khoan: nv.tk_ho_so.user }, xong); };
    });
}

// ─────────────────────────────────────────────────────── link đăng nhập ──

/** Chép chữ vào bộ nhớ tạm: Clipboard API (cần https) → cách cũ execCommand. Trả true nếu chép được. */
export async function saoChep(text) {
    try {
        if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
    } catch (e) { /* bị chặn quyền → thử cách cũ */ }
    const o = document.createElement('textarea');
    o.value = text;
    o.setAttribute('readonly', '');
    o.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
    document.body.appendChild(o);
    o.select();
    o.setSelectionRange(0, text.length);
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    o.remove();
    return ok;
}

/** Ô link của một người: QR (quét là vào) + link + nút Sao chép / Gửi qua Zalo. i = vị trí trong ds của ganNutLink. */
function oLinkHtml(x, i) {
    return `<div class="ns-tk-link">
        <div class="ns-tk-qr" title="Quét bằng camera điện thoại">${veQR(x.link, 5)}</div>
        <div class="ns-tk-link-chu">
            <div class="ns-tk-link-tieu">📱 Quét mã là vào — không cần gõ</div>
            <div class="ns-sub">${esc(x.ten)} mở camera điện thoại quét mã này, hoặc bấm link gửi qua Zalo → vào thẳng phiếu lương của mình.</div>
            <input class="ns-input ns-tk-link-o" data-tk-o="${i}" readonly value="${esc(x.link)}" aria-label="Link đăng nhập của ${esc(x.ten)}">
            <div class="ns-actions"><button class="ns-btn ns-btn-sm ns-btn-primary" data-tk-chep="${i}">📋 Sao chép link</button>
                <button class="ns-btn ns-btn-sm" data-tk-chia="${i}" hidden>↗ Gửi qua Zalo…</button></div>
        </div></div>
        <div class="ns-text-sm ns-text-muted">Link là <b>chìa khoá riêng</b> của người này — ai có link đều xem được phiếu lương của họ. Gửi nhầm người → 🔗 Link đăng nhập → 🔄 Đổi link.</div>`;
}

/** Gắn nút Sao chép / Gửi qua Zalo (navigator.share — điện thoại) cho các ô link trong root. */
function ganNutLink(root, ds) {
    if (!root) return;
    root.querySelectorAll('[data-tk-o]').forEach((o) => { o.onfocus = () => o.select(); });
    root.querySelectorAll('[data-tk-chep]').forEach((b) => {
        const x = ds[+b.dataset.tkChep];
        b.onclick = async () => {
            if (await saoChep(x.link)) {
                showToast(`Đã chép link của ${x.ten} — dán vào Zalo gửi cho người đó.`, 'success', 4500);
                b.textContent = '✓ Đã chép';
                setTimeout(() => { b.textContent = '📋 Sao chép link'; }, 2500);
            } else {
                const o = root.querySelector(`[data-tk-o="${b.dataset.tkChep}"]`);
                if (o) { o.focus(); o.select(); }
                showToast('Trình duyệt không cho chép tự động — giữ ngón tay vào ô link để chép.', 'warning', 6000);
            }
        };
    });
    root.querySelectorAll('[data-tk-chia]').forEach((b) => {
        if (!navigator.share) return;
        const x = ds[+b.dataset.tkChia];
        b.hidden = false;
        b.onclick = async () => {
            try {
                await navigator.share({ title: 'Phiếu lương', url: x.link,
                    text: `${x.ten}: bấm link để xem phiếu lương (không cần mật khẩu). Link là chìa khoá riêng — đừng chuyển cho người khác.` });
            } catch (e) {
                if (!e || e.name !== 'AbortError') showToast('Không mở được bảng chia sẻ — dùng Sao chép link.', 'warning');
            }
        };
    });
}

/** Màn link của một công nhân: QR + link + Sao chép / Gửi qua Zalo + In thẻ + Đổi link. */
export async function moLink(nv, xong) {
    if (!nv) return;
    try {
        veLink(await withLoading(() => ns.taiKhoan.link(nv.employee), 'Đang lấy link…'), xong);
    } catch (e) { showToast(e.message, 'error', 6000); }
}

function veLink(r, xong) {
    const c = showModal({
        title: `Link đăng nhập — ${r.ten}`,
        body: `${r.bat ? '' : '<div class="ns-risk-bar ns-warn-bar"><span>Tài khoản đang <b>khoá</b> — link chưa vào được cho tới khi Mở khoá.</span></div>'}
            ${oLinkHtml(r, 0)}
            <div class="ns-sub ns-mt-2">${r.link_so_lan ? `Đã dùng ${r.link_so_lan} lần · lần cuối ${esc(formatDateTime(r.link_lan_cuoi))}` : 'Link này chưa được dùng lần nào.'}
                Đăng nhập tay (không quét được): <b>${esc(r.url)}</b> · số điện thoại <b>${esc(r.sdt)}</b> + mật khẩu.</div>`,
        footer: '<button class="ns-btn ns-btn-ghost" id="tk-doi-link">🔄 Đổi link</button><button class="ns-btn" id="tk-in">🖨️ In thẻ</button><button class="ns-btn" data-ns-close>Đóng</button>',
    });
    if (!c) return;
    ganNutLink(c, [r]);
    c.querySelector('#tk-in').onclick = () => {
        if (!moTrangInTheDangNhap([r])) showToast('Trình duyệt chặn cửa sổ in — cho phép pop-up rồi bấm lại.', 'warning', 6000);
    };
    c.querySelector('#tk-doi-link').onclick = async () => {
        const dongY = await confirmModal('Đổi link đăng nhập', `Tạo link mới cho ${r.ten}? Link và QR cũ (tin Zalo đã gửi, thẻ đã in) hết dùng ngay, mọi máy đang xem bằng tài khoản này bị đăng xuất — gửi link mới cho đúng người. Mật khẩu giữ nguyên.`, { okLabel: 'Đổi link', danger: true });
        if (!dongY) { veLink(r, xong); return; }
        try {
            const m = await withLoading(() => ns.taiKhoan.doiLink(r.employee), 'Đang đổi link…');
            showToast('Đã đổi link — link cũ hết dùng.', 'success');
            veLink(m, xong);
            if (xong) xong();
        } catch (e) { showToast(e.message, 'error', 6000); }
    };
}

/** Kết quả cấp / cấp lại: mật khẩu hiện MỘT lần, QR + link đăng nhập (một người: QR to trên màn — công nhân quét
 * luôn), nút in thẻ. ds = [{ten, employee, sdt, mat_khau, url, link, lien_ket, dung_chung}] */
export function ketQua(ds, { tieuDe = 'Đã cấp tài khoản', loi = [] } = {}) {
    const coMk = ds.some((x) => x.mat_khau);
    const motLink = ds.length === 1 && ds[0].link;
    const coLink = ds.some((x) => x.link);
    const c = showModal({
        title: tieuDe, wide: ds.length > 1,
        body: `${coMk ? '<div class="ns-risk-bar ns-warn-bar"><span>Mật khẩu chỉ hiện <b>MỘT LẦN</b> (hệ thống lưu dạng băm). In thẻ ngay, hoặc chép lại trước khi đóng.</span></div>' : ''}
            ${ds.length ? `<div class="ns-tk-list">${ds.map((x, i) => `<div class="ns-tk-row">
                <div class="ns-tk-who"><div class="ns-tk-name">${esc(x.ten)}</div><div class="ns-tk-meta">${esc(x.employee)} · đăng nhập: <b>${esc(x.sdt || x.dang_nhap || x.user || '')}</b></div></div>
                <div>${x.mat_khau ? `<div class="ns-sub">Mật khẩu</div><div class="ns-tk-mk">${esc(x.mat_khau)}</div>`
        : `<div class="ns-sub">${x.dung_chung ? 'Gắn vào tài khoản dùng chung — không có link một chạm' : 'Gắn vào tài khoản sẵn có'} — đăng nhập bằng mật khẩu đang dùng</div>`}</div>
                ${x.link && !motLink ? `<div class="ns-actions"><button class="ns-btn ns-btn-sm" data-tk-chep="${i}">📋 Sao chép link</button></div>` : ''}</div>`).join('')}</div>` : ''}
            ${motLink ? oLinkHtml(ds[0], 0) : ''}
            ${loi.length ? `<div class="ns-section-title ns-mt-3">Chưa làm được (${loi.length})</div><div class="ns-risk-bar" style="display:block">${loi.map((x) => `<div><b>${esc(x.ten)}</b>: ${esc(x.msg)}</div>`).join('')}</div>` : ''}
            ${!ds.length ? '' : ds.every((x) => x.lien_ket && !x.link)
        ? `<div class="ns-text-sm ns-text-muted ns-mt-2" id="tk-kq-san">Người này mở <b>${esc(ds[0].url)}</b> — đăng nhập bằng <b>tài khoản + mật khẩu đang dùng</b> (máy đang đăng nhập sẵn tài khoản đó thì vào thẳng phiếu lương).</div>`
        : `<div class="ns-text-sm ns-text-muted ns-mt-2">${coLink ? 'Quét QR (trên màn / trên thẻ) hoặc bấm link là vào thẳng phiếu lương. Không quét được: mở' : 'Công nhân mở'} <b>${esc(ds[0].url)}</b>, đăng nhập bằng số điện thoại + mật khẩu.</div>`}`,
        footer: `${ds.length ? '<button class="ns-btn ns-btn-primary" id="tk-in">🖨️ In thẻ</button>' : ''}<button class="ns-btn" data-ns-close>Đóng</button>`,
    });
    ganNutLink(c, ds);
    const nutIn = c && c.querySelector('#tk-in');
    if (nutIn) {
        nutIn.onclick = () => {
            if (!moTrangInTheDangNhap(ds)) showToast('Trình duyệt chặn cửa sổ in — cho phép pop-up rồi bấm lại.', 'warning', 6000);
        };
    }
    return c;
}

/** Hộp thoại cấp tài khoản. Trả { sdt } (tạo / tìm theo số điện thoại), { tai_khoan } (gắn một tài khoản SẴN CÓ trên phần
 * mềm) hoặc null (huỷ). chiSanCo: hồ sơ đã có tài khoản xem lương → chỉ chọn tài khoản sẵn có để ĐỔI sang.
 * Người đã có tài khoản (Desk, app sx…) phải được gắn ĐÚNG tài khoản đó: tạo thêm tài khoản theo SĐT thì họ đăng nhập như
 * mọi ngày vẫn bị /phieuluong báo "chưa gắn hồ sơ". */
function hoiTao(nv, { chiSanCo = false } = {}) {
    return new Promise((resolve) => {
        const hs = nv.tk_ho_so;
        const dangGan = (nv.tai_khoan || {}).user;
        const c = showModal({
            title: chiSanCo ? 'Đổi sang tài khoản sẵn có' : 'Tạo tài khoản xem lương',
            body: `<p><b>${esc(nv.employee_name)}</b> · ${esc(nv.employee)}${chiSanCo && dangGan ? ` · đang gắn: <b>${esc(nv.tai_khoan.sdt || dangGan)}</b>` : ''}</p>
                ${hs ? `<div class="ns-risk-bar ns-info-bar ns-tk-san"><span>Người này <b>đã có tài khoản phần mềm</b>: <b>${esc(hs.ten)}</b> (${esc(hs.dang_nhap)})${nhanTk(hs)} — gắn tài khoản đó thì họ đăng nhập như mọi ngày là xem được lương.</span>
                    <button class="ns-btn ns-btn-sm ns-btn-primary" data-tk-chon="${esc(hs.user)}">Gắn tài khoản này</button></div>` : ''}
                ${chiSanCo ? '' : `<div class="ns-field ns-mt-2"><label>Số điện thoại (tên đăng nhập) *</label>
                <input class="ns-input" id="tk-sdt" inputmode="tel" autocomplete="off" value="${esc(nv.cell_number || '')}" placeholder="0912345678"></div>
                <div class="ns-text-sm ns-text-muted ns-mt-2">Hệ thống tự đặt mật khẩu, hiện một lần để in thẻ. Công nhân chỉ xem được phiếu lương của chính mình.</div>`}
                <div class="ns-field ns-mt-3"><label>${chiSanCo ? 'Tìm tài khoản sẵn có trên phần mềm' : 'Hoặc: người này ĐÃ CÓ tài khoản phần mềm (đăng nhập bằng email, Desk, app sx…) → tìm và gắn tài khoản đó'}</label>
                <input class="ns-input" id="tk-tim" autocomplete="off" placeholder="Gõ tên, email hoặc số điện thoại của tài khoản…"></div>
                <div class="ns-tk-kq" id="tk-tim-kq"></div>`,
            footer: `<button class="ns-btn ns-btn-ghost" data-ns-close>Huỷ</button>${chiSanCo ? '' : '<button class="ns-btn ns-btn-primary" id="tk-ok">Tạo tài khoản</button>'}`,
        });
        if (!c) { resolve(null); return; }
        setModalCloseHandler(() => resolve(null));       // ✕ / Huỷ / bấm nền
        const tra = (v) => { setModalCloseHandler(null); closeModal(); resolve(v); };
        const ip = c.querySelector('#tk-sdt');
        const ganChon = (root) => root.querySelectorAll('[data-tk-chon]').forEach((b) => { b.onclick = () => tra({ tai_khoan: b.dataset.tkChon }); });
        ganChon(c);
        if (ip) {
            const ok = () => tra({ sdt: ip.value.trim() });
            c.querySelector('#tk-ok').onclick = ok;
            ip.onkeydown = (e) => { if (e.key === 'Enter') ok(); };
        }
        // Tìm tài khoản sẵn có (server: tim_tk — chỉ quản lý). Lượt gõ sau thắng lượt trước về muộn.
        const tim = c.querySelector('#tk-tim');
        const kq = c.querySelector('#tk-tim-kq');
        let hen = null; let luot = 0;
        tim.oninput = () => {
            clearTimeout(hen);
            const q = tim.value.trim();
            const toi = ++luot;
            if (q.length < 2) { kq.innerHTML = ''; return; }
            hen = setTimeout(async () => {
                let ds;
                try { ds = await ns.taiKhoan.timTk(q); } catch (e) { if (toi === luot) kq.innerHTML = `<div class="ns-field-err">${esc(e.message)}</div>`; return; }
                if (toi !== luot) return;
                kq.innerHTML = ds.length ? ds.map((u) => {
                    const cuaNguoiKhac = u.gan_cho && u.gan_cho.employee !== nv.employee;
                    const chinhNo = u.user === dangGan;
                    return `<div class="ns-tk-kq-dong"><div class="ns-tk-who"><div class="ns-tk-name">${esc(u.ten)}${nhanTk(u)}</div>
                        <div class="ns-tk-meta">đăng nhập: <b>${esc(u.dang_nhap)}</b>${u.dang_nhap !== u.user ? ` · ${esc(u.user)}` : ''}${cuaNguoiKhac ? ` · <span class="ns-badge ns-badge-warning">đang gắn hồ sơ ${esc(u.gan_cho.ten)}</span>` : ''}${chinhNo ? ' · <span class="ns-badge ns-badge-success">đang gắn hồ sơ này</span>' : ''}</div></div>
                        ${cuaNguoiKhac || chinhNo ? '' : `<button class="ns-btn ns-btn-sm ns-btn-primary" data-tk-chon="${esc(u.user)}">Gắn</button>`}</div>`;
                }).join('') : '<div class="ns-sub">Không thấy tài khoản nào khớp — thử email hoặc số điện thoại của tài khoản.</div>';
                ganChon(kq);
            }, 250);
        };
        setTimeout(() => (ip || tim).focus(), 50);
    });
}

/** Hỏi trước khi gắn một tài khoản SẴN CÓ (server trả can_xac_nhan — không bao giờ tự gắn). Trả 'gan' | 'moi' | null.
 * 'moi' chỉ có khi tài khoản tìm ra từ HỒ SƠ (nguon = ho_so): quản lý vẫn muốn tạo tài khoản riêng theo số điện thoại. */
function hoiGan(r, nv) {
    return new Promise((resolve) => {
        const ai = `"${r.ten_tai_khoan}" (đăng nhập: ${r.dang_nhap})${r.dung_chung ? ' — đang dùng cho chức năng khác: app sx / Desk' : ''}${r.bat ? '' : ' — đang khoá'}`;
        const thay = r.thay ? ` Tài khoản đang gắn (${(nv.tai_khoan || {}).sdt || r.thay}) sẽ bị gỡ khỏi hồ sơ này${(nv.tai_khoan || {}).rieng ? ' và bị khoá' : ''}.` : '';
        const cau = r.nguon === 'sdt'
            ? `Số ${r.sdt} đã có tài khoản ${ai}. Gắn tài khoản đó vào hồ sơ ${r.ten}?`
            : r.nguon === 'ho_so'
                ? `Hồ sơ ${r.ten} ghi sẵn tài khoản phần mềm ${ai}. Gắn tài khoản đó để người này xem lương bằng chính tài khoản đang dùng? (Tạo thêm tài khoản theo số điện thoại thì họ phải đăng xuất rồi đăng nhập tài khoản thứ hai mới xem được.)`
                : `Gắn tài khoản ${ai} vào hồ sơ ${r.ten}?`;
        const c = showModal({
            title: r.nguon === 'sdt' ? 'Số này đã có tài khoản' : r.nguon === 'ho_so' ? 'Người này đã có tài khoản phần mềm' : 'Gắn tài khoản sẵn có',
            body: `<p id="tk-hoi-gan">${esc(cau)}${esc(thay)} Chủ tài khoản sẽ xem được phiếu lương của hồ sơ này — chỉ đồng ý khi đúng là cùng một người.</p>`,
            footer: `<button class="ns-btn ns-btn-ghost" data-ns-close>Huỷ</button>${r.nguon === 'ho_so' ? '<button class="ns-btn" data-moi>Vẫn tạo tài khoản mới theo SĐT</button>' : ''}<button class="ns-btn ns-btn-primary" data-ok>Đúng người — gắn</button>`,
        });
        if (!c) { resolve(null); return; }
        setModalCloseHandler(() => resolve(null));
        const tra = (v) => { setModalCloseHandler(null); closeModal(); resolve(v); };
        c.querySelector('[data-ok]').onclick = () => tra('gan');
        const moi = c.querySelector('[data-moi]');
        if (moi) moi.onclick = () => tra('moi');
    });
}

/** Cấp theo lựa chọn ở hộp thoại: { sdt } hoặc { tai_khoan }. Gắn tài khoản sẵn có LUÔN gọi lại với đúng tài khoản server
 * vừa nêu tên (tai_khoan = r.user) — gắn đúng cái quản lý vừa nhìn thấy. Hồ sơ đã có tài khoản → thay (đổi). */
async function capTheo(nv, chon, xong) {
    const thay = nv.tai_khoan ? { thay: 1 } : {};
    try {
        let r = chon.tai_khoan
            ? await withLoading(() => ns.taiKhoan.tao(nv.employee, null, 0, { tai_khoan: chon.tai_khoan, ...thay }), 'Đang kiểm…')
            : await withLoading(() => ns.taiKhoan.tao(nv.employee, chon.sdt), 'Đang tạo…');
        if (r.can_xac_nhan) {
            const y = await hoiGan(r, nv);
            if (!y) return;
            const user = r.user;
            r = y === 'moi'
                ? await withLoading(() => ns.taiKhoan.tao(nv.employee, chon.sdt, 0, { tao_moi: 1 }), 'Đang tạo…')
                : await withLoading(() => ns.taiKhoan.tao(nv.employee, null, 1, { tai_khoan: user, ...thay }), 'Đang gắn…');
        }
        ketQua([r], { tieuDe: r.lien_ket ? 'Đã gắn tài khoản' : 'Đã cấp tài khoản' });
        if (xong) xong();
    } catch (e) { showToast(e.message, 'error', 6000); }
}

export async function taoTaiKhoan(nv, xong) {
    if (!nv) return;
    const chon = await hoiTao(nv);
    if (chon) await capTheo(nv, chon, xong);
}

/** Hồ sơ đã có tài khoản xem lương (thường là tài khoản công nhân tạo nhầm theo SĐT) → chuyển sang tài khoản người đó
 * đang dùng trên phần mềm. */
export async function doiTaiKhoan(nv, xong) {
    if (!nv) return;
    const chon = await hoiTao(nv, { chiSanCo: true });
    if (chon) await capTheo(nv, chon, xong);
}

export async function capLai(nv, xong) {
    if (!nv) return;
    if (!await confirmModal('Cấp lại mật khẩu', `Đặt mật khẩu MỚI và link / QR đăng nhập MỚI cho ${nv.employee_name}? Mật khẩu, link và QR cũ (thẻ cũ) hết dùng được; mọi máy đang đăng nhập bị đăng xuất.`, { okLabel: 'Cấp lại' })) return;
    try {
        const r = await withLoading(() => ns.taiKhoan.capLai(nv.employee), 'Đang cấp lại…');
        ketQua([r], { tieuDe: 'Đã cấp lại mật khẩu + link' });
        if (xong) xong();
    } catch (e) { showToast(e.message, 'error', 6000); }
}

export async function khoaMo(nv, khoa, xong) {
    if (!nv) return;
    if (khoa && !await confirmModal('Khoá tài khoản', `Khoá tài khoản của ${nv.employee_name}? Người đó bị đăng xuất và không đăng nhập được nữa cho tới khi mở lại.`, { okLabel: 'Khoá', danger: true })) return;
    try {
        await withLoading(() => ns.taiKhoan.khoa(nv.employee, khoa ? 1 : 0));
        showToast(khoa ? 'Đã khoá tài khoản' : 'Đã mở khoá', 'success');
        if (xong) xong();
    } catch (e) { showToast(e.message, 'error', 6000); }
}

export async function goTk(nv, xong) {
    if (!nv) return;
    const tk = nv.tai_khoan || {};
    if (!await confirmModal('Gỡ tài khoản', `Gỡ tài khoản ${tk.sdt || tk.user || ''} khỏi hồ sơ ${nv.employee_name}? Người đó hết xem được phiếu lương ngay.${tk.rieng ? ' Tài khoản riêng này sẽ bị khoá.' : ' Tài khoản dùng chung giữ nguyên cho chức năng khác.'}`, { okLabel: 'Gỡ', danger: true })) return;
    try {
        await withLoading(() => ns.taiKhoan.go(nv.employee));
        showToast('Đã gỡ tài khoản', 'success');
        if (xong) xong();
    } catch (e) { showToast(e.message, 'error', 6000); }
}

/** Tạo hàng loạt (chỉ người CHƯA có tài khoản và SĐT chưa thuộc tài khoản nào — trùng thì để làm riêng từng người). */
export async function taoHangLoat(dsNv, xong) {
    const ds = dsNv.filter((x) => !x.tai_khoan);
    if (!ds.length) { showToast('Không có ai cần tạo', 'warning'); return; }
    if (!await confirmModal('Tạo tài khoản hàng loạt', `Tạo tài khoản cho ${ds.length} người theo số điện thoại trên hồ sơ? Người chưa có / sai số điện thoại, hoặc số đã có tài khoản, sẽ được liệt kê để làm riêng.`, { okLabel: `Tạo ${ds.length} tài khoản` })) return;
    const ok = []; const loi = [];
    await withLoading(async () => {
        for (const nv of ds) {
            try {
                const r = await ns.taiKhoan.tao(nv.employee, nv.cell_number || '');
                if (r.can_xac_nhan) {
                    loi.push({ ten: nv.employee_name, msg: r.nguon === 'ho_so'
                        ? `đã có tài khoản phần mềm "${r.ten_tai_khoan}" (${r.dang_nhap}) — bấm Gắn tài khoản này ở dòng đó`
                        : `số ${r.sdt} đã có tài khoản "${r.ten_tai_khoan}" — bấm Tạo tài khoản ở dòng này để xác nhận gắn` });
                } else ok.push(r);
            } catch (e) { loi.push({ ten: nv.employee_name, msg: e.message }); }
        }
    }, `Đang tạo ${ds.length} tài khoản…`);
    ketQua(ok, { tieuDe: `Đã cấp ${ok.length}/${ds.length} tài khoản`, loi });
    if (xong) xong();
}
