"""Phase 3 clean scene recorder for Shaadi Seating Solver v2 demo video.

Uses Playwright Python with cached Chromium 1255 (no browser download) inside
%TEMP%\\video-venv. Records fresh-context 1920x1080 WebM clips with injected
cursor + marigold highlight ring (ZERO app edits), exact cue timestamps in
video/v2/cues_XX.json, plus 1920x1080 HTML/PNG title and close cards.

Usage (do NOT run without coordinator approval for live API budget):
  %TEMP%\\video-venv\\Scripts\\python.exe video/v2/record_scenes.py
  %TEMP%\\video-venv\\Scripts\\python.exe video/v2/record_scenes.py --scenes 01,02,08
  %TEMP%\\video-venv\\Scripts\\python.exe video/v2/record_scenes.py --dry-run
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from playwright.sync_api import Browser, BrowserContext, Locator, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "video" / "v2"
CLIPS_DIR = OUT_DIR / "clips"

BASE_URL = "https://main.d2q3i7xzaymsbe.amplifyapp.com"
API_URL = "https://m6olxubk19.execute-api.ap-south-1.amazonaws.com"
CHROME_EXE = r"C:\Users\hp\AppData\Local\ms-playwright\chromium-1255\chrome-win64\chrome.exe"
MAX_API_REQS = 58
MAX_SCENE_ATTEMPTS = 2
VIEWPORT = {"width": 1920, "height": 1080}

# Injected cursor + soft pulsing marigold highlight ring (pure DOM overlay, zero app edits).
OVERLAY_INIT_JS = r"""
(() => {
  const STYLE_ID = "__v2_overlay_style";
  const CURSOR_ID = "__v2_cursor";
  const RING_ID = "__v2_highlight_ring";

  function ensureOverlay() {
    if (!document.documentElement) return;
    if (!document.getElementById(STYLE_ID)) {
      const st = document.createElement("style");
      st.id = STYLE_ID;
      st.textContent = `
        @keyframes __v2Pulse {
          0%, 100% { transform: scale(1); opacity: 0.96; box-shadow: 0 0 0 0 rgba(240, 165, 0, 0.55), 0 0 18px rgba(240, 165, 0, 0.45); }
          50% { transform: scale(1.018); opacity: 1; box-shadow: 0 0 0 7px rgba(240, 165, 0, 0.0), 0 0 24px rgba(240, 165, 0, 0.6); }
        }
        #${CURSOR_ID} {
          position: fixed;
          left: 0;
          top: 0;
          width: 28px;
          height: 28px;
          pointer-events: none;
          z-index: 2147483647;
          transform: translate(-120px, -120px);
          transition: opacity 150ms ease;
          filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.42));
        }
        #${RING_ID} {
          position: fixed;
          left: 0;
          top: 0;
          width: 0;
          height: 0;
          border: 3px solid #F0A500;
          border-radius: 12px;
          background: rgba(240, 165, 0, 0.09);
          pointer-events: none;
          z-index: 2147483646;
          opacity: 0;
          transition: opacity 180ms ease;
          animation: __v2Pulse 1.35s ease-in-out infinite;
          box-sizing: border-box;
        }
      `;
      (document.head || document.documentElement).appendChild(st);
    }
    if (!document.getElementById(RING_ID)) {
      const ring = document.createElement("div");
      ring.id = RING_ID;
      document.documentElement.appendChild(ring);
    }
    if (!document.getElementById(CURSOR_ID)) {
      const cur = document.createElement("div");
      cur.id = CURSOR_ID;
      cur.innerHTML = `<svg width="28" height="28" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4.5 3.5L22.5 13.8L14.2 15.6L11.2 23.6L4.5 3.5Z" fill="#3B0F1A" stroke="#FFFFFF" stroke-width="2.2" stroke-linejoin="round"/>
      </svg>`;
      document.documentElement.appendChild(cur);
    }
  }

  window.__v2CursorPos = { x: 960, y: 540 };
  window.__v2MoveCursor = (x, y) => {
    ensureOverlay();
    const cur = document.getElementById(CURSOR_ID);
    if (!cur) return;
    window.__v2CursorPos = { x, y };
    cur.style.transform = `translate(${Math.round(x - 4)}px, ${Math.round(y - 3)}px)`;
    cur.style.opacity = "1";
  };

  window.__v2HighlightRect = (x, y, width, height, pad = 8) => {
    ensureOverlay();
    const ring = document.getElementById(RING_ID);
    if (!ring) return;
    ring.style.left = `${Math.round(x - pad)}px`;
    ring.style.top = `${Math.round(y - pad)}px`;
    ring.style.width = `${Math.round(width + pad * 2)}px`;
    ring.style.height = `${Math.round(height + pad * 2)}px`;
    ring.style.opacity = "1";
  };

  window.__v2Highlight = (selector, pad = 8) => {
    ensureOverlay();
    const el = document.querySelector(selector);
    if (!el) return false;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return false;
    window.__v2HighlightRect(r.left, r.top, r.width, r.height, pad);
    return true;
  };

  window.__v2ClearHighlight = () => {
    const ring = document.getElementById(RING_ID);
    if (ring) ring.style.opacity = "0";
  };

  document.addEventListener("DOMContentLoaded", ensureOverlay);
  window.addEventListener("load", ensureOverlay);
})();
"""


class ApiBudgetError(RuntimeError):
    """Raised when the strict live API request budget is reached."""


class SceneAbortError(RuntimeError):
    """Raised when a scene hits offline mode, console errors, or HTTP >= 400."""


class ApiTracker:
    def __init__(self, cap: int = MAX_API_REQS) -> None:
        self.cap = cap
        self.count = 0
        self.preflight_count = 0

    def increment(self, label: str, is_preflight: bool = False) -> None:
        if is_preflight:
            self.preflight_count += 1
            return
        self.count += 1
        print(f"  [api] api_reqs={self.count}/{self.cap} ({label})", flush=True)
        if self.count > self.cap:
            raise ApiBudgetError(f"Exceeded MAX_API_REQS={self.cap} on {label}")


def ffprobe_duration_ms(video_path: Path) -> int:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return int(round(float(res.stdout.strip()) * 1000.0))


def http_json(method: str, path: str, body: dict | None, tracker: ApiTracker) -> dict:
    url = f"{API_URL}{path}"
    tracker.increment(f"prewarm {method} {path}")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"Pre-warm {method} {path} failed HTTP {exc.code}: {detail}") from exc


def prewarm_backend(tracker: ApiTracker) -> None:
    print("[prewarm] Warming /health, baseline seed, and seed=101 solve (3 reqs)...", flush=True)
    health = http_json("GET", "/health", None, tracker)
    print(f"[prewarm] /health ok (mode={health.get('mode')}, version={health.get('version')})", flush=True)
    ev = http_json("POST", "/events/seed-demo", {"scenario": "baseline"}, tracker)
    event_id = ev.get("event_id", "demo-baseline")
    solved = http_json("POST", "/solve", {"event_id": event_id, "seed": 101}, tracker)
    hv = solved.get("best_plan", solved.get("plans", {}).get("comfort", {})).get("hard_violations")
    print(f"[prewarm] /solve {event_id} complete (hv={hv})", flush=True)


def ease_in_out_cubic(t: float) -> float:
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def move_cursor_smooth(page: Page, x1: float, y1: float, steps: int = 20, total_ms: int = 400) -> None:
    start = page.evaluate("() => window.__v2CursorPos || {x: 960, y: 540}")
    x0, y0 = float(start["x"]), float(start["y"])
    step_ms = max(10, total_ms / max(1, steps))
    for i in range(1, steps + 1):
        p = ease_in_out_cubic(i / steps)
        nx = x0 + (x1 - x0) * p
        ny = y0 + (y1 - y0) * p
        page.mouse.move(nx, ny)
        page.evaluate("([x, y]) => window.__v2MoveCursor(x, y)", [nx, ny])
        page.wait_for_timeout(step_ms)


def highlight_locator(page: Page, locator: Locator, pad: int = 8) -> dict | None:
    box = locator.bounding_box()
    if not box:
        return None
    page.evaluate(
        "([x, y, w, h, p]) => window.__v2HighlightRect(x, y, w, h, p)",
        [box["x"], box["y"], box["width"], box["height"], pad],
    )
    return box


def smooth_scroll_into_view(page: Page, locator: Locator) -> None:
    locator.evaluate("el => el.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' })")
    page.wait_for_timeout(380)


def smooth_move_and_hover(
    page: Page,
    locator: Locator,
    label: str | None = None,
    cue_fn: Callable[[str], None] | None = None,
    hover_ms: int = 550,
    pad: int = 8,
    move_ms: int = 400,
) -> dict:
    smooth_scroll_into_view(page, locator)
    box = locator.bounding_box()
    if not box:
        raise RuntimeError(f"Element not visible for hover: {label or locator}")
    cx = box["x"] + box["width"] / 2.0
    cy = box["y"] + box["height"] / 2.0
    move_cursor_smooth(page, cx, cy, steps=20, total_ms=move_ms)
    highlight_locator(page, locator, pad=pad)
    if label and cue_fn:
        cue_fn(label)
    page.wait_for_timeout(hover_ms)
    return box


def smooth_move_and_click(
    page: Page,
    locator: Locator,
    label: str | None = None,
    cue_fn: Callable[[str], None] | None = None,
    hover_ms: int = 520,
    pad: int = 8,
    clear_after: bool = True,
) -> None:
    smooth_move_and_hover(page, locator, label=label, cue_fn=cue_fn, hover_ms=hover_ms, pad=pad)
    locator.click()
    if clear_after:
        page.wait_for_timeout(160)
        page.evaluate("() => window.__v2ClearHighlight()")


def assert_healthy_page(page: Page, state: dict) -> None:
    if state["console_errors"]:
        raise SceneAbortError(f"Console errors: {state['console_errors'][:3]}")
    if state["http_errors"]:
        raise SceneAbortError(f"HTTP >= 400 responses: {state['http_errors'][:3]}")
    offline = page.locator("text=/Offline sample/i")
    if offline.count() > 0 and offline.first.is_visible():
        raise SceneAbortError("Offline sample banner appeared unexpectedly!")


def wait_for_baseline_ready(page: Page, state: dict) -> None:
    page.goto(f"{BASE_URL}/", wait_until="domcontentloaded", timeout=35_000)
    page.get_by_role("status").filter(has_text="Baseline · Ready").wait_for(state="visible", timeout=30_000)
    page.get_by_role("group", name="Seating floor plan").or_(
        page.locator('[role="group"][aria-label*="floor plan" i]')
    ).first.wait_for(state="visible", timeout=30_000)
    page.evaluate(
        "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )
    page.wait_for_timeout(450)
    assert_healthy_page(page, state)


def solve_demo_baseline(page: Page, state: dict) -> None:
    ribbon_btn = page.locator(".welcome-ribbon").get_by_role("button", name="Try the demo wedding")
    if ribbon_btn.count() > 0 and ribbon_btn.first.is_visible():
        ribbon_btn.first.click()
    else:
        page.get_by_role("button", name="Solve Seating").first.click()
    page.locator(".hero-pill").filter(has_text="0 Hard Violations").wait_for(state="visible", timeout=35_000)
    page.get_by_role("region", name="Seating plan summary").wait_for(state="visible", timeout=20_000)
    page.wait_for_timeout(400)
    assert_healthy_page(page, state)


def search_and_open_guest(
    page: Page,
    query: str,
    cue_fn: Callable[[str], None] | None = None,
    cue_label: str | None = None,
    hold_ms: int = 4500,
    highlight_why_text: str | None = None,
) -> Locator:
    clear_btn = page.get_by_role("button", name="Clear guest search")
    if clear_btn.count() > 0 and clear_btn.first.is_visible():
        clear_btn.first.click()
        page.wait_for_timeout(220)

    search_input = page.locator("#guest-search-input")
    smooth_scroll_into_view(page, search_input)
    search_input.click()
    search_input.fill("")
    search_input.type(query, delay=60)
    page.wait_for_timeout(400)

    match_btn = page.locator(".search-match-btn").first
    match_btn.wait_for(state="visible", timeout=10_000)
    smooth_move_and_click(page, match_btn, hover_ms=420, clear_after=True)

    why_panel = page.get_by_role("region", name="Guest explanation panel")
    why_panel.wait_for(state="visible", timeout=10_000)
    smooth_scroll_into_view(page, why_panel)

    target = why_panel
    if highlight_why_text:
        sub = why_panel.get_by_text(highlight_why_text, exact=False).first
        if sub.count() > 0 and sub.is_visible():
            target = sub

    highlight_locator(page, target, pad=10)
    if cue_label and cue_fn:
        cue_fn(cue_label)
    page.wait_for_timeout(hold_ms)
    page.evaluate("() => window.__v2ClearHighlight()")
    return why_panel


def scene_01(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """Live solved winter hall overview with smooth hover over heater, cold door, and aisle."""
    wait_for_baseline_ready(page, state)
    solve_demo_baseline(page, state)

    floor_group = page.locator('[role="group"][aria-label*="floor plan" i]').first
    smooth_scroll_into_view(page, floor_group)
    page.evaluate("() => window.__v2MoveCursor(960, 520)")
    cue("s1_hall_visible")
    page.wait_for_timeout(2200)

    # Smooth hover over H1 patio heater fixture (falls back to warm table area if title selector absent).
    heater = page.locator("svg g.fp-fixture", has_text="H1").first
    if heater.count() > 0 and heater.is_visible():
        smooth_move_and_hover(page, heater, hover_ms=1300, pad=10, move_ms=520)
    else:
        move_cursor_smooth(page, 640, 520, steps=22, total_ms=520)
        page.wait_for_timeout(1300)

    # Smooth hover over D1 main entrance door fixture + record s1_door_hover cue.
    door = page.locator("svg g.fp-fixture", has_text="D1").first
    if door.count() > 0 and door.is_visible():
        smooth_move_and_hover(page, door, label="s1_door_hover", cue_fn=cue, hover_ms=1800, pad=10, move_ms=520)
    else:
        cue("s1_door_hover")
        move_cursor_smooth(page, 960, 320, steps=22, total_ms=520)
        page.wait_for_timeout(1800)

    # Brief sweep along central accessible aisle (T21/T22 flanking aisle).
    page.evaluate("() => window.__v2ClearHighlight()")
    t21 = page.locator("svg g.fp-table-group", has_text="T21").first
    if t21.count() > 0 and t21.is_visible():
        smooth_move_and_hover(page, t21, hover_ms=1200, pad=8, move_ms=480)
    page.evaluate("() => window.__v2ClearHighlight()")
    page.wait_for_timeout(500)


def scene_02(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """Welcome ribbon -> Try demo wedding -> real live solve wait -> 3 flavors."""
    wait_for_baseline_ready(page, state)
    page.evaluate("() => window.scrollTo(0, 0)")
    ribbon = page.locator(".welcome-ribbon")
    demo_btn = ribbon.get_by_role("button", name="Try the demo wedding")
    highlight_locator(page, ribbon, pad=8)
    cue("s2_ready")
    page.wait_for_timeout(3500)

    smooth_move_and_hover(page, demo_btn, label="s2_click_demo", cue_fn=cue, hover_ms=550, pad=8)
    demo_btn.click()
    cue("s2_solve_started")
    page.evaluate("() => window.__v2ClearHighlight()")

    # Record REAL live solve latency — NO cutting!
    page.locator(".hero-pill").filter(has_text="0 Hard Violations").wait_for(state="visible", timeout=35_000)
    summary = page.get_by_role("region", name="Seating plan summary")
    summary.wait_for(state="visible", timeout=20_000)
    highlight_locator(page, summary, pad=8)
    cue("s2_plan_ready")
    page.wait_for_timeout(4500)

    tabs = page.get_by_role("tablist", name="Optimization flavor").get_by_role("tab")
    smooth_move_and_click(page, tabs.nth(1), label="s2_click_family", cue_fn=cue, hover_ms=500, clear_after=False)
    page.wait_for_timeout(4000)

    smooth_move_and_click(page, tabs.nth(0), hover_ms=450, clear_after=True)
    page.wait_for_timeout(1500)


def scene_03(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """Why here? proof for elder G072, wheelchair G120, Chacha G001, Mama G003."""
    wait_for_baseline_ready(page, state)
    solve_demo_baseline(page, state)

    search_and_open_guest(
        page,
        "G072",
        cue_fn=cue,
        cue_label="s3_elder_why",
        hold_ms=4500,
        highlight_why_text="Warm Zone",
    )
    search_and_open_guest(
        page,
        "G120",
        cue_fn=cue,
        cue_label="s3_wc_why",
        hold_ms=4500,
        highlight_why_text="Accessible",
    )
    search_and_open_guest(
        page,
        "Chacha",
        cue_fn=cue,
        cue_label="s3_chacha_why",
        hold_ms=4500,
        highlight_why_text="Kept Apart With Care",
    )
    search_and_open_guest(
        page,
        "G003",
        cue_fn=cue,
        cue_label="s3_mama_why",
        hold_ms=4500,
        highlight_why_text="Kept Apart With Care",
    )


def scene_04(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """Compare with simple list-order seating (16 broken vs 0)."""
    wait_for_baseline_ready(page, state)
    solve_demo_baseline(page, state)

    compare_btn = page.get_by_role("button", name="Compare with simple seating")
    smooth_move_and_click(page, compare_btn, label="s4_compare_open", cue_fn=cue, hover_ms=550)

    panel = page.get_by_role("region", name="Compare with simple list-order seating")
    panel.wait_for(state="visible", timeout=10_000)
    smooth_scroll_into_view(page, panel)

    naive_col = panel.locator(".compare-table .compare-num--bad").first
    if naive_col.count() > 0 and naive_col.is_visible():
        highlight_locator(page, panel.locator(".compare-svg").first, pad=8)
    cue("s4_compare_hold")
    page.wait_for_timeout(4500)

    solver_cell = panel.locator(".compare-table .compare-num--ok").first
    target = panel.locator(".compare-table-wrap").first if panel.locator(".compare-table-wrap").count() > 0 else panel
    if solver_cell.count() > 0 and solver_cell.is_visible():
        move_cursor_smooth(
            page,
            solver_cell.bounding_box()["x"] + solver_cell.bounding_box()["width"] / 2.0,
            solver_cell.bounding_box()["y"] + solver_cell.bounding_box()["height"] / 2.0,
            steps=18,
            total_ms=380,
        )
    highlight_locator(page, target, pad=8)
    cue("s4_compare_solver")
    page.wait_for_timeout(4500)
    page.evaluate("() => window.__v2ClearHighlight()")


def scene_05(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """Heater Off -> ConflictPanel exact shortfall -> Apply Fix recovery."""
    wait_for_baseline_ready(page, state)
    solve_demo_baseline(page, state)

    heater_off_btn = page.get_by_role("button", name="Heater Off · Infeasible")
    smooth_move_and_click(page, heater_off_btn, label="s5_heater_off_click", cue_fn=cue, hover_ms=550)
    page.get_by_role("status").filter(has_text="Heater Off · Ready").wait_for(state="visible", timeout=25_000)
    page.wait_for_timeout(500)
    assert_healthy_page(page, state)

    solve_btn = page.get_by_role("button", name="Solve Seating").first
    smooth_move_and_click(page, solve_btn, hover_ms=480)

    conflict_panel = page.get_by_role("region", name="Infeasible conflict diagnostics")
    conflict_panel.wait_for(state="visible", timeout=30_000)
    smooth_scroll_into_view(page, conflict_panel)
    highlight_locator(page, conflict_panel, pad=8)
    cue("s5_conflict_open")
    page.wait_for_timeout(5000)

    apply_fix_btn = conflict_panel.get_by_role("button", name="Apply Fix: Turn Heaters On").first
    smooth_move_and_hover(page, apply_fix_btn, label="s5_fixes_hover", cue_fn=cue, hover_ms=3000, pad=8)
    apply_fix_btn.click()
    page.evaluate("() => window.__v2ClearHighlight()")

    page.locator(".hero-pill").filter(has_text="0 Hard Violations").wait_for(state="visible", timeout=35_000)
    page.evaluate("() => window.scrollTo({ top: 0, behavior: 'smooth' })")
    page.wait_for_timeout(3000)


def scene_06(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """Lock card -> Late RSVP 5-guest Kulkarni family -> Preview -> Ripple diff."""
    wait_for_baseline_ready(page, state)
    solve_demo_baseline(page, state)

    # Search and freeze G001 Ramesh Sharma (Chacha) so a specific printed card is visibly locked.
    why_panel = search_and_open_guest(page, "G001", hold_ms=500)
    freeze_btn = why_panel.get_by_role("button", name="Freeze / Printed Card")
    smooth_move_and_click(page, freeze_btn, label="s6_lock_card", cue_fn=cue, hover_ms=520, clear_after=False)
    why_panel.get_by_role("button", name="Printed Card Frozen — Unlock Seat").wait_for(
        state="visible", timeout=5_000
    )
    page.wait_for_timeout(2500)
    page.evaluate("() => window.__v2ClearHighlight()")

    clear_btn = page.get_by_role("button", name="Clear guest search")
    if clear_btn.count() > 0 and clear_btn.first.is_visible():
        clear_btn.first.click()
        page.wait_for_timeout(250)

    late_btn = page.get_by_role("button", name="+ Late RSVP")
    smooth_move_and_click(page, late_btn, label="s6_modal_open", cue_fn=cue, hover_ms=520)

    dialog = page.get_by_role("dialog", name="Add Late RSVP Family")
    dialog.wait_for(state="visible", timeout=10_000)
    page.wait_for_timeout(400)

    demo_family_btn = dialog.get_by_role("button", name="Use Demo Family of 5")
    smooth_move_and_click(page, demo_family_btn, hover_ms=500)
    page.wait_for_timeout(3000)

    preview_btn = dialog.get_by_role("button", name="Preview who moves")
    smooth_move_and_click(page, preview_btn, label="s6_preview_click", cue_fn=cue, hover_ms=500)
    page.wait_for_timeout(3000)

    submit_btn = dialog.get_by_role("button", name="Seat 5 Guests & Repair")
    smooth_move_and_click(page, submit_btn, hover_ms=500)

    ripple = page.get_by_role("region", name="Late RSVP ripple diff summary")
    ripple.wait_for(state="visible", timeout=35_000)
    smooth_scroll_into_view(page, ripple)
    highlight_locator(page, ripple, pad=8)
    cue("s6_ripple_visible")
    page.wait_for_timeout(6000)
    page.evaluate("() => window.__v2ClearHighlight()")


def scene_07a(page: Page, state: dict, cue: Callable[[str], None]) -> None:
    """How this runs on AWS panel: SVG pipeline, measured timings, estimate cost."""
    wait_for_baseline_ready(page, state)
    solve_demo_baseline(page, state)

    aws_btn = page.get_by_role("button", name="How this runs on AWS")
    smooth_move_and_click(page, aws_btn, label="s7_aws_open", cue_fn=cue, hover_ms=550)

    panel = page.get_by_role("region", name="How this runs on AWS")
    panel.wait_for(state="visible", timeout=10_000)
    smooth_scroll_into_view(page, panel)
    page.wait_for_timeout(3000)

    svg_wrap = panel.locator(".aws-svg-wrap").first
    highlight_locator(page, svg_wrap, pad=8)
    cue("s7_aws_diagram")
    page.wait_for_timeout(5500)

    detail_grid = panel.locator(".aws-detail-grid").first
    smooth_scroll_into_view(page, detail_grid)
    highlight_locator(page, detail_grid, pad=8)
    cue("s7_aws_timings")
    page.wait_for_timeout(5500)
    page.evaluate("() => window.__v2ClearHighlight()")


SCENES: dict[str, Callable[[Page, dict, Callable[[str], None]], None]] = {
    "01": scene_01,
    "02": scene_02,
    "03": scene_03,
    "04": scene_04,
    "05": scene_05,
    "06": scene_06,
    "07a": scene_07a,
}


def render_html_card(browser: Browser, html_body: str, out_png: Path) -> None:
    context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
    page = context.new_page()
    page.set_content(html_body, wait_until="load")
    page.wait_for_timeout(200)
    page.screenshot(path=str(out_png), full_page=False)
    context.close()
    print(f"[card] Wrote {out_png.relative_to(REPO_ROOT)} ({out_png.stat().st_size:,} B)", flush=True)


def generate_title_card(browser: Browser) -> Path:
    out_png = CLIPS_DIR / "scene_01_title.png"
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8" /><style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: "Plus Jakarta Sans", "Segoe UI", system-ui, sans-serif;
    background:
      radial-gradient(960px 640px at 50% 34%, rgba(240, 165, 0, 0.22), transparent 64%),
      radial-gradient(760px 520px at 14% 84%, rgba(200, 75, 40, 0.14), transparent 60%),
      linear-gradient(150deg, #2b0912 0%, #3B0F1A 52%, #290811 100%);
    color: #FBF6EE;
    display: flex; align-items: center; justify-content: center;
    position: relative;
  }}
  .frame {{
    position: absolute; inset: 34px; border-radius: 28px;
    border: 2px solid rgba(240, 165, 0, 0.42);
  }}
  .inner {{ text-align: center; max-width: 1460px; padding: 48px 64px; }}
  .rings {{ display: block; width: 96px; height: 96px; margin: 0 auto 30px; }}
  .eyebrow {{
    display: inline-block; padding: 9px 22px; border-radius: 999px;
    background: rgba(240, 165, 0, 0.16); border: 1.5px solid rgba(240, 165, 0, 0.55);
    color: #F8CE6A; font-size: 19px; font-weight: 700; letter-spacing: 0.08em;
    text-transform: uppercase; margin-bottom: 28px;
  }}
  h1 {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 104px; line-height: 1.04; letter-spacing: -0.02em;
    color: #FBF6EE; margin-bottom: 22px;
  }}
  h1 span {{ color: #F0A500; }}
  .sub {{
    font-size: 36px; font-weight: 600; color: rgba(251, 246, 238, 0.94);
    margin-bottom: 22px;
  }}
  .pillars {{
    font-size: 26px; color: rgba(251, 246, 238, 0.78);
    margin-bottom: 44px; letter-spacing: 0.01em;
  }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 14px; justify-content: center; }}
  .chip {{
    padding: 11px 22px; border-radius: 999px;
    background: rgba(30, 82, 63, 0.78); border: 1.5px solid rgba(167, 207, 191, 0.62);
    color: #FBF6EE; font-size: 20px; font-weight: 600;
  }}
</style></head><body>
  <div class="frame"></div>
  <div class="inner">
    <svg class="rings" viewBox="0 0 64 64" fill="none">
      <circle cx="32" cy="32" r="27" stroke="#F0A500" stroke-width="2" stroke-dasharray="4 4.5"/>
      <path d="M32 9C36.8 17.5 36.8 24.5 32 32C27.2 24.5 27.2 17.5 32 9Z" fill="#F0A500"/>
      <path d="M32 55C27.2 46.5 27.2 39.5 32 32C36.8 39.5 36.8 46.5 32 55Z" fill="#F0A500"/>
      <path d="M9 32C17.5 27.2 24.5 27.2 32 32C24.5 36.8 17.5 36.8 9 32Z" fill="#D95D39"/>
      <path d="M55 32C46.5 36.8 39.5 36.8 32 32C39.5 27.2 46.5 27.2 55 32Z" fill="#D95D39"/>
      <circle cx="32" cy="32" r="6" fill="#FBF6EE" stroke="#3B0F1A" stroke-width="2"/>
    </svg>
    <div class="eyebrow">AWS Winter Hacks · ap-south-1 (Mumbai)</div>
    <h1>Shaadi Seating <span>Solver</span></h1>
    <div class="sub">Winter Wedding Seating for 400 Guests</div>
    <div class="pillars">Warm elders · Wheelchair aisles · Feuding uncles apart · Late RSVPs</div>
    <div class="chips">
      <span class="chip">AWS Amplify</span>
      <span class="chip">API Gateway</span>
      <span class="chip">Lambda</span>
      <span class="chip">Step Functions</span>
      <span class="chip">DynamoDB</span>
    </div>
  </div>
</body></html>"""
    render_html_card(browser, body, out_png)
    return out_png


def generate_close_card(browser: Browser) -> Path:
    out_png = CLIPS_DIR / "scene_08_close.png"
    live_url = html.escape(BASE_URL)
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8" /><style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: "Plus Jakarta Sans", "Segoe UI", system-ui, sans-serif;
    background:
      radial-gradient(960px 640px at 50% 30%, rgba(240, 165, 0, 0.22), transparent 64%),
      linear-gradient(155deg, #2b0912 0%, #3B0F1A 55%, #27070f 100%);
    color: #FBF6EE;
    display: flex; align-items: center; justify-content: center;
    position: relative;
  }}
  .frame {{
    position: absolute; inset: 34px; border-radius: 28px;
    border: 2px solid rgba(240, 165, 0, 0.42);
  }}
  .inner {{ text-align: center; width: 1520px; padding: 48px 56px; }}
  h1 {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 92px; line-height: 1.05; color: #FBF6EE; margin-bottom: 14px;
  }}
  h1 span {{ color: #F0A500; }}
  .tag {{ font-size: 28px; color: rgba(251, 246, 238, 0.84); margin-bottom: 36px; }}
  .url-card {{
    background: rgba(251, 246, 238, 0.08);
    border: 1.5px solid rgba(240, 165, 0, 0.42);
    border-radius: 20px; padding: 30px 44px;
    margin: 0 auto 38px; max-width: 1180px; text-align: left;
  }}
  .url-label {{
    font-size: 16px; font-weight: 700; letter-spacing: 0.08em;
    color: #F0A500; text-transform: uppercase; margin-bottom: 6px;
  }}
  .url-val {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 32px; color: #FBF6EE; margin-bottom: 22px;
  }}
  .url-val:last-child {{ margin-bottom: 0; }}
  .divider {{ height: 1px; background: rgba(240, 165, 0, 0.28); margin: 18px 0 22px; }}
  .metrics {{
    display: flex; flex-wrap: wrap; gap: 14px; justify-content: center;
    margin-bottom: 34px;
  }}
  .pill {{
    padding: 12px 22px; border-radius: 999px;
    background: rgba(30, 82, 63, 0.82); border: 1.5px solid rgba(167, 207, 191, 0.65);
    color: #FBF6EE; font-size: 21px; font-weight: 600;
  }}
  .foot {{
    font-size: 18px; color: rgba(251, 246, 238, 0.68); letter-spacing: 0.01em;
  }}
</style></head><body>
  <div class="frame"></div>
  <div class="inner">
    <h1>Shaadi Seating <span>Solver</span></h1>
    <div class="tag">Every elder warm. Every family together. Zero rules broken.</div>
    <div class="url-card">
      <div class="url-label">Live Web App (AWS Amplify)</div>
      <div class="url-val">{live_url}</div>
      <div class="divider"></div>
      <div class="url-label">Public Source Code (GitHub)</div>
      <div class="url-val">https://github.com/01dhruvtripathi/shaadi-seating-solver</div>
    </div>
    <div class="metrics">
      <span class="pill">91/91 pytest (91% cov)</span>
      <span class="pill">44/44 Vitest</span>
      <span class="pill">1,000/1,000 parity</span>
      <span class="pill">31/31 live axe (0 crit/ser/mod)</span>
      <span class="pill">Lighthouse 100 Desktop / 100 A11y</span>
    </div>
    <div class="foot">AWS Amplify · API Gateway · Lambda (Py 3.12 stdlib) · Step Functions Express · DynamoDB · EventBridge · CloudWatch · ap-south-1 · ****3818</div>
  </div>
</body></html>"""
    render_html_card(browser, body, out_png)
    return out_png


def record_single_scene(
    browser: Browser,
    scene_id: str,
    scene_fn: Callable[[Page, dict, Callable[[str], None]], None],
    tracker: ApiTracker,
) -> dict:
    clip_path = CLIPS_DIR / f"scene_{scene_id}.webm"
    cues_path = OUT_DIR / f"cues_{scene_id}.json"

    for attempt in range(1, MAX_SCENE_ATTEMPTS + 1):
        print(f"\n[scene {scene_id}] Attempt {attempt}/{MAX_SCENE_ATTEMPTS}", flush=True)
        temp_dir = Path(tempfile.mkdtemp(prefix=f"shaadi-v2-s{scene_id}-"))
        state = {"console_errors": [], "http_errors": []}
        scene_api_start = tracker.count
        cues: dict[str, int] = {}
        context: BrowserContext | None = None
        page: Page | None = None
        t0 = 0.0

        def on_request(req) -> None:
            if req.url.startswith(API_URL):
                tracker.increment(f"scene_{scene_id} {req.method} {req.url[len(API_URL):]}", is_preflight=(req.method == "OPTIONS"))

        def on_response(resp) -> None:
            if resp.url.startswith(API_URL) and resp.status >= 400:
                state["http_errors"].append(f"{resp.status} {resp.url}")

        def on_console(msg) -> None:
            if msg.type == "error":
                state["console_errors"].append(msg.text)

        def on_pageerror(err) -> None:
            state["console_errors"].append(str(err))

        try:
            context = browser.new_context(
                viewport=VIEWPORT,
                device_scale_factor=1,
                record_video_dir=str(temp_dir),
                record_video_size=VIEWPORT,
                locale="en-US",
            )
            context.add_init_script(OVERLAY_INIT_JS)
            page = context.new_page()
            # Playwright recordVideo begins immediately on new_page().
            t0 = time.perf_counter()
            video = page.video

            page.on("request", on_request)
            page.on("response", on_response)
            page.on("console", on_console)
            page.on("pageerror", on_pageerror)

            def cue(label: str) -> None:
                ms = int(round((time.perf_counter() - t0) * 1000.0))
                cues[label] = ms
                print(f"  [cue] {label} = {ms} ms", flush=True)

            scene_fn(page, state, cue)
            assert_healthy_page(page, state)
            page.close()
            context.close()
            page = None
            context = None

            video.save_as(str(clip_path))
            duration_ms = ffprobe_duration_ms(clip_path)
            payload = {
                "scene": scene_id,
                "clip": str(clip_path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "duration_ms": duration_ms,
                "api_reqs": tracker.count - scene_api_start,
                "cues": cues,
            }
            cues_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            print(
                f"[scene {scene_id}] Saved {clip_path.name} ({clip_path.stat().st_size:,} B, {duration_ms} ms, {payload['api_reqs']} API reqs)",
                flush=True,
            )
            return payload
        except ApiBudgetError:
            raise
        except Exception as exc:
            print(f"[scene {scene_id}] ERROR on attempt {attempt}: {exc}", flush=True)
            if attempt >= MAX_SCENE_ATTEMPTS:
                raise
        finally:
            try:
                if page is not None and not page.is_closed():
                    page.close()
            except Exception:
                pass
            try:
                if context is not None:
                    context.close()
            except Exception:
                pass
            shutil.rmtree(temp_dir, ignore_errors=True)

    raise RuntimeError(f"Unreachable retry loop for scene {scene_id}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Record clean v2 scenes for Shaadi Seating Solver.")
    parser.add_argument(
        "--scenes",
        default="01,02,03,04,05,06,07a,08",
        help="Comma-separated scene IDs to record (choices: 01,02,03,04,05,06,07a,08).",
    )
    parser.add_argument(
        "--skip-prewarm",
        action="store_true",
        help="Skip the 3-request backend pre-warm step.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate script configuration, Chromium path, and scene plan without making any live API requests.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    selected = [s.strip() for s in args.scenes.split(",") if s.strip()]
    valid = set(SCENES.keys()) | {"08"}
    unknown = [s for s in selected if s not in valid]
    if unknown:
        print(f"ERROR: Unknown scene IDs: {unknown}. Valid: {sorted(valid)}", file=sys.stderr)
        return 2

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)

    chrome_exists = Path(CHROME_EXE).exists()
    print(f"BASE_URL={BASE_URL}")
    print(f"API_URL={API_URL}")
    print(f"CHROME_EXE={CHROME_EXE} (exists={chrome_exists})")
    print(f"MAX_API_REQS={MAX_API_REQS}")
    print(f"Selected scenes: {selected}")
    if not chrome_exists:
        print("ERROR: Cached Chromium 1255 executable not found.", file=sys.stderr)
        return 1

    if args.dry_run:
        est_map = {"01": 3, "02": 3, "03": 3, "04": 3, "05": 7, "06": 4, "07a": 3, "08": 0}
        est = (0 if args.skip_prewarm else 3) + sum(est_map[s] for s in selected)
        print(f"[dry-run] Estimated live API requests: ~{est}/{MAX_API_REQS} (0 requests sent).")
        print(f"[dry-run] Title/Close cards will be written under {CLIPS_DIR}")
        return 0

    tracker = ApiTracker(MAX_API_REQS)
    if not args.skip_prewarm and any(s in SCENES for s in selected):
        prewarm_backend(tracker)

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME_EXE, headless=True)
        try:
            if "01" in selected:
                generate_title_card(browser)
            if "08" in selected:
                generate_close_card(browser)
            for sid in selected:
                if sid in SCENES:
                    record_single_scene(browser, sid, SCENES[sid], tracker)
        finally:
            browser.close()

    print(
        f"\n[done] Total live API requests: {tracker.count}/{tracker.cap} (preflight OPTIONS: {tracker.preflight_count})",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
