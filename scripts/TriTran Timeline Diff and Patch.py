"""TriTran Timeline Diff and Patch for DaVinci Resolve.

Workspace > Scripts > TriTran Timeline Diff and Patch. Compares the open timeline
(e.g. a new editor cut) with an older reference timeline (e.g. the graded cut) by
source media, source In/Out, clip speed and retime curve (speed ramps):

  - NEW SHOT       The source is not in the old timeline, or the old timeline
                   uses a completely different range of it.
                   -> Clip Color: Orange  |  Timeline Marker: Red ("NEW SHOT")
  - TRIMMED / MOD  Overlaps an old shot from the same source, but Source In/Out
                   moved by more than +/-1 frame, or the speed or speed ramp is
                   different.
                   -> Clip Color: Yellow  |  Timeline Marker: Yellow ("TRIMMED")
  - EXACT MATCH    Same source, Source In/Out (+/-1 frame), speed and retime curve.
                   -> Left untouched.

It also lists, without tagging them:

  - REMOVED        A shot of the old timeline that no shot of the new one comes from.
  - MOVED          A kept shot whose order against the other kept shots changed.
                   The fewest shots that explain the new order are listed. A moved
                   shot is also counted as unchanged or trimmed.

How a source is recognised: by its full file path. If the path is not in the old
timeline, by file name + Start TC + number of frames together (moved media). The
file name alone is never enough: many cameras restart at C0001. Those matches,
and same-named files that did not match, are listed in the report.

Speed ramps are not in the scripting API, so each timeline is exported to a
temporary FCPXML file (deleted right after) and the retime curves are compared.
Clips that could not be checked this way are listed in the report.

The result is a grouped list: click a shot to move the playhead to it.

Nothing is changed until you review the report and click a tag button. Tagging
replaces the clip color of the listed clips and adds timeline markers. A frame
that already has a marker keeps it. No grade, node or edit is ever modified.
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
            folder = fusion.RequestDir()
            if folder:
                self.say("Saved: " + tri_save(folder, self.prefix, self.name, self.text))
        except OSError as error:
            self.say("Could not save: {}".format(error))
# <<< TriTran report window <<<

import shutil
import tempfile
import xml.etree.ElementTree as ElementTree
from fractions import Fraction

SHOW_WINDOW = True          # False = compare with first other timeline, print to Console
FRAME_TOLERANCE = 1         # +/- frames tolerated for EDL/XML rounding


def source_identity(item):
    """Return (key, moved-media key or None, file name); key is None for a title / generator."""
    media = item.GetMediaPoolItem()
    if media is None:
        return None, None, item.GetName()
    props = media.GetClipProperty() or {}
    path = tri_path(props.get("File Path"))
    name = str(props.get("File Name") or "").strip()
    start, frames = str(props.get("Start TC") or "").strip(), str(props.get("Frames") or "").strip()
    if path:
        key = "path:" + os.path.normcase(os.path.normpath(path))
    else:                               # compound clip, nested timeline...
        key = "id:" + str(media.GetMediaId() or item.GetName())
    moved = (name.lower(), start, frames) if name and start and frames else None
    return key, moved, name or item.GetName()


def clip_speed(item):
    try:
        return round(float((item.GetSpeed() or {})["Percentage"]), 2)
    except Exception:
        return None


def source_range(item):
    """Return (in, out) in source frames; out is the first frame not used.

    From the source times, because GetSourceStartFrame / GetSourceEndFrame are rounded:
    in Resolve 21.1.1 a cut at frame 101 can read as 100, and the end is off by one at random.
    """
    fps = float(item.GetMediaPoolItem().GetClipProperty("FPS") or 0)
    if fps <= 0:
        raise ValueError("no frame rate")
    a, b = sorted((float(item.GetSourceStartTime()) * fps, float(item.GetSourceEndTime()) * fps))
    return round(a, 2), round(b, 2)


def xml_time(element, name):
    """An FCPXML time such as "86879/24s" as seconds."""
    return Fraction((element.get(name) or "0s").rstrip("s"))


def retime_of(element, frame):
    """Return the retime of one FCPXML clip: (source frames from its first frame, smoothing, length).

    "frame" is the timeline frame duration. A clip without a timeMap plays at 100%.
    """
    length = int(round(xml_time(element, "duration") / frame))
    time_map = element.find("timeMap")
    points = sorted((xml_time(p, "time"), xml_time(p, "value"), p) for p in
                    (time_map.findall("timept") if time_map is not None else []))
    if len(points) < 2:
        return [float(u) for u in range(length)], [], length
    start = xml_time(element, "start")
    values, k = [], 0
    for u in range(length):
        t = start + u * frame
        while k < len(points) - 2 and t > points[k + 1][0]:
            k += 1
        (t0, v0), (t1, v1) = points[k][:2], points[k + 1][:2]
        values.append(v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0))
    smooth = []
    for t, _, p in points:
        at = (t - start) / frame
        if p.get("interp") not in (None, "linear") and -FRAME_TOLERANCE <= at <= length + FRAME_TOLERANCE:
            smooth.append((float(at), float(xml_time(p, "inTime") / frame), float(xml_time(p, "outTime") / frame)))
    return [float((v - values[0]) / frame) for v in values], smooth, length


def read_retimes(timeline):
    """{(video track, frame from the timeline start): retime} from an FCPXML export; None if it failed."""
    folder = tempfile.mkdtemp(prefix="tritran_diff_")
    try:
        path = os.path.join(folder, "timeline.fcpxml")
        if not timeline.Export(path, resolve.EXPORT_FCPXML_1_9, resolve.EXPORT_NONE):
            return None
        root = ElementTree.parse(path).getroot()
        sequence = root.find(".//project/sequence")
        formats = {f.get("id"): f for f in root.iter("format")}
        frame = xml_time(formats[sequence.get("format")], "frameDuration")
        origin = xml_time(sequence, "tcStart")
        found = {}

        def walk(element, at, lane):
            if element.tag == "transition":
                return
            if element.tag != "gap" and lane >= 0:          # negative lanes are audio
                found[(lane + 1, int(round((at - origin) / frame)))] = retime_of(element, frame)
            for child in element:                           # connected clips: the upper tracks
                if child.get("lane") is not None:
                    walk(child, at + xml_time(child, "offset") - xml_time(element, "start"),
                         lane + int(child.get("lane")))

        for child in sequence.find("spine"):
            walk(child, xml_time(child, "offset"), 0)
        return found
    except Exception as error:
        print("TriTran Diff: speed ramps not checked for '{}': {}".format(timeline.GetName(), error))
        return None
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def is_ramp(retime):
    """True if the speed changes inside the clip."""
    values = retime[0] if retime else []
    if len(values) < 3:
        return False
    step = values[-1] / (len(values) - 1)
    return any(abs(v - step * u) > FRAME_TOLERANCE + 0.01 for u, v in enumerate(values))


def retime_diff(old, new, tol=FRAME_TOLERANCE):
    """Return "" if two clips retime their source the same way (or one is unknown), else what differs."""
    if old is None or new is None:
        return ""
    (a, smooth_a, len_a), (b, smooth_b, len_b) = old, new
    if not a or not b:
        return ""
    worst = max(abs(x - y) for x, y in zip(a, b))
    if worst > tol + 0.01:
        return "speed ramp / retime differs (up to {:.0f} source frames)".format(worst)
    rate = abs(a[-1]) / max(len_a - 1, 1)                  # source frames per timeline frame
    length_tol = 2 * tol / rate if rate >= 0.1 else 2 * tol
    if abs(a[-1] - b[-1]) > 2 * tol + 0.01 or abs(len_a - len_b) > length_tol + 0.01:
        return "retimed length differs ({} -> {} frames)".format(len_a, len_b)
    if len(smooth_a) != len(smooth_b) or any(
            abs(x - y) > tol + 0.01 for p, q in zip(smooth_a, smooth_b) for x, y in zip(p, q)):
        return "speed ramp smoothing differs"
    return ""


def collect_clips(timeline, retimes=None):
    """Return (clips, clips whose source range could not be read) for all video tracks.

    "retime" of a clip is None when the FCPXML export has no matching clip.
    """
    out, unread = [], []
    for track in range(1, int(timeline.GetTrackCount("video") or 0) + 1):
        for item in timeline.GetItemListInTrack("video", track) or []:
            key, moved, fname = source_identity(item)
            if key is None:
                continue                # title / generator / adjustment clip / transition
            try:
                src = source_range(item)
            except Exception:
                unread.append({"track": track, "start": int(item.GetStart()), "name": item.GetName()})
                continue
            retime = (retimes or {}).get((track, int(item.GetStart()) - int(timeline.GetStartFrame())))
            if retime and abs(retime[2] - int(item.GetDuration())) > FRAME_TOLERANCE:
                retime = None
            out.append({
                "retime": retime,
                "item": item, "track": track, "start": int(item.GetStart()), "name": item.GetName(),
                "file": fname, "key": key, "moved": moved, "src_in": src[0], "src_out": src[1],
                "speed": clip_speed(item),
                "path": tri_path(item.GetMediaPoolItem().GetClipProperty("File Path")),
            })
    out.sort(key=lambda c: (c["start"], c["track"]))
    return out, unread


def classify(clip, spans, tol=FRAME_TOLERANCE):
    """Compare one clip with the old (in, out, speed, retime) spans of its source. Return (kind, reason)."""
    s0, s1, speed, retime = clip["src_in"], clip["src_out"], clip["speed"], clip.get("retime")
    same = [r for r in spans if abs(s0 - r[0]) <= tol and abs(s1 - r[1]) <= tol]
    same_speed = [r for r in same if r[2] == speed]
    if any(not retime_diff(r[3], retime) for r in same_speed):
        return "exact", ""
    if same_speed:
        return "trimmed", "same range and speed, but " + retime_diff(same_speed[0][3], retime)
    if same:
        if speed is None or same[0][2] is None:
            return "trimmed", "same range, but the speed could not be read: check"
        return "trimmed", "speed {:g}% -> {:g}%{}".format(
            same[0][2], speed, " (speed ramp)" if is_ramp(retime) else "")
    best = max(spans, key=lambda r: min(s1, r[1]) - max(s0, r[0]))
    if min(s1, best[1]) <= max(s0, best[0]):
        return "new", "new range on existing source ({:.0f} source frames)".format(s1 - s0)
    reason = "in {:+.0f}f, out {:+.0f}f vs old cut".format(s0 - best[0], s1 - best[1])
    if best[2] != speed and None not in (best[2], speed):
        reason += ", speed {:g}% -> {:g}%".format(best[2], speed)
    if is_ramp(retime) or is_ramp(best[3]):
        reason += " (speed ramp: check)"
    return "trimmed", reason


def pathless(ref_clips):
    """{moved-media key: indexes of old clips without a file path}.

    A retimed clip imported from XML arrives as a compound clip, so it has no path
    even though the new cut may use the file itself.
    """
    out = {}
    for j, r in enumerate(ref_clips):
        if r["moved"] and not r["key"].startswith("path:"):
            out.setdefault(r["moved"], []).append(j)
    return out


def pair_clips(ref_clips, cur_clips, tol=FRAME_TOLERANCE):
    """For each new-cut clip return the index of the old shot it comes from, or None.

    Also return {old index: new index} with the first new clip that took each old shot.
    """
    by_key, by_moved = {}, {}
    for j, r in enumerate(ref_clips):
        by_key.setdefault(r["key"], []).append(j)
        if r["moved"]:
            by_moved.setdefault(r["moved"], []).append(j)
    loose = pathless(ref_clips)
    candidates = []
    for c in cur_clips:
        own = list(by_key.get(c["key"], []))
        own += [j for j in loose.get(c["moved"], []) if j not in own]
        candidates.append(own or by_moved.get(c["moved"]) or [])

    def overlap(c, j):
        return min(c["src_out"], ref_clips[j]["src_out"]) - max(c["src_in"], ref_clips[j]["src_in"])

    def exact(c, j):
        r = ref_clips[j]
        return (abs(c["src_in"] - r["src_in"]) <= tol and abs(c["src_out"] - r["src_out"]) <= tol
                and c["speed"] == r["speed"] and not retime_diff(r.get("retime"), c.get("retime")))

    match, first = [None] * len(cur_clips), {}
    for i, c in enumerate(cur_clips):               # identical shots first, in timeline order
        j = next((j for j in candidates[i] if j not in first and exact(c, j)), None)
        if j is not None:
            match[i], first[j] = j, i
    for i, c in enumerate(cur_clips):               # then trimmed ones: a free old shot, the largest overlap
        if match[i] is None:
            near = [j for j in candidates[i] if overlap(c, j) > 0]
            if near:
                match[i] = max(near, key=lambda j: (j not in first, overlap(c, j)))
                first.setdefault(match[i], i)
    return match, first


def moved_shots(cur_clips, first):
    """Return the new-cut indexes to call moved: all but the longest run that kept the old order."""
    seq = sorted((i, j) for j, i in first.items())          # new-cut order, old index
    best, back = [], []
    for k, (i, j) in enumerate(seq):
        length = cur_clips[i]["src_out"] - cur_clips[i]["src_in"]
        score, prev = (1, length), None
        for m in range(k):
            if seq[m][1] < j and (best[m][0] + 1, best[m][1] + length) > score:
                score, prev = (best[m][0] + 1, best[m][1] + length), m
        best.append(score)
        back.append(prev)
    kept, k = set(), max(range(len(seq)), key=best.__getitem__) if seq else None
    while k is not None:
        kept.add(seq[k][0])
        k = back[k]
    return [i for i, _ in seq if i not in kept]


def diff_timelines(project, current_tl, ref_tl):
    """Compare current_tl with ref_tl. Return the lists, the table sections and the plain report."""
    tc = tri_timecode(project, current_tl)
    ref_tc = tri_timecode(project, ref_tl)
    ref_retimes, cur_retimes = read_retimes(ref_tl), read_retimes(current_tl)
    ref_clips, ref_unread = collect_clips(ref_tl, ref_retimes)
    cur_clips, cur_unread = collect_clips(current_tl, cur_retimes)

    by_key, by_moved, old_path, names = {}, {}, {}, set()
    for c in ref_clips:
        span = (c["src_in"], c["src_out"], c["speed"], c["retime"])
        by_key.setdefault(c["key"], []).append(span)
        if c["moved"]:
            by_moved.setdefault(c["moved"], []).append(span)
            old_path.setdefault(c["moved"], c["path"])
        names.add(c["file"].lower())

    found = {"exact": [], "trimmed": [], "new": []}
    moved = []
    loose = {m: [(r["src_in"], r["src_out"], r["speed"], r["retime"]) for r in (ref_clips[j] for j in found_at)]
             for m, found_at in pathless(ref_clips).items()}
    for c in cur_clips:
        own = by_key.get(c["key"], [])
        extra = loose.get(c["moved"], []) if c["key"].startswith("path:") else []
        spans = own + extra
        if extra and (not own or classify(c, own)[0] != classify(c, spans)[0]):
            moved.append(c)
        if not spans and c["moved"] in by_moved:
            spans = by_moved[c["moved"]]
            moved.append(c)
        if spans:
            kind, c["reason"] = classify(c, spans)
        else:
            kind, c["reason"] = "new", "new source file"
            if c["file"].lower() in names:
                c["reason"] += " (the old cut has another file with this name: check)"
        found[kind].append(c)

    def row(c, detail, more=""):
        return tri_row(c["name"], tc(c["start"]), c["track"], detail, c["path"], more)

    match, first = pair_clips(ref_clips, cur_clips)

    def used_elsewhere(r):
        return any((c["key"] == r["key"] or (c["moved"] and c["moved"] == r["moved"]))
                   and min(c["src_out"], r["src_out"]) > max(c["src_in"], r["src_in"]) for c in cur_clips)

    removed = [r for j, r in enumerate(ref_clips) if j not in first]
    # no timecode, like the unread old clips: the shot has no place in the current timeline
    removed_rows = [tri_row(r["name"], "", r["track"], "old timeline at {}{}".format(
        ref_tc(r["start"]), "; part of its source range is still used: check" if used_elsewhere(r) else ""),
        r["path"]) for r in removed]
    reordered = moved_shots(cur_clips, first)
    reordered_rows = [row(cur_clips[i], "old cut: shot {} at {}  ->  new cut: shot {}".format(
        match[i] + 1, ref_tc(ref_clips[match[i]]["start"]), i + 1)) for i in reordered]

    def tagged(c):
        color = c["item"].GetClipColor()
        more = "Clip color now: {} (tagging replaces it)".format(color) if color else ""
        return row(c, c["reason"], more)

    colored = sum(1 for c in found["new"] + found["trimmed"] if c["item"].GetClipColor())
    unread = [row(dict(c, path=""), "current timeline: source range not readable, not compared") for c in cur_unread]
    # no timecode: a click must not jump to that time in the current timeline
    unread += [tri_row(c["name"], "", c["track"], "old timeline at {}: source range not readable".format(
        ref_tc(c["start"]))) for c in ref_unread]

    unchecked = [row(c, "current timeline: speed ramp not checked") for c in cur_clips if c["retime"] is None]
    unchecked += [tri_row(c["name"], "", c["track"], "old timeline at {}: speed ramp not checked".format(
        ref_tc(c["start"])), c["path"]) for c in ref_clips if c["retime"] is None]

    def by_name(c):
        old = old_path.get(c["moved"]) or ""
        why = "another folder" if c["path"] and old else "no file path (compound or retimed XML clip)"
        return row(c, why + ": matched by file name + Start TC + frames", "Old cut used: " + old if old else "")

    sections = []
    if found["new"]:
        sections.append(tri_section("NEW SHOTS", [tagged(c) for c in found["new"]], note="Tag: Orange clip, red marker",
                                    rgb=(0.55, 0.27, 0.05)))
    if found["trimmed"]:
        sections.append(tri_section("TRIMMED / CHANGED", [tagged(c) for c in found["trimmed"]],
                                    note="Tag: Yellow clip, yellow marker", rgb=(0.45, 0.37, 0.04)))
    if removed_rows:
        note = "Not in the new cut. Nothing to tag"
        if cur_unread:
            note += ". Some new clips could not be read, so check by eye"
        sections.append(tri_section("REMOVED SHOTS", removed_rows, note=note, rgb=(0.50, 0.11, 0.11)))
    if reordered_rows:
        sections.append(tri_section("MOVED (ORDER CHANGED)", reordered_rows,
                                    note="Not tagged. Also listed as unchanged or trimmed", rgb=(0.12, 0.25, 0.50)))
    if moved:
        sections.append(tri_section("\u26a0 CONFIRM: MATCHED BY NAME", [by_name(c) for c in moved],
                                    "check", "Also listed above if it changed"))
    if unread:
        sections.append(tri_section("\u26a0 COULD NOT READ", unread, "check", "Compare these by eye"))
    if unchecked:
        sections.append(tri_section("\u26a0 SPEED RAMP NOT CHECKED", unchecked, "check",
                                    "Range and speed were compared; check ramps by eye"))
    if found["exact"]:
        sections.append(tri_section("UNCHANGED", [row(c, "same source, In/Out, speed and retime" if c["retime"] else
                                                      "same source, In/Out and speed") for c in found["exact"]],
                                    "info", "Left untouched", open=False))

    counts = (len(found["new"]), len(found["trimmed"]), len(removed), len(reordered), len(found["exact"]))
    head = ["<b>{}</b> ({} clips) compared with <b>{}</b> ({} clips)".format(
        html.escape(current_tl.GetName()), len(cur_clips), html.escape(ref_tl.GetName()), len(ref_clips)),
        "<font color='#ffab57'>NEW {}</font>&nbsp;&nbsp;&nbsp;&nbsp;<font color='#ffd75f'>TRIMMED {}</font>"
        "&nbsp;&nbsp;&nbsp;&nbsp;<font color='#ff8a80'>REMOVED {}</font>&nbsp;&nbsp;&nbsp;&nbsp;"
        "<font color='#8ab4ff'>MOVED {}</font>&nbsp;&nbsp;&nbsp;&nbsp;<font color='#7ddc9a'>UNCHANGED {}</font>".format(
            *counts)]
    plain = ["CURRENT (new cut):  {}  ({} clip(s))".format(current_tl.GetName(), len(cur_clips)),
             "REFERENCE (old):    {}  ({} clip(s))".format(ref_tl.GetName(), len(ref_clips)),
             "NEW: {}    TRIMMED / CHANGED: {}    REMOVED: {}    MOVED: {}    UNCHANGED: {}".format(*counts)]
    if colored:
        note = "{} of the listed clip(s) already have a clip color. Tagging replaces it.".format(colored)
        head.append(note)
        plain.append(note)
    if unchecked:
        note = "Speed ramps could not be checked on {} clip(s).".format(len(unchecked))
        head.append(note)
        plain.append(note)
    if not (found["new"] or found["trimmed"] or removed or reordered or unread or unchecked):
        head.append("<font color='#7ddc9a'>\u2713 Every clip matches the old cut.</font>")
    found.update(moved=moved, removed=removed, reordered=[cur_clips[i] for i in reordered], unread=unread, head=head, sections=sections, report=tri_report(plain, sections))
    return found


def marker_plan(found, tl_start):
    """One marker per frame: {frame offset: (color, title, note)}. NEW wins over TRIMMED."""
    plan = {}
    for color, title, clips in (("Red", "NEW SHOT", found["new"]), ("Yellow", "TRIMMED", found["trimmed"])):
        for c in clips:
            note = "{} (V{}): {}".format(c["name"], c["track"], c["reason"])
            old = plan.get(c["start"] - tl_start)
            plan[c["start"] - tl_start] = (old[0], old[1], old[2] + "\n" + title + " " + note) if old else (
                color, title, note)
    return plan


def apply_tags(timeline, found, add_markers=True):
    """Set clip colors (Orange = new, Yellow = trimmed) and optional timeline markers."""
    done, refused = {"new": 0, "trimmed": 0}, []
    for kind, color in (("new", "Orange"), ("trimmed", "Yellow")):
        for c in found[kind]:
            if c["item"].SetClipColor(color):
                done[kind] += 1
            else:
                refused.append("  no clip color: V{}  {}".format(c["track"], c["name"]))
    lines = ["Tagged {} NEW shot(s) -> Orange".format(done["new"]),
             "Tagged {} TRIMMED shot(s) -> Yellow".format(done["trimmed"])]
    if add_markers:
        taken = set(int(f) for f in (timeline.GetMarkers() or {}))
        added = 0
        for frame, (color, title, note) in sorted(marker_plan(found, int(timeline.GetStartFrame())).items()):
            if frame in taken:
                refused.append("  no marker, that frame already has one: {}".format(note))
            elif timeline.AddMarker(frame, color, title, note, 1, "TriTranDiff"):
                added += 1
            else:
                refused.append("  marker refused: {}".format(note))
        lines.append("Added {} timeline marker(s) (Shift+Up / Shift+Down to jump).".format(added))
    if refused:
        lines += ["", "NOT DONE: {}".format(len(refused))] + refused
    return "\n".join(lines + ["", "No grade, node or edit was modified."])


def list_other_timelines(project, current_tl):
    cur_id = current_tl.GetUniqueId()
    others = []
    for i in range(1, int(project.GetTimelineCount() or 0) + 1):
        tl = project.GetTimelineByIndex(i)
        if tl is not None and tl.GetUniqueId() != cur_id:
            others.append(tl)
    return others


def show_message(title, message):
    print("[TriTran Timeline Diff] " + title + "\n" + message)
    if not SHOW_WINDOW:
        return
    ui = fusion.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    win = dispatcher.AddWindow(
        {"ID": "TriTranDiffMsg", "WindowTitle": "TriTran Timeline Diff and Patch", "Geometry": [640, 320, 620, 320]},
        [ui.VGroup({"Spacing": 10}, [
            ui.Label({"Text": "<h2>" + html.escape(title) + "</h2>", "Weight": 0}),
            ui.TextEdit({"ID": "Body", "PlainText": message, "ReadOnly": True, "Weight": 1}),
            ui.Button({"ID": "OK", "Text": "OK", "Weight": 0}),
        ])])
    win.On.OK.Clicked = lambda ev: dispatcher.ExitLoop()
    win.On.TriTranDiffMsg.Close = lambda ev: dispatcher.ExitLoop()
    win.Show()
    tri_run(dispatcher)
    win.Hide()


def main():
    project = resolve.GetProjectManager().GetCurrentProject()
    current_tl = project.GetCurrentTimeline() if project else None
    if current_tl is None:
        show_message("No timeline", "Open the NEW timeline you want to check first.")
        return
    others = list_other_timelines(project, current_tl)
    if not others:
        show_message("Only one timeline",
                     "This project only has one timeline ({}).\nImport or keep your previous timeline in the same project to compare.".format(current_tl.GetName()))
        return

    if not SHOW_WINDOW:
        res = diff_timelines(project, current_tl, others[0])
        print("[TriTran Timeline Diff]\n" + res["report"])
        return

    ui = fusion.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    state = {"diff": None, "ref": others[0]}

    view = TriView(ui, current_tl.GetUniqueId(), "TimelineDiff", current_tl.GetName(), first="Shot")
    win = dispatcher.AddWindow(
        {"ID": "TriTranDiff", "WindowTitle": "TriTran Timeline Diff and Patch", "Geometry": [300, 90, 1300, 880]},
        [ui.VGroup({"Spacing": 8}, [
            ui.HGroup({"Weight": 0, "Spacing": 8}, [
                ui.Label({"Text": "Old (already graded) timeline:", "Weight": 0}),
                ui.ComboBox({"ID": "RefCombo", "Weight": 1}),
                ui.Button({"ID": "Refresh", "Text": "Compare Again", "Weight": 0}),
            ]),
        ] + view.widgets() + [
            ui.HGroup({"Weight": 0, "Spacing": 8}, view.tools()),
            ui.HGroup({"Weight": 0, "Spacing": 8}, [
                ui.Button({"ID": "TagBoth", "Text": "Tag Colors + Timeline Markers"}),
                ui.Button({"ID": "TagColor", "Text": "Tag Clip Colors Only"}),
                ui.Button({"ID": "Close", "Text": "Close"}),
            ]),
        ])])
    view.bind(win)

    combo = win.Find("RefCombo")
    for tl in others:
        combo.AddItem(tl.GetName())

    def show(diff):
        state["diff"] = diff
        view.show(diff["head"], diff["sections"], diff["report"])

    def guarded(action):
        def handler(ev):
            try:
                action()
            except Exception as error:
                state["diff"] = None                # never leave an old list that looks current
                view.show(["<font color='#ff8a80'><b>Stopped by an error</b></font>"], [], "")
                view.say("{}: {}\n\nNo grade or edit was changed. Some clip colors or markers may already "
                         "be set.".format(type(error).__name__, error))
        return handler

    def run_compare():
        index = int(combo.CurrentIndex)
        if 0 <= index < len(others):
            state["ref"] = others[index]
            show(diff_timelines(project, current_tl, state["ref"]))

    def do_apply(add_markers):
        now = resolve.GetProjectManager().GetCurrentProject()
        now_tl = now.GetCurrentTimeline() if now else None
        if now_tl is None or now_tl.GetUniqueId() != current_tl.GetUniqueId() or now.IsRenderingInProgress():
            view.say("Not changed: the active timeline changed or a render started. Run again.")
            return
        fresh = diff_timelines(now, now_tl, state["ref"])
        if state["diff"] is None or fresh["report"] != state["diff"]["report"]:
            show(fresh)
            view.say("Not changed yet: the timelines are different from the list you saw.\n"
                     "Check the new list, then click again.")
        elif not fresh["new"] and not fresh["trimmed"]:
            view.say("Nothing to tag: no new or trimmed shot.")
        else:
            summary = apply_tags(now_tl, fresh, add_markers)
            show(diff_timelines(now, now_tl, state["ref"]))
            view.say(summary)

    win.On.RefCombo.CurrentIndexChanged = guarded(run_compare)
    win.On.Refresh.Clicked = guarded(run_compare)
    win.On.TagBoth.Clicked = guarded(lambda: do_apply(True))
    win.On.TagColor.Clicked = guarded(lambda: do_apply(False))
    win.On.Close.Clicked = lambda ev: dispatcher.ExitLoop()
    win.On.TriTranDiff.Close = lambda ev: dispatcher.ExitLoop()

    guarded(run_compare)(None)
    win.Show()
    tri_run(dispatcher)
    win.Hide()


if "resolve" in globals():
    try:
        main()
    except Exception as error:
        show_message("Stopped by an error", "{}: {}\n\nNo grade or edit was changed.".format(
            type(error).__name__, error))
