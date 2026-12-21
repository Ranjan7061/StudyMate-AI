"""Run the public Python test, incomplete submission, marking, retry and mock test."""
from streamlit.testing.v1 import AppTest
import mcq

expected="C B B A C B C B B B C C C A B B B C B C B C C B A A B C B C C B C B B A B B B B B C A A C C A B C B".split()
assert len(mcq.BANKS) == 20 and len(mcq.LOOKUP) == 1000
assert len(mcq.BANK) == len(expected) == 50
for subject, items in mcq.BANKS.items():
    assert len(items) == 50
    for n in (5, 10, 20, 25, 50):
        assert len({q["question"] for q in mcq.build(n, subject=subject)}) == n
    for q in items:
        assert q["subject"] == subject and q["explanation"]
        assert len(set(q["options"])) == len(q["options"]) == 4
        assert q["correct"] in q["options"]
        assert mcq.LOOKUP[subject, q["question"]] == q
for n in (5,10,20,25,50):
    assert len({q["question"] for q in mcq.build(n)})==n
for key,q in zip(expected,mcq.BANK):
    assert len(set(q["options"]))==4
    assert q["correct"]==q["options"]["ABCD".index(key)]
    assert q["explanation"]
a=AppTest.from_file("cloud.py",default_timeout=100)
def render():
    a.run()
    assert not a.exception,[e.value for e in a.exception]
def click(label):
    next(b for b in a.button if b.label==label).click()
    render()
render()
click("MCQ Test")
a.selectbox(key="python_size").select(50)
render()
click("Start Test")
assert len(a.radio)==50
for r in a.radio:
    assert [x[:2] for x in r.options]==["A.","B.","C.","D."]
assert a.radio[0].options[2]=="C. Guido van Rossum"
a.radio[0].set_value("Dennis Ritchie")
click("Submit Test")
assert a.warning and not a.session_state.get("quiz_history",[])
for i,q in enumerate(mcq.BANK[1:],1):
    a.radio[i].set_value(q["correct"])
click("Submit Test")
assert a.session_state.quiz_history[-1]["score"]==49
assert len(a.radio)==0
click("Retry only missed questions (1)")
assert len(a.radio)==1
a.radio[0].set_value("Guido van Rossum")
click("Submit Test")
assert a.session_state.quiz_history[-1]["score"]==1
print("Full test and retry passed")
a.session_state.navigation="Mock Test"
render()
a.selectbox(key="mock_source").select("Subject MCQs")
render()
a.selectbox(key="mock_mcq_subject").select("Networking")
render()
click("Start new mock test")
assert a.session_state.mock_test["subject"] == "Networking"
assert len(a.radio)==10
for r,q in zip(a.radio,a.session_state.mock_test["items"]):
    r.set_value(q["correct"])
click("Submit Test")
assert a.session_state.quiz_history[-1]["score"]==10
print("PASS")
a.session_state.navigation="MCQ & Quiz"
render()
a.selectbox(key="quiz_source").select("Short answers")
render()
click("Start Test")
assert len(a.text_input)==5
before=len(a.session_state.quiz_history)
for field in a.text_input:
    field.set_value("practice")
click("Submit Test")
assert len(a.session_state.quiz_history)==before
assert a.session_state.written_test["answers"]==["practice"]*5
print("Short answers passed")

a.selectbox(key="short_subject").select("DBMS")
render()
assert not a.text_input
click("Start Test")
assert all(q["subject"]=="DBMS" for q in a.session_state.written_test["items"])
a.selectbox(key="quiz_source").select("Subject MCQs")
render()
a.selectbox(key="python_size").select(50)
render()
click("Start Test")
assert len(a.radio)==50
for r,q in zip(a.radio,mcq.BANKS["DBMS"]):
    r.set_value(q["correct"])
click("Submit Test")
assert a.session_state.quiz_history[-1]["score"]==50
print("DBMS full test passed")
