"""Additional local-study tools for StudyMate AI Intelligent Learning Platform."""
from __future__ import annotations
import hashlib
import hmac
import io
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from html import escape
import pandas as pd

ROOT = Path(__file__).resolve().parent
DB = ROOT / ".studymate" / "learning_progress.sqlite3"
PBKDF_ROUNDS = 600_000
EXTRA_TOOLS = [
    ("🎙️", "Voice Tutor", "Ask aloud or type, then listen to a source-based answer."),
    ("📷", "Image to Answer", "Extract text from a study image and retrieve matching answers."),
    ("📝", "Question Paper Generator", "Build a practice paper by subject, study unit and marks."),
    ("🎤", "Viva Preparation", "Practice oral exam questions and compare your own answer."),
    ("🧠", "Mind Map", "Turn a subject and selected concepts into a visual map."),
    ("🧭", "Personal Roadmap", "Prioritize topics using quiz mistakes and available study days."),
    ("⏱️", "Focus Timer", "Use optional study and break timers."),
    ("📆", "Exam & Revision", "Keep exam dates and spaced revision reminders."),
    ("🔖", "Bookmarks", "Save important questions for later."),
    ("📋", "Mock Test", "Take a practice test with optional time limit and review answers."),
    ("📑", "Previous Papers", "Practice from your own authorized past papers."),
    ("📊", "Progress Report", "Export a PDF summary of your own study activity."),
    ("⚙️", "Account & Settings", "Register, sign in, manage study preferences and delete saved data."),
    ("💬", "Feedback", "Share project feedback without personal information."),
    ("🛠️", "Admin Workspace", "Authorized owner can manage additional study questions and feedback."),
    ("🔬", "Model Evaluation", "Inspect real test metrics, retrieval checks and dataset distribution."),
]
EXTRA_GROUPS = [
    ("AI study lab", ["Voice Tutor", "Image to Answer", "Mind Map"]),
    ("Exam preparation", ["Question Paper Generator", "Mock Test", "Viva Preparation", "Previous Papers"]),
    ("Study organization", ["Personal Roadmap", "Focus Timer", "Exam & Revision", "Bookmarks", "Progress Report"]),
    ("Settings & evaluation", ["Account & Settings", "Feedback", "Admin Workspace", "Model Evaluation"]),
]
EXTRA_ICONS = dict(zip([n for _, n, _ in EXTRA_TOOLS], [
    ":material/mic:", ":material/document_scanner:", ":material/quiz:", ":material/record_voice_over:",
    ":material/account_tree:", ":material/route:", ":material/timer:", ":material/event:",
    ":material/bookmark:", ":material/fact_check:", ":material/history_edu:", ":material/picture_as_pdf:",
    ":material/settings:", ":material/feedback:", ":material/admin_panel_settings:", ":material/science:",
]))
SAVED_DEFAULTS = {"case_progress":{}, "units":{}, "lab_done":[], "bookmarks": [], "exams": [], "reviews": {}, "settings": {"theme": "Light", "semester": "Not set", "semester_subjects": []}, "focus_sessions": []}

def fresh_extra():
    return json.loads(json.dumps(SAVED_DEFAULTS))

def extra_state(st):
    if "extra_progress" not in st.session_state:
        st.session_state.extra_progress = fresh_extra()
    return st.session_state.extra_progress

def snapshot(st):
    return json.loads(json.dumps(extra_state(st), ensure_ascii=False))

def apply(st, progress):
    default = fresh_extra()
    incoming = progress.get("extra", {})
    for key in default:
        if key in incoming and isinstance(incoming[key], type(default[key])):
            default[key] = incoming[key]
    st.session_state.extra_progress = default

def connect(path=DB):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=10)
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS profiles(code_hash TEXT PRIMARY KEY,progress TEXT NOT NULL,updated TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS accounts(username TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL, profile_key TEXT UNIQUE NOT NULL REFERENCES profiles(code_hash));
    CREATE TABLE IF NOT EXISTS login_attempts(username TEXT PRIMARY KEY, attempts INTEGER NOT NULL, updated REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS extra_questions(id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, UNIQUE(subject,question));
    CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, rating INTEGER NOT NULL, message TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS owner_admin(id INTEGER PRIMARY KEY CHECK(id=1), salt TEXT NOT NULL, password_hash TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS owner_attempts(id INTEGER PRIMARY KEY CHECK(id=1), attempts INTEGER NOT NULL, updated REAL NOT NULL);
    """)
    c.commit()
    return c

def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF_ROUNDS).hex()

def user_key(name):
    return name.strip().lower()

def register(name, password, progress, path=DB):
    name = user_key(name)
    if not re.fullmatch(r"[a-z0-9_]{3,24}", name):
        raise ValueError("Username: 3–24 letters, digits or underscores.")
    if not 12 <= len(password) <= 128:
        raise ValueError("Choose a password of 12–128 characters.")
    salt = secrets.token_hex(16)
    key = secrets.token_hex(32)
    with closing(connect(path)) as c, c:
        if c.execute("SELECT 1 FROM accounts WHERE username=?", (name,)).fetchone():
            raise ValueError("That username is not available.")
        c.execute("INSERT INTO profiles VALUES(?,?,?)", (key, json.dumps(progress,ensure_ascii=False), datetime.now().isoformat()))
        c.execute("INSERT INTO accounts VALUES(?,?,?,?)", (name,salt,derive(password,salt),key))
    return key

def authenticate(name, password, path=DB):
    name = user_key(name)
    if not re.fullmatch(r"[a-z0-9_]{3,24}",name) or not 1 <= len(password) <= 128:
        return None
    now = time.time()
    with closing(connect(path)) as c, c:
        attempt = c.execute("SELECT attempts,updated FROM login_attempts WHERE username=?", (name,)).fetchone()
        if attempt and attempt[0] >= 5 and now-attempt[1] < 60:
            return None
        row = c.execute("SELECT a.salt,a.password_hash,a.profile_key,p.progress FROM accounts a JOIN profiles p ON a.profile_key=p.code_hash WHERE a.username=?", (name,)).fetchone()
        check = derive(password, row[0] if row else "0"*32)
        if row and hmac.compare_digest(check,row[1]):
            c.execute("DELETE FROM login_attempts WHERE username=?", (name,))
            return row[2],json.loads(row[3])
        count = attempt[0]+1 if attempt and now-attempt[1] < 60 else 1
        c.execute("DELETE FROM login_attempts WHERE updated < ?", (now-3600,))
        c.execute("INSERT INTO login_attempts VALUES(?,?,?) ON CONFLICT(username) DO UPDATE SET attempts=excluded.attempts,updated=excluded.updated", (name,count,now))
    return None

def delete_account(name, password, path=DB):
    result = authenticate(name, password, path)
    if result is None:
        return False
    key = result[0]
    with closing(connect(path)) as c, c:
        c.execute("DELETE FROM feedback WHERE owner=?",(key,))
        c.execute("DELETE FROM accounts WHERE username=? AND profile_key=?",(user_key(name),key))
        c.execute("DELETE FROM profiles WHERE code_hash=?",(key,))
    return True

def delete_legacy(key,path=DB):
    with closing(connect(path)) as c,c:
        if c.execute("SELECT 1 FROM accounts WHERE profile_key=?",(key,)).fetchone():
            return False
        c.execute("DELETE FROM feedback WHERE owner=?",(key,))
        c.execute("DELETE FROM profiles WHERE code_hash=?",(key,))
    return True

def owner_configured(path=DB):
    env=os.environ.get("STUDYMATE_ADMIN_PASSWORD","")
    if 16<=len(env)<=128:return True
    if not Path(path).exists():return False
    with closing(connect(path)) as c:
        return c.execute("SELECT 1 FROM owner_admin WHERE id=1").fetchone() is not None

def set_owner_password(password, path=DB, reset=False):
    if not 16<=len(password)<=128:raise ValueError("Choose a private password of 16-128 characters.")
    salt=secrets.token_hex(16)
    with closing(connect(path)) as c,c:
        existing=c.execute("SELECT 1 FROM owner_admin WHERE id=1").fetchone()
        if existing and not reset:raise ValueError("Owner password already exists.")
        c.execute("INSERT INTO owner_admin VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET salt=excluded.salt,password_hash=excluded.password_hash",(salt,derive(password,salt)))
        c.execute("DELETE FROM owner_attempts")

def verify_owner_password(password,path=DB):
    if not 1<=len(password)<=128:return False
    now=time.time()
    env=os.environ.get("STUDYMATE_ADMIN_PASSWORD","")
    with closing(connect(path)) as c,c:
        attempt=c.execute("SELECT attempts,updated FROM owner_attempts WHERE id=1").fetchone()
        if attempt and attempt[0]>=5 and now-attempt[1]<60:return False
        row=c.execute("SELECT salt,password_hash FROM owner_admin WHERE id=1").fetchone()
        ok=(16<=len(env)<=128 and hmac.compare_digest(password.encode(),env.encode())) or (row is not None and hmac.compare_digest(derive(password,row[0]),row[1]))
        if ok:
            c.execute("DELETE FROM owner_attempts");return True
        attempts=attempt[0]+1 if attempt and now-attempt[1]<60 else 1
        c.execute("INSERT INTO owner_attempts VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET attempts=excluded.attempts,updated=excluded.updated",(attempts,now))
        return False

def merged_data(data,path=DB):
    if not Path(path).exists():
        return data
    try:
        with closing(connect(path)) as c:
            custom = pd.read_sql_query("SELECT subject,question,answer FROM extra_questions ORDER BY id",c)
        custom=custom.assign(kind="Owner-added concept",family="Concept Q&A",difficulty="Concept",explanation="")
        return pd.concat([data,custom],ignore_index=True).drop_duplicates(["subject","question"],keep="first").reset_index(drop=True).fillna("")
    except (OSError,sqlite3.Error):
        return data

def reset_session(st, core, progress, user=None, key=None):
    # Drop ephemeral inputs, uploaded documents, tests, admin authorization, and guest activity.
    st.session_state.clear()
    core.apply_progress(st,progress)
    if user:
        st.session_state.account_username=user
    if key:
        st.session_state.profile_key=key
    st.session_state.navigation="Account & Settings"

def persist(st,core):
    core.sync_progress(st)

def account_page(st,data,core):
    if st.session_state.get("public_demo"):
        return preferences(st,data,core)
    core.page_header(st,"Account & settings","Save learning progress with a private local account, configure your study workspace.","⚙️")
    username=st.session_state.get("account_username")
    key=st.session_state.get("profile_key")
    st.caption("Local educational account system. Use a made-up username, not your email or full name. Passwords are salted and hashed. For public deployment use HTTPS, durable storage and production authentication.")
    if username:
        st.success(f"Signed in as {username}. Your progress is saved automatically.")
        if st.button("Sign out",key="account_logout"):
            persist(st,core)
            if not st.session_state.get("progress_error"):
                reset_session(st,core,{})
                st.rerun()
        with st.expander("Delete my account and saved data"):
            st.warning("This permanently removes this account, its saved study progress and its linked feedback.")
            with st.form("account_delete",clear_on_submit=True):
                pw=st.text_input("Confirm password",type="password",max_chars=128)
                confirm=st.checkbox("I understand that saved progress will be deleted")
                clicked=st.form_submit_button("Delete account",disabled=False)
            if clicked:
                if confirm and delete_account(username,pw):
                    reset_session(st,core,{})
                    st.rerun()
                else:
                    st.error("Confirmation or password is incorrect. Repeated failed attempts may temporarily lock sign-in.")
    else:
        if key:
            st.info("A legacy recovery-code profile is connected. To use a username/password, register a new account with a copy of your current progress.")
        login,signup=st.columns(2)
        with login,st.container(border=True):
            st.subheader("Sign in")
            with st.form("account_signin",clear_on_submit=True):
                name=st.text_input("Username",max_chars=24)
                pwd=st.text_input("Password",type="password",max_chars=128)
                click=st.form_submit_button("Sign in",type="primary")
            if click:
                result=authenticate(name,pwd)
                if result:
                    reset_session(st,core,result[1],user_key(name),result[0])
                    st.rerun()
                else:
                    st.error("Could not sign in. Check credentials or wait a minute after repeated attempts.")
        with signup,st.container(border=True):
            st.subheader("Create account")
            with st.form("account_signup",clear_on_submit=True):
                new_name=st.text_input("Choose username",max_chars=24)
                new_pwd=st.text_input("Choose password (12+ characters)",type="password",max_chars=128)
                copy=st.text_input("Confirm new password",type="password",max_chars=128)
                signup_clicked=st.form_submit_button("Register")
            if signup_clicked:
                try:
                    if new_pwd!=copy: raise ValueError("Passwords do not match.")
                    progress=core.progress_snapshot(st)
                    new_key=register(new_name,new_pwd,progress)
                    reset_session(st,core,progress,user_key(new_name),new_key)
                    st.rerun()
                except (ValueError,sqlite3.Error,OSError) as exc:
                    st.error(str(exc) if isinstance(exc,ValueError) else "Unable to register on this installation.")
        if key:
            with st.expander("Delete recovery-code profile"):
                confirmed=st.checkbox("Delete this profile permanently",key="legacy_delete_confirm")
                if st.button("Delete recovery-code profile",disabled=not confirmed):
                    if delete_legacy(key):
                        reset_session(st,core,{})
                        st.rerun()
        st.button("Use private recovery code instead",on_click=core.navigate,args=(st,"Study Profile"))
    preferences(st,data,core)
    if not key:
        st.info("Guest progress lasts for this session.")

def preferences(st,data,core):
    st.subheader("Workspace preferences")
    prefs=extra_state(st)["settings"]
    with st.form("workspace_preferences"):
        theme=st.radio("Appearance",["Light","Dark"],index=1 if prefs.get("theme")=="Dark" else 0,horizontal=True)
        semesters=["Not set"]+[f"Semester {n}" for n in range(1,9)]
        semester=st.selectbox("Your semester",semesters,index=semesters.index(prefs.get("semester","Not set")) if prefs.get("semester") in semesters else 0)
        subjects=sorted(data.subject.unique())
        selected=st.multiselect("Subjects in your selected semester (your own syllabus)",subjects,default=[s for s in prefs.get("semester_subjects",[]) if s in subjects])
        saved=st.form_submit_button("Save preferences",type="primary")
    if saved:
        extra_state(st)["settings"]={"theme":theme,"semester":semester,"semester_subjects":selected}
        persist(st,core)
        st.rerun()
    st.caption("No official university syllabus is assumed. Your semester subjects are manually selected.")


DARK_CSS = """<style>
:root{--sm-bg:#112520;--sm-panel:#203c33;--sm-border:#426457;--sm-text:#e6f4eb;--sm-muted:#afd0bf;--sm-accent:#55cbb0;--sm-deep:#0b2019;--sm-cream:#162e27;--sm-mint:#28483d}
[data-testid=stHeader]{background:#112520!important}
[data-testid=stMain] h1,[data-testid=stMain] h2,[data-testid=stMain] h3,[data-testid=stMain] h4,[data-testid=stMain] h5,[data-testid=stMain] [data-testid=stWidgetLabel] p{color:#e6f4eb!important}
[data-testid=stMain] [data-testid=stVerticalBlockBorderWrapper],[data-testid=stMain] [data-testid=stVerticalBlock][style*="border"],[data-testid=stMain] [data-testid=stMetric],[data-testid=stMain] [data-testid=stForm],[data-testid=stMain] [data-testid=stExpander] details,[data-testid=stMain] [data-testid=stChatMessage],[data-testid=stMain] [data-testid=stFileUploaderDropzone],.hub-stats,.hub-score-metrics>div,.hub-empty-state,.db-tool,.hub-action-copy,.pred-group,.st-key-hub_score_report,.st-key-hub_score_actions,.st-key-dashboard_activity,.st-key-hub_revision,[class*="st-key-hub_action_"],.st-key-hub_picker{background:#203c33!important;border-color:#426457!important;color:#e6f4eb!important}
[data-testid=stMain] p,[data-testid=stMain] [data-testid=stCaptionContainer] p,[data-testid=stMain] [data-testid=stMetricLabel] p,[data-testid=stMain] [data-testid=stMetricValue],.hub-stat>span,.hub-stat>small,.hub-stat>strong,.hub-section p,.hub-progress-text,.hub-progress-text span,.pred-help,.hub-score-metrics span,.hub-score-metrics strong,.db-activity-value,.db-section-head span,.hub-action-copy p,.db-tool p,.hub-heading p,.hub-page-heading p,.hub-picker-title,.hub-empty-state strong,.hub-empty-state p{color:#c7e4d4!important}
[data-testid=stMain] [data-baseweb=input],[data-testid=stMain] [data-baseweb=base-input],[data-testid=stMain] [data-baseweb=textarea],[data-testid=stMain] [data-baseweb=select]>div,[data-testid=stMain] [data-testid=stChatInput]{background:#29483e!important;border-color:#537568!important;color:#e6f4eb!important}
[data-testid=stMain] input,[data-testid=stMain] textarea,[data-testid=stMain] [data-baseweb=select] span,[data-testid=stMain] [data-baseweb=select] svg,[data-testid=stMain] [data-testid=stExpander] summary,[data-testid=stMain] [data-testid=stRadio] label,[data-testid=stMain] [data-testid=stCheckbox] label,[data-testid=stMain] [data-testid=stSlider] label{color:#e6f4eb!important}
[data-testid=stMain] button[kind=secondary],[data-testid=stMain] [data-testid=stBaseButton-secondary],[data-testid=stMain] [data-testid=stBaseButton-secondaryFormSubmit]{background:#29483e!important;border-color:#537568!important;color:#e6f4eb!important}
[data-testid=stMain] button[kind=secondary] *,[data-testid=stMain] [data-testid=stBaseButton-secondary] *,[data-testid=stMain] [data-testid=stBaseButton-secondaryFormSubmit] *{color:#e6f4eb!important}
[data-testid=stMain] [data-testid=stAlert] p{color:#22382e!important}
[data-testid=stTabs] [role=tab]{color:#c7e4d4!important}
[data-testid=stTabs] [role=tab][aria-selected=true]{color:#69dfb8!important}
</style>"""

def select_pool(st,data,prefix,allow_all=True):
    prefs=extra_state(st)["settings"]
    units=extra_state(st)["units"]
    if units:
        unit=st.selectbox("Saved syllabus unit",["No unit filter"]+list(units),key=prefix+"_saved_unit")
        if unit in units:
            subject=unit.split(" / ")[1]
            return subject,data[(data.subject==subject)&data.question.isin(units[unit])]
    all_subjects=sorted(data.subject.unique())
    semester=prefs.get("semester","Not set")
    custom=[s for s in prefs.get("semester_subjects",[]) if s in all_subjects]
    level=st.selectbox("Semester filter",["All subjects"]+([semester] if semester!="Not set" and custom else []),key=prefix+"_sem")
    choices=custom if level!="All subjects" else all_subjects
    subject=st.selectbox("Subject",(["All Subjects"] if allow_all else [])+choices,key=prefix+"_subject")
    pool=data[data.subject.isin(choices)] if subject=="All Subjects" else data[data.subject==subject]
    if "kind" in pool and (pool.kind=="Generated practice").any():
        kind=st.selectbox("Question type",["All questions","Concept Q&A","Generated exercises"],key=prefix+"_kind")
        if kind=="Concept Q&A":pool=pool[pool.kind!="Generated practice"]
        if kind=="Generated exercises":
            pool=pool[pool.kind=="Generated practice"]
            family=st.selectbox("Exercise family",["All families"]+sorted(pool.family.unique()),key=prefix+"_family")
            if family!="All families":pool=pool[pool.family==family]
    # The first five 10-question practice units are only approximate groups.
    unit=st.selectbox("Study unit",["All study units","Practice unit 1","Practice unit 2","Practice unit 3","Practice unit 4","Practice unit 5"],key=prefix+"_unit")
    if unit!="All study units":
        number=int(unit[-1])
        pool=pool[pool.groupby("subject").cumcount().floordiv(10).add(1)==number]
    st.caption("Practice units group the question bank in sets of 10 per subject; they are not official syllabus units.")
    return subject,pool

def difficulty_of(question):
    q=question.lower().strip()
    if re.search(r"compare|differentiat|difference|why |how |trade.off|evaluat|advantage|disadvantage|design|apply|explain",q):
        return "Hard" if re.search(r"compare|differentiat|difference|trade.off|evaluat|design|apply",q) else "Medium"
    return "Easy" if re.match(r"what |define|name |list |which |who |state ",q) else "Medium"

def difficulty_pool(pool,level):
    if level=="Mixed":
        return pool
    if "difficulty" in pool:
        ratings=pool["difficulty"].where(pool["difficulty"].isin(["Easy","Medium","Hard"]),pool.question.map(difficulty_of))
        return pool[ratings==level]
    return pool[pool.question.map(difficulty_of)==level]

def build_paper(pool,marks,per_question,seed=None):
    if marks%per_question:
        raise ValueError("Total marks must be divisible by marks per question.")
    count=marks//per_question
    pool=pool.drop_duplicates(["subject","question"])
    if not 1<=count<=len(pool):
        raise ValueError(f"Choose fewer marks: this selection has {len(pool)} unique questions.")
    inds=random.Random(seed).sample(range(len(pool)),count)
    return [pool.iloc[i].to_dict() for i in inds]

def pdf_bytes(title, sections):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    except ImportError:
        from lightweight_pdf import fallback_pdf
        return fallback_pdf(title,sections)
    out=io.BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,rightMargin=46,leftMargin=46,topMargin=46,bottomMargin=46)
    styles=getSampleStyleSheet()
    heading=ParagraphStyle("StudyHeading",parent=styles["Heading2"],textColor=colors.HexColor("#12644e"),spaceBefore=10)
    body=ParagraphStyle("StudyBody",parent=styles["BodyText"],leading=15,spaceAfter=8)
    story=[Paragraph(escape(title),styles["Title"]),Spacer(1,10)]
    for label,content in sections:
        story.append(Paragraph(escape(str(label)),heading))
        for line in str(content).splitlines():
            if line.strip(): story.append(Paragraph(escape(line),body))
    def footer(canvas,doc):
        canvas.saveState(); canvas.setFont("Helvetica",9); canvas.setFillColor(colors.HexColor("#516a62"))
        canvas.drawString(46,28,"StudyMate AI | Learning resource");canvas.drawRightString(A4[0]-46,28,str(doc.page));canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()

def paper_page(st,data,core):
    core.page_header(st,"Question paper generator","Create original practice papers and separate answer keys from the study question bank.","📝")
    with st.container(border=True):
        subject,pool=select_pool(st,data,"paper")
        a,b,c=st.columns(3)
        level=a.selectbox("Difficulty",["Mixed","Easy","Medium","Hard"],key="paper_difficulty")
        marks=b.selectbox("Total marks",[10,20,30,40,50,60,100],index=4)
        per=c.selectbox("Marks per question",[1,2,5],index=2)
        pool=difficulty_pool(pool,level)
        st.caption(f"{len(pool)} matching questions. Difficulty is an approximate wording-based category, not a validated exam rating.")
        generate=st.button("Generate question paper",type="primary")
    if generate:
        try: st.session_state.generated_paper={"items":build_paper(pool,marks,per),"marks":marks,"per":per,"subject":subject,"level":level}
        except ValueError as exc: st.error(str(exc));st.session_state.pop("generated_paper",None)
    p=st.session_state.get("generated_paper")
    if not p:return
    st.subheader(f"{p['subject']} | {p['marks']} marks")
    items=p["items"]
    sections=[("Instructions",f"Answer all {len(items)} questions. Each is worth {p['per']} marks. Difficulty: {p['level']}. Practice paper only.")]
    sections += [(f"Q{i}. ({p['per']} marks)",r["question"]) for i,r in enumerate(items,1)]
    answer_sections=[(f"Q{i}. {r['question']}",r["answer"]+("\n"+r["explanation"] if r.get("explanation") else "")) for i,r in enumerate(items,1)]
    a,b=st.columns(2)
    a.download_button("Download practice paper PDF",pdf_bytes("Practice question paper",sections),"StudyMate_Practice_Paper.pdf","application/pdf")
    b.download_button("Download answer key PDF",pdf_bytes("Practice answer key",answer_sections),"StudyMate_Answer_Key.pdf","application/pdf")
    with st.expander("Text export (keeps all Unicode characters)"):
        st.download_button("Download paper TXT","\n\n".join(label+"\n"+q for label,q in sections),"StudyMate_Practice_Paper.txt","text/plain")
        st.download_button("Download answer key TXT","\n\n".join(label+"\n"+q for label,q in answer_sections),"StudyMate_Answer_Key.txt","text/plain")
    for label,q in sections[1:]:st.write(f"{label} {q}")
    with st.expander("Review model answers"):
        for label,answer in answer_sections:st.write(label);st.write(answer)

def source_answer(st,data,core,query,language="English"):
    row=core.match_question(data,query) if language=="English" else core.match_multilingual(core.load_multilingual(),query,language)
    if row is None:
        st.warning("No reliable matching topic in the study bank. Try a clearer question or the Document Tutor.")
        return None
    value=row[core.LANGUAGE_FIELDS[language][1]]
    with st.container(border=True):
        st.subheader("Related study answer");st.write(value)
        st.caption(f"Source: study bank · {row['subject']} · {row['question']}. Check that the matched question fits your query.")
        if row.get("source_type") not in {"glossary","calculation"}:
            bookmark_button(st,core,row["subject"],row["question"],"source_"+core.topic_id(row["subject"],row["question"]))
    return str(value)

def bookmark_button(st,core,subject,question,key):
    book=extra_state(st)["bookmarks"]
    ident=core.topic_id(subject,question)
    saved=ident in book
    if st.button("Remove bookmark" if saved else "Save bookmark",key=key,icon=":material/bookmark:"):
        if saved:book.remove(ident)
        else:book.append(ident)
        persist(st,core);st.rerun()

def bookmarks_page(st,data,core):
    core.page_header(st,"Saved bookmarks","Keep important questions together for later revision.","🔖")
    subject,pool=select_pool(st,data,"bookmark",False)
    if len(pool):
        search=st.text_input("Find a question",key="bookmark_search")
        if search.strip():pool=pool[pool.question.str.contains(search.strip(),case=False,regex=False)]
        if len(pool)>200:st.caption(f"Showing first 200 of {len(pool):,} matches. Narrow the search or use Study Material pages.")
        if pool.empty:st.info("No matching question.");return
        q=st.selectbox("Choose a question to bookmark",pool.question.head(200).tolist())
        bookmark_button(st,core,subject,q,"bookmark_add")
    saved=set(extra_state(st)["bookmarks"])
    selected=data[[core.topic_id(s,q) in saved for s,q in zip(data.subject,data.question)]] if saved else data.iloc[0:0]
    st.subheader(f"Saved questions ({len(selected)})")
    if selected.empty:st.info("No bookmarks yet.")
    for r in selected.itertuples():
        with st.expander(f"{r.subject} · {r.question}"):
            st.write(r.answer);bookmark_button(st,core,r.subject,r.question,"bm_"+core.topic_id(r.subject,r.question))

def voice_page(st,data,core):
    import streamlit.components.v1 as components
    core.page_header(st,"AI voice tutor","Use speech or text to retrieve study answers; listen to the explanation.","🎙️")
    language=st.selectbox("Answer language",["English","Hindi","Hinglish"])
    st.caption("Microphone is optional. Browser speech recognition may process audio using its speech service. Only enable it if comfortable; do not speak personal information. Typed mode always works.")
    use_voice=st.checkbox("Enable browser microphone input",key="voice_consent")
    transcript=None
    if use_voice:
        component=components.declare_component("study_voice",path=str(ROOT/"voice_component"))
        transcript=component(language="en-IN" if language=="English" else "hi-IN",key="voice_capture",default="")
    if transcript and transcript!=st.session_state.get("voice_last"):
        st.session_state.voice_last=transcript
        st.session_state.voice_query=str(transcript)[:500]
    q=st.text_input("Your study question",key="voice_query",max_chars=500,placeholder="What is machine learning?")
    if st.button("Find answer",type="primary") and q.strip():
        st.session_state.voice_result=(q,language)
    if "voice_result" in st.session_state:
        old_q,lang=st.session_state.voice_result
        st.caption(f"Question: {old_q}")
        answer=source_answer(st,data,core,old_q,lang)
        if answer:
            text_json=json.dumps(answer,ensure_ascii=True).replace("<","\\u003c")
            loc= "en-IN" if lang=="English" else "hi-IN"
            components.html(f"""<!doctype html><html><body style="margin:0;font:14px system-ui;color:#33584b"><button id="s" style="padding:10px 16px;border-radius:8px;border:1px solid #8eb6a6;background:#eff8f1;cursor:pointer">Listen to answer</button> <button id="x" style="padding:10px 16px;border-radius:8px;border:1px solid #8eb6a6;background:#fff;cursor:pointer">Stop audio</button><p id="status"></p><script>const content={text_json};const status=document.querySelector('#status');document.querySelector('#s').onclick=()=>{{if(!('speechSynthesis'in window)){{status.textContent='Speech playback unavailable in this browser.';return}}speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(content);u.lang='{loc}';const local=speechSynthesis.getVoices().find(v=>v.localService&&v.lang.startsWith(u.lang.slice(0,2)));if(local)u.voice=local;u.onerror=()=>status.textContent='Could not play audio. Read the answer above.';speechSynthesis.speak(u);status.textContent='Playing with browser speech synthesis.'}};document.querySelector('#x').onclick=()=>{{speechSynthesis.cancel();status.textContent='Stopped.'}};</script></body></html>""",height=95)
            st.caption("Audio support depends on browser and available voices. Hindi/Hinglish use the curated multilingual bank.")

def ocr_image(raw,language="eng"):
    from PIL import Image,ImageOps
    if len(raw)>8*1024*1024:raise ValueError("Image size limit: 8 MB.")
    cmd=os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
    if not cmd and os.name=="nt":
        guess=Path(os.environ.get("ProgramFiles","C:/Program Files"))/"Tesseract-OCR"/"tesseract.exe"
        if guess.exists():cmd=str(guess)
    if not cmd:raise RuntimeError("Tesseract OCR is not installed. Use the editable text field or install Tesseract.")
    with Image.open(io.BytesIO(raw)) as src:
        if src.width*src.height>20_000_000:raise ValueError("Image exceeds 20 megapixels.")
        im=ImageOps.autocontrast(ImageOps.grayscale(ImageOps.exif_transpose(src)))
        im.thumbnail((2400,2400))
        buf=io.BytesIO();im.save(buf,format="PNG")
    try:
        result=subprocess.run([cmd,"stdin","stdout","-l",language,"--psm","6"],input=buf.getvalue(),capture_output=True,timeout=25,check=False)
    except subprocess.TimeoutExpired:raise RuntimeError("OCR timed out. Try a smaller, clearer image.")
    if result.returncode:raise RuntimeError("OCR could not read the image or selected language pack is unavailable.")
    return result.stdout.decode("utf-8",errors="replace").strip()[:10000]

def image_page(st,data,core):
    core.page_header(st,"Image to answer","Extract printed text from a question photo, correct it, then find a related study answer.","📷")
    st.caption("Local Tesseract OCR works best with clear printed English questions. Handwriting may be inaccurate. Images are not saved to your profile.")
    image=st.file_uploader("Upload JPG, PNG or WEBP (up to 8 MB)",type=["jpg","jpeg","png","webp"],key="ocr_file")
    language=st.selectbox("OCR language",["English","Hindi (requires Hindi language pack)"])
    if image and st.button("Extract text from image",type="primary"):
        try:
            text=ocr_image(image.getvalue(),"eng" if language=="English" else "hin")
            st.session_state.ocr_text=text
            if not text:st.warning("No readable text extracted.")
        except Exception as exc:
            st.error(f"Could not extract text. {exc}" if isinstance(exc,(ValueError,RuntimeError)) else "Invalid or unreadable image.")
    q=st.text_area("Extracted / editable question",key="ocr_text",height=140,max_chars=10000,placeholder="Paste or type a question if OCR is unavailable.")
    if st.button("Find study answer") and q.strip():
        st.session_state.ocr_answer=q.strip()[:600]
    if st.session_state.get("ocr_answer"):source_answer(st,data,core,st.session_state.ocr_answer)

def viva_page(st,data,core):
    core.page_header(st,"AI viva preparation","Practice one oral exam question at a time and compare with a stored model answer.","🎤")
    subject,pool=select_pool(st,data,"viva",False)
    level=st.selectbox("Difficulty",["Mixed","Easy","Medium","Hard"],key="viva_diff")
    pool=difficulty_pool(pool,level)
    if st.button("Next viva question",type="primary"):
        if len(pool):
            row=pool.sample(1).iloc[0]
            st.session_state.viva_item=row.to_dict()
            st.session_state.viva_id=secrets.token_hex(5)
        else:st.warning("No questions match this selection.")
    row=st.session_state.get("viva_item")
    if not row:return
    st.subheader(row["question"])
    ident=st.session_state.viva_id
    spoken=st.text_area("Say your answer aloud, then type a short reply",key="viva_reply_"+ident)
    if st.button("Compare answer",key="viva_eval_"+ident):
        score,shared,missing=core.compare_answer(spoken,row["answer"])
        alert=core.learning.warning(spoken,row["answer"])
        if alert: st.warning(alert)
        else: st.metric("Word overlap (not a viva grade)",f"{score:.1f}%")
        st.write("Matching keywords: "+(", ".join(shared) or "None"))
        st.write("Review: "+(", ".join(missing[:12]) or "No missing reference terms"))
    with st.expander("Show model answer"):st.write(row["answer"])

def mind_map_page(st,data,core):
    core.page_header(st,"AI mind map","Build a visual concept map from selected study questions and reference notes.","🧠")
    subject,pool=select_pool(st,data,"mind",False)
    topics=pool.question.tolist()
    choices=st.multiselect("Choose up to 6 concepts",topics,default=topics[:3],max_selections=6,key="mind_choices")
    if not choices:st.info("Select concepts to draw the map.");return
    import textwrap
    def quote(text):return json.dumps(str(text),ensure_ascii=False)
    lines=['digraph G {','rankdir=LR;','node [shape=box style="rounded,filled" fillcolor="#E7F3E8" color="#84B39C"];','root [label='+quote(subject)+' fillcolor="#DCEEE2"];']
    for i,q in enumerate(choices):
        answer=pool[pool.question==q].iloc[0].answer
        lines += [f'q{i} [label='+quote("\n".join(textwrap.wrap(q,25)))+'];',
                  f'a{i} [label='+quote("\n".join(textwrap.wrap(answer[:180],43)))+'];',
                  f'root -> q{i}; q{i} -> a{i};']
    source="\n".join(lines+['}'])
    try:st.graphviz_chart(source)
    except Exception:
        for q in choices:
            with st.expander(q):st.write(pool[pool.question==q].iloc[0].answer)
        st.info("Diagram renderer unavailable. The concept summaries and editable DOT source are still available.")
    st.caption("The diagram groups selected questions and reference explanations; branches are not verified causal relationships.")
    st.download_button("Download editable Graphviz diagram",source,"StudyMate_Mind_Map.dot","text/plain")

def roadmap_page(st,data,core):
    core.page_header(st,"Personal learning roadmap","Generate a realistic revision order based on errors, untested concepts and your available days.","🧭")
    subjects=st.multiselect("Subjects to revise",sorted(data.subject.unique()),default=list(data.subject.unique())[:2])
    days=st.slider("Plan duration (days)",1,14,7)
    minutes=st.slider("Study minutes per day",15,120,30,15)
    if st.button("Build my roadmap",type="primary"):
        if not subjects:st.warning("Select at least one subject.");return
        recommendations=core.study_recommendations(data[data.subject.isin(subjects)],st.session_state.get("quiz_history",[]),set(st.session_state.get("revision_done",set())))
        tasks=[(r["subject"],q,r["reason"]) for r in recommendations for q in r["topics"]]
        schedule=[]
        for i,(s,q,reason) in enumerate(tasks[:days*2]):
            schedule.append({"Day":i%days+1,"Subject":s,"Topic":q,"Reason":reason,"Minutes":minutes//2 if len(tasks)>days else minutes})
        st.session_state.roadmap=sorted(schedule,key=lambda r:r["Day"])
    rows=st.session_state.get("roadmap",[])
    if rows:
        frame=pd.DataFrame(rows);st.dataframe(frame,hide_index=True,width="stretch")
        st.download_button("Download roadmap CSV",frame.to_csv(index=False),"StudyMate_Roadmap.csv","text/csv")
        st.caption("This plan is a suggestion, not a performance guarantee. Adjust study time, breaks and workload as needed.")

def focus_page(st,data,core):
    import streamlit.components.v1 as components
    core.page_header(st,"Focus & break timer","Use a simple study timer with optional short breaks.","⏱️")
    a,b=st.columns(2)
    study=a.slider("Focus minutes",5,45,25,5)
    pause=b.slider("Break minutes",3,15,5)
    components.html(f"""<!doctype html><html><body style="font:16px system-ui;margin:0;color:#173d31"><div style="border:1px solid #bad2c4;border-radius:14px;padding:22px;background:#e9f4e9;text-align:center"><div id="label">Focus session</div><div id="clock" style="font-size:56px;font-weight:750;margin:12px">00:00</div><button id="start">Start</button> <button id="stop">Pause</button> <button id="reset">Reset</button> <button id="switch">Switch to break</button><p id="note">Timer runs while this page stays open.</p></div><style>button{{padding:9px 14px;border:1px solid #85b49e;border-radius:8px;background:white;color:#173d31;cursor:pointer;margin:2px}}</style><script>let mode=0,remaining={study}*60,deadline=0,id=null;let pick=()=>mode?{pause}*60:{study}*60;const show=()=>{{document.querySelector('#clock').textContent=String(Math.floor(remaining/60)).padStart(2,'0')+':'+String(remaining%60).padStart(2,'0');document.querySelector('#label').textContent=mode?'Break':'Focus session'}};function stop(){{if(id)clearInterval(id);id=null}}function tick(){{remaining=Math.max(0,Math.ceil((deadline-Date.now())/1000));show();if(!remaining){{stop();document.querySelector('#note').textContent=mode?'Break finished. Choose your next task.':'Focus finished. Take a break.'}}}}document.querySelector('#start').onclick=()=>{{if(id||!remaining)return;deadline=Date.now()+remaining*1000;id=setInterval(tick,200)}};document.querySelector('#stop').onclick=()=>{{if(id)tick();stop()}};document.querySelector('#reset').onclick=()=>{{stop();remaining=pick();show()}};document.querySelector('#switch').onclick=()=>{{stop();mode=1-mode;remaining=pick();document.querySelector('#switch').textContent=mode?'Switch to focus':'Switch to break';show()}};show()</script></body></html>""",height=260)
    st.caption("The timer stops if this page is closed or settings change. Record a session only after you finish it.")
    if st.button("Record completed focus session"):
        extra_state(st)["focus_sessions"].append({"date":date.today().isoformat(),"minutes":study})
        persist(st,core);st.success("Focus session recorded.")
    sessions=extra_state(st)["focus_sessions"];st.metric("Recorded focus sessions",len(sessions))

def revision_page(st,data,core):
    core.page_header(st,"Exam countdown & revision reminders","Save exam dates and schedule topics for spaced review.","📆")
    state=extra_state(st)
    with st.form("new_exam"):
        subject=st.selectbox("Exam subject",sorted(data.subject.unique()))
        day=st.date_input("Exam date",min_value=date.today(),value=date.today()+timedelta(days=14))
        add=st.form_submit_button("Add exam",type="primary")
    if add:
        state["exams"].append({"id":secrets.token_hex(5),"subject":subject,"date":day.isoformat()})
        persist(st,core);st.rerun()
    for item in sorted(state["exams"],key=lambda e:e["date"]):
        a,b,c=st.columns([3,2,1])
        a.write(item["subject"]+" · "+item["date"])
        left=(date.fromisoformat(item["date"])-date.today()).days
        b.metric("Countdown",f"{left} days" if left>0 else "Today" if not left else "Past exam")
        if c.button("Remove",key="exam_"+item["id"]):
            state["exams"].remove(item);persist(st,core);st.rerun()
    st.subheader("Spaced revision")
    st.caption("In-app reminders are visible here and on the dashboard. No background notification is sent.")
    sub=st.selectbox("Revision subject",sorted(data.subject.unique()))
    questions=data[data.subject==sub].question.tolist()
    q=st.selectbox("Topic",questions)
    ident=core.topic_id(sub,q)
    if st.button("Schedule first review tomorrow"):
        state["reviews"][ident]={"subject":sub,"question":q,"due":(date.today()+timedelta(days=1)).isoformat(),"step":0}
        persist(st,core);st.rerun()
    due_keys=[(r["subject"],r["question"]) for r in state["reviews"].values() if r["due"]<=date.today().isoformat()]
    if due_keys:
        st.button("Practice due questions",on_click=core.practice.retry,args=(st,due_keys[:20]))
        st.caption("Practice up to 20 due questions. Mark each as reviewed here when ready to extend its interval.")
    for item_id,item in sorted(state["reviews"].items(),key=lambda kv:kv[1]["due"]):
        due=date.fromisoformat(item["due"])<=date.today()
        with st.container(border=True):
            st.write(item["subject"]+" · "+item["question"])
            st.caption(("Due for revision · " if due else "Next revision · ")+item["due"])
            a,b=st.columns(2)
            if a.button("Reviewed",key="review_"+item_id):
                step=min(int(item["step"])+1,4);interval=[1,3,7,14,30][step]
                item.update(step=step,due=(date.today()+timedelta(days=interval)).isoformat())
                persist(st,core);st.rerun()
            if b.button("Remove reminder",key="unreview_"+item_id):
                del state["reviews"][item_id];persist(st,core);st.rerun()

def mock_page(st,data,core):
    core.page_header(st,"Mock test","Practice under an optional self-paced time limit, then see corrections and quiz history.","📋")
    quick=st.selectbox("Test type",["All subjects · Question bank","Subject MCQs"],key="mock_source")=="Subject MCQs"
    if quick:
        subject = st.selectbox("Subject", core.mcq.SUBJECTS, key="mock_mcq_subject")
        pool = core.mcq.BANKS[subject]
    else:
        subject,pool=select_pool(st,data,"mock")
    a,b,c=st.columns(3)
    level=a.selectbox("Difficulty",["Basics"] if quick else ["Mixed","Easy","Medium","Hard"],key="mock_level")
    count=b.selectbox("Questions",[5,10,15,20,25,30,50],index=1)
    duration=c.selectbox("Time limit (minutes)",[0,5,10,15,20,30],index=2,help="0 means no time limit.")
    if not quick: pool=difficulty_pool(pool,level)
    if st.button("Start new mock test",type="primary"):
        if len(pool)<count:st.warning("Not enough questions. Increase the selection or reduce question count.")
        else:
            quiz=core.mcq.build(count, subject=subject) if quick else core.make_quiz(pool,"All Subjects",count)
            if not quiz:st.warning("At least four distinct answers are needed.")
            else: st.session_state.mock_test={"id":secrets.token_hex(8),"items":quiz,"subject":subject,"deadline":time.time()+duration*60 if duration else None,"result":None}
    test=st.session_state.get("mock_test")
    if not test or test["subject"] != subject or bool(test["items"][0].get("short")) != quick:
        return
    deadline=test["deadline"]
    if deadline and test["result"] is None:
        st.caption("Time remaining at last refresh: "+str(max(0,int(deadline-time.time())//60))+" minutes. On submission, late tests are marked untimed/late.")
        import streamlit.components.v1 as components
        components.html(f"""<div id="clock" style="font:600 22px system-ui;color:#087f6d"></div><script>const end={int(deadline*1000)};function tick(){{let s=Math.max(0,Math.ceil((end-Date.now())/1000));document.getElementById('clock').textContent='Time left '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}}tick();setInterval(tick,500)</script>""",height=40)
    if test["result"] is None:
        with st.form("mock_"+test["id"]):
            answers=[core.mcq.question(st,item,i+1,f"mock_{test['id']}_{i}") for i,item in enumerate(test["items"])]
            submit=st.form_submit_button("Submit Test",type="primary")
        if submit:
            if any(a is None for a in answers):st.warning("Answer every question before submitting.")
            else:
                test["result"]=answers
                test["late"]=bool(deadline and time.time()>deadline)
                record=core.quiz_record(test["id"],test["subject"],test["items"],answers,"mock")
                st.session_state.quiz_history=st.session_state.get("quiz_history",[])+[record]
                persist(st,core);st.rerun()
    else:
        score=sum(a==i["correct"] for a,i in zip(test["result"],test["items"]))
        st.metric("Practice result",f"{score}/{len(test['items'])}")
        if test.get("late"):st.warning("Submitted after the time limit. Score is still valid as untimed practice.")
        for i,(ans,item) in enumerate(zip(test["result"],test["items"]),1):
            with st.expander(f"Q{i} · {'Correct' if ans==item['correct'] else 'Review'}"):
                st.text(item["question"]);st.text("Your answer: "+ans);st.text("Correct answer: "+item["correct"])
                if item.get("explanation"):st.text(item["explanation"])

def papers_page(st,data,core):
    core.page_header(st,"Previous year paper practice","Upload a question paper you are allowed to use. Practice its questions with source-based help.","📑")
    st.info("No official examination papers are included. Only upload your own or authorized documents; files are processed for this session.")
    uploaded=st.file_uploader("PDF or TXT (text-based past paper)",type=["pdf","txt"],key="past_paper")
    if uploaded and st.button("Extract paper text",type="primary"):
        try:
            text=uploaded.getvalue()
            passages=core.read_tutor_document(uploaded.name,text)
            st.session_state.past_text="\n\n".join(f"{label}: {part}" for label,part in passages)[:16000]
            if not passages:st.warning("No readable text. Use Image to Answer for scanned questions.")
        except Exception:st.error("Could not read the paper. Use a valid text-based PDF or UTF-8 TXT.")
    if st.session_state.get("past_text"):
        with st.expander("Extracted paper text",expanded=True):st.text(st.session_state.past_text)
    question=st.text_area("Type one question from your past paper",max_chars=600)
    if st.button("Find related answer") and question.strip():st.session_state.past_query=question
    if st.session_state.get("past_query"):source_answer(st,data,core,st.session_state.past_query)

def report_page(st,data,core):
    core.page_header(st,"Personal progress report","Download actual completed activity, quiz results and revision information.","📊")
    state=extra_state(st);history=st.session_state.get("quiz_history",[])
    total=sum(r["total"] for r in history)
    correct=sum(r["score"] for r in history)
    c=st.columns(3);c[0].metric("Questions answered",total);c[1].metric("Quiz accuracy",f"{100*correct/total:.0f}%" if total else "—");c[2].metric("Revised topics",len(st.session_state.get("revision_done",set())))
    rows=[("Overview",f"Generated: {date.today().isoformat()}\nQuizzes completed: {len(history)}\nAnswered: {total}\nCorrect: {correct}\nTopics revised: {len(st.session_state.get('revision_done',set()))}\nSaved bookmarks: {len(state['bookmarks'])}\nRecorded focus sessions: {len(state['focus_sessions'])}")]
    if history:
        rows.append(("Recent practice attempts","\n".join(f"{r['time']} | {r['subject']} | {r['score']}/{r['total']} ({r['mode']})" for r in history[-30:])))
    if state["exams"]:rows.append(("Upcoming exams","\n".join(f"{r['subject']} | {r['date']}" for r in state["exams"])))
    rows.append(("Interpretation","Practice results describe completed tasks in this application, not official exam marks or academic ability."))
    a,b=st.columns(2)
    a.download_button("Download my progress report PDF",pdf_bytes("My learning progress",rows),"StudyMate_Progress_Report.pdf","application/pdf",type="primary")
    b.download_button("Download progress report TXT","\n\n".join(label+"\n"+content for label,content in rows),"StudyMate_Progress_Report.txt","text/plain")
    st.caption("PDF export also works without the optional ReportLab library. The TXT export preserves all Unicode characters.")

def feedback_page(st,data,core):
    core.page_header(st,"Project feedback","Share feature suggestions and report issues.","💬")
    st.caption("Keep feedback free of names, contact information, passwords, or other personal details. Feedback is visible to the authorized local app owner.")
    if not st.session_state.get("profile_key"):
        st.info("Sign in or create a saved profile before posting feedback, so you can delete it later.")
        st.button("Open account settings",on_click=core.navigate,args=(st,"Account & Settings"));return
    with st.form("feedback_form",clear_on_submit=True):
        rating=st.slider("Ease of use",1,5,4)
        message=st.text_area("Feedback or improvement suggestion",max_chars=500)
        submit=st.form_submit_button("Send feedback",type="primary")
    key=st.session_state.profile_key
    if submit:
        if not message.strip():st.warning("Please add a short message.")
        else:
            with closing(connect()) as c,c:
                c.execute("INSERT INTO feedback(owner,rating,message,created) VALUES(?,?,?,?)",(key,rating,message.strip(),datetime.now().isoformat()))
            st.success("Feedback saved.")
    with closing(connect()) as c:
        rows=c.execute("SELECT id,rating,message FROM feedback WHERE owner=? ORDER BY id DESC",(key,)).fetchall()
    for ident,rating,message in rows:
        st.write(f"{rating}/5 · {message}")
        if st.button("Delete my feedback",key=f"feedback_delete_{ident}"):
            with closing(connect()) as c,c:c.execute("DELETE FROM feedback WHERE id=? AND owner=?",(ident,key))
            st.rerun()

def admin_page(st,data,core):
    core.page_header(st,"Admin workspace","Manage additional questions and review submitted feedback.","🛠️")
    if not owner_configured():
        st.subheader("One-time owner setup")
        st.write("This is a protected administrator page, not an application error. The project owner sets a private password once on the computer running StudyMate.")
        st.code("python setup_admin.py",language="powershell")
        st.write("In the project folder, open a separate terminal and run that command (or double-click Setup_Admin.bat on Windows). Enter and confirm a private password of at least 16 characters.")
        st.button("Check setup again",key="admin_recheck")
        st.caption("Do not share the password or .studymate database. No shared/default password is supplied. Student pages remain available.")
        return
    if not st.session_state.get("admin_ok"):
        with st.form("admin_auth",clear_on_submit=True):
            pwd=st.text_input("Owner password",type="password",max_chars=128)
            enter=st.form_submit_button("Unlock admin",type="primary")
        if enter:
            if verify_owner_password(pwd):
                st.session_state.admin_ok=True;st.rerun()
            else:
                st.error("Incorrect owner password, or too many failed attempts. Wait a minute before trying again.")
        return
    if st.button("Lock admin workspace"):
        st.session_state.pop("admin_ok",None);st.rerun()
    st.caption("Built-in dataset remains unchanged. Manage additions in local SQLite; export them to incorporate into a new dataset.")
    with st.form("admin_add",clear_on_submit=True):
        subject=st.text_input("Subject",max_chars=100)
        question=st.text_input("Question",max_chars=300)
        answer=st.text_area("Answer",max_chars=1500)
        submit=st.form_submit_button("Add question",type="primary")
    if submit:
        if not all(s.strip() for s in (subject,question,answer)):st.warning("Complete all fields.")
        elif ((data.subject.str.casefold()==subject.strip().casefold()) & (data.question.str.casefold()==question.strip().casefold())).any():st.warning("This question already exists in this subject.")
        else:
            try:
                with closing(connect()) as c,c:c.execute("INSERT INTO extra_questions(subject,question,answer) VALUES(?,?,?)",(subject.strip(),question.strip(),answer.strip()))
                st.success("Question added. It will appear in learning tools.")
            except sqlite3.IntegrityError:st.warning("This question already exists.")
    with closing(connect()) as c:
        rows=c.execute("SELECT id,subject,question,answer FROM extra_questions ORDER BY id DESC").fetchall()
        feedback=c.execute("SELECT id,rating,message,created FROM feedback ORDER BY id DESC LIMIT 100").fetchall()
    if rows:st.download_button("Export added questions CSV",pd.DataFrame([r[1:] for r in rows],columns=["subject","question","answer"]).to_csv(index=False),"Added_Questions.csv","text/csv")
    for ident,subject,q,answer in rows:
        with st.expander(f"{subject}: {q}"):
            with st.form(f"admin_edit_{ident}"):
                new=st.text_area("Edit answer",value=answer,max_chars=1500)
                update=st.form_submit_button("Save answer")
            if update and new.strip():
                with closing(connect()) as c,c:c.execute("UPDATE extra_questions SET answer=? WHERE id=?",(new.strip(),ident))
                st.rerun()
            if st.button("Delete added question",key=f"admin_del_{ident}"):
                with closing(connect()) as c,c:c.execute("DELETE FROM extra_questions WHERE id=?",(ident,))
                st.rerun()
    st.subheader("Student feedback")
    if feedback:st.dataframe(pd.DataFrame([r[1:] for r in feedback],columns=["Rating","Feedback","Created"]),hide_index=True)
    else:st.info("No feedback submitted.")

NLP_CASES=[
("What is Artificial Intelligence?","Meaning of artificial intelligence"),
("What is Machine Learning?","Explain machine learning in simple words"),
("What is Deep Learning?","What does deep learning mean"),
("What is Python?","Define Python programming language"),
("What is DBMS?","Database management system meaning"),
("What is LAN?","Explain local area network (LAN)"),
("What is cloud computing?","Meaning of cloud computing"),
("What is data mining?","Explain data mining concept"),
("What is a data structure?","Define data structure"),
("What is an operating system?","Meaning of operating system"),
("What is HTML?","HTML meaning and purpose"),
("What is software engineering?","Define software engineering"),
("What is cybersecurity?","Explain cyber security"),
("What is Java?","Define Java programming language"),
("What is a training dataset in ML?","Training dataset meaning in machine learning"),
("What is a population in statistics?","Meaning of statistical population"),
("What is computer architecture?","Define computer architecture"),
("What is a set in mathematics?","Meaning of mathematical set"),
("What is Linux?","Explain the Linux operating system"),
("What is data science?","Meaning of data science"),
]
def nlp_evaluation(core,data):
    rows=[]
    for expected,query in NLP_CASES:
        if expected not in set(data.question):continue
        hit=core.match_question(data,query)
        found=str(hit["question"]) if hit is not None else "No match"
        rows.append({"Test query":query,"Expected question":expected,"Retrieved":found,"Correct":found==expected})
    return pd.DataFrame(rows)

def evaluation_page(st,data,core):
    core.page_header(st,"Technical model evaluation","Review actual model test metrics, retrieval examples, dataset statistics and architecture.","🔬")
    a,b,c=st.tabs(["Dataset explorer","NLP retrieval checks","ML & architecture"])
    with a:
        st.metric("Study question rows",len(data))
        st.bar_chart(data.groupby("subject").size().rename("Questions"))
        st.caption("Preview of the first 200 records. Filter and browse the full bank in Study Material.")
        st.dataframe(data.head(200),hide_index=True,width="stretch")
    with b:
        st.caption("Small manually written paraphrase benchmark. It is a diagnostic check on retrieval, not independent validation of AI accuracy.")
        if st.button("Run retrieval evaluation",type="primary"):
            st.session_state.nlp_eval=nlp_evaluation(core,data)
        frame=st.session_state.get("nlp_eval")
        if frame is not None and len(frame):
            st.metric("Top-1 match rate",f"{frame.Correct.mean():.0%}",f"{int(frame.Correct.sum())}/{len(frame)} correct")
            st.dataframe(frame,hide_index=True,width="stretch")
    with c:
        trained=core.train_performance_model()
        frame=pd.DataFrame([{"Model":name,"MAE":m["mae"],"RMSE":m["rmse"],"R²":m["r2"]} for name,m in trained["models"].items()])
        st.caption(f"Fictional dataset: {trained['train_samples']} training / {trained['test_samples']} held-out test examples. Metrics are not real student performance accuracy.")
        st.dataframe(frame,hide_index=True,width="stretch")
        try:
            st.graphviz_chart("""digraph G {rankdir=LR; node [shape=box style="rounded,filled" fillcolor="#DCEEE2" color="#84B39C"]; "Streamlit UI" -> "Python tools"; "Python tools" -> "TF-IDF retrieval"; "Python tools" -> "ML regressors"; "Python tools" -> "Local SQLite"; "Question CSV" -> "TF-IDF retrieval"; "Fictional training CSV" -> "ML regressors"; "Python tools" -> "PDF / OCR";}""")
        except Exception:
            st.write("Streamlit UI -> NLP retrieval / ML regressors / PDF and OCR -> local SQLite.")
        st.button("Open full score prediction studio",on_click=core.navigate,args=(st,"Performance Predictor"))

PAGES_MAP={
"Voice Tutor":voice_page,"Image to Answer":image_page,"Question Paper Generator":paper_page,"Viva Preparation":viva_page,"Mind Map":mind_map_page,"Personal Roadmap":roadmap_page,"Focus Timer":focus_page,"Exam & Revision":revision_page,"Bookmarks":bookmarks_page,"Mock Test":mock_page,"Previous Papers":papers_page,"Progress Report":report_page,"Account & Settings":account_page,"Feedback":feedback_page,"Admin Workspace":admin_page,"Model Evaluation":evaluation_page}
