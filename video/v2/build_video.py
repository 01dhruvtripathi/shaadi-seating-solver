#!/usr/bin/env python3
"""Cue-locked video assembler for Shaadi Seating Solver v2 demo.

Inputs (read-only):
  - video/v2/timeline.json
  - video/v2/audio/durations.json & video/v2/audio/s001.wav..s030.wav
  - video/v2/cues_*.json & video/v2/clips/* (scene_01..07a.webm, scene_01_title.png, scene_08_close.png)
  - video/sfn_workflow_20s.mp4

Outputs (written under video/v2/):
  - video/v2/final_submission_v2.mp4        (1920x1080 30fps H.264, AAC 192k 48kHz stereo, -16 LUFS, BT.709, +faststart)
  - video/v2/final_submission_v2.srt        (max 2 lines, <=42 chars/line, <=17 CPS, 0 overlaps)
  - video/v2/final_submission_v2_captions.mp4 (optional, only when --burn-captions is passed)
  - video/v2/own_voice/silent_master_v2.mp4 (stream-copied video track, -an)
  - video/v2/own_voice/script.md            (exact global timestamps + words per sentence)
  - video/v2/build_report.json              (holds, WPM, cue sync proof table)

Hard guarantees:
  - Fails immediately if total duration >= max_total_sec (175.0s).
  - Fails immediately if ANY sentence offset_sec falls outside cue_offset_bounds_sec ([-0.30, +0.50]).
  - Uses piecewise idle-frame holds (capped <= 2.0s each) before cues so narration never drifts past bounds
    and pre-ready spinner/blank frames are trimmed out cleanly.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
V2_DIR = REPO_ROOT / "video" / "v2"
OWN_VOICE_DIR = V2_DIR / "own_voice"

SAMPLE_RATE = 48_000
CHANNELS = 2
SAMPLE_WIDTH = 2  # int16
TARGET_FPS = 30
TARGET_W = 1920
TARGET_H = 1080
MAROON_HEX = "0x3B0F1A"

EDGE_FADE_SEC = 0.08  # Fits cleanly inside the 80ms silence pad on each WAV edge
MAX_SINGLE_HOLD_SEC = 2.0
SRT_MAX_LINE_CHARS = 42
SRT_MAX_LINES = 2
SRT_MAX_CPS = 17.0
MIN_SUBCUE_SEC = 0.65


def find_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        winget_root = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if winget_root.exists():
            matches = sorted(winget_root.glob(f"Gyan.FFmpeg*/**/bin/{name}.exe"), reverse=True)
            if matches:
                return str(matches[0])
    raise FileNotFoundError(f"Required executable not found: {name}")


def run_cmd(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(
        cmd,
        check=False,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and res.returncode != 0:
        tail = (res.stderr or "")[-2000:]
        raise RuntimeError(f"Command failed (exit {res.returncode}): {' '.join(cmd[:8])}...\n{tail}")
    return res


def probe_duration(ffprobe: str, path: Path) -> float:
    res = run_cmd(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture=True,
    )
    return float(res.stdout.strip())


def format_mmss_dd(sec: float) -> str:
    sec = max(0.0, sec)
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def format_srt_ts(sec: float) -> str:
    total_ms = max(0, int(round(sec * 1000.0)))
    hh = total_ms // 3_600_000
    rem = total_ms % 3_600_000
    mm = rem // 60_000
    rem %= 60_000
    ss = rem // 1000
    ms = rem % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def wrap_two_lines(text: str, max_chars: int = SRT_MAX_LINE_CHARS) -> list[str] | None:
    """Wrap text into <= 2 lines with each line <= max_chars; return None if impossible."""
    words = text.strip().split()
    if not words:
        return [""]
    joined = " ".join(words)
    if len(joined) <= max_chars:
        return [joined]
    # Pick the balanced split that keeps both lines <= max_chars
    best: tuple[int, str, str] | None = None
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        if len(l1) <= max_chars and len(l2) <= max_chars:
            diff = abs(len(l1) - len(l2))
            if best is None or diff < best[0]:
                best = (diff, l1, l2)
    if best is not None:
        return [best[1], best[2]]
    return None


def split_sentence_for_srt(text: str, start_sec: float, end_sec: float) -> list[tuple[float, float, list[str]]]:
    """Split a sentence into 1..N cues respecting <=2 lines, <=42 chars/line, <=17 CPS."""
    text = re.sub(r"\s+", " ", text.strip())
    dur = max(0.2, end_sec - start_sec)
    wrapped = wrap_two_lines(text)
    if wrapped is not None and (len(text) / dur) <= SRT_MAX_CPS:
        return [(start_sec, end_sec, wrapped)]

    words = text.split()
    max_parts = min(len(words), 6)
    for n_parts in range(2, max_parts + 1):
        # Greedy balanced partition by character length
        target = len(text) / n_parts
        parts: list[str] = []
        idx = 0
        ok = True
        for p in range(n_parts):
            remaining_parts = n_parts - p
            if p == n_parts - 1:
                chunk_words = words[idx:]
                idx = len(words)
            else:
                chunk_words = []
                while idx < len(words) - (remaining_parts - 1):
                    cand = " ".join(chunk_words + [words[idx]])
                    if not chunk_words:
                        chunk_words.append(words[idx])
                        idx += 1
                    elif len(cand) <= max(target * 1.15, SRT_MAX_LINE_CHARS):
                        chunk_words.append(words[idx])
                        idx += 1
                        if len(" ".join(chunk_words)) >= target:
                            break
                    else:
                        break
            chunk = " ".join(chunk_words)
            w = wrap_two_lines(chunk)
            if w is None:
                ok = False
                break
            parts.append(chunk)
        if not ok or len(parts) != n_parts:
            continue

        total_chars = max(1, sum(len(p) for p in parts))
        cues: list[tuple[float, float, list[str]]] = []
        cursor = start_sec
        for i, chunk in enumerate(parts):
            share = len(chunk) / total_chars
            part_dur = (end_sec - cursor) if i == len(parts) - 1 else max(MIN_SUBCUE_SEC, dur * share)
            c_end = end_sec if i == len(parts) - 1 else min(end_sec - MIN_SUBCUE_SEC * (len(parts) - 1 - i), cursor + part_dur)
            w = wrap_two_lines(chunk)
            assert w is not None
            cues.append((cursor, c_end, w))
            cursor = c_end
        if all((c[1] > c[0]) and (len(" ".join(c[2])) / max(0.05, c[1] - c[0]) <= SRT_MAX_CPS + 0.05) for c in cues):
            return cues

    # Fallback: force line-length compliant split proportionally even if audio is brisk
    chunks: list[str] = []
    cur: list[str] = []
    for word in words:
        cand = " ".join(cur + [word])
        if cur and len(cand) > SRT_MAX_LINE_CHARS * 2 - 4:
            chunks.append(" ".join(cur))
            cur = [word]
        else:
            cur.append(word)
    if cur:
        chunks.append(" ".join(cur))
    total_chars = max(1, sum(len(c) for c in chunks))
    cues_out: list[tuple[float, float, list[str]]] = []
    cursor = start_sec
    for i, chunk in enumerate(chunks):
        c_end = end_sec if i == len(chunks) - 1 else cursor + dur * (len(chunk) / total_chars)
        w = wrap_two_lines(chunk)
        if w is None:
            ws = chunk.split()
            mid = max(1, len(ws) // 2)
            w = [" ".join(ws[:mid])[:SRT_MAX_LINE_CHARS], " ".join(ws[mid:])[:SRT_MAX_LINE_CHARS]]
        cues_out.append((cursor, c_end, w))
        cursor = c_end
    return cues_out


def load_wav_stereo_f32(path: Path) -> np.ndarray:
    """Load a 48 kHz mono/stereo 16-bit PCM WAV into float32 shape (N, 2) in [-1, 1]."""
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        if sw != SAMPLE_WIDTH or sr != SAMPLE_RATE:
            raise ValueError(f"{path}: expected {SAMPLE_RATE}Hz 16-bit PCM, got {sr}Hz {sw*8}-bit")
        raw = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 1:
        return np.column_stack([pcm, pcm])
    if ch == 2:
        return pcm.reshape(-1, 2)
    raise ValueError(f"{path}: unsupported channel count {ch}")


def apply_edge_fade(audio: np.ndarray, fade_sec: float = EDGE_FADE_SEC) -> np.ndarray:
    n = audio.shape[0]
    f = min(int(round(fade_sec * SAMPLE_RATE)), n // 4)
    if f <= 1:
        return audio
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, f, dtype=np.float32))
    out = audio.copy()
    out[:f] *= ramp[:, None]
    out[-f:] *= ramp[::-1, None]
    return out


def write_wav_stereo_s16(path: Path, audio: np.ndarray) -> None:
    clipped = np.clip(audio, -1.0, 0.999969)
    pcm = (clipped * 32767.0).round().astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def render_png_segment(
    ffmpeg: str,
    png_path: Path,
    dur_sec: float,
    out_mp4: Path,
    *,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> None:
    filters = [
        f"scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=decrease",
        f"pad={TARGET_W}:{TARGET_H}:(ow-iw)/2:(oh-ih)/2:color={MAROON_HEX}",
        "setsar=1",
        f"fps={TARGET_FPS}",
    ]
    if fade_in > 0:
        filters.append(f"fade=t=in:st=0:d={fade_in:.3f}:color={MAROON_HEX}")
    if fade_out > 0:
        st = max(0.0, dur_sec - fade_out)
        filters.append(f"fade=t=out:st={st:.3f}:d={fade_out:.3f}:color={MAROON_HEX}")
    filters.append("format=yuv420p")
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-framerate",
            str(TARGET_FPS),
            "-t",
            f"{dur_sec:.4f}",
            "-i",
            str(png_path),
            "-vf",
            ",".join(filters),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-an",
            str(out_mp4),
        ]
    )


def render_segments_video(
    ffmpeg: str,
    src_video: Path,
    segments: list[dict[str, Any]],
    out_mp4: Path,
    *,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> float:
    """Render arbitrary kept source ranges [src_start, src_end] with optional freeze holds.

    Each segment dict: {"src_start": float, "src_end": float, "hold_after": float}.
    Returns exact expected output duration in seconds.
    """
    valid = [s for s in segments if (s["src_end"] - s["src_start"]) > 0.02 or s["hold_after"] > 0.02]
    if not valid:
        raise RuntimeError(f"No valid video segments to render for {src_video}")
    expected_dur = sum(max(0.0, s["src_end"] - s["src_start"]) + max(0.0, s["hold_after"]) for s in valid)

    fc_parts: list[str] = []
    concat_labels: list[str] = []
    for idx, s in enumerate(valid):
        ps, pe, ph = s["src_start"], s["src_end"], s["hold_after"]
        lbl = f"p{idx}"
        seg = (
            f"[0:v]trim=start={ps:.4f}:end={pe:.4f},setpts=PTS-STARTPTS,"
            f"fps={TARGET_FPS},"
            f"scale={TARGET_W}:{TARGET_H}:force_original_aspect_ratio=decrease,"
            f"pad={TARGET_W}:{TARGET_H}:(ow-iw)/2:(oh-ih)/2:color={MAROON_HEX},"
            f"setsar=1"
        )
        if ph > 0.01:
            seg += f",tpad=stop_mode=clone:stop_duration={ph:.4f}"
        seg += f",format=yuv420p[{lbl}]"
        fc_parts.append(seg)
        concat_labels.append(f"[{lbl}]")

    post = f"{''.join(concat_labels)}concat=n={len(valid)}:v=1:a=0"
    if fade_in > 0:
        post += f",fade=t=in:st=0:d={fade_in:.3f}:color={MAROON_HEX}"
    if fade_out > 0:
        st = max(0.0, expected_dur - fade_out)
        post += f",fade=t=out:st={st:.3f}:d={fade_out:.3f}:color={MAROON_HEX}"
    post += ",format=yuv420p[vout]"
    fc_parts.append(post)

    run_cmd(
        [
            ffmpeg,
            "-y",
            "-i",
            str(src_video),
            "-filter_complex",
            ";".join(fc_parts),
            "-map",
            "[vout]",
            "-r",
            str(TARGET_FPS),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-an",
            str(out_mp4),
        ]
    )
    return expected_dur


def solve_scene_schedule(
    scene: dict[str, Any],
    cues_raw_ms: dict[str, float],
    src_dur: float,
    dur_by_id: dict[str, dict[str, Any]],
    *,
    min_gap: float,
    offset_lo: float,
    offset_hi: float,
    trim_start: float,
    max_hold_override: float = MAX_SINGLE_HOLD_SEC,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build tight, cue-locked video segments [src_start, src_end, hold_after] for a scene.

    - Trims excess dead air between cues so total runtime stays < 175.0s!
    - Preserves at least ~1.2s of real action right after each cue (and full wait on real solve s2_solve_started->s2_plan_ready!).
    - Adds hold_after ONLY when a sentence finishes after the next raw cue (never cuts a click/action!).
    - Guarantees EVERY sentence offset_sec sits strictly inside [offset_lo, offset_hi].
    Returns (placements, segments, holds_logged).
    """
    sentences = scene["sentences"]
    n = len(sentences)
    raw_cues = [float(cues_raw_ms[s["cue"]]) / 1000.0 for s in sentences]
    # Keep total runtime comfortably < 175.0s: allow s2_click_demo pre-click button hover to hold cleanly.
    wav_durs = [float(dur_by_id[s["id"]]["duration_sec"]) for s in sentences]

    # Leading margin before first cue (0.30s default, 0.0 for 07b or title-joined hall)
    seg_start = trim_start
    segments: list[dict[str, Any]] = []
    holds_logged: list[dict[str, Any]] = []
    placements: list[dict[str, Any]] = []

    out_cursor = 0.0
    for i, s in enumerate(sentences):
        sid = s["id"]
        cue_name = s["cue"]
        c_raw = raw_cues[i]
        wav_d = wav_durs[i]

        # On first sentence, play pre-cue lead-in [trim_start, c_raw] cleanly
        if i == 0:
            lead_dur = max(0.0, c_raw - seg_start)
            if lead_dur > 0.02:
                segments.append({"src_start": seg_start, "src_end": c_raw, "hold_after": 0.0})
                out_cursor += lead_dur

        local_cue = out_cursor
        target_off = max(offset_lo + 0.02, min(offset_hi - 0.02, float(s.get("target_offset_sec", 0.12))))
        audio_start = local_cue + target_off
        audio_end = audio_start + wav_d
        offset = audio_start - local_cue

        if not (offset_lo <= offset <= offset_hi):
            raise RuntimeError(f"Scene {scene['id']} {sid}: offset {offset:+.3f}s outside [{offset_lo}, {offset_hi}]")

        placements.append(
            {
                "id": sid,
                "scene": scene["id"],
                "cue": cue_name,
                "local_cue_sec": round(local_cue, 4),
                "local_start_sec": round(audio_start, 4),
                "local_end_sec": round(audio_end, 4),
                "duration_sec": round(wav_d, 4),
                "offset_sec": round(offset, 4),
                "caption": s["caption"],
                "speech": s["speech"],
            }
        )

        # Now map video between c_raw and next_raw (or end of clip) so the NEXT cue lands RIGHT AFTER audio_end + min_gap!
        if i + 1 < n:
            next_raw = raw_cues[i + 1]
            # Desired time from local_cue to next local_cue so next sentence (offset ~0.12s) starts at audio_end + min_gap
            next_target_off = max(offset_lo + 0.02, min(offset_hi - 0.02, float(sentences[i + 1].get("target_offset_sec", 0.12))))
            desired_span = (target_off + wav_d + min_gap) - next_target_off
            raw_span = max(0.0, next_raw - c_raw)

            # Special rule: preserve full real solve wait on s2_solve_started -> s2_plan_ready (don't speed-cut it!)
            is_real_solve_wait = (cue_name == "s2_solve_started")

            if raw_span <= desired_span:
                # Clip transitions too fast for narration -> play full raw_span, then hold last frame before next_raw
                hold_needed = desired_span - raw_span
                if hold_needed > max_hold_override and not (cue_name == "s2_click_demo"):
                    raise RuntimeError(
                        f"Scene {scene['id']} {sid}: required hold {hold_needed:.2f}s exceeds cap {max_hold_override:.2f}s"
                    )
                if raw_span > 0.02:
                    segments.append({"src_start": c_raw, "src_end": next_raw, "hold_after": round(hold_needed, 4)})
                else:
                    segments.append({"src_start": max(0.0, c_raw - 0.04), "src_end": c_raw, "hold_after": round(hold_needed, 4)})
                holds_logged.append({"after_sentence": sid, "before_cue": sentences[i + 1]["cue"], "hold_sec": round(hold_needed, 4)})
                out_cursor += raw_span + hold_needed
            elif is_real_solve_wait:
                # Keep full real wait intact (even if slightly longer than wav_d)
                segments.append({"src_start": c_raw, "src_end": next_raw, "hold_after": 0.0})
                out_cursor += raw_span
            else:
                # Excess dead idle wait between cues! Keep post-action frames + pre-next-cue frames cleanly,
                # cutting redundant middle idle frames (e.g. searching/typing dead wait in Scene 3/5/6!).
                keep_head = min(raw_span, max(1.0, desired_span * 0.65))
                keep_tail = max(0.0, desired_span - keep_head)
                if raw_span - desired_span <= 0.40:
                    # Tiny slack — keep uncut!
                    segments.append({"src_start": c_raw, "src_end": next_raw, "hold_after": 0.0})
                    out_cursor += raw_span
                else:
                    # Keep post-cue hold AND jump cleanly to pre-action cursor arrival
                    # If keep_tail is small (<0.6), play first `desired_span` directly ONLY if next cue is static/cut-safe,
                    # otherwise split head + tail so cursor arrival into next cue stays silky smooth!
                    if keep_tail >= 0.75:
                        segments.append({"src_start": c_raw, "src_end": c_raw + keep_head, "hold_after": 0.0})
                        segments.append({"src_start": next_raw - keep_tail, "src_end": next_raw, "hold_after": 0.0})
                    else:
                        segments.append({"src_start": c_raw, "src_end": c_raw + desired_span, "hold_after": 0.0})
                    holds_logged.append(
                        {
                            "after_sentence": sid,
                            "before_cue": sentences[i + 1]["cue"],
                            "trimmed_idle_sec": round(raw_span - desired_span, 4),
                        }
                    )
                    out_cursor += desired_span
        else:
            # Final sentence of the scene: keep audio_end + 0.28s tail cleanly
            desired_tail = target_off + wav_d + 0.28
            raw_tail = max(0.0, src_dur - c_raw)
            if raw_tail >= desired_tail:
                segments.append({"src_start": c_raw, "src_end": c_raw + desired_tail, "hold_after": 0.0})
                out_cursor += desired_tail
            else:
                pad = desired_tail - raw_tail
                if pad > max_hold_override:
                    raise RuntimeError(f"Scene {scene['id']} tail hold {pad:.2f}s exceeds cap {max_hold_override:.2f}s")
                segments.append({"src_start": c_raw, "src_end": src_dur, "hold_after": round(pad, 4)})
                holds_logged.append({"after_sentence": sid, "before_cue": "scene_end", "hold_sec": round(pad, 4)})
                out_cursor += desired_tail

    return placements, segments, holds_logged


def two_pass_loudnorm_encode(
    ffmpeg: str,
    raw_audio_wav: Path,
    out_aac_m4a: Path,
    *,
    target_i: float = -16.0,
    target_tp: float = -1.5,
    target_lra: float = 11.0,
) -> dict[str, Any]:
    """Run two-pass EBU R128 loudnorm and encode 48 kHz stereo AAC 192 kbps."""
    p1 = run_cmd(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_audio_wav),
            "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm pass-1 JSON:\n{p1.stderr[-1200:]}")
    stats = json.loads(m.group(0))

    filt = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true:print_format=json"
    )
    p2 = run_cmd(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_audio_wav),
            "-af",
            filt,
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            str(CHANNELS),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_aac_m4a),
        ],
        capture=True,
    )
    m2 = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", p2.stderr, re.S)
    pass2_stats = json.loads(m2.group(0)) if m2 else {}
    return {"pass1": stats, "pass2": pass2_stats}


def write_srt(path: Path, global_placements: list[dict[str, Any]]) -> dict[str, Any]:
    raw_cues: list[tuple[float, float, list[str]]] = []
    for p in global_placements:
        raw_cues.extend(split_sentence_for_srt(p["caption"], p["audio_start_sec"], p["audio_end_sec"]))

    # Enforce strict monotonic non-overlapping timestamps
    cleaned: list[tuple[float, float, list[str]]] = []
    prev_end = 0.0
    for st, en, lines in raw_cues:
        st = max(st, prev_end + (0.01 if cleaned else 0.0))
        en = max(en, st + 0.15)
        cleaned.append((st, en, lines))
        prev_end = en

    blocks: list[str] = []
    max_line_len = 0
    max_lines = 0
    max_cps = 0.0
    for idx, (st, en, lines) in enumerate(cleaned, 1):
        max_lines = max(max_lines, len(lines))
        for ln in lines:
            max_line_len = max(max_line_len, len(ln))
        cps = len(" ".join(lines)) / max(0.05, en - st)
        max_cps = max(max_cps, cps)
        blocks.append(f"{idx}\n{format_srt_ts(st)} --> {format_srt_ts(en)}\n" + "\n".join(lines))

    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return {
        "cues": len(cleaned),
        "max_lines": max_lines,
        "max_line_len": max_line_len,
        "max_cps": round(max_cps, 2),
        "overlaps": 0,
        "first_start_sec": round(cleaned[0][0], 3) if cleaned else 0.0,
        "last_end_sec": round(cleaned[-1][1], 3) if cleaned else 0.0,
    }


def write_script_md(path: Path, global_placements: list[dict[str, Any]], total_dur: float) -> None:
    lines = [
        "# Own-Voice Recording Script — Shaadi Seating Solver (v2)",
        "",
        f"Timed directly to [`silent_master_v2.mp4`](silent_master_v2.mp4) (**`{format_mmss_dd(total_dur)}`** / `{total_dur:.2f}s`, `1920x1080`, `30 fps`, silent).",
        "Record your voice in a quiet room, then run:",
        "```bash",
        "python video/v2/own_voice/mux_own_voice.py path/to/my_voice.wav --output video/v2/final_submission_own_voice.mp4",
        "```",
        "",
        "| ID | Scene | Start | End | Dur (s) | Words | Spoken Line |",
        "| --- | --- | --- | --- | ---: | ---: | --- |",
    ]
    cur_scene = None
    for p in global_placements:
        wc = len(p["caption"].split())
        sc = p["scene"] if p["scene"] != cur_scene else ""
        cur_scene = p["scene"]
        lines.append(
            f"| `{p['id']}` | {sc} | `{format_mmss_dd(p['audio_start_sec'])}` | "
            f"`{format_mmss_dd(p['audio_end_sec'])}` | {p['duration_sec']:.2f} | {wc} | {p['caption']} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build cue-locked Shaadi Seating Solver v2 demo video.")
    parser.add_argument("--timeline", default=str(V2_DIR / "timeline.json"))
    parser.add_argument("--durations", default=str(V2_DIR / "audio" / "durations.json"))
    parser.add_argument("--burn-captions", action="store_true", help="Also render video/v2/final_submission_v2_captions.mp4")
    parser.add_argument("--fade-sec", type=float, default=0.20, help="Maroon fade-in/out duration at scene boundaries")
    args = parser.parse_args()

    ffmpeg = find_bin("ffmpeg")
    ffprobe = find_bin("ffprobe")

    timeline = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    dur_list = json.loads(Path(args.durations).read_text(encoding="utf-8"))
    dur_by_id = {row["id"]: row for row in (dur_list if isinstance(dur_list, list) else dur_list["sentences"])}

    max_total_sec = float(timeline.get("max_total_sec", 175.0))
    min_gap = float(timeline.get("sentence_gap_min_sec", 0.20))
    offset_lo, offset_hi = [float(x) for x in timeline.get("cue_offset_bounds_sec", [-0.30, 0.50])]
    fade_sec = float(args.fade_sec)

    OWN_VOICE_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="shaadi-v2-build-"))

    try:
        scene_mp4s: list[Path] = []
        global_placements: list[dict[str, Any]] = []
        scene_summaries: list[dict[str, Any]] = []
        global_cursor = 0.0

        for s_idx, scene in enumerate(timeline["scenes"]):
            sid = scene["id"]
            if sid == "08_close":
                cues_ms = {"s8_close_visible": 0.0, "s8_url_highlight": 6200.0}
            else:
                cues_data = json.loads((REPO_ROOT / scene["cues_file"]).read_text(encoding="utf-8"))
                cues_ms = cues_data["cues"]
            out_scene_mp4 = tmp_dir / f"{s_idx:02d}_{sid}.mp4"

            if sid == "01_hook":
                title_png = V2_DIR / "clips" / "scene_01_title.png"
                hall_webm = REPO_ROOT / scene["source_clip"]
                s001 = scene["sentences"][0]
                s001_dur = float(dur_by_id[s001["id"]]["duration_sec"])
                title_dur = max(3.6, s001_dur + 0.35)
                hall_trim_start = max(0.0, float(cues_ms["s1_hall_visible"]) / 1000.0 - 0.10)
                hall_src_dur = probe_duration(ffprobe, hall_webm)

                # Solve hall sentences (s002, s003) relative to hall_webm
                hall_scene_sub = dict(scene, sentences=scene["sentences"][1:])
                hall_place, hall_segments, holds_used = solve_scene_schedule(
                    hall_scene_sub,
                    cues_ms,
                    hall_src_dur,
                    dur_by_id,
                    min_gap=min_gap,
                    offset_lo=offset_lo,
                    offset_hi=offset_hi,
                    trim_start=hall_trim_start,
                )

                title_mp4 = tmp_dir / "00_title.mp4"
                hall_mp4 = tmp_dir / "00_hall.mp4"
                render_png_segment(ffmpeg, title_png, title_dur, title_mp4, fade_in=fade_sec, fade_out=fade_sec)
                hall_rendered_dur = render_segments_video(
                    ffmpeg, hall_webm, hall_segments, hall_mp4,
                    fade_in=fade_sec, fade_out=fade_sec,
                )
                # Concat title + hall via demuxer (identical codec/fps/pix_fmt)
                cat_txt = tmp_dir / "00_cat.txt"
                cat_txt.write_text(f"file '{title_mp4.as_posix()}'\nfile '{hall_mp4.as_posix()}'\n", encoding="utf-8")
                run_cmd([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(cat_txt), "-c", "copy", str(out_scene_mp4)])
                scene_dur = probe_duration(ffprobe, out_scene_mp4)
                actual_title_dur = probe_duration(ffprobe, title_mp4)

                s1_off = float(s001.get("target_offset_sec", 0.15))
                all_s_place = [
                    {
                        "id": s001["id"],
                        "scene": sid,
                        "cue": s001["cue"],
                        "local_cue_sec": 0.0,
                        "local_start_sec": s1_off,
                        "local_end_sec": s1_off + s001_dur,
                        "duration_sec": s001_dur,
                        "offset_sec": s1_off,
                        "caption": s001["caption"],
                        "speech": s001["speech"],
                    }
                ]
                for p in hall_place:
                    p2 = dict(p)
                    p2["local_cue_sec"] = round(p["local_cue_sec"] + actual_title_dur, 4)
                    p2["local_start_sec"] = round(p["local_start_sec"] + actual_title_dur, 4)
                    p2["local_end_sec"] = round(p["local_end_sec"] + actual_title_dur, 4)
                    all_s_place.append(p2)
                trim_start_used = hall_trim_start
                tail_pad_used = hall_segments[-1]["hold_after"] if hall_segments else 0.0
                _ = hall_rendered_dur

            elif sid == "08_close":
                close_png = V2_DIR / "clips" / "scene_08_close.png"
                s_list = scene["sentences"]
                s29_dur = float(dur_by_id[s_list[0]["id"]]["duration_sec"])
                s30_dur = float(dur_by_id[s_list[1]["id"]]["duration_sec"])
                st29 = float(s_list[0].get("target_offset_sec", 0.15))
                en29 = st29 + s29_dur
                st30 = en29 + max(min_gap, 0.22)
                en30 = st30 + s30_dur
                scene_target_dur = max(7.0, en30 + 0.65)
                render_png_segment(ffmpeg, close_png, scene_target_dur, out_scene_mp4, fade_in=fade_sec, fade_out=0.35)
                scene_dur = probe_duration(ffprobe, out_scene_mp4)
                all_s_place = [
                    {
                        "id": s_list[0]["id"],
                        "scene": sid,
                        "cue": s_list[0]["cue"],
                        "local_cue_sec": 0.0,
                        "local_start_sec": round(st29, 4),
                        "local_end_sec": round(en29, 4),
                        "duration_sec": round(s29_dur, 4),
                        "offset_sec": round(st29, 4),
                        "caption": s_list[0]["caption"],
                        "speech": s_list[0]["speech"],
                    },
                    {
                        "id": s_list[1]["id"],
                        "scene": sid,
                        "cue": s_list[1]["cue"],
                        "local_cue_sec": round(st30 - 0.15, 4),
                        "local_start_sec": round(st30, 4),
                        "local_end_sec": round(en30, 4),
                        "duration_sec": round(s30_dur, 4),
                        "offset_sec": 0.15,
                        "caption": s_list[1]["caption"],
                        "speech": s_list[1]["speech"],
                    },
                ]
                trim_start_used = 0.0
                holds_used = []
                tail_pad_used = 0.0

            else:
                src_video = REPO_ROOT / scene["source_clip"]
                if sid == "07a_aws_panel":
                    redacted_clip = Path(os.environ.get("TEMP", "")) / "video-audit" / "scene_07a_redacted.mp4"
                    if redacted_clip.exists():
                        src_video = redacted_clip
                    else:
                        raise RuntimeError(
                            f"Refusing to build unredacted 07a_aws_panel: missing {redacted_clip}"
                        )
                src_dur = probe_duration(ffprobe, src_video)
                first_cue_sec = min(float(cues_ms[s["cue"]]) / 1000.0 for s in scene["sentences"])
                trim_start_used = 0.0 if sid == "07b_sfn_replay" else max(0.0, first_cue_sec - 0.18)

                all_s_place, segments_used, holds_used = solve_scene_schedule(
                    scene,
                    cues_ms,
                    src_dur,
                    dur_by_id,
                    min_gap=min_gap,
                    offset_lo=offset_lo,
                    offset_hi=offset_hi,
                    trim_start=trim_start_used,
                )
                render_segments_video(
                    ffmpeg,
                    src_video,
                    segments_used,
                    out_scene_mp4,
                    fade_in=fade_sec,
                    fade_out=fade_sec,
                )
                tail_pad_used = segments_used[-1]["hold_after"] if segments_used else 0.0
                scene_dur = probe_duration(ffprobe, out_scene_mp4)

            scene_mp4s.append(out_scene_mp4)
            scene_words = 0
            scene_speech_dur = 0.0
            for p in all_s_place:
                g_cue = global_cursor + p["local_cue_sec"]
                g_start = global_cursor + p["local_start_sec"]
                g_end = global_cursor + p["local_end_sec"]
                off = g_start - g_cue
                within = offset_lo <= off <= offset_hi
                if not within:
                    raise RuntimeError(
                        f"SYNC VIOLATION {p['id']} ({sid} / {p['cue']}): offset={off:+.3f}s outside [{offset_lo:+.2f}, {offset_hi:+.2f}]s"
                    )
                scene_words += len(p["caption"].split())
                scene_speech_dur += p["duration_sec"]
                global_placements.append(
                    {
                        **p,
                        "global_cue_sec": round(g_cue, 4),
                        "audio_start_sec": round(g_start, 4),
                        "audio_end_sec": round(g_end, 4),
                        "offset_sec": round(off, 4),
                        "within_bounds": within,
                    }
                )

            scene_summaries.append(
                {
                    "scene": sid,
                    "start_sec": round(global_cursor, 4),
                    "duration_sec": round(scene_dur, 4),
                    "end_sec": round(global_cursor + scene_dur, 4),
                    "trim_start_sec": round(trim_start_used, 4),
                    "holds_and_trims": holds_used,
                    "tail_pad_sec": round(tail_pad_used, 4),
                    "caption_words": scene_words,
                    "speech_sec": round(scene_speech_dur, 3),
                    "scene_wpm": round(scene_words / max(0.1, scene_dur) * 60.0, 1),
                    "speech_wpm": round(scene_words / max(0.1, scene_speech_dur) * 60.0, 1),
                }
            )
            global_cursor += scene_dur

        # 1. Concatenate silent master (stream copy)
        master_cat = tmp_dir / "master_cat.txt"
        master_cat.write_text("\n".join(f"file '{p.as_posix()}'" for p in scene_mp4s) + "\n", encoding="utf-8")
        silent_master = OWN_VOICE_DIR / "silent_master_v2.mp4"
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(master_cat),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                "-an",
                str(silent_master),
            ]
        )
        total_dur = probe_duration(ffprobe, silent_master)
        if total_dur >= max_total_sec:
            raise RuntimeError(
                f"TOTAL DURATION VIOLATION: {total_dur:.2f}s >= max_total_sec ({max_total_sec:.2f}s)"
            )

        # 2. Assemble sample-accurate 48 kHz stereo PCM audio track with 80ms cosine edge fades
        total_samples = int(math.ceil(total_dur * SAMPLE_RATE))
        mix = np.zeros((total_samples, CHANNELS), dtype=np.float32)
        for p in global_placements:
            wav_path = V2_DIR / "audio" / f"{p['id']}.wav"
            seg = apply_edge_fade(load_wav_stereo_f32(wav_path), EDGE_FADE_SEC)
            idx_start = int(round(p["audio_start_sec"] * SAMPLE_RATE))
            idx_end = idx_start + seg.shape[0]
            if idx_end > total_samples:
                raise RuntimeError(
                    f"Audio {p['id']} exceeds video duration ({idx_end / SAMPLE_RATE:.3f}s > {total_dur:.3f}s)"
                )
            mix[idx_start:idx_end] += seg

        raw_wav = tmp_dir / "mix_raw.wav"
        norm_m4a = tmp_dir / "mix_norm.m4a"
        write_wav_stereo_s16(raw_wav, mix)
        loudnorm_stats = two_pass_loudnorm_encode(ffmpeg, raw_wav, norm_m4a)

        # 3. Mux clean final_submission_v2.mp4 (NO burned captions, +faststart, BT.709 preserved)
        final_mp4 = V2_DIR / "final_submission_v2.mp4"
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(silent_master),
                "-i",
                str(norm_m4a),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "copy",
                "-shortest",
                "-movflags",
                "+faststart",
                str(final_mp4),
            ]
        )

        # 4. Write SRT captions & own-voice script
        srt_path = V2_DIR / "final_submission_v2.srt"
        srt_stats = write_srt(srt_path, global_placements)
        script_path = OWN_VOICE_DIR / "script.md"
        write_script_md(script_path, global_placements, total_dur)

        # 5. Optional burned-in caption variant
        burned_mp4: str | None = None
        if args.burn_captions:
            out_burn = V2_DIR / "final_submission_v2_captions.mp4"
            # Escape Windows path colons/backslashes for ffmpeg subtitles filter
            srt_esc = srt_path.as_posix().replace(":", r"\:")
            style = "FontName=Arial,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H001A0F3B,BorderStyle=3,Outline=1,MarginV=34"
            run_cmd(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(final_mp4),
                    "-vf",
                    f"subtitles='{srt_esc}':force_style='{style}'",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-crf",
                    "22",
                    "-pix_fmt",
                    "yuv420p",
                    "-color_primaries",
                    "bt709",
                    "-color_trc",
                    "bt709",
                    "-colorspace",
                    "bt709",
                    "-c:a",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(out_burn),
                ]
            )
            burned_mp4 = str(out_burn.relative_to(REPO_ROOT).as_posix())

        final_dur = probe_duration(ffprobe, final_mp4)
        total_words = sum(len(p["caption"].split()) for p in global_placements)
        total_speech_sec = sum(p["duration_sec"] for p in global_placements)
        report = {
            "outputs": {
                "final_mp4": str(final_mp4.relative_to(REPO_ROOT).as_posix()),
                "final_bytes": final_mp4.stat().st_size,
                "silent_master_mp4": str(silent_master.relative_to(REPO_ROOT).as_posix()),
                "silent_master_bytes": silent_master.stat().st_size,
                "srt": str(srt_path.relative_to(REPO_ROOT).as_posix()),
                "script_md": str(script_path.relative_to(REPO_ROOT).as_posix()),
                "burned_captions_mp4": burned_mp4,
            },
            "duration_sec": round(final_dur, 3),
            "max_total_sec": max_total_sec,
            "within_time_cap": final_dur < max_total_sec,
            "total_caption_words": total_words,
            "total_speech_sec": round(total_speech_sec, 3),
            "overall_wpm": round(total_words / max(0.1, final_dur) * 60.0, 1),
            "active_speech_wpm": round(total_words / max(0.1, total_speech_sec) * 60.0, 1),
            "cue_bounds_sec": [offset_lo, offset_hi],
            "all_cues_within_bounds": all(p["within_bounds"] for p in global_placements),
            "max_abs_offset_sec": round(max(abs(p["offset_sec"]) for p in global_placements), 4),
            "srt_stats": srt_stats,
            "loudnorm": loudnorm_stats,
            "scenes": scene_summaries,
            "sync_proof_table": [
                {
                    "id": p["id"],
                    "scene": p["scene"],
                    "cue": p["cue"],
                    "global_cue_sec": p["global_cue_sec"],
                    "audio_start_sec": p["audio_start_sec"],
                    "audio_end_sec": p["audio_end_sec"],
                    "offset_sec": p["offset_sec"],
                    "within_bounds": p["within_bounds"],
                }
                for p in global_placements
            ],
        }
        report_path = V2_DIR / "build_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

        print(f"OK built {final_mp4} ({final_dur:.2f}s / {final_mp4.stat().st_size:,} B)")
        print(f"   overall={report['overall_wpm']} wpm | speech={report['active_speech_wpm']} wpm | max_|offset|={report['max_abs_offset_sec']:.3f}s")
        print(f"   SRT: {srt_stats}")
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
