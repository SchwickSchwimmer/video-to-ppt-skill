---
name: video-to-ppt
description: Turn a screen recording (or any video) into a polished instructional PowerPoint. Use when the user wants to make slides, a deck, a presentation, or a step-by-step guide FROM a video/screen capture/.mp4/.mov/.mkv, or says things like "video to ppt", "turn this recording into slides", or "make an instructional deck from my screen capture".
---

# /video-to-ppt - Screen Recording to Instructional Deck

## Purpose

Convert a video walkthrough into a clean, step-by-step PowerPoint with real screenshots
from the recording. This skill owns the **video → slide-ready images** pipeline and then
hands off to the **`pptx` skill** for deck design, generation, and QA.

## Prerequisites

Python 3 plus a few packages (no system ffmpeg needed — a binary is bundled):

```
pip install imageio-ffmpeg Pillow
```

For building/QA of the deck, also rely on the **`pptx` skill** (load it in Phase 4). Its
extras: `pptxgenjs` (Node) or `python-pptx` to build, and LibreOffice `soffice` **or**
(Windows) PowerPoint COM to render slides to images for visual QA.

Helper script bundled with this skill: `scripts/vidframes.py` (probe / survey / grab / crop).
Refer to it relative to this skill's base directory.

## Behavior

### Phase 1 - Prepare
- Get the **video path** from the user. Verify it exists.
- `python scripts/vidframes.py probe "<video>"` to read duration, resolution, fps, and
  whether there's likely **narration** (loudness check).
- Pick a working folder (e.g., the session files dir): `<work>/capture`.

### Phase 2 - Survey the workflow
- `python scripts/vidframes.py survey "<video>" "<work>/capture" --interval 3`
  (use a smaller interval for short/fast videos, larger for long ones).
- **View the contact sheets** it prints. Map out the sequence of actions/screens and note
  the approximate timestamps of each meaningful step.
- If `probe` reported likely narration and the user wants spoken steps captured, transcribe
  the audio (e.g., a local Whisper) and use it for slide text / speaker notes. Otherwise
  derive step text from what's visible on screen.

### Phase 3 - Plan with the user
Confirm before building (use the ask-user flow, one question at a time):
- **Title / topic** of the deck.
- **Audience** (sets tone and detail level).
- **Scope** — which steps to include or omit (e.g., incidental actions in the recording).

Then list the **key timestamps** that best represent each step.

### Phase 4 - Capture slide-ready images
- `python scripts/vidframes.py grab "<video>" "<work>/capture/hires" --times t1,t2,...`
  to pull full-resolution frames at the chosen marks.
- **View each grabbed frame.** For dialogs/popups, crop to the relevant region so text is
  legible: `python scripts/vidframes.py crop "<src>" "<out>" --box L,T,R,B`.
- **Always view each crop to confirm** it's centered, complete, and readable. Re-crop if a
  dialog is cut off or the frame is mostly empty/dark (a very common first-try mistake).

### Phase 5 - Build the deck (hand off to `pptx`)
- **Load the `pptx` skill** and follow its design guidance (content-informed palette, a
  repeated visual motif, strong type hierarchy, no AI-tell accent lines under titles).
- Recommended structure for an instructional deck:
  1. Title slide
  2. What is it / context (1 slide)
  3. Before you begin / prerequisites
  4. Steps at a glance (roadmap)
  5. One slide **per step**: number badge + short instruction + sub-bullets on the left,
     the cropped screenshot on the right, optional Tip callout
  6. Recap + where to get help
- Build with `pptxgenjs` if Node is available; otherwise **python-pptx** is a fine fallback.
- When placing screenshots, **preserve aspect ratio** (fit into the box, center, never
  stretch) and put a thin card/border behind each image for polish.

### Phase 6 - QA (required - see `pptx` skill)
- Render slides to images: LibreOffice `soffice --convert-to pdf` + `pdftoppm`, **or** on
  Windows export PNGs via PowerPoint COM (`Presentations.Open(...).SaveAs(dir, 18)`).
- Build a contact sheet and **inspect every slide as if hunting for bugs**: overflow,
  overlap, cut-off/dark screenshots, low contrast, uneven spacing, tiny images.
- Content check: `python -m markitdown deck.pptx` and grep for leftover placeholder text.
- **Fix and re-verify** at least once before declaring done.

### Phase 7 - Deliver & clean up
- Save the final `.pptx` somewhere convenient (note: a redirected `Desktop` may not exist;
  `Downloads` is a safe default) and keep a copy in the session files.
- Remove bulky temp artifacts (extracted frames, contact sheets, render folders); keep the
  final deck and the cropped slide images.

## Decision points
- **Short demo (< ~1 min):** survey at `--interval 2`. **Long (> 5 min):** `--interval 5+`
  and group related actions onto a single step slide.
- **Narration present & wanted:** transcribe for slide text/notes. **Absent/quiet:** derive
  steps from on-screen content.
- **Recording includes incidental/cleanup actions:** ask whether to include them.

## Example

```
User: turn this into a deck — C:\Users\me\Videos\install-demo.mp4

1. probe  -> 1m51s, 1920x1032, audio is quiet (no narration)
2. survey --interval 3 -> 37 frames + 4 contact sheets; flow = remove app ->
   upload custom app -> pick .zip -> add -> success -> use it
3. ask: title? audience? include the "remove old version" step?
4. grab key timestamps -> crop the upload/add/confirmation dialogs -> view each
5. load `pptx`; build a 12-slide deck (title, context, prereqs, roadmap, 7 step
   slides, recap) with a topic-matched palette and numbered step badges
6. export PNGs via PowerPoint COM, inspect, fix a cut-off dialog crop, recheck
7. save deck to Downloads; delete frame/render temp files
```

Output: a polished, screenshot-driven instructional `.pptx`.

## Error handling
- **`imageio-ffmpeg` / `Pillow` missing:** `pip install imageio-ffmpeg Pillow`.
- **No frames extracted:** the video path is wrong or unreadable — re-confirm the path
  (quote paths with spaces).
- **Crop is empty/cut-off:** re-`grab` a nearby timestamp and adjust the `--box`; verify by
  viewing before rebuilding.
- **No LibreOffice and no PowerPoint:** install one, or skip visual QA and rely on a careful
  content review (clearly flag that visual QA was skipped).
- **Stretched/blurry screenshots:** ensure aspect ratio is preserved and grab full-res
  frames (the `grab` command already uses `-q:v 2`).
