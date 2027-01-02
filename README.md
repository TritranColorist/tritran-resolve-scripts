# TriTran Scripts for DaVinci Resolve Studio

*[🇻🇳 Hướng dẫn Tiếng Việt → README.vi.md](README.vi.md)*

Three small utility scripts for DaVinci Resolve Studio to eliminate easy-to-miss manual mistakes during grading and delivery — including Resolve silently dropping Magic Mask when rendering at Half proxy resolution.

## ⬇️ [Download TriTran_Resolve_Scripts.zip](https://github.com/TritranColorist/tritran-resolve-scripts/releases/latest/download/TriTran_Resolve_Scripts.zip)

| Script | What it does |
|---|---|
| **Safe Render** | Forces Full resolution + Camera Originals before rendering queued jobs, then restores your previous playback settings |
| **Grade / Deliver** | One-click toggle between lightweight grading mode (Half + Proxy + Smart Cache) and delivery mode (Full + Camera Originals) |
| **Client Still Pack** | Batch-exports clean client stills & contact sheets by clip, scene, color group, or marker — automatically strips `.drx` files so your grade stays private |

## Requirements

- **DaVinci Resolve Studio** (tested on **21.1.1**, Windows 11).
- **Python 3 (64-bit)** installed on the machine.
- **Pillow** (optional — only needed if you want generated 3×3 / 4×4 contact sheets in Client Still Pack).

## Installation (Windows)

1. Download and unzip `TriTran_Resolve_Scripts.zip` above.
2. Copy the 3 `.py` files from `scripts/` into:

   ```
   C:\ProgramData\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility
   ```

   Paste that path directly into File Explorer’s address bar (`ProgramData` is hidden by default).
3. In DaVinci Resolve, go to **Workspace > Scripts** and look for entries prefixed with `TriTran`. Restart Resolve if they do not appear immediately.

To install Pillow (optional, for contact sheets), run in PowerShell:

```powershell
py -m pip install pillow
```

If you have multiple Python versions installed, install into the exact Python version Resolve uses. Check **Workspace > Console > Py3**, run `import sys; print(sys.version)`, then run `py -3.x -m pip install pillow` (replacing `x` with that minor version).

---

## 1. Safe Render

Menu item: `TriTran Safe Render`

In testing on Resolve 21.1.1, rendering while **Timeline Proxy Resolution = Half** silently dropped Magic Mask with no warning.

- Add jobs to the Render Queue as usual.
- Run **TriTran Safe Render** instead of clicking *Render All*. Review the listed Ready jobs and click **Render**.

The script switches the project to **Full** + **Prefer Camera Originals**, renders all `Ready` jobs, and restores both playback settings afterward. Existing destination files trigger a confirmation prompt. Jobs already marked `Complete`, `Failed`, or `Cancelled` are untouched (right-click a job in the Render Queue and clear its render status if you want to re-render it).

![Safe Render](images/1_safe_render.png)

## 2. Grade / Deliver

Menu item: `TriTran Grade-Deliver`

Each run toggles to the opposite mode:

- **GRADE:** Timeline Proxy Resolution = `Half`, Prefer Proxies, enables `Render Cache = Smart` if currently off.
- **DELIVER:** `Full`, Prefer Camera Originals. Leaves Render Cache unchanged.

Modifies project settings only — never touches nodes, clips, or timelines.

> **Important caveats observed in Resolve 21.1.1**
> - Always switch back to **DELIVER** before rendering, or render through **Safe Render**.
> - If you accidentally render directly while still in GRADE, switching to DELIVER and re-rendering recovers BRAW masks — **however on ARRIRAW, the mask stayed lost until re-tracked** (reproduced twice).
> - While in GRADE, avoid toggling *Playback > Render Cache* via scripts/API; Magic Mask tracking loss was observed on R3D via API (not reproduced via menu on BRAW).

Resolve automatically resets Timeline Proxy Resolution to Full after a render triggered at Half. The script tracks state per project so the next run still transitions cleanly to DELIVER. If you manually switch back to Full from the Playback menu, the next run still enters DELIVER and a second run enters GRADE.

![Grade / Deliver](images/2_grade_deliver.png)

## 3. Client Still Pack

Menu item: `TriTran Client Still Pack`

- Grab stills by **source clip**, **scene**, **color group**, or **specific marker color**.
- Export **JPG** or **PNG**, with optional **3×3 or 4×4 contact sheets**. Filter to a single color group or tick `Separate by color group` to create one Gallery album and one folder per group.
- Preview the shot list first, then click `Make Stills...` and choose an output folder (defaults to `Documents`).

Creates a dated Gallery album (`ClientStills <date>`) and a non-destructive output folder (auto-increments `(2)`, `(3)` on collision). Automatically removes `.drx` sidecar files from the export folder so your node tree is never sent to clients by accident.

![Client Still Pack](images/3_still_pack.png)

---

## Using Safe Render + Grade / Deliver Together

They are designed to work together. You can stay in **GRADE** mode throughout your session:

1. Run `TriTran Grade-Deliver` to enter **GRADE**.
2. Track Magic Masks and grade normally.
3. On the Deliver page, click **Add to Render Queue** (do **not** click *Render All*).
4. Run `TriTran Safe Render` — it switches to Full + Camera Originals, renders all queued jobs, and returns the project to **GRADE**.

You only need to toggle back to DELIVER manually when you want to inspect the viewer at Full resolution.

- Clicking *Render All* (or triggering any standard render) while still in GRADE will still drop Magic Mask.
- On ARRIRAW, once rendered directly in GRADE, Safe Render cannot recover the mask — it must be re-tracked.
- Verified live: project in GRADE (`Half`, proxies, `Render Cache = Smart`), 2 queued jobs (ProRes + TIFF). Both finished cleanly; TIFF measured **49/49 frames with mask intact**, project returned to GRADE.

---

## Verification Log

Tested on **2026-12-30** in **DaVinci Resolve Studio 21.1.1** (Windows 11) inside a clean temporary project using BRAW (BMD Cinema Camera 6K), sample ARRIRAW (ALEXA 35), ProRes, and synthetic clips. Results reflect one verified machine, not a blanket guarantee across all environments.

**PASS** = expected behavior. **FAIL** = bad behavior documented so you can avoid it.

| Script | Summary |
|---|---|
| Safe Render | PASS across all tested cases |
| Grade / Deliver | PASS when rendering in DELIVER. Rendering directly in GRADE drops Magic Mask |
| Client Still Pack | PASS across all tested cases |

### Safe Render

| Case | Measurement | Result |
|---|---|---|
| Starting at Half, 2 jobs (ProRes + TIFF) with Magic Mask | 2/2 jobs finished, TIFF 49/49 frames retained mask, restored to Half | PASS |
| Starting at Half, BRAW | Rendered Full 8 frames, restored to Half | PASS |
| Starting at Quarter, 1 intentionally failing job + 1 ARRIRAW job | Reported `NOT COMPLETE` on failing job, ARRIRAW finished, restored to Quarter | PASS |
| Destination files already exist | Prompted correctly for 2 existing files | PASS |
| Already completed job in queue | Skipped cleanly | PASS |

### Grade / Deliver: Mode Toggle

| Case | Measurement | Result |
|---|---|---|
| Switch to GRADE | Proxy media, Half, Render Cache Smart | PASS |
| Switch to DELIVER | Camera original, Full, Render Cache preserved | PASS |
| Pure state-transition logic tests | 15/15 unit cases | PASS |
| Enter GRADE → render → run script again (after Resolve auto-resets Full) | Enters DELIVER cleanly (tested via scripting render) | PASS |

### Grade / Deliver: Magic Mask Tracked in GRADE, Rendered in DELIVER

No re-tracking between modes. Compared rendered mask against the same track rendered natively at Full (`IoU = 1.000` = pixel-identical mask).

| Case | Measurement | Result |
|---|---|---|
| BRAW 49 frames, tracked at Half | 49/49 frames intact (`IoU 1.000`) | PASS |
| BRAW 49 frames, tracked at Quarter | 49/49 frames intact | PASS |
| Optimized Media (Half) | 49/49 frames intact | PASS |
| Real generated Proxy media | 49/49 frames intact | PASS |
| BRAW 1,235 frames (~51 sec) | 1,235/1,235 frames intact | PASS |
| 2 simultaneous Magic Masks | 1,235/1,235 frames intact | PASS |
| Close & reopen project | Zero pixel shift | PASS |
| Quit & restart Resolve | Zero pixel shift | PASS |
| Standard Deliver page Render button (after returning to DELIVER) | Mask intact | PASS |
| ARRIRAW 1 frame, mask created at Half | Mask intact | PASS |

### Grade / Deliver: Magic Mask & Render Cache

| Case | Measurement | Result |
|---|---|---|
| Toggle Render Cache (None / User / Smart) via menu in GRADE | Mask intact | PASS |
| `Delete Render Cache > All` while in GRADE | Mask intact | PASS |
| Return to DELIVER, set Render Cache = None, render | BRAW 48/48 frames intact | PASS |
| Toggle Smart → None at Half, return to Full, render | BRAW 48/48 frames intact | PASS |
| Toggle None → Smart at Half, return to Full, render | BRAW 48/48 frames intact | PASS |
| Enable node cache and re-render | BRAW 48/48 frames identical | PASS |

### Rendering Directly While Still in GRADE (Avoid)

Native Resolve behavior documented here to explain why Safe Render exists.

| Media | Measurement | Result |
|---|---|---|
| BRAW 48 frames | 48/48 frames dropped mask (alternate run: 3/6 sampled frames). Returning to DELIVER and re-rendering recovered it | FAIL |
| ARRIRAW 1 frame | Dropped mask; returning to DELIVER **remained lost** until re-tracked (reproduced twice) | FAIL |

### Client Still Pack

| Case | Measurement | Result |
|---|---|---|
| Grab by source, scene, color group, marker | Exact shot match | PASS |
| Shot-selection logic tests | 16/16 unit cases | PASS |
| Separate by color group | 3 albums, 3 folders, 3 contact sheets, 6/6 stills | PASS |
| Single color group filter | 2/2 stills | PASS |
| Ungrouped clips only, 1 still/group, markers filtered by group | Exact shot match | PASS |
| PNG & JPG export | Full `3840×2160` output | PASS |
| Machine without Pillow installed | Still exports cleanly, reports contact sheet unavailable | PASS |
| Duplicate output folder name | Creates `(2)`, `(3)` — never overwrites | PASS |
| `.drx` cleanup | Zero `.drx` files left in export folder | PASS |
| Offline media, disabled track, disabled clip | Skipped cleanly; offline media logged with reason | PASS |
| Post-run restoration | Returns to original page and playhead position | PASS |

### Not Tested Yet

- macOS, Resolve versions other than `21.1.1`, or a fresh Python install from scratch.
- Render Settings checkboxes `"Use proxy media"` / `"Use optimized media"`.
- Render jobs with `"Use render cached images"` enabled (note GRADE enables Smart cache).
- Safe Render when Optimized Media or Proxy files already exist in the project.
- Multi-frame ARRIRAW clips (1-frame sample tested).
- R3D (beyond the Render Cache API observation noted above).

---

## License & Disclaimer

Released under the [MIT License](LICENSE). Provided as-is without warranty — test on a duplicate of your project first.

## Uninstall

Delete the 3 `.py` files from the Resolve Utility scripts folder. The `%APPDATA%\TriTran` folder (used by Grade / Deliver to track active GRADE projects) can be deleted once all projects are returned to DELIVER.

---

### More Resolve Suite Tools by TriTran

Built by **Tri Tran**, Digital Colorist ([tritrancolorist.com](https://tritrancolorist.com/?ref=github-scripts)).

- **DR Pack (Windows Beta):** Picks up right after `Safe Render` finishes — bundles your Resolve Render Queue into a zero-recompression ZIP, checks Rec.709 NCLC tags / audio / MD5, builds a Visual Contact Sheet, and uploads straight to your own Cloudflare R2 or Google Drive.
- **ColorLUT Lab Core (Windows, Waitlist):** OCIO 2.6 LUT conversion, tetrahedral ACES 2.0 `.clf` LMT export, skin-safe Gamut Guard, and VFX Return Match — plus upcoming Pro Resolve scripts (`Deliver Check`, `Timeline Diff & Patch`, `Batch Grade`, `Auto-Group`).

Details, test measurements & Beta/Waitlist → **[tritrancolorist.com/tools](https://tritrancolorist.com/tools?ref=github-scripts)**
