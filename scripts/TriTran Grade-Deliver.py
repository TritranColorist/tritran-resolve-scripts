"""TriTran Grade / Deliver switch for DaVinci Resolve.

Workspace > Scripts > TriTran Grade-Deliver. Each run flips the open project:

  GRADE    Timeline Proxy Resolution = Half, proxies used when they exist,
           Render Cache = Smart if it was off (User stays User).
  DELIVER  Timeline Proxy Resolution = Full, camera originals preferred.
           Render Cache is left as it is.

Resolve goes back to Full by itself after a render started at Half or Quarter.
The script remembers which projects it has in GRADE (%APPDATA%/TriTran/
gradedeliver.json), so the next run still goes to DELIVER.

Only these project settings are touched: no node, clip, timeline or cache path.
"""

import html
import json
import os

GRADE_RATIO = "half"        # "half" or "quarter"
SHOW_WINDOW = True          # False = only print to the Console

RATIO, PROXY, CACHE = "perfProxyResolutionRatio", "perfProxyMediaMode", "perfRenderCacheMode"
RATIO_NAMES = {"original": "Full", "half": "Half", "quarter": "Quarter"}
PROXY_NAMES = {"0": "Off", "1": "Prefer proxies", "2": "Prefer camera originals"}
CACHE_NAMES = {"none": "Off", "smart": "Smart", "user": "User"}
STATE_FILE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "TriTran", "gradedeliver.json")


def graded_projects():
    """Ids of the projects this script has in GRADE."""
    try:
        with open(STATE_FILE, encoding="utf-8") as handle:
            return set(json.load(handle))
    except (OSError, ValueError, TypeError):
        return set()


def remember(project_id, in_grade):
    ids = graded_projects()
    ids = ids | {project_id} if in_grade else ids - {project_id}
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w", encoding="utf-8") as handle:
            json.dump(sorted(ids), handle)
    except OSError as error:
        print("Could not save the GRADE marker: " + str(error))


def went_back(settings, in_grade):
    """True when Resolve reset a project that is in GRADE to Full on its own:
    after a render, or when the render cache mode changed."""
    return in_grade and str(settings.get(RATIO)) == "original" and str(settings.get(PROXY)) == "1"


def plan(settings, in_grade=False):
    """Return (mode, settings to change) for the project's current settings."""
    if str(settings.get(RATIO)) == "original" and not went_back(settings, in_grade):
        want = {RATIO: GRADE_RATIO, PROXY: "1"}
        if str(settings.get(CACHE)) == "none":
            want[CACHE] = "smart"
        mode = "GRADE"
    else:
        want = {RATIO: "original", PROXY: "2"}
        mode = "DELIVER"
    return mode, {k: v for k, v in want.items() if str(settings.get(k)) != v}


def apply(project, values):
    # Changing the render cache mode makes Resolve reset the proxy resolution
    # to Full (seen in 21.1.1), so the proxy resolution always goes last.
    # Changing it at Half or Quarter also throws away every Magic Mask track, so
    # go to Full first (only needed when old settings are put back).
    if CACHE in values and RATIO in values:
        project.SetSettings({RATIO: "original"})
    for key in sorted(values, key=lambda k: k == RATIO):
        project.SetSettings({key: values[key]})


def switch(project):
    """Flip the project. Returns (title, message)."""
    if project is None:
        return "No project", "Open a project first."
    if project.IsRenderingInProgress():
        return "Not changed", "Resolve is rendering. Run this again when it is done."
    before = project.GetSettings() or {}
    if RATIO not in before:
        return "Not changed", "This Resolve version does not expose Timeline Proxy Resolution."

    project_id = project.GetUniqueId()
    in_grade = project_id in graded_projects()
    mode, changes = plan(before, in_grade)
    apply(project, changes)

    # Trust what Resolve reports, not the return value.
    now = project.GetSettings() or {}
    failed = [k for k, v in changes.items() if str(now.get(k)) != v]
    if failed:
        apply(project, {k: str(before[k]) for k in (PROXY, CACHE, RATIO) if k in before})
        return "Not changed", "Resolve refused: " + ", ".join(failed) + ". Old settings put back."
    remember(project_id, mode == "GRADE")

    lines = [
        "Timeline Proxy Resolution: " + RATIO_NAMES.get(str(now.get(RATIO)), str(now.get(RATIO))),
        "Proxy media: " + PROXY_NAMES.get(str(now.get(PROXY)), str(now.get(PROXY))),
        "Render Cache: " + CACHE_NAMES.get(str(now.get(CACHE)), str(now.get(CACHE))),
        "Cache folder: " + (str(now.get("perfCacheClipsLocation") or "") or "Resolve default (first Media Storage drive)"),
    ]
    if mode == "GRADE":
        # Resolve 21.1.1 drops Magic Mask from renders started at Half or Quarter.
        lines.insert(0, "BEFORE RENDERING: run this again to go back to DELIVER.\n"
                        "A render started in GRADE loses every Magic Mask, with no error.\n"
                        "(TriTran Safe Render renders at Full by itself.)\n")
        lines.append("Check grain, sharpening and noise reduction in DELIVER.")
        lines.append("Do not change Playback > Render Cache in GRADE: Resolve then drops the Magic Mask tracking.")
    elif went_back(before, in_grade):
        lines.insert(0, "Resolve had already gone back to Full by itself.\n"
                        "If you rendered in GRADE, that file has no Magic Mask: render it again.\n")
    return mode + " mode", "\n".join(lines)


def rich(title, message):
    """Title and message for the window: the mode in color, warnings in orange."""
    color = {"GRADE mode": "#ffca5f", "DELIVER mode": "#7ddc9a"}.get(title, "#ff8a80")
    lines = []
    for line in message.split("\n"):
        text = html.escape(line)
        if line.startswith(("BEFORE RENDERING", "A render started", "Do not change", "Resolve had", "If you rendered")):
            text = "<font color='#ffca5f'><b>{}</b></font>".format(text)
        elif ": " in line and line.split(": ")[0] in ("Timeline Proxy Resolution", "Proxy media", "Render Cache"):
            name, value = text.split(": ", 1)
            text = "{}: <b>{}</b>".format(name, value)
        lines.append(text)
    return "<h1><font color='{}'>{}</font></h1>".format(color, html.escape(title)), "<br>".join(lines)


def show(title, message):
    print("[TriTran Grade-Deliver] " + title + "\n" + message)
    if not SHOW_WINDOW:
        return
    try:
        head, body = rich(title, message)
        ui = fusion.UIManager
        dispatcher = bmd.UIDispatcher(ui)
        window = dispatcher.AddWindow(
            {"ID": "TriTranGradeDeliver", "WindowTitle": "TriTran Grade / Deliver",
             "Geometry": [700, 400, 520, 330]},
            [ui.VGroup({"Spacing": 10}, [
                ui.Label({"Text": head, "Weight": 0}),
                ui.Label({"Text": body, "WordWrap": True, "Weight": 1}),
                ui.Button({"ID": "OK", "Text": "OK", "Weight": 0}),
            ])])
        close = lambda ev: dispatcher.ExitLoop()
        window.On.OK.Clicked = close
        window.On.TriTranGradeDeliver.Close = close
        window.Show()
        dispatcher.RunLoop()
        window.Hide()
    except Exception as error:  # the switch itself is already done
        print("Window not available: " + str(error))


def main():
    show(*switch(resolve.GetProjectManager().GetCurrentProject()))


if "resolve" in globals():
    try:
        main()
    except Exception as error:      # never stop without telling the user
        show("Stopped by an error", "{}: {}\n\nCheck Playback > Timeline Playback Resolution.".format(
            type(error).__name__, error))
