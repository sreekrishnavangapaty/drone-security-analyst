"""Capture genuine populated screenshots of the live Streamlit app via Chrome DevTools Protocol."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

import requests
import websockets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCREENSHOTS_DIR = PROJECT_ROOT / "submission" / "screenshots"
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def wait_for_http(url: str, timeout_sec: float = 45.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


async def capture_pages_cdp(cdp_port: int, st_port: int, pages: list[tuple[str, str, str]]) -> None:
    targets = requests.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=5).json()
    page_target = next(t for t in targets if t.get("type") == "page")
    ws_url = page_target["webSocketDebuggerUrl"]

    async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
        msg_id = 0

        async def send_cdp(method: str, params: dict | None = None) -> dict:
            nonlocal msg_id
            msg_id += 1
            cid = msg_id
            await ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
            while True:
                raw = await ws.recv()
                data = json.loads(raw)
                if data.get("id") == cid:
                    return data

        await send_cdp("Page.enable")
        await send_cdp("Runtime.enable")
        await send_cdp(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1440, "height": 960, "deviceScaleFactor": 1, "mobile": False},
        )

        for filename, page_name, expected_marker in pages:
            encoded = urllib.parse.quote(page_name)
            url = f"http://127.0.0.1:{st_port}/?page={encoded}"
            await send_cdp("Page.navigate", {"url": url})

            # Wait until Streamlit renders the page content and is no longer running
            deadline = time.time() + 25.0
            while time.time() < deadline:
                res = await send_cdp(
                    "Runtime.evaluate",
                    {
                        "expression": (
                            "(() => {"
                            " const txt = document.body ? document.body.innerText : '';"
                            " const running = !!document.querySelector('[data-testid=\"stStatusWidget\"] button[kind=\"headerNoPadding\"]') || txt.includes('Running...');"
                            " return {len: txt.length, hasMarker: txt.includes(" + json.dumps(expected_marker) + "), running: running};"
                            "})()"
                        ),
                        "returnByValue": True,
                    },
                )
                val = res.get("result", {}).get("result", {}).get("value", {})
                if val.get("hasMarker") and not val.get("running") and val.get("len", 0) > 180:
                    break
                await asyncio.sleep(0.5)

            # Allow Plotly SVGs and images to settle
            await asyncio.sleep(4.0 if page_name in ("Overview Dashboard", "Drone Telemetry") else 2.0)
            shot = await send_cdp("Page.captureScreenshot", {"format": "png"})
            img_b64 = shot["result"]["data"]
            out_file = SCREENSHOTS_DIR / filename
            out_file.write_bytes(base64.b64decode(img_b64))
            print(f"Captured screenshot: {out_file}")


def main() -> None:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    browser = CHROME_PATH if CHROME_PATH.exists() else EDGE_PATH
    if not browser.exists():
        raise RuntimeError("Neither Chrome nor Edge executable was found.")

    py_exe = sys.executable
    st_port = 8509
    cdp_port = 9229

    with tempfile.TemporaryDirectory() as tmp_home, tempfile.TemporaryDirectory() as chrome_profile:
        st_dir = Path(tmp_home) / ".streamlit"
        st_dir.mkdir(parents=True, exist_ok=True)
        (st_dir / "credentials.toml").write_text('[general]\nemail = ""\n', encoding="utf-8")

        env = os.environ.copy()
        env["HOME"] = tmp_home
        env["USERPROFILE"] = tmp_home
        env["PYTHONUNBUFFERED"] = "1"

        st_proc = subprocess.Popen(
            [
                py_exe,
                "-m",
                "streamlit",
                "run",
                str(PROJECT_ROOT / "app.py"),
                "--server.port",
                str(st_port),
                "--server.address",
                "127.0.0.1",
                "--server.headless",
                "true",
                "--browser.gatherUsageStats",
                "false",
            ],
            cwd=str(PROJECT_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        chrome_proc = subprocess.Popen(
            [
                str(browser),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--remote-debugging-port={cdp_port}",
                f"--user-data-dir={chrome_profile}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            if not wait_for_http(f"http://127.0.0.1:{st_port}/_stcore/health", timeout_sec=45.0):
                st_proc.terminate()
                out, _ = st_proc.communicate(timeout=5)
                raise RuntimeError(f"Streamlit failed to start:\n{out.decode('utf-8', errors='replace')}")
            if not wait_for_http(f"http://127.0.0.1:{cdp_port}/json/version", timeout_sec=20.0):
                raise RuntimeError("Headless browser CDP port did not open.")

            pages = [
                ("01_overview_dashboard.png", "Overview Dashboard", "Executive Summary:"),
                ("02_drone_telemetry.png", "Drone Telemetry", "Telemetry Log Table"),
                ("03_frame_explorer.png", "Frame Explorer", "FRM-0001"),
                ("04_event_history.png", "Event History", "Object Observation History"),
                ("05_security_alerts.png", "Security Alerts", "RESTRICTED_ZONE_INTRUSION"),
                ("06_ai_security_analyst.png", "AI Security Analyst", "Quick Sample Questions"),
                ("07_video_summary.png", "Video Summary", "One-Sentence Summary:"),
            ]
            asyncio.run(capture_pages_cdp(cdp_port, st_port, pages))
        finally:
            chrome_proc.terminate()
            st_proc.terminate()
            for p in (chrome_proc, st_proc):
                try:
                    p.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    p.kill()


if __name__ == "__main__":
    main()
