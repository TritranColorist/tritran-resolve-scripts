# Kiểm chứng kỹ thuật

Test ngày 30/12/2026 trên DaVinci Resolve Studio 21.1.1, Windows 11, trong project tạm. Media gồm BRAW, ARRIRAW mẫu và clip tự tạo. Đây là kết quả trên một máy, không phải cam kết cho mọi cấu hình.

| Script | Kết quả |
|---|---|
| Safe Render | PASS |
| Grade / Deliver | PASS, có 2 lưu ý ở phần Magic Mask |
| Timeline Diff | PASS các ca bên dưới, xem thêm giới hạn |
| Client Still Pack | PASS |

## Grade / Deliver và Magic Mask

Cách đo: render ra rồi so mask với cùng lần track đó render ở Full. IoU 1.000 nghĩa là hai mask trùng khít.

**Track ở GRADE, render ở DELIVER**

| Ca | Kết quả |
|---|---|
| BRAW 49 khung, Half và Quarter | 49/49 khung đúng |
| Optimized Media (Half), proxy tạo thật | 49/49 khung đúng |
| BRAW 1235 khung (khoảng 51 giây) | 1235/1235 khung đúng |
| 2 mask cùng lúc | 1235/1235 khung đúng |
| Đóng mở lại project, tắt hẳn Resolve rồi mở lại | Đúng, không lệch pixel |
| Đổi Render Cache None, User, Smart bằng menu khi đang GRADE | Mask vẫn còn |
| Delete Render Cache > All khi đang GRADE | Mask vẫn còn |
| Render bằng nút trên trang Deliver | Đúng |
| ARRIRAW 1 khung, mask tạo ở Half | Đúng |

**Render thẳng khi còn ở GRADE (không nên làm)**

| Media | Kết quả |
|---|---|
| BRAW | File ra mất mask. Về DELIVER render lại thì đúng |
| ARRIRAW 1 khung | File ra mất mask, về DELIVER **vẫn mất** cho tới khi bấm track lại (lặp lại 2 lần) |

## Safe Render

| Ca | Kết quả |
|---|---|
| Đang Half, 2 job (ProRes và TIFF) có Magic Mask | Xong 2/2, 49/49 khung còn mask, setting trả về Half |
| Đang Quarter, 1 job cố tình cho lỗi và 1 job ARRIRAW | Báo NOT COMPLETE đúng job lỗi, job kia vẫn xong, setting trả về Quarter |
| File đích đã tồn tại | Cảnh báo đúng 2 file |
| Job đã render rồi | Không render lại |

## Timeline Diff

Các ca dưới đây chạy trên bản đang phát hành (có bắt speed ramp).

| Ca | Kết quả |
|---|---|
| So timeline với chính nó (speed đổi, V2, ảnh tĩnh, image sequence, compound, speed ramp) | Toàn bộ UNCHANGED |
| Xoá 1 shot | REMOVED 1 |
| Đảo thứ tự, chuyển shot từ V2 xuống V1 | Liệt kê ở MOVED |
| Speed 50%, 200%, đảo ngược, freeze | TRIMMED 4/4 |
| Thêm ảnh tĩnh và image sequence | NEW 2 |
| Trim image sequence 6 khung | TRIMMED |
| Trim đầu shot 10 khung | TRIMMED |
| Cùng tên file, Start TC, số khung nhưng nằm thư mục khác | UNCHANGED, ghi ở mục CONFIRM |
| Speed ramp nhập từ FCPXML so với không ramp, ramp nhanh so với ramp chậm | TRIMMED, ghi "speed ramp / retime differs" |
| Speed ramp tạo tay trên Edit page so với không ramp | TRIMMED, ghi speed 100% > 71.34% (speed ramp) |
| Timeline có transition, timeline 23.976 | Đọc được đường retime của mọi clip |
| Không xuất được FCPXML (giả lập) | Liệt kê ở SPEED RAMP NOT CHECKED |
| Tag màu và marker, bấm 2 lần | Không nhân đôi marker, không đè marker có sẵn |
| 300 clip so với 300 clip | 3.5 giây |

## Client Still Pack

| Ca | Kết quả |
|---|---|
| Chụp theo source, scene, color group, marker | PASS |
| Tách theo color group (3 nhóm: album, thư mục, contact sheet riêng) | PASS |
| Chỉ 1 group, chỉ clip chưa vào group | PASS |
| PNG, JPG 3840x2160 | PASS |
| Máy không có Pillow | Vẫn xuất still, báo không có contact sheet |
| Tên thư mục trùng | Tạo thư mục mới (2), (3) |
| File .drx | Không còn file nào trong thư mục xuất |
| Media offline, track tắt, clip tắt | Bị bỏ qua, media offline có ghi lý do |
| Sau khi chạy | Trả lại đúng page và vị trí playhead |

## Giới hạn đã biết

**Timeline Diff**

- Lệch 1 khung được coi là không đổi (chừa chỗ cho sai số làm tròn của EDL/XML).
- Không so title, generator, transition, transform, Fusion, grade, và nội dung bên trong compound clip.
- Gộp shot thành compound sau khi grade: compound được báo là mới, các shot gốc là bị bỏ.
- Shot dùng lặp lại (cùng nguồn, cùng In/Out) được báo UNCHANGED.
- Thêm transition vào một shot có thể làm shot đó bị báo TRIMMED.
- MOVED tính theo thứ tự thời gian chung của mọi video track, nên timeline nhiều track có thể liệt kê nhiều hơn số shot thực sự bị kéo đi.
- Clip retime nhập từ XML thường thành compound, không có đường dẫn file. Nếu Start TC của file gốc không khớp, shot có thể bị báo là mới (suy luận, chưa thử).

**Magic Mask**

- Lỡ render khi còn ở GRADE thì render lại ở DELIVER. Riêng ARRIRAW, trong lần test này phải track lại mask.
- Từng thấy mất tracking khi đổi Render Cache qua API với R3D. Thử lại bằng menu với BRAW thì không mất.

## Chưa kiểm

- Mac, bản Resolve khác 21.1.1, máy mới cài từ đầu.
- XML/AAF thật từ Premiere hoặc Final Cut.
- Ô "Use proxy media" / "Use optimized media" trong Render Settings.
- Safe Render khi project có sẵn Optimized Media hoặc proxy.
- ARRIRAW clip dài (mới thử 1 khung).
- R3D (ngoài quan sát về Render Cache ở trên).
