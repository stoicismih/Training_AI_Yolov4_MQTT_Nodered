USE parking;

-- Danh sách xe và nhân viên
SELECT * FROM vehicles;

-- Các lượt xe vào
SELECT ma, bien_so, loai_xe, ten_nhan_vien, gio_vao, trang_thai
FROM checkin;