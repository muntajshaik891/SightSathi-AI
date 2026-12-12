"""
SightSathi AI - Main Flask Application
-------------------------------------
An educational vision awareness and monitoring platform.
Disclaimer: SightSathi AI is NOT a medical diagnostic tool. It cannot diagnose
eye diseases, measure eyesight power, or replace a professional eye examination.
"""

from datetime import datetime
from functools import wraps
import json
import os
import secrets
import sqlite3

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# App Configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "sightsathi.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
MAX_PHOTO_BYTES = 6 * 1024 * 1024  # 6 MB upload limit

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "sightsathi-dev-secret-key-change-in-production"
)
app.config["MAX_CONTENT_LENGTH"] = 7 * 1024 * 1024  # Slightly above 6 MB to return clean JSON error


# ---------------------------------------------------------------------------
# Questionnaire & Analysis Configuration (Transparent Rules)
# ---------------------------------------------------------------------------

STANDARD_OPTIONS = [
    (0, "Never"),
    (1, "Sometimes"),
    (2, "Often"),
    (3, "Always"),
]

LAST_EXAM_OPTIONS = [
    (0, "Within 1 year"),
    (1, "1-2 years"),
    (2, "More than 2 years"),
    (3, "Never"),
]

QUESTIONS = [
    {
        "id": 1,
        "category": "Distance Vision",
        "text": "Do distant signs, boards, or faces look blurry or hard to read?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 2,
        "category": "Distance Vision",
        "text": "Do you squint or lean forward to see faraway objects clearly?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 3,
        "category": "Distance Vision",
        "text": "Do you have trouble recognizing someone across a street or large room?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 4,
        "category": "Near Vision",
        "text": "Does small print in books, labels, or messages appear unclear up close?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 5,
        "category": "Near Vision",
        "text": "Do you need to hold your phone or book farther away to focus comfortably?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 6,
        "category": "Eye Strain",
        "text": "Do your eyes feel tired, heavy, or fatigued after screen use or reading?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 7,
        "category": "Eye Strain",
        "text": "Do you experience headaches around your forehead or temples after visual tasks?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 8,
        "category": "Eye Strain",
        "text": "Does your focus briefly blur when shifting gaze from a screen to the distance?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 9,
        "category": "Eye Comfort",
        "text": "Do your eyes feel dry, gritty, burning, or unusually watery?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 10,
        "category": "Eye Comfort",
        "text": "Are your eyes noticeably sensitive to bright indoor lights or sunlight?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 11,
        "category": "Night & Clarity",
        "text": "Do you notice glare, halos, or starbursts around headlights or streetlights at night?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 12,
        "category": "Night & Clarity",
        "text": "Is it harder to see details clearly in dim rooms or at dusk?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 13,
        "category": "Night & Clarity",
        "text": "Do you occasionally see double images or overlapping edges around text?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 14,
        "category": "Lifestyle & Care",
        "text": "Do you spend more than 4 hours daily on screens without regular 20-20-20 breaks?",
        "options": STANDARD_OPTIONS,
    },
    {
        "id": 15,
        "category": "Lifestyle & Care",
        "text": "When was your last professional eye exam?",
        "options": LAST_EXAM_OPTIONS,
    },
]

CATEGORY_ORDER = [
    "Distance Vision",
    "Near Vision",
    "Eye Strain",
    "Eye Comfort",
    "Night & Clarity",
    "Lifestyle & Care",
]

CATEGORY_ADVICE = {
    "Distance Vision": (
        "Distance Vision cues were elevated (>=40%). Consider scheduling a standard "
        "distance visual acuity check with an optometrist and avoid driving if signs feel unclear."
    ),
    "Near Vision": (
        "Near Vision cues were elevated (>=40%). Ensure bright, even reading light, "
        "increase device font sizes, and discuss near-focus comfort at your next eye checkup."
    ),
    "Eye Strain": (
        "Eye Strain cues were elevated (>=40%). Practice the 20-20-20 rule (every 20 minutes, "
        "look 20 feet away for 20 seconds) and keep screens at arm's length slightly below eye level."
    ),
    "Eye Comfort": (
        "Eye Comfort cues were elevated (>=40%). Remember to blink consciously during screen work, "
        "stay hydrated, reduce direct AC airflow toward your face, and wear UV sunglasses outdoors."
    ),
    "Night & Clarity": (
        "Night & Clarity cues were elevated (>=40%). Keep windshields and glasses clean, avoid "
        "staring directly into oncoming headlights, and mention night glare during a routine eye exam."
    ),
    "Lifestyle & Care": (
        "Lifestyle & Care cues were elevated (>=40%). Build structured screen breaks into your day "
        "and plan a routine preventive eye checkup every 1-2 years even if vision feels normal."
    ),
}

EYE_TIPS_OF_THE_DAY = [
    "Follow the 20-20-20 rule: every 20 minutes, look at something 20 feet away for 20 seconds.",
    "Keep your monitor about an arm's length (50-70 cm) away and slightly below eye level.",
    "Consciously blink more often while reading or using screens to keep your tear film fresh.",
    "Use warm, glare-free ambient lighting so your screen isn't the brightest object in the room.",
    "Wear UV-400 sunglasses outdoors on bright days to protect your eyes from ultraviolet exposure.",
    "Stay well hydrated and include leafy greens, carrots, and omega-3 rich foods in your diet.",
    "Never rub tired or itchy eyes with unwashed hands; rest them closed or use a clean cool cloth.",
]


# ---------------------------------------------------------------------------
# Database Helpers
# ---------------------------------------------------------------------------

def get_db():
    """Return a per-request SQLite connection with Row factory enabled."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    """Close the SQLite connection at the end of each request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create the uploads folder and all required SQLite tables if missing."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS login_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                login_time TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            );

            CREATE TABLE IF NOT EXISTS screenings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                answers_json TEXT NOT NULL,
                category_json TEXT NOT NULL,
                q_score INTEGER NOT NULL,
                q_pct REAL NOT NULL,
                act_correct INTEGER NOT NULL,
                act_total INTEGER NOT NULL,
                combined REAL NOT NULL,
                level TEXT NOT NULL,
                problems_json TEXT NOT NULL,
                recommendations_json TEXT NOT NULL,
                summary TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            );

            CREATE TABLE IF NOT EXISTS eye_scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                duration REAL NOT NULL,
                blinks INTEGER NOT NULL,
                blink_rate REAL NOT NULL,
                ear_avg REAL NOT NULL,
                asym REAL NOT NULL,
                long_closures INTEGER NOT NULL,
                quality REAL NOT NULL,
                face_width REAL NOT NULL,
                brightness REAL NOT NULL,
                risk REAL NOT NULL,
                level TEXT NOT NULL,
                findings_json TEXT NOT NULL,
                tips_json TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            );

            CREATE TABLE IF NOT EXISTS eye_photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                filename TEXT NOT NULL,
                ear_left REAL NOT NULL,
                ear_right REAL NOT NULL,
                asym REAL NOT NULL,
                redness REAL NOT NULL,
                brightness REAL NOT NULL,
                face_width REAL NOT NULL,
                risk REAL NOT NULL,
                level TEXT NOT NULL,
                findings_json TEXT NOT NULL,
                tips_json TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def now_str():
    """Return current local date and time formatted as YYYY-MM-DD HH:MM:SS."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# Jinja Filters & Context Processors
# ---------------------------------------------------------------------------

@app.template_filter("nice_dt")
def nice_dt_filter(value):
    """Format 'YYYY-MM-DD HH:MM:SS' as '05 Dec 2026, 03:59 PM'."""
    if not value:
        return "N/A"
    try:
        dt = datetime.strptime(str(value).strip(), "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%d %b %Y, %I:%M %p")
    except ValueError:
        return str(value)


@app.context_processor
def inject_current_user():
    """Make current_user available in every Jinja template."""
    user = None
    user_id = session.get("user_id")
    if user_id is not None:
        db = get_db()
        user = db.execute(
            "SELECT id, name, age, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return {"current_user": user}


# ---------------------------------------------------------------------------
# Auth Helpers
# ---------------------------------------------------------------------------

def login_required(view):
    """Redirect unauthenticated visitors to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ---------------------------------------------------------------------------
# Analysis Engines
# ---------------------------------------------------------------------------

def score_level(value):
    """Classify a 0-100 awareness/risk score into Low, Moderate, or High."""
    if value < 25:
        return "Low"
    if value < 50:
        return "Moderate"
    return "High"


def analyze_screening(answers_dict, act_correct, act_total):
    """
    Transparent rule-based analysis engine for Questionnaire + E-Direction Activity.
    Returns a dict ready to store in the screenings table.
    """
    q_score = sum(answers_dict[str(q["id"])] for q in QUESTIONS)
    q_pct = round((q_score / 45.0) * 100.0, 1)

    act_accuracy = round((act_correct / act_total) * 100.0, 1) if act_total > 0 else 0.0
    act_issue_pct = round((1.0 - (act_correct / act_total)) * 100.0, 1) if act_total > 0 else 100.0

    combined = round(0.6 * q_pct + 0.4 * act_issue_pct, 1)
    level = score_level(combined)

    # Category percentages
    category_scores = {}
    for cat in CATEGORY_ORDER:
        cat_qs = [q for q in QUESTIONS if q["category"] == cat]
        cat_sum = sum(answers_dict[str(q["id"])] for q in cat_qs)
        cat_max = len(cat_qs) * 3
        category_scores[cat] = round((cat_sum / cat_max) * 100.0, 1) if cat_max > 0 else 0.0

    # Problems: any question answer >= 2 (Moderate=2, High=3)
    problems = []
    for q in QUESTIONS:
        val = answers_dict[str(q["id"])]
        if val >= 2:
            option_label = dict(q["options"]).get(val, str(val))
            problems.append(
                {
                    "source": f"Q{q['id']} ({q['category']})",
                    "detail": q["text"],
                    "answer": option_label,
                    "score": val,
                    "severity": "High" if val == 3 else "Moderate",
                }
            )

    # Activity problem if accuracy < 60%
    if act_accuracy < 60.0:
        problems.append(
            {
                "source": "E-Direction Activity",
                "detail": (
                    f"Activity accuracy was {act_accuracy:.0f}% ({act_correct}/{act_total}), "
                    "below the 60% awareness threshold."
                ),
                "answer": f"{act_correct}/{act_total} correct",
                "score": act_accuracy,
                "severity": "High" if act_accuracy < 40.0 else "Moderate",
            }
        )

    # Recommendations: category >= 40% + always repeat after 2-4 weeks
    recommendations = []
    for cat in CATEGORY_ORDER:
        if category_scores[cat] >= 40.0:
            recommendations.append(CATEGORY_ADVICE[cat])

    if act_accuracy < 60.0:
        recommendations.append(
            "Repeat the E-Direction activity in good ambient lighting at a comfortable distance, "
            "or consider a routine vision checkup with an eye care specialist."
        )

    recommendations.append(
        "Repeat this awareness check after 2-4 weeks to monitor changes over time."
    )

    # Human-readable summary
    elevated_cats = [c for c in CATEGORY_ORDER if category_scores[c] >= 40.0]
    if level == "Low":
        summary = (
            f"Your combined awareness score is {combined}% (Low attention level). "
            f"Questionnaire score was {q_score}/45 ({q_pct}%) and E-Direction accuracy was "
            f"{act_correct}/{act_total} ({act_accuracy}%). Keep maintaining healthy eye habits."
        )
    elif level == "Moderate":
        cat_text = ", ".join(elevated_cats) if elevated_cats else "general comfort"
        summary = (
            f"Your combined awareness score is {combined}% (Moderate attention level). "
            f"Notable patterns appeared in {cat_text}. Applying daily visual hygiene habits and "
            "scheduling a routine eye checkup if cues persist is encouraged."
        )
    else:
        cat_text = ", ".join(elevated_cats) if elevated_cats else "multiple visual areas"
        summary = (
            f"Your combined awareness score is {combined}% (High attention level). "
            f"Several responses or activity results ({cat_text}) suggest meaningful visual "
            "discomfort or difficulty. Consider booking a professional eye examination."
        )

    return {
        "q_score": q_score,
        "q_pct": q_pct,
        "act_correct": act_correct,
        "act_total": act_total,
        "combined": combined,
        "level": level,
        "category_scores": category_scores,
        "problems": problems,
        "recommendations": recommendations,
        "summary": summary,
    }


def analyze_eye_scan(metrics):
    """Convert Live Eye Scan webcam metrics into findings, tips, risk score, and level."""
    blinks = int(metrics["blinks"])
    blink_rate = float(metrics["blink_rate"])
    ear_avg = float(metrics["ear_avg"])
    asym = float(metrics["asym"])
    long_closures = int(metrics["long_closures"])
    quality = float(metrics["quality"])
    face_width = float(metrics["face_width"])
    brightness = float(metrics["brightness"])

    findings = []
    tips = []
    risk = 0.0

    # 1. Blink rate (typical resting ~12-22 blinks/min)
    if blink_rate < 8.0 or blink_rate > 30.0:
        br_status = "Alert"
        risk += 25
        br_note = (
            "Very low blink rate can accompany prolonged screen staring and dryness."
            if blink_rate < 8.0
            else "Very frequent blinking can reflect eye irritation or fatigue."
        )
        tips.append("Practice deliberate, complete blinks while working at a screen.")
    elif blink_rate < 12.0 or blink_rate > 22.0:
        br_status = "Watch"
        risk += 12
        br_note = "Slightly outside the typical 12-22 blinks/min resting range."
        tips.append("Take regular 20-20-20 screen breaks to normalize blinking.")
    else:
        br_status = "Normal"
        br_note = "Within typical resting range (12-22 blinks/min)."
    findings.append(
        {
            "metric": "Blink Rate",
            "value": f"{blink_rate:.1f} / min ({blinks} blinks)",
            "status": br_status,
            "note": br_note,
        }
    )

    # 2. Average Eye Openness (EAR)
    if ear_avg < 0.18:
        ear_status = "Alert"
        risk += 25
        ear_note = "Low average Eye Aspect Ratio; may indicate squinting, fatigue, or camera angle."
        tips.append("Ensure your camera is near eye level and rest your eyes if feeling drowsy.")
    elif ear_avg < 0.22:
        ear_status = "Watch"
        risk += 12
        ear_note = "Moderately narrowed eye openness during the scan."
    else:
        ear_status = "Normal"
        ear_note = "Balanced open-eye posture during the scan."
    findings.append(
        {
            "metric": "Average Eye Openness (EAR)",
            "value": f"{ear_avg:.3f}",
            "status": ear_status,
            "note": ear_note,
        }
    )

    # 3. Left / Right Asymmetry
    if asym >= 18.0:
        asym_status = "Alert"
        risk += 20
        asym_note = "Noticeable left-vs-right openness difference; head tilt or lighting can also contribute."
        tips.append("Keep your face centered to the webcam and observe if asymmetry persists.")
    elif asym >= 10.0:
        asym_status = "Watch"
        risk += 10
        asym_note = "Mild left-vs-right openness difference detected."
    else:
        asym_status = "Normal"
        asym_note = "Left and right eye openness appear well balanced."
    findings.append(
        {
            "metric": "Left/Right Asymmetry",
            "value": f"{asym:.1f}%",
            "status": asym_status,
            "note": asym_note,
        }
    )

    # 4. Long Closures (>= 0.6s)
    if long_closures >= 3:
        lc_status = "Alert"
        risk += 20
        lc_note = "Multiple prolonged eye closures (>=0.6s) recorded; strong sign of visual fatigue."
        tips.append("Step away from screens and get adequate rest when prolonged closures appear.")
    elif long_closures >= 1:
        lc_status = "Watch"
        risk += 10
        lc_note = "One or two extended closures (>=0.6s) occurred during the 30s session."
    else:
        lc_status = "Normal"
        lc_note = "No prolonged eye closures (>=0.6s) observed."
    findings.append(
        {
            "metric": "Long Closures (>=0.6s)",
            "value": f"{long_closures}",
            "status": lc_status,
            "note": lc_note,
        }
    )

    # 5. Viewing Distance Proxy (face width %)
    if face_width > 48.0 or face_width < 15.0:
        fw_status = "Watch"
        risk += 8
        fw_note = (
            "You appear quite close to the screen."
            if face_width > 48.0
            else "You appear fairly far from the camera."
        )
        tips.append("Sit roughly an arm's length (50-70 cm) from your screen.")
    else:
        fw_status = "Normal"
        fw_note = "Comfortable framing distance from the camera."
    findings.append(
        {
            "metric": "Distance Proxy (Face Width)",
            "value": f"{face_width:.1f}% of frame",
            "status": fw_status,
            "note": fw_note,
        }
    )

    # 6. Ambient Brightness
    if brightness < 60.0 or brightness > 225.0:
        brt_status = "Watch"
        risk += 7
        brt_note = (
            "Room lighting was dim, which can increase visual strain and affect tracking."
            if brightness < 60.0
            else "Very bright/glare-heavy lighting detected."
        )
        tips.append("Use soft, even ambient lighting without harsh backlighting.")
    else:
        brt_status = "Normal"
        brt_note = f"Adequate ambient brightness ({brightness:.0f}/255) and {quality:.0f}% face tracking."
    findings.append(
        {
            "metric": "Ambient Brightness",
            "value": f"{brightness:.0f} / 255",
            "status": brt_status,
            "note": brt_note,
        }
    )

    tips.append("Repeat a 30-second scan after 2-4 weeks under similar lighting to track trends.")
    risk = round(min(100.0, max(0.0, risk)), 1)
    level = score_level(risk)

    return {
        "risk": risk,
        "level": level,
        "findings": findings,
        "tips": tips,
    }


def analyze_eye_photo(metrics):
    """Convert Eye Photo landmarks & color metrics into findings, tips, risk, and level."""
    ear_left = float(metrics["ear_left"])
    ear_right = float(metrics["ear_right"])
    ear_avg = (ear_left + ear_right) / 2.0
    asym = float(metrics["asym"])
    redness = float(metrics["redness"])
    brightness = float(metrics["brightness"])
    face_width = float(metrics["face_width"])

    findings = []
    tips = []
    risk = 0.0

    # 1. Eye Openness
    if ear_avg < 0.18:
        open_status = "Alert"
        risk += 25
        open_note = "Low eye openness in the photo; could reflect blinking, fatigue, or camera angle."
        tips.append("Retake in bright front light with eyes relaxed and looking straight at the lens.")
    elif ear_avg < 0.22:
        open_status = "Watch"
        risk += 12
        open_note = "Slightly narrowed eye openness captured."
    else:
        open_status = "Normal"
        open_note = "Healthy open-eye posture in the captured frame."
    findings.append(
        {
            "metric": "Eye Openness (L / R EAR)",
            "value": f"{ear_left:.3f} / {ear_right:.3f}",
            "status": open_status,
            "note": open_note,
        }
    )

    # 2. Asymmetry
    if asym >= 18.0:
        asym_status = "Alert"
        risk += 20
        asym_note = "Noticeable left-vs-right openness difference in the photo."
        tips.append("Check that your head wasn't tilted; consult an eye specialist if asymmetry is new or persistent.")
    elif asym >= 10.0:
        asym_status = "Watch"
        risk += 10
        asym_note = "Mild left-vs-right openness difference."
    else:
        asym_status = "Normal"
        asym_note = "Balanced symmetry between left and right eyes."
    findings.append(
        {
            "metric": "Left/Right Symmetry",
            "value": f"{asym:.1f}% difference",
            "status": asym_status,
            "note": asym_note,
        }
    )

    # 3. Sclera Redness Index (relative to cheek skin tone)
    if redness >= 35.0:
        red_status = "Alert"
        risk += 25
        red_note = "Elevated redness index relative to cheek skin tone (warm lighting can influence this)."
        tips.append("Rest your eyes from screens; seek medical care if redness comes with pain or vision changes.")
    elif redness >= 20.0:
        red_status = "Watch"
        risk += 12
        red_note = "Mild redness index relative to cheek skin tone."
        tips.append("Stay hydrated, take screen breaks, and avoid rubbing your eyes.")
    else:
        red_status = "Normal"
        red_note = "Sclera tone appears calm relative to surrounding skin."
    findings.append(
        {
            "metric": "Sclera Redness Index",
            "value": f"{redness:.1f} / 100",
            "status": red_status,
            "note": red_note,
        }
    )

    # 4. Brightness
    if brightness < 60.0 or brightness > 225.0:
        brt_status = "Watch"
        risk += 8
        brt_note = "Dim or overexposed lighting can reduce visual color accuracy."
        tips.append("Use natural indirect daylight facing you when taking an eye photo.")
    else:
        brt_status = "Normal"
        brt_note = "Good exposure for visual awareness review."
    findings.append(
        {
            "metric": "Photo Brightness",
            "value": f"{brightness:.0f} / 255",
            "status": brt_status,
            "note": brt_note,
        }
    )

    # 5. Face Framing
    if face_width < 18.0 or face_width > 65.0:
        fw_status = "Watch"
        risk += 7
        fw_note = "Camera was either too far or very close; centered framing improves consistency."
    else:
        fw_status = "Normal"
        fw_note = "Well-framed front-facing distance."
    findings.append(
        {
            "metric": "Framing (Face Width)",
            "value": f"{face_width:.1f}% of frame",
            "status": fw_status,
            "note": fw_note,
        }
    )

    tips.append("This photo check is an educational awareness aid, not a clinical diagnosis.")
    risk = round(min(100.0, max(0.0, risk)), 1)
    level = score_level(risk)

    return {
        "risk": risk,
        "level": level,
        "findings": findings,
        "tips": tips,
    }


def compute_trend(current_score, previous_score, threshold=5.0):
    """
    Compare current score vs previous score (lower score = fewer issues).
    Threshold is 5 points.
    """
    if previous_score is None:
        return {
            "label": "Baseline",
            "badge": "info",
            "delta": 0.0,
            "detail": "This is your first recorded entry and serves as your baseline.",
        }
    delta = round(current_score - previous_score, 1)
    if delta <= -threshold:
        return {
            "label": "Improving",
            "badge": "low",
            "delta": delta,
            "detail": f"Score decreased by {abs(delta):.1f} points compared to your previous check.",
        }
    if delta >= threshold:
        return {
            "label": "Needs attention",
            "badge": "high",
            "delta": delta,
            "detail": f"Score increased by {delta:.1f} points compared to your previous check.",
        }
    return {
        "label": "Stable",
        "badge": "moderate",
        "delta": delta,
        "detail": f"Score stayed within {threshold:.0f} points ({delta:+.1f}) of your previous check.",
    }


# ---------------------------------------------------------------------------
# Public Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Home landing page."""
    return render_template("index.html")


@app.route("/tips")
def tips():
    """Eye care tips & 20-20-20 timer page."""
    return render_template("tips.html")


@app.route("/about")
def about():
    """About SightSathi AI modules, tech stack, and limitations."""
    return render_template("about.html")


# ---------------------------------------------------------------------------
# Authentication Routes
# ---------------------------------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user account with validation and password hashing."""
    if session.get("user_id") is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        age_raw = request.form.get("age", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Validate inputs
        errors = []
        if not name or len(name) < 2:
            errors.append("Please enter your full name (at least 2 characters).")

        try:
            age = int(age_raw)
            if age < 5 or age > 110:
                errors.append("Age must be between 5 and 110.")
        except ValueError:
            age = 0
            errors.append("Please enter a valid numeric age (5-110).")

        if not email or "@" not in email or "." not in email.split("@")[-1]:
            errors.append("Please enter a valid email address.")

        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")

        db = get_db()
        if not errors:
            existing = db.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing:
                errors.append("An account with that email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("register.html", form_name=name, form_age=age_raw, form_email=email)

        created_at = now_str()
        password_hash = generate_password_hash(password)
        cursor = db.execute(
            """
            INSERT INTO users (name, age, email, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, age, email, password_hash, created_at),
        )
        new_user_id = cursor.lastrowid
        # Log initial session timestamp
        db.execute(
            "INSERT INTO login_logs (user_id, login_time) VALUES (?, ?)",
            (new_user_id, created_at),
        )
        db.commit()

        session["user_id"] = new_user_id
        flash(f"Welcome to SightSathi AI, {name}! Your account has been created.", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user and record login timestamp."""
    if session.get("user_id") is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html", form_email=email)

        db.execute(
            "INSERT INTO login_logs (user_id, login_time) VALUES (?, ?)",
            (user["id"], now_str()),
        )
        db.commit()

        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['name']}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Log out the current user and clear session data."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Questionnaire & E-Direction Activity Routes
# ---------------------------------------------------------------------------

@app.route("/screening", methods=["GET", "POST"])
@login_required
def screening():
    """Render and process the 15-question vision awareness questionnaire."""
    if request.method == "POST":
        answers = {}
        missing = []
        for q in QUESTIONS:
            key = f"q{q['id']}"
            raw_val = request.form.get(key)
            if raw_val is None or raw_val == "":
                missing.append(q["id"])
                continue
            try:
                val = int(raw_val)
            except ValueError:
                missing.append(q["id"])
                continue
            if val not in (0, 1, 2, 3):
                missing.append(q["id"])
                continue
            answers[str(q["id"])] = val

        if missing:
            flash(
                f"Please answer all 15 questions before continuing (missing: {', '.join(map(str, missing))}).",
                "danger",
            )
            return render_template("screening.html", questions=QUESTIONS, saved=answers)

        session["pending_answers"] = answers
        return redirect(url_for("activity"))

    return render_template("screening.html", questions=QUESTIONS, saved={})


@app.route("/activity")
@login_required
def activity():
    """Render the 8-round E-Direction visual awareness activity."""
    if "pending_answers" not in session:
        flash("Please complete the 15-question screening first.", "warning")
        return redirect(url_for("screening"))
    return render_template("activity.html")


@app.route("/api/activity", methods=["POST"])
@login_required
def api_activity():
    """Receive E-Direction results, run analysis, save screening, and return report URL."""
    pending_answers = session.get("pending_answers")
    if not pending_answers:
        return jsonify({"error": "No pending questionnaire answers found."}), 400

    data = request.get_json(silent=True) or {}
    try:
        correct = int(data.get("correct", -1))
        total = int(data.get("total", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid activity payload."}), 400

    if total != 8 or correct < 0 or correct > total:
        return jsonify({"error": "Activity results must have total=8 and 0 <= correct <= 8."}), 400

    analysis = analyze_screening(pending_answers, correct, total)
    user_id = session["user_id"]
    created_at = now_str()

    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO screenings (
            user_id, created_at, answers_json, category_json,
            q_score, q_pct, act_correct, act_total,
            combined, level, problems_json, recommendations_json, summary
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            created_at,
            json.dumps(pending_answers),
            json.dumps(analysis["category_scores"]),
            analysis["q_score"],
            analysis["q_pct"],
            analysis["act_correct"],
            analysis["act_total"],
            analysis["combined"],
            analysis["level"],
            json.dumps(analysis["problems"]),
            json.dumps(analysis["recommendations"]),
            analysis["summary"],
        ),
    )
    new_id = cursor.lastrowid
    db.commit()

    session.pop("pending_answers", None)
    return jsonify({"status": "ok", "redirect": url_for("report", screening_id=new_id)})


@app.route("/report/<int:screening_id>")
@login_required
def report(screening_id):
    """Display the saved Problem Report for a specific screening owned by the user."""
    user_id = session["user_id"]
    db = get_db()
    row = db.execute(
        "SELECT * FROM screenings WHERE id = ? AND user_id = ?",
        (screening_id, user_id),
    ).fetchone()
    if row is None:
        abort(404)

    prev_row = db.execute(
        "SELECT combined, created_at FROM screenings WHERE user_id = ? AND id < ? ORDER BY id DESC LIMIT 1",
        (user_id, screening_id),
    ).fetchone()

    prev_score = prev_row["combined"] if prev_row else None
    trend = compute_trend(row["combined"], prev_score, threshold=5.0)

    categories = json.loads(row["category_json"])
    problems = json.loads(row["problems_json"])
    recommendations = json.loads(row["recommendations_json"])
    act_accuracy = round((row["act_correct"] / row["act_total"]) * 100.0, 1) if row["act_total"] else 0.0
    act_issue_pct = round(100.0 - act_accuracy, 1)

    return render_template(
        "report.html",
        screening=row,
        categories=categories,
        category_order=CATEGORY_ORDER,
        problems=problems,
        recommendations=recommendations,
        act_accuracy=act_accuracy,
        act_issue_pct=act_issue_pct,
        trend=trend,
        prev_row=prev_row,
    )


# ---------------------------------------------------------------------------
# Dashboard & History Routes
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    """Render user dashboard with stats, charts, recent logs, and latest scan banner."""
    user_id = session["user_id"]
    db = get_db()

    all_screenings = db.execute(
        "SELECT * FROM screenings WHERE user_id = ? ORDER BY id ASC",
        (user_id,),
    ).fetchall()

    recent_logins = db.execute(
        "SELECT login_time FROM login_logs WHERE user_id = ? ORDER BY id DESC LIMIT 5",
        (user_id,),
    ).fetchall()

    login_count_row = db.execute(
        "SELECT COUNT(*) AS cnt FROM login_logs WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    login_count = login_count_row["cnt"] if login_count_row else 0
    last_login = recent_logins[0]["login_time"] if recent_logins else None

    latest_scan = db.execute(
        "SELECT * FROM eye_scans WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,),
    ).fetchone()

    latest_photo = db.execute(
        "SELECT * FROM eye_photos WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,),
    ).fetchone()

    total_screenings = len(all_screenings)
    avg_score = (
        round(sum(s["combined"] for s in all_screenings) / total_screenings, 1)
        if total_screenings > 0
        else None
    )
    latest_screening = all_screenings[-1] if total_screenings > 0 else None
    previous_screening = all_screenings[-2] if total_screenings > 1 else None

    trend = (
        compute_trend(
            latest_screening["combined"],
            previous_screening["combined"] if previous_screening else None,
            threshold=5.0,
        )
        if latest_screening
        else None
    )

    # Chart payloads
    line_labels = [nice_dt_filter(s["created_at"]) for s in all_screenings]
    line_scores = [s["combined"] for s in all_screenings]

    level_counts = {"Low": 0, "Moderate": 0, "High": 0}
    for s in all_screenings:
        if s["level"] in level_counts:
            level_counts[s["level"]] += 1

    latest_categories = (
        json.loads(latest_screening["category_json"]) if latest_screening else {}
    )

    recent_screenings = list(reversed(all_screenings[-5:]))

    day_index = datetime.now().timetuple().tm_yday % len(EYE_TIPS_OF_THE_DAY)
    tip_of_day = EYE_TIPS_OF_THE_DAY[day_index]

    return render_template(
        "dashboard.html",
        total_screenings=total_screenings,
        login_count=login_count,
        avg_score=avg_score,
        latest_screening=latest_screening,
        trend=trend,
        tip_of_day=tip_of_day,
        last_login=last_login,
        recent_logins=recent_logins,
        recent_screenings=recent_screenings,
        latest_scan=latest_scan,
        latest_photo=latest_photo,
        line_labels=line_labels,
        line_scores=line_scores,
        level_counts=level_counts,
        latest_categories=latest_categories,
        category_order=CATEGORY_ORDER,
    )


@app.route("/history")
@login_required
def history():
    """Show full history of screenings, eye scans, and eye photos."""
    user_id = session["user_id"]
    db = get_db()

    screenings = db.execute(
        "SELECT * FROM screenings WHERE user_id = ? ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    eye_scans = db.execute(
        "SELECT * FROM eye_scans WHERE user_id = ? ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    eye_photos = db.execute(
        "SELECT * FROM eye_photos WHERE user_id = ? ORDER BY id DESC",
        (user_id,),
    ).fetchall()

    return render_template(
        "history.html",
        screenings=screenings,
        eye_scans=eye_scans,
        eye_photos=eye_photos,
    )


# ---------------------------------------------------------------------------
# Live Eye Scan Routes (PC Webcam + MediaPipe Face Mesh)
# ---------------------------------------------------------------------------

@app.route("/eyescan")
@login_required
def eyescan():
    """Render Live Eye Scan page with past scan history and trend chart."""
    user_id = session["user_id"]
    db = get_db()
    scans = db.execute(
        "SELECT * FROM eye_scans WHERE user_id = ? ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    scans_chron = list(reversed(scans))
    trend_labels = [nice_dt_filter(s["created_at"]) for s in scans_chron]
    trend_risks = [s["risk"] for s in scans_chron]
    trend_blinks = [s["blink_rate"] for s in scans_chron]
    return render_template(
        "eyescan.html",
        scans=scans,
        trend_labels=trend_labels,
        trend_risks=trend_risks,
        trend_blinks=trend_blinks,
    )


@app.route("/api/eyescan", methods=["POST"])
@login_required
def api_eyescan():
    """Validate and store Live Eye Scan metrics (no video is ever uploaded)."""
    data = request.get_json(silent=True) or {}
    required_fields = [
        "duration",
        "blinks",
        "blink_rate",
        "ear_avg",
        "asym",
        "long_closures",
        "quality",
        "face_width",
        "brightness",
    ]
    for field in required_fields:
        if field not in data:
            return jsonify({"error": f"Missing metric: {field}"}), 400

    try:
        quality = float(data["quality"])
        if quality < 60.0:
            return (
                jsonify(
                    {
                        "error": (
                            f"Scan quality was {quality:.0f}% (below the 60% minimum). "
                            "Please face the camera in steady lighting and try again."
                        )
                    }
                ),
                400,
            )

        metrics = {
            "duration": float(data["duration"]),
            "blinks": int(data["blinks"]),
            "blink_rate": float(data["blink_rate"]),
            "ear_avg": float(data["ear_avg"]),
            "asym": float(data["asym"]),
            "long_closures": int(data["long_closures"]),
            "quality": quality,
            "face_width": float(data["face_width"]),
            "brightness": float(data["brightness"]),
        }
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric values in eye scan metrics."}), 400

    analysis = analyze_eye_scan(metrics)
    user_id = session["user_id"]
    created_at = now_str()

    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO eye_scans (
            user_id, created_at, duration, blinks, blink_rate, ear_avg,
            asym, long_closures, quality, face_width, brightness,
            risk, level, findings_json, tips_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            created_at,
            round(metrics["duration"], 1),
            metrics["blinks"],
            round(metrics["blink_rate"], 1),
            round(metrics["ear_avg"], 3),
            round(metrics["asym"], 1),
            metrics["long_closures"],
            round(metrics["quality"], 1),
            round(metrics["face_width"], 1),
            round(metrics["brightness"], 1),
            analysis["risk"],
            analysis["level"],
            json.dumps(analysis["findings"]),
            json.dumps(analysis["tips"]),
        ),
    )
    scan_id = cursor.lastrowid
    db.commit()

    return jsonify({"status": "ok", "redirect": url_for("eyescan_report", scan_id=scan_id)})


@app.route("/eyescan/report/<int:scan_id>")
@login_required
def eyescan_report(scan_id):
    """Render the saved Live Eye Scan report for the owner."""
    user_id = session["user_id"]
    db = get_db()
    scan = db.execute(
        "SELECT * FROM eye_scans WHERE id = ? AND user_id = ?",
        (scan_id, user_id),
    ).fetchone()
    if scan is None:
        abort(404)

    prev_scan = db.execute(
        "SELECT risk, created_at FROM eye_scans WHERE user_id = ? AND id < ? ORDER BY id DESC LIMIT 1",
        (user_id, scan_id),
    ).fetchone()

    trend = compute_trend(scan["risk"], prev_scan["risk"] if prev_scan else None, threshold=5.0)
    findings = json.loads(scan["findings_json"])
    tips_list = json.loads(scan["tips_json"])

    status_counts = {"Normal": 0, "Watch": 0, "Alert": 0}
    for f in findings:
        if f["status"] in status_counts:
            status_counts[f["status"]] += 1

    return render_template(
        "eyescan_report.html",
        scan=scan,
        findings=findings,
        tips_list=tips_list,
        status_counts=status_counts,
        trend=trend,
        prev_scan=prev_scan,
    )


# ---------------------------------------------------------------------------
# Eye Photo Routes (Phone Camera / Gallery + Protected Serving)
# ---------------------------------------------------------------------------

@app.route("/eyephoto")
@login_required
def eyephoto():
    """Render Eye Photo upload & analysis page with user's past photos."""
    user_id = session["user_id"]
    db = get_db()
    photos = db.execute(
        "SELECT * FROM eye_photos WHERE user_id = ? ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    return render_template("eyephoto.html", photos=photos)


@app.route("/api/eyephoto", methods=["POST"])
@login_required
def api_eyephoto():
    """Receive resized JPEG + client Face Mesh metrics, validate JPEG, save, and analyze."""
    if "photo" not in request.files:
        return jsonify({"error": "No photo file provided."}), 400

    photo_file = request.files["photo"]
    raw_bytes = photo_file.read()
    if not raw_bytes:
        return jsonify({"error": "Uploaded photo is empty."}), 400

    if len(raw_bytes) > MAX_PHOTO_BYTES:
        return jsonify({"error": "Photo exceeds the 6 MB maximum size limit."}), 400

    # Validate JPEG magic bytes (FF D8 FF)
    if not raw_bytes.startswith(b"\xff\xd8\xff"):
        return jsonify({"error": "Invalid file format. Only valid JPEG images are accepted."}), 400

    try:
        metrics = {
            "ear_left": float(request.form.get("ear_left", 0)),
            "ear_right": float(request.form.get("ear_right", 0)),
            "asym": float(request.form.get("asym", 0)),
            "redness": float(request.form.get("redness", 0)),
            "brightness": float(request.form.get("brightness", 0)),
            "face_width": float(request.form.get("face_width", 0)),
        }
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid facial metric values."}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe_filename = f"{secrets.token_hex(16)}.jpg"
    save_path = os.path.join(UPLOAD_DIR, safe_filename)
    with open(save_path, "wb") as fp:
        fp.write(raw_bytes)

    analysis = analyze_eye_photo(metrics)
    user_id = session["user_id"]
    created_at = now_str()

    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO eye_photos (
            user_id, created_at, filename, ear_left, ear_right,
            asym, redness, brightness, face_width, risk, level,
            findings_json, tips_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            created_at,
            safe_filename,
            round(metrics["ear_left"], 3),
            round(metrics["ear_right"], 3),
            round(metrics["asym"], 1),
            round(metrics["redness"], 1),
            round(metrics["brightness"], 1),
            round(metrics["face_width"], 1),
            analysis["risk"],
            analysis["level"],
            json.dumps(analysis["findings"]),
            json.dumps(analysis["tips"]),
        ),
    )
    photo_id = cursor.lastrowid
    db.commit()

    return jsonify({"status": "ok", "redirect": url_for("eyephoto_report", photo_id=photo_id)})


@app.route("/eyephoto/image/<int:photo_id>")
@login_required
def eyephoto_image(photo_id):
    """Serve an uploaded eye photo ONLY to its authenticated owner."""
    user_id = session["user_id"]
    db = get_db()
    row = db.execute(
        "SELECT filename FROM eye_photos WHERE id = ? AND user_id = ?",
        (photo_id, user_id),
    ).fetchone()
    if row is None:
        abort(404)

    filename = os.path.basename(row["filename"])
    full_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.isfile(full_path):
        abort(404)

    return send_from_directory(UPLOAD_DIR, filename, mimetype="image/jpeg")


@app.route("/eyephoto/report/<int:photo_id>")
@login_required
def eyephoto_report(photo_id):
    """Render the saved Eye Photo report for its owner."""
    user_id = session["user_id"]
    db = get_db()
    photo = db.execute(
        "SELECT * FROM eye_photos WHERE id = ? AND user_id = ?",
        (photo_id, user_id),
    ).fetchone()
    if photo is None:
        abort(404)

    prev_photo = db.execute(
        "SELECT risk, created_at FROM eye_photos WHERE user_id = ? AND id < ? ORDER BY id DESC LIMIT 1",
        (user_id, photo_id),
    ).fetchone()

    trend = compute_trend(photo["risk"], prev_photo["risk"] if prev_photo else None, threshold=5.0)
    findings = json.loads(photo["findings_json"])
    tips_list = json.loads(photo["tips_json"])

    status_counts = {"Normal": 0, "Watch": 0, "Alert": 0}
    for f in findings:
        if f["status"] in status_counts:
            status_counts[f["status"]] += 1

    return render_template(
        "eyephoto_report.html",
        photo=photo,
        findings=findings,
        tips_list=tips_list,
        status_counts=status_counts,
        trend=trend,
        prev_photo=prev_photo,
    )


@app.route("/eyephoto/delete/<int:photo_id>", methods=["POST"])
@login_required
def eyephoto_delete(photo_id):
    """Delete an eye photo's disk file and DB row if owned by the logged-in user."""
    user_id = session["user_id"]
    db = get_db()
    row = db.execute(
        "SELECT id, filename FROM eye_photos WHERE id = ? AND user_id = ?",
        (photo_id, user_id),
    ).fetchone()
    if row is None:
        abort(404)

    filename = os.path.basename(row["filename"])
    file_path = os.path.join(UPLOAD_DIR, filename)
    if os.path.isfile(file_path):
        os.remove(file_path)

    db.execute(
        "DELETE FROM eye_photos WHERE id = ? AND user_id = ?",
        (photo_id, user_id),
    )
    db.commit()

    flash("Eye photo and its report were permanently deleted.", "info")
    return redirect(url_for("eyephoto"))


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle oversized uploads cleanly."""
    if request.path.startswith("/api/"):
        return jsonify({"error": "File exceeds the 6 MB maximum size limit."}), 413
    flash("Uploaded file is too large (max 6 MB).", "danger")
    return redirect(url_for("eyephoto"))


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

init_db()

if __name__ == "__main__":
    # Never enable debug=True with host="0.0.0.0" to avoid exposing the debugger on LAN.
    app.run(host="0.0.0.0", port=5000, debug=False)
