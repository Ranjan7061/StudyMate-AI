"""StudyMate dashboard, including navigation and reading progress."""
import base64
from datetime import date
from html import escape
from pathlib import Path

import advanced
import learning
import practice

ROOT = Path(__file__).parent
FEATURES = [
    ("AI Chatbot", "Ask AI", "chat", "purple"),
    ("Study Material", "Study material", "menu_book", "blue"),
    ("Adaptive AI Quiz", "Smart quiz", "quiz", "mint"),
    ("Performance Predictor", "Score prediction", "insights", "amber"),
    ("PDF Assistant", "PDF assistant", "picture_as_pdf", "pink"),
    ("Study Planner", "Study planner", "calendar_month", "indigo"),
]
PRIVATE = {"Study Profile", "Admin Workspace", "Feedback"}


def theme(st):
    art = base64.b64encode((ROOT/"study.svg").read_bytes()).decode()
    css = (ROOT/"dashboard.css").read_text(encoding="utf8")
    dark = advanced.extra_state(st)["settings"].get("theme") == "Dark"
    if dark:
        css+="""
        :root{--sm-bg:#10152a;--ink:#f2f3ff;--muted:#bcc5e1;--line:#344060;--surface:#1d2743;--sm-text:#f2f3ff}
        [data-testid=stMain] .st-key-homeheader [data-baseweb=input],
        [data-testid=stMain] .st-key-homeheader [data-baseweb=base-input]{background:var(--surface)!important}
        [data-testid=stMain] .st-key-homeheader input{color:var(--ink)!important}
        [data-testid=stMain] .st-key-homeheader input::placeholder{color:var(--muted)!important}
        """
    st.markdown("<style>"+css.replace("STUDY_ART",art)+"</style>",unsafe_allow_html=True)


def menu(st,core):
    # Collapse the mobile overlay after a navigation button is pressed.
    # Keep expanders usable and the desktop sidebar open.
    from inspect import signature
    if "unsafe_allow_javascript" in signature(st.html).parameters:
        st.html("""
        <script>
        if (!window.studyMateMenuBound) {
          window.studyMateMenuBound = true;
          document.addEventListener("click", function(event) {
            if (!window.matchMedia("(max-width: 768px)").matches) return;
            if (!event.target.closest('[data-testid="stSidebar"] .stButton button')) return;
            document.querySelector('[data-testid="stSidebar"] button[aria-label="Collapse sidebar"]')?.click();
          });
        }
        </script>
        """,unsafe_allow_javascript=True)
    current=st.session_state.setdefault("navigation","Dashboard")
    public=st.session_state.get("public_demo")
    with st.sidebar:
        st.markdown('<div class="brand21"><b> S </b><span>StudyMate <em>AI</em></span></div>',unsafe_allow_html=True)
        def link(name,label=None):
            st.button(label or core.NAV_LABELS.get(name,name),icon=core.NAV_ICONS[name],
                      key="nav_"+name,type="primary" if name==current else "secondary",
                      on_click=core.navigate,args=(st,name),width="stretch")
        link("Dashboard")
        link("Learning Analytics","My progress")
        link("Mistake Notebook","My mistakes")
        st.markdown('<div class="navlabel">STUDY TOOLS</div>',unsafe_allow_html=True)
        for group,names in core.NAV_GROUPS[1:]:
            if group in ("Account and project","Settings & evaluation"):
                continue
            with st.expander(group,expanded=current in names):
                for name in names:
                    if name not in ("Learning Analytics","Mistake Notebook"):
                        link(name)
        st.markdown('<div class="navlabel">WORKSPACE</div>',unsafe_allow_html=True)
        link("Account & Settings","Preferences" if public else "Account settings")
        with st.expander("About & more",expanded=current in PRIVATE | {"About","Model Evaluation"}):
            for name in ("About","Model Evaluation","Study Profile","Feedback","Admin Workspace"):
                if not public or name not in PRIVATE:
                    link(name)
        if public:
            st.caption("Guest session · Progress is temporary")
    return current


def show(st,data,core):
    state=st.session_state
    history=state.get("quiz_history",[])
    extra=advanced.extra_state(st)
    summary=core.dashboard_summary(core.concept_bank(data),history,state.get("revision_done",set()),state.get("flashcard_mastered",set()))
    weekly=core.weekly_quiz_activity(history)
    today=weekly[-1][1]
    due=sum(r["due"]<=date.today().isoformat() for r in extra["reviews"].values())
    exams=sorted((e for e in extra["exams"] if e["date"]>=date.today().isoformat()),key=lambda e:e["date"])
    def html(markup):
        st.markdown(markup,unsafe_allow_html=True)
    def go(label,page,key,icon=None):
        st.button(label,key=key,on_click=core.navigate,args=(st,page),icon=icon,width="stretch")
    with st.container(key="homeheader"):
        a,b,c=st.columns([3,4,1],vertical_alignment="center")
        with a:
            html('<h1 class="home21">Dashboard</h1>')
        with b:
            query=st.text_input("Search tools and topics",key="dashboard_search",icon=":material/search:",placeholder="Search tools, subjects or questions",label_visibility="collapsed").strip()
        with c:
            dark=extra["settings"].get("theme")=="Dark"
            if st.button("",icon=":material/light_mode:" if dark else ":material/dark_mode:",help="Switch to light mode" if dark else "Switch to dark mode",key="home_theme"):
                extra["settings"]["theme"]="Light" if dark else "Dark"
                core.sync_progress(st)
                st.rerun()
    if query:
        core.workspace_search(st,data,query)
        return
    if summary["weak"]:
        title="Revisit your mistakes"
        desc=f'{summary["weak"]} questions need another look. Retry them at your own pace.'
        target,label="Mistake Notebook","Review mistakes"
    elif due:
        title="Time for revision"
        desc=f"{due} scheduled reviews are ready for you."
        target,label="Exam & Revision","Start revision"
    elif history:
        title="Welcome back!"
        desc="Build on your last quiz with a fresh set of adaptive questions."
        target,label="Adaptive AI Quiz","Continue practice"
    else:
        title="Ready to learn?"
        desc=f'Explore {data.subject.nunique()} subjects and {len(data):,} practice questions.'
        target,label="Case Practice","Try a real-world case"
    with st.container(key="welcome21"):
        html(f'<div class="welcome-copy"><div>STUDYMATE &nbsp; / &nbsp; LEARNING SPACE</div><strong>{title}</strong><span>{desc}</span></div>')
        st.button(label,icon=":material/arrow_forward:",key="home_start",on_click=core.navigate,args=(st,target))
    accuracy="—" if summary["accuracy"] is None else str(summary["accuracy"])+"%"
    cards=[("Quizzes taken",len(history),"purple","task_alt"),("Quiz accuracy",accuracy,"mint","track_changes"),
           ("Topics revised",summary["revised"],"blue","auto_stories"),("Day streak",learning.streak(history),"amber","local_fire_department")]
    html('<div class="stats21">'+''.join(f'<div class="stat21 {tone}"><i class="material-symbols-rounded">{icon}</i><div><span>{name}</span><b>{value}</b></div></div>' for name,value,tone,icon in cards)+'</div>')
    html('<h2 class="section21">Quick access</h2>')
    with st.container(key="quick21"):
        for page,label,icon,tone in FEATURES:
            go(label,page,"launch_"+tone,":material/"+icon+":")
    with st.container(key="insights21"):
        a,b=st.columns([1.4,1])
        with a,st.container(key="week21"):
            total=sum(v for _,v in weekly)
            peak=max(1,max(v for _,v in weekly))
            bars="".join(f'<div title="{day:%d %b} · {v} questions"><b>{v}</b><i style="height:{max(3,round(52*v/peak))}px"></i><span>{day:%a}</span></div>' for day,v in weekly)
            html(f'<div class="panel21"><strong>Weekly activity</strong><span>{total} questions</span></div><div class="bars21">{bars}</div>')
            go("View progress","Learning Analytics","week_details")
        with b,st.container(key="goal21"):
            html(f'<div class="panel21"><strong>Daily goal</strong><span>Today</span></div><div class="daily21"><div class="ring21" style="--pct:{min(100,today*10)}%"><b>{min(100,today*10)}%</b></div><div><strong>{today} / 10 questions</strong><br>{"Goal complete!" if today>=10 else "Take a quiz to reach your goal."}</div></div>')
            go("Start a quiz","MCQ & Quiz","day_quiz")
    if exams or due:
        reminder=f"{due} reviews due"
        if exams:
            reminder+=f" · Next exam · {exams[0]['subject']} on {exams[0]['date']}"
        st.write(reminder)
        go("Exam & revision","Exam & Revision","dash_exams")
    solved=sum(r["passed"] for r in extra["case_progress"].values())
    done=len(extra["lab_done"])
    with st.expander(f"Guided practice  ·  {done}/{len(learning.LESSONS)} lessons  ·  {solved}/{len(practice.CASES)} cases"):
        if done>=5:
            st.success("Concept explorer · Five checks passed")
        def demo():
            state.lab_target="Binary search"
            core.navigate(st,"Concept Lab")
        st.button("Visual binary search",on_click=demo)
        go("Concept Lab","Concept Lab","guide_lesson")
        go("Case Practice","Case Practice","guide_case")
        go("Interview Studio","Interview Studio","guide_career")
