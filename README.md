# 🏁 Hill Climb Racing - Hand Gesture Controller 🎮

[![Python Version](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-0.10.x-00C7B7?style=for-the-badge&logo=google&logoColor=white)](https://google.github.io/mediapipe/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8+-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)
[![PyAutoGUI](https://img.shields.io/badge/PyAutoGUI-0.9.54-blue?style=for-the-badge)](https://pyautogui.readthedocs.io/)

An interactive, real-time computer vision project that lets you control the classic game **Hill Climb Racing** (or any dual-button browser game) using hand gestures. Powered by **Google MediaPipe Hands Tasks API** and **OpenCV**, this project features a high-performance **multi-threaded architecture** for zero-latency gameplay control.

---

## 🚀 Key Features

- **⚡ Multi-Threaded Architecture**: 
  - **Detection Thread (Main)**: Handles high-speed camera frame capture, MediaPipe inference, gesture classification, and visual rendering.
  - **Input Thread (Daemon)**: Asynchronously polls gesture states every 50ms, executing mouse down/up inputs via `PyAutoGUI` only on state changes to eliminate CPU bottlenecks.
- **🎯 Dynamic Screen Calibration**: Run-time calibration utility that lets you dynamically pin the coordinates for the **GAS** and **BRAKE** buttons so it works on any monitor resolution, browser scale, or window configuration.
- **🖥️ Always-On-Top Non-Blocking Window**: Utilizes Windows Win32 API to keep the camera preview overlay on top of the game window without stealing keyboard/mouse focus.
- **📊 Noise-Filtered Control**: Integrates frame-confirmation buffers (`CONFIRM_FRAMES = 3`) to prevent accidental button releases, and a soft-release bar (`NO_HAND_FRAMES = 10`) for smooth transition from gas/brake to neutral.
- **📈 Heads-Up Display (HUD)**: Features a beautiful semi-transparent overlay displaying current controller states (`GAS` / `BRAKE` / `NO HAND`), active calibration coordinates, and transition bars.

---

## 🛠️ Technology Stack

- **Language**: Python 3.11
- **Computer Vision**: OpenCV (v4.8.0+)
- **Hand Tracking**: Google MediaPipe Tasks API (v0.10.0+)
- **OS Simulation**: PyAutoGUI (v0.9.54+)
- **Thread Sync**: Python Standard `threading` library (with `Lock` safety)
- **Win32 API Binding**: `ctypes` (for top-most focus-free window layering)

---

## 🔄 System Architecture

Here is how the asynchronous components communicate under the hood:

```mermaid
graph TD
    subgraph Detection Thread [Detection Thread - Main Window]
        A[Webcam Frame Capture] --> B[MediaPipe Landmark Inference]
        B --> C{Classify Gesture}
        C -- ">= 3 Fingers Extended" --> D[GAS Gesture]
        C -- "<= 1 Finger Extended" --> E[BRAKE Gesture]
        C -- "No Hand Detected" --> F[NONE Gesture]
        D --> G[Set Shared State]
        E --> G
        F --> G
        G --> H[Update HUD Overlay & Draw Skeleton]
    end

    subgraph Input Thread [Input Thread - Daemon Process]
        G -. Shared State Lock .-> I[Poll State Every 50ms]
        I --> J{State Changed?}
        J -- "Yes" --> K[Change Action]
        K --> L[GAS: mouseDown on gas_x, gas_y]
        K --> M[BRAKE: mouseDown on brake_x, brake_y]
        K --> N[NONE: mouseUp]
        J -- "No" --> I
    end
```

---

## 🎮 Gestures Map

| Gesture | Action | In-Game Output | Visual State Color |
| :---: | :---: | :---: | :---: |
| 🖐️ **Open Palm** | Hold GAS Button | Accelerate / Lean Back | **GREEN** |
| ✊ **Fist** | Hold BRAKE Button | Reverse / Brake / Lean Forward | **RED** |
| 🫱 **2 Fingers (Neutral)** | No Action / Ambiguous | Coast / Maintain State | **GRAY (HUD Keep-Alive)** |
| 🚫 **No Hand** | Release All Inputs | Neutral | **GRAY (HUD No Hand)** |

---

## ⚙️ Installation & Setup

1. **Clone the Repository**
   ```bash
   git clone https://github.com/bipinmaurya5567-bit/hill-climb-gesture.git
   cd hill-climb-gesture
   ```

2. **Set Up a Virtual Environment (Recommended)**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

   > [!NOTE]
   > On the first startup, the application will automatically download Google's official `hand_landmarker.task` model file (approx. 7.5 MB) if it is not present in your directory.

---

## 🏁 How to Run

1. Open your browser and navigate to your favorite online version of **Hill Climb Racing**.
2. Run the controller script:
   ```bash
   python main.py
   ```
3. Follow the CLI Setup calibration steps:
   - Move your browser window so it is visible.
   - Hover your mouse cursor over the **GAS** button in the browser game and press **ENTER** in the console.
   - Hover your mouse cursor over the **BRAKE** button in the browser game and press **ENTER** in the console.
4. The webcam screen window will open up. Position yourself, show your hands to the camera, and start driving!
5. Press **Q** in the webcam window to safely quit the program.

---

## 📂 Project Structure

```
.
├── main.py                # Main application containing Detection and Input threads
├── requirements.txt       # Project dependencies
├── hand_landmarker.task  # Downloaded MediaPipe AI Landmark model
└── README.md              # Project documentation
```

---

## 👨‍💻 About the Developer

<p align="left">
  <strong>Author:</strong> Bipin Maurya<br/>
  <strong>GitHub:</strong> <a href="https://github.com/bipinmaurya5567-bit">@bipinmaurya5567-bit</a><br/>
  <strong>College:</strong> St. John College of Engineering and Management (SJCEM), Palghar, Mumbai<br/>
  <strong>Branch:</strong> B.Tech in Artificial Intelligence & Machine Learning (2025-2029)
</p>

---
<p align="center">Made with ❤️ and Python</p>
