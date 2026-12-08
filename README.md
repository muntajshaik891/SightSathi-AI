# SightSathi AI

**Tagline:** *Detect Early. Track Changes. Encourage Better Eye Care.*

SightSathi AI is an educational vision awareness and habit-monitoring web application built with Python, Flask, SQLite, Chart.js, and MediaPipe Face Mesh.

> **Disclaimer:** SightSathi AI is an educational awareness prototype and is **NOT** a medical diagnostic tool. It cannot diagnose eye diseases, measure eyesight power (refraction), or replace a comprehensive eye examination by a qualified optometrist or ophthalmologist.

---

## Features

1. **Home & Educational Hub** — Animated hero, WHO vision statistics (at least 2.2 billion people globally live with vision impairment), 5-step workflow, 12 capability cards, eye-care habits, and interactive FAQ.
2. **Account Authentication & Login Logs** — Registration (name, age 5–110, email, password min 6 chars) with `werkzeug` password hashing, `login_required` protection, and exact timestamp (`YYYY-MM-DD HH:MM:SS`) tracking for registration and every login.
3. **15-Question Awareness Screening** — Covers 6 categories (*Distance Vision, Near Vision, Eye Strain, Eye Comfort, Night & Clarity, Lifestyle & Care*) with a sticky `"x / 15 answered"` progress bar.
4. **8-Round E-Direction Activity** — Progressively shrinking letter `E` rotating randomly across 4 orientations (`right`, `down`, `left`, `up`) with arrow buttons and keyboard arrow support.
5. **Transparent Rule-Based Analysis Engine** — Computes `combined = 0.6 * questionnaire% + 0.4 * activity_issue%`, flags items scoring `>= 2` (Moderate/High) and activity accuracy `< 60%`, triggers category advice at `>= 40%`, compares trends against the previous check (5-point threshold), and generates printable reports.
6. **Dashboard & History** — Stat cards, line/pie/bar Chart.js visualizations, recent screenings, recent logins, Eye Tip of the Day, and empty-state onboarding.
7. **Live Eye Scan (PC Webcam)** — 30-second in-browser MediaPipe Face Mesh scan calculating blink count, blink rate/min, average EAR openness with adaptive thresholding, left/right asymmetry, long closures (`>= 0.6s`), face width distance proxy, and brightness. Rejects scans below 60% face-detected frames. **Video never leaves your browser.**
8. **Eye Photo Check (Mobile Camera & Gallery)** — Client-side resize (max 800px) and `staticImageMode` MediaPipe Face Mesh analysis measuring openness, symmetry, and sclera redness index relative to cheek skin tone. Server validates JPEG magic bytes, enforces a 6 MB limit, stores outside `static/` in `uploads/`, and serves images only to the authenticated owner.
9. **Eye Tips & 20-20-20 Timer** — Working 20-minute focus / 20-second break countdown timer plus urgent red-flag warning signs.
10. **Dark Mode & Responsive UI** — `localStorage`-persisted light/dark themes, mobile hamburger menu, and print-friendly report styles.

---

## Setup & Installation

```bash
cd SightSathi
pip install -r requirements.txt
```

### Run the Application

```bash
python app.py
```

By default, the server starts with `app.run(host="0.0.0.0", port=5000, debug=False)`.
- Open on your PC: `http://localhost:5000`
- `sightsathi.db` and `uploads/` are created automatically on startup.
- Optionally set the `SECRET_KEY` environment variable before running in production.

---

## Opening from a Phone on the Same WiFi

1. Ensure your PC and phone are connected to the **same WiFi network**.
2. Find your PC's local IPv4 address:
   - **Windows:** run `ipconfig` in Command Prompt / PowerShell and look for **IPv4 Address** (for example `192.168.1.42`).
   - **macOS / Linux:** run `ip a` or `ifconfig`.
3. On your phone's browser, open:
   ```
   http://<YOUR-PC-IPV4>:5000
   ```
   *(If Windows Firewall prompts when starting Python, allow access on Private networks.)*

---

## Known Browser & Technical Limitations

- **Live Eye Scan on Phones over HTTP:** Browsers block live webcam access (`navigator.mediaDevices.getUserMedia`) on non-HTTPS origins other than `localhost`. When accessing SightSathi over `http://<LAN-IP>:5000` on your phone, use **Eye Photo** (`Take Photo`) — standard file camera inputs work over plain HTTP. Use **Live Eye Scan** on your PC at `http://localhost:5000`.
- **Internet Connection for CDN Assets:** Chart.js (`4.4.1`), `@mediapipe/face_mesh` (`0.4.1633559619`), and Google Fonts (`Poppins`) load from CDN. An internet connection is required for charts and MediaPipe face tracking.
- **Not a Medical Device:** Lighting, camera angle, and screen distance affect readings. SightSathi AI is strictly for educational awareness and personal habit tracking.
