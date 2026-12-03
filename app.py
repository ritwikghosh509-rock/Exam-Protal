import streamlit as st
import streamlit.components.v1 as components
import os
import re
import time
import html

# Try importing pypdf for direct PDF reading
try:
    from pypdf import PdfReader
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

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
CREDENTIALS = {
    "Rajat": "Rajat4",
    "Manab": "Manab6",
    "Subho": "Subho1",
    "Srijani": "Srijani7"
}
ADMIN_PASSWORD = "Admin123"

# ----------------- INDIVIDUAL FILE MAPPINGS -----------------
PDF_MAPPING_BASIC = {
    "Rajat": ["Basics_02-12.pdf"],
    "Manab": ["Basics_02-12.pdf"],
    "Subho": ["Basics_02-12.pdf"],
    "Srijani": ["Basics_02-12.pdf"]
}

PDF_MAPPING_ADVANCED = {
    "Rajat": ["Advance_02-12.pdf"],
    "Manab": ["Advance_02-12.pdf"],
    "Subho": ["Advance_02-12.pdf"],
    "Srijani": ["Advance_02-12.pdf"]
}

PDF_MAPPING_CA = {
    "Rajat": ["CA_02-12.pdf"],
    "Manab": ["CA_02-12.pdf"],
    "Subho": ["CA_02-12.pdf"],
    "Srijani": ["CA_02-12.pdf"]
}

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

        # Truncate any trailing Quick-Reference Answer Key summary table (e.g. CA_02-12.pdf pages 12-13)
        full_text = re.sub(r'(?im)^[ \t]*Quick-Reference Answer Key[\s\S]*$', '', full_text)

        # Split strictly on question markers at line starts (e.g. Q1., Q12., QUESTION 1)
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

            # Strip ONLY standalone all-caps analytical format banners (never touch real questions)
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

            # 1. Capture Correct Answer letter
            ans_match = re.search(r'(?i)\b(?:Correct[ \t]+)?Answer[ \t]*[\:\-][ \t]*([\(]?[A-Da-d][\)\.]?)', block)
            correct_letter = re.sub(r'[\(\)\.]', '', ans_match.group(1)).upper() if ans_match else ""

            # 2. Capture Explanation / Why It's Tricky / Why Important & Tricky
            exp_match = re.search(
                r'(?i)(?:(?:Detailed[ \t]+)?Explanation|Why[ \t]+(?:it[\'\’]s[ \t]+tricky|Important(?:[ \t]*&[ \t]*Tricky)?))[ \t]*[\:\-][ \t]*(.*)',
                block,
                re.DOTALL
            )
            explanation = exp_match.group(1).strip() if exp_match else ""

            # 3. Clean block to isolate Question & Options
            q_and_opts = block

            # Remove Explanation / Why It's Tricky / Why Important & Tricky completely
            q_and_opts = re.sub(
                r'(?i)(?:(?:Detailed[ \t]+)?Explanation|Why[ \t]+(?:it[\'\’]s[ \t]+(?:tricky|important)|Important(?:[ \t]*&[ \t]*Tricky)?))[ \t]*[\:\-][\s\S]*',
                '',
                q_and_opts
            )

            # Remove ONLY the Answer line (preserves 2-column options if any sit below it)
            q_and_opts = re.sub(r'(?im)^[ \t]*(?:Correct[ \t]+)?Answer[ \t]*[\:\-][^\n]*', '', q_and_opts)

            # Strip footers, inline shift tags, and "Asked in:" / exam source lines
            q_and_opts = re.sub(r'(?im)^.*Page[ \t]+\d+[ \t]+of[ \t]+\d+.*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)^.*40 Tricky MCQs.*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]*Asked[ \t]+in[ \t]*[\:\-].*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]*RRB NTPC\b.*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]*[\-\s]*Exam(?:[ \t]+Source|[ \t]+Shift)?[ \t]*[\:\-].*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)^[ \t]*Topic[ \t]*[\:\-].*$', '', q_and_opts)

            # Strip standalone or right-aligned category/repetitive badges
            badge_names = (
                r'Revolt of 1857|Tribal Uprisings|Peasant Uprisings|Socio-Religious Reforms|'
                r'Indian National Congress|Bihar State PYQ|Odisha State PYQ|'
                r'(?:Highly[ \t]+)?Repetitive[ \t]*\([^\n]*|often paired with [^\n]*\)'
            )
            q_and_opts = re.sub(r'(?im)^[ \t]*(?:' + badge_names + r')[ \t]*$', '', q_and_opts)
            q_and_opts = re.sub(r'(?im)[ \t]{2,}(?:' + badge_names + r')[ \t]*$', '', q_and_opts)

            # Rescue corrupted Option C glyphs (e.g. "☐) Lord Ripon") and strip stray boxes
            q_and_opts = re.sub(r'(?m)(^|[ \t]+)[\u25a0-\u25ff\u2610☐□]\)[ \t]+', r'\1C) ', q_and_opts)
            q_and_opts = re.sub(r'(?m)^[ \t]*[\u25a0-\u25ff\u2610☐□][ \t]*$', '', q_and_opts)

            # Strict uppercase option markers: A), B), C), D) or (A), (B), (C), (D)
            marker_pattern = r'(\([A-D]\)|[A-D]\))'

            # Split 2-column options sitting on the same horizontal row onto separate lines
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

                    # Clean trailing footers / next-section titles from explanation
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
    s: [{"q": "Q1. Could not parse PDF. Ensure correct formatting.", "options": ["OK"], "correct": "OK", "exp": "", "topic": "Error"}] for s in CREDENTIALS.keys()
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
        # Enforce strict serial-wise numbering (Q1., Q2., ..., QN.) across all parts/PDFs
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
        "marks": {"Rajat": 0, "Manab": 0, "Subho": 0, "Srijani": 0},
        "adv_marks": {"Rajat": 0, "Manab": 0, "Subho": 0, "Srijani": 0},
        "ca_marks": {"Rajat": 0.0, "Manab": 0.0, "Subho": 0.0, "Srijani": 0.0},
        
        "time_taken": {
            "basic": {"Rajat": 0, "Manab": 0, "Subho": 0, "Srijani": 0},
            "advanced": {"Rajat": 0, "Manab": 0, "Subho": 0, "Srijani": 0},
            "ca": {"Rajat": 0, "Manab": 0, "Subho": 0, "Srijani": 0}
        },
        
        "submit_timestamps": {
            "basic": {"Rajat": "-", "Manab": "-", "Subho": "-", "Srijani": "-"},
            "advanced": {"Rajat": "-", "Manab": "-", "Subho": "-", "Srijani": "-"},
            "ca": {"Rajat": "-", "Manab": "-", "Subho": "-", "Srijani": "-"}
        },
        
        "completed_basic": {"Rajat": False, "Manab": False, "Subho": False, "Srijani": False},
        "completed_adv": {"Rajat": False, "Manab": False, "Subho": False, "Srijani": False},
        "completed_ca": {"Rajat": False, "Manab": False, "Subho": False, "Srijani": False},
        "mistakes": {"Rajat": [], "Manab": [], "Subho": [], "Srijani": []},
        "submitted_answers": {
            "basic": {"Rajat": {}, "Manab": {}, "Subho": {}, "Srijani": {}},
            "advanced": {"Rajat": {}, "Manab": {}, "Subho": {}, "Srijani": {}},
            "ca": {"Rajat": {}, "Manab": {}, "Subho": {}, "Srijani": {}}
        }
    }

global_data = get_global_data()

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
            # Apply -0.25 negative marking ONLY for attempted wrong answers in Current Affairs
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
        selected_user = st.selectbox("Candidate ID / Name", ["Rajat", "Manab", "Subho", "Srijani"])
        password = st.text_input("Password", type="password")
        if st.button("Login", type="primary", use_container_width=True):
            if password == CREDENTIALS[selected_user]:
                st.session_state.logged_in = True
                st.session_state.current_user = selected_user
                st.session_state.is_admin = False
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
    st.header("📊 Admin Dashboard")
    
    col_out1, col_out2 = st.columns([8, 2])
    with col_out2:
        if st.button("Logout Dashboard", use_container_width=True):
            st.session_state.logged_in = False
            st.rerun()
            
    st.markdown("---")
    
    # ----------------- PROMINENT ENTIRE DATA RESET -----------------
    st.markdown("<h3 style='color: #dc2626;'>⚠️ System Data Reset</h3>", unsafe_allow_html=True)
    st.write("Use the controls below to wipe individual student scores or factory-reset the entire application.")
    
    reset_col1, reset_col2 = st.columns(2)
    with reset_col1:
        st.markdown("**Reset Individual Candidate**")
        reset_student = st.selectbox("Select Candidate:", ["Rajat", "Manab", "Subho", "Srijani"], label_visibility="collapsed")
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
            st.success(f"Wiped all records for {reset_student}.")
            time.sleep(1)
            st.rerun()
            
    with reset_col2:
        st.markdown("**Master System Reset**")
        st.warning("This will permanently delete all student scores, time records, and answers.")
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
    students = ["Rajat", "Manab", "Subho", "Srijani"]
    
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
    
    for s in students:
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
            st.session_state.logged_in = False
            st.session_state.current_user = None
            st.rerun()
            
    st.markdown('<hr style="margin-top: 0px; margin-bottom: 15px;">', unsafe_allow_html=True)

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
        
        # Detailed Time Breakdown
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
        "Basic Test": ("basic", "Section: Basic Test", "marks", "completed_basic", 420),           # 7 min
        "Advanced Test": ("advanced", "Section: Advanced Test", "adv_marks", "completed_adv", 660), # 11 min
        "Current Affairs": ("ca", "Section: Current Affairs", "ca_marks", "completed_ca", 1080),     # 18 min
    }
    
    phase_id, header_title, score_key, completion_key, test_duration = phase_keys[test_phase]
    questions = get_student_questions(current_user, phase_id)
    
    # ----------------- SUBMITTED RESPONSE SHEET (UPDATED) -----------------
    if global_data[completion_key][current_user]:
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

    else:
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
        
        # Mark current question as 'not_answered' if not visited yet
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
                
                # Auto submit hidden button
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
                
                # Fetch currently saved answer
                saved_ans = st.session_state[f"{phase_id}_ans_{current_user}"].get(idx)
                try:
                    default_idx = q_data['options'].index(saved_ans) if saved_ans else None
                except ValueError:
                    default_idx = None

                # Display Radio
                selected_ans = st.radio("Select an option:", q_data['options'], index=default_idx, key=f"radio_{phase_id}_{idx}", label_visibility="collapsed")
                
                st.markdown("<br><hr>", unsafe_allow_html=True)
                
                # Action Buttons (TCS Style)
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
