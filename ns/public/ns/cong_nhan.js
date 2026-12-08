// Trang /phieuluong — công nhân tự xem phiếu lương của CHÍNH MÌNH (ns.api.cong_nhan).
//
// Quyền kiểm ở server mọi lần gọi: nhân viên suy từ phiên đăng nhập, trình duyệt không gửi mã nhân viên (trừ HR
// xem thay qua ?nv=, server kiểm quyền HR). Phiếu vẽ bằng đúng component của màn nhân sự (components/phieu_luong.js)
// → công nhân và phòng nhân sự nhìn cùng một con số.
//
// Chọn tháng: ‹ › hoặc danh sách; tháng đang xem ghi lên địa chỉ (#2026-10) để tải lại / gửi link vẫn đúng tháng.
//
// Nút "Nạp dữ liệu" (08/12/2026; cùng ngày chuyển lên CẠNH TÊN công nhân): trang giữ phiếu đã tải trong bộ nhớ (st.cache) nên phòng lương vừa sửa / vừa duyệt
// thì công nhân không thấy nếu không tải lại cả trang — mà trên điện thoại (nhất là mở từ màn hình chính) không ai
// biết kéo để tải lại. Nút hỏi lại máy chủ CẢ danh sách tháng (có thể vừa có tháng mới, "Tạm tính" vừa thành đã duyệt)
// lẫn phiếu của tháng đang xem, GIỮ nguyên tháng đang xem; lỗi mạng thì báo và để nguyên số đang hiện.
//
// Thẻ đăng nhập in QR /phieuluong?the=<mã NV chủ thẻ>. Máy hay đang đăng nhập sẵn tài khoản khác (phòng nhân sự quét
// thử thẻ trên máy mình) → server vẽ màn báo + nút [data-cn-dang-xuat]; đăng xuất xong về /login và quay lại ĐÚNG thẻ.
import { call } from './lib/api.js';
import { escapeHtml as esc, formatNumber } from './lib/format.js';
import { phieuLuongHtml } from './components/phieu_luong.js';

const BUILD = 'ns-cn10'; // PHẢI khớp SHELL_BUILD trong www/phieuluong.py
const CTX = window.NS_CONTEXT || {};
window.NS_CN = { build: BUILD };
console.log(`[NS] cong_nhan build=${BUILD}`);

const view = document.getElementById('cn-view');
const st = { thang: [], i: 0, cache: new Map(), info: null, dot: 0, dangNap: false, napLuc: '' };
const NUT_NAP = '🔄 Nạp dữ liệu';
const khoa = (x) => `${x.nam}-${String(x.thang).padStart(2, '0')}`;
const thamSo = (a = {}) => (CTX.xemThay ? { ...a, employee: CTX.employee } : a);

function toast(msg) {
    const m = document.getElementById('ns-toast-mount');
    if (!m) return;
    const t = document.createElement('div');
    t.className = 'ns-toast ns-error';
    t.textContent = msg;
    m.appendChild(t);
    setTimeout(() => t.remove(), 4000);
}

// ── menu tài khoản: đổi mật khẩu / đăng xuất ──
function moMenu() {
    let m = document.getElementById('ns-acct-menu');
    if (m) { m.remove(); return; }
    m = document.createElement('div');
    m.id = 'ns-acct-menu';
    m.className = 'ns-acct-menu';
    m.innerHTML = `<div class="ns-acct-name">${esc(CTX.full_name || CTX.user)}</div>
        <div class="ns-acct-sub">${esc(CTX.user)}</div>
        <a class="ns-acct-link" href="/update-password">🔑 Đổi mật khẩu</a>
        ${CTX.laHr ? '<a class="ns-acct-link" href="/ns">Về trang Nhân sự</a>' : ''}
        <button class="ns-acct-logout" id="cn-logout">Đăng xuất</button>`;
    document.body.appendChild(m);
    m.querySelector('#cn-logout').onclick = dangXuat;
    setTimeout(() => document.addEventListener('click', (e) => {
        if (!m.contains(e.target) && e.target.id !== 'cn-menu-btn') m.remove();
    }, { once: true }), 0);
}
async function dangXuat() {
    try {
        const res = await fetch('/api/method/logout', {
            method: 'POST', credentials: 'same-origin',
            headers: { 'X-Frappe-CSRF-Token': CTX.csrfToken || '', Accept: 'application/json' },
        });
        if (!res.ok && res.status !== 401) throw new Error(`HTTP ${res.status}`);
    } catch (e) {
        toast('Chưa đăng xuất được — kiểm tra mạng rồi thử lại.');
        return;
    }
    // Quay lại đúng thẻ vừa quét (?the=) sau khi đăng nhập; ?nv= (xem thay của HR) thì không mang theo.
    const the = new URLSearchParams(location.search).get('the');
    const ve = `/phieuluong${the ? `?the=${encodeURIComponent(the)}` : ''}`;
    window.location.href = `/login?redirect-to=${encodeURIComponent(ve)}`;
}
const nutMenu = document.getElementById('cn-menu-btn');
if (nutMenu) nutMenu.onclick = moMenu;
document.querySelectorAll('[data-cn-dang-xuat]').forEach((b) => { b.onclick = dangXuat; });

// ── khung trang ──
/** Thanh báo khi phòng nhân sự đang xem thay: quét thẻ (kèm nút đăng xuất để thử đăng nhập bằng thẻ) hoặc nút 👁. */
function thanhXemThay() {
    if (!CTX.xemThay) return '';
    if (CTX.tuThe) {
        return `<div class="ns-risk-bar ns-info-bar ns-cn-the"><span>Thẻ của <b>${esc(CTX.employeeName)}</b>. Máy đang đăng nhập bằng
            tài khoản phòng nhân sự (<b>${esc(CTX.full_name || CTX.user)}</b>) nên đang <b>xem như công nhân</b> — có cả phiếu
            <b>tạm tính</b> (chưa duyệt).</span>
            <button class="ns-btn ns-btn-sm" data-cn-dang-xuat>Đăng xuất để thử đăng nhập bằng thẻ</button></div>`;
    }
    return `<div class="ns-risk-bar ns-info-bar"><span>Phòng nhân sự đang <b>xem như công nhân</b>: ${esc(CTX.employeeName)} · ${esc(CTX.employee)}
        — có cả phiếu <b>tạm tính</b> (chưa duyệt).</span></div>`;
}

/** Công nhân khoán: phiếu khoán xem được từ tháng nào (trước đó là chạy thử — server không trả). */
function khoanTu(info) {
    return info && info.khoan_tu && info.la_khoan ? ` Phiếu lương khoán xem từ tháng ${esc(info.khoan_tu)}.` : '';
}

function veKhung() {
    const x = st.thang[st.i];
    view.innerHTML = `
        ${thanhXemThay()}
        <div class="ns-cn-chao">
            <div class="ns-cn-chao-1"><div class="ns-cn-ten">${esc(CTX.employeeName || '')}</div>${nutNap()}</div>
            <div class="ns-cn-chao-2"><div class="ns-cn-phu">${esc(CTX.employee || '')}${CTX.department ? ` · ${esc(CTX.department)}` : ''}</div>${lucNap()}</div>
        </div>
        <div class="ns-cn-thang">
            <button class="ns-icon-btn ns-cn-lui" id="cn-lui" aria-label="Tháng trước" ${st.i >= st.thang.length - 1 ? 'disabled' : ''}>‹</button>
            <select class="ns-input ns-cn-chon" id="cn-chon" aria-label="Chọn tháng">${st.thang.map((t, i) => `<option value="${i}" ${i === st.i ? 'selected' : ''}>${t.tam_tinh ? `Tạm tính T${t.thang}/${t.nam}` : `Tháng ${t.thang}/${t.nam}`}</option>`).join('')}</select>
            <button class="ns-icon-btn ns-cn-toi" id="cn-toi" aria-label="Tháng sau" ${st.i <= 0 ? 'disabled' : ''}>›</button>
        </div>
        <div id="cn-phieu" class="ns-card ns-cn-phieu" aria-live="polite"><div class="ns-skeleton" style="height:220px"></div></div>
        <div class="ns-cn-chan">Thắc mắc về lương: liên hệ phòng nhân sự. ${st.info && st.info.xem_nhap
        ? 'Phiếu chưa duyệt ghi “Tạm tính” — số còn có thể thay đổi.' : 'Phiếu chỉ hiện sau khi phòng lương duyệt.'}${khoanTu(st.info)}</div>`;
    view.querySelectorAll('[data-cn-dang-xuat]').forEach((b) => { b.onclick = dangXuat; });
    view.querySelector('#cn-lui').onclick = () => chon(st.i + 1);
    view.querySelector('#cn-toi').onclick = () => chon(st.i - 1);
    view.querySelector('#cn-chon').onchange = (e) => chon(Number(e.target.value));
    ganNap();
    return taiPhieu(x);
}

/** Nút "Nạp dữ liệu" — ở khung chính nằm CẠNH TÊN công nhân (yêu cầu 08/12/2026: thấy ngay, không lẫn với ô chọn tháng). */
function nutNap() {
    return `<button class="ns-btn ns-cn-nap-nut" id="cn-nap" ${st.dangNap ? 'disabled' : ''}>${st.dangNap ? 'Đang nạp…' : NUT_NAP}</button>`;
}

/** Giờ nạp gần nhất (để biết đã nạp xong dù số không đổi) — ở khung chính nằm cuối dòng mã NV, ngay dưới nút. */
function lucNap() {
    return `<span class="ns-cn-nap-luc" id="cn-nap-luc" aria-live="polite">${esc(st.napLuc)}</span>`;
}

/** Hàng nút + giờ nạp đứng riêng — cho màn không có tên công nhân (chưa có phiếu nào, lỗi lúc mở trang). */
function hangNap() {
    return `<div class="ns-cn-nap">${lucNap()}${nutNap()}</div>`;
}

function ganNap() {
    const nut = view.querySelector('#cn-nap');
    if (nut) nut.onclick = napLai;
}

/** Đặt lại nút + dòng giờ nạp theo trạng thái hiện tại (khung có thể vừa được vẽ lại). */
function veNap() {
    const nut = view.querySelector('#cn-nap');
    if (nut) { nut.disabled = st.dangNap; nut.textContent = st.dangNap ? 'Đang nạp…' : NUT_NAP; }
    const o = view.querySelector('#cn-nap-luc');
    if (o) o.textContent = st.napLuc;
}

/**
 * Hỏi lại máy chủ danh sách tháng + phiếu tháng đang xem. Nút tắt ("Đang nạp…") tới khi phiếu vẽ xong.
 * Danh sách tháng lỗi → báo, GIỮ nguyên những gì đang hiện. Phiếu lỗi → ô phiếu ghi lỗi, không ghi giờ nạp.
 */
async function napLai() {
    if (st.dangNap) return;
    st.dangNap = true;
    veNap();
    let d;
    try {
        d = await call('ns.api.cong_nhan.cac_thang', thamSo());
    } catch (e) {
        st.dangNap = false;
        veNap();
        toast(`Chưa nạp được dữ liệu mới: ${e.message}`);
        return;
    }
    st.dot += 1;                 // lượt tải phiếu đang dở của dữ liệu cũ: bỏ kết quả
    st.cache.clear();
    st.napLuc = '';
    const dang = st.thang[st.i] ? khoa(st.thang[st.i]) : location.hash.replace('#', '');
    let ok;
    try {
        ok = await hien(d, dang);
    } finally {
        st.dangNap = false;
    }
    // tháng đang xem không còn trên máy chủ → đã về tháng mới nhất: địa chỉ đổi theo, tải lại trang không lạc
    if (st.thang[st.i] && khoa(st.thang[st.i]) !== dang) history.replaceState(null, '', `${location.pathname}${location.search}#${khoa(st.thang[st.i])}`);
    if (ok !== false) {          // false = phiếu tháng đang xem tải lỗi (ô phiếu đã ghi lỗi): chưa nạp trọn
        const g = new Date();
        st.napLuc = `Đã nạp ${String(g.getHours()).padStart(2, '0')}:${String(g.getMinutes()).padStart(2, '0')}`;
    }
    veNap();
}

function chon(i) {
    if (i < 0 || i >= st.thang.length || i === st.i) return;
    st.i = i;
    history.replaceState(null, '', `${location.pathname}${location.search}#${khoa(st.thang[i])}`);
    veKhung();
}

/**
 * Một tháng HAI phiếu (công nhật được thêm vào bảng ghi hộp công khoán — sx D248): ghi tổng thực nhận của cả hai lên
 * đầu, công nhân khỏi tự cộng. Một phiếu thì không thêm gì.
 */
function tongCacPhieu(ds) {
    if (ds.length < 2) return '';
    const loai = ds.map((p) => (p.loai === 'khoan' ? 'công khoán' : 'công nhật')).join(' + ');
    const tong = ds.reduce((t, p) => t + (Number(p.thuc_nhan) || 0), 0);
    const tam = ds.some((p) => p.docstatus === 0);
    return `<div class="ns-risk-bar ns-info-bar ns-cn-tong"><span>Tháng này có <b>${ds.length} phiếu lương</b> (${esc(loai)}).
        Tổng thực nhận${tam ? ' (tạm tính)' : ''}: <b>${esc(formatNumber(tong))} đ</b></span></div>`;
}

/** Tải + vẽ phiếu của tháng `x`. Trả false nếu tải lỗi (ô phiếu ghi lỗi), true nếu đã vẽ, undefined nếu bị bỏ. */
async function taiPhieu(x) {
    const k = khoa(x);
    const dot = st.dot;
    const o = view.querySelector('#cn-phieu');
    let d = st.cache.get(k);
    if (!d) {
        try {
            d = await call('ns.api.cong_nhan.phieu', thamSo({ thang: x.thang, nam: x.nam }));
        } catch (e) {
            if (dot !== st.dot) return undefined;
            if (khoa(st.thang[st.i]) === k) o.innerHTML = `<div class="ns-risk-bar">${esc(e.message)}</div>`;
            return false;
        }
        if (dot !== st.dot) return undefined; // vừa bấm Nạp dữ liệu: kết quả này là của lượt hỏi cũ
        st.cache.set(k, d);
    }
    if (khoa(st.thang[st.i]) !== k) return undefined; // đã chuyển tháng khác trong lúc chờ
    o.innerHTML = d.phieu.length
        ? tongCacPhieu(d.phieu) + d.phieu.map((p) => phieuLuongHtml(p, { congNhan: true, xemThay: !!CTX.xemThay })).join('')
        : '<div class="ns-empty"><div class="ns-empty-icon">🧾</div><div class="ns-empty-title">Tháng này chưa có phiếu</div></div>';
    return true;
}

/** Vẽ trang theo danh sách tháng `d` của máy chủ; `uuTien` = tháng muốn đứng lại ("2026-11"), không còn thì tháng mới nhất. */
function hien(d, uuTien) {
    st.info = d;
    st.thang = d.thang || [];
    if (!st.thang.length) {
        view.innerHTML = `${thanhXemThay()}<div class="ns-empty" style="padding-top:2.5rem"><div class="ns-empty-icon">🧾</div>
            <div class="ns-empty-title">Chưa có phiếu lương nào${CTX.xemThay ? ' (kể cả tạm tính)' : ''}</div>
            <div>${d.xem_nhap ? 'Phiếu lương hiện ở đây khi phòng lương lập phiếu tháng.' : 'Phiếu lương hiện ở đây sau khi phòng lương duyệt.'}${khoanTu(d)}</div></div>
            ${hangNap()}`;
        view.querySelectorAll('[data-cn-dang-xuat]').forEach((b) => { b.onclick = dangXuat; });
        ganNap();
        return true;
    }
    const i = st.thang.findIndex((x) => khoa(x) === uuTien);
    st.i = i >= 0 ? i : 0;
    return veKhung();
}

async function batDau() {
    if (!view || !CTX.coNhanVien) return;
    let d;
    try {
        d = await call('ns.api.cong_nhan.cac_thang', thamSo());
    } catch (e) {
        view.innerHTML = `${thanhXemThay()}<div class="ns-risk-bar">${esc(e.message)}</div>${hangNap()}`;
        view.querySelectorAll('[data-cn-dang-xuat]').forEach((b) => { b.onclick = dangXuat; });
        ganNap();                // mất mạng lúc mở trang: bấm Nạp dữ liệu để thử lại, khỏi tải lại cả trang
        return;
    }
    hien(d, location.hash.replace('#', ''));
}

batDau();
