from streamlit.testing.v1 import AppTest
import app
a=AppTest.from_file("app.py",default_timeout=60)
def run():
    a.run()
    assert not a.exception,[str(e.value) for e in a.exception]
def page(name):
    a.session_state["navigation"]=name
    run()
    print(name,flush=True)
def button(label):
    next(x for x in a.button if x.label==label).click()
    run()
run()
page("Case Practice")
a.radio[0].set_value("Student ID only")
run()
button("Check answer")
assert a.warning
button("Try again")
a.radio[0].set_value("Student ID and course ID together")
run()
button("Check answer")
assert a.success
button("Next case")
page("Concept Lab")
a.radio[0].set_value("(24, Asha)")
run()
assert "Primary key" in a.session_state["extra_progress"]["lab_done"]
button("Next concept")
page("Course Builder")
a.multiselect[0].set_value(a.multiselect[0].options[:6])
run()
button("Save unit")
page("MCQ & Quiz")
a.selectbox(key="quiz_source").select("All subjects · Question bank")
run()
a.selectbox(key="unit_standard").select(a.selectbox(key="unit_standard").options[1])
run()
button("Generate new quiz")
assert len(a.session_state["quiz"])==5
for i,q in enumerate(a.session_state["quiz"]):
    a.radio[i].set_value(q["correct"] if i else next(v for v in q["options"] if v!=q["correct"]))
button("Submit Test")
button("Schedule missed questions for tomorrow")
assert len(a.session_state["extra_progress"]["reviews"])==1
button("Retry only missed questions (1)")
assert len(a.session_state["quiz"])==1
a.radio[0].set_value(a.session_state["quiz"][0]["correct"])
button("Submit Test")
assert app.mistake_records(a.session_state["quiz_history"])[0]["Status"]=="Corrected"
page("AI Chatbot")
button("Primary key kya hai")
button("example do")
assert "Asha" in a.session_state["messages"][-1]["content"]
button("Practice this concept")
page("Dashboard")
button("Visual binary search")
a.slider[0].set_value(23)
run()
a.select_slider[0].set_value(2)
run()
for name in app.PAGES:
    page(name)
print("PASS")
