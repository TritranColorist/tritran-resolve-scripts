"""TriTran Client Still Pack for DaVinci Resolve.

Workspace > Scripts > TriTran Client Still Pack. Grabs one still per source clip,
per scene, per color group or per timeline marker of one color, and exports them
for a client.

  1. Choose what gets a still, JPG or PNG, and a contact sheet (off, 3x3, 4x4).
     "Color group" limits the stills to one group. "Separate by color group"
     makes one Gallery album, folder and contact sheet per group.
  2. Read the preview: it lists every frame that will be grabbed.
  3. Click Make Stills and choose a folder.

You get a new Gallery album "ClientStills <date>" and a new folder with the same
name inside the folder you chose. Existing files are never overwritten.

  - Per source / scene: the middle frame of the longest part you can see. Parts
    covered by a clip on a higher video track are not used.
  - Shots with an empty Scene field, shots that are fully covered and clips whose
    media is offline are listed, not guessed. Click a row to move the playhead to
    it; "Show File in Folder" opens the clip, or the exported still.
  - Resolve writes a .drx (the grade) next to each still. The script deletes the
    .drx files it made, so your grade is not in the folder you send. The grade
    stays in the Gallery album.
  - The contact sheet needs Pillow in Resolve's Python. Without it the stills are
    still exported and the report says there is no contact sheet.

No grade, node or edit is changed. The playhead, page and current album go back
to where they were.
"""

# >>> TriTran report window >>>
# The same block is in several TriTran scripts. Edit scripts_v2/report_window.py, then run build.py.
import html
import os
import re
import subprocess
import sys
import time

# (title, width). One more column, not shown, holds the row number.
TRI_COLUMNS = (("Group / Clip", 320), ("Track", 50), ("Timecode", 100), ("What", 540), ("Folder", 180))
TRI_RGB = {"fix": (0.45, 0.14, 0.12), "check": (0.42, 0.29, 0.06), "ok": (0.10, 0.28, 0.16), "info": (0.18, 0.20, 0.25)}
TRI_HINT = "Click a row: the playhead goes to that clip and its full path shows here."


def tri_row(name, tc="", track="", detail="", path="", more=""):
    return {"name": str(name), "tc": tc, "track": "V{}".format(track) if isinstance(track, int) and track else str(track or ""),
            "detail": str(detail or ""), "path": str(path or ""), "more": str(more or "")}


def tri_section(title, rows=(), level="info", note="", open=True, rgb=None):
    return {"title": title, "rows": list(rows), "level": level, "note": note, "open": open, "rgb": rgb}


def tri_timecode(project, timeline):
    """Return frame -> timecode text for this timeline (drop-frame aware)."""
    own, base_settings = timeline.GetSettings() or {}, (project.GetSettings() or {}) if project else {}
    fps = float(own.get("timelineFrameRate") or base_settings.get("timelineFrameRate") or 24)
    drop = str(own.get("timelineDropFrameTimecode", base_settings.get("timelineDropFrameTimecode"))) == "1"

    def text(frame):
        base = int(round(fps))
        frame = int(frame)
        if drop and base % 30 == 0:
            skip = base // 15               # 2 at 29.97, 4 at 59.94
            tens, rest = divmod(frame, base * 600 - 9 * skip)
            frame += 9 * skip * tens
            if rest >= base * 60:
                frame += skip * ((rest - base * 60) // (base * 60 - skip) + 1)
        seconds, frames = divmod(frame, base)
        return "{:02d}:{:02d}:{:02d}{}{:02d}".format(
            seconds // 3600, seconds // 60 % 60, seconds % 60, ";" if drop else ":", frames)

    return text


def tri_log(text):
    """Print to the Console. A console that cannot show a mark must not stop the script."""
    try:
        print(text)
    except UnicodeError:
        print(text.encode("ascii", "replace").decode("ascii"))


def tri_path(value):
    """File Path of a clip. Resolve puts "OFFLINE - " in front of it when the file is missing."""
    path = str(value or "").strip()
    return path[10:] if path.startswith("OFFLINE - ") else path


def tri_folder(path):
    """The last two folders are enough to know where a clip is; the full path is in the box below."""
    folder = os.path.dirname(path)
    parts = [p for p in re.split(r"[\\/]+", folder) if p]
    return folder if len(parts) <= 2 else "...{0}{1}".format(os.sep, os.sep.join(parts[-2:]))


def tri_report(head, sections):
    """The same content as plain text: for the Console, a saved file and 'is this still what you saw'."""
    lines = list(head)
    for s in sections:
        lines += ["", "{}: {}".format(s["title"], len(s["rows"]) or "none")]
        if s["note"]:
            lines.append("    " + s["note"])
        for r in s["rows"]:
            left = "  ".join(x for x in (r["tc"], r["track"], r["name"]) if x)
            lines.append("    " + "  |  ".join(x for x in (left, r["detail"], r.get("more"), r["path"]) if x))
    return "\n".join(lines)


def tri_reveal(path):
    """Show the file in Explorer / Finder. Return a message when that is not possible."""
    if not path or not os.path.exists(path):
        return "That file is not on disk now: " + (path or "no file path")
    if sys.platform.startswith("win"):
        subprocess.Popen('explorer /select,"{}"'.format(os.path.normpath(path)))
    else:
        subprocess.Popen(["open", "-R", path] if sys.platform == "darwin" else ["xdg-open", os.path.dirname(path)])
    return ""


def tri_copy(text):
    try:
        if sys.platform.startswith("win"):
            subprocess.run("clip", input=text.encode("utf-16"), check=True, creationflags=0x08000000)   # no window
        else:
            subprocess.run(["pbcopy"] if sys.platform == "darwin" else ["xclip", "-selection", "clipboard"],
                           input=text.encode("utf-8"), check=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def tri_save(folder, prefix, name, text):
    safe = "".join(c if c.isalnum() or c in " -_." else "_" for c in (name or "timeline")).strip() or "timeline"
    path = os.path.join(folder, "{}_{}_{}.txt".format(prefix, safe, time.strftime("%Y%m%d-%H%M%S")))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text + "\n")
    return path


def tri_jump(timeline_id, tc):
    """Move the playhead. Return "" or why it did not move."""
    project = resolve.GetProjectManager().GetCurrentProject()
    timeline = project.GetCurrentTimeline() if project else None
    if timeline is None or timeline.GetUniqueId() != timeline_id:
        return "Another timeline is open now: run the script again."
    if not timeline.SetCurrentTimecode(tc):
        resolve.OpenPage("color")           # the Media and Fusion pages have no timeline playhead
        if not timeline.SetCurrentTimecode(tc):
            return "Resolve did not move the playhead."
    return ""


def tri_run(dispatcher):
    """RunLoop that stays open. Resolve sends events without a sender ID (typing in an editable
    ComboBox does), and its dispatcher raises KeyError on them, which would close the window."""
    while True:
        try:
            dispatcher.RunLoop()
            return
        except KeyError:
            continue


class TriView:
    """Summary line, grouped table and detail box. Clicking a row jumps to its clip."""

    def __init__(self, ui, timeline_id="", prefix="TriTran", name="timeline", first="Group / Clip"):
        self.ui, self.timeline_id, self.prefix, self.name, self.first = ui, timeline_id, prefix, name, first
        self.rows, self.text, self.win = [], "", None

    def widgets(self):
        ui = self.ui
        return [
            ui.Label({"ID": "Head", "Text": "", "Weight": 0, "WordWrap": True}),
            ui.Tree({"ID": "Rows", "Weight": 1, "SortingEnabled": False, "AlternatingRowColors": True,
                     "SelectionMode": "ExtendedSelection", "Events": {"ItemClicked": True}}),
            ui.TextEdit({"ID": "Info", "ReadOnly": True, "Weight": 0,
                         "MinimumSize": [200, 76], "MaximumSize": [16000, 76]}),
        ]

    def tools(self):
        ui = self.ui
        return [ui.Button({"ID": "Reveal", "Text": "Show File in Folder"}),
                ui.Button({"ID": "Copy", "Text": "Copy Path"}),
                ui.Button({"ID": "Save", "Text": "Save List (.txt)..."})]

    def bind(self, win):
        self.win = win
        tree = win.Find("Rows")
        header = tree.NewItem()
        for i, (title, _) in enumerate(TRI_COLUMNS):
            header.Text[i] = title if i else self.first
        tree.SetHeaderItem(header)
        tree.ColumnCount = len(TRI_COLUMNS)
        for i, (_, width) in enumerate(TRI_COLUMNS):
            tree.ColumnWidth[i] = width
        win.On.Rows.ItemClicked = self._clicked
        win.On.Reveal.Clicked = lambda ev: self._with_path(lambda p: tri_reveal(p) or "Opened the folder of " + p)
        win.On.Copy.Clicked = lambda ev: self._with_path(
            lambda p: "Copied: " + p if tri_copy(p) else "Could not copy. Select the path here:\n" + p)
        win.On.Save.Clicked = lambda ev: self._save()

    def show(self, head, sections, text=None):
        """head: lines of HTML for the top. sections: tri_section() list."""
        self.text = text if text is not None else tri_report([], sections)
        self.win.Find("Head").Text = "<br>".join(head)
        tree = self.win.Find("Rows")
        tree.Clear()
        self.rows = []
        for s in sections:
            top = tree.NewItem()
            top.Text[0] = "{}   ({})".format(s["title"], len(s["rows"]))
            top.Text[3] = s["note"]
            top.ToolTip[3] = s["note"]
            r, g, b = s["rgb"] or TRI_RGB[s["level"]]
            for i in range(len(TRI_COLUMNS)):
                top.BackgroundColor[i] = {"R": r, "G": g, "B": b, "A": 1.0}
                top.TextColor[i] = {"R": 1.0, "G": 1.0, "B": 1.0, "A": 1.0}
            tree.AddTopLevelItem(top)
            for row in s["rows"]:
                item = tree.NewItem()
                values = (row["name"], row["track"], row["tc"], row["detail"],
                          tri_folder(row["path"]) if row["path"] else "")
                for i, value in enumerate(values):
                    item.Text[i] = value
                    item.TextColor[i] = {"R": 0.86, "G": 0.86, "B": 0.86, "A": 1.0}
                item.Text[len(TRI_COLUMNS)] = str(len(self.rows))
                item.ToolTip[0], item.ToolTip[3], item.ToolTip[4] = row["name"], row["detail"], row["path"]
                top.AddChild(item)
                self.rows.append(row)
            top.Expanded = s["open"]
        self.say(TRI_HINT)

    def say(self, message):
        self.win.Find("Info").PlainText = message

    def _row(self, item):
        number = str(item.Text[len(TRI_COLUMNS)] or "")
        return self.rows[int(number)] if number.isdigit() and int(number) < len(self.rows) else None

    def selected(self):
        """Rows of the selected lines; a selected section counts as all of its rows."""
        items = self.win.Find("Rows").SelectedItems() or {}
        found = []
        for item in items.values() if isinstance(items, dict) else items:
            row = self._row(item)
            if row is not None:
                group = [row]
            else:
                children = [item.Child(i) for i in range(int(item.ChildCount() or 0))]
                group = [x for x in (self._row(c) for c in children) if x is not None]
            found += [x for x in group if x not in found]
        return found

    def _clicked(self, ev):
        row = self._row(ev["item"])
        if row is None:
            note = str(ev["item"].Text[3] or "")
            self.say(str(ev["item"].Text[0]) + ("\n" + note if note else ""))
            return
        problem = tri_jump(self.timeline_id, row["tc"]) if row["tc"] else ""
        lines = ["   ".join(x for x in (row["name"], row["track"], row["tc"]) if x), row["detail"], row.get("more"),
                 row["path"]]
        self.say("\n".join(x for x in lines + [problem] if x))

    def _with_path(self, action):
        paths = [r["path"] for r in self.selected() if r["path"]]
        self.say(action(paths[0]) if paths else "Click a clip row first.")

    def _save(self):
        try:
            folder = fusion.RequestDir(os.path.join(os.path.expanduser("~"), "Documents", ""))
            if folder:
                self.say("Saved: " + tri_save(folder, self.prefix, self.name, self.text))
        except OSError as error:
            self.say("Could not save: {}".format(error))
# <<< TriTran report window <<<

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except Exception:               # not installed in Resolve's Python
    Image = None

SHOW_WINDOW = True          # False = only print the preview (one still per source clip)

MODES = (("source", "One per source clip"), ("scene", "One per scene"), ("group", "One per color group"))
NO_GROUP = "No group"
MARKER_COLORS = ("Blue", "Cyan", "Green", "Yellow", "Red", "Pink", "Purple", "Fuchsia", "Rose", "Lavender",
                 "Sky", "Mint", "Lemon", "Sand", "Cocoa", "Cream")


def subtract(spans, cut):
    """Remove the range cut from the (start, end) spans; end is not included."""
    out = []
    for a, b in spans:
        out += [(x, y) for x, y in ((a, min(b, cut[0])), (max(a, cut[1]), b)) if x < y]
    return out


def collect(timeline):
    """Return enabled items on enabled video tracks, bottom track first."""
    out = []
    for track in range(1, int(timeline.GetTrackCount("video") or 0) + 1):
        if not timeline.GetIsTrackEnabled("video", track):
            continue
        for item in timeline.GetItemListInTrack("video", track) or []:
            if item.GetType() == "transition" or not item.GetClipEnabled():
                continue
            media = item.GetMediaPoolItem()
            clip = {"id": item.GetUniqueId(), "track": track, "name": item.GetName(), "media": media is not None,
                    "start": int(item.GetStart()), "end": int(item.GetEnd()), "source": "", "scene": "",
                    "path": "", "offline": False, "group": ""}
            if media is not None:
                group = item.GetColorGroup()
                clip["group"] = str(group.GetName()) if group else ""
                props = media.GetClipProperty() or {}
                path = clip["path"] = tri_path(props.get("File Path"))
                clip["offline"] = str(props.get("Online Status") or "").lower() == "offline"
                clip["source"] = os.path.normcase(path) if path else "id:" + str(media.GetMediaId())
                clip["scene"] = str((media.GetMetadata() or {}).get("Scene") or props.get("Scene") or "").strip()
            out.append(clip)
    return out


def best_frame(clip, clips):
    """Return (frame, length, note): the middle of the longest part of the clip you can see."""
    above = [c for c in clips if c["track"] > clip["track"]]
    media_free = [(clip["start"], clip["end"])]
    for c in above:
        if c["media"]:
            media_free = subtract(media_free, (c["start"], c["end"]))
    if not media_free:
        return None, 0, "covered by higher tracks"
    free = media_free
    for c in above:
        if not c["media"]:
            free = subtract(free, (c["start"], c["end"]))
    a, b = max(free or media_free, key=lambda s: s[1] - s[0])
    return (a + b - 1) // 2, b - a, "" if free else "a title or effect is on top"


OFFLINE = "media is offline: relink it (the still would show Media Offline)"


def wanted(clip, only):
    """only: None = every clip, "" = clips in no color group, else the group's name."""
    return only is None or clip.get("group", "") == only


def plan_shots(clips, mode, only=None, split=False):
    """Return (shots, skipped rows) with one shot per source, scene or color group, in timeline order.
    split: a source or scene used in two color groups gets a still in each."""
    shots, skipped, empty = {}, {}, []
    for clip in clips:
        if not clip["media"] or not wanted(clip, only):
            continue
        if not clip.get(mode, ""):
            empty.append(clip)
            continue
        key = (clip.get("group", "") if split else "", clip[mode] if mode == "group" else clip[mode].lower())
        frame, length, note = best_frame(clip, clips)
        if clip.get("offline"):
            frame, note = None, OFFLINE
        if frame is None:
            skipped.setdefault(key, (clip, note))
        elif key not in shots or (not note, length) > (not shots[key]["note"], shots[key]["length"]):
            name = ("Scene " + clip["scene"] if mode == "scene" else
                    "{} - {}".format(clip["group"], clip["name"]) if mode == "group" else clip["name"])
            shots[key] = {"frame": frame, "length": length, "note": note, "name": name,
                          "track": clip["track"], "id": clip["id"], "path": clip.get("path", ""),
                          "group": clip.get("group", "")}
    rows = [dict(c, reason=why) for key, (c, why) in skipped.items() if key not in shots]
    why = "not in a color group" if mode == "group" else "no Scene in the metadata"
    rows += [dict(c, reason=why) for c in empty]
    return sorted(shots.values(), key=lambda s: (s["frame"], s["track"])), rows


def plan_markers(clips, markers, color, start, only=None):
    """Return (shots, skipped rows): one shot per timeline marker of this color."""
    shots, rows = [], []
    for offset, marker in sorted((markers or {}).items()):
        if marker.get("color") != color:
            continue
        frame = int(start + offset)
        here = [c for c in clips if c["start"] <= frame < c["end"]]
        media = [c for c in here if c["media"]]
        if not media:
            rows.append({"start": frame, "track": 0, "name": marker.get("name") or color, "reason": "no clip here"})
            continue
        top = max(media, key=lambda c: c["track"])
        if not wanted(top, only):
            continue
        if top.get("offline"):
            rows.append(dict(top, start=frame, reason=OFFLINE))
            continue
        note = "a title or effect is on top" if max(c["track"] for c in here) > top["track"] else ""
        shots.append({"frame": frame, "length": 1, "note": note, "name": top["name"], "track": top["track"],
                      "id": top["id"], "path": top.get("path", ""), "group": top.get("group", "")})
    return shots, rows


def by_group(shots):
    """[(group name, shots)]: groups in the order they appear, clips in no group last."""
    groups = {}
    for shot in shots:
        groups.setdefault(shot.get("group", ""), []).append(shot)
    return sorted(groups.items(), key=lambda g: (not g[0], g[1][0]["frame"]))


def report(shots, skipped, tc, title, split=False):
    lines = [title, "", "STILLS: {}".format(len(shots) or "none")]
    lines += ["  {:>3}.  {}  V{}  {}{}{}".format(i, tc(s["frame"]), s["track"], s["name"],
                                                "  |  " + s["note"] if s["note"] else "",
                                                "  |  " + (s.get("group") or NO_GROUP) if split else "")
              for i, s in enumerate(shots, 1)]
    lines += ["", "NO STILL: {}".format(len(skipped) or "none")]
    lines += ["  {}  V{}  {}  |  {}".format(tc(c["start"]), c["track"], c["name"], c["reason"]) for c in skipped]
    return "\n".join(lines)


def table(shots, skipped, tc, title, split=False):
    """The preview as head lines and table sections. split: shots are already in by_group() order."""
    stills = [tri_row(s["name"], tc(s["frame"]), s["track"],
                      "still {:03d}".format(i) + (", " + s["note"] if s["note"] else ""), s["path"])
              for i, s in enumerate(shots, 1)]

    def row(c):
        return tri_row(c["name"], tc(c["start"]), c["track"], c["reason"], c.get("path", ""))

    offline = [row(c) for c in skipped if c["reason"] == OFFLINE]
    other = [row(c) for c in skipped if c["reason"] != OFFLINE]
    sections = []
    if offline:
        sections.append(tri_section("\u2716 NO STILL - MEDIA OFFLINE", offline, "fix"))
    if other:
        sections.append(tri_section("\u26a0 NO STILL", other, "check"))
    if split and shots:
        rest = list(stills)
        for group, part in by_group(shots):
            sections.append(tri_section("WILL GET A STILL - " + (group or NO_GROUP), rest[:len(part)], "ok"))
            del rest[:len(part)]
    else:
        sections.append(tri_section("WILL GET A STILL", stills, "ok"))
    head = ["<b>{}</b>".format(html.escape(title)),
            "<font color='#7ddc9a'>{} still(s)</font>{}".format(
                len(shots), "&nbsp;&nbsp;&nbsp;&nbsp;<font color='#ffca5f'>{} without a still</font>".format(len(skipped))
                if skipped else "")]
    return head, sections


def safe_name(text, fallback="still"):
    """A file or folder name that works on Windows and macOS."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", text).strip(" ._")[:60].rstrip(" .") or fallback


def file_name(number, shot, tc):
    """'003_Scene 5A_01-00-12-08': safe on Windows and macOS."""
    stem = re.sub(r"\.(mov|mp4|mxf|braw|r3d|ari|arx|crm|dng|avi|mkv)$", "", shot["name"], flags=re.IGNORECASE)
    return "{:03d}_{}_{}".format(number, safe_name(stem), re.sub(r"[:;]", "-", tc(shot["frame"])))


def new_folder(parent, name):
    """Create parent/name, or name (2), (3)... Never reuse a folder."""
    for n in range(1, 1000):
        path = os.path.join(parent, name if n == 1 else "{} ({})".format(name, n))
        try:
            os.mkdir(path)
            return path
        except FileExistsError:
            continue
    raise RuntimeError("Could not create a new folder in " + parent)


def grab(project, timeline, batches, tc):
    """Grab each (album name, shots) into a new album. Return ([(album, [(shot, still)])], failed rows)."""
    gallery = project.GetGallery()
    old_album, old_tc, old_page = gallery.GetCurrentStillAlbum(), timeline.GetCurrentTimecode(), resolve.GetCurrentPage()
    done, failed = [], []
    try:
        for album_name, shots in batches:
            album = gallery.CreateGalleryStillAlbum()
            if not album:
                raise RuntimeError("Resolve could not create a Gallery album.")
            gallery.SetAlbumName(album, album_name)
            if not gallery.SetCurrentStillAlbum(album) or not resolve.OpenPage("color"):
                raise RuntimeError("Resolve could not open the new album on the Color page.")
            grabbed = []
            for shot in shots:
                for _ in range(40):     # right after a page change Resolve can ignore the first try
                    timeline.SetCurrentTimecode(tc(shot["frame"]))
                    if timeline.GetCurrentTimecode() == tc(shot["frame"]) and timeline.GetCurrentVideoItem():
                        break
                    time.sleep(0.05)
                if timeline.GetCurrentTimecode() != tc(shot["frame"]):
                    failed.append((shot, "the playhead did not get to this frame"))
                    continue
                still = timeline.GrabStill()
                if still:
                    grabbed.append((shot, still))
                else:
                    failed.append((shot, "Resolve did not grab a still"))
            done.append((album, grabbed))
    finally:
        if old_album:
            gallery.SetCurrentStillAlbum(old_album)
        timeline.SetCurrentTimecode(old_tc)
        if old_page:
            resolve.OpenPage(old_page)
    return done, failed


def export(album, grabbed, folder, extension, tc, first=1):
    """Export the stills one by one, so each file gets the name of its shot. Return (files, failed rows)."""
    files, failed = [], []
    for number, (shot, still) in enumerate(grabbed, first):
        before = set(os.listdir(folder))
        ok = album.ExportStills([still], folder, "still", extension)
        fresh = sorted(set(os.listdir(folder)) - before)
        images = [f for f in fresh if f.lower().endswith("." + extension)]
        for f in fresh:
            if f.lower().endswith(".drx"):      # the grade; made by this export
                os.remove(os.path.join(folder, f))
        if not ok or len(images) != 1:
            failed.append((shot, "Resolve did not export it (the still is in the album)"))
            continue
        path = os.path.join(folder, file_name(number, shot, tc) + "." + extension)
        os.rename(os.path.join(folder, images[0]), path)
        files.append((shot, path))
    return files, failed


def contact_sheets(files, folder, name, grid, tc, number=1):
    """Make grid x grid JPG pages. Return their paths. Needs Pillow."""
    width, gap, label = 3840 // grid, 24, 56
    with Image.open(files[0][1]) as first:
        height = max(1, round((width - gap) * first.height / first.width))
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    pages = []
    for start in range(0, len(files), grid * grid):
        part = files[start:start + grid * grid]
        rows = -(-len(part) // grid)
        sheet = Image.new("RGB", (width * grid + gap, (height + label) * rows + gap), (18, 18, 18))
        draw = ImageDraw.Draw(sheet)
        for i, (shot, path) in enumerate(part):
            x, y = gap + i % grid * width, gap + i // grid * (height + label)
            with Image.open(path) as image:
                small = ImageOps.contain(image.convert("RGB"), (width - gap, height))
            sheet.paste(small, (x + (width - gap - small.width) // 2, y + (height - small.height) // 2))
            text = "{:03d}  {}  {}".format(number + start + i, shot["name"], tc(shot["frame"]))
            while len(text) > 8 and draw.textlength(text, font=font) > width - gap:
                text = text[:-4] + "..."
            draw.text((x, y + height + 8), text, fill=(200, 200, 200), font=font)
        path = os.path.join(folder, "{} sheet {:02d}.jpg".format(name, len(pages) + 1))
        sheet.save(path, quality=92)
        pages.append(path)
    return pages


def make_pack(project, timeline, shots, tc, parent, extension, grid, split=False):
    """Grab, export and build the sheets. Return (summary lines, [(shot, path)], failed).
    split: one album, folder and contact sheet per color group."""
    name = time.strftime("ClientStills %Y-%m-%d %H%M")
    folder = new_folder(parent, name)
    name = os.path.basename(folder)
    if split:
        batches = [(group or NO_GROUP, part) for group, part in by_group(shots)]
        albums = ["{} - {}".format(name, label) for label, _ in batches]
    else:
        batches, albums = [(name, shots)], [name]
    done, failed = grab(project, timeline, [(album, part) for album, (_, part) in zip(albums, batches)], tc)
    files, number, pages, sheet_error = [], 1, 0, ""
    for (label, _), (album, grabbed) in zip(batches, done):
        target = new_folder(folder, safe_name(label, "group")) if split else folder
        exported, not_exported = export(album, grabbed, target, extension, tc, number)
        files += exported
        failed += not_exported
        if grid and Image is not None and exported:
            try:
                pages += len(contact_sheets(exported, target, os.path.basename(target), grid, tc, number))
            except Exception as error:
                sheet_error = "{}: {}".format(type(error).__name__, error)
        number += len(grabbed)
    stills = sum(len(grabbed) for _, grabbed in done)
    lines = ["Exported {} of {} still(s) -> {}".format(len(files), len(shots), folder)]
    if split:
        lines.append("Gallery albums and folders: one per color group, {} in all ({} still(s))".format(len(done), stills))
    else:
        lines.append("Gallery album: {} ({} still(s))".format(name, stills))
    if grid and Image is None:
        lines.append("NO CONTACT SHEET: Pillow is not installed in Resolve's Python.")
    elif grid:
        if pages:
            lines.append("Contact sheet: {} page(s)".format(pages))
        if sheet_error:
            lines.append("NO CONTACT SHEET for at least one folder: " + sheet_error)
    return lines, files, failed


def window(title, message):
    tri_log("[TriTran Client Still Pack] " + title + "\n" + message)
    if not SHOW_WINDOW:
        return
    ui = fusion.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    win = dispatcher.AddWindow(
        {"ID": "TriTranStillMsg", "WindowTitle": "TriTran Client Still Pack", "Geometry": [640, 320, 620, 300]},
        [ui.VGroup({"Spacing": 10}, [
            ui.Label({"Text": "<h2>" + html.escape(title) + "</h2>", "Weight": 0}),
            ui.TextEdit({"ID": "Body", "PlainText": message, "ReadOnly": True, "Weight": 1}),
            ui.Button({"ID": "OK", "Text": "OK", "Weight": 0}),
        ])])
    win.On.OK.Clicked = lambda ev: dispatcher.ExitLoop()
    win.On.TriTranStillMsg.Close = lambda ev: dispatcher.ExitLoop()
    win.Show()
    tri_run(dispatcher)
    win.Hide()


def main():
    project = resolve.GetProjectManager().GetCurrentProject()
    timeline = project.GetCurrentTimeline() if project else None
    if timeline is None:
        window("No timeline", "Open a timeline first.")
        return
    tc = tri_timecode(project, timeline)

    def scan(index, only=None, split=False):
        clips = collect(timeline)
        if index < len(MODES):
            shots, skipped = plan_shots(clips, MODES[index][0], only, split)
            title = MODES[index][1]
        else:
            color = MARKER_COLORS[index - len(MODES)]
            shots, skipped = plan_markers(clips, timeline.GetMarkers(), color, timeline.GetStartFrame(), only)
            title = "One per {} timeline marker".format(color)
        title = "{}  |  {}".format(timeline.GetName(), title)
        if only is not None:
            title += "  |  color group: " + (only or "none")
        if split:
            shots = [s for _, part in by_group(shots) for s in part]
        return shots, report(shots, skipped, tc, title, split), table(shots, skipped, tc, title, split)

    if not SHOW_WINDOW:
        tri_log("[TriTran Client Still Pack] preview only\n" + scan(0)[1])
        return

    view = TriView(None, timeline.GetUniqueId(), "StillPack", timeline.GetName(), first="Clip / Still")
    ui = view.ui = fusion.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    state = {"text": None}
    win = dispatcher.AddWindow(
        {"ID": "TriTranStills", "WindowTitle": "TriTran Client Still Pack", "Geometry": [300, 90, 1300, 880]},
        [ui.VGroup({"Spacing": 8}, [
            ui.HGroup({"Weight": 0, "Spacing": 8}, [
                ui.Label({"Text": "Stills:", "Weight": 0}),
                ui.ComboBox({"ID": "Mode", "Weight": 1}),
                ui.Label({"Text": "Format:", "Weight": 0}),
                ui.ComboBox({"ID": "Format", "Weight": 0}),
                ui.Label({"Text": "Contact sheet:", "Weight": 0}),
                ui.ComboBox({"ID": "Sheet", "Weight": 0.2}),
            ]),
            ui.HGroup({"Weight": 0, "Spacing": 8}, [
                ui.Label({"Text": "Color group:", "Weight": 0}),
                ui.ComboBox({"ID": "Group", "Weight": 1}),
                ui.CheckBox({"ID": "Split", "Text": "Separate by color group (album + folder each)", "Weight": 0}),
            ]),
            ui.Label({"ID": "Pillow", "Weight": 0, "Text": "" if Image else
                      "No contact sheet possible: Pillow is not installed in Resolve's Python. Stills still work."}),
        ] + view.widgets() + [
            ui.HGroup({"Weight": 0, "Spacing": 8}, view.tools()),
            ui.HGroup({"Weight": 0, "Spacing": 8}, [
                ui.Button({"ID": "Preview", "Text": "Refresh List"}),
                ui.Button({"ID": "Make", "Text": "Make Stills..."}),
                ui.Button({"ID": "Close", "Text": "Close"}),
            ]),
        ])])
    view.bind(win)
    for _, label in MODES:
        win.Find("Mode").AddItem(label)
    used = [m.get("color") for m in (timeline.GetMarkers() or {}).values()]
    for color in MARKER_COLORS:
        win.Find("Mode").AddItem("Timeline markers: {}{}".format(
            color, "  ({})".format(used.count(color)) if color in used else ""))
    for box, labels in (("Format", ("JPG", "PNG")), ("Sheet", ("Off", "3x3", "4x4") if Image else ("Off",))):
        for label in labels:
            win.Find(box).AddItem(label)

    in_group = [c["group"] for c in collect(timeline) if c["media"]]
    names = sorted(set(filter(None, in_group)), key=str.lower)
    choices = [("All clips" if names else "All clips (no color groups on this timeline)", None)]
    if names:
        choices += [("{}  ({})".format(n, in_group.count(n)), n) for n in names]
        if "" in in_group:
            choices.append(("Not in a group  ({})".format(in_group.count("")), ""))
    for label, _ in choices:
        win.Find("Group").AddItem(label)
    win.Find("Group").Enabled = win.Find("Split").Enabled = bool(names)

    def options():
        return (int(win.Find("Mode").CurrentIndex), choices[max(0, int(win.Find("Group").CurrentIndex))][1],
                bool(win.Find("Split").Checked))

    def guarded(action):
        def handler(ev):
            try:
                action()
            except Exception as error:
                state["text"] = None                # never leave a preview that looks current
                view.show(["<font color='#ff8a80'><b>Stopped by an error</b></font>"], [], "")
                view.say("{}: {}\n\nNo grade or edit was changed. A new album or folder may exist.".format(
                    type(error).__name__, error))
        return handler

    def preview():
        _, state["text"], shown = scan(*options())
        view.show(*shown, state["text"])

    def make():
        if state["text"] is None:               # the list shows results or an error, not a preview
            preview()
            view.say("Check the list, then click Make Stills again.")
            return
        # with no start folder the chooser opens in C:\Windows\System32
        parent = fusion.RequestDir(os.path.join(os.path.expanduser("~"), "Documents", ""))
        if not parent:
            return
        now = resolve.GetProjectManager().GetCurrentProject()
        now_tl = now.GetCurrentTimeline() if now else None
        if now_tl is None or now_tl.GetUniqueId() != timeline.GetUniqueId() or now.IsRenderingInProgress():
            view.say("Not started: the active timeline changed or a render started. Run again.")
            return
        chosen = options()
        shots, text, shown = scan(*chosen)
        if text != state["text"]:
            state["text"] = text
            view.show(*shown, text)
            view.say("Not started: the timeline is different from the list you saw.\n"
                     "Check the new list, then click again.")
        elif not shots:
            view.say("Nothing to grab.")
        else:
            extension = ("jpg", "png")[int(win.Find("Format").CurrentIndex)]
            grid = (0, 3, 4)[int(win.Find("Sheet").CurrentIndex)]
            view.say("Working... {} still(s)".format(len(shots)))
            lines, files, failed = make_pack(now, now_tl, shots, tc, parent, extension, grid, chosen[2])

            def row(shot, detail, path):
                return tri_row(shot["name"], tc(shot["frame"]), shot["track"], detail, path)

            sections = []
            if failed:
                sections.append(tri_section("\u2716 NOT DONE", [row(s, why, s["path"]) for s, why in failed], "fix"))
            if chosen[2] and files:
                paths = {id(s): f for s, f in files}
                for group, part in by_group([s for s, _ in files]):
                    sections.append(tri_section("EXPORTED - " + (group or NO_GROUP),
                                                [row(s, os.path.basename(paths[id(s)]), paths[id(s)]) for s in part], "ok"))
            else:
                sections.append(tri_section("EXPORTED", [row(s, os.path.basename(f), f) for s, f in files], "ok"))
            view.show(["<b>{}</b>".format(html.escape(lines[0]))] + [html.escape(x) for x in lines[1:]], sections)
            state["text"] = None                    # the list now shows results: ask again before another run

    win.On.Mode.CurrentIndexChanged = guarded(preview)
    win.On.Group.CurrentIndexChanged = guarded(preview)
    win.On.Split.Clicked = guarded(preview)
    win.On.Preview.Clicked = guarded(preview)
    win.On.Make.Clicked = guarded(make)
    win.On.Close.Clicked = lambda ev: dispatcher.ExitLoop()
    win.On.TriTranStills.Close = lambda ev: dispatcher.ExitLoop()
    guarded(preview)(None)
    win.Show()
    tri_run(dispatcher)
    win.Hide()


if "resolve" in globals():
    try:
        main()
    except Exception as error:      # never stop without telling the user
        window("Stopped by an error", "{}: {}\n\nNo grade or edit was changed.".format(type(error).__name__, error))
