// Giao diện phiếu lương + công nhân tự xem + tài khoản — Chromium THẬT, CSS thật, API Python THẬT trên Frappe giả
// (scripts/server-thu.py), trang dựng từ CHÍNH www/*.html (import map, NS_CONTEXT, build handshake là bản thật).
//
// Vì sao: đây là chỗ công nhân tự đọc lương của mình — hỏng là hỏng im lặng theo mấy hướng:
//   · cột lệch, giờ lẻ làm tròn, dòng chưa có giá hiện "0" như giá thật, cộng ngày không khớp phiếu (port D234 sx);
//   · bảng rộng hơn màn điện thoại 360px; cuộn xuống cuối tháng mất đầu cột;
//   · tên hàng lạ chèn HTML; tháng nháp lọt ra; trình duyệt gửi mã nhân viên (đoán mã đọc lương người khác);
//   · màn tài khoản: mật khẩu không hiện / thẻ in không có QR; HR User thấy nút tạo;
//   · lịch từng ngày: ô sai cột thứ, bấm không tới đúng ngày / bị đầu cột dính che; khấu trừ thiếu BHXH / phạt;
//   · link đăng nhập một chạm: QR / link không phải mã thật, bấm link không vào, đăng nhập bằng GET (Zalo xem
//     trước), máy đang đăng nhập người khác bị đổi tài khoản không hỏi, đổi link mà link cũ vẫn vào.
// Chạy: node scripts/test-giaodien.mjs   (verify.sh gọi sẵn). NS_SHOT=<thư mục> để chụp ảnh xem bằng mắt.
import { existsSync, mkdirSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const GOC = resolve(dirname(fileURLToPath(import.meta.url)), '..');
let hong = 0;
const kiem = (ten, dk, ct = '') => {
    if (!dk) hong += 1;
    console.log(`  ${dk ? 'ok  ' : 'HỎNG'} ${ten}${ct && !dk ? ` — ${ct}` : ''}`);
};
const CHROME = ['/opt/pw-browsers/chromium', '/opt/pw-browsers/chromium-1243/chrome-linux/chrome']
    .find((f) => existsSync(f));
const PW = '/opt/node22/lib/node_modules/playwright/index.js';
if (!CHROME || !existsSync(PW)) {
    console.log('-- trình duyệt thật: BỎ QUA (máy này không có Chromium / Playwright) --');
    console.log('GIAODIEN-OK (bỏ qua)');
    process.exit(0);
}
const SHOT = process.env.NS_SHOT || '';
if (SHOT) mkdirSync(SHOT, { recursive: true });

// ── server thử ──
const PORT = 8200 + Math.floor(Math.random() * 600);
const srv = spawn('python3', ['-B', join(GOC, 'scripts/server-thu.py'), String(PORT)], { cwd: GOC });
let srvLog = '';
srv.stdout.on('data', (d) => { srvLog += d; });
srv.stderr.on('data', (d) => { srvLog += d; });
const GOCURL = `http://127.0.0.1:${PORT}`;
for (let i = 0; i < 100 && !srvLog.includes('server-thu:'); i++) await new Promise((r) => setTimeout(r, 100));
if (!srvLog.includes('server-thu:')) { console.log(srvLog); console.log('GIAODIEN: server không lên'); process.exit(1); }
const seed = () => fetch(`${GOCURL}/__test/seed`);
const goi = async () => (await fetch(`${GOCURL}/__test/goi`)).json();

const pw = (await import(PW)).default;
const browser = await pw.chromium.launch({ executablePath: CHROME });
const loiTrang = [];
async function moTrang(user, { w = 360, h = 740 } = {}) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await ctx.route(/fonts\.(googleapis|gstatic)\.com/, (r) => r.abort());
    if (user) await ctx.addCookies([{ name: 'sid', value: user, url: GOCURL }]);
    const p = await ctx.newPage();
    p.on('pageerror', (e) => loiTrang.push(`${user}: ${e.message}`));
    p.on('response', (r) => { if (r.status() >= 500) loiTrang.push(`${user}: HTTP ${r.status()} ${r.url()}`); });
    return { ctx, p };
}
const gon = (s) => (s || '').replace(/\s+/g, ' ').trim();
const bangNgay = (p, sel = '.ns-pl-ngay') => p.$$eval(`${sel} tbody`, (tb) => tb.map((t) => [...t.rows]
    .map((r) => [...r.cells].map((c) => {
        const k = c.cloneNode(true);
        k.querySelectorAll('button').forEach((b) => b.remove());          // nút "↑ Lịch" ở đầu ngày
        return k.textContent.replace(/\s+/g, ' ').trim();
    }))));
// Chờ cuộn mượt (scrollIntoView smooth) dừng hẳn rồi mới đo
const choCuonXong = async (p, sel = null) => {
    await p.waitForTimeout(150);                                         // cho cuộn mượt kịp bắt đầu
    await p.evaluate(() => { window.nsCuonCu = undefined; });
    await p.waitForFunction((s) => {
        const el = s ? document.querySelector(s) : document.scrollingElement;
        const y = el.scrollTop;
        const cu = window.nsCuonCu;
        window.nsCuonCu = y;
        return cu === y;
    }, sel, { polling: 120, timeout: 5000 });
};
// Ô lịch → [ngày, chữ trong ô, lớp]
const oLich = (p, sel = '#cn-phieu') => p.$$eval(`${sel} .ns-pl-lich-o:not(.ns-pl-lich-trong)`, (o) => o.map((x) => ({
    nut: x.tagName === 'BUTTON', den: x.dataset.plDen || null, chu: [...x.querySelectorAll('span')].map((s) => s.textContent).join('|'),
    lop: x.className, tran: x.scrollWidth > x.clientWidth + 0.5, trai: Math.round(x.getBoundingClientRect().left) })));
const tranNgang = (p) => p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
const chup = async (p, ten) => { if (SHOT) await p.screenshot({ path: join(SHOT, `${ten}.png`), fullPage: true }); };

try {
    await seed();
    console.log('-- công nhân: đăng nhập --');
    {
        const { ctx, p } = await moTrang(null);
        await p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        kiem('chưa đăng nhập → trang đăng nhập, quay lại đúng /phieuluong',
            p.url().endsWith('/login?redirect-to=%2Fphieuluong') && !!(await p.$('#login')), p.url());
        await p.goto(`${GOCURL}/phieuluong?the=HR-EMP-00001`, { waitUntil: 'domcontentloaded' });
        kiem('chưa đăng nhập quét thẻ → đăng nhập xong quay lại ĐÚNG thẻ (?the= giữ nguyên)',
            p.url().endsWith('/login?redirect-to=%2Fphieuluong%3Fthe%3DHR-EMP-00001'), p.url());
        await ctx.close();
    }

    console.log('\n-- công nhân khoán (An), điện thoại 360px --');
    {
        const { ctx, p } = await moTrang('an@x');
        await p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('chào đúng người: tên + mã NV + bộ phận', gon(await p.textContent('.ns-cn-ten')) === 'Nguyễn Thị An'
            && gon(await p.textContent('.ns-cn-phu')) === 'HR-EMP-00001 · Công khoán - HGC', gon(await p.textContent('.ns-cn-chao')));
        const opts = await p.$$eval('#cn-chon option', (o) => o.map((x) => x.textContent));
        kiem('công nhân thấy cả tháng TẠM TÍNH (T12 nháp), mới nhất trước; phiếu khoán T10 (chạy thử, trước 11/2026) KHÔNG có',
            JSON.stringify(opts) === JSON.stringify(['Tạm tính T12/2026', 'Tháng 11/2026']), JSON.stringify(opts));
        kiem('… chân trang công nhân khoán: "Phiếu lương khoán xem từ tháng 11/2026."',
            gon(await p.textContent('.ns-cn-chan')).endsWith('Phiếu lương khoán xem từ tháng 11/2026.'), gon(await p.textContent('.ns-cn-chan')));
        const cu = await p.evaluate(async () => (await (await fetch('/api/method/ns.api.cong_nhan.phieu', { method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Frappe-CSRF-Token': window.NS_CONTEXT.csrfToken },
            body: JSON.stringify({ thang: 10, nam: 2026 }) })).json()).message.phieu);
        kiem('… gọi thẳng API tháng 10/2026 (phiếu khoán có thật trong DB) → server trả rỗng', Array.isArray(cu) && cu.length === 0, JSON.stringify(cu));
        kiem('mặc định tháng mới nhất; › tắt, ‹ bật', (await p.$eval('#cn-toi', (b) => b.disabled))
            && !(await p.$eval('#cn-lui', (b) => b.disabled)));
        const t12 = gon(await p.textContent('#cn-phieu'));
        kiem('phiếu tạm tính: nhãn Tạm tính + "số còn có thể thay đổi", KHÔNG có dòng dành cho phòng nhân sự',
            gon(await p.textContent('.ns-pl-nhan-tt')) === 'Tạm tính' && t12.includes('Phiếu chưa duyệt — số đang tạm tính, còn có thể thay đổi.')
            && !t12.includes('chưa thấy') && t12.includes('1.000.000 đ'), t12.slice(0, 300));
        kiem('… chân trang nói phiếu chưa duyệt ghi Tạm tính', gon(await p.textContent('.ns-cn-chan')).includes('Phiếu chưa duyệt ghi “Tạm tính”'));
        await chup(p, 'cn-khoan-t12-tam-tinh');
        await p.click('#cn-lui');
        await p.waitForFunction(() => location.hash === '#2026-11' && document.querySelector('.ns-pl-tong-chinh b')?.textContent.includes('15.822.400'));
        kiem('‹ sang T11 (đã duyệt): thực nhận to, đúng số phiếu', gon(await p.textContent('.ns-pl-tong-chinh b')) === '15.822.400 đ');
        kiem('nhãn Đã duyệt', gon(await p.textContent('.ns-pl-nhan-tt')) === 'Đã duyệt');
        kiem('báo dòng chưa có giá (lời cho công nhân)', gon(await p.textContent('.ns-pl')).includes(
            '⚠ 1 dòng sản phẩm chưa có đơn giá (đang tính 0 đồng) — phòng lương đang cập nhật.'));

        const dau = await p.$$eval('.ns-pl-ngay thead th', (th) => th.map((x) => x.textContent.trim()));
        kiem('bảng từng ngày: Sản phẩm · SL · Đơn giá · Thành tiền', JSON.stringify(dau)
            === JSON.stringify(['Sản phẩm', 'SL', 'Đơn giá', 'Thành tiền']), JSON.stringify(dau));
        const ng = await bangNgay(p);
        kiem('mỗi ngày một nhóm dòng, đúng thứ tự ngày', ng.map((t) => t[0][0].slice(0, 5)).join() === '01/11,02/11,03/11,04/11',
            JSON.stringify(ng.map((t) => t[0])));
        const [cn, t2, t3, t4] = ng;
        kiem('Chủ nhật: đầu ngày ghi thứ + chấm ăn', JSON.stringify(cn[0]) === JSON.stringify(['01/11 · Chủ nhật · ăn ca']), JSON.stringify(cn[0]));
        kiem('sản phẩm: tên · cách làm | SL | đơn giá | thành tiền — đúng cột',
            JSON.stringify(cn[1]) === JSON.stringify(['Bánh đậu xanh sen · Máy', '110', '1.200', '132.000']), JSON.stringify(cn[1]));
        kiem('làm theo giờ: SL là số GIỜ, giờ lẻ không làm tròn (2,5 giờ × 33.000)',
            JSON.stringify(cn[2]) === JSON.stringify(['Làm theo giờ', '2,5 giờ', '33.000', '82.500']), JSON.stringify(cn[2]));
        kiem('cộng ngày ghi phép tính (lương SP × 1,2 + tiền ăn) = thu nhập ngày của phiếu',
            JSON.stringify(cn[3]) === JSON.stringify(['Cộng ngày (lương SP 214.500 × 1,2 + tiền ăn 20.000)', '277.400']), JSON.stringify(cn[3]));
        kiem('dòng CHƯA CÓ GIÁ: "⚠ chưa có giá", không phải "0" như giá thật',
            JSON.stringify(t2[1]) === JSON.stringify(['Bánh TT · Tay', '5', '⚠ chưa có giá', '0']), JSON.stringify(t2[1]));
        kiem('giờ mức 30.000 hiện rõ đơn giá', JSON.stringify(t2[2]) === JSON.stringify(['Làm theo giờ', '3 giờ', '30.000', '90.000']), JSON.stringify(t2[2]));
        kiem('không hệ số, không tiền ăn → cộng ngày không phép tính', JSON.stringify(t2[3]) === JSON.stringify(['Cộng ngày', '90.000']), JSON.stringify(t2[3]));
        kiem('ngày chỉ chấm ăn: không dòng sản phẩm; cộng ngày = tiền ăn', JSON.stringify(t3)
            === JSON.stringify([['03/11 · Thứ 3 · ăn ca · ăn đêm'], ['Cộng ngày (tiền ăn 30.000)', '30.000']]), JSON.stringify(t3));
        kiem('số lớn có dấu chấm nghìn (1.234 × 12.500 = 15.425.000)',
            JSON.stringify(t4[1].slice(1)) === JSON.stringify(['1.234', '12.500', '15.425.000']), JSON.stringify(t4[1]));
        kiem('tên hàng lạ không chèn HTML (hiện nguyên chữ)', t4[2][0] === 'Bánh <i>lạ</i>' && !(await p.$('.ns-pl i')), JSON.stringify(t4[2]));
        kiem('bảng vừa màn 360px: không kéo ngang', (await tranNgang(p)) <= 0, String(await tranNgang(p)));
        kiem('cột số căn phải', (await p.$eval('.ns-pl-ngay tbody tr:nth-child(2) td:nth-child(4)', (td) => getComputedStyle(td).textAlign)) === 'right');
        const dinh = await p.evaluate(() => {
            const bang = document.querySelector('.ns-pl-ngay');
            window.scrollTo(0, bang.getBoundingClientRect().top + window.scrollY + bang.offsetHeight - 120);
            const th = document.querySelector('.ns-pl-ngay thead th').getBoundingClientRect();
            const hd = document.querySelector('.ns-header').getBoundingClientRect();
            return { th: Math.round(th.top), hd: Math.round(hd.bottom) };
        });
        kiem('cuộn tới cuối tháng: đầu cột dính ngay dưới thanh tiêu đề', Math.abs(dinh.th - dinh.hd) <= 1, JSON.stringify(dinh));
        await chup(p, 'cn-khoan-t11');

        // ── lịch thu nhập từng ngày (yêu cầu 30/11/2026) ──
        await p.evaluate(() => window.scrollTo(0, 0));
        const thu = await p.$$eval('#cn-phieu .ns-pl-lich-thu', (t) => t.map((x) => [x.textContent, Math.round(x.getBoundingClientRect().left)]));
        // 02/12/2026: lịch chuyển xuống DƯỚI Thực nhận — thu nhập → khấu trừ → thực nhận đọc liền một mạch, rồi mới tới lịch
        const thuTu = await p.evaluate(() => {
            const phieu = document.querySelector('#cn-phieu .ns-pl');
            const dau = [...phieu.querySelectorAll('.ns-pl-muc')];
            const muc = dau.map((x) => x.textContent);
            return { muc, sauThuc: phieu.querySelector('.ns-pl-list-thuc').nextElementSibling === dau.find((x) => x.textContent === 'Lịch thu nhập từng ngày') };
        });
        kiem('lịch: 7 cột T2 → CN, nằm ngay DƯỚI Thực nhận (sau Khấu trừ), trước Sản phẩm trong tháng', thu.map((x) => x[0]).join() === 'T2,T3,T4,T5,T6,T7,CN'
            && thuTu.sauThuc && JSON.stringify(thuTu.muc.slice(0, 4)) === JSON.stringify(['Thu nhập', 'Khấu trừ', 'Lịch thu nhập từng ngày', 'Sản phẩm trong tháng']),
            JSON.stringify(thuTu));
        const o11 = await oLich(p);
        kiem('30 ô ngày; 01/11/2026 (Chủ nhật) rơi đúng cột CN', o11.length === 30 && o11[0].trai === thu[6][1], JSON.stringify(o11[0]));
        kiem('ngày có làm là NÚT, ghi thu nhập ngày gọn (277,4k · 90k · 30k · 15,4tr); ngày không làm không bấm được',
            JSON.stringify(o11.filter((x) => x.nut).map((x) => [x.den, x.chu])) === JSON.stringify([['2026-11-01', '1|277,4k'],
                ['2026-11-02', '2|90k'], ['2026-11-03', '3|30k'], ['2026-11-04', '4|15,4tr']]) && o11.filter((x) => x.nut).length === 4,
            JSON.stringify(o11.filter((x) => x.nut)));
        kiem('… ngày có sản phẩm chưa có giá tô vàng (02/11); Chủ nhật số đỏ (1, 8, 15, 22, 29)',
            o11[1].lop.includes('ns-pl-lich-canh') && !o11[0].lop.includes('ns-pl-lich-canh')
            && o11.filter((x) => x.lop.includes('ns-pl-lich-cn')).map((x) => x.chu.split('|')[0]).join() === '1,8,15,22,29');
        kiem('… không ô nào tràn chữ ở màn 360px', o11.every((x) => !x.tran), JSON.stringify(o11.filter((x) => x.tran)));
        kiem('… nút có nhãn đọc màn hình đủ số tiền', (await p.getAttribute('[data-pl-den="2026-11-01"]', 'aria-label')) === 'Ngày 01/11: 277.400 đ — xem chi tiết');
        await p.click('#cn-phieu [data-pl-den="2026-11-01"]');
        await choCuonXong(p);
        const toi = await p.evaluate(() => {
            const r = document.querySelector('#cn-phieu [data-pl-ngay="2026-11-01"]').getBoundingClientRect();
            const th = document.querySelector('#cn-phieu .ns-pl-ngay thead th').getBoundingClientRect();
            return { dong: Math.round(r.top), th: Math.round(th.bottom), cao: window.innerHeight,
                sang: document.querySelector('#cn-phieu [data-pl-ngay="2026-11-01"]').closest('tbody').classList.contains('ns-pl-sang') };
        });
        kiem('bấm ngày 1 → cuộn tới ĐÚNG dòng 01/11, ngay dưới đầu cột đang dính (không bị che), nháy sáng',
            toi.dong >= toi.th - 1 && toi.dong <= toi.th + 24 && toi.sang, JSON.stringify(toi));
        await p.click('#cn-phieu [data-pl-ngay="2026-11-01"] .ns-pl-ve-lich');
        await choCuonXong(p);
        const lich = await p.evaluate(() => ({ lich: Math.round(document.querySelector('#cn-phieu .ns-pl-lich').getBoundingClientRect().top),
            hd: Math.round(document.querySelector('.ns-header').getBoundingClientRect().bottom) }));
        kiem('"↑ Lịch" ở đầu ngày → cuộn về lịch (ngay dưới thanh tiêu đề)', lich.lich >= lich.hd && lich.lich <= lich.hd + 30, JSON.stringify(lich));
        await p.click('#cn-phieu [data-pl-den="2026-11-04"]');
        await choCuonXong(p);
        const t4cuoi = await p.evaluate(() => {
            const r = document.querySelector('#cn-phieu [data-pl-ngay="2026-11-04"]').getBoundingClientRect();
            return { tren: r.top, duoi: r.bottom, cao: window.innerHeight, sang: !!document.querySelector('#cn-phieu tbody.ns-pl-sang [data-pl-ngay="2026-11-04"]') };
        });
        kiem('bấm ngày cuối (trang hết chỗ cuộn) → dòng ngày đó vẫn hiện trong màn + nháy sáng',
            t4cuoi.tren >= 56 && t4cuoi.duoi <= t4cuoi.cao && t4cuoi.sang, JSON.stringify(t4cuoi));
        if (SHOT) await p.screenshot({ path: join(SHOT, 'cn-lich-bam-ngay.png') });
        await p.evaluate(() => window.scrollTo(0, 0));

        kiem('T11 là tháng cũ nhất công nhân thấy: ‹ tắt', await p.$eval('#cn-lui', (b) => b.disabled));
        // Phần dưới kiểm mục Khấu trừ trên phiếu T10 có phạt + BHXH → tạm bỏ mốc (site_config ns_cong_nhan_khoan_tu = 0)
        await fetch(`${GOCURL}/__test/conf?ns_cong_nhan_khoan_tu=0`);
        await p.reload({ waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('bỏ mốc (site_config = 0) → T10 hiện lại', (await p.$$eval('#cn-chon option', (o) => o.length)) === 3);
        await p.click('#cn-lui');
        await p.waitForFunction(() => location.hash === '#2026-10' && document.querySelector('.ns-pl-tong-chinh b')?.textContent.includes('7.260.000'));
        const t10 = gon(await p.textContent('#cn-phieu'));
        kiem('‹ sang T10: mục Khấu trừ — BHXH, các khoản phạt + từng lỗi, tổng khấu trừ; rồi thực nhận',
            /Khấu trừ ?Bảo hiểm xã hội − 500\.000 đ ?Các khoản phạt − 20\.000 đ ?Hộp móp ?2 × 10\.000 đ − 20\.000 đ ?Tổng khấu trừ − 520\.000 đ ?Thực nhận.*7\.260\.000 đ/.test(t10), t10.slice(0, 500));
        kiem('… phiếu không có ngày nào → không vẽ lịch', !(await p.$('#cn-phieu .ns-pl-lich')));
        kiem('… T10 là tháng cũ nhất: ‹ tắt, › bật', (await p.$eval('#cn-lui', (b) => b.disabled)) && !(await p.$eval('#cn-toi', (b) => b.disabled)));
        kiem('… tháng đã duyệt không có dòng "tạm tính"', !t10.includes('tạm tính'));
        await p.reload({ waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('tải lại vẫn đúng tháng đang xem (#2026-10)', (await p.$eval('#cn-chon', (s) => s.selectedOptions[0].textContent)).startsWith('Tháng 10/2026'));
        await fetch(`${GOCURL}/__test/conf?xoa=ns_cong_nhan_khoan_tu`);              // về mặc định 11/2026
        await p.reload({ waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('về mốc mặc định: địa chỉ #2026-10 (tháng chạy thử) → mở tháng mới nhất, không phải T10',
            (await p.$eval('#cn-chon', (s) => s.selectedOptions[0].textContent)) === 'Tạm tính T12/2026');
        await p.waitForTimeout(3300);
        kiem('không có banner "bản CŨ" (BUILD trang khớp server)', !(await p.$('text=bản CŨ')));

        const ds = (await goi()).filter((x) => x.method.startsWith('ns.api.cong_nhan.'));
        kiem('trình duyệt KHÔNG gửi mã nhân viên (server tự suy từ phiên)', ds.length >= 3 && ds.every((x) => !('employee' in x.args)), JSON.stringify(ds.map((x) => x.args)));
        kiem('… mọi lượt gọi kèm CSRF token', ds.every((x) => x.csrf === 'csrf-test'));
        await p.click('#cn-menu-btn');
        kiem('menu: đổi mật khẩu → /update-password', (await p.getAttribute('.ns-acct-menu a', 'href')) === '/update-password');
        await Promise.all([p.waitForURL(/\/login\?redirect-to=%2Fphieuluong$/), p.click('#cn-logout')]);
        const lo = (await goi()).filter((x) => x.method === 'logout');
        kiem('đăng xuất: POST /api/method/logout kèm CSRF rồi về trang đăng nhập', lo.length === 1 && lo[0].csrf === 'csrf-test' && lo[0].user === 'an@x');
        await ctx.close();
    }

    console.log('\n-- công nhân: nút "Nạp dữ liệu" — lấy số mới không cần tải lại trang (08/12/2026) --');
    {
        await seed();
        const { ctx, p } = await moTrang('an@x');
        const sua = (name, q) => fetch(`${GOCURL}/__test/sua?dt=${encodeURIComponent('SX Phieu Luong')}&name=${name}&${q}`);
        const T12 = 'PL-2026-12-HR-EMP-00001', T11 = 'PL-2026-11-HR-EMP-00001';
        const chonDang = () => p.$eval('#cn-chon', (s) => s.selectedOptions[0].textContent);
        const napXong = async () => {       // bấm rồi chờ nút bật lại (một lượt nạp trọn vẹn)
            await p.click('#cn-nap');
            await p.waitForFunction(() => { const b = document.querySelector('#cn-nap'); return b && !b.disabled && b.textContent.includes('Nạp dữ liệu'); });
        };
        const cnGoi = async (tu) => (await goi()).slice(tu).filter((g) => g.user === 'an@x' && g.method.startsWith('ns.api.cong_nhan.'));
        await p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        await p.evaluate(() => { window.__chuaTaiLai = 1; });
        const viTri = () => p.evaluate(() => {
            const o = (s) => { const r = document.querySelector(s).getBoundingClientRect(); return { t: r.top, b: r.bottom, l: r.left, r: r.right, h: r.height }; };
            const ten = document.querySelector('.ns-cn-ten');
            const chu = document.createRange(); chu.selectNodeContents(ten);       // mép CHỮ của tên, không phải mép hộp
            const b = document.querySelector('#cn-nap');
            return { chu: b.textContent.trim(), tat: b.disabled, nut: o('#cn-nap'), ten: o('.ns-cn-ten'), tenChu: chu.getBoundingClientRect().right,
                phu: o('.ns-cn-phu'), luc: o('#cn-nap-luc'), chon: o('#cn-chon'), rong: window.innerWidth,
                soNut: document.querySelectorAll('#cn-nap').length, hangRieng: !!document.querySelector('.ns-cn-nap') };
        });
        const nut = await viTri();
        kiem('có nút tên "Nạp dữ liệu" (đúng một nút), cao ≥ 44px cho ngón tay, không tràn màn 360px',
            nut.chu === '🔄 Nạp dữ liệu' && nut.soNut === 1 && nut.nut.h >= 44 && !nut.tat && nut.nut.r <= 360 && nut.nut.l >= 0, JSON.stringify(nut));
        kiem('nút nằm CẠNH TÊN công nhân: cùng hàng với tên, bên phải chữ tên (không đè), TRÊN ô chọn tháng — không còn hàng riêng dưới ô chọn tháng',
            nut.nut.t < nut.ten.b && nut.nut.b > nut.ten.t && nut.nut.l >= nut.tenChu && nut.nut.b <= nut.chon.t && nut.nut.r > nut.rong / 2
            && !nut.hangRieng, JSON.stringify(nut));
        kiem('… chưa nạp lần nào thì chưa ghi giờ nạp; trang vẫn vừa màn 360px', gon(await p.textContent('#cn-nap-luc')) === '' && (await tranNgang(p)) <= 0);
        await chup(p, 'cn-nap-truoc');
        // Tên dài (ảnh thật: "Nguyễn Hoàng Phương Thảo Nguyên"): tên xuống dòng, nút giữ nguyên cỡ và vẫn nằm trọn trong màn
        const tenThat = await p.textContent('.ns-cn-ten');
        await p.evaluate(() => { document.querySelector('.ns-cn-ten').textContent = 'Nguyễn Hoàng Phương Thảo Nguyên'; });
        const dai = await viTri();
        kiem('tên dài: tên xuống dòng chứ không đẩy nút ra ngoài / bóp nút — nút vẫn đủ rộng, trọn trong màn, không đè chữ tên, không kéo ngang',
            dai.ten.h > nut.ten.h && Math.abs((dai.nut.r - dai.nut.l) - (nut.nut.r - nut.nut.l)) < 1 && dai.nut.r <= 360 && dai.nut.l >= dai.tenChu
            && dai.nut.h >= 44 && (await tranNgang(p)) <= 0, JSON.stringify(dai));
        await p.evaluate((t) => { document.querySelector('.ns-cn-ten').textContent = t; }, tenThat);

        // Phòng lương sửa phiếu SAU khi công nhân đã mở trang
        await sua(T12, 'luong_thuc_nhan=1234000&tong_tien=1234000');
        await p.click('#cn-lui');
        await p.waitForFunction(() => document.querySelector('#cn-phieu').textContent.includes('Tháng 11/2026') || document.querySelector('#cn-chon').selectedIndex === 1);
        await p.waitForSelector('#cn-phieu .ns-pl');
        await p.click('#cn-toi');
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('LỖI CŨ (lý do có nút): phòng lương vừa sửa phiếu, công nhân chuyển tháng qua lại vẫn thấy số cũ 1.000.000 đ',
            gon(await p.textContent('#cn-phieu')).includes('1.000.000 đ') && !gon(await p.textContent('#cn-phieu')).includes('1.234.000 đ'));
        let tu = (await goi()).length;
        await napXong();
        await p.waitForFunction(() => document.querySelector('#cn-phieu').textContent.replace(/\s+/g, ' ').includes('1.234.000 đ'));
        let g = await cnGoi(tu);
        kiem('bấm Nạp dữ liệu → hiện số mới 1.234.000 đ, KHÔNG tải lại trang',
            !gon(await p.textContent('#cn-phieu')).includes('1.000.000 đ') && (await p.evaluate(() => window.__chuaTaiLai)) === 1);
        kiem('… hỏi lại máy chủ cả danh sách tháng lẫn phiếu tháng đang xem (12/2026), mỗi thứ đúng một lượt, không gửi mã nhân viên',
            g.length === 2 && g[0].method === 'ns.api.cong_nhan.cac_thang' && g[1].method === 'ns.api.cong_nhan.phieu'
            && g[1].args.thang === 12 && g[1].args.nam === 2026 && g.every((x) => !('employee' in x.args) && x.csrf === 'csrf-test'), JSON.stringify(g));
        const luc = gon(await p.textContent('#cn-nap-luc'));
        kiem('… ghi "Đã nạp HH:MM" để biết đã nạp xong dù số không đổi', /^Đã nạp \d{2}:\d{2}$/.test(luc), luc);
        kiem('… vẫn đứng ở tháng 12 (tạm tính), trang vẫn vừa màn', (await chonDang()) === 'Tạm tính T12/2026' && (await tranNgang(p)) <= 0);
        const sau = await viTri();
        kiem('… giờ nạp nằm ngay DƯỚI nút, cùng hàng với dòng mã NV và ở bên phải nó (không đè chữ, không làm xô nút)',
            sau.luc.t >= sau.nut.b - 1 && sau.luc.t < sau.phu.b && sau.luc.b > sau.phu.t && sau.luc.l >= sau.phu.r - 1 && sau.luc.r <= 360
            && Math.abs(sau.nut.t - nut.nut.t) < 1 && sau.luc.b <= sau.chon.t, JSON.stringify(sau));
        kiem('… ghi giờ nạp KHÔNG làm dòng mã NV xuống dòng / đẩy ô chọn tháng xuống (bấm xong màn không giật)',
            Math.abs(sau.phu.h - nut.phu.h) < 1 && Math.abs(sau.chon.t - nut.chon.t) < 1, JSON.stringify([nut.phu, sau.phu, nut.chon.t, sau.chon.t]));
        await chup(p, 'cn-nap-sau');

        // Phòng lương DUYỆT phiếu: nhãn "Tạm tính" trên danh sách tháng cũng phải đổi (danh sách tháng được hỏi lại)
        await sua(T12, 'docstatus=1');
        await napXong();
        kiem('phòng lương vừa DUYỆT phiếu → nạp: tháng 12 hết "Tạm tính" cả ở ô chọn tháng lẫn trên phiếu',
            (await chonDang()).startsWith('Tháng 12/2026') && !gon(await p.textContent('.ns-pl-nhan-tt')).includes('Tạm tính')
            && !gon(await p.textContent('#cn-phieu')).includes('tạm tính') && gon(await p.textContent('#cn-phieu')).includes('1.234.000 đ'),
            `${await chonDang()} | ${gon(await p.textContent('.ns-pl-nhan-tt'))}`);

        // Đang xem tháng CŨ thì nạp xong vẫn ở tháng đó; các tháng khác cũng không còn giữ số cũ
        await p.click('#cn-lui');
        await p.waitForFunction(() => location.hash === '#2026-11');
        await p.waitForSelector('#cn-phieu .ns-pl');
        await sua(T11, 'luong_thuc_nhan=9876543');
        await sua(T12, 'luong_thuc_nhan=1500000&tong_tien=1500000');
        tu = (await goi()).length;
        await napXong();
        g = await cnGoi(tu);
        kiem('đang xem tháng 11 → nạp xong VẪN ở tháng 11 (không nhảy về tháng mới nhất), số tháng 11 mới',
            (await chonDang()).startsWith('Tháng 11/2026') && (await p.evaluate(() => location.hash)) === '#2026-11'
            && gon(await p.textContent('#cn-phieu')).includes('9.876.543 đ') && g.length === 2 && g[1].args.thang === 11, `${await chonDang()} ${JSON.stringify(g)}`);
        await p.click('#cn-toi');
        await p.waitForFunction(() => document.querySelector('#cn-phieu').textContent.replace(/\s+/g, ' ').includes('1.500.000 đ'));
        kiem('… sang tháng 12: cũng là số mới 1.500.000 đ (nạp xoá số đã giữ của MỌI tháng, không riêng tháng đang xem)',
            !gon(await p.textContent('#cn-phieu')).includes('1.234.000 đ'));

        // Danh sách tháng đổi: thêm tháng / mất tháng đang xem
        await fetch(`${GOCURL}/__test/conf?ns_cong_nhan_khoan_tu=0`);
        await p.click('#cn-lui');
        await p.waitForFunction(() => location.hash === '#2026-11');
        kiem('(trước khi nạp) tháng 11 đang là tháng cũ nhất: 2 tháng, ‹ tắt',
            (await p.$$eval('#cn-chon option', (o) => o.length)) === 2 && (await p.$eval('#cn-lui', (b) => b.disabled)));
        await napXong();
        kiem('máy chủ có thêm tháng (T10) → nạp: ô chọn tháng có 3 tháng, vẫn đứng ở tháng 11, ‹ bật',
            (await p.$$eval('#cn-chon option', (o) => o.length)) === 3 && (await chonDang()).startsWith('Tháng 11/2026')
            && !(await p.$eval('#cn-lui', (b) => b.disabled)));
        await p.click('#cn-lui');
        await p.waitForFunction(() => location.hash === '#2026-10');
        await p.waitForSelector('#cn-phieu .ns-pl');
        await fetch(`${GOCURL}/__test/conf?xoa=ns_cong_nhan_khoan_tu`);
        await napXong();
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('tháng đang xem KHÔNG còn trên máy chủ (T10) → nạp: về tháng mới nhất, địa chỉ đổi theo (#2026-12) để tải lại không lạc',
            (await chonDang()).startsWith('Tháng 12/2026') && (await p.evaluate(() => location.hash)) === '#2026-12'
            && (await p.$$eval('#cn-chon option', (o) => o.length)) === 2 && gon(await p.textContent('#cn-phieu')).includes('1.500.000 đ'),
            `${await chonDang()} ${await p.evaluate(() => location.hash)}`);

        // Đang nạp: nút tắt + đổi chữ (bấm liên tiếp không gọi chồng)
        const cham = async (r) => { await new Promise((ok) => setTimeout(ok, 500)); await r.continue(); };
        await p.route('**/api/method/ns.api.cong_nhan.cac_thang', cham);
        tu = (await goi()).length;
        await p.click('#cn-nap');
        const dang = await p.$eval('#cn-nap', (b) => { b.click(); b.click(); return [b.disabled, b.textContent.trim()]; });
        await p.route('**/api/method/ns.api.cong_nhan.phieu', cham);
        await p.waitForSelector('#cn-phieu .ns-skeleton');           // danh sách tháng đã về, phiếu còn đang tải
        const giua = await p.$eval('#cn-nap', (b) => [b.disabled, b.textContent.trim()]);
        await p.waitForFunction(() => !document.querySelector('#cn-nap').disabled);
        const xong = { phieu: !!(await p.$('#cn-phieu .ns-pl')), luc: gon(await p.textContent('#cn-nap-luc')) };
        g = await cnGoi(tu);
        kiem('đang nạp (mạng chậm): nút tắt, ghi "Đang nạp…"; bấm thêm mấy lần cũng chỉ hỏi máy chủ MỘT lượt',
            dang[0] === true && dang[1] === 'Đang nạp…' && g.filter((x) => x.method.endsWith('cac_thang')).length === 1, JSON.stringify([dang, g.length]));
        kiem('… nút còn tắt tới khi PHIẾU vẽ xong (không bật lại lúc mới có danh sách tháng); bật lại là phiếu đã có + có giờ nạp',
            giua[0] === true && giua[1] === 'Đang nạp…' && xong.phieu && xong.luc.startsWith('Đã nạp'), JSON.stringify([giua, xong]));
        await p.unroute('**/api/method/ns.api.cong_nhan.cac_thang', cham);
        await p.unroute('**/api/method/ns.api.cong_nhan.phieu', cham);

        // Mất mạng / máy chủ lỗi: báo, GIỮ nguyên phiếu đang hiện
        const loi = (r) => r.fulfill({ status: 417, contentType: 'application/json',
            body: JSON.stringify({ exc_type: 'ValidationError', _server_messages: JSON.stringify([JSON.stringify({ message: 'Máy chủ đang bận' })]) }) });
        const lucTruoc = gon(await p.textContent('#cn-nap-luc'));
        await p.evaluate(() => { document.querySelector('#cn-nap-luc').dataset.cu = '1'; });
        await sua(T12, 'luong_thuc_nhan=1600000&tong_tien=1600000');
        await p.route('**/api/method/ns.api.cong_nhan.cac_thang', loi);
        await p.click('#cn-nap');
        await p.waitForSelector('.ns-toast');
        const sauLoi = { toast: gon(await p.textContent('.ns-toast')), phieu: gon(await p.textContent('#cn-phieu')),
            nut: await p.$eval('#cn-nap', (b) => [b.disabled, b.textContent.trim()]), luc: gon(await p.textContent('#cn-nap-luc')),
            conO: await p.$eval('#cn-nap-luc', (o) => o.dataset.cu) };
        kiem('máy chủ lỗi khi nạp → báo "Chưa nạp được dữ liệu mới: <lý do>", phiếu đang hiện GIỮ NGUYÊN (không trắng trang)',
            sauLoi.toast === 'Chưa nạp được dữ liệu mới: Máy chủ đang bận' && sauLoi.phieu.includes('1.500.000 đ') && !!(await p.$('#cn-phieu .ns-pl')), JSON.stringify(sauLoi).slice(0, 300));
        kiem('… nút bật lại để bấm thử lần nữa, giờ nạp cũ không đổi (lần này CHƯA nạp được)',
            sauLoi.nut[0] === false && sauLoi.nut[1] === '🔄 Nạp dữ liệu' && sauLoi.luc === lucTruoc && sauLoi.conO === '1', JSON.stringify(sauLoi.nut));
        await p.unroute('**/api/method/ns.api.cong_nhan.cac_thang', loi);
        await napXong();
        await p.waitForFunction(() => document.querySelector('#cn-phieu').textContent.replace(/\s+/g, ' ').includes('1.600.000 đ'));
        kiem('… mạng lại được: bấm lần nữa ra số mới 1.600.000 đ', true);

        // Danh sách tháng nạp được nhưng PHIẾU tháng đang xem lỗi → ô phiếu ghi lỗi, không ghi "Đã nạp"
        await p.route('**/api/method/ns.api.cong_nhan.phieu', loi);
        await napXong();
        kiem('danh sách tháng nạp được mà phiếu tháng đang xem lỗi → ô phiếu ghi lỗi, dòng "Đã nạp" bị XOÁ (chưa nạp trọn), nút bật lại',
            gon(await p.textContent('#cn-phieu')) === 'Máy chủ đang bận' && gon(await p.textContent('#cn-nap-luc')) === '', gon(await p.textContent('#cn-nap-luc')));
        await p.unroute('**/api/method/ns.api.cong_nhan.phieu', loi);
        await napXong();
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('… bấm lại: phiếu hiện lại, có giờ nạp', gon(await p.textContent('#cn-phieu')).includes('1.600.000 đ') && gon(await p.textContent('#cn-nap-luc')).startsWith('Đã nạp'));

        // Lượt tải phiếu CŨ còn đang dở mà về SAU lượt nạp: không được đè số mới
        let lan = 0;
        const veMuon = async (r) => {
            lan += 1;
            if (lan !== 1) return r.continue();
            const tra = await r.fetch();                    // máy chủ trả số CŨ ngay bây giờ…
            const than = await tra.body();
            await new Promise((ok) => setTimeout(ok, 900)); // … nhưng đường truyền giao muộn
            try { await r.fulfill({ response: tra, body: than }); } catch { /* trang đã bỏ lượt này */ }
        };
        await p.route('**/api/method/ns.api.cong_nhan.phieu', veMuon);
        await p.click('#cn-lui');                           // sang tháng 11: lượt tải 1 (về muộn, mang số cũ 9.876.543)
        await p.waitForFunction(() => location.hash === '#2026-11');
        await new Promise((ok) => setTimeout(ok, 150));
        await sua(T11, 'luong_thuc_nhan=7777000');
        await napXong();
        await p.waitForFunction(() => document.querySelector('#cn-phieu').textContent.replace(/\s+/g, ' ').includes('7.777.000 đ'));
        await p.waitForTimeout(1200);
        kiem('lượt tải phiếu cũ đang dở về SAU khi đã nạp → bỏ, phiếu vẫn là số mới 7.777.000 đ',
            lan >= 2 && gon(await p.textContent('#cn-phieu')).includes('7.777.000 đ') && !gon(await p.textContent('#cn-phieu')).includes('9.876.543 đ'), String(lan));
        await p.click('#cn-toi');
        await p.waitForFunction(() => location.hash === '#2026-12');
        await p.click('#cn-lui');
        await p.waitForFunction(() => location.hash === '#2026-11');
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('… và số cũ đó cũng không lọt vào bộ nhớ: chuyển tháng đi rồi về vẫn 7.777.000 đ',
            gon(await p.textContent('#cn-phieu')).includes('7.777.000 đ'));
        await p.unroute('**/api/method/ns.api.cong_nhan.phieu', veMuon);
        await p.waitForTimeout(3300);
        kiem('không có banner "bản CŨ" (BUILD ns-cn10 khớp server)', !(await p.$('text=bản CŨ')));
        await ctx.close();

        // Mở trang đúng lúc mất mạng: trước đây chỉ còn cách tải lại cả trang
        const m = await moTrang('an@x');
        await m.p.route('**/api/method/ns.api.cong_nhan.cac_thang', loi);
        await m.p.goto(`${GOCURL}/phieuluong#2026-11`, { waitUntil: 'domcontentloaded' });
        await m.p.waitForSelector('.ns-risk-bar');
        kiem('mở trang đúng lúc máy chủ lỗi → báo lỗi KÈM nút Nạp dữ liệu (màn này không có tên công nhân: nút đứng hàng riêng dưới dòng báo)',
            gon(await m.p.textContent('#cn-nap')) === '🔄 Nạp dữ liệu' && !(await m.p.$('#cn-phieu')) && !!(await m.p.$('.ns-risk-bar + .ns-cn-nap #cn-nap')));
        await m.p.unroute('**/api/method/ns.api.cong_nhan.cac_thang', loi);
        await m.p.click('#cn-nap');
        await m.p.waitForSelector('#cn-phieu .ns-pl');
        kiem('… bấm nút: vào được phiếu, đúng tháng ghi trên địa chỉ (#2026-11), hết dòng báo lỗi',
            (await m.p.$eval('#cn-chon', (s) => s.selectedOptions[0].textContent)).startsWith('Tháng 11/2026') && !(await m.p.$('.ns-cn-main > .ns-risk-bar, #cn-view > .ns-risk-bar'))
            && gon(await m.p.textContent('#cn-phieu')).includes('7.777.000 đ'));
        await m.ctx.close();
        await seed();
    }

    console.log('\n-- công nhân công nhật (Bình) --');
    {
        const { ctx, p } = await moTrang('binh@x');
        await p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        const t11 = gon(await p.textContent('#cn-phieu'));
        kiem('công nhật tạm tính T11: nhãn Tạm tính + nhắc tiền tính lại khi phòng lương cập nhật (P1 chưa bật)',
            (await p.$eval('#cn-chon', (s) => s.selectedOptions[0].textContent)) === 'Tạm tính T11/2026'
            && t11.includes('Tiền công nhật được tính lại khi phòng lương cập nhật phiếu — có thể chưa gồm những ngày công mới chấm. Lịch bên dưới đã ước tính tiền theo bảng chấm công mới nhất.')
            && t11.includes('2.160.000 đ'), t11.slice(0, 400));
        const o11n = await oLich(p);
        kiem('… lịch ước tính cả những ngày MỚI chấm (phiếu chưa tính lại): mỗi ngày đủ công 270k; 24/11 (ngày lễ) 320k',
            o11n.filter((x) => x.nut).map((x) => x.chu).join() === '2|270k,3|270k,4|270k,5|270k,6|270k,7|270k,9|270k,10|270k,11|270k,12|270k,24|320k',
            JSON.stringify(o11n.filter((x) => x.nut).map((x) => x.chu)));
        kiem('… ngày lễ 24/11 (thứ Ba) số đỏ như Chủ nhật, có chú thích; ngày thường không đỏ',
            o11n.find((x) => x.den === '2026-11-24').lop.includes('ns-pl-lich-cn') && !o11n.find((x) => x.chu.split('|')[0] === '23').lop.includes('ns-pl-lich-cn') && o11n.find((x) => x.chu.split('|')[0] === '22').lop.includes('ns-pl-lich-cn')
            && gon(await p.textContent('#cn-phieu .ns-pl-lich-chu')).includes('Số đỏ: Chủ nhật và ngày lễ tính như Chủ nhật.'));
        const le24 = await p.$eval('#cn-phieu [data-pl-ngay="2026-11-24"]', (r) => [r.className, [...r.cells].map((c) => c.textContent.replace(/\s+/g, ' ').trim())]);
        kiem('… bảng chấm công: dòng 24/11 tô như Chủ nhật, ghi "như Chủ nhật", tiền ×1,2',
            le24[0].includes('ns-pl-cn') && JSON.stringify(le24[1]) === JSON.stringify(['24/11 · Thứ 3 · như Chủ nhật', '1', '–', '320.000 ×1,2']), JSON.stringify(le24));
        kiem('… "Cộng các ngày" 3.020.000 đ LỆCH phiếu (2.160.000 đ) → nói rõ tiền được trả là số trên phiếu',
            gon(await p.textContent('#cn-phieu .ns-pl-lich-tong.ns-pl-lech')) === 'Cộng các ngày: 3.020.000 đ · phiếu đang ghi 2.160.000 đ cho ba khoản này (chưa tính lại theo chấm công mới, hoặc có điều chỉnh tay) — tiền được trả là số trên phiếu.');
        await chup(p, 'cn-nhat-t11-tam-tinh');
        await p.click('#cn-lui');
        await p.waitForFunction(() => document.querySelector('.ns-pl-tong-chinh b')?.textContent.includes('6.950.000'));
        const txt = gon(await p.textContent('#cn-phieu'));
        kiem('thu nhập → tổng thu nhập → khấu trừ (BHXH, phạt, tổng) → thực nhận, kèm phần chuyển khoản → RỒI MỚI tới lịch',
            /Lương ngày công 6\.000\.000 đ.*Tổng thu nhập 7\.530\.000 đ ?Khấu trừ ?Bảo hiểm xã hội − 550\.000 đ ?Các khoản phạt − 30\.000 đ.*Tổng khấu trừ − 580\.000 đ ?Thực nhận.*6\.950\.000 đ ?Trong đó chuyển khoản 5\.000\.000 đ ?Lịch thu nhập từng ngày \(ước tính\)/.test(txt),
            txt.slice(0, 900));
        const o10 = await oLich(p);
        const thu10 = await p.$$eval('#cn-phieu .ns-pl-lich-thu', (t) => t.map((x) => Math.round(x.getBoundingClientRect().left)));
        kiem('lịch công nhật: 01/10/2026 (Thứ 5) đúng cột T5; ô ghi TIỀN ƯỚC TÍNH của ngày + giờ làm thêm',
            o10.length === 31 && o10[0].trai === thu10[3] && o10[0].chu === '1|345k|+2h' && o10[2].chu === '3|125k'
            && o10[3].chu === '4|320k' && o10[4].chu === '5|270k', JSON.stringify(o10.slice(0, 5)));
        kiem('… nút đọc màn hình: "khoảng 345.000 đ (1 công, 2 giờ làm thêm)"',
            (await p.getAttribute('#cn-phieu [data-pl-den="2026-10-01"]', 'aria-label')) === 'Ngày 01/10: khoảng 345.000 đ (1 công, 2 giờ làm thêm) — xem chi tiết');
        kiem('… 26 ngày có công bấm được; ngày nghỉ (11, 18, 25, 30, 31) không', o10.filter((x) => x.nut).length === 26
            && [10, 17, 24, 29, 30].every((i) => !o10[i].nut));
        kiem('… chấm công KHỚP công thức → "Cộng các ngày 6.930.000 đ = … trên phiếu ✓"',
            gon(await p.textContent('#cn-phieu .ns-pl-lich-tong.ns-pl-khop')) === 'Cộng các ngày: 6.930.000 đ = lương ngày công + làm thêm + ăn ca trên phiếu ✓');
        kiem('… dưới bảng chấm công: cách ước tính theo đơn giá của chính phiếu',
            gon(await p.textContent('#cn-phieu .ns-pl-cc + .ns-pl-lich-chu')) === 'Cách ước tính: 1 công = 250.000 đ (lương cơ bản ÷ 26) · Chủ nhật, ngày lễ × 1,2 · 1 giờ làm thêm = 37.500 đ · ăn ca 20.000 đ ngày đủ 1 công · ăn đêm 10.000 đ khi làm thêm trên 3 giờ.');
        await p.click('#cn-phieu [data-pl-den="2026-10-05"]');
        await choCuonXong(p);
        const t5 = await p.evaluate(() => {
            const r = document.querySelector('#cn-phieu [data-pl-ngay="2026-10-05"]');
            const th = document.querySelector('#cn-phieu .ns-pl-cc thead th').getBoundingClientRect();
            return { dong: Math.round(r.getBoundingClientRect().top), th: Math.round(th.bottom), sang: r.classList.contains('ns-pl-sang'), chu: r.cells[0].textContent.replace(/\s+/g, ' ').trim() };
        });
        kiem('bấm ngày 5 → dòng 05/10 của bảng chấm công, ngay dưới đầu cột, nháy sáng', t5.dong >= t5.th - 1 && t5.dong <= t5.th + 24
            && t5.sang && t5.chu === '05/10 · Thứ 2', JSON.stringify(t5));
        const cc = await p.$$eval('.ns-pl-cc tbody tr', (r) => r.map((x) => [x.className, [...x.cells].map((c) => c.textContent.replace(/\s+/g, ' ').trim())]));
        kiem('bảng chấm công: 26 ngày, ngày · thứ | công | thêm giờ | tiền ước tính', cc.length === 26
            && JSON.stringify(cc[0][1]) === JSON.stringify(['01/10 · Thứ 5', '1', '2 giờ', '345.000'])
            && JSON.stringify(cc[2][1]) === JSON.stringify(['03/10 · Thứ 7', '0,5', '–', '125.000']), JSON.stringify(cc.slice(0, 4)));
        kiem('Chủ nhật tô nền + tiền ghi hệ số (04/10: 320.000 ×1,2)', cc.filter((x) => x[0].includes('ns-pl-cn')).map((x) => x[1].join('|')).join()
            === '04/10 · Chủ nhật|1|–|320.000 ×1,2', JSON.stringify(cc.filter((x) => x[0].includes('ns-pl-cn'))));
        const phat = gon(await p.innerText('#cn-phieu .ns-pl-row-con'));
        kiem('từng lỗi phạt ngay dưới "Các khoản phạt": lý do + phép tính (số lượng × giá) + số tiền trừ', phat === 'Đi muộn 3 × 10.000 đ − 30.000 đ', phat);
        kiem('không kéo ngang ở 360px', (await tranNgang(p)) <= 0);
        await chup(p, 'cn-nhat-t10');
        await ctx.close();
    }

    console.log('\n-- tài khoản chưa gắn hồ sơ --');
    {
        const { ctx, p } = await moTrang('lac@x');
        await p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await p.waitForTimeout(400);
        kiem('báo "chưa gắn với hồ sơ", không có phiếu', gon(await p.textContent('.ns-cn-main')).includes('Tài khoản chưa gắn với hồ sơ nhân viên') && !(await p.$('.ns-pl')));
        kiem('… và không gọi API lương', !(await goi()).some((x) => x.user === 'lac@x' && x.method.startsWith('ns.api.cong_nhan')));
        await ctx.close();
    }

    console.log('\n-- quét thẻ khi điện thoại đang đăng nhập sẵn tài khoản khác --');
    {
        // Phòng nhân sự quét thử thẻ của An trên máy mình (ảnh người dùng gửi: ra "chưa gắn hồ sơ")
        const { ctx, p } = await moTrang('ql@x');
        const truoc = (await goi()).length;
        await p.goto(`${GOCURL}/phieuluong?the=HR-EMP-00001`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        const bar = gon(await p.textContent('.ns-cn-the'));
        kiem('HR quét thẻ → xem như công nhân ĐÚNG chủ thẻ (phiếu của An), thanh báo ghi tài khoản đang đăng nhập',
            bar.includes('Thẻ của Nguyễn Thị An') && bar.includes('Chị Quản Lý') && gon(await p.textContent('.ns-cn-chao')).startsWith('Nguyễn Thị An'), bar);
        const x = (await goi()).slice(truoc).filter((g) => g.user === 'ql@x' && g.method.startsWith('ns.api.cong_nhan.'));
        kiem('… server được hỏi đúng mã chủ thẻ', x.length >= 2 && x.every((g) => g.args.employee === 'HR-EMP-00001'), JSON.stringify(x.map((g) => g.args)));
        kiem('… vừa màn 360px', (await tranNgang(p)) <= 0);
        const truocNap = (await goi()).length;
        await p.click('#cn-nap');
        await p.waitForFunction(() => document.querySelector('#cn-nap-luc').textContent.startsWith('Đã nạp'));
        const xn = (await goi()).slice(truocNap).filter((g) => g.method.startsWith('ns.api.cong_nhan.'));
        kiem('… HR bấm Nạp dữ liệu: vẫn hỏi ĐÚNG thẻ của An (không rơi về phiếu của chính tài khoản HR), thanh "Thẻ của…" còn nguyên',
            xn.length === 2 && xn.every((g) => g.user === 'ql@x' && g.args.employee === 'HR-EMP-00001')
            && gon(await p.textContent('.ns-cn-the')).includes('Thẻ của Nguyễn Thị An') && !!(await p.$('#cn-phieu .ns-pl')), JSON.stringify(xn.map((g) => g.args)));
        // Nhân sự xem thay thấy CẢ phiếu tạm tính (T12 nháp) — mặc định công nhân cũng thấy (kiểm ở phần An bên trên)
        const optsHr = await p.$$eval('#cn-chon option', (o) => o.map((x) => x.textContent));
        kiem('nhân sự xem thay: có cả tháng TẠM TÍNH (T12 nháp), mặc định mở tháng mới nhất; KHÔNG có phiếu khoán chạy thử T10',
            JSON.stringify(optsHr) === JSON.stringify(['Tạm tính T12/2026', 'Tháng 11/2026'])
            && (await p.$eval('#cn-chon', (s) => s.selectedIndex)) === 0, JSON.stringify(optsHr));
        const t12 = gon(await p.textContent('#cn-phieu'));
        kiem('… phiếu tạm tính: nhãn Tạm tính; công nhân cũng thấy nên KHÔNG có dòng "công nhân chưa thấy"',
            gon(await p.textContent('.ns-pl-nhan-tt')) === 'Tạm tính' && !t12.includes('chưa thấy')
            && t12.includes('1.000.000 đ'), t12.slice(0, 300));
        kiem('… thanh báo nói có cả phiếu tạm tính', bar.includes('có cả phiếu tạm tính'), bar);
        const chu = await p.$eval('#cn-chon', (s) => {
            const c = document.createElement('canvas').getContext('2d');
            const cs = getComputedStyle(s);
            c.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
            const vung = s.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 20;   // chừa mũi tên
            return { rong: Math.ceil(c.measureText(s.selectedOptions[0].textContent).width), vung: Math.floor(vung) };
        });
        kiem('… nhãn tháng tạm tính vừa ô chọn tháng ở 360px (không bị cắt chữ)', chu.rong <= chu.vung, JSON.stringify(chu));
        await chup(p, 'hr-quet-the-tam-tinh');
        // Tắt cho công nhân xem tạm tính (site_config ns_cong_nhan_xem_nhap = 0): HR vẫn thấy, ghi rõ công nhân chưa thấy
        await fetch(`${GOCURL}/__test/conf?ns_cong_nhan_xem_nhap=0`);
        await p.reload({ waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        const tat = gon(await p.textContent('#cn-phieu'));
        kiem('… đã tắt cho công nhân xem tạm tính: HR vẫn thấy T12, ghi rõ "Công nhân chưa thấy phiếu này"',
            gon(await p.textContent('.ns-pl-nhan-tt')) === 'Tạm tính' && tat.includes('Công nhân chưa thấy phiếu này'), tat.slice(0, 300));
        {
            const cn = await moTrang('an@x');
            await cn.p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
            await cn.p.waitForSelector('#cn-phieu .ns-pl');
            const o = await cn.p.$$eval('#cn-chon option', (x) => x.map((y) => y.textContent));
            kiem('… và công nhân An lúc đó chỉ thấy tháng đã duyệt; chân trang nói phiếu chỉ hiện sau khi duyệt',
                JSON.stringify(o) === JSON.stringify(['Tháng 11/2026'])
                && gon(await cn.p.textContent('.ns-cn-chan')).includes('Phiếu chỉ hiện sau khi phòng lương duyệt'), JSON.stringify(o));
            await cn.ctx.close();
        }
        await fetch(`${GOCURL}/__test/conf?ns_cong_nhan_xem_nhap=1`);
        await p.click('#cn-lui');
        await p.waitForFunction(() => document.querySelector('.ns-pl-tong-chinh b')?.textContent.includes('15.822.400'));
        kiem('… sang T11 (đã duyệt): nhãn Đã duyệt, không có dòng "công nhân chưa thấy"',
            gon(await p.textContent('.ns-pl-nhan-tt')) === 'Đã duyệt' && !gon(await p.textContent('#cn-phieu')).includes('chưa thấy'));
        await chup(p, 'hr-quet-the');
        await Promise.all([p.waitForURL(/\/login\?redirect-to=%2Fphieuluong%3Fthe%3DHR-EMP-00001$/), p.click('.ns-cn-the [data-cn-dang-xuat]')]);
        kiem('… nút "Đăng xuất để thử đăng nhập bằng thẻ": đăng xuất rồi quay lại ĐÚNG thẻ sau khi đăng nhập',
            (await goi()).some((g) => g.method === 'logout' && g.user === 'ql@x' && g.csrf === 'csrf-test'));
        await ctx.close();
    }
    {
        // Công nhân Bình cầm nhầm / quét thẻ của An trên máy mình
        const { ctx, p } = await moTrang('binh@x');
        const truoc = (await goi()).length;
        await p.goto(`${GOCURL}/phieuluong?the=HR-EMP-00001`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-the-khac');
        await p.waitForTimeout(300);
        const txt = gon(await p.textContent('.ns-cn-main'));
        kiem('công nhân quét thẻ người khác → báo thẻ không phải của tài khoản đang đăng nhập + tên tài khoản đang đăng nhập',
            txt.includes('Thẻ này không phải của tài khoản đang đăng nhập') && txt.includes('Trần Văn Bình'), txt);
        kiem('… KHÔNG lộ phiếu / tên chủ thẻ, KHÔNG gọi API lương', !(await p.$('.ns-pl')) && !txt.includes('Nguyễn Thị An')
            && !(await goi()).slice(truoc).some((g) => g.user === 'binh@x' && g.method.startsWith('ns.api.cong_nhan')));
        kiem('… có lối xem phiếu của chính mình', (await p.getAttribute('#cn-the-khac a', 'href')) === '/phieuluong');
        await chup(p, 'cn-the-khac');
        await Promise.all([p.waitForURL(/\/login\?redirect-to=%2Fphieuluong%3Fthe%3DHR-EMP-00001$/), p.click('#cn-the-khac [data-cn-dang-xuat]')]);
        kiem('… nút đăng xuất to: đăng xuất rồi đăng nhập bằng thẻ (quay lại đúng thẻ)',
            (await goi()).some((g) => g.method === 'logout' && g.user === 'binh@x'));
        await ctx.close();
    }
    {
        // Thẻ in trước đây (QR không có ?the=) quét trên máy đang đăng nhập phòng nhân sự
        const { ctx, p } = await moTrang('ql@x');
        await p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-chua-gan');
        await p.waitForTimeout(300);
        const txt = gon(await p.textContent('#cn-chua-gan'));
        kiem('thẻ cũ + máy đăng nhập phòng nhân sự → nói rõ đang đăng nhập tài khoản nào, có nút đăng xuất để đăng nhập công nhân',
            txt.includes('Tài khoản này chưa được gắn để xem lương') && txt.includes('Chị Quản Lý')
            && !!(await p.$('#cn-chua-gan [data-cn-dang-xuat]')), txt);
        await chup(p, 'hr-the-cu');
        await Promise.all([p.waitForURL(/\/login\?redirect-to=%2Fphieuluong$/), p.click('#cn-chua-gan [data-cn-dang-xuat]')]);
        kiem('… bấm là đăng xuất, về trang đăng nhập', p.url().endsWith('/login?redirect-to=%2Fphieuluong'));
        await ctx.close();
    }

    console.log('\n-- phòng nhân sự: màn Tài khoản (HR Manager) --');
    await seed();
    {
        const { ctx, p } = await moTrang('ql@x', { w: 390, h: 800 });
        await p.goto(`${GOCURL}/ns#/tai-khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('.ns-tk-row');
        const dong = await p.$$eval('.ns-tk-row', (r) => r.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
        kiem('4 người đang làm; An tài khoản dùng chung (có vai sx), Cường chưa có',
            dong.length === 4 && dong.find((x) => x.includes('Nguyễn Thị An')).includes('dùng chung')
            && dong.find((x) => x.includes('Lê Văn Cường')).includes('Chưa có tài khoản'), JSON.stringify(dong));
        kiem('thanh báo màn Tài khoản: phiếu công khoán từ tháng 11/2026 (trước đó chạy thử)',
            gon(await p.textContent('#tk-bao')).includes('Phiếu công khoán: từ tháng 11/2026 (tháng trước đó là chạy thử, công nhân không thấy).'));
        kiem('An (dùng chung): không có nút cấp lại / khoá / link — chỉ ⇄ Đổi tài khoản và Gỡ', await p.$$eval('[data-emp="HR-EMP-00001"] button', (b) => b.map((x) => x.textContent.trim()).join('|')) === '⇄ Đổi tài khoản|Gỡ');
        await p.click('#tk-chon-het');
        await p.click('#tk-tao-chon');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-modal-title:has-text("Đã cấp 1/2 tài khoản")');
        const kq = gon(await p.textContent('.ns-modal-content'));
        const mk = gon(await p.textContent('.ns-tk-mk'));
        kiem('tạo hàng loạt: Cường được cấp (SĐT chuẩn hoá), người chưa có SĐT được liệt kê để làm riêng',
            kq.includes('Lê Văn Cường') && kq.includes('0901234567') && kq.includes('Phạm Không Số: Hồ sơ chưa có số điện thoại'), kq);
        kiem('mật khẩu hiện MỘT lần, 8 ký tự', /^[A-Za-z2-9]{8}$/.test(mk), mk);
        // ── link đăng nhập một chạm: QR to trên màn + Sao chép (yêu cầu 30/11/2026) ──
        const link1 = await p.inputValue('.ns-modal-content .ns-tk-link-o');
        const ma1 = link1.split('?k=')[1] || '';
        const maThat = (await (await fetch(`${GOCURL}/__test/link?u=0901234567@ns.local`)).json()).ma;
        kiem('kết quả tạo: link đăng nhập /vaoluong?k=<mã thật của tài khoản>', link1.startsWith('https://a.example.vn/vaoluong?k=')
            && ma1.length === 24 && ma1 === maThat, `${link1} / ${maThat}`);
        const qrMan = await p.$eval('.ns-modal-content .ns-tk-qr svg path', (x) => x.getAttribute('d'));
        const dQR = (u, o) => p.evaluate(async ([u2, o2]) => (await import('/assets/ns/ns/lib/inthe.js')).veQR(u2, o2).match(/<path d="([^"]+)"/)[1], [u, o]);
        kiem('… QR TRÊN MÀN mã hoá đúng link đó (công nhân quét bằng điện thoại của mình là vào)', qrMan === await dQR(link1, 5));
        await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: GOCURL });
        await p.click('.ns-modal-content [data-tk-chep="0"]');
        await p.waitForSelector('.ns-modal-content [data-tk-chep="0"]:has-text("Đã chép")');
        kiem('… 📋 Sao chép link → bộ nhớ tạm đúng link (dán vào Zalo)', (await p.evaluate(() => navigator.clipboard.readText())) === link1);
        kiem('… máy không có bảng chia sẻ → nút Gửi qua Zalo KHÔNG hiện (kiểm hiển thị thật, không chỉ thuộc tính hidden)',
            !(await p.isVisible('.ns-modal-content [data-tk-chia="0"]')) && await p.evaluate(() => !navigator.share));
        await chup(p, 'hr-ket-qua-link');
        const [the] = await Promise.all([ctx.waitForEvent('page'), p.click('#tk-in')]);
        await the.waitForLoadState();
        const theTxt = gon(await the.textContent('body'));
        kiem('in thẻ: QR (SVG) + SĐT + mật khẩu + địa chỉ /phieuluong', !!(await the.$('svg.qr path'))
            && theTxt.includes('0901234567') && theTxt.includes(mk) && theTxt.includes('/phieuluong'), theTxt.slice(0, 300));
        const qr = await the.$eval('svg.qr path', (x) => x.getAttribute('d'));
        kiem('… QR trên thẻ = LINK ĐĂNG NHẬP (quét là vào), không phải địa chỉ trang', qr === await dQR(link1, 3)
            && qr !== await dQR('https://a.example.vn/phieuluong?the=HR-EMP-00003', 3));
        kiem('… thẻ hướng dẫn quét là vào + dặn giữ kỹ mã', theTxt.includes('quét mã → vào thẳng phiếu lương') && theTxt.includes('Mã QR là chìa khoá riêng'));
        kiem('… chữ in trên thẻ vẫn là địa chỉ ngắn để gõ tay (không in mã)', theTxt.includes('a.example.vn/phieuluong') && !theTxt.includes(ma1));
        if (SHOT) await the.screenshot({ path: join(SHOT, 'the-dang-nhap.png') });
        await the.close();
        await p.click('.ns-modal-content [data-ns-close]');

        // Công nhân bấm link (điện thoại của họ, chưa đăng nhập)
        const vao = (ma) => `${GOCURL}/vaoluong?k=${encodeURIComponent(ma)}`;
        // Trang /phieuluong dựng NS_CONTEXT từ PHIÊN ĐĂNG NHẬP ở server → "tài khoản + hồ sơ" của trang là phiên thật
        const phienCua = async (pg) => {
            await pg.waitForFunction(() => window.NS_CONTEXT && window.NS_CONTEXT.user);
            return pg.evaluate(() => `${window.NS_CONTEXT.user} ${window.NS_CONTEXT.employee}`);
        };
        {
            const cn = await moTrang(null);
            await cn.p.goto(vao(ma1), { waitUntil: 'domcontentloaded' });
            await cn.p.waitForURL(/\/phieuluong$/);
            kiem('công nhân bấm link → vào thẳng /phieuluong của CHÍNH mình (không gõ gì)', await phienCua(cn.p) === '0901234567@ns.local HR-EMP-00003');
            const g = (await goi()).filter((x) => x.method === 'ns.api.dang_nhap.vao');
            kiem('… đăng nhập bằng POST từ máy công nhân (mã trong thân request, không trên GET)', g.length === 1 && g[0].user === 'Guest' && g[0].args.k === ma1);
            await cn.p.goBack({ waitUntil: 'domcontentloaded' }).catch(() => null);
            kiem('… trang có mã bị THAY bằng trang phiếu lương (Back không quay lại link có mã)', !cn.p.url().includes('vaoluong'), cn.p.url());
            await cn.ctx.close();
        }
        {
            // Zalo / Messenger tự mở link để dựng ô xem trước: không chạy JS → KHÔNG được đăng nhập
            const ctxBot = await browser.newContext({ javaScriptEnabled: false });
            const bot = await ctxBot.newPage();
            const truoc = (await goi()).length;
            await bot.goto(vao(ma1), { waitUntil: 'domcontentloaded' });
            const tieuDe = await bot.title();
            kiem('máy xem trước link (không JS): không đăng nhập, không gọi API, tiêu đề chung chung', (await goi()).length === truoc
                && !(await ctxBot.cookies()).some((c) => c.name === 'sid' && c.value) && tieuDe === 'Xem phiếu lương'
                && !(await bot.content()).includes('Cường'), tieuDe);
            await ctxBot.close();
        }
        {
            // Phòng nhân sự bấm thử link trên máy mình (đang đăng nhập ql@x): phải HỎI, không đổi tài khoản ngay
            const hr = await moTrang('ql@x');
            await hr.p.goto(vao(ma1), { waitUntil: 'domcontentloaded' });
            await hr.p.waitForSelector('#vl-doi:not([hidden])');
            const hoi = gon(await hr.p.textContent('#vl-doi'));
            kiem('máy đang đăng nhập tài khoản KHÁC: hỏi trước, nói rõ hai tên; chưa đổi phiên', hoi.includes('Chị Quản Lý')
                && hoi.includes('Lê Văn Cường') && (await hr.ctx.cookies()).find((c) => c.name === 'sid').value === 'ql@x', hoi);
            const g = (await goi()).filter((x) => x.method === 'ns.api.dang_nhap.vao' && x.user === 'ql@x');
            kiem('… POST kèm CSRF của phiên đang mở (Frappe chặn POST thiếu CSRF)', g.length === 1 && g[0].csrf === 'csrf-test');
            await chup(hr.p, 'vaoluong-hoi-doi');
            await hr.p.click('#vl-dong-y');
            await hr.p.waitForURL(/\/phieuluong$/);
            kiem('… đồng ý → đăng xuất tài khoản cũ trên máy này, vào phiếu của chủ link', await phienCua(hr.p) === '0901234567@ns.local HR-EMP-00003'
                && (await hr.ctx.cookies()).find((c) => c.name === 'sid').value === '0901234567@ns.local');
            await hr.p.goto(vao('sai-ma-123'), { waitUntil: 'domcontentloaded' });
            await hr.p.waitForSelector('#vl-loi:not([hidden])');
            kiem('link sai / cũ → báo "không còn dùng được" + lối đăng nhập bằng mật khẩu (không có "Thử lại" vô ích)', gon(await hr.p.textContent('#vl-loi')).includes('không còn dùng được')
                && await hr.p.isVisible('#vl-loi a[href="/login?redirect-to=%2Fphieuluong"]') && !(await hr.p.isVisible('#vl-thu-lai')));
            await chup(hr.p, 'vaoluong-loi');
            await hr.ctx.close();
        }
        // HR: 🔗 Link đăng nhập ở dòng → đúng link cũ; 🔄 Đổi link → link cũ chết
        await p.waitForSelector('[data-tk-link="HR-EMP-00003"]');
        await p.click('[data-tk-link="HR-EMP-00003"]');
        await p.waitForSelector('.ns-modal-title:has-text("Link đăng nhập — Lê Văn Cường")');
        kiem('🔗 Link đăng nhập ở dòng: đúng link đã gửi (chép lại được, thẻ đã in vẫn dùng)', (await p.inputValue('.ns-modal-content .ns-tk-link-o')) === link1
            && gon(await p.textContent('.ns-modal-content')).includes('Đã dùng 2 lần'));
        await p.click('#tk-doi-link');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-modal-title:has-text("Link đăng nhập — Lê Văn Cường")');
        await p.waitForFunction((cu) => document.querySelector('.ns-modal-content .ns-tk-link-o')?.value !== cu, link1);
        const link2 = await p.inputValue('.ns-modal-content .ns-tk-link-o');
        {
            const cn = await moTrang(null);
            await cn.p.goto(vao(ma1), { waitUntil: 'domcontentloaded' });
            await cn.p.waitForSelector('#vl-loi:not([hidden])');
            kiem('🔄 Đổi link → link CŨ hết vào ngay', link2 !== link1 && gon(await cn.p.textContent('#vl-loi')).includes('không còn dùng được'));
            await cn.p.goto(vao(link2.split('?k=')[1]), { waitUntil: 'domcontentloaded' });
            await cn.p.waitForURL(/\/phieuluong$/);
            kiem('… link MỚI vào được', await phienCua(cn.p) === '0901234567@ns.local HR-EMP-00003');
            await cn.ctx.close();
        }
        await p.click('.ns-modal-content [data-ns-close]');
        await p.waitForSelector('[data-emp="HR-EMP-00003"] .ns-badge-success');
        kiem('danh sách tải lại: Cường đã có tài khoản', gon(await p.textContent('[data-emp="HR-EMP-00003"]')).includes('Đang dùng'));
        // Một người: nhập SĐT trong hộp thoại
        await p.click('[data-tk-tao="HR-EMP-00004"]');
        await p.fill('#tk-sdt', '0977 000 111');
        await p.click('#tk-ok');
        await p.waitForSelector('.ns-modal-title:has-text("Đã cấp tài khoản")');
        kiem('tạo một người bằng SĐT gõ tay', gon(await p.textContent('.ns-modal-content')).includes('0977000111'));
        await p.click('.ns-modal-content [data-ns-close]');
        await p.waitForSelector('[data-emp="HR-EMP-00004"] .ns-badge-success');
        // Cấp lại mật khẩu (tài khoản riêng của app)
        await p.click('[data-tk-caplai="HR-EMP-00004"]');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-modal-title:has-text("Đã cấp lại mật khẩu")');
        kiem('cấp lại mật khẩu: mật khẩu mới hiện để in thẻ', /^[A-Za-z2-9]{8}$/.test(gon(await p.textContent('.ns-tk-mk'))));
        await p.click('.ns-modal-content [data-ns-close]');
        kiem('không kéo ngang ở 390px', (await tranNgang(p)) <= 0);
        await chup(p, 'hr-tai-khoan');

        console.log('\n-- phòng nhân sự: bảng lương → Xem phiếu, hồ sơ → Công & lương --');
        await p.setViewportSize({ width: 360, height: 560 });   // bảng từng ngày cao hơn khung modal → phải cuộn
        await p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem]');
        await p.click('[data-xem="PL-2026-11-HR-EMP-00001"]');
        await p.waitForSelector('.ns-modal-content .ns-pl-ngay');
        await p.waitForTimeout(500);                             // modal trượt lên xong mới đo
        kiem('Xem phiếu từ bảng lương: modal có từng ngày + tên người',
            gon(await p.textContent('.ns-modal-content .ns-pl-dau')).includes('Nguyễn Thị An · HR-EMP-00001'));
        const m = await p.evaluate(() => { const c = document.querySelector('.ns-modal-content'); return c.scrollWidth - c.clientWidth; });
        kiem('modal phiếu vừa màn điện thoại (không kéo ngang)', m <= 0, String(m));
        const dinhM = await p.evaluate(() => {
            const c = document.querySelector('.ns-modal-content');
            const bang = c.querySelector('.ns-pl-ngay');
            const tren = () => c.getBoundingClientRect().top;
            c.scrollTop += bang.getBoundingClientRect().top - tren() + 200;   // đầu bảng đã trôi lên khỏi khung 200px
            const th = c.querySelector('.ns-pl-ngay thead th').getBoundingClientRect();
            return { th: Math.round(th.top - tren()), bang: Math.round(bang.getBoundingClientRect().top - tren()), cao: bang.offsetHeight, khung: c.clientHeight };
        });
        kiem('cuộn giữa bảng trong modal: đầu cột dính SÁT mép khung (không lộ dòng qua khe lề)', dinhM.bang < -150 && Math.abs(dinhM.th) <= 1, JSON.stringify(dinhM));
        kiem('modal có nút mở Desk để sửa / duyệt', !!(await p.$('.ns-modal-content a[href="/app/sx-phieu-luong/PL-2026-11-HR-EMP-00001"]')));
        await p.evaluate(() => { document.querySelector('.ns-modal-content').scrollTop = 0; });
        await p.click('.ns-modal-content [data-pl-den="2026-11-02"]');
        await choCuonXong(p, '.ns-modal-content');
        const toiM = await p.evaluate(() => {
            const c = document.querySelector('.ns-modal-content');
            const r = c.querySelector('[data-pl-ngay="2026-11-02"]').getBoundingClientRect();
            const th = c.querySelector('.ns-pl-ngay thead th').getBoundingClientRect();
            return { dong: Math.round(r.top), th: Math.round(th.bottom), day: Math.round(c.getBoundingClientRect().bottom), cuon: c.scrollTop };
        });
        kiem('modal: bấm ngày trên lịch → khung modal cuộn tới dòng 02/11, ngay dưới đầu cột dính', toiM.cuon > 0
            && toiM.dong >= toiM.th - 1 && toiM.dong <= toiM.th + 24 && toiM.dong < toiM.day, JSON.stringify(toiM));
        await chup(p, 'hr-modal-phieu');
        await p.click('.ns-modal-content [data-ns-close]');

        await p.goto(`${GOCURL}/ns#/nv/HR-EMP-00002?tab=luong&t=10&n=2026`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cl-body .ns-pl');
        await p.waitForSelector('#cl-tk .ns-badge');
        kiem('hồ sơ → Công & lương: phiếu dựng bằng component chung + In / Mở ERPNext',
            !!(await p.$('#cl-body .ns-pl-cc')) && !!(await p.$('#cl-body a[href="/inphieuluong?loai=nhat&names=PLC-0010&kho=a4"]')));
        kiem('… ô tài khoản: Đang dùng + Xem như công nhân', gon(await p.textContent('#cl-tk')).includes('Đang dùng')
            && !!(await p.$('#cl-tk a[href="/phieuluong?nv=HR-EMP-00002"]')));
        await ctx.close();
    }

    console.log('\n-- HR User (không phải quản lý) --');
    {
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/tai-khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('.ns-tk-row');
        kiem('xem được danh sách nhưng KHÔNG có nút tạo / cấp lại / khoá / gỡ', !(await p.$('[data-tk-tao],[data-tk-caplai],[data-tk-khoa],[data-tk-go],#tk-tao-chon')));
        kiem('desktop: thanh điều hướng có mục Tài khoản', !!(await p.$('.ns-desktop-nav a[href="#/tai-khoan"]')));
        await p.goto(`${GOCURL}/phieuluong?nv=HR-EMP-00001`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        const x = (await goi()).filter((g) => g.user === 'hr@x' && g.method.startsWith('ns.api.cong_nhan.'));
        kiem('xem như công nhân: thanh báo + gọi API kèm mã nhân viên', gon(await p.textContent('.ns-info-bar')).includes('xem như công nhân')
            && x.length && x.every((g) => g.args.employee === 'HR-EMP-00001'));
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('hr@x', { w: 360, h: 740 });
        await p.goto(`${GOCURL}/ns#/tai-khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('.ns-tk-row');
        kiem('điện thoại: thanh dưới vẫn 5 ô (Tài khoản vào từ menu 👤)', (await p.$$('.ns-bottom-nav .ns-nav-item')).length === 5);
        await p.click('#ns-acct');
        kiem('… menu 👤 có lối vào Tài khoản xem lương', !!(await p.$('.ns-acct-menu a[href="#/tai-khoan"]')));
        await ctx.close();
    }

    console.log('\n-- bảng lương tháng: nhập Ngày sản xuất, chọn dòng, In, Duyệt (quản trị viên) --');
    await seed();
    const db = async (dt, name) => (await fetch(`${GOCURL}/__test/db?dt=${encodeURIComponent(dt)}&name=${encodeURIComponent(name)}`)).json();
    const goiXL = async (m) => (await goi()).filter((x) => x.method === `ns.api.xu_ly_luong.${m}`);
    {
        const { ctx, p } = await moTrang('ql@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-nsx="PLC-0011"]');
        kiem('phiếu nháp chưa nhập ngày SX: ô nhập ngay trên dòng + thẻ Nháp đếm phiếu thiếu',
            (await p.inputValue('[data-nsx="PLC-0011"]')) === '' && gon(await p.textContent('#l-kpi-nsx')) === '1 phiếu chưa nhập ngày SX');
        await p.fill('[data-nsx="PLC-0011"]', '30');
        await p.press('[data-nsx="PLC-0011"]', 'Tab');
        await p.waitForFunction(() => document.querySelector('[data-nsx="PLC-0011"]')?.value === '30' && !document.querySelector('#l-kpi-nsx'));
        let g = await goiXL('ngay_san_xuat');
        kiem('gõ 30 ở dòng → ghi ĐÚNG phiếu đó (không hỏi lại), bảng tải lại, hết cảnh báo thiếu',
            g.length === 1 && JSON.stringify(g[0].args.names) === '["PLC-0011"]' && Number(g[0].args.ngay_sx) === 30
            && (await db('SalaryDay', 'PLC-0011')).ngaysanxuat === 30, JSON.stringify(g));
        await p.fill('[data-nsx="PLC-0011"]', '40');
        await p.press('[data-nsx="PLC-0011"]', 'Tab');
        await p.waitForSelector('.ns-toast.ns-warning');
        kiem('gõ số sai (40) → báo, trả lại số cũ, không gọi máy chủ', (await p.inputValue('[data-nsx="PLC-0011"]')) === '30'
            && (await goiXL('ngay_san_xuat')).length === 1);
        await p.fill('#l-nsx', '26');
        await p.uncheck('#l-nsx-trong');
        await p.click('#l-nsx-ap');
        await p.waitForSelector('.ns-modal-content [data-ok]');
        kiem('ô cả tháng: hỏi lại trước khi ghi, nói rõ bao nhiêu phiếu, loại lương',
            gon(await p.textContent('.ns-modal-content')).includes('Ghi Ngày sản xuất = 26 cho 1 phiếu nháp công nhật.'));
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForFunction(() => document.querySelector('[data-nsx="PLC-0011"]')?.value === '26');
        g = await goiXL('ngay_san_xuat');
        kiem('… ghi cho mọi phiếu NHÁP đang xem (phiếu đã duyệt không có ô nhập), kèm cờ chỉ-phiếu-trống',
            g.length === 2 && JSON.stringify(g[1].args.names) === '["PLC-0011"]' && Number(g[1].args.chi_trong) === 0
            && (await db('SalaryDay', 'PLC-0011')).ngaysanxuat === 26, JSON.stringify(g[1]));
        await p.check('[data-chon="PLC-0011"]');
        kiem('tick chọn 1 dòng → nút In / Duyệt đếm theo lựa chọn', gon(await p.textContent('#l-in')) === '🖨️ In 1 phiếu'
            && gon(await p.textContent('#l-duyet')) === '✅ Duyệt 1 phiếu nháp' && gon(await p.textContent('#l-chon-tt')).startsWith('Đã chọn 1 phiếu'));
        const [tab] = await Promise.all([ctx.waitForEvent('page'), p.click('#l-in')]);
        await tab.waitForLoadState('domcontentloaded');
        kiem('In → tab mới: trang in ĐÚNG phiếu đã chọn, tạm tính ghi rõ',
            tab.url() === `${GOCURL}/inphieuluong?loai=nhat&names=PLC-0011&kho=a4` && (await tab.$$('.phieu')).length === 1
            && gon(await tab.textContent('.phieu')).includes('TẠM TÍNH') && gon(await tab.innerText('.phieu .chi-so')).toLowerCase().includes('ngày sản xuất 26'),
            gon(await tab.innerText('.phieu .chi-so')));
        await chup(tab, 'in-phieu-luong-a4');
        await tab.click('#kho-a5');
        await tab.waitForURL(/kho=a5$/);
        kiem('… đổi khổ A5 ngay trên trang in (giữ phiếu)', (await tab.$$('.giay.a5 .phieu')).length === 1);
        await tab.close();
        await p.click('#l-duyet');
        await p.waitForSelector('.ns-modal-content [data-ok]');
        kiem('Duyệt: hỏi lại, nói rõ số phiếu + tổng thực nhận + không sửa được sau khi duyệt',
            gon(await p.textContent('.ns-modal-content')).includes('Duyệt 1 phiếu — tổng thực nhận 2.160.000 đ. Phiếu đã duyệt không sửa được nữa'));
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-toast.ns-error');
        kiem('máy chủ chưa tính lương công nhật (chưa migrate) → từ chối, phiếu vẫn nháp',
            gon(await p.textContent('.ns-toast.ns-error')).includes('chưa tính ở máy chủ') && (await db('SalaryDay', 'PLC-0011')).docstatus === 0);
        await fetch(`${GOCURL}/__test/conf?ns_tinh_lai_salaryday=1`);
        await p.click('[data-duyet="PLC-0011"]');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-toast.ns-success');
        await p.waitForFunction(() => !document.querySelector('[data-nsx="PLC-0011"]'));
        const dj = await db('SalaryDay', 'PLC-0011');
        kiem('Duyệt từng dòng → phiếu đã duyệt (Trạng thái "Đã duyệt"), dòng hết ô nhập / nút Duyệt',
            dj.docstatus === 1 && dj.status === 'Đã duyệt'
            && (await p.$$eval('.ns-toast.ns-success', (t) => t.map((x) => x.textContent))).some((x) => x.includes('Đã duyệt 1 phiếu'))
            && !(await p.$('[data-duyet="PLC-0011"]')), JSON.stringify({ ds: dj.docstatus, st: dj.status }));
        await fetch(`${GOCURL}/__test/conf?xoa=ns_tinh_lai_salaryday`);
        await chup(p, 'hr-bang-luong-quan-ly');
        await ctx.close();
    }
    console.log('\n-- bảng lương tháng: HUỶ DUYỆT ĐỂ SỬA từng phiếu / hàng loạt (quản trị viên, bắt nhập lý do) --');
    {
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=10&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem="PLC-0010"]');
        kiem('HR User: phiếu đã duyệt KHÔNG có nút Huỷ duyệt (dòng lẫn thanh công cụ)',
            !(await p.$('#l-huy-duyet')) && !(await p.$('[data-huy-duyet]')));
        await p.click('[data-xem="PLC-0010"]');
        await p.waitForSelector('.ns-modal-content .ns-pl');
        kiem('… mở xem phiếu cũng không có nút Huỷ duyệt để sửa', !(await p.$('[data-huy-duyet-phieu]')));
        await ctx.close();
    }
    {
        const tien = (x) => Number(x).toLocaleString('vi-VN');
        const { ctx, p } = await moTrang('ql@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-huy-duyet="PLC-0011"]');
        kiem('quản trị viên: dòng đã duyệt có nút ↩ Huỷ duyệt; nút hàng loạt TẮT khi chưa tick (không có lối "không chọn = tất cả")',
            (await p.isDisabled('#l-huy-duyet')) && gon(await p.textContent('#l-huy-duyet')) === '↩ Huỷ duyệt');
        await p.check('[data-chon="PLC-0011"]');
        kiem('tick dòng → nút hàng loạt đếm phiếu ĐÃ DUYỆT đã chọn', !(await p.isDisabled('#l-huy-duyet'))
            && gon(await p.textContent('#l-huy-duyet')) === '↩ Huỷ duyệt 1 phiếu đã chọn');
        const tn = (await db('SalaryDay', 'PLC-0011')).luongthucnhan;
        await p.click('#l-huy-duyet');
        await p.waitForSelector('#l-hd-lydo');
        const hop = gon(await p.textContent('.ns-modal-content'));
        kiem('hộp hỏi: số phiếu, tổng thực nhận, tên người + số phiếu, hậu quả (bản nháp -1, Tạm tính, báo kế toán, duyệt lại)',
            hop.includes('Huỷ duyệt 1 phiếu lương công nhật') && hop.includes(`Mở lại 1 phiếu ĐÃ DUYỆT để sửa — tổng thực nhận ${tien(tn)} đ.`)
            && hop.includes('Trần Văn Bình (PLC-0011)') && hop.includes('bản NHÁP') && hop.includes('-1') && hop.includes('Tạm tính')
            && hop.includes('báo kế toán trước') && hop.includes('Duyệt lại'), hop);
        kiem('… chưa nhập lý do → nút đỏ TẮT', await p.isDisabled('#l-hd-ok'));
        await p.fill('#l-hd-lydo', '  ab     c  ');
        kiem('… lý do quá ngắn (đếm sau khi gộp khoảng trắng: "ab c") → vẫn tắt', await p.isDisabled('#l-hd-ok'));
        await chup(p, 'hr-huy-duyet-hoi');
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForFunction(() => !document.querySelector('#l-hd-lydo'));
        kiem('bấm "Không huỷ" → không gọi máy chủ, phiếu vẫn đã duyệt',
            (await goiXL('huy_duyet')).length === 0 && (await db('SalaryDay', 'PLC-0011')).docstatus === 1);
        // máy chủ chưa tính lương công nhật (chưa migrate): từ chối, không huỷ dở
        await p.click('#l-huy-duyet');
        await p.fill('#l-hd-lydo', 'chấm nhầm công ngày 12');
        await p.click('#l-hd-ok');
        await p.waitForSelector('.ns-toast.ns-error');
        kiem('máy chủ chưa tính lương công nhật → từ chối, phiếu vẫn đã duyệt',
            (await p.$$eval('.ns-toast.ns-error', (t) => t.map((x) => x.textContent))).some((x) => x.includes('chưa tính ở máy chủ'))
            && (await db('SalaryDay', 'PLC-0011')).docstatus === 1);
        await fetch(`${GOCURL}/__test/conf?ns_tinh_lai_salaryday=1`);
        await p.click('#l-huy-duyet');
        await p.fill('#l-hd-lydo', '  chấm nhầm   công\nngày 12 ');
        kiem('lý do đủ dài → nút đỏ bật, ghi rõ số phiếu', !(await p.isDisabled('#l-hd-ok'))
            && gon(await p.textContent('#l-hd-ok')) === '↩ Huỷ duyệt 1 phiếu');
        await p.click('#l-hd-ok');
        await p.waitForSelector('#l-hd-kq');
        let g = await goiXL('huy_duyet');
        let cu = await db('SalaryDay', 'PLC-0011'); let moi = await db('SalaryDay', 'PLC-0011-1');
        kiem('huỷ duyệt hàng loạt (phiếu đã tick): gọi đúng loại + tên phiếu + lý do đã gộp khoảng trắng',
            g.length === 2 && g[1].args.loai === 'nhat' && JSON.stringify(g[1].args.names) === '["PLC-0011"]'
            && g[1].args.ly_do === 'chấm nhầm công ngày 12', JSON.stringify(g[1]));
        kiem('… phiếu cũ bị HUỶ (giữ làm vết), bản nháp PLC-0011-1 nối amended_from, Trạng thái "Dự thảo"',
            cu.docstatus === 2 && moi.docstatus === 0 && moi.amended_from === 'PLC-0011' && moi.status === 'Dự thảo'
            && moi.employee === 'HR-EMP-00002' && moi.month === 11, JSON.stringify({ cu: cu.docstatus, moi }).slice(0, 300));
        kiem('… bảng kết quả: số phiếu, tên bản nháp mới, việc làm tiếp của lương công nhật',
            gon(await p.textContent('#l-hd-kq')) === 'Đã huỷ duyệt 1 phiếu — giờ là bản nháp: PLC-0011-1.'
            && gon(await p.textContent('#l-hd-tiep')).includes('Chấm công') && gon(await p.textContent('#l-hd-tiep')).includes('Duyệt lại'));
        await chup(p, 'hr-huy-duyet-ket-qua');
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForSelector('[data-duyet="PLC-0011-1"]');
        kiem('… bảng tải lại: dòng là bản nháp mới (ô ngày SX giữ 26, nút Duyệt), hết nút Huỷ duyệt, lựa chọn cũ được bỏ',
            (await p.inputValue('[data-nsx="PLC-0011-1"]')) === '26' && !(await p.$('[data-huy-duyet]'))
            && (await p.isDisabled('#l-huy-duyet')) && gon(await p.textContent('#l-chon-tt')) === '');
        // duyệt lại rồi huỷ duyệt lần 2 bằng nút TRÊN DÒNG
        await p.click('[data-duyet="PLC-0011-1"]');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('[data-huy-duyet="PLC-0011-1"]');
        await p.click('[data-huy-duyet="PLC-0011-1"]');
        await p.waitForSelector('#l-hd-lydo');
        await p.fill('#l-hd-lydo', 'sửa tiền hỗ trợ');
        await p.click('#l-hd-ok');
        await p.waitForSelector('#l-hd-kq');
        g = await goiXL('huy_duyet');
        kiem('nút ↩ Huỷ duyệt trên dòng (không cần tick): đúng phiếu đó; bản sửa lần 2 tên PLC-0011-2',
            JSON.stringify(g[g.length - 1].args.names) === '["PLC-0011-1"]' && gon(await p.textContent('#l-hd-kq')).includes('PLC-0011-2')
            && (await db('SalaryDay', 'PLC-0011-1')).docstatus === 2 && (await db('SalaryDay', 'PLC-0011-2')).amended_from === 'PLC-0011-1');
        await p.click('.ns-modal-foot [data-ns-close]');
        // duyệt lại lần nữa rồi huỷ từ hộp XEM PHIẾU
        await p.waitForSelector('[data-duyet="PLC-0011-2"]');
        await p.click('[data-duyet="PLC-0011-2"]');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('[data-huy-duyet="PLC-0011-2"]');
        await p.click('[data-xem="PLC-0011-2"]');
        await p.waitForSelector('[data-huy-duyet-phieu]');
        kiem('hộp xem phiếu ĐÃ DUYỆT có nút ↩ Huỷ duyệt để sửa (không có nút Duyệt)', !(await p.$('[data-duyet-phieu]')));
        await p.click('[data-huy-duyet-phieu]');
        await p.waitForSelector('#l-hd-lydo');
        kiem('… bấm → hỏi lý do, nêu đúng người + phiếu', gon(await p.textContent('#l-hd-ds')) === 'Trần Văn Bình (PLC-0011-2)',
            gon(await p.textContent('#l-hd-ds')));
        await p.keyboard.press('Escape');
        await p.evaluate(() => { const x = document.querySelector('.ns-modal-head [data-ns-close]'); if (x) x.click(); });
        await p.waitForFunction(() => !document.querySelector('#l-hd-lydo'));
        kiem('… đóng hộp bằng ✕ → không huỷ gì', (await db('SalaryDay', 'PLC-0011-2')).docstatus === 1 && (await goiXL('huy_duyet')).length === g.length);
        await fetch(`${GOCURL}/__test/conf?xoa=ns_tinh_lai_salaryday`);

        // lương KHOÁN: tick cả bảng → huỷ duyệt hàng loạt
        await p.goto(`${GOCURL}/ns#/luong?t=10&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-huy-duyet="PL-2026-10-HR-EMP-00001"]');
        await p.check('[data-chon-het]');
        const soDuyet = (await p.$$('[data-huy-duyet]')).length;
        kiem('khoán: tick cả bảng → nút đếm đúng số phiếu đã duyệt', soDuyet >= 1
            && gon(await p.textContent('#l-huy-duyet')) === `↩ Huỷ duyệt ${soDuyet} phiếu đã chọn`, gon(await p.textContent('#l-huy-duyet')));
        await p.click('#l-huy-duyet');
        await p.fill('#l-hd-lydo', 'đổi giá bánh nướng <b>từ 01/10</b>');
        await p.click('#l-hd-ok');
        await p.waitForSelector('#l-hd-kq');
        const tiep = gon(await p.textContent('#l-hd-tiep'));
        cu = await db('SX Phieu Luong', 'PL-2026-10-HR-EMP-00001'); moi = await db('SX Phieu Luong', 'PL-2026-10-HR-EMP-00001-1');
        kiem('khoán: phiếu cũ huỷ, bản nháp …-1 giữ nguyên người / tháng / dòng phạt; kết quả chỉ cách sửa bên app sx (bảng ghi hộp, bảng đơn giá)',
            cu.docstatus === 2 && moi.docstatus === 0 && moi.amended_from === 'PL-2026-10-HR-EMP-00001' && moi.employee === 'HR-EMP-00001'
            && moi.thang === 10 && (moi.phat || []).length === 1 && tiep.includes('bảng ghi hộp') && tiep.includes('bảng đơn giá')
            && tiep.includes('Duyệt lại') && gon(await p.textContent('#l-hd-kq')).includes('PL-2026-10-HR-EMP-00001-1'), tiep);
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForSelector('[data-duyet="PL-2026-10-HR-EMP-00001-1"]');
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('ql@x', { w: 390, h: 800 });
        await p.goto(`${GOCURL}/ns#/luong?t=10&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-huy-duyet="PLC-0010"]');
        const t0 = await tranNgang(p);
        await p.check('[data-chon="PLC-0010"]');
        await p.click('#l-huy-duyet');
        await p.waitForSelector('#l-hd-lydo');
        const m = await p.evaluate(() => { const c = document.querySelector('.ns-modal-content'); return c.scrollWidth - c.clientWidth; });
        kiem('điện thoại 390px: màn bảng lương + hộp hỏi lý do không kéo ngang', t0 <= 0 && m <= 0 && (await tranNgang(p)) <= 0, JSON.stringify({ t0, m }));
        await chup(p, 'hr-huy-duyet-hoi-390');
        await ctx.close();
    }
    {
        // hai phiếu ĐÃ DUYỆT cùng một bảng (An + Thông, khoán T11): nút trên dòng chỉ đụng ĐÚNG dòng; tick lẫn nháp + đã duyệt
        await fetch(`${GOCURL}/__test/thong`);
        const A = 'PL-2026-11-HR-EMP-00001'; const T = 'PL-2026-11-HR-EMP-00078';
        const { ctx, p } = await moTrang('ql@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector(`[data-huy-duyet="${T}"]`);
        const truoc = (await goiXL('huy_duyet')).length;
        await p.click(`[data-huy-duyet="${T}"]`);
        await p.waitForSelector('#l-hd-lydo');
        kiem('bảng có 2 phiếu đã duyệt: nút ↩ trên dòng Thông chỉ hỏi ĐÚNG phiếu của Thông (không kéo theo phiếu của An)',
            (await p.$$('[data-huy-duyet]')).length === 2 && gon(await p.textContent('#l-hd-ds')) === `Đào Quang Thông (${T})`
            && gon(await p.textContent('.ns-modal-title')) === 'Huỷ duyệt 1 phiếu lương công khoán', gon(await p.textContent('#l-hd-ds')));
        await p.fill('#l-hd-lydo', 'ghi nhầm làm máy thành làm tay');
        await p.click('#l-hd-ok');
        await p.waitForSelector('#l-hd-kq');
        let g = await goiXL('huy_duyet');
        kiem('… máy chủ chỉ nhận phiếu của Thông; phiếu của An vẫn đã duyệt',
            g.length === truoc + 1 && JSON.stringify(g[g.length - 1].args.names) === JSON.stringify([T])
            && (await db('SX Phieu Luong', A)).docstatus === 1 && (await db('SX Phieu Luong', `${T}-1`)).docstatus === 0);
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForSelector(`[data-duyet="${T}-1"]`);
        await p.check('[data-chon-het]');
        kiem('tick cả bảng (1 nháp + 1 đã duyệt): nút Huỷ duyệt chỉ đếm phiếu ĐÃ DUYỆT, nút Duyệt chỉ đếm phiếu nháp',
            gon(await p.textContent('#l-huy-duyet')) === '↩ Huỷ duyệt 1 phiếu đã chọn'
            && gon(await p.textContent('#l-duyet')) === '✅ Duyệt 1 phiếu nháp' && gon(await p.textContent('#l-chon-tt')).startsWith('Đã chọn 2 phiếu'));
        await p.click('#l-huy-duyet');
        await p.waitForSelector('#l-hd-lydo');
        kiem('… hộp hỏi chỉ nêu phiếu đã duyệt (An), không nêu bản nháp của Thông',
            gon(await p.textContent('#l-hd-ds')) === `Nguyễn Thị An (${A})` && gon(await p.textContent('#l-hd-ok')) === '↩ Huỷ duyệt 1 phiếu');
        await p.fill('#l-hd-lydo', 'đổi giá từ 01/11');
        await p.click('#l-hd-ok');
        await p.waitForSelector('#l-hd-kq');
        g = await goiXL('huy_duyet');
        kiem('… chỉ gửi phiếu ĐÃ DUYỆT lên máy chủ (bản nháp đang tick không đi theo)',
            JSON.stringify(g[g.length - 1].args.names) === JSON.stringify([A]) && (await db('SX Phieu Luong', `${A}-1`)).docstatus === 0,
            JSON.stringify(g[g.length - 1].args.names));
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=12&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-nsx="PL-2026-12-HR-EMP-00001"]');
        kiem('HR User: nhập được ngày SX (cả phiếu khoán) nhưng KHÔNG có nút Duyệt',
            !(await p.$('#l-duyet')) && !(await p.$('[data-duyet]')) && !!(await p.$('[data-in="PL-2026-12-HR-EMP-00001"]')));
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('binh@x');
        const r = await p.goto(`${GOCURL}/inphieuluong?loai=nhat&names=PLC-0010`);
        kiem('công nhân mở trang in → 403 (không xem được phiếu của ai qua trang in)', r.status() === 403);
        const k = await moTrang(null);
        await k.p.goto(`${GOCURL}/inphieuluong?loai=nhat&names=PLC-0010`, { waitUntil: 'domcontentloaded' });
        kiem('… khách → về đăng nhập', k.p.url().startsWith(`${GOCURL}/login?redirect-to=`));
        await k.ctx.close();
        await ctx.close();
    }

    console.log('\n-- bảng lương KHOÁN: 💱 Tính lại giá theo bảng đơn giá — xem trước rồi mới ghi (quản trị viên, 08/12/2026) --');
    await seed();
    await fetch(`${GOCURL}/__test/thong`);
    {
        const A = 'PL-2026-11-HR-EMP-00001'; const T = 'PL-2026-11-HR-EMP-00078';
        const goiTG = async () => (await goi()).filter((x) => x.method === 'ns.api.xu_ly_luong.tinh_lai_gia');
        const hr = await moTrang('hr@x', { w: 1280, h: 900 });
        await hr.p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await hr.p.waitForSelector(`[data-xem="${T}"]`);
        kiem('HR User: KHÔNG có nút Tính lại giá', !(await hr.p.$('#l-tinh-gia')));
        await hr.ctx.close();

        const { ctx, p } = await moTrang('ql@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem="PLC-0078"]');
        kiem('quản trị viên, tab Công nhật: nút Tính lại giá ẨN (chỉ lương khoán có bảng đơn giá)', !(await p.isVisible('#l-tinh-gia')));
        await p.click('[data-loai="khoan"]');
        await p.waitForSelector(`[data-xem="${T}"]`);
        kiem('… sang tab Công khoán: nút hiện', await p.isVisible('#l-tinh-gia'));
        // bảng giá đổi: TP-SEN 1.200 (Thông đang ghi 1.000, An đang ghi đúng 1.200); TP-TT nay có giá; TP-LA mất giá
        await fetch(`${GOCURL}/__test/gia?TP-SEN=1200&TP-TT=700&TP-LA=-1`);
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-tom');
        let g = await goiTG();
        kiem('cả hai phiếu còn ĐÃ DUYỆT: không có gì để ghi (không có nút Ghi), nêu phiếu đã duyệt đang lệch giá + chỉ cách (Huỷ duyệt trước)',
            gon(await p.textContent('#l-tg-tom')) === 'Đã xét 0 phiếu nháp: giá trên phiếu đang khớp bảng đơn giá — không có gì để đổi.'
            && !(await p.$('#l-tg-ghi')) && gon(await p.textContent('#l-tg-duyet')).includes('1 phiếu ĐÃ DUYỆT đang lệch giá bảng')
            && gon(await p.textContent('#l-tg-duyet')).includes(`Đào Quang Thông (${T}, +160.000 đ)`) && gon(await p.textContent('#l-tg-duyet')).includes('Huỷ duyệt'),
            gon(await p.textContent('.ns-modal-body')));
        kiem('… không tick gì = gửi MỌI phiếu đang xem, ở chế độ xem trước (ghi 0)',
            g.length === 1 && JSON.stringify([...g[0].args.names].sort()) === JSON.stringify([A, T]) && Number(g[0].args.ghi) === 0, JSON.stringify(g));
        await p.click('.ns-modal-foot [data-ns-close]');
        // huỷ duyệt cả hai rồi tính lại
        await p.check('[data-chon-het]');
        await p.click('#l-huy-duyet');
        await p.fill('#l-hd-lydo', 'đổi giá bánh sen từ 01/11');
        await p.click('#l-hd-ok');
        await p.waitForSelector('#l-hd-kq');
        kiem('bảng kết quả huỷ duyệt (khoán) chỉ sang nút 💱 Tính lại giá khi đổi giá', gon(await p.textContent('#l-hd-tiep')).includes('💱 Tính lại giá'));
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForSelector(`[data-duyet="${T}-1"]`);
        const truoc = JSON.stringify(await db('SX Phieu Luong', `${T}-1`));
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-ghi');
        kiem('xem trước: tóm tắt số phiếu + tổng chênh thực nhận, nói rõ CHƯA ghi; nút Ghi nêu số phiếu',
            gon(await p.textContent('#l-tg-tom')) === 'Sẽ đổi giá trên 1 phiếu nháp — tổng thực nhận +160.000 đ. Chưa ghi gì — xem kỹ rồi bấm Ghi.'
            && gon(await p.textContent('#l-tg-ghi')) === '💾 Ghi giá mới cho 1 phiếu', gon(await p.textContent('#l-tg-tom')));
        kiem('… bảng mã hàng: mã · cách làm, giá đang ghi → giá bảng, số lượng, số phiếu, chênh',
            JSON.stringify(await p.$$eval('#l-tg-ma tbody tr td', (t) => t.map((x) => x.textContent.replace(/\s+/g, ' ').trim())))
            === JSON.stringify(['Bánh đậu xanh sen · Máy', '1.000', '1.200', '800', '1', '+160.000']));
        const ng = await p.$$eval(`#l-tg-nguoi tr[data-tg="${T}-1"] td`, (t) => t.map((x) => x.textContent.replace(/\s+/g, ' ').trim()));
        kiem('… bảng từng người: tên + số phiếu + mã đổi, lương SP / thực nhận cũ → mới, chênh; người không đổi giá (An) không có dòng',
            ng[0].includes('Đào Quang Thông') && ng[0].includes(`${T}-1`) && ng[0].includes('Bánh đậu xanh sen (Máy) 1.000 → 1.200')
            && JSON.stringify(ng.slice(1)) === JSON.stringify(['800.000', '960.000', '800.000', '960.000', '+160.000'])
            && (await p.$$('#l-tg-nguoi tbody tr')).length === 1, JSON.stringify(ng));
        kiem('… dòng 0 đồng đã có giá → chỉ sang Áp giá của app sx; mã bảng không còn giá → báo giữ nguyên (tên mã có thẻ HTML được thoát)',
            gon(await p.textContent('#l-tg-no')).includes('Bánh TT · Tay (5 sp)') && gon(await p.textContent('#l-tg-no')).includes('Áp giá')
            && gon(await p.textContent('#l-tg-mat')).includes('Bánh <i>lạ</i> — đang ghi 1.250 đ, 10 sp, 1 phiếu') && gon(await p.textContent('#l-tg-mat')).includes('Giữ nguyên giá đang ghi')
            && !(await p.$('#l-tg-mat i')), gon(await p.textContent('#l-tg-mat')));
        kiem('… xem trước KHÔNG ghi gì lên phiếu', JSON.stringify(await db('SX Phieu Luong', `${T}-1`)) === truoc);
        kiem('… máy tính: bảng từng người vừa khung — cột Chênh không bị khuất (ô tên + chú giải dài tự xuống dòng)',
            await p.$eval('#l-tg-nguoi', (t) => t.parentElement.scrollWidth <= t.parentElement.clientWidth + 1),
            await p.$eval('#l-tg-nguoi', (t) => `${t.parentElement.scrollWidth} > ${t.parentElement.clientWidth}`));
        await p.waitForTimeout(350);
        await chup(p, 'hr-tinh-lai-gia-xem-truoc');
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForFunction(() => !document.querySelector('#l-tg-tom'));
        g = await goiTG();
        kiem('bấm "Không ghi" → không có lượt ghi nào, phiếu y nguyên',
            g.every((x) => Number(x.args.ghi) === 0) && JSON.stringify(await db('SX Phieu Luong', `${T}-1`)) === truoc);
        // bảng giá đổi GIỮA lúc xem và lúc bấm Ghi → máy chủ dừng
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-ghi');
        await fetch(`${GOCURL}/__test/gia?TP-SEN=1300`);
        await p.click('#l-tg-ghi');
        await p.waitForSelector('.ns-toast.ns-error');
        g = await goiTG();
        kiem('bảng giá đổi sau khi xem: lượt ghi mang số ĐÃ XEM (160.000) → máy chủ từ chối, báo rõ, không ghi gì',
            Number(g[g.length - 1].args.ghi) === 1 && Number(g[g.length - 1].args.chenh) === 160000
            && (await p.$$eval('.ns-toast.ns-error', (t) => t.map((x) => x.textContent))).some((x) => x.includes('đã khác lúc xem trước'))
            && JSON.stringify(await db('SX Phieu Luong', `${T}-1`)) === truoc);
        // xem lại rồi ghi
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-ghi');
        kiem('xem lại: số mới theo bảng giá hiện tại — giờ CẢ HAI phiếu lệch (Thông +240.000, An +11.000 = +251.000)',
            gon(await p.textContent('#l-tg-tom')).startsWith('Sẽ đổi giá trên 2 phiếu nháp — tổng thực nhận +251.000 đ.')
            && gon(await p.textContent('#l-tg-ghi')) === '💾 Ghi giá mới cho 2 phiếu', gon(await p.textContent('#l-tg-tom')));
        await p.click('#l-tg-ghi');
        await p.waitForFunction(() => (document.querySelector('#l-tg-tom')?.textContent || '').includes('Đã ghi'));
        const sau = await db('SX Phieu Luong', `${T}-1`);
        g = await goiTG();
        kiem('Ghi: gửi đúng các phiếu đã xem + tổng chênh đã thấy; phiếu nhận giá mới, thực nhận 800.000 → 1.040.000',
            Number(g[g.length - 1].args.chenh) === 251000 && JSON.stringify([...g[g.length - 1].args.names].sort()) === JSON.stringify([`${A}-1`, `${T}-1`])
            && sau.chi_tiet[0].don_gia === 1300 && sau.luong_thuc_nhan === 1040000, JSON.stringify([g[g.length - 1].args, sau.chi_tiet, sau.luong_thuc_nhan]).slice(0, 600));
        kiem('… bảng kết quả: đã ghi mấy phiếu, tổng chênh, từng người; không còn nút Ghi',
            gon(await p.textContent('#l-tg-tom')) === 'Đã ghi giá mới cho 2 phiếu nháp — tổng thực nhận +251.000 đ.'
            && !!(await p.$(`#l-tg-nguoi tr[data-tg="${T}-1"]`)) && !!(await p.$(`#l-tg-nguoi tr[data-tg="${A}-1"]`)) && !(await p.$('#l-tg-ghi')),
            gon(await p.textContent('#l-tg-tom')));
        await chup(p, 'hr-tinh-lai-gia-ket-qua');
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForFunction((t) => (document.querySelector(`[data-xem="${t}"]`)?.closest('tr')?.textContent || '').includes('1.040.000'), `${T}-1`);
        kiem('… bảng lương tải lại: dòng Thông hiện thực nhận mới 1.040.000', true);
        await p.check(`[data-chon="${A}-1"]`);
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-tom');
        g = await goiTG();
        kiem('tick một phiếu → chỉ gửi phiếu đó; đã khớp giá thì báo không có gì để đổi',
            JSON.stringify(g[g.length - 1].args.names) === JSON.stringify([`${A}-1`])
            && gon(await p.textContent('#l-tg-tom')).startsWith('Đã xét 1 phiếu nháp: giá trên phiếu đang khớp bảng đơn giá'));
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.uncheck(`[data-chon="${A}-1"]`);
        // điện thoại
        await fetch(`${GOCURL}/__test/gia?TP-SEN=1400`);
        await p.setViewportSize({ width: 390, height: 800 });
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-ghi');
        const m = await p.evaluate(() => { const c = document.querySelector('.ns-modal-content'); return c.scrollWidth - c.clientWidth; });
        kiem('điện thoại 390px: hộp xem trước (hai bảng) không kéo ngang trang — bảng cuộn trong khung của nó', m <= 0 && (await tranNgang(p)) <= 0, String(m));
        await chup(p, 'hr-tinh-lai-gia-390');
        // một phiếu ghi hỏng giữa lượt (bên sx: savepoint lùi phiếu đó, phiếu khác vẫn ghi)
        await fetch(`${GOCURL}/__test/gia-hong?ten=${encodeURIComponent(`${A}-1`)}`);
        const anTruoc = JSON.stringify(await db('SX Phieu Luong', `${A}-1`));
        await p.click('#l-tg-ghi');
        await p.waitForFunction(() => (document.querySelector('#l-tg-tom')?.textContent || '').includes('Đã ghi'));
        kiem('một phiếu ghi hỏng: bảng kết quả CHỈ tính phiếu đã ghi thật (1 phiếu, +80.000) — không cộng phiếu lỗi vào số đã ghi',
            gon(await p.textContent('#l-tg-tom')) === 'Đã ghi giá mới cho 1 phiếu nháp — tổng thực nhận +80.000 đ.'
            && !!(await p.$(`#l-tg-nguoi tr[data-tg="${T}-1"]`)) && !(await p.$(`#l-tg-nguoi tr[data-tg="${A}-1"]`)),
            gon(await p.textContent('#l-tg-tom')));
        kiem('… phiếu lỗi được NÊU TÊN kèm lý do; phiếu đó trên máy chủ y nguyên',
            gon(await p.textContent('#l-tg-loi')).includes(`${A}-1`) && gon(await p.textContent('#l-tg-loi')).includes('phiếu hỏng lúc lưu')
            && JSON.stringify(await db('SX Phieu Luong', `${A}-1`)) === anTruoc);
        await ctx.close();
    }

    console.log('\n-- sx D248: công nhật được thêm vào bảng ghi hộp — hai phiếu một tháng (Đào Quang Thông) --');
    await seed();
    await fetch(`${GOCURL}/__test/thong`);
    const dongBh = (p, sel) => p.$eval(`${sel} .ns-pl-list-tru .ns-pl-row`, (r) => r.textContent.replace(/\s+/g, ' ').trim());
    {
        const { ctx, p } = await moTrang('thong@x');
        await p.goto(`${GOCURL}/phieuluong#2026-11`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('công nhân: tháng 11 có HAI phiếu — công nhật trước, công khoán sau',
            JSON.stringify(await p.$$eval('#cn-phieu .ns-pl', (o) => o.map((x) => x.dataset.pl)))
            === JSON.stringify(['PLC-0078', 'PL-2026-11-HR-EMP-00078']));
        kiem('… dòng tổng đầu trang: 2 phiếu (công nhật + công khoán), tổng thực nhận 5.955.000 + 800.000 = 6.755.000 đ',
            gon(await p.textContent('#cn-phieu .ns-cn-tong'))
            === 'Tháng này có 2 phiếu lương (công nhật + công khoán). Tổng thực nhận: 6.755.000 đ', gon(await p.textContent('#cn-phieu .ns-cn-tong')));
        kiem('… dòng tổng nằm TRÊN phiếu đầu tiên', await p.$eval('#cn-phieu', (o) => o.firstElementChild.classList.contains('ns-cn-tong')));
        kiem('… phiếu công nhật: bảo hiểm trừ 525.000 như mọi phiếu',
            /^Bảo hiểm xã hội − 525\.000 đ$/.test(await dongBh(p, '[data-pl="PLC-0078"]')), await dongBh(p, '[data-pl="PLC-0078"]'));
        const bhK = await dongBh(p, '[data-pl="PL-2026-11-HR-EMP-00078"]');
        kiem('… phiếu khoán: "Bảo hiểm xã hội 0 đ — Đã trừ 525.000 đ ở phiếu lương công nhật" (KHÔNG ghi "Tháng này không trừ")',
            bhK.includes('Đã trừ 525.000 đ ở phiếu lương công nhật') && bhK.includes('0 đ') && !bhK.includes('Tháng này không trừ'), bhK);
        kiem('… không tràn ngang màn 360px', (await tranNgang(p)) <= 0, String(await tranNgang(p)));
        await chup(p, 'cn-hai-phieu');
        await p.selectOption('#cn-chon', { label: 'Tạm tính T12/2026' });
        await p.waitForSelector('[data-pl="PL-2026-12-HR-EMP-00078"]');
        kiem('tháng 12 chỉ có phiếu khoán → KHÔNG có dòng tổng; bảo hiểm ghi "Trừ ở phiếu lương công nhật" (chưa có số, không bịa)',
            !(await p.$('#cn-phieu .ns-cn-tong')) && /^Bảo hiểm xã hội ?Trừ ở phiếu lương công nhật ?0 đ$/.test(await dongBh(p, '[data-pl="PL-2026-12-HR-EMP-00078"]')),
            await dongBh(p, '[data-pl="PL-2026-12-HR-EMP-00078"]'));
        kiem('… công nhân không thấy dòng nhắc dành cho phòng nhân sự', !gon(await p.textContent('#cn-phieu')).includes('kiểm lại trước khi duyệt'));
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('an@x');
        await p.goto(`${GOCURL}/phieuluong#2026-11`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('#cn-phieu .ns-pl');
        kiem('công khoán thường (An, một phiếu, bảo hiểm 0): không dòng tổng, vẫn "Tháng này không trừ"',
            !(await p.$('#cn-phieu .ns-cn-tong')) && /^Bảo hiểm xã hội ?Tháng này không trừ ?0 đ$/.test(await dongBh(p, '#cn-phieu')), await dongBh(p, '#cn-phieu'));
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=12&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem="PL-2026-12-HR-EMP-00078"]');
        kiem('bảng lương KHOÁN tháng 12 có Thông dù bộ phận là công nhật (theo phiếu, không theo bộ phận)', true);
        await p.click('[data-xem="PL-2026-12-HR-EMP-00078"]');
        await p.waitForSelector('.ns-modal-content [data-pl="PL-2026-12-HR-EMP-00078"]');
        const nhac = gon(await p.textContent('.ns-modal-content .ns-pl'));
        kiem('nhân sự xem phiếu khoán NHÁP tháng 12 (chưa có phiếu công nhật): nhắc đúng chỗ — "trừ ở phiếu lương công nhật, nhưng tháng này chưa có phiếu công nhật"',
            nhac.includes('Hồ sơ ghi trừ bảo hiểm 525.000 đ/tháng. Bảo hiểm của người này trừ ở phiếu lương công nhật, nhưng tháng này chưa có phiếu công nhật — kiểm lại trước khi duyệt.')
            && !nhac.includes('nhưng phiếu này chưa trừ'), nhac.slice(0, 500));
        await ctx.close();
    }
    {
        // Phiếu công nhật tháng 12 đã có và ĐÃ trừ → phiếu khoán nháp không còn báo động giả
        await fetch(`${GOCURL}/__test/thong?nhat12=525000`);
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=12&n=2026&loai=khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem="PL-2026-12-HR-EMP-00078"]');
        await p.click('[data-xem="PL-2026-12-HR-EMP-00078"]');
        await p.waitForSelector('.ns-modal-content [data-pl="PL-2026-12-HR-EMP-00078"]');
        const t = gon(await p.textContent('.ns-modal-content .ns-pl'));
        kiem('phiếu công nhật tháng 12 đã trừ 525.000 → phiếu khoán nháp KHÔNG nhắc bảo hiểm, ghi "Đã trừ 525.000 đ ở phiếu lương công nhật"',
            !t.includes('kiểm lại trước khi duyệt') && t.includes('Đã trừ 525.000 đ ở phiếu lương công nhật'), t.slice(0, 500));
        await p.click('.ns-modal-content [data-ns-close]');
        await fetch(`${GOCURL}/__test/thong?nhat12=0`);
        await p.reload({ waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem="PL-2026-12-HR-EMP-00078"]');
        await p.click('[data-xem="PL-2026-12-HR-EMP-00078"]');
        await p.waitForSelector('.ns-modal-content [data-pl="PL-2026-12-HR-EMP-00078"]');
        const t0 = gon(await p.textContent('.ns-modal-content .ns-pl'));
        kiem('phiếu công nhật tháng 12 có nhưng bảo hiểm 0 → nhắc "phiếu công nhật cũng chưa trừ"',
            t0.includes('nhưng tháng này phiếu công nhật cũng chưa trừ — kiểm lại trước khi duyệt.'), t0.slice(0, 500));
        await ctx.close();
    }
    {
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/inphieuluong?loai=khoan&names=PL-2026-11-HR-EMP-00078`, { waitUntil: 'domcontentloaded' });
        const tru = gon(await p.textContent('table.tru'));
        kiem('bản in phiếu khoán tháng 11: mục khấu trừ có dòng "Bảo hiểm xã hội — Đã trừ 525.000 đ ở phiếu lương công nhật — 0"',
            tru.includes('Bảo hiểm xã hội') && tru.includes('Đã trừ 525.000 đ ở phiếu lương công nhật') && !tru.includes('Không có khoản khấu trừ'), tru);
        await chup(p, 'in-khoan-cong-nhat');
        await ctx.close();
    }

    console.log('\n-- bản in phiếu KHOÁN (03/12/2026): đủ nội dung như công nhân xem trên web; từng ngày từng sản phẩm --');
    await seed();
    await fetch(`${GOCURL}/__test/dai`);
    // Số trang của bản in thật (Chromium in ra PDF, cỡ giấy + lề theo @page của trang)
    const soTrang = async (p) => ((await p.pdf({ printBackground: true, preferCSSPageSize: true })).toString('latin1')
        .match(/\/Type\s*\/Page(?![s\w])/g) || []).length;
    {
        // Công nhân An xem phiếu tháng 11 trên điện thoại — nguồn so sánh
        const cn = await moTrang('an@x');
        await cn.p.goto(`${GOCURL}/phieuluong#2026-11`, { waitUntil: 'domcontentloaded' });
        await cn.p.waitForSelector('#cn-phieu .ns-pl-ngay');
        const web = await bangNgay(cn.p, '#cn-phieu .ns-pl-ngay');
        // Hai danh sách đầu của thẻ phiếu lương: Thu nhập, Khấu trừ (danh sách sau là Thực nhận, Sản phẩm trong tháng)
        const khoan = await cn.p.$$eval('#cn-phieu .ns-pl-list', (ds) => ds.slice(0, 2).flatMap((d) => [...d.querySelectorAll('.ns-pl-row')]).map((r) => [
            r.querySelector('.ns-pl-row-ten').firstChild.textContent.trim(),
            (r.querySelector('.ns-pl-phu') || {}).textContent || '',
            r.querySelector('.ns-pl-row-so').textContent.replace(/[^\d]/g, '')]));
        const thang = await cn.p.$$eval('#cn-phieu .ns-pl-list', (ds) => [...ds[3].querySelectorAll('.ns-pl-row')].map((r) => [
            r.querySelector('.ns-pl-row-ten').firstChild.textContent.trim(), r.querySelector('.ns-pl-row-so').textContent.replace(/[^\d]/g, '')]));
        const oCoTien = (await oLich(cn.p)).filter((o) => o.nut).length;
        await cn.ctx.close();

        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/inphieuluong?loai=khoan&names=PL-2026-11-HR-EMP-00001`, { waitUntil: 'domcontentloaded' });
        const giay = await bangNgay(p, '.nct');
        kiem('bảng TỪNG NGÀY trên giấy = bảng Từng ngày công nhân thấy trên web, TỪNG Ô: 4 ngày, mỗi sản phẩm một dòng (tên · cách làm, số lượng, đơn giá, thành tiền), cộng ngày kèm phép tính',
            web.length === 4 && JSON.stringify(giay) === JSON.stringify(web), `web ${JSON.stringify(web)}\n      giấy ${JSON.stringify(giay)}`);
        const chu = gon(await p.innerText('.phieu')).toLowerCase();
        const thieu = khoan.filter(([ten, phu, tien]) => !chu.includes(ten.toLowerCase()) || (phu && !chu.includes(phu.toLowerCase()))
            || !chu.replace(/[^\d ]/g, '').includes(tien));
        kiem('mọi khoản thu nhập / khấu trừ công nhân thấy trên web (tên, lời giải thích, số tiền) đều có trên giấy — kể cả "Bảo hiểm xã hội 0 đ · Tháng này không trừ"',
            khoan.length === 6 && thieu.length === 0 && khoan.some(([ten, phu]) => ten === 'Bảo hiểm xã hội' && phu === 'Tháng này không trừ'),
            JSON.stringify(thieu.length ? thieu : khoan));
        const chuKe = gon(await p.innerText('.ke'));
        kiem('bản in KHÔNG còn lịch thu nhập (đã bỏ 08/12/2026) — lịch trên web vẫn có 4 ngày bấm được; thu nhập từng ngày đọc ở tờ bảng kê (15.437.500, 277.400)',
            !(await p.$('.lich')) && !gon(await p.innerText('body')).toUpperCase().includes('LỊCH THU NHẬP') && oCoTien === 4
            && chuKe.includes('15.437.500') && chuKe.includes('277.400'), chuKe.slice(0, 300));
        const bangThang = await p.$$eval('.ke .sp tbody tr', (rs) => rs.map((r) => [r.cells[1].firstChild.textContent.trim(), r.cells[5].textContent.replace(/[^\d]/g, '')]));
        kiem('bảng Sản phẩm trong tháng trên giấy = danh sách trên web (cùng mã, cùng thứ tự, cùng thành tiền)',
            thang.length === 6 && JSON.stringify(bangThang) === JSON.stringify(thang), `web ${JSON.stringify(thang)}\n      giấy ${JSON.stringify(bangThang)}`);
        kiem('đầu phiếu in địa chỉ công ty mới; sản phẩm chưa có giá được báo ở đầu phiếu và ngay tại dòng',
            gon(await p.textContent('.dau .ct')).includes('Đường An Lưu, Cụm công nghiệp Cẩm Thượng, phường Thành Đông, thành phố Hải Phòng')
            && gon(await p.textContent('.phieu .canh')).includes('1 dòng sản phẩm chưa có đơn giá')
            && gon(await p.textContent('.nct tr.chua-gia')).includes('⚠ chưa có giá'));
        kiem('tên sản phẩm có thẻ HTML in ra nguyên chữ, không thành thẻ (bảng ngày + bảng tháng)',
            (await p.$$('.nct td i, .sp td i')).length === 0 && gon(await p.textContent('.nct')).includes('Bánh <i>lạ</i>')
            && gon(await p.textContent('.sp')).includes('Bánh <i>lạ</i>'));
        kiem('tên sản phẩm rất dài xuống dòng TRONG cột của nó — hai cột không đè lên nhau, trang không tràn ngang',
            await p.evaluate(() => {
                const c = document.querySelector('.nct-cot').getBoundingClientRect();
                return [...document.querySelectorAll('.nct td')].every((td) => {
                    const r = td.getBoundingClientRect();
                    return r.left >= c.left - 1 && r.right <= c.right + 1 && td.scrollWidth <= td.clientWidth + 1;
                }) && document.documentElement.scrollWidth <= window.innerWidth;
            }));
        // Trang đầu = phiếu lương trọn vẹn: khối .phieu (tới hết chữ ký + chân trang) cao đúng một trang giấy trừ lề
        await p.emulateMedia({ media: 'print' });
        const caoPhieu = await p.$eval('.phieu', (e) => e.getBoundingClientRect().height * 25.4 / 96);
        const kyTrongPhieu = await p.$eval('.phieu', (e) => !!e.querySelector('.ky') && !e.querySelector('.nct, .sp'));
        await p.emulateMedia({ media: null });          // trả về mặc định — để 'screen' thì page.pdf() in theo CSS màn hình
        kiem('BỐ CỤC: phiếu lương (các khoản, thực nhận, lịch, chữ ký) vừa đúng MỘT trang A4; sản lượng ở tờ bảng kê kèm theo → 2 trang, không trang nào chỉ có chữ ký',
            Math.abs(caoPhieu - 277) < 0.6 && kyTrongPhieu && (await p.$$('.ke')).length === 1 && (await soTrang(p)) === 2,
            `${caoPhieu.toFixed(1)}mm, ${await soTrang(p)} trang`);
        await chup(p, 'in-khoan-day-du');

        await p.goto(`${GOCURL}/inphieuluong?loai=khoan&names=PL-2026-9-HR-EMP-00001`, { waitUntil: 'domcontentloaded' });
        const ngayIn = await p.$$eval('.nct tbody', (tb) => tb.map((t) => ({
            dau: t.rows[0].textContent.replace(/\s+/g, ' ').trim().slice(0, 5), dong: t.rows.length,
            cong: t.rows[t.rows.length - 1].cells[1].textContent.trim() })));
        const cot = await p.evaluate(() => getComputedStyle(document.querySelector('.nct-cot')).columnCount);
        const n = await soTrang(p);
        kiem('phiếu 26 ngày: in ĐỦ 26 ngày (01/09 → 26/09), mỗi ngày đủ dòng sản phẩm + cộng ngày; bảng hai cột; bảng kê dài tự sang trang chứ không cắt (phiếu 1 trang + bảng kê 2–3 trang)',
            ngayIn.length === 26 && ngayIn[0].dau === '01/09' && ngayIn[25].dau === '26/09' && ngayIn.every((x, i) => x.dong === 2 + 3 + ((i + 1) % 2) && x.cong)
            && cot === '2' && n >= 3 && n <= 4, `${ngayIn.length} ngày, ${cot} cột, ${n} trang`);
        kiem('mỗi ngày là một khối KHÔNG gãy qua cột / trang; đầu bảng (tên + tháng) là thead để trình duyệt lặp lại ở mỗi cột, mỗi trang',
            await p.evaluate(() => getComputedStyle(document.querySelector('.nct tbody')).breakInside === 'avoid'
                && getComputedStyle(document.querySelector('.muc')).breakAfter === 'avoid'
                && document.querySelector('.nct thead .ai').textContent.includes('Nguyễn Thị An · tháng 09/2026')));
        await chup(p, 'in-khoan-dai');

        await p.goto(`${GOCURL}/inphieuluong?loai=nhat&names=PLC-0010`, { waitUntil: 'domcontentloaded' });
        kiem('phiếu CÔNG NHẬT A4 vẫn đúng MỘT trang (lề chuyển sang @page — phiếu không được tràn sang trang trắng), mẫu cũ: không lịch, không bảng sản lượng ngày',
            (await soTrang(p)) === 1 && !(await p.$('.lich')) && !(await p.$('.nct')) && !!(await p.$('.ngay-3')), String(await soTrang(p)));
        await p.goto(`${GOCURL}/inphieuluong?loai=nhat&names=PLC-0010,PLC-0011&kho=a5`, { waitUntil: 'domcontentloaded' });
        kiem('khổ A5: hai phiếu công nhật vẫn nằm trên MỘT tờ A4', (await soTrang(p)) === 1, String(await soTrang(p)));
        await ctx.close();
    }

    console.log('\n-- người ĐÃ CÓ tài khoản phần mềm: gán xem lương phải gắn ĐÚNG tài khoản đó (báo lỗi 05/12/2026) --');
    await seed();
    await fetch(`${GOCURL}/__test/vp`);
    const dbTk = async (dt, name) => (await fetch(`${GOCURL}/__test/db?dt=${encodeURIComponent(dt)}&name=${encodeURIComponent(name)}`)).json();
    {
        // TÁI HIỆN: Thủ Quỹ đã được "gán xem lương" (một tài khoản công nhân tạo thêm theo SĐT) nhưng vẫn đăng nhập tài khoản quen dùng
        const tq = await moTrang('tq@cty.vn');
        await tq.p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await tq.p.waitForSelector('#cn-chua-gan');
        const txt = gon(await tq.p.textContent('#cn-chua-gan'));
        kiem('TÁI HIỆN: đã gán xem lương mà đăng nhập tài khoản quen dùng vẫn bị mời "đăng xuất để đăng nhập tài khoản công nhân" — màn báo nay chỉ rõ cách gỡ: nhờ quản lý GẮN TÀI KHOẢN ĐÃ CÓ',
            txt.includes('Đăng xuất để đăng nhập tài khoản công nhân') && txt.includes('Tài khoản này chưa được gắn để xem lương')
            && txt.includes('Vũ Thủ Quỹ') && txt.includes('tq@cty.vn') && txt.includes('gắn tài khoản đã có') && txt.includes('Đổi tài khoản'), txt);
        await tq.ctx.close();

        const { ctx, p } = await moTrang('ql@x', { w: 390, h: 800 });
        await p.goto(`${GOCURL}/ns#/tai-khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('.ns-tk-row');
        kiem('màn Tài khoản báo vàng: 1 người được cấp xem lương bằng tài khoản KHÁC tài khoản đang dùng',
            gon(await p.textContent('#tk-bao-lech')).includes('1 người được cấp xem lương bằng tài khoản KHÁC'));
        const lech = gon(await p.textContent('[data-emp="HR-EMP-00022"] .ns-tk-lech'));
        kiem('… dòng Thủ Quỹ nêu tài khoản đang dùng (tên + email) và nút Chuyển sang tài khoản này',
            lech.includes('Vũ Thủ Quỹ') && lech.includes('tq@cty.vn') && lech.includes('không xem được lương')
            && gon(await p.textContent('[data-tk-gan="HR-EMP-00022"]')) === 'Chuyển sang tài khoản này', lech);
        kiem('… dòng Kế Toán (chưa cấp, hồ sơ ghi sẵn tài khoản) gợi ý gắn tài khoản đó; người không có gì thì không gợi ý',
            gon(await p.textContent('[data-emp="HR-EMP-00021"] .ns-tk-goiy')).includes('Đã có tài khoản phần mềm: Lê Kế Toán (kt@cty.vn)')
            && !(await p.$('[data-emp="HR-EMP-00021"] .ns-tk-lech')) && !(await p.$('[data-emp="HR-EMP-00003"] .ns-tk-goiy'))
            && !(await p.$('[data-emp="HR-EMP-00001"] .ns-tk-goiy')));
        await p.click('#tk-xem-lech');
        await p.waitForFunction(() => document.querySelectorAll('.ns-tk-row').length === 1);
        kiem('… nút "Xem 1 người" lọc đúng người gắn lệch', !!(await p.$('.ns-tk-row[data-emp="HR-EMP-00022"]'))
            && (await p.$eval('[data-loc="lech"]', (b) => b.classList.contains('ns-active'))));
        kiem('… gợi ý nằm gọn trong dòng, không kéo ngang ở 390px', (await tranNgang(p)) <= 0);
        await chup(p, 'hr-tai-khoan-lech');

        // SỬA cho người đang kẹt: một nút, có hỏi lại tên chủ tài khoản
        await p.click('[data-tk-gan="HR-EMP-00022"]');
        await p.waitForSelector('#tk-hoi-gan');
        const hoi = gon(await p.textContent('#tk-hoi-gan'));
        kiem('Chuyển sang tài khoản này: hỏi lại, nêu tên chủ tài khoản + tài khoản sắp bị gỡ và khoá',
            hoi.includes('"Vũ Thủ Quỹ" (đăng nhập: tq@cty.vn)') && hoi.includes('Tài khoản đang gắn (0977777777) sẽ bị gỡ khỏi hồ sơ này và bị khoá')
            && hoi.includes('chỉ đồng ý khi đúng là cùng một người') && !(await p.$('.ns-modal-content [data-moi]')), hoi);
        kiem('… chưa đồng ý thì chưa đổi gì', (await dbTk('Employee', 'HR-EMP-00022')).ns_tai_khoan === '0977777777@ns.local');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-modal-title:has-text("Đã gắn tài khoản")');
        kiem('… đồng ý → gắn tài khoản quen dùng; kết quả ghi đăng nhập bằng email + mật khẩu đang dùng (không mật khẩu mới)',
            (await dbTk('Employee', 'HR-EMP-00022')).ns_tai_khoan === 'tq@cty.vn' && (await dbTk('User', '0977777777@ns.local')).enabled === 0
            && gon(await p.textContent('.ns-modal-content .ns-tk-meta')).includes('đăng nhập: tq@cty.vn')
            && gon(await p.textContent('#tk-kq-san')).includes('tài khoản + mật khẩu đang dùng') && !(await p.$('.ns-tk-mk')));
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForFunction(() => !document.querySelector('#tk-bao-lech'));
        kiem('… danh sách tải lại: hết báo vàng', !(await p.$('.ns-tk-lech')));
        const tq2 = await moTrang('tq@cty.vn');
        await tq2.p.goto(`${GOCURL}/phieuluong`, { waitUntil: 'domcontentloaded' });
        await tq2.p.waitForSelector('#cn-view');
        await tq2.p.waitForFunction(() => !document.querySelector('#cn-view .ns-skeleton'));
        const goiTq = (await goi()).filter((g) => g.user === 'tq@cty.vn' && g.method === 'ns.api.cong_nhan.cac_thang');
        kiem('SỬA XONG: Thủ Quỹ đăng nhập tài khoản quen dùng → vào thẳng trang phiếu lương của mình, hết màn "đăng xuất"',
            !(await tq2.p.$('#cn-chua-gan')) && goiTq.length >= 1 && goiTq.every((g) => !g.args.employee)
            && (await tq2.p.evaluate(() => window.NS_CONTEXT.employee)) === 'HR-EMP-00022'
            && gon(await tq2.p.textContent('.ns-cn-main')).includes('Chưa có phiếu lương nào'),
            gon(await tq2.p.textContent('.ns-cn-main')).slice(0, 200));
        const truocTq = (await goi()).length;
        await tq2.p.click('#cn-nap');
        await tq2.p.waitForFunction(() => document.querySelector('#cn-nap-luc').textContent.startsWith('Đã nạp'));
        kiem('… chưa có phiếu nào cũng có nút Nạp dữ liệu (chờ phòng lương lập phiếu rồi bấm): hỏi lại máy chủ, vẫn màn "Chưa có phiếu", vừa 360px',
            (await goi()).slice(truocTq).filter((g) => g.user === 'tq@cty.vn' && g.method === 'ns.api.cong_nhan.cac_thang').length === 1
            && gon(await tq2.p.textContent('.ns-cn-main')).includes('Chưa có phiếu lương nào') && (await tranNgang(tq2.p)) <= 0);
        await tq2.ctx.close();

        // Cấp MỚI cho người hồ sơ ghi sẵn tài khoản: bấm Tạo như mọi khi cũng không tạo trùng
        await p.click('[data-loc=""]');
        await p.waitForSelector('[data-tk-tao="HR-EMP-00021"]');
        await p.click('[data-tk-tao="HR-EMP-00021"]');
        await p.waitForSelector('#tk-sdt');
        kiem('hộp thoại Tạo tài khoản: nêu ngay người này đã có tài khoản phần mềm + nút Gắn tài khoản này; có ô tìm tài khoản sẵn có',
            gon(await p.textContent('.ns-tk-san')).includes('đã có tài khoản phần mềm: Lê Kế Toán (kt@cty.vn)')
            && !!(await p.$('.ns-tk-san [data-tk-chon="kt@cty.vn"]')) && !!(await p.$('#tk-tim')));
        await p.click('#tk-ok');                                    // quen tay: cứ bấm Tạo theo số điện thoại
        await p.waitForSelector('#tk-hoi-gan');
        kiem('quen tay bấm Tạo theo SĐT → KHÔNG tạo thêm tài khoản: hỏi gắn tài khoản sẵn có, còn lối "vẫn tạo mới"',
            gon(await p.textContent('.ns-modal-title')) === 'Người này đã có tài khoản phần mềm'
            && gon(await p.textContent('#tk-hoi-gan')).includes('"Lê Kế Toán" (đăng nhập: kt@cty.vn)')
            && !!(await p.$('.ns-modal-content [data-moi]')) && (await dbTk('User', '0955555555@ns.local')) === null
            && !(await dbTk('Employee', 'HR-EMP-00021')).ns_tai_khoan);
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-modal-title:has-text("Đã gắn tài khoản")');
        kiem('… đồng ý → gắn kt@cty.vn, không sinh tài khoản 0955555555',
            (await dbTk('Employee', 'HR-EMP-00021')).ns_tai_khoan === 'kt@cty.vn' && (await dbTk('User', '0955555555@ns.local')) === null);
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForSelector('[data-emp="HR-EMP-00021"] .ns-badge-success');
        kiem('… dòng Kế Toán: Đang dùng · kt@cty.vn · dùng chung; có nút ⇄ Đổi tài khoản, hết gợi ý',
            gon(await p.textContent('[data-emp="HR-EMP-00021"] .ns-tk-acc')).includes('kt@cty.vn')
            && gon(await p.textContent('[data-emp="HR-EMP-00021"] .ns-tk-acc')).includes('dùng chung')
            && !!(await p.$('[data-tk-doi="HR-EMP-00021"]')) && !(await p.$('[data-emp="HR-EMP-00021"] .ns-tk-goiy')));

        // Hồ sơ không ghi gì: tìm tài khoản theo tên rồi gắn
        await p.click('[data-tk-tao="HR-EMP-00023"]');
        await p.waitForSelector('#tk-tim');
        kiem('hồ sơ không ghi tài khoản nào → không có ô gợi ý', !(await p.$('.ns-tk-san')));
        await p.fill('#tk-tim', 'kế toán');
        await p.waitForSelector('.ns-tk-kq-dong');
        kiem('tìm tài khoản sẵn có: tài khoản đang gắn hồ sơ khác hiện rõ của ai và KHÔNG có nút Gắn',
            gon(await p.textContent('.ns-tk-kq-dong')).includes('đang gắn hồ sơ Lê Kế Toán') && !(await p.$('.ns-tk-kq [data-tk-chon]')));
        await p.fill('#tk-tim', 'văn thư');
        await p.waitForSelector('.ns-tk-kq [data-tk-chon="vt@cty.vn"]');
        kiem('… gõ tên ra đúng tài khoản (tên, email đăng nhập, nhãn Desk)',
            (await p.$$('.ns-tk-kq-dong')).length === 1 && gon(await p.textContent('.ns-tk-kq-dong')).includes('Đỗ Thị Văn Thư')
            && gon(await p.textContent('.ns-tk-kq-dong')).includes('đăng nhập: vt@cty.vn') && gon(await p.textContent('.ns-tk-kq-dong')).includes('Desk'));
        kiem('… danh sách kết quả không kéo ngang hộp thoại ở 390px', (await tranNgang(p)) <= 0
            && await p.$eval('.ns-modal-content', (m) => m.scrollWidth <= m.clientWidth + 1));
        await chup(p, 'hr-tai-khoan-tim');
        await p.click('.ns-tk-kq [data-tk-chon="vt@cty.vn"]');
        await p.waitForSelector('#tk-hoi-gan');
        kiem('chọn tài khoản → vẫn hỏi lại tên chủ tài khoản, chưa gắn', gon(await p.textContent('.ns-modal-title')) === 'Gắn tài khoản sẵn có'
            && gon(await p.textContent('#tk-hoi-gan')).includes('"Đỗ Thị Văn Thư" (đăng nhập: vt@cty.vn)')
            && !(await dbTk('Employee', 'HR-EMP-00023')).ns_tai_khoan);
        await p.click('.ns-modal-foot [data-ns-close]');
        await p.waitForFunction(() => !document.querySelector('.ns-modal-content'));
        kiem('… bấm Huỷ → không gắn', !(await dbTk('Employee', 'HR-EMP-00023')).ns_tai_khoan);
        await p.click('[data-tk-tao="HR-EMP-00023"]');
        await p.fill('#tk-tim', 'vt@cty');
        await p.click('.ns-tk-kq [data-tk-chon="vt@cty.vn"]');
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForSelector('.ns-modal-title:has-text("Đã gắn tài khoản")');
        kiem('… đồng ý → gắn vt@cty.vn', (await dbTk('Employee', 'HR-EMP-00023')).ns_tai_khoan === 'vt@cty.vn');
        await p.click('.ns-modal-foot [data-ns-close]');

        // ⇄ Đổi tài khoản: hồ sơ đã có tài khoản → chỉ chọn tài khoản sẵn có (không có ô tạo theo SĐT)
        await p.waitForSelector('[data-tk-doi="HR-EMP-00004"], [data-tk-doi="HR-EMP-00001"]');
        await p.click('[data-tk-doi="HR-EMP-00001"]');
        await p.waitForSelector('#tk-tim');
        kiem('⇄ Đổi tài khoản: hộp thoại chỉ để chọn tài khoản sẵn có, nêu tài khoản đang gắn',
            gon(await p.textContent('.ns-modal-title')) === 'Đổi sang tài khoản sẵn có' && !(await p.$('#tk-sdt')) && !(await p.$('#tk-ok'))
            && gon(await p.textContent('.ns-modal-body')).includes('đang gắn: 0912345678'));
        await p.fill('#tk-tim', 'thị an');
        await p.waitForSelector('.ns-tk-kq-dong');
        kiem('… tài khoản đang gắn chính hồ sơ này không có nút Gắn', gon(await p.textContent('.ns-tk-kq-dong')).includes('đang gắn hồ sơ này')
            && !(await p.$('.ns-tk-kq [data-tk-chon]')));
        await p.click('.ns-modal-foot [data-ns-close]');
        await ctx.close();
    }
    {
        await seed();
        await fetch(`${GOCURL}/__test/vp`);
        const { ctx, p } = await moTrang('hr@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/tai-khoan`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('.ns-tk-lech');
        kiem('HR User (không phải quản lý): thấy cảnh báo gắn lệch nhưng KHÔNG có nút gắn / đổi',
            !(await p.$('[data-tk-gan],[data-tk-doi],[data-tk-tao]')) && !!(await p.$('#tk-bao-lech')));
        await ctx.close();
        const ql = await moTrang('ql@x', { w: 1280, h: 900 });
        await ql.p.goto(`${GOCURL}/ns#/nv/HR-EMP-00022?tab=luong`, { waitUntil: 'domcontentloaded' });
        await ql.p.waitForSelector('#cl-tk .ns-tk-lech');
        kiem('hồ sơ → Công & lương: ô tài khoản cũng cảnh báo gắn lệch + nút Chuyển sang tài khoản này',
            gon(await ql.p.textContent('#cl-tk .ns-tk-lech')).includes('tq@cty.vn') && !!(await ql.p.$('#cl-tk [data-tk-gan="HR-EMP-00022"]')));
        await ql.ctx.close();
    }
    console.log('\n-- bảng lương tháng: 🔍 tìm theo tên / mã nhân viên ngay trên bảng (08/12/2026) --');
    await seed();
    await fetch(`${GOCURL}/__test/thong`);
    {
        const BA = ['Phạm Không Số', 'Trần Văn Bình', 'Đào Quang Thông'];
        const AN12 = 'PL-2026-12-HR-EMP-00001'; const TH12 = 'PL-2026-12-HR-EMP-00078';
        const ten = (pg) => pg.$$eval('#l-body tbody tr', (tr) => tr.map((r) => r.cells[2].querySelector('a').textContent.trim()));
        // fill() bắn sự kiện input → bảng vẽ lại ngay; chờ thêm một nhịp cho paged gắn xong sự kiện của các ô tick / nút
        const go = async (pg, chu) => { await pg.fill('#l-q', chu); await pg.evaluate(() => new Promise((r) => setTimeout(r, 0))); };
        const goiBang = async () => (await goi()).filter((x) => x.method === 'ns.api.luong.bang').length;
        const so = (pg, sel) => pg.$$eval(`#l-body ${sel} td.ns-num`, (td) => td.map((x) => x.textContent.trim() || '0'));
        const bang = (a) => JSON.stringify(a);
        const { ctx, p } = await moTrang('ql@x', { w: 1280, h: 900 });
        await p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await p.waitForSelector('[data-xem="PLC-0078"]');
        kiem('mở bảng: có ô tìm (trống, có gợi ý), đủ 3 người, chưa có dòng "Tìm …"',
            (await p.inputValue('#l-q')) === '' && (await p.getAttribute('#l-q', 'placeholder')) === 'Tìm tên / mã nhân viên'
            && bang(await ten(p)) === bang(BA) && !(await p.isVisible('#l-tim-tt')), bang(await ten(p)));
        const hang = await p.evaluate(() => ['#l-q', '#l-bp', '#l-tt', '#l-xlsx'].map((x) => Math.round(document.querySelector(x).getBoundingClientRect().top + document.querySelector(x).getBoundingClientRect().height / 2)));
        kiem('màn rộng 1280px: ô tìm + lọc bộ phận + lọc trạng thái + Xuất Excel nằm CHUNG một hàng (thêm ô tìm không đẩy bảng xuống)',
            Math.max(...hang) - Math.min(...hang) <= 3, bang(hang));
        const kpi0 = gon(await p.textContent('#l-kpi')); const n0 = await goiBang(); const tong0 = await so(p, 'tfoot');
        await go(p, 'thong');
        kiem('gõ "thong" (không dấu, chữ thường) → chỉ còn Đào Quang Thông', bang(await ten(p)) === bang(['Đào Quang Thông']), bang(await ten(p)));
        kiem('… dòng báo ngay trên bảng: tìm gì, mấy / mấy người, có lối bỏ tìm',
            gon(await p.textContent('#l-tim-tt')) === 'Tìm “thong”: 1 / 3 người · ✕ Bỏ tìm' && await p.isVisible('#l-tim-xoa'), gon(await p.textContent('#l-tim-tt')));
        const tong1 = await so(p, 'tfoot');
        kiem('… dòng TỔNG cộng ĐÚNG các dòng tìm thấy (= số của riêng Thông, khác tổng cả bảng)',
            gon(await p.textContent('#l-body tfoot .ns-sticky')) === 'TỔNG (1)' && bang(tong1) === bang(await so(p, 'tbody tr'))
            && bang(tong1) !== bang(tong0) && tong1.some((x) => x !== '0'), bang(tong1));
        kiem('… nút hàng loạt chỉ đếm phiếu tìm thấy: In 1 phiếu; Duyệt 0 phiếu nháp → TẮT (phiếu nháp của Bình đang ẩn không bị đụng)',
            gon(await p.textContent('#l-in')) === '🖨️ In 1 phiếu' && gon(await p.textContent('#l-duyet')) === '✅ Duyệt 0 phiếu nháp'
            && await p.isDisabled('#l-duyet'), gon(await p.textContent('#l-duyet')));
        kiem('… thẻ số liệu phía trên vẫn là CẢ THÁNG (không đổi theo ô tìm); gõ tìm không gọi máy chủ; địa chỉ nhớ chữ đang tìm',
            gon(await p.textContent('#l-kpi')) === kpi0 && (await goiBang()) === n0 && new URL(p.url()).hash.endsWith('&q=thong'), p.url());
        {
            const [tab] = await Promise.all([ctx.waitForEvent('page'), p.click('#l-in')]);
            kiem('… bấm In khi không tick: chỉ in phiếu tìm thấy', tab.url() === `${GOCURL}/inphieuluong?loai=nhat&names=PLC-0078&kho=a4`, tab.url());
            await tab.close();
        }
        const ra = {};
        for (const chu of ['THÔNG', 'Đào', 'dao  quang', '  bình ', 'Tran van', '00002', 'hr-emp-00078', 'ô', 'quang dao']) { await go(p, chu); ra[chu] = (await ten(p)).join('+'); }
        kiem('có dấu / chữ hoa / thừa khoảng trắng / một phần tên / mã nhân viên đều ra đúng người; gõ ngược thứ tự tên thì không',
            bang(ra) === bang({ 'THÔNG': 'Đào Quang Thông', 'Đào': 'Đào Quang Thông', 'dao  quang': 'Đào Quang Thông', '  bình ': 'Trần Văn Bình',
                'Tran van': 'Trần Văn Bình', '00002': 'Trần Văn Bình', 'hr-emp-00078': 'Đào Quang Thông', 'ô': 'Phạm Không Số+Đào Quang Thông', 'quang dao': '' }), bang(ra));
        await go(p, 'xyz');
        kiem('không ai khớp: nói rõ đang tìm gì trong mấy người (không phải bảng trống); In 0 phiếu → tắt',
            gon(await p.textContent('#l-body .ns-empty-title')) === 'Không có nhân viên nào khớp “xyz” trong 3 người đang xem'
            && gon(await p.textContent('#l-tim-tt')).startsWith('Tìm “xyz”: 0 / 3 người') && await p.isDisabled('#l-in'), gon(await p.textContent('#l-body')));
        await p.click('#l-tim-xoa');
        kiem('bấm ✕ Bỏ tìm → đủ 3 người, ô tìm trống + con trỏ về ô tìm, địa chỉ hết q, dòng "Tìm …" ẩn, TỔNG về cả bảng',
            bang(await ten(p)) === bang(BA) && (await p.inputValue('#l-q')) === '' && (await p.evaluate(() => document.activeElement.id)) === 'l-q'
            && !p.url().includes('q=') && !(await p.isVisible('#l-tim-tt')) && bang(await so(p, 'tfoot')) === bang(tong0), p.url());
        await p.click('#l-q');
        await p.keyboard.type('bình', { delay: 40 });
        kiem('gõ từng phím: ô tìm giữ con trỏ và đủ chữ (bảng vẽ lại không dựng lại ô tìm)',
            (await p.inputValue('#l-q')) === 'bình' && (await p.evaluate(() => document.activeElement.id)) === 'l-q' && bang(await ten(p)) === bang(['Trần Văn Bình']));
        await go(p, '<img src=x onerror="window.nsXss=1">');
        await p.waitForTimeout(150);
        kiem('gõ mã HTML vào ô tìm: hiện nguyên văn, không chạy',
            (await p.evaluate(() => window.nsXss)) === undefined && !(await p.$('#l-tim-tt img, #l-body img'))
            && gon(await p.textContent('#l-tim-tt')).includes('<img src=x') && gon(await p.textContent('#l-body .ns-empty-title')).includes('<img src=x'));

        // tick + tìm: tick của dòng bị ẩn thì bỏ — nút hàng loạt chỉ tác động phiếu đang thấy
        await go(p, '');
        await p.check('[data-chon="PLC-0011"]'); await p.check('[data-chon="PLC-0078"]');
        kiem('tick Bình + Thông → Đã chọn 2 phiếu', gon(await p.textContent('#l-chon-tt')).startsWith('Đã chọn 2 phiếu') && gon(await p.textContent('#l-in')) === '🖨️ In 2 phiếu');
        await go(p, 'binh');
        kiem('… rồi tìm "binh": chỉ còn 1 phiếu được chọn (dòng Thông ẩn → tick của Thông bỏ), In 1 phiếu, Duyệt 1 phiếu nháp',
            gon(await p.textContent('#l-chon-tt')).startsWith('Đã chọn 1 phiếu') && gon(await p.textContent('#l-in')) === '🖨️ In 1 phiếu'
            && gon(await p.textContent('#l-duyet')) === '✅ Duyệt 1 phiếu nháp' && await p.isChecked('[data-chon="PLC-0011"]'));
        await p.click('#l-duyet');
        await p.waitForSelector('.ns-modal-content [data-ok]');
        kiem('… Duyệt khi đang tìm: hỏi lại đúng 1 phiếu của Bình', gon(await p.textContent('.ns-modal-content')).includes('Duyệt 1 phiếu — tổng thực nhận 2.160.000 đ.'),
            gon(await p.textContent('.ns-modal-content')));
        await p.click('.ns-modal-content [data-ns-close]');
        await go(p, '');
        kiem('… bỏ tìm: Thông hiện lại nhưng KHÔNG còn tick (không có phiếu "được chọn ngầm")',
            !(await p.isChecked('[data-chon="PLC-0078"]')) && await p.isChecked('[data-chon="PLC-0011"]') && gon(await p.textContent('#l-chon-tt')).startsWith('Đã chọn 1 phiếu'));
        await p.uncheck('[data-chon="PLC-0011"]');

        // tìm + lọc trạng thái + đổi tab + tải lại trang
        await go(p, 'thong');
        await p.selectOption('#l-tt', 'nhap');
        kiem('tìm "thong" + lọc Nháp: phiếu của Thông đã duyệt → không khớp, nói rõ "trong 1 người đang xem" (chỉ Bình là nháp)',
            gon(await p.textContent('#l-body .ns-empty-title')) === 'Không có nhân viên nào khớp “thong” trong 1 người đang xem', gon(await p.textContent('#l-body')));
        await p.selectOption('#l-tt', '');
        kiem('… bỏ lọc trạng thái: ô tìm vẫn giữ → lại 1 dòng Thông', bang(await ten(p)) === bang(['Đào Quang Thông']) && (await p.inputValue('#l-q')) === 'thong');
        await p.click('[data-loai="khoan"]');
        await p.waitForSelector('[data-xem="PL-2026-11-HR-EMP-00078"]');
        kiem('sang tab Công khoán: ô tìm giữ nguyên, bảng khoán cũng chỉ còn Thông (1 / 3 người)',
            (await p.inputValue('#l-q')) === 'thong' && bang(await ten(p)) === bang(['Đào Quang Thông']) && gon(await p.textContent('#l-tim-tt')).startsWith('Tìm “thong”: 1 / 3 người')
            && !(await p.$('[data-xem="PL-2026-11-HR-EMP-00001"]')), bang(await ten(p)));
        await p.check('[data-chon="PL-2026-11-HR-EMP-00078"]');
        kiem('… Huỷ duyệt vẫn chỉ theo dòng được tick trong các dòng tìm thấy', gon(await p.textContent('#l-huy-duyet')) === '↩ Huỷ duyệt 1 phiếu đã chọn');
        await p.goto(`${GOCURL}/ns#/luong?t=12&n=2026&loai=khoan&q=${encodeURIComponent('Thị An')}`, { waitUntil: 'domcontentloaded' });
        await p.reload({ waitUntil: 'domcontentloaded' });
        await p.waitForSelector(`[data-xem="${AN12}"]`);
        kiem('mở lại bằng địa chỉ có q (tải lại trang): ô tìm điền sẵn, bảng đã lọc',
            (await p.inputValue('#l-q')) === 'Thị An' && bang(await ten(p)) === bang(['Nguyễn Thị An']) && !(await p.$(`[data-xem="${TH12}"]`)), bang(await ten(p)));
        kiem('… tháng 12 khoán có 2 phiếu nháp nhưng đang tìm An → Duyệt 1 phiếu nháp', gon(await p.textContent('#l-duyet')) === '✅ Duyệt 1 phiếu nháp');
        const goiXLt = async (m) => (await goi()).filter((x) => x.method === `ns.api.xu_ly_luong.${m}`);
        const tg0 = (await goiXLt('tinh_lai_gia')).length;
        await p.click('#l-tinh-gia');
        await p.waitForSelector('#l-tg-tom');
        let g = await goiXLt('tinh_lai_gia');
        kiem('… 💱 Tính lại giá không tick: chỉ gửi phiếu tìm thấy (của An)', g.length === tg0 + 1 && bang(g[g.length - 1].args.names) === bang([AN12]), bang(g[g.length - 1]));
        await p.click('.ns-modal-content [data-ns-close]');
        const ns0 = (await goiXLt('ngay_san_xuat')).length;
        const dbTh = async () => (await (await fetch(`${GOCURL}/__test/db?dt=${encodeURIComponent('SX Phieu Luong')}&name=${TH12}`)).json()).ngay_san_xuat;
        const thTruoc = await dbTh();
        await p.fill('#l-nsx', '25');
        await p.uncheck('#l-nsx-trong');
        await p.click('#l-nsx-ap');
        await p.waitForSelector('.ns-modal-content [data-ok]');
        kiem('… "Ghi cho phiếu nháp đang xem": hỏi lại đúng 1 phiếu', gon(await p.textContent('.ns-modal-content')).includes('Ghi Ngày sản xuất = 25 cho 1 phiếu nháp'), gon(await p.textContent('.ns-modal-content')));
        await p.click('.ns-modal-content [data-ok]');
        await p.waitForFunction((n) => document.querySelector(`[data-nsx="${n}"]`)?.value === '25', AN12);
        g = await goiXLt('ngay_san_xuat');
        kiem('… chỉ ghi phiếu của An; phiếu nháp của Thông (đang ẩn) giữ nguyên ngày SX cũ',
            g.length === ns0 + 1 && bang(g[g.length - 1].args.names) === bang([AN12]) && Number(thTruoc) !== 25 && (await dbTh()) === thTruoc, bang({ g: g[g.length - 1], thTruoc, thSau: await dbTh() }));
        kiem('… bảng tải lại sau khi ghi: vẫn đang lọc theo ô tìm', (await p.inputValue('#l-q')) === 'Thị An' && bang(await ten(p)) === bang(['Nguyễn Thị An']));
        await chup(p, 'hr-bang-luong-tim');
        await ctx.close();

        // HR User (không phải quản trị viên) + màn điện thoại 360px
        const hr = await moTrang('hr@x', { w: 360, h: 740 });
        await hr.p.goto(`${GOCURL}/ns#/luong?t=11&n=2026&loai=nhat`, { waitUntil: 'domcontentloaded' });
        await hr.p.waitForSelector('[data-xem="PLC-0078"]');
        await go(hr.p, 'thông');
        const o = await hr.p.$eval('#l-q', (x) => { const r = x.getBoundingClientRect(); return { rong: Math.round(r.width), trai: Math.round(r.left), phai: Math.round(r.right) }; });
        kiem('HR User trên điện thoại 360px: tìm được, không có nút Duyệt, ô tìm nằm trọn màn (rộng ≥ 280px), trang không kéo ngang',
            bang(await ten(hr.p)) === bang(['Đào Quang Thông']) && !(await hr.p.$('#l-duyet')) && gon(await hr.p.textContent('#l-in')) === '🖨️ In 1 phiếu'
            && o.rong >= 280 && o.trai >= 0 && o.phai <= 360 && (await tranNgang(hr.p)) <= 0, bang({ o, tran: await tranNgang(hr.p) }));
        await chup(hr.p, 'hr-bang-luong-tim-360');
        await hr.p.setViewportSize({ width: 600, height: 800 });
        const r6 = await hr.p.evaluate(() => ['#l-q', '#l-bp'].map((x) => Math.round(document.querySelector(x).getBoundingClientRect().width)));
        kiem('màn hẹp 600px: ô tìm rộng bằng ô lọc bên dưới (không bị bó 340px lệch hàng)', Math.abs(r6[0] - r6[1]) <= 2 && r6[0] > 500, bang(r6));
        // màn Tài khoản xem lương dùng chung hàm bỏ dấu (chuyển về lib/format.js) — vẫn tìm được
        await hr.p.setViewportSize({ width: 1280, height: 900 });
        await hr.p.goto(`${GOCURL}/ns#/tai-khoan`, { waitUntil: 'domcontentloaded' });
        await hr.p.waitForSelector('[data-emp="HR-EMP-00002"]');
        await hr.p.fill('#tk-q', 'BINH');
        await hr.p.waitForFunction(() => document.querySelectorAll('#tk-body [data-emp]').length === 1);
        kiem('màn Tài khoản xem lương: ô tìm vẫn chạy sau khi dùng chung hàm bỏ dấu',
            bang(await hr.p.$$eval('#tk-body [data-emp]', (x) => x.map((y) => y.dataset.emp))) === bang(['HR-EMP-00002']));
        await hr.ctx.close();
    }
    await seed();
} catch (e) {
    hong += 1;
    console.log(`  HỎNG kịch bản dừng giữa chừng: ${e.message.split('\n')[0]}`);
} finally {
    await browser.close();
    srv.kill();
}
kiem('không lỗi JS / HTTP 5xx trên trang', loiTrang.length === 0, loiTrang.join(' | '));
if (hong && srvLog.includes('Traceback')) console.log(srvLog.slice(-3000));
console.log(hong ? `GIAODIEN: ${hong} HỎNG` : 'GIAODIEN-OK');
process.exit(hong ? 1 : 0);
