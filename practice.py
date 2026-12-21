"""Case-based practice and targeted retries for the existing quiz engine."""
import csv
from datetime import date, timedelta
from pathlib import Path
import random
import secrets
import advanced as studio

with Path(__file__).with_name("cases.psv").open(encoding="utf-8") as source:
    CASES = {row["subject"]:row for row in csv.DictReader(source,delimiter="|")}

def explain(case,answer):
    return {case["correct"]:case["reason"],case["a"]:case["why_a"],case["b"]:case["why_b"]}[answer]

def record(progress,case,answer):
    old=progress.get(case["subject"],{})
    progress[case["subject"]]={
        "tries":old.get("tries",0)+1,
        "first":old.get("first",answer==case["correct"]),
        "passed":answer==case["correct"]
    }

def open_case(st,subject):
    st.session_state.navigation="Case Practice"
    st.session_state.case_subject=subject

def cases_page(st,data,core):
    core.page_header(st,"Case Practice","Make a decision, check the reason and try again.","")
    progress=studio.extra_state(st)["case_progress"]
    subjects=list(CASES)
    passed=sum(v["passed"] for v in progress.values())
    first=sum(v["first"] for v in progress.values())
    st.progress(passed/len(CASES),text=f"{passed} of {len(CASES)} solved · {first} correct on first attempt · {len(progress)-passed} to retry")
    sub=st.selectbox("Subject",subjects,key="case_subject",format_func=lambda s: s+("   ✓" if progress.get(s,{}).get("passed") else ""))
    case=CASES[sub]
    state=progress.get(sub,{})
    turn=state.get("tries",0)
    options=[case[k] for k in ("correct","a","b")]
    random.Random(sub+str(turn)).shuffle(options)
    with st.container(border=True):
        st.caption(f"CASE {subjects.index(sub)+1:02d}   /   {sub.upper()}")
        st.subheader(case["title"])
        st.write(case["prompt"])
        with st.expander("Hinglish hint"):
            st.write(case["hint"])
        result=st.session_state.get("case_result",{}).get(sub)
        if not result:
            selection=st.radio("Choose your answer",options,index=None,key=f"case_pick_{sub}_{turn}")
            if st.button("Check answer",type="primary",disabled=selection is None):
                record(progress,case,selection)
                st.session_state.setdefault("case_result",{})[sub]=selection
                core.sync_progress(st)
                st.rerun()
        else:
            st.write("Your answer",result)
            if result==case["correct"]:
                st.success(explain(case,result))
            else:
                st.warning(explain(case,result))
                with st.expander("Show worked answer"):
                    st.write(case["correct"])
                    st.write(case["reason"])
            x,y=st.columns(2)
            if x.button("Try again" if not state["passed"] else "Repeat case"):
                del st.session_state.case_result[sub]
                st.rerun()
            rest=subjects[subjects.index(sub)+1:]+subjects[:subjects.index(sub)]
            target=next((s for s in rest if not progress.get(s,{}).get("passed")),rest[0])
            y.button("Next case",type="primary",on_click=open_case,args=(st,target))
    st.caption("Case results are tracked separately from quiz accuracy. Guest progress is temporary.")
    with st.expander("Review your case results"):
        if progress:
            st.table([{"Subject":s,"Attempts":v["tries"],"First attempt":"Correct" if v["first"] else "Missed","Latest":"Solved" if v["passed"] else "Retry"} for s,v in progress.items()])
        else:
            st.write("Submit a case to begin.")
    if progress:
        sections=[(s+" / "+CASES[s]["title"],CASES[s]["prompt"]+"\n"+CASES[s]["correct"]+"\n"+CASES[s]["reason"]) for s in progress]
        st.download_button("Download attempted cases and explanations",studio.pdf_bytes("Case revision notes",sections),"Case_notes.pdf","application/pdf")

def missed(quiz,answers):
    return [(q["subject"],q["question"]) for q,a in zip(quiz,answers) if a!=q["correct"]]

def schedule(state,keys,core,today=None):
    due=((today or date.today())+timedelta(days=1)).isoformat()
    for subject,q in keys:
        ident=core.topic_id(subject,q)
        old=state["reviews"].get(ident)
        if old is None or old["due"]>due:
            state["reviews"][ident]=dict(subject=subject,question=q,due=due,step=0)

def retry(st,keys):
    st.session_state.retry_pending=list(dict.fromkeys(keys))
    st.session_state.navigation="MCQ & Quiz"

def start_retry(st,data,core):
    keys=st.session_state.pop("retry_pending",None)
    if not keys:
        return
    short=[core.mcq.LOOKUP[k] for k in keys if k in core.mcq.LOOKUP]
    others=set(keys)-core.mcq.LOOKUP.keys()
    questions=short+(core.make_quiz(data,"All Subjects",len(others),preferred_keys=others) if others else [])
    if not questions:
        st.warning("These questions are no longer available. Select another practice set.")
        return
    st.session_state.update(quiz=questions,quiz_subject="Mistake review",quiz_mode="standard",quiz_id=secrets.token_hex(12))
    st.session_state.pop("quiz_result",None)
    if len(questions)<len(keys):
        st.info("Some questions were removed from the bank. Only available questions are included.")

def actions(st,core,keys):
    if not keys:
        st.success("All correct. Try applying what you learned in a case.")
        st.button("Open Case Practice",on_click=core.navigate,args=(st,"Case Practice"))
        return
    x,y=st.columns(2)
    x.button(f"Retry only missed questions ({len(keys)})",on_click=retry,args=(st,keys),type="primary",width="stretch")
    if y.button("Schedule missed questions for tomorrow",width="stretch"):
        schedule(studio.extra_state(st),keys,core)
        core.sync_progress(st)
        st.info("Check Exam & Revision for your reminders. Earlier due dates are preserved.")
