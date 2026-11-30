frappe.ui.form.on("SalaryDay", "validate", function(frm, doctype, name) {
  var bangchamcong = cur_frm.doc.chamcong;
  var phatphat = cur_frm.doc.bangghiloiphat;
  var ngaypos = new Date(cur_frm.doc.ngay);
  var thangpos = ngaypos.getMonth() + 1;
  var nampos = ngaypos.getFullYear();
  cur_frm.set_value("month", thangpos);
  cur_frm.set_value("year", nampos);
  var congngay = 0;
  var lamthemgio = 0;
  var anchinh = 0;
  var anthem = 0;
  var conglamthem = 0;
  var congchunhat=0;
      var congbd=0;

 if (bangchamcong && bangchamcong.length === 0) {
    return; // Bỏ qua các phép tính nếu bảng con trống
  }
  for (var rowItem of bangchamcong) {
    var checkcn = new Date(rowItem.ngaycc);
    var cn = checkcn.getDay();
    var laNgay1Thang1 = checkcn.getDate() === 1 && checkcn.getMonth() === 0;

    congbd+=Math.floor(rowItem.congngay);
    if (cn === 0 || laNgay1Thang1) {
      conglamthem += rowItem.congngay;
      congchunhat+=rowItem.congngay;
    } else {
      congngay += rowItem.congngay;
    }
    lamthemgio += rowItem.themgio;
    anchinh += rowItem.congngay === 1 ? 1 : 0;
    anthem += rowItem.themgio > 3 ? 1 : 0;
  }
  var tienphat = 0;
if (phatphat && phatphat.length > 0) {
  for (var rowIt of phatphat) {
    rowIt.thanhtienphat = rowIt.soluong * rowIt.giatien;
    tienphat += rowIt.thanhtienphat;
  
}
  // Thực hiện các phép tính khác liên quan đến tienphat
  // ...
} 

  var chuyencan = 0;

  if ((congngay < cur_frm.doc.ngaysanxuat && congngay+congchunhat > 25)||(congngay>cur_frm.doc.ngaysanxuat)) {
    chuyencan = 200000;
  }

  if (congngay+congchunhat >= cur_frm.doc.ngaysanxuat-0.5) {
    chuyencan = 200000;
  }

  if (cur_frm.doc.ngaysanxuat > 29 && cur_frm.doc.ngaysanxuat - congngay - congchunhat < 1) {
    if(thangpos>10||thangpos===1) {chuyencan = 1000000;} else {chuyencan=300000;}
  }

  var hotrongaycong = 0;

  if ((cur_frm.doc.ngaysanxuat < 22) && (cur_frm.doc.ngaysanxuat - congngay < 1)&&(congngay+conglamthem<22)) {
      if (cur_frm.doc.ngaysanxuat-congngay==0.5){hotrongaycong=(22-congngay-conglamthem-0.5)*70000;} else {
    hotrongaycong = (22 - congngay-conglamthem) * 70000;}
  }

  if (cur_frm.doc.ancatoi == 1) {
    anthem = 0;
  }
  var tienanca=0;
if (cur_frm.doc.department=="Bình Dương - HGC") {
    tienanca=congbd*20000;
    congngay=congngay+conglamthem+lamthemgio/8;
    conglamthem=0;
    lamthemgio=0;
    hotrongaycong=0;
    chuyencan=0;
}
else {tienanca=anchinh*20000+anthem*10000;}
  var luongngaycong = (cur_frm.doc.luongcoban / 26) * congngay;
  var luonglamthem = (cur_frm.doc.luongcoban / 26) * (conglamthem + lamthemgio / 8) * 1.2;
  var tongkhautru = cur_frm.doc.baohiem + tienphat;
 if (cur_frm.doc.employee=="HR-EMP-00035"){tienanca=0; chuyencan=0;}
  if (cur_frm.doc.employee=="HR-EMP-00045"){luonglamthem= (cur_frm.doc.luongcoban / 26) * (conglamthem + lamthemgio / 8.5) * 1.2;}

 if (thangpos==2){hotrongaycong=0;}
 

  if (cur_frm.doc.tinhthuongthamnien == 1) {
    var employeeCode = cur_frm.doc.employee; // Mã nhân viên

    // Tính tháng thứ 3 và 2 tháng liền trước
    var previousMonth1 = thangpos - 1;
    var previousYear1 = nampos;
    if (previousMonth1 < 1) {
      previousMonth1 += 12;
      previousYear1 -= 1;
    }
    var previousMonth2 = thangpos - 2;
    var previousYear2 = nampos;
    if (previousMonth2 < 1) {
      previousMonth2 += 12;
      previousYear2 -= 1;
    }

    frappe.call({
      method: 'frappe.client.get_value',
      args: {
        doctype: 'SalaryDay', // Tên của doctype phiếu lương
        filters: {
          employee: employeeCode,
          month: previousMonth1,
          year: previousYear1
        },
        fieldname: ['congngay']
      },
      callback: function(response1) {
        if (response1.message) {
          var congngayThang1 = response1.message.congngay;

          frappe.call({
            method: 'frappe.client.get_value',
            args: {
              doctype: 'SalaryDay',
              filters: {
                employee: employeeCode,
                month: previousMonth2,
                year: previousYear2
              },
              fieldname: ['congngay']
            },
            callback: function(response2) {
              if (response2.message) {
                var congngayThang2 = response2.message.congngay;

                // Tính toán thưởng
                var luongNgayCong3 = (cur_frm.doc.luongcoban / 26) * congngay;
                var luongNgayCongThang1 = (cur_frm.doc.luongcoban / 26) * congngayThang1;
                var luongNgayCongThang2 = (cur_frm.doc.luongcoban / 26) * congngayThang2;

                var thuong = (luongNgayCong3 + luongNgayCongThang1 + luongNgayCongThang2) * 0.05;

                // Cập nhật giá trị thưởng vào phiếu lương
                cur_frm.set_value("thamnienthangnay", luongNgayCong3*0.05);
                cur_frm.set_value("thamnienthangtruoc", luongNgayCongThang1*0.05);
                cur_frm.set_value("thamnienthangtruocnua", luongNgayCongThang2*0.05);

                cur_frm.set_value("thuongthamnien", thuong);
              }
            }
          });
        }
      }
    });
  }
  else {
      cur_frm.set_value("thamnienthangnay", 0);
                cur_frm.set_value("thamnienthangtruoc", 0);
                cur_frm.set_value("thamnienthangtruocnua", 0);
                cur_frm.set_value("thuongthamnien", 0);
  }
   cur_frm.set_value("luongngaycong", luongngaycong);
  cur_frm.set_value("congngay", congngay);
   if (cur_frm.doc.employee=="HR-EMP-00035"){cur_frm.set_value("lamthem", conglamthem + lamthemgio / 8.5);} else {cur_frm.set_value("lamthem", conglamthem + lamthemgio / 8);}

  cur_frm.set_value("luonglamthem", luonglamthem);
  cur_frm.set_value("anca", tienanca);
  cur_frm.set_value("tongkhautru", tongkhautru);
  cur_frm.set_value("hotrongaycong", hotrongaycong);
  cur_frm.set_value("tienphat", tienphat);
  cur_frm.set_value("chuyencan", chuyencan);
  var tongtien = luongngaycong + luonglamthem + tienanca + chuyencan + hotrongaycong +cur_frm.doc.hotro + cur_frm.doc.thuongkhac + cur_frm.doc.thuongthamnien;
  cur_frm.set_value("tongtien", tongtien);
  cur_frm.set_value("luongthucnhan", tongtien - tongkhautru);
});
