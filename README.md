# TriTran Scripts cho DaVinci Resolve

4 script nhỏ để bớt mấy việc tay dễ quên lúc grade và giao file. Giao diện script bằng tiếng Anh.

*Four small DaVinci Resolve Studio scripts: render at full quality, switch between grade and delivery settings, compare a new cut with a graded one, and export client stills. UI in English; this guide is in Vietnamese.*

## ⬇️ [Tải TriTran_Resolve_Scripts.zip](https://github.com/TritranColorist/tritran-resolve-scripts/releases/latest/download/TriTran_Resolve_Scripts.zip)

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
> - Đang ở GRADE thì đừng đổi Playback > Render Cache (có thể mất tracking Magic Mask).

![Grade / Deliver](images/2_grade_deliver.png)

## 3. Timeline Diff

Trong menu: `TriTran Timeline Diff and Patch`

Dùng khi editor gửi cut mới sau khi bạn đã grade.

- Mở timeline **mới** rồi chạy script.
- Chọn timeline cũ ở ô `Old (already graded) timeline`.
- Xem danh sách: **NEW** (shot mới), **TRIMMED** (bị trim hoặc đổi speed), **REMOVED** (bị bỏ), **MOVED** (đổi chỗ). Bấm vào dòng để nhảy tới shot.
- Muốn đánh dấu trên timeline: `Tag Colors + Timeline Markers` hoặc `Tag Clip Colors Only`. Màu clip đang có của những shot đó sẽ bị thay.
- `Save List (.txt)` để lưu danh sách.

Script nhận source theo đường dẫn file; nếu file đã dời chỗ thì theo tên + Start TC + số khung. Không copy grade, không sửa node hay edit.

![Timeline Diff](images/3_timeline_diff.png)

## 4. Client Still Pack

Trong menu: `TriTran Client Still Pack`

- Chọn chụp theo gì: source clip, scene, color group hoặc marker một màu.
- Chọn JPG/PNG, contact sheet (tắt, 3x3, 4x4). Có thể chỉ chụp một color group, hoặc tick `Separate by color group` để mỗi group một album, một thư mục.
- Xem preview, bấm `Make Stills...` và chọn thư mục.

Script tạo album Gallery mới `ClientStills <ngày>` và thư mục mới, không ghi đè file cũ. File `.drx` bị xoá khỏi thư mục xuất nên grade không đi theo khi gửi khách.

![Client Still Pack](images/4_still_pack.png)

## Gỡ cài đặt

Xoá 4 file `.py` đã chép. Thư mục `%APPDATA%\TriTran` (Grade / Deliver dùng để nhớ project nào đang ở GRADE) xoá được sau khi các project đã về DELIVER.

## Giới hạn

- Mới test trên Resolve Studio 21.1.1, Windows. Mac và bản Resolve khác chưa test.
- Phần Magic Mask mới test ở Half, với 1 clip ngắn. Chưa test Quarter, Optimized Media, proxy tạo thật, clip dài hay nhiều mask.
- Cung cấp nguyên trạng, không bảo hành. Nên thử trên bản copy của project trước.

---

TriTran
