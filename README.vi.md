# TriTran Scripts cho DaVinci Resolve

*[Read in English → README.md](README.md)*

3 script nhỏ để bớt mấy việc tay dễ quên lúc grade và giao file. Giao diện script bằng tiếng Anh.

## ⬇️ [Tải TriTran_Resolve_Scripts.zip](https://github.com/TritranColorist/tritran-resolve-scripts/releases/latest/download/TriTran_Resolve_Scripts.zip)

| Script | Làm gì |
|---|---|
| Safe Render | Render ở Full, xong trả setting về như cũ |
| Grade / Deliver | Đổi qua lại giữa chế độ grade (Half) và giao file (Full) |
| Client Still Pack | Xuất still và contact sheet gửi khách |

## Yêu cầu

- DaVinci Resolve **Studio**. Mình test trên 21.1.1, Windows.
- Python 3 (64-bit) cài trên máy.
- Contact sheet của Still Pack cần thêm thư viện Pillow.

## Cài đặt (Windows)

1. Tải file zip ở trên và giải nén.
2. Chép 3 file `.py` trong thư mục `scripts` vào:

   ```
   C:\ProgramData\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility
   ```

   Dán đường dẫn này vào thanh địa chỉ của File Explorer (`ProgramData` là thư mục ẩn).
3. Trong Resolve: **Workspace > Scripts**, chọn script có tên bắt đầu bằng `TriTran`. Nếu chưa thấy thì tắt Resolve rồi mở lại.

Cài Pillow (chỉ cần cho contact sheet), gõ trong PowerShell:

```powershell
py -m pip install pillow
```

Máy có nhiều bản Python thì cài vào đúng bản Resolve đang dùng. Xem bản đó ở **Workspace > Console > Py3**, gõ `import sys; print(sys.version)`, rồi cài bằng `py -3.x -m pip install pillow` (thay `x` bằng số của bản đó).

## 1. Safe Render

Trong menu: `TriTran Safe Render`

Khi mình test trên 21.1.1, render lúc đang để Timeline Proxy Resolution = Half thì Magic Mask mất mà không báo lỗi.

- Add các job vào Render Queue như bình thường.
- Chạy script thay vì bấm Render All. Xem danh sách job rồi bấm Render.

Script đưa project về Full + ưu tiên camera original, render các job đang Ready, xong trả hai setting về như cũ. File trùng tên thì hỏi trước. Job đã Complete / Failed / Cancelled được giữ nguyên; muốn render lại thì chuột phải job trong Render Queue và xoá trạng thái render.

![Safe Render](images/1_safe_render.png)

## 2. Grade / Deliver

Trong menu: `TriTran Grade-Deliver`

Mỗi lần chạy là đổi qua chế độ còn lại.

- **GRADE:** Timeline Proxy Resolution = Half, dùng proxy nếu có, bật Render Cache = Smart nếu đang tắt.
- **DELIVER:** Full, ưu tiên camera original. Render Cache giữ nguyên.

Chỉ đổi project setting, không đụng node, clip hay timeline.

> **Quan trọng**
> - Về DELIVER rồi mới render, hoặc render bằng Safe Render.
> - Lỡ render lúc còn ở GRADE thì về DELIVER rồi render lại. Riêng ARRIRAW, trong lần test của mình mask vẫn mất cho tới khi bấm track lại.
> - Đang ở GRADE thì hạn chế đổi Playback > Render Cache. Mình từng thấy mất tracking Magic Mask (R3D, đổi qua API); thử lại với BRAW bằng menu thì không mất.

Resolve tự trả về Full sau khi render ở Half. Script nhớ project đang ở GRADE nên lần chạy kế vẫn vào DELIVER. Nếu bạn tự chỉnh về Full bằng menu Playback thì lần chạy kế cũng vào DELIVER, chạy thêm lần nữa mới ra GRADE.

![Grade / Deliver](images/2_grade_deliver.png)

## 3. Client Still Pack

Trong menu: `TriTran Client Still Pack`

- Chọn chụp theo gì: source clip, scene, color group hoặc marker một màu.
- Chọn JPG/PNG, contact sheet (tắt, 3x3, 4x4). Có thể chỉ chụp một color group, hoặc tick `Separate by color group` để mỗi group một album, một thư mục.
- Xem preview, bấm `Make Stills...` và chọn thư mục.

Script tạo album Gallery mới `ClientStills <ngày>` và thư mục mới, không ghi đè file cũ. File `.drx` bị xoá khỏi thư mục xuất nên grade không đi theo khi gửi khách.

![Client Still Pack](images/3_still_pack.png)

## Dùng chung Safe Render và Grade / Deliver

Bật chung được. Safe Render không phải chế độ bật/tắt, nó chỉ chạy lúc bạn render, nên cứ để project ở GRADE mà dùng.

1. Chạy `TriTran Grade-Deliver` để vào GRADE.
2. Track Magic Mask và grade như thường.
3. Ở trang Deliver, bấm **Add to Render Queue**. Đừng bấm Render All.
4. Chạy `TriTran Safe Render`. Nó render ở Full + ưu tiên camera original, xong đưa project về lại GRADE.

Không cần chạy Grade-Deliver để về DELIVER trước khi render. Chỉ chạy khi muốn xem lại hình ở Full.

- Render All hay bất kỳ cách render nào khác khi còn ở GRADE vẫn làm mất Magic Mask.
- ARRIRAW lỡ render thẳng ở GRADE rồi thì Safe Render không cứu được, phải track lại.
- Job đã render rồi sẽ bị bỏ qua. Muốn render lại thì xoá trạng thái render của job.

Đã test: project đang ở GRADE (Half, proxy, Render Cache Smart), 2 job ProRes và TIFF. Cả 2 job xong, đo trên job TIFF thì 49/49 khung còn mask, project vẫn ở GRADE.

## Kết quả test

Test ngày 30/12/2026 trên DaVinci Resolve Studio 21.1.1, Windows 11, trong project tạm. Media gồm BRAW (BMD Cinema Camera 6K), ARRIRAW mẫu (ALEXA 35), ProRes và clip tự tạo. Đây là kết quả trên một máy, không phải cam kết cho mọi cấu hình.

**PASS** là đúng như mong đợi. **FAIL** là kết quả xấu, ghi lại để tránh.

| Script | Kết quả |
|---|---|
| Safe Render | PASS tất cả ca đã test |
| Grade / Deliver | PASS khi render ở DELIVER. Render thẳng ở GRADE thì mất Magic Mask |
| Client Still Pack | PASS tất cả ca đã test |

### Safe Render

| Ca | Số đo | Kết quả |
|---|---|---|
| Đang Half, 2 job (ProRes và TIFF) có Magic Mask | Xong 2/2 job, job TIFF 49/49 khung còn mask, setting trả về Half | PASS |
| Đang Half, BRAW | Render Full 8 khung, setting trả về Half | PASS |
| Đang Quarter, 1 job cố tình cho lỗi + 1 job ARRIRAW | Báo NOT COMPLETE đúng job lỗi, job kia vẫn xong, trả về Quarter | PASS |
| File đích đã tồn tại | Cảnh báo đúng 2 file | PASS |
| Job đã render rồi | Không render lại | PASS |

### Grade / Deliver: đổi chế độ

| Ca | Số đo | Kết quả |
|---|---|---|
| Chuyển sang GRADE | Proxy media, Half, Render Cache Smart | PASS |
| Chuyển sang DELIVER | Camera original, Full, Render Cache giữ nguyên | PASS |
| Logic chọn chế độ | 15/15 ca | PASS |
| Vào GRADE, render, chạy lại script (Resolve đã tự về Full) | Vào đúng DELIVER. Mới thử render qua scripting | PASS |

### Grade / Deliver: Magic Mask, track ở GRADE rồi render ở DELIVER

Không track lại mask giữa hai bước. Cách đo: render ra rồi so mask với cùng lần track đó render ở Full. IoU 1.000 nghĩa là hai mask trùng khít.

| Ca | Số đo | Kết quả |
|---|---|---|
| BRAW 49 khung, track ở Half | 49/49 khung đúng | PASS |
| BRAW 49 khung, track ở Quarter | 49/49 khung đúng | PASS |
| Optimized Media (Half) | 49/49 khung đúng | PASS |
| Proxy tạo thật | 49/49 khung đúng | PASS |
| BRAW 1235 khung (khoảng 51 giây) | 1235/1235 khung đúng | PASS |
| 2 mask cùng lúc | 1235/1235 khung đúng | PASS |
| Đóng rồi mở lại project | Không lệch pixel | PASS |
| Tắt hẳn Resolve rồi mở lại | Không lệch pixel | PASS |
| Render bằng nút trên trang Deliver | Mask đúng | PASS |
| ARRIRAW 1 khung, mask tạo ở Half | Mask đúng | PASS |

### Grade / Deliver: Magic Mask và Render Cache

| Ca | Số đo | Kết quả |
|---|---|---|
| Đổi Render Cache None, User, Smart bằng menu khi đang GRADE | Mask vẫn còn | PASS |
| Delete Render Cache > All khi đang GRADE | Mask vẫn còn | PASS |
| Về DELIVER, tắt Render Cache (None), render | BRAW 48/48 khung còn mask | PASS |
| Đổi cache Smart sang None khi còn Half, về Full rồi render | BRAW 48/48 khung còn mask | PASS |
| Đổi cache None sang Smart khi còn Half, về Full rồi render | BRAW 48/48 khung còn mask | PASS |
| Bật node cache rồi render lại | BRAW 48/48 khung, số đo y hệt | PASS |

### Render thẳng khi còn ở GRADE (không nên làm)

Đây là hành vi của Resolve, lý do có Safe Render.

| Media | Số đo | Kết quả |
|---|---|---|
| BRAW 48 khung | 48/48 khung mất mask (lần chạy khác: 3/6 khung mẫu). Về DELIVER render lại thì đúng | FAIL |
| ARRIRAW 1 khung | Mất mask, về DELIVER **vẫn mất** cho tới khi bấm track lại (lặp lại 2 lần) | FAIL |

### Client Still Pack

| Ca | Số đo | Kết quả |
|---|---|---|
| Chụp theo source, scene, color group, marker | Đúng shot | PASS |
| Logic chọn shot | 16/16 ca | PASS |
| Tách theo color group | 3 album, 3 thư mục, 3 contact sheet, 6/6 still | PASS |
| Chỉ 1 group | 2/2 still | PASS |
| Chỉ clip chưa vào group, một still mỗi group, marker giới hạn theo group | Đúng shot | PASS |
| PNG, JPG | Ảnh 3840x2160 | PASS |
| Máy không có Pillow | Vẫn xuất still, báo không có contact sheet | PASS |
| Tên thư mục trùng | Tạo thư mục mới (2), (3), không ghi đè | PASS |
| File .drx | Không còn file nào trong thư mục xuất | PASS |
| Media offline, track tắt, clip tắt | Bị bỏ qua, media offline có ghi lý do | PASS |
| Sau khi chạy | Trả lại đúng page và vị trí playhead | PASS |

### Chưa test

- Mac, bản Resolve khác 21.1.1, máy mới cài từ đầu.
- Ô "Use proxy media" / "Use optimized media" trong Render Settings.
- Job render có bật "Use render cached images" (GRADE có bật Render Cache Smart).
- Safe Render khi project có sẵn Optimized Media hoặc proxy.
- ARRIRAW clip dài (mới thử 1 khung).
- R3D (ngoài quan sát về Render Cache ở mục Grade / Deliver).

## Lưu ý & Bản quyền

Phát hành theo giấy phép [MIT](LICENSE), cung cấp nguyên trạng, không bảo hành. Nên thử trên bản copy của project trước.

## Gỡ cài đặt

Xoá 3 file `.py` đã chép. Thư mục `%APPDATA%\TriTran` (Grade / Deliver dùng để nhớ project nào đang ở GRADE) xoá được sau khi các project đã về DELIVER.

---

### Các công cụ khác cùng hệ sinh thái

Viết bởi **Trí Trần** — Digital Colorist ([tritrancolorist.com](https://tritrancolorist.com/?ref=github-scripts-vi)).

- **DR Pack (Windows Beta):** Bắt thẳng Render Queue sau khi `Safe Render` xong → tự gom ZIP không nén lại video, kiểm tag Rec.709 / audio / MD5, tạo Contact Sheet và đẩy lên Cloudflare R2 hoặc Google Drive của riêng bạn.
- **ColorLUT Lab Core (Windows, Waitlist):** Chuyển đổi & kiểm định LUT bằng OCIO 2.6, xuất ACES 2.0 `.clf` LMT, Skin-Safe Gamut Guard và VFX Return Match.

Xem chi tiết & đăng ký Beta/Waitlist tại **[tritrancolorist.com/tools](https://tritrancolorist.com/tools?ref=github-scripts-vi)**.
