"""
Hill Climb Racing - Hand Gesture Controller (threaded edition)
==============================================================
Thread 1 (detection) — webcam + MediaPipe, updates shared gesture state
Thread 2 (input)     — reads gesture state every 50 ms, controls mouse

  Open Palm  (>=3 fingers spread) → hold mouseDown on GAS   button
  Fist       (<=1 finger  curled) → hold mouseDown on BRAKE button
  No hand (10+ frames)            → mouseUp

Python 3.11 + mediapipe 0.10.x Tasks API.
"""

import sys
import os
import math
import time
import ctypes
import threading
import urllib.request

# ── Fix Unicode on Windows CP1252 terminals ──
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
import pyautogui

pyautogui.PAUSE    = 0
pyautogui.FAILSAFE = False

# ── Windows: always-on-top without stealing focus ──
HWND_TOPMOST   = -1
SWP_NOSIZE     = 0x0001
SWP_NOMOVE     = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
WINDOW_TITLE   = "Hill Climb Racing - Gesture Controller"

# ── Gesture tuning ──
CONFIRM_FRAMES   = 3    # consecutive frames to confirm a new gesture
NO_HAND_FRAMES   = 10   # absent frames before releasing mouse
CLOSED_THRESHOLD = 1.0  # tip-to-wrist / palm-height ratio → finger closed
FINGERTIPS       = (8, 12, 16, 20)

# ── Shared state (written by detection thread, read by input thread) ──
_gesture_lock    = threading.Lock()
_current_gesture = "NONE"   # "GAS" | "BRAKE" | "NONE"
_running         = True      # set to False to stop both threads


def get_gesture() -> str:
    with _gesture_lock:
        return _current_gesture


def set_gesture(g: str):
    with _gesture_lock:
        global _current_gesture
        _current_gesture = g


# ══════════════════════════════════════════════════
# SETUP — calibrate button positions (main thread)
# ══════════════════════════════════════════════════
print()
print("=" * 55)
print("  Hill Climb Racing - Gesture Controller Setup")
print("=" * 55)
print()
print("  Open the game in your browser, then calibrate")
print("  the two button positions below.")
print()

input("  Press ENTER when ready... ")
print()

time.sleep(0.4)
print("  [1/2] Hover mouse over the GAS button now.")
input("        Press ENTER to save: ")
gas_x, gas_y = pyautogui.position()
print(f"        GAS saved at ({gas_x}, {gas_y})")
print()

time.sleep(0.4)
print("  [2/2] Hover mouse over the BRAKE button now.")
input("        Press ENTER to save: ")
brake_x, brake_y = pyautogui.position()
print(f"        BRAKE saved at ({brake_x}, {brake_y})")
print()
print("  Calibration done! Starting threads...")
print()


# ══════════════════════════════════════════════════
# MediaPipe model
# ══════════════════════════════════════════════════
MODEL_FILENAME = "hand_landmarker.task"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)

if not os.path.exists(MODEL_FILENAME):
    print("[INFO] Downloading MediaPipe model ...")
    try:
        urllib.request.urlretrieve(MODEL_URL, MODEL_FILENAME)
        print("[INFO] Model downloaded.")
    except Exception as exc:
        print(f"[ERROR] Download failed: {exc}")
        sys.exit(1)
else:
    print(f"[INFO] Model present: {MODEL_FILENAME}")


# ══════════════════════════════════════════════════
# Helper functions
# ══════════════════════════════════════════════════

def classify_hand(landmarks) -> str | None:
    """
    Wrist-distance method, normalised by palm height.
    Returns "GAS", "BRAKE", or None (ambiguous — keep previous).
    """
    wrist   = landmarks[0]
    mid_mcp = landmarks[9]
    palm_h  = math.hypot(mid_mcp.x - wrist.x, mid_mcp.y - wrist.y)
    if palm_h < 1e-6:
        return None

    closed = sum(
        1 for t in FINGERTIPS
        if math.hypot(landmarks[t].x - wrist.x,
                      landmarks[t].y - wrist.y) / palm_h < CLOSED_THRESHOLD
    )
    if closed <= 1:
        return "GAS"
    if closed >= 3:
        return "BRAKE"
    return None   # 2 fingers = transitional


def draw_hand(frame, landmarks, img_w, img_h, connections):
    pts = [(int(lm.x * img_w), int(lm.y * img_h)) for lm in landmarks]
    for s, e in connections:
        cv2.line(frame, pts[s], pts[e], (0, 200, 255), 2, cv2.LINE_AA)
    for idx, (px, py) in enumerate(pts):
        if idx in (4, 8, 12, 16, 20):
            cv2.circle(frame, (px, py), 7, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (px, py), 7, (0, 150, 255),  2,  cv2.LINE_AA)
        else:
            cv2.circle(frame, (px, py), 5, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (px, py), 5, (0, 200, 100),  2,  cv2.LINE_AA)


def set_window_topmost_no_focus(title: str):
    hwnd = ctypes.windll.user32.FindWindowW(None, title)
    if hwnd:
        ctypes.windll.user32.SetWindowPos(
            hwnd, HWND_TOPMOST, 0, 0, 0, 0,
            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )


# ══════════════════════════════════════════════════
# THREAD 2 — Input control (daemon, no windows)
# Reads gesture every 50 ms, drives mouse only
# when gesture changes.
# ══════════════════════════════════════════════════

def input_thread():
    active = "NONE"   # what the mouse is currently doing

    while _running:
        target = get_gesture()

        if target != active:
            if target == "GAS":
                pyautogui.mouseUp()
                time.sleep(0.05)
                pyautogui.moveTo(gas_x, gas_y, duration=0)
                time.sleep(0.05)
                pyautogui.mouseDown()
                print("[INPUT] GAS   → mouseDown on GAS button")
            elif target == "BRAKE":
                pyautogui.mouseUp()
                time.sleep(0.05)
                pyautogui.moveTo(brake_x, brake_y, duration=0)
                time.sleep(0.05)
                pyautogui.mouseDown()
                print("[INPUT] BRAKE → mouseDown on BRAKE button")
            else:
                pyautogui.mouseUp()
                print("[INPUT] NONE  → mouse released")

            active = target

        time.sleep(0.05)   # 50 ms poll — fast enough, not busy-spin

    # Cleanup on exit
    pyautogui.mouseUp()
    print("[INPUT] Thread stopped. Mouse released.")


# ══════════════════════════════════════════════════
# THREAD 1 — Gesture detection (runs on main thread)
# Webcam + MediaPipe; NEVER touches mouse.
# ══════════════════════════════════════════════════

def detection_thread():
    global _running

    # MediaPipe detector
    base_options = mp_python.BaseOptions(model_asset_path=MODEL_FILENAME)
    options = mp_vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    detector = mp_vision.HandLandmarker.create_from_options(options)

    connections = [
        (c.start, c.end)
        for c in mp_vision.HandLandmarksConnections.HAND_CONNECTIONS
    ]

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Cannot open webcam.")
        _running = False
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS,         30)

    cv2.namedWindow(WINDOW_TITLE, cv2.WINDOW_NORMAL)

    print(f"[DETECT] GAS at ({gas_x},{gas_y})  BRAKE at ({brake_x},{brake_y})")
    print("[DETECT] Open Palm = GAS | Fist = BRAKE | Q = quit")
    print()

    # State
    current   = "NONE"   # confirmed gesture driving the shared state
    pending   = "NONE"   # candidate accumulating frames
    pcount    = 0
    no_hand   = 0
    topmost   = False

    try:
        while _running:
            ret, frame = cap.read()
            if not ret:
                continue

            frame = cv2.flip(frame, 1)
            h, w  = frame.shape[:2]

            if not topmost:
                set_window_topmost_no_focus(WINDOW_TITLE)
                topmost = True

            # ── MediaPipe ──
            rgb    = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img    = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = detector.detect(img)

            hand_visible = bool(result.hand_landmarks)

            if hand_visible:
                no_hand = 0
                lm = result.hand_landmarks[0]
                draw_hand(frame, lm, w, h, connections)

                raw = classify_hand(lm)   # "GAS" | "BRAKE" | None

                if raw is not None:
                    if raw == pending:
                        pcount += 1
                    else:
                        pending = raw
                        pcount  = 1

                    # Commit once confirmed and changed
                    if pcount >= CONFIRM_FRAMES and pending != current:
                        current = pending
                        set_gesture(current)

                # None = ambiguous / keep current

            else:
                no_hand += 1
                if no_hand >= NO_HAND_FRAMES and current != "NONE":
                    current = "NONE"
                    pending = "NONE"
                    pcount  = 0
                    set_gesture("NONE")

            # ── HUD ──
            if current == "GAS":
                label, lcol, bgcol = "GAS",     (0, 230, 0),     (0, 60, 0)
            elif current == "BRAKE":
                label, lcol, bgcol = "BRAKE",   (30, 30, 220),   (0, 0, 60)
            else:
                label, lcol, bgcol = "NO HAND", (170, 170, 170), (30, 30, 30)

            overlay = frame.copy()
            cv2.rectangle(overlay, (0, h - 70), (w, h), bgcol, -1)
            cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

            cv2.putText(frame, label, (20, h - 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.7, lcol, 3, cv2.LINE_AA)

            cv2.putText(frame,
                        f"GAS({gas_x},{gas_y})  BRAKE({brake_x},{brake_y})",
                        (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        (160, 160, 160), 1, cv2.LINE_AA)

            # Confirmation bar while switching
            if hand_visible and pending not in (None, current):
                bw = int(200 * min(pcount, CONFIRM_FRAMES) / CONFIRM_FRAMES)
                cv2.rectangle(frame, (10, 35), (210, 47), (50, 50, 50), -1)
                cv2.rectangle(frame, (10, 35), (10 + bw, 47), (0, 200, 255), -1)

            # No-hand release bar
            if not hand_visible and current != "NONE":
                bw = int(200 * no_hand / NO_HAND_FRAMES)
                cv2.rectangle(frame, (10, 35), (210, 47), (50, 50, 50), -1)
                cv2.rectangle(frame, (10, 35), (10 + bw, 47), (0, 80, 200), -1)
                cv2.putText(frame, "releasing...", (10, 62),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (140, 140, 140), 1, cv2.LINE_AA)

            cv2.putText(frame, "Q = quit", (w - 120, h - 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 180, 180), 1, cv2.LINE_AA)

            cv2.imshow(WINDOW_TITLE, frame)

            if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
                print("[DETECT] Q pressed - stopping.")
                break

    finally:
        _running = False
        cap.release()
        cv2.destroyAllWindows()
        detector.close()
        print("[DETECT] Thread stopped.")


# ══════════════════════════════════════════════════
# MAIN — start input thread, run detection
# ══════════════════════════════════════════════════
if __name__ == "__main__":
    # Start input control as a background daemon thread
    t_input = threading.Thread(target=input_thread, daemon=True, name="InputThread")
    t_input.start()

    # Run detection on the main thread (OpenCV needs main thread on Windows)
    detection_thread()

    # Wait for input thread to finish cleanup (mouseUp)
    _running = False
    t_input.join(timeout=1.5)
    print("[MAIN] Controller stopped.")
