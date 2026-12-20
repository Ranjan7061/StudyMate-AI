"""Offline guided lessons, classroom exports and progress tools."""
import csv
from datetime import date, timedelta
from pathlib import Path
import random
import re
import advanced as studio
import practice

with Path(__file__).with_name("lessons.psv").open(encoding="utf8") as src:
    LESSONS = {r["topic"]: r for r in csv.DictReader(src, delimiter="|")}
BY_QUESTION = {r["question"]:r for r in LESSONS.values()}
TOOLS = [
    ("🎓","Concept Lab","Learn through bilingual explanations, worked examples and quick checks."),
    ("📒","Course Builder","Organize units by semester and export classroom assignments and marking guides."),
    ("💼","Interview Studio","Practice backend interviews and trace Python and SQL examples."),
    ("📆","Attendance Planner","Calculate attendance targets and plan remaining lectures."),
]
ICONS = dict(zip([t[1] for t in TOOLS], [":material/school:",":material/library_books:",":material/work:",":material/calendar_month:"]))

def polarity(text):
    return bool(re.search(r"\b(?:not|no|never|cannot|without|neither|false|nahi|nahin|नहीं)\b|n['’]t\b",text.casefold()))

def warning(a,b):
    if polarity(a)!=polarity(b):
        return "Check the meaning carefully. Only one answer uses a negative expression. Compare what each statement allows or rules out."
    for x,y in [('increase','decrease'),('first','last'),('true','false'),('allows','forbids'),('higher','lower'),('sorted','unsorted'),('unique','duplicate')]:
        left,right=set(a.lower().split()),set(b.lower().split())
        if (x in left-right and y in right-left) or (y in left-right and x in right-left):
            return f"Review the opposite terms “{x}” and “{y}” before accepting this answer."
    return ""

def balanced(pool,count,rng):
    indices=list(range(len(pool)))
    if "kind" not in pool or count<2:
        return rng.sample(indices,min(count,len(indices)))
    concepts=[i for i,k in enumerate(pool.kind) if k!="Generated practice"]
    practice=[i for i,k in enumerate(pool.kind) if k=="Generated practice"]
    size=min(count,len(indices))
    n=min(len(concepts),max(size-len(practice),(size+1)//2))
    rows=rng.sample(concepts,n)+rng.sample(practice,size-n)
    rng.shuffle(rows)
    return rows

def lookup(text,previous=None):
    q=re.sub(r"[?!.।]","",text.casefold()).strip()
    follow={"example":"example","example do":"example","give me an example":"example","उदाहरण दो":"example","common mistake":"trap","mistake":"trap","short answer":"short","short me":"short"}
    if q in follow:
        return LESSONS.get(previous),follow[q]
    for name,item in LESSONS.items():
        term=name.casefold()
        if q in (term,item["question"].lower().strip("?"),term+" kya hai",term+" kya h",term+" samjhao","explain "+term,"what is "+term,"define "+term,term+" क्या है",term+" example"):
            return item, "example" if q.endswith(" example") else "normal"
    return None,None

def lesson_text(item,language,style,data):
    if language=="English":
        ans=data.loc[data.question==item["question"],"answer"].iloc[0]
    else:
        ans=item[language.lower()]
    if style in ("example","trap"):
        return item[style]
    if style=="Detailed":
        return ans+"\n\n**Worked example**  \n"+item["example"]+"\n\n**Common mistake**  \n"+item["trap"]
    return ans

def streak(history,today=None):
    day=today or date.today()
    dates={str(h.get("time",""))[:10] for h in history}
    if day.isoformat() not in dates:
        day-=timedelta(days=1)
    n=0
    while day.isoformat() in dates:
        n+=1
        day-=timedelta(days=1)
    return n

def overview(st,core,history):
    extra=studio.extra_state(st)
    done=extra["lab_done"]
    with st.container(border=True):
        left,right=st.columns([2,1])
        with left:
            st.markdown("**Your daily practice**")
            today=sum(h["total"] for h in history if h["time"][:10]==date.today().isoformat())
            st.progress(min(today/10,1.0),text=f"{today} / 10 quiz questions today · {streak(history)} day streak")
            st.caption(f"{len(done)} of {len(LESSONS)} concept checks passed  ·  "+("Concept explorer" if len(done)>=5 else "Pass 5 checks to earn Concept explorer"))
            solved=sum(v["passed"] for v in extra["case_progress"].values())
            st.progress(solved/len(practice.CASES),text=f"{solved} of {len(practice.CASES)} real-world cases solved")
        with right:
            st.button("Case Practice",key="overview_case",on_click=core.navigate,args=(st,"Case Practice"),width="stretch")
            def demo():
                st.session_state.lab_target="Binary search"
                core.navigate(st,"Concept Lab")
            st.button("Visual binary search",key="overview_lab",on_click=demo,width="stretch")
            st.button("Practice interviews",key="overview_job",on_click=core.navigate,args=(st,"Interview Studio"),width="stretch")

def lab(st,data,core):
    core.page_header(st,"Concept Lab","Understand the rule, predict the result and check your reasoning.","")
    done=studio.extra_state(st)["lab_done"]
    pending=st.session_state.pop("lab_target",None)
    names=list(LESSONS)
    if pending in names:
        st.session_state.lesson_choice=pending
    a,b=st.columns([2,1])
    if "lesson_choice" not in st.session_state:
        st.session_state.lesson_choice=next((k for k in names if k not in done),names[0])
    topic=a.selectbox("Choose a concept",names,key="lesson_choice")
    language=b.selectbox("Explanation",["English","Hinglish","Hindi"])
    r=LESSONS[topic]
    st.progress(len(done)/len(names),text=f"{len(done)} of {len(names)} checks passed")
    with st.container(border=True):
        st.caption(r["subject"].upper()+"   /   LESSON "+str(names.index(topic)+1))
        st.subheader(r["question"])
        st.write(lesson_text(r,language,"short",data))
        st.markdown("**Worked example**")
        st.write(r["example"])
        st.info(r["trap"],icon="💡")
    if topic=="Binary search":
        search_demo(st)
    options=[r[k] for k in ("right","wrong1","wrong2")]
    random.Random(topic).shuffle(options)
    choice=st.radio(r["challenge"],options,index=None,key="check_"+topic)
    if choice:
        if choice==r["right"]:
            st.success("Correct. "+r["why"])
            if topic not in done:
                done.append(topic)
                core.sync_progress(st)
                st.rerun()
        else:
            st.warning("Try again. "+r["why"])
    if topic in done:
        st.caption("✓ Check passed")
    if st.button("Next concept",type="primary"):
        rest=names[names.index(topic)+1:]+names[:names.index(topic)]
        st.session_state.lab_target=next((k for k in rest if k not in done),rest[0])
        st.rerun()
    st.download_button("Save revision card", "\n\n".join([r["question"],lesson_text(r,language,"Detailed",data),r["challenge"],r["right"],r["why"]]),"Revision_card.txt")

def course(st,data,core):
    core.page_header(st,"Course Builder","Create personal syllabus units and print practice assignments.","")
    store=studio.extra_state(st)["units"]
    a,b=st.columns(2)
    sem=a.selectbox("Semester",range(1,7))
    subject=b.selectbox("Course subject",sorted(data.subject.unique()))
    unit=st.text_input("Unit title",value="Unit 1",max_chars=70).strip()
    key=f"Sem {sem} / {subject} / {unit}"
    pool=core.concept_bank(data)
    pool=pool[pool.subject==subject]
    available=pool.question.tolist()
    selected=st.multiselect("Select syllabus questions",available,default=[q for q in store.get(key,[]) if q in available],key="pick_"+key)
    if st.button("Save unit",disabled=not (unit and selected),type="primary"):
        store[key]=selected
        core.sync_progress(st)
        st.success("Saved. Choose this unit in the quiz, mock test or paper generator.")
    st.caption("Use your own university syllabus to choose questions. Guest units are temporary.")
    if not store:
        return
    target=st.selectbox("Saved units",list(store),index=list(store).index(key) if key in store else 0)
    source=core.concept_bank(data)
    rows=source[(source.subject==target.split(" / ")[1]) & source.question.isin(store[target])]
    if rows.empty:
        st.warning("The questions are no longer available. Update this unit.")
        return
    st.subheader("Classroom assignment")
    st.write(f"{len(rows)} questions · {5*len(rows)} marks")
    paper=[("Instructions","For each question, explain the concept (2 marks), illustrate with an example (2) and mention one limitation or common mistake (1).")]
    guide=[]
    for i,r in enumerate(rows.itertuples(),1):
        heading=f"Q{i}. {r.question}"
        paper.append((heading,"5 marks"))
        item=BY_QUESTION.get(r.question)
        guide.append((heading,r.answer+("\nExample: "+item["example"]+"\nWatch for: "+item["trap"] if item else "\nAssess the student's example and limitation separately.")))
        with st.expander(heading):
            st.write(guide[-1][1])
    x,y=st.columns(2)
    x.download_button("Assignment PDF",studio.pdf_bytes(target,paper),"Assignment.pdf","application/pdf")
    y.download_button("Marking guide PDF",studio.pdf_bytes(target,guide),"Guide.pdf","application/pdf")
    if st.checkbox("Allow removal of this unit") and st.button("Remove selected unit"):
        del store[target]
        core.sync_progress(st)
        st.rerun()

CASES=[
("Python · Shared lists","a = [2, 4]\nb = a\nb.append(6)\nprint(a)","[2, 4, 6]","Both variables point to one list. append changes that object. Use b = a.copy() for a separate shallow copy.","What happens if you replace append with b = b + [6]?","The new list is assigned to b. The original a stays [2, 4]."),
("Python · Counting","counts = {}\nfor x in ['B', 'A', 'B']:\n    counts[x] = counts.get(x, 0) + 1\nprint(counts['B'])","2","get supplies zero on the first visit. Each B increments its count once.","How much extra space is needed?","One dictionary entry per distinct key, so O(k) space for k unique keys."),
("SQL · Empty groups","-- Students: 1, 2. Orders: (10,1), (11,1)\nSELECT s.id, COUNT(o.id)\nFROM Students s LEFT JOIN Orders o ON s.id = o.student_id\nGROUP BY s.id ORDER BY s.id;","(1, 2), (2, 0)","LEFT JOIN keeps student 2. COUNT(o.id) skips the missing order ID.","How does COUNT(*) change the result?","It counts the preserved row as well. Student 2 gets 1."),
("SQL · Group filters","-- Scores: (A,40), (A,80), (B,55)\nSELECT team, AVG(score) FROM Scores\nGROUP BY team HAVING AVG(score) >= 60;","A, 60","Team A averages 60 across both rows. B averages 55 and fails HAVING.","What if you use WHERE score >= 60 before grouping instead?","Only A's 80 remains before aggregation. The average becomes 80."),
("Python · Default arguments","def save(x, items=[]):\n    items.append(x)\n    return items\nprint(save(1))\nprint(save(2))","[1]\n[1, 2]","The default list is created once when the function is defined. The second call sees the mutation.","How would you give each call its own list?","Use items=None and create a new list inside the function when items is None.")]
def career(st,data,core):
    core.page_header(st,"Interview Studio","Predict the output, explain your reasoning and handle a follow-up.","")
    name=st.selectbox("Backend interview case",[c[0] for c in CASES])
    _,code,out,why,q,ans=next(c for c in CASES if c[0]==name)
    st.code(code,language=name.split()[0].lower())
    st.text_area("What will it print or return, and why?",key="draft_"+name)
    if st.checkbox("Reveal output and walkthrough",key="show_"+name):
        st.code(out,language="text")
        st.write(why)
        st.subheader(q)
        with st.expander("Check the follow-up"):
            st.write(ans)
    st.divider()
    st.subheader("Explain your own project")
    st.caption("Build a 60-second interview answer using evidence from your project.")
    parts=[st.text_input(x) for x in ["Who had the problem?","What did you implement?","Which trade-off did you make?","What did you test or measure?"]]
    if all(s.strip() for s in parts):
        st.download_button("Save interview notes","\n\n".join(parts),"Interview_notes.txt")

def needed(p,t,goal):
    if p*100>=goal*t and t:
        return 0
    if goal==100:
        return 1 if not t else None
    return max(1,(goal*t-100*p+99-goal)//(100-goal))

def attendance(st,data,core):
    core.page_header(st,"Attendance Planner","Find the minimum classes you need and see what is still possible.","")
    a,b=st.columns(2)
    t=a.number_input("Classes held",0,100000,100)
    p=b.number_input("Classes attended",0,t,min(60,t)) if t else 0
    goal=a.slider("Target (%)",1,100,75)
    remaining=b.number_input("Classes remaining",0,100000,60)
    n=needed(p,t,goal)
    a,b,c=st.columns(3)
    a.metric("Current",f"{100*p/t:.2f}%" if t else "—")
    b.metric("Attend in a row",n if n is not None else "Impossible")
    c.metric("Best possible",f"{100*(p+remaining)/(t+remaining):.2f}%" if t+remaining else "—")
    minimum=max(0,(goal*(t+remaining)+99)//100-p)
    if not t+remaining:
        st.info("Enter at least one scheduled class.")
    elif minimum>remaining:
        st.warning("Even perfect attendance in the remaining classes cannot reach this target.")
    else:
        st.success(f"Attend at least {minimum} of the next {remaining} classes to finish at or above {goal}%. You can miss at most {remaining-minimum}.")
    st.caption("Assumes all classes carry the same weight. Calculations use unrounded percentages.")

PAGES=dict(zip([t[1] for t in TOOLS],[lab,course,career,attendance]))

TOOLS.insert(0,("📚","Case Practice","Solve 20 real-world problems with hints and answer-specific feedback."))
PAGES["Case Practice"]=practice.cases_page
ICONS["Case Practice"]=":material/psychology:"

def trace(values,target):
    lo,hi=0,len(values)-1
    while lo<=hi:
        mid=(lo+hi)//2
        yield lo,mid,hi
        if values[mid]==target:
            return
        if values[mid]<target:
            lo=mid+1
        else:
            hi=mid-1

def search_demo(st):
    with st.container(border=True):
        st.markdown("**Trace binary search**")
        values=[2,4,7,9,11,15,23,28,31]
        target=st.slider("Target value",1,32,11)
        steps=list(trace(values,target))
        step=st.select_slider("Comparison",options=list(range(1,len(steps)+1)),key=f"step_{target}") if len(steps)>1 else 1
        lo,mid,hi=steps[step-1]
        cells=[]
        for i,v in enumerate(values):
            bg,fg=("#086959","white") if i==mid else (("#c8eedb","#133d33") if lo<=i<=hi else ("#e5e7eb","#626b76"))
            cells.append(f'<b style="flex:1;text-align:center;background:{bg};color:{fg};border-radius:6px;padding:10px 0">{v}</b>')
        st.markdown('<div style="display:flex;gap:4px">'+"".join(cells)+"</div>",unsafe_allow_html=True)
        st.caption("Dark green = middle · Light green = remaining candidates · Grey = eliminated")
        if target==values[mid]:
            st.success(f"Found {target} at index {mid} after {step} comparisons.")
        elif step==len(steps):
            st.info(f"{target} is absent. The next search interval is empty.")
        else:
            st.write(f"Compare {target} with {values[mid]}. Keep the "+("left" if target<values[mid] else "right")+" side and advance one step.")
