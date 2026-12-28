// /ns và /phieuluong trên iPhone cũ: Chromium thật, giả Safari đời cũ bằng cách bỏ đi những thứ Safari đó chưa có. Phần không
// cần trình duyệt ở scripts/test-maycu.py. Trang là bản thật, máy chủ là scripts/server-maycu.py.
//
//   noi      iOS 13 – 14.4 (chưa có inset, gap của flex): hộp thoại phủ kín màn, nằm trọn trong màn và chạm được; nền trang, màn
//            chờ, nút gạt phủ đúng chỗ
//   khe      … mọi màn ở 390, 320 (iPhone SE đời đầu), 1024 px (iPad ngang), cả trang in và thẻ đăng nhập: hai ô liền nhau không
//            dính nhau, không tràn ngang hơn máy mới
//   cuon     … (chưa có scroll-margin-top; iOS 13 chưa hiểu block: 'center'): bấm ô lịch, bấm chỗ còn thiếu của hồ sơ thì đích hiện
//            ra dưới đầu trang, không nằm khuất
//   capnhat  iOS dưới 16.4 (chưa có import map): cập nhật xong thì lần mở ĐẦU đã là bản mới, từ tệp vào tới lib/, components/, CSS;
//            chưa cập nhật gì thì mở lại không tải lại tệp nào; tab mở từ trước lần cập nhật vẫn chạy
//   quacu    máy không đọc được mã của trang (/ns: dưới iOS 13.4; /phieuluong: dưới 11.3): báo đúng lý do, không bảo tải lại
//
// Chạy: node scripts/test-maycu.mjs   (verify.sh gọi sẵn). MAY_CU_NHOM=noi,khe chỉ chạy các nhóm đó (dùng khi thử phá).
import { spawn } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const GOC = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const CHON = (process.env.MAY_CU_NHOM || '').split(',').filter(Boolean);
const J = (x) => JSON.stringify(x);
const ngu = (ms) => new Promise((r) => { setTimeout(r, ms); });
let hong = 0;
const kiem = (ten, dk, ct = '') => {
    if (!dk) hong += 1;
    console.log(`  ${dk ? 'ok  ' : 'HỎNG'} ${ten}${ct !== '' && !dk ? ` — ${String(ct).slice(0, 1200)}` : ''}`);
};

const PW = '/opt/node22/lib/node_modules/playwright/index.js';
if (!existsSync(PW)) {
    console.log('-- trình duyệt thật: BỎ QUA (máy này không có Chromium / Playwright) --\nMAYCU-JS-OK (bỏ qua)');
    process.exit(0);
}
const { chromium } = createRequire(import.meta.url)(PW);
const CHROME = existsSync('/opt/pw-browsers/chromium') ? { executablePath: '/opt/pw-browsers/chromium' } : {};

// ── máy chủ trên BẢN CHÉP của app: nhóm capnhat sửa mã ngay trong đó ──
const TAM = mkdtempSync(join(tmpdir(), 'ns-maycu-'));
const mayChu = [];
process.on('exit', () => { mayChu.forEach((p) => p.kill()); rmSync(TAM, { recursive: true, force: true }); });
['SIGINT', 'SIGTERM'].forEach((s) => process.on(s, () => process.exit(1)));
/** Bật máy chủ trên thư mục `app` (cổng 0: tự chọn) → { p, goc }. */
function bat(app, cong) {
    const p = spawn('python3', ['-B', join(app, 'scripts/server-maycu.py'), String(cong)], { stdio: ['ignore', 'pipe', 'pipe'] });
    mayChu.push(p);
    let log = '';
    p.stderr.on('data', (d) => { log += d; });
    return new Promise((ok, loi) => {
        p.stdout.on('data', (d) => { const m = /http:\/\/127\.0\.0\.1:\d+/.exec(log += d); if (m) ok({ p, goc: m[0] }); });
        p.on('exit', () => loi(new Error(`server thử dừng — ${log.slice(-600)}`)));
    });
}
async function moMayChu(ten) {
    const app = join(TAM, ten);
    ['ns', 'scripts'].forEach((d) => cpSync(join(GOC, d), join(app, d), { recursive: true, filter: (t) => !t.includes('__pycache__') }));
    const { p, goc } = await bat(app, 0);
    /** Như `bench restart`: mã Python nạp lại, địa chỉ giữ nguyên. */
    const khoiDongLai = async () => {
        p.kill();
        await new Promise((r) => { p.on('exit', r); });
        await bat(app, new URL(goc).port);
    };
    return { goc, app, khoiDongLai };
}

// ── Safari cũ ──
/** CSS như Safari dưới 14.5 đọc: khối @supports not dành cho máy cũ thì có hiệu lực; khai báo máy đó không hiểu thì bỏ. */
const cssCu = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/@supports (not )?\((?:margin-inline: 0|overflow-wrap: anywhere)\)/g, (_, khong) => `@supports (color: ${khong ? 'red' : 'khong-co'})`)
    .replace(/(?<=[{;]\s*)(?:inset(?:-inline|-block)?\s*:[^;}]*|aspect-ratio\s*:[^;}]*|overflow-wrap:\s*anywhere|scroll-margin-top\s*:[^;}]*|[\w-]+\s*:[^;{}]*\d[dsl]v[hw]\b[^;}]*);?/g, '');
/** Trang in và thẻ đăng nhập mang CSS của riêng nó trong <style>. */
const htmlCu = (s) => s.replace(/(<style>)([\s\S]*?)(<\/style>)/g, (_, dau, css, cuoi) => dau + cssCu(css) + cuoi);

/** Chạy trước mọi mã của trang: khung flex nào hiện ra cũng bị gỡ gap (khung lưới thì không: máy đó hiểu), nhớ lại khe định đặt;
 *  không có thuộc tính scrollMarginTop; scrollIntoView gặp vật tuỳ chọn thì hiểu là "kéo lên mép trên, không trượt" (iOS 13). */
const mayCu = () => {
    window.__khe = new Map();
    window.__goKhe = () => {
        if (!document.head) return;
        if (!document.getElementById('bo-gap')) {
            const st = document.createElement('style');
            st.id = 'bo-gap';
            st.textContent = '[data-bo-gap] { row-gap: 0 !important; column-gap: 0 !important; }';
            document.head.append(st);
        }
        document.querySelectorAll('body *:not([data-bo-gap])').forEach((e) => {
            const s = getComputedStyle(e);
            if (!/flex/.test(s.display) || !(parseFloat(s.rowGap) || parseFloat(s.columnGap))) return;
            window.__khe.set(e, [parseFloat(s.rowGap) || 0, parseFloat(s.columnGap) || 0]);
            e.setAttribute('data-bo-gap', '');
        });
    };
    new MutationObserver(window.__goKhe).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'open', 'hidden'] });
    window.addEventListener('load', window.__goKhe);
    const style = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'style');
    Object.defineProperty(HTMLElement.prototype, 'style', { ...style, get() {
        const o = style.get.call(this);
        return this !== document.documentElement ? o : new Proxy(o, { has: (x, t) => t !== 'scrollMarginTop' && t in x,
            get: (x, t) => (typeof x[t] === 'function' ? x[t].bind(x) : x[t]), set: (x, t, v) => { x[t] = v; return true; } });
    } });
    const cuon = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = function scrollIntoView(x) { cuon.call(this, x === undefined || !!x); };
};
/** Các cặp ô liền nhau mà dính nhau, trong những khung flex có đặt khe từ 4px. */
const doKhe = () => {
    /** Phần nhìn thấy của một ô. Khung tự xuống dòng, không nền không viền: chỉ là khoảng các ô con của nó chiếm (ô con mang sẵn lề). */
    const hop = (n) => {
        if (n.nodeType !== 1) { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect(); }
        const s = getComputedStyle(n);
        const r = n.getBoundingClientRect();
        if (!/flex/.test(s.display) || s.flexWrap === 'nowrap' || s.borderTopStyle !== 'none' || s.backgroundColor !== 'rgba(0, 0, 0, 0)') return r;
        const con = [...n.children].map(hop).filter((c) => c.width && c.height);
        if (!con.length) return r;
        const [left, top] = ['left', 'top'].map((k) => Math.min(...con.map((c) => c[k])));
        const [right, bottom] = ['right', 'bottom'].map((k) => Math.max(...con.map((c) => c[k])));
        return { left, top, right, bottom, width: right - left, height: bottom - top };
    };
    const hien = (n) => (n.nodeType === 3 ? n.data.trim() : n.nodeType === 1 && getComputedStyle(n).display !== 'none' && !/absolute|fixed|sticky/.test(getComputedStyle(n).position));
    const ten = (n) => (n.nodeType === 3 ? `"${n.data.trim().slice(0, 14)}"` : `${n.tagName.toLowerCase()}.${n.className}`);
    const dinh = new Set();
    let cap = 0;
    [...window.__khe].forEach(([e, [dong, ngangGap]]) => {
        const s = getComputedStyle(e);
        const cot = /column/.test(s.flexDirection);
        if (!e.isConnected || !e.getClientRects().length || !/flex/.test(s.display) || (cot ? dong : ngangGap) < 4) return;
        const thuTu = (n) => (n.nodeType === 1 ? Number(getComputedStyle(n).order) : 0);        // xếp theo thứ tự hiện ra, không theo HTML
        const con = [...e.childNodes].filter(hien).sort((a, b) => thuTu(a) - thuTu(b)).map((n) => [n, hop(n)]).filter(([, r]) => r.width && r.height);
        for (let i = 1; i < con.length; i += 1) {
            const [a, x] = con[i - 1];
            const [b, y] = con[i];
            const ngang = !cot && y.top < x.bottom - 1 && y.left >= x.left;
            if (!cot && !ngang && dong < 4) continue;                   // đã xuống dòng, mà khung này không đặt khe giữa hai dòng
            cap += 1;
            if ((ngang ? y.left - x.right : y.top - x.bottom) < 3) dinh.add(`${e.className || e.tagName}: ${ten(a)} | ${ten(b)}`);
        }
    });
    return { dinh: [...dinh], cap, tran: document.documentElement.scrollWidth - innerWidth };
};

let trinhDuyet;
/** Mở một trang bằng tài khoản `u`. cu: như Safari dưới 14.5. */
async function mo(goc, u, duong, { rong = 390, cao = 664, cu = true, truoc = null, cho = true } = {}) {
    const ctx = await trinhDuyet.newContext({ viewport: { width: rong, height: cao }, isMobile: true, hasTouch: true });
    ctx.setDefaultTimeout(15000);
    const p = await ctx.newPage();
    const loi = [];
    p.on('pageerror', (e) => loi.push(e.message));
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, (r) => r.abort());
    if (cu) {
        await ctx.addInitScript(mayCu);
        await ctx.route((x) => x.href.startsWith(goc) && /\.css$|^\/inphieuluong/.test(x.pathname), async (r) => {
            const t = await r.fetch();
            await r.fulfill({ response: t, body: (r.request().url().includes('.css') ? cssCu : htmlCu)(await t.text()) });
        });
    }
    if (truoc) await truoc(p);
    await p.goto(`${goc}/__test/dang_nhap?u=${u}`);
    await p.goto(goc + duong);
    if (cho) await veXong(p);
    return { ctx, p, loi };
}
/** Chờ màn vẽ xong: không còn khung xám chờ tải. */
async function veXong(p) {
    await p.waitForFunction(() => document.body && document.querySelector('#ns-view > *, #cn-view > *, .ns-empty, .phieu') && !document.querySelector('.ns-skeleton'));
    await ngu(250);
}

const NV = '#/nv/HR-EMP-00001';
const MAN = [
    ...['#/?tab=bhxh', `${NV}?tab=thongtin`, `${NV}?tab=giayto`, `${NV}?tab=lichsu`, `${NV}?tab=luong&t=11&n=2026`, '#/bo-sung', '#/luong?t=11&n=2026&loai=khoan',
        '#/luong?t=11&n=2026&loai=nhat', '#/viec', '#/tai-khoan'].map((m) => ['ql@x', `/ns${m}`]),
    ['an@x', '/phieuluong#2026-11'], ['an@x', '/phieuluong#2026-12'], ['binh@x', '/phieuluong'], ['thong@x', '/phieuluong'], ['lac@x', '/phieuluong'],
];

// ── noi ──
/** Nền phủ kín màn; bảng nằm trọn trong màn; nút nào trong bảng (đầu bảng, rồi cuộn xuống cuối bảng) cũng chạm trúng chính nó.
 *  Trừ nút "↑ Lịch" ở đầu mỗi ngày: nó trôi dưới đầu cột dính của bảng, trên máy mới cũng vậy. */
const xemHop = () => {
    const hop = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); };
    const nen = document.querySelector('#ns-modal-mount.ns-show');
    if (!nen) return { loi: 'không có hộp thoại' };
    const bang = nen.querySelector('.ns-modal-content');
    const [l, t, r, b] = hop(bang);
    const thay = new Set();
    const truot = [];
    [bang.scrollHeight, 0].forEach((y) => {
        bang.scrollTop = y;
        nen.querySelectorAll('button:not(.ns-pl-ve-lich)').forEach((e) => {
            const o = hop(e);
            const [x, giua] = [(o[0] + o[2]) / 2, (o[1] + o[3]) / 2];
            if (o[3] === o[1] || giua <= t || giua >= b) return;
            thay.add(e);
            if (!e.contains(document.elementFromPoint(x, giua))) truot.push(e.textContent.trim().slice(0, 30));
        });
    });
    return { nen: hop(nen).join() === [0, 0, innerWidth, innerHeight].join(), trong: l >= 0 && t >= 0 && r <= innerWidth && b <= innerHeight && r - l > innerWidth * 0.7 && b - t > 80,
        nut: thay.size, truot, hop: [hop(nen), [l, t, r, b]] };
};
const dungHop = (k, it) => !k.loi && k.nen && k.trong && k.nut >= it && !k.truot.length;
const HOP = [ // tên, màn, nút mở, ít nhất mấy nút trong hộp
    ['"Thêm người lao động"', '#/?tab=bhxh', 'button:has-text("Thêm")', 3],
    ['"Thêm giấy tờ"', `${NV}?tab=giayto`, 'main button:has-text("+ Thêm")', 3],
    ['phiếu lương', '#/luong?t=11&n=2026&loai=khoan', '[data-xem]', 2],
    ['"Tạo tài khoản"', '#/tai-khoan', '[data-tk-tao]', 3],
];
async function nhomNoi({ goc }, rong, cao) {
    const tag = `[iOS 13 – 14.4, ${rong} × ${cao}]`;
    for (const [ten, man, nut, it] of HOP) {
        const { ctx, p, loi } = await mo(goc, 'ql@x', `/ns${man}`, { rong, cao });
        await p.locator(nut).first().tap();
        await p.waitForSelector('#ns-modal-mount.ns-show').catch(() => {});
        await ngu(400);                                  // hộp thoại trượt vào xong mới đo
        let k = await p.evaluate(xemHop);
        kiem(`${tag} hộp thoại ${ten}: nền phủ kín, bảng nằm trọn trong màn hình, chạm được`, dungHop(k, it), J(k));
        k = await p.evaluate(doKhe);
        kiem(`${tag} … các ô không dính nhau`, !k.dinh.length && k.cap > 10, J(k));
        await p.locator('#ns-modal-mount [data-ns-close]').first().tap();
        k = await p.evaluate(xemHop);
        kiem(`${tag} … chạm nút đóng thì đóng, không lỗi JS`, k.loi === 'không có hộp thoại' && !loi.length, J([k, loi]));
        await ctx.close();
    }
    const { ctx, p } = await mo(goc, 'ql@x', `/ns${NV}?tab=thongtin`, { rong, cao });
    const k = await p.evaluate(() => {
        const cho = document.getElementById('ns-loading-mount');
        cho.hidden = false;
        const nen = getComputedStyle(document.querySelector('.ns-app'), '::before');
        const co = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); };
        const gat = document.querySelector('.ns-switch');
        return { cho: co(cho), nen: [parseFloat(nen.width), parseFloat(nen.height)], gat: [co(gat), co(gat.querySelector('span'))] };
    });
    kiem(`${tag} màn chờ "Đang xử lý…" và nền của trang phủ kín màn hình`, J(k.cho) === J([0, 0, rong, cao]) && J(k.nen) === J([rong, cao]), J(k));
    kiem(`${tag} nút gạt Có / Không: phần nhìn thấy phủ đúng khối 44 × 24`, J(k.gat[0]) === J(k.gat[1]) && J(k.gat[0].slice(2)) === '[44,24]', J(k.gat));
    await ctx.close();
}

// ── khe ──
async function nhomKhe({ goc }) {
    const tag = '[iOS 13 – 14.4]';
    const dinh = {};
    const tran = {};
    const loiJs = [];
    const it = [];
    let cap = 0;
    const viec = [390, 320, 1024].flatMap((rong) => MAN.map((m) => [...m, rong]));
    await Promise.all([0, 1, 2].map(async () => {
        for (let v = viec.shift(); v; v = viec.shift()) {
            const [u, m, rong] = v;
            const { ctx, p, loi } = await mo(goc, u, m, { rong });
            const k = await p.evaluate(doKhe);
            cap += k.cap;
            if (k.dinh.length) dinh[`${m} @${rong}`] = k.dinh;
            if (k.cap < 3) it.push(`${u} ${m} @${rong}: ${k.cap}`);
            if (loi.length) loiJs.push(`${m}: ${loi.join(' | ')}`);
            await ctx.close();
            if (k.tran <= 0) continue;
            const moi = await mo(goc, u, m, { rong, cu: false });       // tràn: có phải máy mới cũng tràn đúng chừng đó
            const t = await moi.p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
            if (k.tran > t + 1) tran[`${m} @${rong}`] = [k.tran, t];
            await moi.ctx.close();
        }
    }));
    kiem(`${tag} ${MAN.length} màn × ba cỡ máy, ${cap} cặp ô liền nhau: không cặp nào dính nhau`, cap > 1200 && !Object.keys(dinh).length, J([cap, dinh]));
    kiem(`${tag} … màn nào cũng vẽ ra đủ khối để đo, không lỗi JS`, !it.length && !loiJs.length, J([it, loiJs]));
    kiem(`${tag} … không màn nào tràn ngang hơn máy mới`, !Object.keys(tran).length, J(tran));

    // Trang in (CSS nằm trong trang) và thẻ đăng nhập (trang do lib/inthe.js dựng, mở ở tab khác)
    const { ctx, p } = await mo(goc, 'ql@x', '/inphieuluong?loai=khoan&names=PL-2026-11-HR-EMP-00001', { rong: 1024 });
    const in1 = await p.evaluate(doKhe);
    await p.goto(`${goc}/inphieuluong?loai=nhat&names=PLC-0010,PLC-0011&kho=a5`);
    await veXong(p);
    const in2 = await p.evaluate(doKhe);
    kiem(`${tag} trang in phiếu khoán A4, phiếu công nhật A5: không cặp nào dính nhau`, in1.cap + in2.cap > 30 && !in1.dinh.length && !in2.dinh.length, J([in1, in2]));
    await p.goto(`${goc}/ns#/tai-khoan`);
    await veXong(p);
    const the = await p.evaluate(async (g) => {
        const m = await import(document.querySelector('link[href$="/shell.css"]').href.replace('shell.css', 'lib/inthe.js'));
        return m.htmlTheDangNhap([1, 2, 3, 4].map((i) => ({ ten: `Người Thử ${i}`, employee: `HR-EMP-${i}`, sdt: '0900000000', mat_khau: 'abc234', url: `${g}/phieuluong`, url_qr: `${g}/vaoluong?k=${i}` })));
    }, goc);
    await p.setContent(htmlCu(the));
    await p.evaluate(() => window.__goKhe());
    const the1 = await p.evaluate(doKhe);
    kiem(`${tag} thẻ đăng nhập in ra: bốn thẻ không dính nhau`, the1.cap === 3 && !the1.dinh.length, J(the1));
    await ctx.close();
}

// ── cuon ──
/** Đích có nằm trong màn và không bị gì che không → '' hoặc số đo. tren: mép dưới của phần dính trên đầu. */
const thay = ([sel, tren]) => {
    const e = document.querySelector(sel);
    if (!e) return `không có ${sel}`;
    const r = e.getBoundingClientRect();
    const goc = e.closest('.ns-modal-content')?.getBoundingClientRect() || { top: 0, bottom: innerHeight };
    const o = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 14));
    return r.top >= goc.top + tren - 1 && r.top < goc.bottom - 20 && (e.contains(o) || o?.contains(e)) ? '' : JSON.stringify([r.top, r.bottom, goc.top, goc.bottom, o?.className]);
};
async function nhomCuon({ goc }) {
    const tag = '[iOS 13 – 14.4]';
    /** Bấm ô lịch đầu, giữa, cuối tháng trong `khung` rồi "↑ Lịch" (phiếu khoán mới có): đích phải hiện ra, đứng dưới phần dính trên
     *  đầu. tren: đầu trang + đầu cột của bảng; trenLich: chỉ đầu trang. */
    const lich = async (p, khung, tren, trenLich) => {
        const ds = await p.$$eval(`${khung} [data-pl-den]:not([data-pl-den="lich"])`, (x) => x.map((e) => e.dataset.plDen));
        const hu = [];
        let ve = 0;
        for (const d of [ds[0], ds[Math.floor(ds.length / 2)], ds[ds.length - 1]]) {
            await p.locator(`${khung} [data-pl-den="${d}"]`).first().evaluate((e) => e.click());
            await ngu(120);
            let k = await p.evaluate(thay, [`${khung} [data-pl-ngay="${d}"]`, tren]);
            if (k) hu.push(`${d}: ${k}`);
            const nut = await p.$(`${khung} [data-pl-ngay="${d}"] .ns-pl-ve-lich`);
            if (!nut) continue;
            ve += 1;
            await nut.evaluate((e) => e.click());
            await ngu(120);
            k = await p.evaluate(thay, [`${khung} .ns-pl-lich`, trenLich]);
            if (k) hu.push(`về lịch từ ${d}: ${k}`);
        }
        return [ds.length, ve, hu];
    };
    for (const [ten, u, man, xem, soNgay, soVe] of [
        ['phiếu khoán trên trang', 'an@x', '/phieuluong#2026-11', '', 4, 3],
        ['phiếu công nhật trên trang', 'binh@x', '/phieuluong#2026-10', '', 26, 0],
        ['phiếu khoán trong hộp thoại', 'ql@x', '/ns#/luong?t=9&n=2026&loai=khoan', 'PL-2026-9-HR-EMP-00001', 26, 3],
        ['phiếu công nhật trong hộp thoại', 'ql@x', '/ns#/luong?t=10&n=2026&loai=nhat', 'PLC-0010', 26, 0]]) {
        const { ctx, p } = await mo(goc, u, man);
        if (xem) {
            await p.locator(`[data-xem="${xem}"]`).tap();
            await p.waitForSelector('.ns-modal-content [data-pl-den]');
            await ngu(400);
        }
        const [ngay, ve, hu] = await (xem ? lich(p, '.ns-modal-content', 38, 4) : lich(p, '#cn-view', 100, 60));
        kiem(`${tag} ${ten}: bấm ô lịch thì tới đúng ngày${soVe ? ', bấm "↑ Lịch" thì về lịch' : ''}, không chỗ nào nằm khuất sau phần dính trên đầu`, ngay === soNgay && ve === soVe && !hu.length, J([ngay, ve, hu]));
        await ctx.close();
    }
    const { ctx, p } = await mo(goc, 'ql@x', `/ns${NV}?tab=giayto`);
    const hu = [];
    for (const f of ['custom_cccd', 'permanent_address', 'bank_ac_no']) {
        await p.locator(`[data-focus="${f}"]`).evaluate((e) => e.click());
        await ngu(400);
        const k = await p.evaluate(thay, [`[data-field="${f}"]`, 64]);
        if (k) hu.push(`${f}: ${k}`);
        await p.evaluate(() => window.scrollTo(0, 0));
    }
    kiem(`${tag} hồ sơ: bấm mục còn thiếu thì ô nhập hiện ra, không nằm khuất sau đầu trang`, !hu.length, J(hu));
    await ctx.close();
}

// ── capnhat ──
// KHÔNG chặn đường nào ở đây: route() của Playwright tắt bộ nhớ đệm HTTP, thứ đang cần thử. Địa chỉ ngoài 127.0.0.1 bị trình
// duyệt từ chối ngay từ bước tìm tên.
const TRANG = [
    { u: 'ql@x', duong: '/ns#/tai-khoan', khac: '#/bo-sung', dau: 'NS_APP', vao: 'shell.js', man: 'views/tai_khoan.js', manKhac: 'views/bo_sung.js', www: 'ns.py',
        tep: ['lib/api.js', 'lib/dom.js', 'lib/router.js', 'components/toast.js', 'components/modal.js', 'components/tai_khoan.js'] },
    { u: 'an@x', duong: '/phieuluong#2026-11', dau: 'NS_CN', vao: 'cong_nhan.js', man: 'components/phieu_luong.js', www: 'phieuluong.py', tep: ['lib/api.js'] },
];
async function nhomCapNhat(T) {
    const tag = `[không có import map] ${T.duong.split('#')[0]}`;
    const { goc, app, khoiDongLai } = await moMayChu(`cap-nhat-${T.www}`);
    const b = await chromium.launch({ ...CHROME, args: ['--no-sandbox', '--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'] });
    const ctx = await b.newContext({ viewport: { width: 390, height: 664 }, isMobile: true, hasTouch: true });
    ctx.setDefaultTimeout(15000);
    const moTab = async () => {
        const M = { p: await ctx.newPage(), loi: [], tep: [] };
        M.p.on('pageerror', (e) => M.loi.push(e.message));
        M.p.on('response', (r) => { if (/\.(js|css)(\?|$)/.test(r.url()) && r.url().startsWith(goc)) M.tep.push([r.url().slice(goc.length), r.headers()['cache-control']]); });
        await M.p.goto(goc + T.duong);
        await veXong(M.p).catch(() => {});
        return M;
    };
    /** Trang đang chạy bản nào: dấu bản, các tệp đã tự ghi tên, chữ lấy từ lib/ mới, CSS, băng báo bản cũ. */
    const ban = (M) => M.p.evaluate((x) => ({ dau: window[x]?.build, moi: [...new Set(window.__moi || [])].sort(), chu: window.__chuMoi || '',
        css: getComputedStyle(document.documentElement).getPropertyValue('--ban-moi').trim(),
        bang: [...document.body.children].filter((e) => e.style.zIndex === '99999').map((e) => e.textContent).join(),
        loi: [...document.querySelectorAll('.ns-risk-bar')].map((e) => e.textContent).filter((s) => /Lỗi tải màn hình/.test(s)).join() }), T.dau);
    const taiLai = (M) => M.p.evaluate(() => performance.getEntriesByType('resource').filter((x) => /assets\/.+\.(js|css)/.test(x.name) && x.transferSize > 0).map((x) => new URL(x.name).pathname));
    const suaApp = (tep, ham) => { const t = join(app, 'ns', tep); writeFileSync(t, ham(readFileSync(t, 'utf8'))); };
    const sua = (tep, ham) => suaApp(`public/ns/${tep}`, ham);

    const V = await ctx.newPage();
    await V.goto(`${goc}/__test/dang_nhap?u=${T.u}`);
    await V.close();
    const A = await moTab();                               // tab này để mở suốt lần cập nhật
    const banA = await ban(A);
    kiem(`${tag}: trình duyệt không có import map vẫn mở được`, !!banA.dau && !A.loi.length && !banA.loi && !await A.p.$('script[type="importmap"]'), J([banA, A.loi]));
    if (!banA.dau) { await b.close(); return; }            // không mở nổi thì các phép dưới chỉ là chờ hết giờ
    const it = T.khac ? 8 : 4;
    kiem(`${tag}: mọi tệp ở cùng một địa chỉ mang phiên bản`, A.tep.length > it && new Set(A.tep.map(([x]) => /^\/ns-assets\/([0-9a-f]{12})\//.exec(x)?.[1] || x)).size === 1, J(A.tep.map(([x]) => x)));
    let N = await moTab();
    let lai = await taiLai(N);
    kiem(`${tag}: chưa cập nhật gì, mở lại không tải lại tệp nào`, !lai.length && N.tep.length > it, J(lai));
    await N.p.close();

    // Bản mới: màn đang mở dùng một thứ lib/ vừa có thêm (bản cũ của lib/ mà còn nằm trong máy thì màn hỏng ngay)
    const CAN = [T.vao, T.man, 'lib/format.js', ...T.tep].sort();
    [...CAN, ...(T.manKhac ? [T.manKhac] : [])].forEach((t) => sua(t, (s) => `${s}\n(window.__moi = window.__moi || []).push('${t}');\n`));
    sua('lib/format.js', (s) => `${s}export const CHU_MOI = 'chữ của bản mới';\n`);
    sua(T.man, (s) => `import { CHU_MOI } from '../lib/format.js';\n${s}window.__chuMoi = CHU_MOI;\n`);
    sua('shell.css', (s) => `${s}\n:root { --ban-moi: 1; }\n`);
    sua(T.vao, (s) => s.replace(/const BUILD = '[^']+'/, "const BUILD = 'ban-moi'"));
    suaApp(`www/${T.www}`, (s) => s.replace(/SHELL_BUILD = "[^"]+"/, 'SHELL_BUILD = "ban-moi"'));
    await khoiDongLai();

    N = await moTab();
    let k = await ban(N);
    kiem(`${tag}: cập nhật xong, lần mở ĐẦU: ${T.vao}, lib/, components/, màn đang mở đều là bản mới`, k.dau === 'ban-moi' && J(k.moi) === J(CAN) && k.chu === 'chữ của bản mới' && !k.loi && !N.loi.length, J([k, N.loi]));
    kiem(`${tag}: … cả CSS`, k.css === '1', J(k));
    await ngu(3100);                                       // trang soát dấu bản sau 3 giây
    k = await ban(N);
    kiem(`${tag}: … không có băng báo đang chạy bản cũ`, k.bang === '', k.bang);
    await N.p.close();

    if (T.khac) {                                          // tab mở từ trước: sang một màn chưa mở bao giờ
        A.tep.length = 0;
        await A.p.evaluate((h) => { window.location.hash = h; }, T.khac);
        await A.p.waitForFunction((t) => (window.__moi || []).includes(t), T.manKhac).catch(() => {});
        await veXong(A.p).catch(() => {});
        k = await ban(A);
        kiem(`${tag}: tab mở từ trước lần cập nhật sang màn chưa mở bao giờ vẫn chạy, tệp của màn đó là bản mới`, k.dau === banA.dau && k.moi.includes(T.manKhac) && !k.moi.includes(T.vao) && !k.loi && !A.loi.length, J([k, A.loi]));
        kiem(`${tag}: … tệp đó không bị giữ lại dưới địa chỉ của phiên bản cũ`, A.tep.some(([x]) => x.endsWith(T.manKhac)) && A.tep.every(([, c]) => c === 'no-cache'), J(A.tep));
    }
    N = await moTab();
    lai = await taiLai(N);
    k = await ban(N);
    kiem(`${tag}: mở lại lần nữa: vẫn bản mới, không tải lại tệp nào`, k.dau === 'ban-moi' && !N.loi.length && !lai.length, J([k, lai]));
    await b.close();
}

// ── quacu ──
async function nhomQuaCu({ goc }) {
    for (const [u, duong, vao, ios, cuPhap] of [['ql@x', '/ns', '/shell.js', '13.4', '\\?\\.|\\?\\?'], ['an@x', '/phieuluong', '/cong_nhan.js', '11.3', '\\{ \\.\\.\\.|catch \\{']]) {
        /** Trình duyệt không chạy được tệp vào. khongHieu: vì chưa có cú pháp đó (biểu thức); '' thì vì tệp hỏng. */
        const bang = async (khongHieu) => {
            const { ctx, p } = await mo(goc, u, duong, { cho: false, truoc: async (t) => {
                await t.route((x) => x.pathname.endsWith(vao), (r) => r.fulfill({ contentType: 'text/javascript', body: 'let x = ;' }));
                if (khongHieu) await t.addInitScript((mau) => { const F = window.Function; window.Function = function Gia(...a) { if (new RegExp(mau).test(a.join())) throw new SyntaxError('Unexpected token'); return new F(...a); }; }, khongHieu);
            } });
            await p.waitForFunction(() => [...document.body.children].some((e) => e.style.zIndex === '99999')).catch(() => {});
            const chu = await p.evaluate(() => [...document.body.children].filter((e) => e.style.zIndex === '99999').map((e) => e.textContent).join());
            await ctx.close();
            return chu;
        };
        let chu = await bang(cuPhap);
        kiem(`${duong} trên iOS dưới ${ios}: nói máy quá cũ, cần iOS ${ios}, không bảo tải lại`, chu.includes(`iOS ${ios} trở lên`) && !/tải lại|cache/i.test(chu), chu);
        chu = await bang('');
        kiem(`${duong}: tệp hỏng trên máy đọc được mã thì vẫn là câu về bản cũ do cache`, /bản CŨ do cache.*tải lại/i.test(chu) && !/iOS/.test(chu), chu);
        if (ios === '13.4') continue;
        chu = await bang('\\?\\.|\\?\\?');
        kiem(`${duong} trên iOS 11.3 – 13.3: máy đó xem được trang này, không được đổ cho máy cũ`, !/iOS/.test(chu) && chu !== '', chu);
    }
}

// ── chạy ──
trinhDuyet = await chromium.launch({ ...CHROME, args: ['--no-sandbox'] });
try {
    const co = (n) => !CHON.length || CHON.includes(n);
    const S = ['noi', 'khe', 'cuon', 'quacu'].some(co) ? await moMayChu('chung') : null;
    const viec = [
        ...(co('khe') ? [['khe', () => nhomKhe(S)]] : []),
        ...(co('noi') ? [['noi', () => nhomNoi(S, 390, 664)], ['noi', () => nhomNoi(S, 320, 454)]] : []),
        ...(co('capnhat') ? TRANG.map((T) => ['capnhat', () => nhomCapNhat(T)]) : []),
        ...(co('cuon') ? [['cuon', () => nhomCuon(S)]] : []),
        ...(co('quacu') ? [['quacu', () => nhomQuaCu(S)]] : []),
    ];
    await Promise.all([0, 1, 2].map(async () => {
        for (let v = viec.shift(); v; v = viec.shift()) {
            const [ten, chay] = v;
            await chay().catch((e) => kiem(`nhóm ${ten} chạy hết`, false, e.stack));
        }
    }));
} finally { await trinhDuyet.close(); }
console.log(hong ? `MAYCU-JS: ${hong} HỎNG` : 'MAYCU-JS-OK');
process.exit(hong ? 1 : 0);
