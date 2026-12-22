#!/usr/bin/env python3
"""
Laptop Agent MVP — AI assistant that can see and control your Windows laptop.

Loop: screenshot -> vision model decides one action -> pyautogui executes -> repeat.

Safety:
- Every action is printed before it runs.
- Risky actions (model flags "risky": true) need your typed confirmation.
- Move the mouse to the top-left corner of the screen to abort instantly
  (pyautogui FAILSAFE).
- Hard cap on steps per task.

Config via environment variables (or a .env file next to this script):
  API_KEY    your vision model API key (required, never share it)
  BASE_URL   OpenAI-compatible base URL (default https://api.openai.com/v1)
  MODEL      vision-capable model name (default gpt-4o-mini)
  MAX_STEPS  max actions per task (default 30)
"""

import base64
import io
import json
import os
import sys
import time

import requests


def load_env():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())


load_env()
API_KEY = os.environ.get("API_KEY", "")
BASE_URL = os.environ.get("BASE_URL", "https://api.openai.com/v1").rstrip("/")
MODEL = os.environ.get("MODEL", "gpt-4o-mini")
MAX_STEPS = int(os.environ.get("MAX_STEPS", "30"))

SYSTEM_PROMPT = """You control a Windows laptop by looking at screenshots.
Reply with ONE JSON object only, no markdown, no extra text.

Actions:
{"action": "click", "x": 0-1000, "y": 0-1000, "reason": "...", "risky": false}
{"action": "double_click", "x": 0-1000, "y": 0-1000, "reason": "...", "risky": false}
{"action": "right_click", "x": 0-1000, "y": 0-1000, "reason": "...", "risky": false}
{"action": "type", "text": "text to type", "reason": "...", "risky": false}
{"action": "press", "key": "enter|tab|esc|backspace|space|...", "reason": "...", "risky": false}
{"action": "hotkey", "keys": ["ctrl", "l"], "reason": "...", "risky": false}
{"action": "scroll", "amount": -5, "reason": "...", "risky": false}
{"action": "wait", "seconds": 2, "reason": "...", "risky": false}
{"action": "screenshot", "reason": "save proof screenshot to a file", "risky": false}
{"action": "done", "summary": "what was accomplished"}
{"action": "ask", "question": "what you need from the user"}

Coordinates are normalized: x 0 = left edge, 1000 = right edge; y 0 = top, 1000 = bottom.
Aim for the CENTER of the target element.

Set "risky": true for anything irreversible or sensitive: paying, buying,
deleting files, sending messages/emails, submitting forms with personal data,
installing software, changing settings, logging in/out. The user must confirm
those before they run.

Work step by step. After each action you get a fresh screenshot.
If the task is complete, reply with "done". If you are stuck or the screen
does not match what you expect, reply with "ask" instead of guessing."""


def screenshot_b64(pyautogui):
    img = pyautogui.screenshot()
    # Downscale to keep API cost/latency low; coordinates are normalized anyway.
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


def ask_model(task, history, img_b64):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for step in history[-6:]:
        messages.append({"role": "assistant", "content": json.dumps(step)})
    messages.append(
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"Task: {task}\nWhat is the next single action?"},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"},
                },
            ],
        }
    )
    last_error = None
    for attempt in range(4):
        try:
            resp = requests.post(
                f"{BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
                json={"model": MODEL, "messages": messages, "temperature": 0},
                timeout=120,
            )
            if resp.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"{resp.status_code} server sibuk", response=resp)
            resp.raise_for_status()
            break
        except Exception as exc:
            last_error = exc
            if attempt < 3:
                wait = 5 * (attempt + 1)
                print(f"  Server sibuk, coba lagi dalam {wait} detik...")
                time.sleep(wait)
    else:
        raise last_error
    text = resp.json()["choices"][0]["message"]["content"].strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def to_pixels(pyautogui, x, y):
    width, height = pyautogui.size()
    return int(x / 1000 * width), int(y / 1000 * height)


def execute(pyautogui, act):
    kind = act.get("action")
    if kind in ("click", "double_click", "right_click"):
        px, py = to_pixels(pyautogui, act["x"], act["y"])
        pyautogui.moveTo(px, py, duration=0.3)
        if kind == "click":
            pyautogui.click()
        elif kind == "double_click":
            pyautogui.doubleClick()
        else:
            pyautogui.rightClick()
    elif kind == "type":
        pyautogui.typewrite(act["text"], interval=0.02)
    elif kind == "press":
        pyautogui.press(act["key"])
    elif kind == "hotkey":
        pyautogui.hotkey(*act["keys"])
    elif kind == "scroll":
        pyautogui.scroll(int(act.get("amount", -5)) * 120)
    elif kind == "wait":
        time.sleep(min(float(act.get("seconds", 2)), 15))
    elif kind == "screenshot":
        name = time.strftime("proof-%Y%m%d-%H%M%S.png")
        pyautogui.screenshot(name)
        print(f"  Screenshot bukti disimpan: {name}")
    else:
        raise ValueError(f"Unknown action: {kind}")


def main():
    if not API_KEY:
        print("API_KEY belum diisi. Buat file .env di folder ini, isi:")
        print("API_KEY=key-kamu")
        print("MODEL=model-vision-kamu")
        sys.exit(1)

    import pyautogui

    pyautogui.FAILSAFE = True  # mouse to top-left corner = instant abort
    pyautogui.PAUSE = 0.4

    task = " ".join(sys.argv[1:]).strip()
    if not task:
        task = input("Perintah buat agen: ").strip()
    if not task:
        print("Tidak ada perintah.")
        return

    print(f"Tugas: {task}")
    print("Geser mouse ke pojok kiri atas layar buat berhenti seketika.\n")
    history = []

    for step in range(1, MAX_STEPS + 1):
        img = screenshot_b64(pyautogui)
        try:
            act = ask_model(task, history, img)
        except Exception as exc:  # API/network/parse errors: stop, don't guess
            print(f"Error dari model: {exc}")
            return

        kind = act.get("action")
        if kind == "done":
            print(f"\nSelesai: {act.get('summary', '')}")
            return
        if kind == "ask":
            print(f"\nAgen butuh arahan: {act.get('question', '')}")
            return

        print(f"[{step}] {kind} — {act.get('reason', '')}")
        if act.get("risky"):
            answer = input("  Langkah berisiko. Jalanin? (y/n): ").strip().lower()
            if answer != "y":
                print("Dibatalkan user.")
                return

        try:
            execute(pyautogui, act)
        except pyautogui.FailSafeException:
            print("\nDihentikan pakai failsafe (mouse pojok kiri atas).")
            return
        history.append(act)
        time.sleep(0.8)

    print(f"\nBerhenti: batas {MAX_STEPS} langkah tercapai.")


if __name__ == "__main__":
    main()
