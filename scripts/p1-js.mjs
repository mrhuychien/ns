// Chạy NGUYÊN Client Script SalaryDay của site (scripts/fixtures/salaryday-client-script.js — chép từ Desk, người dùng
// gửi 30/11/2026) trên phiếu giả, mô phỏng Desk để scripts/test-p1.py so với ns.salaryday.tinh_lai:
//   · cur_frm.set_value gán ngay vào doc (như frappe.model.set_value);
//   · frappe.call (frappe.client.get_value tra `congngay` tháng trước) trả về SAU khi validate chạy xong — nên tổng
//     tiền lần Lưu 1 chưa gồm thâm niên; người dùng bấm Lưu lần 2 mới đủ (đúng như trên Desk);
//   · không có phiếu tháng đó → message = {} (frappe.client.get_value, as_dict mặc định).
// stdin: [{doc, cong_cu: {"<employee>|<tháng>|<năm>": congngay}}]   stdout: [{lan1, lan2}] (doc sau mỗi lần Lưu, qua JSON
// như lúc gửi lên máy chủ — NaN thành null).
// Chạy: node scripts/p1-js.mjs < vao.json   (test-p1.py gọi sẵn; đặt TZ=Asia/Ho_Chi_Minh như trình duyệt ở xưởng)
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('./fixtures/salaryday-client-script.js', import.meta.url), 'utf8');
const vao = JSON.parse(readFileSync(0, 'utf8'));
let validate = null;
let congCu = {};
const hangCho = [];
const frappe = {
    ui: { form: { on: (dt, ev, fn) => { if (dt === 'SalaryDay' && ev === 'validate') validate = fn; } } },
    call: ({ method, args, callback }) => {
        if (method !== 'frappe.client.get_value') throw new Error(`frappe.call lạ: ${method}`);
        const f = args.filters;
        const v = congCu[`${f.employee}|${f.month}|${f.year}`];
        hangCho.push(() => callback({ message: v === undefined ? {} : { congngay: v } }));
    },
};
const curFrm = { doc: null, set_value(f, v) { this.doc[f] = v; } };
new Function('frappe', 'cur_frm', src)(frappe, curFrm);
if (!validate) throw new Error('Client Script không đăng ký validate cho SalaryDay');

function luu(doc) {
    curFrm.doc = doc;
    validate(curFrm, 'SalaryDay', doc.name);
    while (hangCho.length) hangCho.shift()();           // phản hồi tra cứu về sau khi validate đã chạy xong
    return JSON.parse(JSON.stringify(doc));             // như lúc gửi lên máy chủ: NaN → null
}

const ra = vao.map(({ doc, cong_cu: cc }) => {
    congCu = cc || {};
    const d = JSON.parse(JSON.stringify(doc));
    const lan1 = luu(d);
    return { lan1, lan2: luu(d) };
});
process.stdout.write(JSON.stringify(ra));
