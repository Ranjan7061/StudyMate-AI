"""Short Python tests. Preserve choice order and raw values for marking."""
from pathlib import Path
import random
import csv

with Path(__file__).with_name("python_mcq.psv").open(encoding="utf8") as source:
    BANK = tuple(dict(subject="Python", question=r["question"],
                      options=[r[k] for k in "ABCD"], correct=r[r["key"]],
                      explanation=r["explanation"], short=True)
                 for r in csv.DictReader(source,delimiter="|"))

LOOKUP = {(q["subject"], q["question"]):q for q in BANK}


def build(size, rng=None):
    if size==len(BANK):
        return list(BANK)
    return (rng or random).sample(BANK,size)


def question(st, item, number, key):
    from html import escape
    st.markdown(f'<div class="mcq-title">Q{number}. {escape(item["question"])}</div>',unsafe_allow_html=True)
    # Code spans protect Python punctuation from Markdown rendering.
    def label(value):
        letter="ABCD"[item["options"].index(value)]
        if item.get("short") and any(c in value for c in "#*_<>{}[]"):
            value=f"`{value}`"
        return f"{letter}. {value}"
    return st.radio(f"Question {number}", item["options"],format_func=label,
                    index=None,key=key,label_visibility="collapsed")


def setup(st):
    size=st.selectbox("Number of questions",[5,10,20,25,50],index=1,
                      format_func=lambda n: f"{n} questions · "+("Full test" if n==50 else "Short test"),
                      key="python_size")
    st.caption("1 mark per question · No negative marking · Full test follows Q1–Q50 in order.")
    return size,st.button("Start Test",type="primary",key="python_start")


def written(st):
    """Short written practice is self-reviewed, separate from objective scores."""
    import secrets
    amount=st.selectbox("Short questions",[5,10],key="written_size")
    st.caption("Write a word or one line per question. Compare your answers after submitting.")
    if st.button("Start Test",type="primary",key="written_start"):
        st.session_state.written_test={"items":build(amount),"id":secrets.token_hex(8)}
    test=st.session_state.get("written_test")
    if not test:
        return
    if "answers" not in test:
        with st.form("write_"+test["id"]):
            answers=[st.text_input(f"Q{i}. {q['question']}",key=f"written_{test['id']}_{i}",max_chars=300)
                     for i,q in enumerate(test["items"],1)]
            submit=st.form_submit_button("Submit Test",type="primary",width="stretch")
        if submit:
            if not all(x.strip() for x in answers):
                st.warning("Complete every short answer first.")
                return
            test["answers"]=answers
            st.rerun()
        return
    st.subheader("Check your answers")
    st.caption("Self-review only. Equivalent wording is possible. This practice does not change quiz accuracy.")
    for i,(item,reply) in enumerate(zip(test["items"],test["answers"]),1):
        with st.container(border=True):
            st.write(f"Q{i}. {item['question']}")
            st.text("Your answer · "+reply)
            st.text("Model answer · "+item["correct"])
            st.text(item["explanation"])
