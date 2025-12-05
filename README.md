


<img width="1733" height="898" alt="image" src="https://github.com/user-attachments/assets/c69f1e29-ec10-4299-a765-57fbc8eaf77d" />









# AI Edging Heart Rate Monitor

An intelligent, biofeedback-driven system that uses real-time heart rate data to control **The Handy** for automated edging sessions. The system learns your arousal patterns and dynamically adjusts stimulation to keep you in the target zone.

![Status](https://img.shields.io/badge/Status-Active-success)
![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## 🚀 Features

*   **🧠 AI-Powered Control:**
    *   **Learning Mode:** Automatically detects your arousal threshold based on your heart rate.
    *   **Edging Mode:** Uses a PID-like controller to adjust speed and stroke length to maintain your heart rate just below the limit ("The Edge").
    *   **Orgasm Sequence:** dedicated sequence for climax with programmed intensity.
    *   **Cooldown:** Automatic speed reduction after orgasm to facilitate recovery.

*   **📊 Real-Time Biofeedback:**
    *   Dynamic visual gauge showing your proximity to the edge.
    *   Clear Zone Indicators: ✅ Safe, 🎯 Target, ⚠️ Warning, 🔥 Danger.
    *   Live Charting of heart rate history.

*   **🤖 The Handy Integration:**
    *   Direct control via The Handy API v2 (Connection Key required).
    *   Dynamic pattern generation (varied stroke speeds/lengths) to simulate natural movement.
    *   Configurable Max Speed and Stroke Length limits.

*   **🛡️ Safety & Privacy:**
    *   **Emergency Stop:** Instantly stops the device (`SPACE` bar or UI button).
    *   **Local Processing:** Heart rate data is processed locally. Only commands are sent to The Handy API.
    *   **Data Recording:** Save session data to CSV for analysis (stored locally).

---

## 🛠️ Requirements

### Hardware
*   **Heart Rate Monitor:** Coospo H808S (or compatible BLE monitor) connected via ESP32.
*   **The Handy:** Interactive stroker device.
*   **Computer:** Windows/Linux/Mac with Python installed.

### Software
*   **Python:** Version 3.10 or higher.
*   **Browser:** Modern browser (Chrome, Edge, Firefox) for the interface.

---

## 📦 Installation

1.  **Clone the repository** (or download the files):
    ```bash
    cd e:\Antigravity\heart_rate_monitor
    ```

2.  **Install Python Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
    *Dependencies: `pyserial`, `websockets`, `requests`*

3.  **Configuration (Optional):**
    Edit `config.json` if you need to change the COM port for the ESP32 receiver:
    ```json
    {
      "serial_port": "COM3",
      "baud_rate": 115200,
      "websocket_port": 8765
    }
    ```

---

## 🎮 Usage Guide

### 1. Start the Server
Run the Python server to start the backend and AI controller:
```bash
python heart_rate_server.py
```
*You should see a message indicating the server is running on `ws://localhost:8765`.*

### 2. Open the Interface
Open `index.html` in your web browser. You will see the dashboard with two main columns: **Data (Left)** and **Controls (Right)**.

### 3. Connect Devices
*   **Sensor:** The app should automatically receive data from the ESP32 (Green "Contact OK" status).
*   **The Handy:** Enter your **Connection Key** in the right column and click **Connect**.

### 4. Start Session
1.  **Select Mode:**
    *   **🎓 Learning Mode:** Use this if you don't know your threshold. The AI will observe as you manually increase arousal. Report orgasm to set the limit.
    *   **🎯 Edging Mode:** Use this if you know your limit. Enter a **Threshold (bpm)** (e.g., 120) and click **Set**.
2.  **Start AI:** Click **▶️ Start AI Edging**. The device will start moving.
3.  **Relax (or not):** The AI will speed up when your heart rate is low and slow down/stop when you approach the threshold.

### 5. Finishing
*   **Trigger Orgasm:** When you are ready, click the big **💥 ORGASM** button. The device will go to max intensity.
*   **Report:** After climax, click **✅ Report Orgasm**. The system will record the peak heart rate (for future learning) and enter **Cooldown** mode.

---

## 🏗️ System Architecture

```mermaid
graph LR
    H808S[Heart Rate Sensor] -->|BLE| ESP32
    ESP32 -->|Serial/USB| Server[Python Server]
    Server <-->|WebSocket| UI[Web Interface]
    Server <-->|Internal| AI[AI Controller]
    AI -->|HTTP API| Handy[The Handy Cloud]
    Handy -->|Wi-Fi| Device[The Handy Device]
```

## ⚠️ Disclaimer
Usage of this software with automated hardware is at your own risk. Always keep the **Emergency Stop** button accessible. The developers are not responsible for any physical injury or device damage.
