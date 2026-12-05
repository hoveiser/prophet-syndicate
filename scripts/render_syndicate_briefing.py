#!/usr/bin/env python3
"""Render the ProphetSyndicate Milestone v1 briefing video with burned in subtitles.

Renders the bespoke Institutional Syndicate Capital Desk live at 1280x720
against the deployed Studionet vault, synthesizes an ambient stereo quant audio bed,
records with Playwright, and muxes video, stereo AAC audio, and subtitle track via ffmpeg.

    .venv/bin/python scripts/render_syndicate_briefing.py
"""

from __future__ import annotations

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
SCRATCH = ROOT / ".venv" / "video-scratch"
OUT_DOC = ROOT / "docs" / "demo-video-subtitled.mp4"
OUT_SITE = FRONTEND / "public" / "demo-video-subtitled.mp4"
PORT = 4173
URL = "http://127.0.0.1:%d/prophet-syndicate/" % PORT
WIDTH, HEIGHT, FPS = 1280, 720, 25
AMBIENT_SECONDS = 50

SCENES = [
    (7, "ProphetSyndicate Milestone v2: Sentinel-driven 3-contract ecosystem router"),
    (7, "Oracle Signal Coupling: ProphetSentinel probability & authenticity derive YES/NO/HOLD routing"),
    (7, "Dual-Source Fail-Closed Consensus: CBOE VIX and ProphetGrid order book quantized on 250 bps grid"),
    (7, "Verified Grid Return Reconciliation: claim initiation and actual PGT delta prevent blind payout"),
    (7, "Holder-Bound PGT Entitlements: senior-first waterfall blocks unauthorized third-party withdrawals"),
    (8, "Partial Principal Preservation & EOA Payouts: exact bal - amount accounting with 0 wei residue"),
    (7, "Verified Live on Studionet Chain 61999 across ProphetSentinel, ProphetSyndicate, and ProphetGrid"),
]


def ambient_stereo_wav(path: Path, seconds: int) -> None:
    """Rich ambient stereo quant desk bed: detuned dual stereo drones, sub pulse, and soft tick."""
    rate = 44100
    total = rate * seconds
    frames = bytearray()
    for index in range(total):
        t = index / rate
        # Left channel
        drone_l = 0.20 * math.sin(2 * math.pi * 55.0 * t) + 0.12 * math.sin(2 * math.pi * 82.0 * t)
        pad_l = 0.08 * math.sin(2 * math.pi * 219.0 * t + 1.2 * math.sin(2 * math.pi * 0.07 * t))
        pulse_l = 0.09 * math.sin(2 * math.pi * 110.0 * t) * max(0.0, 1.0 - (t % 2.0) * 1.4)
        tick_l = 0.04 * math.sin(2 * math.pi * 1320.0 * t) if int(t * 2) % 4 == 0 and (t * 2) % 1 < 0.06 else 0.0

        # Right channel (subtly phase and frequency shifted for wide stereo field)
        drone_r = 0.20 * math.sin(2 * math.pi * 55.4 * t) + 0.12 * math.sin(2 * math.pi * 83.0 * t)
        pad_r = 0.08 * math.sin(2 * math.pi * 221.0 * t + 1.2 * math.sin(2 * math.pi * 0.075 * t + 0.3))
        pulse_r = 0.09 * math.sin(2 * math.pi * 110.3 * t) * max(0.0, 1.0 - (t % 2.0) * 1.4)
        tick_r = 0.04 * math.sin(2 * math.pi * 1324.0 * t) if int(t * 2) % 4 == 0 and (t * 2) % 1 < 0.06 else 0.0

        swell = 0.55 + 0.45 * math.sin(2 * math.pi * t / AMBIENT_SECONDS)
        sample_l = max(-0.95, min(0.95, (drone_l + pad_l + pulse_l + tick_l) * swell))
        sample_r = max(-0.95, min(0.95, (drone_r + pad_r + pulse_r + tick_r) * swell))

        frames += struct.pack("<hh", int(sample_l * 32767), int(sample_r * 32767))

    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))


CAPTION = """[Script Info]
ScriptType: v4.00+
PlayResX: %d
PlayResY: %d
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Desk,DejaVu Sans,26,&H00FBEFE6,&H000000FF,&H00051A16,&H96000000,-1,0,0,0,100,100,0,0,1,2,1,2,60,60,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, Effect, Text
"""


def format_time(seconds: float) -> str:
    tenths = int(round(seconds * 10))
    return "%d:%02d:%02d.%d" % (tenths // 36000, tenths // 600 % 60, tenths // 10 % 60, tenths % 10)


def timeline_ass(path: Path) -> None:
    cursor = 1.0
    lines = []
    for dwell, text in SCENES:
        start = format_time(cursor)
        end = format_time(cursor + dwell - 0.3)
        lines.append("Dialogue: 0,%s,%s,Desk,,,,%s" % (start, end, text.upper()))
        cursor += dwell
    path.write_text(CAPTION % (WIDTH, HEIGHT) + "\n".join(lines) + "\n", encoding="utf-8")


CAPTURE_SCRIPT = """
import { chromium } from "playwright";

const scenes = JSON.parse(process.argv[2]);
const outDir = process.argv[3];
const url = process.argv[4];

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const browser = await chromium.launch({ args: ["--no-sandbox"] });
const context = await browser.newContext({
  viewport: { width: %d, height: %d },
  recordVideo: { dir: outDir, size: { width: %d, height: %d } },
  deviceScaleFactor: 1,
});
const page = await context.newPage();
await page.goto(url, { waitUntil: "networkidle", timeout: 120000 }).catch(() => {});
await wait(5000);

for (const scene of scenes) {
  if (scene.target) {
    await page.evaluate((selector) => {
      const node = document.querySelector(selector);
      if (node) node.scrollIntoView({ behavior: "smooth", block: "center" });
    }, scene.target).catch(() => {});
  }
  if (scene.action === "hover" && scene.target) {
    await page.hover(scene.target).catch(() => {});
  }
  if (scene.action === "scroll") {
    await page.mouse.wheel(0, scene.delta).catch(() => {});
  }
  await wait(scene.dwell * 1000);
}

await context.close();
await browser.close();
"""


def capture(webm_dir: Path) -> Path:
    scenes = [
        {"dwell": SCENES[0][0], "target": "header", "action": "hover"},
        {"dwell": SCENES[1][0], "target": ".pane:nth-of-type(1)", "action": "hover"},
        {"dwell": SCENES[2][0], "target": ".pane:nth-of-type(3)", "action": "scroll", "delta": 220},
        {"dwell": SCENES[3][0], "target": ".pane:nth-of-type(2)", "action": "hover"},
        {"dwell": SCENES[4][0], "target": ".pane:nth-of-type(2)", "action": "scroll", "delta": 180},
        {"dwell": SCENES[5][0], "target": "button.action-primary", "action": "hover"},
        {"dwell": SCENES[6][0] - 1.5, "target": ".pane:last-of-type", "action": "scroll", "delta": 300},
    ]

    script = FRONTEND / "_capture_desk.mjs"
    script.write_text(CAPTURE_SCRIPT % (WIDTH, HEIGHT, WIDTH, HEIGHT), encoding="utf-8")
    recordings = webm_dir / "recordings"
    recordings.mkdir(parents=True, exist_ok=True)
    try:
        completed = subprocess.run(
            ["node", str(script), json.dumps(scenes), str(recordings), URL],
            cwd=str(FRONTEND),
            capture_output=True,
            text=True,
        )
    finally:
        script.unlink(missing_ok=True)
    if completed.returncode != 0:
        print(completed.stdout[-1500:])
        print(completed.stderr[-1500:])
        raise SystemExit("playwright capture failed")
    tapes = sorted((webm_dir / "recordings").glob("*.webm"), key=lambda item: item.stat().st_mtime)
    if not tapes:
        raise SystemExit("no recording produced")
    return tapes[-1]


def main() -> int:
    node = shutil.which("node")
    ffmpeg = shutil.which("ffmpeg")
    if not node or not ffmpeg:
        print("node and ffmpeg are required")
        return 2

    SCRATCH.mkdir(parents=True, exist_ok=True)
    for stale in SCRATCH.iterdir():
        if stale.is_dir():
            shutil.rmtree(stale, ignore_errors=True)
        else:
            stale.unlink(missing_ok=True)

    audio = SCRATCH / "desk-bed-stereo.wav"
    print("synthesising ambient stereo quant desk bed")
    ambient_stereo_wav(audio, AMBIENT_SECONDS)

    captions = SCRATCH / "captions.ass"
    timeline_ass(captions)

    preview_log = SCRATCH / "preview.log"
    print("starting built desk preview on http://127.0.0.1:%d" % PORT)
    with open(preview_log, "wb") as handle:
        preview = subprocess.Popen(
            ["node", "node_modules/vite/bin/vite.js", "preview", "--port", str(PORT), "--strictPort"],
            cwd=str(FRONTEND),
            stdout=handle,
            stderr=subprocess.STDOUT,
        )
    try:
        time.sleep(5)
        print("recording live desk session")
        webm = capture(SCRATCH)
        print("captured", webm.name)
    finally:
        preview.terminate()

    total = sum(dwell for dwell, _ in SCENES)
    duration = min(total, AMBIENT_SECONDS)
    print("muxing %ds of video with stereo AAC audio and burned subtitles" % duration)
    OUT_DOC.parent.mkdir(parents=True, exist_ok=True)
    fade_start = max(1, duration - 2)

    graph = (
        "[0:v]scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,fps=%d,"
        "trim=duration=%d,setpts=PTS-STARTPTS,subtitles=%s[v];"
        "[2:a]atrim=0:%d,afade=t=out:st=%d:d=2,aformat=sample_fmts=s16:channel_layouts=stereo[a]"
        % (WIDTH, HEIGHT, WIDTH, HEIGHT, FPS, duration, captions, duration, fade_start)
    )
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(webm), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-stream_loop", "-1", "-i", str(audio),
        "-filter_complex", graph,
        "-map", "[v]", "-map", "[a]", "-t", str(duration),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(OUT_DOC),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        print(completed.stderr[-2500:])
        return 1

    shutil.copy2(OUT_DOC, OUT_SITE)
    size = OUT_DOC.stat().st_size
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(OUT_DOC)],
        capture_output=True,
        text=True,
    )
    dur_str = probe.stdout.strip()
    print("generated %s (%.2f MB, %ss) and %s" % (OUT_DOC.relative_to(ROOT), size / 1e6, dur_str, OUT_SITE.relative_to(ROOT)))
    if size > 15 * 1024 * 1024:
        print("ERROR: video exceeds 15 MB")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
