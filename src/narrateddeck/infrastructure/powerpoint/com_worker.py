"""Dedicated PowerPoint COM worker process.

Runs as `python -m narrateddeck.infrastructure.powerpoint.com_worker <job.json>`.
Isolation rationale: Office COM can hang or leave orphaned POWERPNT.EXE; a
separate process lets the parent enforce a hard timeout and kill only the
PowerPoint instance *this worker started* (tracked by PID), never the user's
own sessions.

Jobs: {"op": "validate"|"embed"|"export_video", ...}. Result JSON on stdout.
Windows-only; exits 3 elsewhere."""
from __future__ import annotations

import gc
import json
import sys
import time


def _run(job: dict) -> dict:
    import pythoncom  # type: ignore
    import win32com.client  # type: ignore
    import win32process  # type: ignore

    pythoncom.CoInitialize()
    app = None
    started_pid: int | None = None
    try:
        app = win32com.client.DispatchEx("PowerPoint.Application")  # new instance, never reuse user's
        app.DisplayAlerts = 0  # ppAlertsNone — suppress modal dialogs
        try:
            hwnd = app.HWND
            _, started_pid = win32process.GetWindowThreadProcessId(hwnd)
        except Exception:
            started_pid = None

        if job["op"] == "validate":
            pres = app.Presentations.Open(job["path"], ReadOnly=True, WithWindow=False)
            slide_count = pres.Slides.Count
            media = sum(1 for i in range(1, slide_count + 1)
                        for sh in pres.Slides(i).Shapes if sh.Type == 16)  # msoMedia
            pres.Close()
            return {"ok": True, "slides": slide_count, "media_shapes": media, "powerpoint_pid": started_pid}

        if job["op"] == "embed":
            pres = app.Presentations.Open(job["path"], ReadOnly=False, WithWindow=False)
            for item in job["narrations"]:
                slide = pres.Slides(item["slide_number"])
                shape = slide.Shapes.AddMediaObject2(item["audio_path"], LinkToFile=False,
                                                     SaveWithDocument=True, Left=960, Top=540,
                                                     Width=32, Height=32)
                # 83 = msoAnimEffectMediaPlay; trigger 1 = with previous
                eff = slide.TimeLine.MainSequence.AddEffect(shape, 83, 0, 1)
                eff.MoveTo(1)
                pp = shape.AnimationSettings.PlaySettings
                pp.PlayOnEntry = True
                pp.HideWhileNotPlaying = True
                pp.StopAfterSlides = 1
                pp.LoopUntilStopped = False
                if item.get("advance_ms"):
                    slide.SlideShowTransition.AdvanceOnTime = True
                    slide.SlideShowTransition.AdvanceTime = item["advance_ms"] / 1000.0
            pres.SaveAs(job["output"])
            pres.Close()
            return {"ok": True, "powerpoint_pid": started_pid}

        if job["op"] == "export_video":
            pres = app.Presentations.Open(job["path"], ReadOnly=True, WithWindow=False)
            pres.CreateVideo(job["output"], UseTimingsAndNarrations=True,
                             DefaultSlideDuration=5, VertResolution=job.get("resolution", 1080))
            deadline = time.time() + job.get("timeout_s", 1800)
            while pres.CreateVideoStatus == 1 and time.time() < deadline:  # ppMediaTaskStatusInProgress
                time.sleep(2)
            status = pres.CreateVideoStatus
            pres.Close()
            return {"ok": status == 3, "video_status": int(status), "powerpoint_pid": started_pid}  # 3 = done

        return {"ok": False, "error": f"unknown op {job['op']}"}
    finally:
        try:
            if app is not None:
                app.Quit()
        except Exception:
            pass
        del app
        gc.collect()
        import pythoncom
        pythoncom.CoUninitialize()


def main() -> int:
    if sys.platform != "win32":
        print(json.dumps({"ok": False, "error": "COM worker requires Windows"}))
        return 3
    with open(sys.argv[1], encoding="utf-8") as fh:
        job = json.loads(fh.read())
    try:
        print(json.dumps(_run(job)))
        return 0
    except Exception as exc:  # reported as data; parent maps to NarratedDeckError
        print(json.dumps({"ok": False, "error": repr(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
