"""TriTran Safe Render for DaVinci Resolve.

Workspace > Scripts > TriTran Safe Render. Renders every job marked Ready in the
Render Queue of the open project:

  1. Timeline Proxy Resolution = Full, camera originals preferred.
     (Resolve 21.1.1 drops Magic Mask from renders started at Half or Quarter.)
  2. Renders the jobs and waits for them.
  3. Puts both settings back to what they were, also when a job fails.

Each job is listed with its size, frame rate and folder. Files that already exist
are listed first, and nothing is rendered until you choose Render anyway. After the
render, failed jobs are listed first and "Open Folder" shows the files.

Jobs that already ran (Complete, Failed, Cancelled) are left alone. To render one
again, right-click it in the Render Queue and clear its render status.
"""

import html
import os
import subprocess
import sys
import time

SHOW_WINDOW = True          # False = no windows: render at once, print to the Console
POLL_SECONDS = 1.0
START_TIMEOUT = 60          # seconds to wait for Resolve to begin the first job

RATIO, PROXY = "perfProxyResolutionRatio", "perfProxyMediaMode"
RATIO_NAMES = {"original": "Full", "half": "Half", "quarter": "Quarter"}
SAFE = {PROXY: "2", RATIO: "original"}


def put(project, values):
    """Set the values and return the keys Resolve did not accept."""
    for key in (PROXY, RATIO):          # the proxy resolution always goes last
        if key in values:
            project.SetSettings({key: values[key]})
    now = project.GetSettings() or {}
    return [k for k, v in values.items() if str(now.get(k)) != v]


def status(project, job_id):
    return project.GetRenderJobStatus(job_id) or {}


def ready_jobs(project):
    """Return (ready jobs, number of other jobs in the queue)."""
    jobs = project.GetRenderJobList() or []
    ready = [j for j in jobs if status(project, j["JobId"]).get("JobStatus") == "Ready"]
    return ready, len(jobs) - len(ready)


def describe(job):
    return "{}  >  {}".format(job.get("TimelineName", "?"), job.get("OutputFilename") or job.get("RenderJobName", "?"))


def details(job):
    """What will be written: size, frame rate, codec, preset. Only what Resolve reports."""
    facts = []
    if job.get("FormatWidth") and job.get("FormatHeight"):
        facts.append("{}x{}".format(job["FormatWidth"], job["FormatHeight"]))
    if job.get("FrameRate"):
        facts.append("{} fps".format(job["FrameRate"]))
    facts += [str(job[k]) for k in ("VideoFormat", "VideoCodec") if job.get(k)]
    if job.get("PresetName"):
        facts.append("preset " + str(job["PresetName"]))
    if job.get("IsExportAudio") is False:
        facts.append("NO AUDIO")
    if job.get("IsExportVideo") is False:
        facts.append("NO VIDEO")
    return ",  ".join(facts)


def listing(jobs):
    """One numbered block per job."""
    blocks = []
    for number, job in enumerate(jobs, 1):
        lines = ["{}.  {}".format(number, describe(job))]
        if details(job):
            lines.append("      " + details(job))
        if job.get("TargetDir"):
            lines.append("      " + job["TargetDir"])
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def open_folders(jobs):
    """Open every output folder of these jobs once."""
    for folder in sorted({j.get("TargetDir") or "" for j in jobs}):
        if os.path.isdir(folder):
            if sys.platform.startswith("win"):
                os.startfile(folder)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder])


def clashes(jobs):
    """Return the output files that exist already or that two jobs share."""
    found, seen = [], set()
    for job in jobs:
        if not job.get("OutputFilename"):
            continue
        path = os.path.join(job.get("TargetDir") or "", job["OutputFilename"])
        key = os.path.normcase(os.path.normpath(path))
        if key in seen:
            found.append(path + "  (used by two jobs)")
        elif os.path.exists(path):
            found.append(path)
        seen.add(key)
    return found


def wait(project, ids, sleep=time.sleep):
    """Wait until the jobs are done. Returns False if rendering never began."""
    waited = 0.0
    while not project.IsRenderingInProgress():
        if any(status(project, i).get("JobStatus") != "Ready" for i in ids):
            break                       # began and ended between two looks
        if waited >= START_TIMEOUT:
            return False
        sleep(POLL_SECONDS)
        waited += POLL_SECONDS
    quiet = 0
    while quiet < 2:                    # Resolve can be idle for a moment between jobs
        quiet = 0 if project.IsRenderingInProgress() else quiet + 1
        sleep(POLL_SECONDS)
    return True


def render(project, jobs, sleep=time.sleep):
    """Render the jobs at Full, then restore the settings. Returns (title, message)."""
    if project.IsRenderingInProgress():
        return "Not started", "Resolve is already rendering."
    settings = project.GetSettings() or {}
    if RATIO not in settings or PROXY not in settings:
        return "Not started", "This Resolve version does not expose the proxy settings."
    before = {k: str(settings[k]) for k in (PROXY, RATIO)}
    ids = [j["JobId"] for j in jobs]
    problem = ""
    try:
        refused = put(project, SAFE)
        if refused:
            problem = "Resolve refused: " + ", ".join(refused) + ". Nothing was rendered."
        elif not project.StartRendering(ids, False):
            problem = "Resolve did not start the render. Check the jobs in the Render Queue."
        elif not wait(project, ids, sleep):
            problem = "Resolve did not begin rendering within {} s.".format(START_TIMEOUT)
            project.StopRendering()
    finally:
        not_restored = put(project, before)

    lines, done = [], 0
    if problem:
        lines.append(problem)
    else:
        bad = []
        for job in jobs:
            s = status(project, job["JobId"])
            state = s.get("JobStatus", "Unknown")
            done += state == "Complete"
            extra = ""
            if state == "Complete" and s.get("TimeTakenToRenderInMs"):
                extra = " in {:.0f} s".format(s["TimeTakenToRenderInMs"] / 1000.0)
            elif s.get("Error"):
                extra = ": " + s["Error"]
            text = "[{}{}]  {}".format(state, extra, describe(job))
            (lines if state == "Complete" else bad).append(text)
        if bad:                             # what needs attention goes first
            lines = ["NOT COMPLETE"] + bad + (["", "COMPLETE"] + lines if lines else [])
    lines.append("")
    if not_restored:
        lines.append("COULD NOT PUT BACK: " + ", ".join(not_restored) + ". Check Playback > Timeline Playback Resolution.")
    else:
        lines.append("Timeline Proxy Resolution is back to " + RATIO_NAMES.get(before[RATIO], before[RATIO]) + ".")
    title = "Not started" if problem else "{} of {} rendered".format(done, len(jobs))
    return title, "\n".join(lines)


def window(title, message, buttons):
    """Show a window and return the text of the button pressed ("" if closed)."""
    try:
        print("[TriTran Safe Render] " + title + "\n" + message)
    except UnicodeError:            # a console that cannot show a file name must not stop the render
        print(("[TriTran Safe Render] " + title + "\n" + message).encode("ascii", "replace").decode("ascii"))
    if not SHOW_WINDOW:
        return buttons[0]
    ui = fusion.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    answer = [""]
    win = dispatcher.AddWindow(
        {"ID": "TriTranSafeRender", "WindowTitle": "TriTran Safe Render", "Geometry": [600, 300, 820, 460]},
        [ui.VGroup({"Spacing": 10}, [
            ui.Label({"Text": "<h2>" + html.escape(title) + "</h2>", "Weight": 0}),
            ui.TextEdit({"ID": "Body", "PlainText": message, "ReadOnly": True, "Weight": 1}),
            ui.HGroup({"Weight": 0}, [ui.Button({"ID": "B%d" % i, "Text": b}) for i, b in enumerate(buttons)]),
        ])])

    def press(i):
        def handler(ev):
            answer[0] = buttons[i]
            dispatcher.ExitLoop()
        return handler

    for i in range(len(buttons)):
        win.On["B%d" % i].Clicked = press(i)
    win.On.TriTranSafeRender.Close = lambda ev: dispatcher.ExitLoop()
    win.Show()
    dispatcher.RunLoop()
    win.Hide()
    return answer[0]


def main():
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        window("No project", "Open a project first.", ["OK"])
        return
    if project.IsRenderingInProgress():
        window("Not started", "Resolve is already rendering.", ["OK"])
        return
    jobs, others = ready_jobs(project)
    note = "\n\n{} other job(s) already ran and will be skipped.".format(others) if others else ""
    if not jobs:
        window("Nothing to render", "No job in the Render Queue is Ready." + note, ["OK"])
        return
    text = listing(jobs) + note
    files = clashes(jobs)
    if files:
        # Cancel comes first: it is also the answer when SHOW_WINDOW is False.
        text = "THESE FILES MAY BE REPLACED\n" + "\n".join(files) + "\n\nJOBS\n\n" + text
        answer = window("{} file(s) already in use".format(len(files)), text, ["Cancel", "Render anyway"])
    else:
        answer = window("Render {} job(s) at Full?".format(len(jobs)), text, ["Render", "Cancel"])
    if answer not in ("Render", "Render anyway"):
        return
    now = resolve.GetProjectManager().GetCurrentProject()
    if now is None or now.GetUniqueId() != project.GetUniqueId():
        window("Not started", "Another project was opened. Run this again.", ["OK"])
        return
    title, message = render(project, jobs)
    folders = any(os.path.isdir(j.get("TargetDir") or "") for j in jobs) and title != "Not started"
    if window(title, message, ["OK", "Open Folder"] if folders else ["OK"]) == "Open Folder":
        open_folders(jobs)


if "resolve" in globals():
    try:
        main()
    except Exception as error:      # never stop without telling the user
        window("Stopped by an error", "{}: {}\n\nCheck Playback > Timeline Playback Resolution and the Render Queue.".format(
            type(error).__name__, error), ["OK"])
