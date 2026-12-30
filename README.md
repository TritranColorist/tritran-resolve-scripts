# TriTran Scripts cho DaVinci Resolve

4 script nhỏ để bớt mấy việc tay dễ quên lúc grade và giao file. Giao diện script bằng tiếng Anh.

*Four small DaVinci Resolve Studio scripts: render at full quality, switch between grade and delivery settings, compare a new cut with a graded one, and export client stills. UI in English; this guide is in Vietnamese.*

## ⬇️ [Tải TriTran_Resolve_Scripts.zip](https://github.com/TritranColorist/tritran-resolve-scripts/releases/latest/download/TriTran_Resolve_Scripts.zip)

> **Cập nhật 30/12/2026:** Timeline Diff đã bắt được speed ramp. Bản tải trước đó có thể báo shot thêm ramp là không đổi, nên tải lại zip và chép đè `TriTran Timeline Diff and Patch.py`.

| Script | Làm gì |
|---|---|
| Safe Render | Render ở Full, xong trả setting về như cũ |
| Grade / Deliver | Đổi qua lại giữa chế độ grade (Half) và giao file (Full) |
| Timeline Diff | Xem cut mới khác cut đã grade ở shot nào |
| Client Still Pack | Xuất still và contact sheet gửi khách |

## Yêu cầu

- DaVinci Resolve **Studio**. Mình test trên 21.1.1, Windows.
- Python 3 (64-bit) cài trên máy.
- Contact sheet của Still Pack cần thêm thư viện Pillow.

## Cài đặt (Windows)

1. Tải file zip ở trên và giải nén.
2. Chép 4 file `.py` trong thư mục `scripts` vào:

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

![Grade / Deliver](images/2_grade_deliver.png)

## 3. Timeline Diff

Trong menu: `TriTran Timeline Diff and Patch`

Dùng khi editor gửi cut mới sau khi bạn đã grade.

- Mở timeline **mới** rồi chạy script.
- Chọn timeline cũ ở ô `Old (already graded) timeline`.
- Xem danh sách: **NEW** (shot mới), **TRIMMED** (bị trim, đổi speed hoặc đổi speed ramp), **REMOVED** (bị bỏ), **MOVED** (đổi chỗ). Bấm vào dòng để nhảy tới shot.
- Muốn đánh dấu trên timeline: `Tag Colors + Timeline Markers` hoặc `Tag Clip Colors Only`. Màu clip đang có của những shot đó sẽ bị thay.
- `Save List (.txt)` để lưu danh sách.

Script nhận source theo đường dẫn file; nếu file đã dời chỗ thì theo tên + Start TC + số khung. Không copy grade, không sửa node hay edit.

Để so speed ramp, script xuất tạm FCPXML của 2 timeline, đọc xong thì xoá. Shot nào không đọc được sẽ nằm ở mục `SPEED RAMP NOT CHECKED`, nên tự xem lại bằng mắt.

Cần biết:

- Lệch 1 khung được coi là không đổi.
- Gộp shot thành compound sau khi grade: compound được báo là mới, các shot gốc là bị bỏ.
- MOVED tính theo thứ tự thời gian chung của mọi video track, nên timeline nhiều track có thể liệt kê nhiều hơn số shot thực sự bị kéo đi.
- Không so title, generator, transition, transform, Fusion, grade, và nội dung bên trong compound clip.
- Shot dùng lặp lại (cùng nguồn, cùng In/Out) được báo UNCHANGED.
- Thêm transition vào một shot có thể làm shot đó bị báo TRIMMED.
- Clip retime nhập từ XML thường thành compound, không có đường dẫn file: script khớp theo tên và ghi ở mục `CONFIRM`. Nếu Start TC của file gốc không khớp, shot có thể bị báo là mới (suy luận, chưa thử).
- Speed ramp mới test với ramp tạo trong Resolve và FCPXML mình tự tạo. Chưa thử XML/AAF thật từ Premiere hay Final Cut.

![Timeline Diff](images/3_timeline_diff.png)

## 4. Client Still Pack

Trong menu: `TriTran Client Still Pack`

- Chọn chụp theo gì: source clip, scene, color group hoặc marker một màu.
- Chọn JPG/PNG, contact sheet (tắt, 3x3, 4x4). Có thể chỉ chụp một color group, hoặc tick `Separate by color group` để mỗi group một album, một thư mục.
- Xem preview, bấm `Make Stills...` và chọn thư mục.

Script tạo album Gallery mới `ClientStills <ngày>` và thư mục mới, không ghi đè file cũ. File `.drx` bị xoá khỏi thư mục xuất nên grade không đi theo khi gửi khách.

![Client Still Pack](images/4_still_pack.png)

## Kiểm chứng kỹ thuật

Test ngày 30/12/2026 trên DaVinci Resolve Studio 21.1.1, Windows 11, trong project tạm. Media gồm BRAW, ARRIRAW mẫu và clip tự tạo. Đây là kết quả trên một máy, không phải cam kết cho mọi cấu hình.

| Script | Kết quả |
|---|---|
| Safe Render | PASS |
| Grade / Deliver | PASS, có 2 lưu ý ở phần Magic Mask |
| Timeline Diff | PASS các ca bên dưới, xem thêm giới hạn |
| Client Still Pack | PASS |

### Grade / Deliver và Magic Mask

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

### Safe Render

| Ca | Kết quả |
|---|---|
| Đang Half, 2 job (ProRes và TIFF) có Magic Mask | Xong 2/2, 49/49 khung còn mask, setting trả về Half |
| Đang Quarter, 1 job cố tình cho lỗi và 1 job ARRIRAW | Báo NOT COMPLETE đúng job lỗi, job kia vẫn xong, setting trả về Quarter |
| File đích đã tồn tại | Cảnh báo đúng 2 file |
| Job đã render rồi | Không render lại |

### Timeline Diff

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

### Client Still Pack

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

## Giới hạn

- Mới test trên Resolve Studio 21.1.1, Windows. Mac và bản Resolve khác chưa test.
- Magic Mask đã test với BRAW: Half, Quarter, Optimized Media, proxy, clip khoảng 51 giây, 2 mask, đóng mở lại project. ARRIRAW mới test 1 khung. Ô "Use proxy media" / "Use optimized media" trong Render Settings chưa test.
- Chưa test: máy mới cài từ đầu, Safe Render khi project có sẵn Optimized Media hoặc proxy, R3D (ngoài quan sát về Render Cache ở mục Grade / Deliver).
- Cung cấp nguyên trạng, không bảo hành. Nên thử trên bản copy của project trước.

## Gỡ cài đặt

Xoá 4 file `.py` đã chép. Thư mục `%APPDATA%\TriTran` (Grade / Deliver dùng để nhớ project nào đang ở GRADE) xoá được sau khi các project đã về DELIVER.

---

TriTran
