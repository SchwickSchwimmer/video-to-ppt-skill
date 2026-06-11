# video-to-ppt

A reusable AI-agent **skill** that turns a screen recording (or any video) into a polished,
step-by-step **instructional PowerPoint** with real screenshots pulled straight from the footage.

It works with the [GitHub Copilot CLI](https://docs.github.com/en/copilot/github-copilot-in-the-cli)
and other agents that load `SKILL.md` playbooks (e.g., Claude Code). It's an **orchestrator**:
it owns the *video → slide-ready images* pipeline and hands off to a `pptx` skill for deck
design, generation, and QA.

## What it does

1. **Probe** — duration, resolution, fps, and a quick narration check.
2. **Survey** — extract frames and build contact sheets to map the workflow.
3. **Plan** — confirm title, audience, and scope with the user.
4. **Capture** — grab full-resolution key frames and crop dialogs for legibility.
5. **Build** — load the `pptx` skill and generate a per-step deck (title → context →
   prerequisites → roadmap → one slide per step → recap).
6. **QA** — render slides to images, bug-hunt, and fix-and-recheck.
7. **Deliver** — save the `.pptx` and clean up temp files.

## Install

Clone into your agent's skills directory so it loads automatically.

**GitHub Copilot CLI**

```bash
# Windows (PowerShell)
git clone https://github.com/SchwickSchwimmer/video-to-ppt-skill.git "$env:USERPROFILE\.copilot\skills\video-to-ppt"

# macOS / Linux
git clone https://github.com/SchwickSchwimmer/video-to-ppt-skill.git ~/.copilot/skills/video-to-ppt
```

**Claude Code**: clone into `~/.claude/skills/video-to-ppt` instead.

Restart the agent so it picks up the new skill.

## Prerequisites

```bash
pip install imageio-ffmpeg Pillow
# optional, for narration transcription:
pip install faster-whisper
```

- `imageio-ffmpeg` bundles an ffmpeg binary, so **no system ffmpeg is required**.
- `faster-whisper` (optional) transcribes narration on CPU (int8, no PyTorch). It downloads
  a model from Hugging Face on first use, so it needs access to `huggingface.co`.
- Building/QA of the deck relies on a `pptx` skill plus either `pptxgenjs` (Node) or
  `python-pptx`, and LibreOffice (`soffice`) **or** (on Windows) PowerPoint COM to render
  slides to images for visual QA.

## Helper script

`scripts/vidframes.py` provides deterministic building blocks:

```bash
python scripts/vidframes.py probe      "video.mp4"
python scripts/vidframes.py survey     "video.mp4" out/ --interval 3
python scripts/vidframes.py grab       "video.mp4" out/hires --times 8,30,54
python scripts/vidframes.py crop       src.jpg out.jpg --box 620,240,1300,800
python scripts/vidframes.py transcribe "video.mp4" --out out/narration   # writes .txt + .srt
```

## License

MIT — see [LICENSE](LICENSE).
