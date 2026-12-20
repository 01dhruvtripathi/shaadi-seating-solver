#!/usr/bin/env python3
"""Mux a human voiceover track onto video/v2/own_voice/silent_master_v2.mp4.

Usage:
  python video/v2/own_voice/mux_own_voice.py my_voice.wav [--output out.mp4]

Applies two-pass EBU R128 loudnorm (I=-16 LUFS, TP=-1.5 dBTP, LRA=11),
encodes AAC 192 kbps 48 kHz stereo, stream-copies the H.264 video track,
and writes with +faststart.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SILENT = HERE / "silent_master_v2.mp4"
DEFAULT_OUT = HERE / "final_own_voice.mp4"
MAX_MISMATCH_SEC = 3.0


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


def run_cmd(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(
        cmd,
        check=False,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Mux human voiceover onto silent_master_v2.mp4.")
    parser.add_argument("audio", help="Input voiceover file (.wav, .mp3, .m4a, etc.)")
    parser.add_argument("--silent", default=str(DEFAULT_SILENT), help="Path to silent_master_v2.mp4")
    parser.add_argument("--output", default=str(DEFAULT_OUT), help="Output MP4 path")
    parser.add_argument("--force", action="store_true", help="Proceed with warning even if duration differs > 3.0s")
    args = parser.parse_args()

    audio_path = Path(args.audio).resolve()
    silent_path = Path(args.silent).resolve()
    out_path = Path(args.output).resolve()

    if not audio_path.exists():
        print(f"ERROR: audio file not found: {audio_path}", file=sys.stderr)
        return 1
    if not silent_path.exists():
        print(f"ERROR: silent master not found: {silent_path}", file=sys.stderr)
        return 1

    ffmpeg = find_bin("ffmpeg")
    ffprobe = find_bin("ffprobe")

    vid_dur = probe_duration(ffprobe, silent_path)
    aud_dur = probe_duration(ffprobe, audio_path)
    diff = aud_dur - vid_dur
    print(f"Video: {vid_dur:.2f}s | Audio: {aud_dur:.2f}s | Diff: {diff:+.2f}s")

    if abs(diff) > MAX_MISMATCH_SEC and not args.force:
        print(
            f"ERROR: duration mismatch ({diff:+.2f}s) exceeds +/-{MAX_MISMATCH_SEC:.1f}s. "
            "Trim/re-record to match video/v2/own_voice/script.md or pass --force.",
            file=sys.stderr,
        )
        return 2
    if abs(diff) > MAX_MISMATCH_SEC:
        print(f"WARNING: proceeding with mismatch {diff:+.2f}s (--force).", file=sys.stderr)

    tmp_dir = Path(tempfile.mkdtemp(prefix="shaadi-own-voice-"))
    try:
        # Gently pad if shorter or trim if slightly longer
        aligned_wav = tmp_dir / "aligned.wav"
        pad_filter = f"apad=whole_dur={vid_dur:.4f},atrim=0:{vid_dur:.4f},asetpts=PTS-STARTPTS"
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(audio_path),
                "-af",
                pad_filter,
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(aligned_wav),
            ]
        )

        # Two-pass loudnorm (I=-16 LUFS, TP=-1.5 dBTP, LRA=11)
        p1 = run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(aligned_wav),
                "-af",
                "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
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

        ln_filt = (
            "loudnorm=I=-16:TP=-1.5:LRA=11:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
        norm_m4a = tmp_dir / "norm.m4a"
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(aligned_wav),
                "-af",
                ln_filt,
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(norm_m4a),
            ]
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(silent_path),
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
                str(out_path),
            ]
        )
        final_dur = probe_duration(ffprobe, out_path)
        print(f"OK wrote {out_path} ({final_dur:.2f}s, {out_path.stat().st_size:,} B)")
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
