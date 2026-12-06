import streamlit as st
import streamlit.components.v1 as components
import os
import re
import io
import time
import html
import threading

# Try importing pypdf for direct PDF reading
try:
    from pypdf import PdfReader
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

# Try importing streamlit-webrtc for live camera proctoring
try:
    from streamlit_webrtc import webrtc_streamer, WebRtcMode
    WEBRTC_AVAILABLE = True
except ImportError:
    WEBRTC_AVAILABLE = False

# Page Configuration
st.set_page_config(page_title="Assessment Exam Center", layout="wide", initial_sidebar_state="collapsed")

# ----------------- TCS iON STYLE CSS -----------------
st.markdown("""<style>
/* Prevent text selection and copying */
.stApp, p, h1, h2, h3, h4, h5, h6, span, div {
    -webkit-user-select: none;
    -ms-user-select: none;
    user-select: none;
}

/* Classic Assessment Background */
.stApp {
    background-color: #ffffff;
}

/* Top Blue Header */
.top-header {
    background-color: #3b5998;
    color: white;
    padding: 10px 20px;
    font-size: 20px;
    font-weight: bold;
    text-align: center;
    margin-top: -60px;
    margin-bottom: 20px;
    margin-left: -3rem;
    margin-right: -3rem;
    border-bottom: 3px solid #e0e0e0;
}

/* Section Header styling */
.section-header {
    background-color: #f0f0f0;
    padding: 10px;
    border: 1px solid #ccc;
    font-weight: bold;
    margin-bottom: 15px;
    color: #333;
}

/* Hide standard Streamlit header and footer */
header {visibility: hidden;}
footer {visibility: hidden;}

/* Question Area Styling */
.question-area {
    border-top: 2px solid #ccc;
    padding-top: 15px;
    margin-top: 10px;
    margin-bottom: 15px;
    font-size: 16px;
    line-height: 1.65;
    color: #111111;
}

/* Right Panel Styling */
.right-panel {
    background-color: #f9f9f9;
    padding: 15px;
    border: 1px solid #ddd;
    border-radius: 5px;
    height: 100%;
}

/* Action Buttons (Save & Next, etc) */
.stButton > button {
    background-color: #ffffff;
    border: 1px solid #3b5998;
    color: #3b5998;
    border-radius: 3px;
    padding: 5px 15px;
    font-weight: bold;
    width: 100%;
}
.stButton > button:hover {
    background-color: #3b5998;
    color: #ffffff;
}

/* Force primary button (Save & Next) to look distinct */
div[data-testid="column"]:nth-child(3) .stButton > button {
    background-color: #3b5998;
    color: white;
}
div[data-testid="column"]:nth-child(3) .stButton > button:hover {
    background-color: #2d4373;
}

/* Dashboard Time Cards */
.time-card {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 15px;
    text-align: center;
    box-shadow: 0 2px 4px rgba(0,0,0,0.05);
}

/* Student Response Review Cards */
.review-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 16px 20px;
    margin-bottom: 14px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.04);
}

/* Proctoring Monitor Card */
.proctor-card {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 12px;
    margin-bottom: 12px;
}
</style>""", unsafe_allow_html=True)

# ----------------- ANTI-CHEATING JAVASCRIPT -----------------
components.html(
    """
    <script>
    document.addEventListener('contextmenu', event => event.preventDefault());
    document.addEventListener('keydown', function(e) {
        if (e.ctrlKey && (e.key === 'c' || e.key === 'v' || e.key === 'u' || e.key === 'a')) {
            e.preventDefault();
        }
    });
    </script>
    """,
    height=0, width=0
)

# User & Admin Credentials
STUDENTS = ["Rajat", "Manab", "Subho", "Srijani"]
CREDENTIALS = {
    "Rajat": "Rajat4",
    "Manab": "Manab6",
    "Subho": "Subho1",
    "Srijani": "Srijani7"
}
ADMIN_PASSWORD = "Admin123"

# ----------------- INDIVIDUAL FILE MAPPINGS -----------------
PDF_MAPPING_BASIC = {s: ["Basics_02-12.pdf"] for s in STUDENTS}
PDF_MAPPING_ADVANCED = {s: ["Advance_02-12.pdf"] for s in STUDENTS}
PDF_MAPPING_CA = {s: ["CA_02-12.pdf"] for s in STUDENTS}

# ----------------- WEBRTC ICE CONFIGURATION -----------------
def get_rtc_configuration():
    """Returns Google STUN servers + optional TURN servers from Streamlit Secrets."""
    ice_servers = [
        {"urls": ["stun:stun.l.google.com:19302"]},
        {"urls": ["stun:stun1.l.google.com:19302"]},
        {"urls": ["stun:stun2.l.google.com:19302"]},
    ]
    try:
        if "TURN_SERVERS" in st.secrets:
            for srv in st.secrets["TURN_SERVERS"]:
                ice_servers.append(dict(srv))
    except Exception:
        pass
    return {"iceServers": ice_servers}

# ----------------- BULLETPROOF PDF PARSER -----------------
def clean_pdf_text(text):
    """Preserves compound hyphens across line breaks and removes invisible artifacts."""
    text = re.sub(r'([a-zA-Z]+)\-[ \t]*\n[ \t]*([a-zA-Z]+)', r'\1-\2', text)
    return re.sub(r'[\ue000-\uf8ff\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffd]', '', text).strip()

def join_question_lines(lines):
    """Joins wrapped prose lines while preserving statements, lists, and matching rows."""
    if not lines:
        return ""
    merged = [lines[0]]
    new_block_re = re.compile(
        r'^(?:'
        r'\d+\.[ \t]+|'
        r'[a-e]\.[ \t]+|'
        r'[ivx]{1,4}\.[ \t]+|'
        r'List-[I12]|'
        r'Book\s+\d+\s*:|'
        r'Assertion\s*\(A\)|'
        r'Reason\s*\(R\)|'
        r'Which of the\b|'
        r'How many\b|'
        r'Select the\b|'
        r'Choose the\b|'
        r'Arrange the\b|'
        r'Match the\b'
        r')',
        re.IGNORECASE
    )
    for line in lines[1:]:
        prev = merged[-1]
        if new_block_re.match(line) or prev.endswith(':') or prev.endswith('?'):
            merged.append(line)
        else:
            merged[-1] = f"{prev} {line}"
    return "\n".join(merged).strip()

def format_question_html(text):
    """Safely renders plain question text as HTML so Markdown never alters numbers or $ signs."""
    escaped = html.escape(text)
    escaped = escaped.replace("$", "&#36;")
    return escaped.replace("\n", "<br>")

@st.cache_data
def extract_questions_from_pdf(filepath, _parser_version=7):
    if not PYPDF_AVAILABLE or not os.path.exists(filepath):
        return []
    try:
        reader = PdfReader(filepath)
        page_texts = []
        for page in reader.pages:
            try:
                txt = page.extract_text(extraction_mode="layout")
            except TypeError:
                txt = page.extract_text()
            if txt:
                page_texts.append(txt)

        raw_text = "\n" + "\n".join(page_texts)
        full_text = clean_pdf_text(raw_text)

        # Truncate any trailing Quick-Reference Answer Key summary table
        full_text = re.sub(r'(?im)^[ \t]*Quick-Reference Answer Key[\s\S]*$', '', full_text)

        # Split strictly on question markers at line starts
        parts = re.split(
            r'(?i)(?:\n|^)[ \t]*(?:(?:STRAIGHTFORWARD|TRICKY|IN-DEPTH)[ \t]+)?'
            r'(?:Q[ \t]*\d+[\.\:\)]|Question[ \t]*\d+[\.\:\-]?)(?=[ \t]+|\n)',
            full_text
        )
        parsed_questions = []

        for block in parts[1:]:
            block = block.strip()
            if not block:
                continue

            raw_lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in block.split('\n') if line.strip()]
            while raw_lines:
                first_line = raw_lines[0]
                if re.match(r'^[A-Z0-9\s\&\/\-\(\)]+\bFORMAT$', first_line):
                    raw_lines.pop(0)
                    continue
                if re.match(r'^(?:POST-GUPTA|CHOLA|BONUS)[A-Z\s\-]*$', first_line):
                    raw_lines.pop(0)
                    continue
                break
            block = "\n".join(raw_lines)

            ans_match = re.search(r'(?i)\b(?:Correct[ \t]+)?Answer[ \t]*[\:\-][ \t]*([\(]?[A-Da-d][\)\.]?)', block)
            correct_letter = re.sub(r'[\(\)\.]', '', ans_match.group(1)).upper() if ans_match else ""

            exp_match = re.search(
                r'(?i)(?:(?:Detailed[ \t]+)?Explanation|Why[ \t]+(?:it[\'\’]s[ \t]+tricky|Important(?:[ \t]*&[ \t]*Tricky)?))[ \t]*[\:\-][ \t]*(.*)',
                block,
                re.DOTALL
            )
            explanation = exp_match.group(1).strip() if exp_match else ""

            q_and_opts = block
            q_and_opts = re.sub(
                r'(?i)(?:(?:Detailed[ \t]+)?Explanation|Why[ \t]+(?:it[\'\’]s[ \t]+(?:tricky|important)|Important(?:[ \t]*&[ \t]*Tricky)?))[ \t]*[\:\-][\s\S]*',
                '',
                q_and_opts
            )
            q_and_opts = re.sub(r'(?im)^[ \t]*(?:Correct[ \t]+)?Answer[ \t]*[\:\-][^\n]*', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)^.*Page[ \t]+\d+[ \t]+of[ \t]+\d+.*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)^.*40 Tricky MCQs.*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]*Asked[ \t]+in[ \t]*[\:\-].*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]*RRB NTPC\b.*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]*[\-\s]*Exam(?:[ \t]+Source|[ \t]+Shift)?[ \t]*[\:\-].*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)^[ \t]*Topic[ \t]*[\:\-].*$', '', q_and_opts)

            badge_names = (
                r'Revolt of 1857|Tribal Uprisings|Peasant Uprisings|Socio-Religious Reforms|'
                r'Indian National Congress|Bihar State PYQ|Odisha State PYQ|'
                r'(?:Highly[ \t]+)?Repetitive[ \t]*\([^\n]*|often paired with [^\n]*\)'
            )
            q_and_opts = re.sub(r'(?im)^[ \t]*(?:' + badge_names + r')[ \t]*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]{2,}(?:' + badge_names + r')[ \t]*$', '', q_and_opts)

            q_and_opts = re.sub(r'(?m)(^|[ \t]+)[\u25a0-\u25ff\u2610☐□]\)[ \t]+', r'\1C) ', q_and_opts)
            q_and_opts = re.sub(r'(?m)^[ \t]*[\u25a0-\u25ff\u2610☐□][ \t]*$', '', q_and_opts)

            marker_pattern = r'(\([A-D]\)|[A-D]\))'
            q_and_opts = re.sub(r'[ \t]+' + marker_pattern + r'(?!\s*\:)[ \t]+', r'\n\1 ', q_and_opts)

            first_opt_match = re.search(r'(?m)^[ \t]*' + marker_pattern + r'(?!\s*\:)[ \t]+', q_and_opts)

            if first_opt_match:
                question_text_raw = q_and_opts[:first_opt_match.start()].strip()
                options_block = q_and_opts[first_opt_match.start():].strip()

                opt_pattern = (
                    r'(?m)^[ \t]*' + marker_pattern + r'(?!\s*\:)[ \t]+([\s\S]*?)'
                    r'(?=\n[ \t]*' + marker_pattern + r'(?!\s*\:)[ \t]+|\Z)'
                )
                option_matches = list(re.finditer(opt_pattern, options_block))

                if len(option_matches) >= 4:
                    option_matches = option_matches[-4:]

                if len(option_matches) >= 2:
                    options_dict = {}
                    for opt in option_matches:
                        opt_letter = re.sub(r'[\(\)\.]', '', opt.group(1)).upper()
                        opt_text = re.sub(r'\s+', ' ', opt.group(2)).strip()
                        options_dict[opt_letter] = opt_text

                    raw_q_lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in question_text_raw.split('\n') if line.strip()]
                    clean_q_lines = []
                    for line in raw_q_lines:
                        if re.match(
                            r'(?i)^(?:PART\s+\d+|Target Exam|Syllabus Focus|Combined Master|Subject:|Focus Area:|'
                            r'Pattern Benchmark|SECTION\s+\w+|This is for|JANUARY \d+ CURRENT AFFAIRS|■■Part|'
                            r'Practice Question Bank|Question Difficulty|Compiled for|'
                            r'Bonus Tricky Multi-Statement Questions|Topic\s+\d+).*',
                            line
                        ):
                            continue
                        if re.match(r'(?i)^(?:shift\-pattern\)?|option\)?|Topic:|Why it[\'\’]s tricky:).*', line):
                            continue
                        clean_q_lines.append(line)

                    question_text = join_question_lines(clean_q_lines)

                    explanation = re.sub(r'(?im)^.*Page[ \t]+\d+[ \t]+of[ \t]+\d+.*$', '', explanation)
                    explanation = re.sub(r'(?im)^.*40 Tricky MCQs.*$', '', explanation)
                    explanation = re.sub(r'(?im)^[ \t]*Part[ \t]+\d+[ \t]*:.*$', '', explanation)
                    explanation = re.sub(r'(?im)^[ \t]*\d+\.[ \t]+[A-Z][^\n]*$', '', explanation)
                    explanation = re.sub(r'\s+', ' ', explanation).strip()

                    sorted_letters = sorted(options_dict.keys())
                    options = [options_dict[k] for k in sorted_letters]

                    if correct_letter in options_dict:
                        correct_answer = options_dict[correct_letter]
                    elif options:
                        correct_answer = options[0]

                    if question_text and options:
                        parsed_questions.append({
                            "q": question_text,
                            "options": options,
                            "correct": correct_answer,
                            "exp": explanation,
                            "topic": "History/Geography/Current Affairs"
                        })

        return parsed_questions
    except Exception:
        return []

FALLBACK = {
    s: [{"q": "Q1. Could not parse PDF. Ensure correct formatting.", "options": ["OK"], "correct": "OK", "exp": "", "topic": "Error"}] for s in STUDENTS
}

def get_student_questions(student_name, phase):
    if phase == "basic":
        mapping = PDF_MAPPING_BASIC
    elif phase == "advanced":
        mapping = PDF_MAPPING_ADVANCED
    else:
        mapping = PDF_MAPPING_CA

    all_parsed_questions = []
    for filename in mapping[student_name]:
        if os.path.exists(filename):
            parsed = extract_questions_from_pdf(filename)
            if len(parsed) > 0:
                all_parsed_questions.extend(parsed)

    if len(all_parsed_questions) > 0:
        serial_questions = []
        for idx, item in enumerate(all_parsed_questions, start=1):
            q_copy = dict(item)
            q_copy["q"] = f"Q{idx}. {q_copy['q']}"
            serial_questions.append(q_copy)
        return serial_questions

    return FALLBACK[student_name]

# ----------------- COMPACT TIMER HTML -----------------
def render_compact_timer(time_left, phase):
    timer_html = f"""
    <div style="text-align: center; border: 1px solid #ddd; padding: 10px; background-color: white; border-radius: 4px; margin-bottom: 15px;">
        <div style="font-size: 14px; color: #555;">Time Left</div>
        <div id="global_timer_{phase}" style="font-size: 24px; font-weight: bold; color: #d9534f; font-family: monospace;">00:00</div>
    </div>
    <script>
        (function() {{
            var timeLeft = {time_left};
            var timerElement = document.getElementById("global_timer_{phase}");
            
            function formatTime(seconds) {{
                var m = Math.floor(seconds / 60);
                var s = Math.floor(seconds % 60);
                return (m < 10 ? "0" + m : m) + ":" + (s < 10 ? "0" + s : s);
            }}
            
            if (timerElement) timerElement.innerText = formatTime(timeLeft);
            
            var timerId = setInterval(function() {{
                timeLeft--;
                if (timerElement) timerElement.innerText = formatTime(Math.max(0, timeLeft));
                if (timeLeft <= 0) {{
                    clearInterval(timerId);
                    var buttons = window.parent.document.querySelectorAll("button");
                    for (var i = 0; i < buttons.length; i++) {{
                        if (buttons[i].innerText.includes("ForceAutoSubmit")) {{
                            buttons[i].click();
                            break;
                        }}
                    }}
                }}
            }}, 1000);
        }})();
    </script>
    """
    components.html(timer_html, height=80)

# ----------------- GLOBAL SHARED STATE -----------------
@st.cache_resource
def get_global_data():
    return {
        "marks": {s: 0 for s in STUDENTS},
        "adv_marks": {s: 0 for s in STUDENTS},
        "ca_marks": {s: 0.0 for s in STUDENTS},

        "time_taken": {
            "basic": {s: 0 for s in STUDENTS},
            "advanced": {s: 0 for s in STUDENTS},
            "ca": {s: 0 for s in STUDENTS}
        },

        "submit_timestamps": {
            "basic": {s: "-" for s in STUDENTS},
            "advanced": {s: "-" for s in STUDENTS},
            "ca": {s: "-" for s in STUDENTS}
        },

        "completed_basic": {s: False for s in STUDENTS},
        "completed_adv": {s: False for s in STUDENTS},
        "completed_ca": {s: False for s in STUDENTS},
        "mistakes": {s: [] for s in STUDENTS},
        "submitted_answers": {
            "basic": {s: {} for s in STUDENTS},
            "advanced": {s: {} for s in STUDENTS},
            "ca": {s: {} for s in STUDENTS}
        },

        # --- LIVE CAMERA PROCTORING SHARED STORE ---
        "proctor_lock": threading.Lock(),
        "enforce_camera": True,
        "proctor_frames": {s: None for s in STUDENTS},        # Latest JPEG bytes
        "proctor_last_seen": {s: 0.0 for s in STUDENTS},      # Unix timestamp
        "proctor_time_str": {s: "-" for s in STUDENTS},       # Formatted time
        "proctor_active_phase": {s: "Idle" for s in STUDENTS},
        "proctor_cam_alerts": {s: 0 for s in STUDENTS}        # Count of mid-exam camera drops
    }

global_data = get_global_data()

def make_proctor_callback(student_name, shared_store):
    """Thread-safe WebRTC callback: captures one lightweight JPEG every 2 seconds."""
    last_capture = [0.0]

    def video_frame_callback(frame):
        now = time.time()
        if now - last_capture[0] >= 2.0:
            last_capture[0] = now
            try:
                pil_img = frame.to_image()
                pil_img.thumbnail((320, 240))
                buf = io.BytesIO()
                pil_img.save(buf, format="JPEG", quality=65)
                jpeg_bytes = buf.getvalue()
                with shared_store["proctor_lock"]:
                    shared_store["proctor_frames"][student_name] = jpeg_bytes
                    shared_store["proctor_last_seen"][student_name] = now
                    shared_store["proctor_time_str"][student_name] = time.strftime("%I:%M:%S %p")
            except Exception:
                pass
        return frame

    return video_frame_callback

def format_time_str(seconds):
    m, s = divmod(seconds, 60)
    if seconds > 0:
        return f"{m}m {s}s"
    return "-"

def format_score(val):
    val = round(val, 2)
    return str(int(val)) if val == int(val) else f"{val:.2f}".rstrip('0').rstrip('.')

# ----------------- GRADING LOGIC (CA NEGATIVE MARKING -0.25) -----------------
def submit_test(phase_id, current_user, questions, test_phase, score_key, completion_key):
    score = 0.0
    saved_answers = {}

    start_time = st.session_state.get(f"{phase_id}_start_time_{current_user}", time.time())
    elapsed_time = int(time.time() - start_time)
    global_data["time_taken"][phase_id][current_user] = elapsed_time
    global_data["submit_timestamps"][phase_id][current_user] = time.strftime("%d %b %Y, %I:%M %p")

    for i, q_data_ in enumerate(questions):
        user_ans = st.session_state[f"{phase_id}_ans_{current_user}"].get(i)
        if user_ans is None:
            user_ans = "TIMEOUT"

        saved_answers[i] = user_ans
        if user_ans == q_data_['correct']:
            score += 1
        else:
            if phase_id == "ca" and user_ans != "TIMEOUT":
                score -= 0.25
            global_data["mistakes"][current_user].append({
                "phase": test_phase,
                "topic": q_data_.get('topic', 'General Knowledge'),
                "q": q_data_['q']
            })

    global_data[score_key][current_user] = round(score, 2)
    global_data["submitted_answers"][phase_id][current_user] = saved_answers
    global_data[completion_key][current_user] = True

# ----------------- ADMIN LIVE PROCTORING FRAGMENT -----------------
@st.fragment(run_every="3s")
def render_live_proctor_grid():
    st.caption(f"Auto-refreshing every 3 seconds | Last check: {time.strftime('%I:%M:%S %p')}")
    cam_cols = st.columns(4)
    now = time.time()

    for idx_s, s in enumerate(STUDENTS):
        with global_data["proctor_lock"]:
            frame_bytes = global_data["proctor_frames"][s]
            last_seen = global_data["proctor_last_seen"][s]
            last_str = global_data["proctor_time_str"][s]
            active_sec = global_data["proctor_active_phase"][s]
            alerts = global_data["proctor_cam_alerts"][s]

        is_live = (now - last_seen) <= 10.0 and frame_bytes is not None
        status_badge = (
            "<span style='background:#10b981; color:white; padding:2px 8px; border-radius:12px; font-size:11px; font-weight:bold;'>● LIVE</span>"
            if is_live else
            "<span style='background:#94a3b8; color:white; padding:2px 8px; border-radius:12px; font-size:11px; font-weight:bold;'>○ OFFLINE</span>"
        )
        alert_html = (
            f"<span style='color:#dc2626; font-weight:bold; font-size:12px;'>⚠️ Cam Drops: {alerts}</span>"
            if alerts > 0 else
            "<span style='color:#059669; font-size:12px;'>No Cam Drops</span>"
        )

        with cam_cols[idx_s]:
            st.markdown(
                f"<div class='proctor-card'>"
                f"<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;'>"
                f"<b>{s}</b>{status_badge}"
                f"</div>"
                f"<div style='font-size:12px; color:#475569; margin-bottom:6px;'>Section: <b>{html.escape(active_sec)}</b></div>"
                f"<div style='font-size:11px; color:#64748b; margin-bottom:6px;'>Last frame: {last_str} | {alert_html}</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            if frame_bytes is not None:
                st.image(frame_bytes, use_container_width=True)
            else:
                st.markdown(
                    "<div style='height:150px; background:#e2e8f0; border-radius:8px; display:flex; "
                    "align-items:center; justify-content:center; color:#64748b; font-size:13px;'>"
                    "Waiting for camera...</div>",
                    unsafe_allow_html=True
                )

# ----------------- LOCAL USER STATE -----------------
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'current_user' not in st.session_state:
    st.session_state.current_user = None

# TOP BANNER
st.markdown('<div class="top-header">Assessment Exam Center</div>', unsafe_allow_html=True)

if not PYPDF_AVAILABLE:
    st.error("🚨 CRITICAL ERROR: pypdf is NOT installed.")

# ==================== LOGIN SYSTEM ====================
if not st.session_state.logged_in:
    st.markdown('<div class="login-box">', unsafe_allow_html=True)
    st.markdown("<h2 style='text-align:center; color:#3b5998; margin-bottom: 25px;'>Candidate Login</h2>", unsafe_allow_html=True)

    app_mode = st.radio("Select Role", ["Student", "Administrator"], horizontal=True)

    if app_mode == "Student":
        selected_user = st.selectbox("Candidate ID / Name", STUDENTS)
        password = st.text_input("Password", type="password")
        if st.button("Login", type="primary", use_container_width=True):
            if password == CREDENTIALS[selected_user]:
                st.session_state.logged_in = True
                st.session_state.current_user = selected_user
                st.session_state.is_admin = False
                st.session_state[f"cam_was_on_{selected_user}"] = False
                st.rerun()
            else:
                st.error("Incorrect Password.")

    else:
        admin_auth = st.text_input("Admin Password", type="password")
        if st.button("Access Dashboard", type="primary", use_container_width=True):
            if admin_auth == ADMIN_PASSWORD:
                st.session_state.logged_in = True
                st.session_state.is_admin = True
                st.rerun()
            else:
                st.error("Incorrect Password.")
    st.markdown('</div>', unsafe_allow_html=True)

# ==================== ADMIN DASHBOARD ====================
elif st.session_state.get('is_admin', False):
    st.header("📊 Admin Dashboard & Live Proctoring")

    col_out1, col_out2 = st.columns([8, 2])
    with col_out2:
        if st.button("Logout Dashboard", use_container_width=True):
            st.session_state.logged_in = False
            st.rerun()

    st.markdown("---")

    # ----------------- LIVE CAMERA PROCTORING MONITOR -----------------
    st.subheader("📹 Live Student Camera Monitor")
    p_ctrl1, p_ctrl2 = st.columns([3, 7])
    with p_ctrl1:
        enforce_cam = st.toggle(
            "Enforce Mandatory Camera",
            value=global_data["enforce_camera"],
            help="When ON, students must keep their camera active to view and answer questions."
        )
        global_data["enforce_camera"] = enforce_cam
    with p_ctrl2:
        live_watch = st.toggle("Enable Auto-Refresh (3s)", value=True)

    if live_watch:
        render_live_proctor_grid()
    else:
        st.info("Live camera auto-refresh is paused. Turn on the toggle above to monitor students.")

    st.markdown("---")

    # ----------------- PROMINENT ENTIRE DATA RESET -----------------
    st.markdown("<h3 style='color: #dc2626;'>⚠️ System Data Reset</h3>", unsafe_allow_html=True)
    st.write("Use the controls below to wipe individual student scores or factory-reset the entire application.")

    reset_col1, reset_col2 = st.columns(2)
    with reset_col1:
        st.markdown("**Reset Individual Candidate**")
        reset_student = st.selectbox("Select Candidate:", STUDENTS, label_visibility="collapsed")
        if st.button(f"Wipe Data for {reset_student} 🗑️"):
            global_data["marks"][reset_student] = 0
            global_data["adv_marks"][reset_student] = 0
            global_data["ca_marks"][reset_student] = 0.0
            global_data["time_taken"]["basic"][reset_student] = 0
            global_data["time_taken"]["advanced"][reset_student] = 0
            global_data["time_taken"]["ca"][reset_student] = 0
            global_data["submit_timestamps"]["basic"][reset_student] = "-"
            global_data["submit_timestamps"]["advanced"][reset_student] = "-"
            global_data["submit_timestamps"]["ca"][reset_student] = "-"
            global_data["completed_basic"][reset_student] = False
            global_data["completed_adv"][reset_student] = False
            global_data["completed_ca"][reset_student] = False
            global_data["mistakes"][reset_student] = []
            global_data["submitted_answers"]["basic"][reset_student] = {}
            global_data["submitted_answers"]["advanced"][reset_student] = {}
            global_data["submitted_answers"]["ca"][reset_student] = {}
            with global_data["proctor_lock"]:
                global_data["proctor_frames"][reset_student] = None
                global_data["proctor_last_seen"][reset_student] = 0.0
                global_data["proctor_time_str"][reset_student] = "-"
                global_data["proctor_active_phase"][reset_student] = "Idle"
                global_data["proctor_cam_alerts"][reset_student] = 0
            st.success(f"Wiped all records for {reset_student}.")
            time.sleep(1)
            st.rerun()

    with reset_col2:
        st.markdown("**Master System Reset**")
        st.warning("This will permanently delete all student scores, time records, camera feeds, and answers.")
        if st.button("🚨 ENTIRE DATA RESET 🚨", type="primary", use_container_width=True):
            st.cache_resource.clear()
            keys_to_keep = ['logged_in', 'is_admin']
            for key in list(st.session_state.keys()):
                if key not in keys_to_keep:
                    del st.session_state[key]
            st.success("Entire System Data has been completely reset. Starting fresh!")
            time.sleep(1.5)
            st.rerun()

    st.markdown("---")

    st.subheader("Global Scoreboard")
    if st.button("🔄 Refresh Live Scores"):
        st.rerun()

    cols = st.columns(10)
    cols[0].write("**Student**")
    cols[1].write("**Basic**")
    cols[2].write("**Adv**")
    cols[3].write("**CA (-0.25)**")
    cols[4].write("**Total Score**")
    cols[5].write("**Wrong/Skip**")
    cols[6].write("**Basic Time**")
    cols[7].write("**Adv Time**")
    cols[8].write("**CA Time**")
    cols[9].write("**Total Time**")

    for s in STUDENTS:
        b_score = global_data["marks"][s] if global_data["completed_basic"][s] else 0
        a_score = global_data["adv_marks"][s] if global_data["completed_adv"][s] else 0
        ca_score = global_data["ca_marks"][s] if global_data["completed_ca"][s] else 0.0

        t_score = round(b_score + a_score + ca_score, 2)
        t_wrong = len(global_data["mistakes"][s])

        b_time = global_data["time_taken"]["basic"][s] if global_data["completed_basic"][s] else 0
        a_time = global_data["time_taken"]["advanced"][s] if global_data["completed_adv"][s] else 0
        c_time = global_data["time_taken"]["ca"][s] if global_data["completed_ca"][s] else 0
        t_time = b_time + a_time + c_time

        cols[0].write(f"**{s}**")
        cols[1].write(format_score(b_score) if global_data["completed_basic"][s] else "-")
        cols[2].write(format_score(a_score) if global_data["completed_adv"][s] else "-")
        cols[3].write(format_score(ca_score) if global_data["completed_ca"][s] else "-")
        cols[4].write(format_score(t_score))
        cols[5].write(str(t_wrong))
        cols[6].write(format_time_str(b_time) if global_data["completed_basic"][s] else "-")
        cols[7].write(format_time_str(a_time) if global_data["completed_adv"][s] else "-")
        cols[8].write(format_time_str(c_time) if global_data["completed_ca"][s] else "-")
        cols[9].write(f"**{format_time_str(t_time)}**")

# ==================== STUDENT EXAM PORTAL ====================
else:
    current_user = st.session_state.current_user

    # Top Section Navigation (Acts like TCS iON Subject Tabs)
    col_nav1, col_nav2 = st.columns([8, 2])
    with col_nav1:
        test_phase = st.radio("Sections:", ["Basic Test", "Advanced Test", "Current Affairs"], horizontal=True, label_visibility="collapsed")
    with col_nav2:
        if st.button("Logout / Exit Exam"):
            with global_data["proctor_lock"]:
                global_data["proctor_active_phase"][current_user] = "Logged Out"
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.rerun()

    st.markdown('<hr style="margin-top: 0px; margin-bottom: 12px;">', unsafe_allow_html=True)

    # ----------------- STABLE LIVE PROCTORING CAMERA BAR -----------------
    # Mounted outside exam branches so navigating questions never resets the camera stream.
    all_completed = (
        global_data["completed_basic"][current_user]
        and global_data["completed_adv"][current_user]
        and global_data["completed_ca"][current_user]
    )

    camera_active = False
    if WEBRTC_AVAILABLE and not all_completed:
        cam_bar_left, cam_bar_right = st.columns([7, 3])
        with cam_bar_left:
            st.markdown(
                "<div style='background:#eff6ff; border-left:4px solid #3b5998; padding:10px 14px; border-radius:4px; font-size:13px; color:#1e3a8a;'>"
                "<b>📹 Live Camera Proctoring Active</b><br>"
                "Click <b>START</b> on the camera box and allow camera permission on your phone or laptop. "
                "Keep your face visible throughout the exam."
                "</div>",
                unsafe_allow_html=True
            )
        with cam_bar_right:
            proctor_ctx = webrtc_streamer(
                key=f"proctor_cam_{current_user}",
                mode=WebRtcMode.SENDRECV,
                rtc_configuration=get_rtc_configuration(),
                video_frame_callback=make_proctor_callback(current_user, global_data),
                media_stream_constraints={
                    "video": {
                        "facingMode": "user",
                        "width": {"ideal": 320},
                        "height": {"ideal": 240},
                        "frameRate": {"ideal": 10}
                    },
                    "audio": False
                },
                async_processing=True,
                video_html_attrs={
                    "autoPlay": True,
                    "playsInline": True,
                    "muted": True,
                    "style": {"width": "100%", "maxHeight": "140px", "borderRadius": "6px"}
                }
            )
            camera_active = bool(proctor_ctx.state.playing)
    elif not WEBRTC_AVAILABLE and not all_completed:
        st.warning("⚠️ Proctoring library (`streamlit-webrtc`) is not installed. Add `streamlit-webrtc`, `av`, and `Pillow` to `requirements.txt`.")

    # Track mid-exam camera drops
    if camera_active:
        st.session_state[f"cam_was_on_{current_user}"] = True
    elif st.session_state.get(f"cam_was_on_{current_user}", False) and not all_completed:
        with global_data["proctor_lock"]:
            global_data["proctor_cam_alerts"][current_user] += 1
        st.session_state[f"cam_was_on_{current_user}"] = False

    # ----------------- DASHBOARD OVERVIEW & TIME ANALYSIS -----------------
    if global_data["completed_basic"][current_user] or global_data["completed_adv"][current_user] or global_data["completed_ca"][current_user]:
        st.markdown(f"<h3 style='color:#1e293b; margin-bottom: 15px;'>Candidate Analytics: {current_user}</h3>", unsafe_allow_html=True)

        b_score = global_data["marks"][current_user] if global_data["completed_basic"][current_user] else 0
        a_score = global_data["adv_marks"][current_user] if global_data["completed_adv"][current_user] else 0
        ca_score = global_data["ca_marks"][current_user] if global_data["completed_ca"][current_user] else 0.0

        total_score = round(b_score + a_score + ca_score, 2)
        total_wrong = len(global_data["mistakes"][current_user])

        score_html = f"""<div style="display: flex; gap: 20px; margin-bottom: 20px;">
        <div style="background: linear-gradient(135deg, #10b981 0%, #059669 100%); padding: 15px; border-radius: 8px; color: white; flex: 1; text-align: center;">
        <h2 style="margin: 0; font-size: 28px; color: white;">{format_score(total_score)}</h2>
        <p style="margin: 0; font-size: 14px;">Total Net Score (CA: -0.25/wrong)</p>
        </div>
        <div style="background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%); padding: 15px; border-radius: 8px; color: white; flex: 1; text-align: center;">
        <h2 style="margin: 0; font-size: 28px; color: white;">{total_wrong}</h2>
        <p style="margin: 0; font-size: 14px;">Total Wrong / Unanswered</p>
        </div>
        </div>"""
        st.markdown(score_html, unsafe_allow_html=True)

        st.markdown("#### Detailed Time & Submission Report")
        time_cols = st.columns(4)

        b_time = format_time_str(global_data["time_taken"]["basic"][current_user]) if global_data["completed_basic"][current_user] else "Not Attempted"
        b_stamp = global_data["submit_timestamps"]["basic"][current_user]
        with time_cols[0]:
            st.markdown(f'<div class="time-card"><b>Basic Section</b><br><span style="color:#3b5998; font-size:18px; font-weight:bold;">{b_time}</span><br><span style="font-size:11px; color:#666;">{b_stamp}</span></div>', unsafe_allow_html=True)

        a_time = format_time_str(global_data["time_taken"]["advanced"][current_user]) if global_data["completed_adv"][current_user] else "Not Attempted"
        a_stamp = global_data["submit_timestamps"]["advanced"][current_user]
        with time_cols[1]:
            st.markdown(f'<div class="time-card"><b>Advanced Section</b><br><span style="color:#3b5998; font-size:18px; font-weight:bold;">{a_time}</span><br><span style="font-size:11px; color:#666;">{a_stamp}</span></div>', unsafe_allow_html=True)

        c_time = format_time_str(global_data["time_taken"]["ca"][current_user]) if global_data["completed_ca"][current_user] else "Not Attempted"
        c_stamp = global_data["submit_timestamps"]["ca"][current_user]
        with time_cols[2]:
            st.markdown(f'<div class="time-card"><b>Current Affairs</b><br><span style="color:#3b5998; font-size:18px; font-weight:bold;">{c_time}</span><br><span style="font-size:11px; color:#666;">{c_stamp}</span></div>', unsafe_allow_html=True)

        t_seconds = global_data["time_taken"]["basic"][current_user] + global_data["time_taken"]["advanced"][current_user] + global_data["time_taken"]["ca"][current_user]
        t_time_str = format_time_str(t_seconds) if t_seconds > 0 else "0m 0s"
        with time_cols[3]:
            st.markdown(f'<div class="time-card" style="border: 2px solid #10b981; background: #ecfdf5;"><b>Total Exam Time</b><br><span style="color:#047857; font-size:20px; font-weight:900;">{t_time_str}</span><br><span style="font-size:11px; color:#047857;">Cumulative Duration</span></div>', unsafe_allow_html=True)

        st.markdown("<hr>", unsafe_allow_html=True)

    # ----------------- TIMER DURATIONS -----------------
    phase_keys = {
        "Basic Test": ("basic", "Section: Basic Test", "marks", "completed_basic", 720),           # 12 min
        "Advanced Test": ("advanced", "Section: Advanced Test", "adv_marks", "completed_adv", 720), # 12 min
        "Current Affairs": ("ca", "Section: Current Affairs", "ca_marks", "completed_ca", 900),     # 15 min
    }

    phase_id, header_title, score_key, completion_key, test_duration = phase_keys[test_phase]
    questions = get_student_questions(current_user, phase_id)

    # ----------------- SUBMITTED RESPONSE SHEET -----------------
    if global_data[completion_key][current_user]:
        with global_data["proctor_lock"]:
            global_data["proctor_active_phase"][current_user] = f"Reviewing {test_phase}"

        st.success(f"You have successfully submitted the {test_phase}.")
        time_t = global_data["time_taken"][phase_id][current_user]
        submit_stamp = global_data["submit_timestamps"][phase_id][current_user]
        section_score = format_score(global_data[score_key][current_user])
        m, s = divmod(time_t, 60)
        neg_note = " (includes -0.25 per wrong answer)" if phase_id == "ca" else ""
        st.info(f"🏆 **Score:** {section_score}{neg_note} | ⏱️ **Duration:** {m}m {s}s | 📅 **Submitted:** {submit_stamp}")

        submitted_ans_map = global_data["submitted_answers"][phase_id][current_user]
        correct_cnt = 0
        wrong_cnt = 0
        unanswered_cnt = 0
        for i, q_data in enumerate(questions):
            u_ans = submitted_ans_map.get(i, "TIMEOUT")
            if u_ans == q_data["correct"]:
                correct_cnt += 1
            elif u_ans == "TIMEOUT":
                unanswered_cnt += 1
            else:
                wrong_cnt += 1

        stat_c1, stat_c2, stat_c3, stat_c4 = st.columns(4)
        stat_c1.markdown(
            f'<div class="time-card"><b>Total Questions</b><br><span style="font-size:18px; font-weight:bold; color:#1e293b;">{len(questions)}</span></div>',
            unsafe_allow_html=True
        )
        stat_c2.markdown(
            f'<div class="time-card" style="border-left:4px solid #10b981;"><b>Correct</b><br><span style="font-size:18px; font-weight:bold; color:#059669;">{correct_cnt}</span></div>',
            unsafe_allow_html=True
        )
        stat_c3.markdown(
            f'<div class="time-card" style="border-left:4px solid #ef4444;"><b>Wrong</b><br><span style="font-size:18px; font-weight:bold; color:#dc2626;">{wrong_cnt}</span></div>',
            unsafe_allow_html=True
        )
        stat_c4.markdown(
            f'<div class="time-card" style="border-left:4px solid #f59e0b;"><b>Unanswered</b><br><span style="font-size:18px; font-weight:bold; color:#d97706;">{unanswered_cnt}</span></div>',
            unsafe_allow_html=True
        )

        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader(f"📝 {test_phase} — Your Response Sheet")
        review_filter = st.radio(
            "Filter Responses:",
            ["All Questions", "Correct Only", "Wrong Only", "Unanswered Only"],
            horizontal=True,
            key=f"review_filter_{phase_id}_{current_user}"
        )

        shown_count = 0
        for i, q_data in enumerate(questions):
            user_ans = submitted_ans_map.get(i, "TIMEOUT")
            correct_ans = q_data["correct"]

            if user_ans == correct_ans:
                status = "correct"
            elif user_ans == "TIMEOUT":
                status = "unanswered"
            else:
                status = "wrong"

            if review_filter == "Correct Only" and status != "correct":
                continue
            if review_filter == "Wrong Only" and status != "wrong":
                continue
            if review_filter == "Unanswered Only" and status != "unanswered":
                continue

            shown_count += 1
            border_color = {"correct": "#10b981", "wrong": "#ef4444", "unanswered": "#f59e0b"}[status]

            if status == "correct":
                marks_badge = "<span style='color:#059669; font-weight:bold;'>+1 Mark ✔️</span>"
                your_resp_html = f"<div style='color:#059669; font-weight:600;'>Your Response: {format_question_html(user_ans)} (Correct)</div>"
            elif status == "unanswered":
                marks_badge = "<span style='color:#d97706; font-weight:bold;'>0 Marks ⏱️</span>"
                your_resp_html = "<div style='color:#d97706; font-weight:600;'>Your Response: Not Attempted</div>"
            else:
                penalty_txt = "-0.25 Marks ❌" if phase_id == "ca" else "0 Marks ❌"
                marks_badge = f"<span style='color:#dc2626; font-weight:bold;'>{penalty_txt}</span>"
                your_resp_html = f"<div style='color:#dc2626; font-weight:600;'>Your Response: {format_question_html(user_ans)} (Wrong)</div>"

            exp_html = ""
            if q_data.get("exp"):
                exp_html = (
                    f"<div style='margin-top:10px; padding:10px 12px; background:#eff6ff; "
                    f"border-left:3px solid #3b82f6; border-radius:4px; color:#1e3a8a; font-size:14px;'>"
                    f"<b>Explanation:</b> {format_question_html(q_data['exp'])}</div>"
                )

            card_html = f"""
            <div class="review-card" style="border-left: 5px solid {border_color};">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="font-weight:bold; color:#3b5998; font-size:14px;">Question {i + 1} of {len(questions)}</span>
                    {marks_badge}
                </div>
                <div style="color:#111111; font-size:15px; font-weight:600; line-height:1.6; margin-bottom:10px;">
                    {format_question_html(q_data['q'])}
                </div>
                {your_resp_html}
                <div style="color:#047857; font-weight:600; margin-top:4px;">Correct Answer: {format_question_html(correct_ans)}</div>
                {exp_html}
            </div>
            """
            st.markdown(card_html, unsafe_allow_html=True)

        if shown_count == 0:
            st.info(f"No questions found under **{review_filter}**.")

    elif phase_id == "advanced" and not global_data["completed_basic"][current_user]:
        st.warning("⚠️ You must submit the Basic Test before accessing this section.")

    elif phase_id == "ca" and not global_data["completed_adv"][current_user]:
        st.warning("⚠️ You must submit the Advanced Test before accessing this section.")

    elif WEBRTC_AVAILABLE and global_data["enforce_camera"] and not camera_active:
        with global_data["proctor_lock"]:
            global_data["proctor_active_phase"][current_user] = f"Waiting for Camera ({test_phase})"
        st.error(
            "📹 **Camera Proctoring Required:** Click **START** on the camera box above and grant browser camera permission "
            "to unlock the exam questions. Keep your camera turned ON until you submit."
        )

    else:
        with global_data["proctor_lock"]:
            global_data["proctor_active_phase"][current_user] = f"Taking {test_phase}"

        # Main Exam Layout Split
        col_main, col_panel = st.columns([7.5, 2.5], gap="large")

        # Initialize User State for this specific phase
        if f"{phase_id}_idx_{current_user}" not in st.session_state:
            st.session_state[f"{phase_id}_idx_{current_user}"] = 0
            st.session_state[f"{phase_id}_ans_{current_user}"] = {}
            st.session_state[f"{phase_id}_qstatus_{current_user}"] = {}

        idx = st.session_state[f"{phase_id}_idx_{current_user}"]
        if idx >= len(questions):
            idx = 0
            st.session_state[f"{phase_id}_idx_{current_user}"] = 0

        if st.session_state[f"{phase_id}_qstatus_{current_user}"].get(idx) is None:
            st.session_state[f"{phase_id}_qstatus_{current_user}"][idx] = "not_answered"

        # RIGHT PANEL: Timer, Profile, Palette
        with col_panel:
            st.markdown('<div class="right-panel">', unsafe_allow_html=True)

            # 1. Timer
            if f"{phase_id}_start_time_{current_user}" not in st.session_state:
                st.session_state[f"{phase_id}_start_time_{current_user}"] = time.time()
            elapsed = int(time.time() - st.session_state[f"{phase_id}_start_time_{current_user}"])
            time_left = max(0, test_duration - elapsed)

            if time_left <= 0:
                submit_test(phase_id, current_user, questions, test_phase, score_key, completion_key)
                st.rerun()
            else:
                render_compact_timer(time_left, phase_id)

                if st.button("ForceAutoSubmit", key=f"auto_submit_{phase_id}"):
                    submit_test(phase_id, current_user, questions, test_phase, score_key, completion_key)
                    st.rerun()
                st.markdown(f"""<style>div:has(button[key="auto_submit_{phase_id}"]) {{ display: none; }}</style>""", unsafe_allow_html=True)

            # 2. Candidate Info
            st.markdown(f"""
            <div style="text-align: center; margin-bottom: 20px;">
                <div style="background-color:#ccc; height:60px; width:60px; border-radius:30px; display:inline-block; margin-bottom:5px;">👤</div>
                <div style="font-weight:bold;">{current_user}</div>
            </div>
            """, unsafe_allow_html=True)

            # 3. Legend
            st.markdown("""
            <div style="font-size: 11px; margin-bottom: 10px;">
                <b>Legend:</b><br>
                🟢 Answered &nbsp; 🔴 Not Answered<br>
                🟣 Marked &nbsp;&nbsp;&nbsp; ⚪ Not Visited
            </div>
            """, unsafe_allow_html=True)

            # 4. Question Palette Grid
            st.write("**Question Palette:**")
            grid_cols = st.columns(5)
            for i in range(len(questions)):
                q_stat = st.session_state[f"{phase_id}_qstatus_{current_user}"].get(i, "not_visited")
                color_emoji = {"answered": "🟢", "not_answered": "🔴", "marked": "🟣", "not_visited": "⚪"}[q_stat]

                with grid_cols[i % 5]:
                    if st.button(f"{color_emoji}\n{i+1}", key=f"nav_{phase_id}_{i}"):
                        st.session_state[f"{phase_id}_idx_{current_user}"] = i
                        st.rerun()

            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Submit Section", type="primary", use_container_width=True):
                submit_test(phase_id, current_user, questions, test_phase, score_key, completion_key)
                st.rerun()

            st.markdown('</div>', unsafe_allow_html=True)

        # MAIN CONTENT AREA: Question & Options
        with col_main:
            if idx < len(questions):
                q_data = questions[idx]
                neg_badge = " | <span style='color:#dc2626;'>Negative Marking: -0.25</span>" if phase_id == "ca" else ""

                st.markdown(
                    f'<div class="section-header">Question Type : Multiple Choice Question | Question No. {idx + 1} of {len(questions)}{neg_badge}</div>',
                    unsafe_allow_html=True
                )

                st.markdown(
                    f"<div class='question-area'>{format_question_html(q_data['q'])}</div>",
                    unsafe_allow_html=True
                )

                saved_ans = st.session_state[f"{phase_id}_ans_{current_user}"].get(idx)
                try:
                    default_idx = q_data['options'].index(saved_ans) if saved_ans else None
                except ValueError:
                    default_idx = None

                selected_ans = st.radio("Select an option:", q_data['options'], index=default_idx, key=f"radio_{phase_id}_{idx}", label_visibility="collapsed")

                st.markdown("<br><hr>", unsafe_allow_html=True)

                btn_col1, btn_col2, btn_col3, btn_col4 = st.columns([1.5, 1.5, 2, 1.5])

                with btn_col1:
                    if st.button("Mark for Review & Next"):
                        if selected_ans:
                            st.session_state[f"{phase_id}_ans_{current_user}"][idx] = selected_ans
                        st.session_state[f"{phase_id}_qstatus_{current_user}"][idx] = "marked"
                        if idx < len(questions) - 1:
                            st.session_state[f"{phase_id}_idx_{current_user}"] += 1
                        st.rerun()

                with btn_col2:
                    if st.button("Clear Response"):
                        if idx in st.session_state[f"{phase_id}_ans_{current_user}"]:
                            del st.session_state[f"{phase_id}_ans_{current_user}"][idx]
                        st.session_state[f"{phase_id}_qstatus_{current_user}"][idx] = "not_answered"
                        st.rerun()

                with btn_col4:
                    if st.button("Save & Next"):
                        if selected_ans:
                            st.session_state[f"{phase_id}_ans_{current_user}"][idx] = selected_ans
                            st.session_state[f"{phase_id}_qstatus_{current_user}"][idx] = "answered"
                        else:
                            st.session_state[f"{phase_id}_qstatus_{current_user}"][idx] = "not_answered"

                        if idx < len(questions) - 1:
                            st.session_state[f"{phase_id}_idx_{current_user}"] += 1
                        st.rerun()
