"""StudyMate AI — local NLP-based educational study assistant.

Run from the project folder: python -m streamlit run app.py
The CSV file must contain: subject, question, answer.
"""

from io import BytesIO
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
import random
import re
import json
import secrets
import sqlite3
import sys
import advanced as studio
import acronym_glossary as glossary
import smart_calculator
import local_tutor
import learning
import practice
from functools import lru_cache
from contextlib import closing

import numpy as np
import pandas as pd
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


DATASET = Path(__file__).resolve().parent / "dataset.csv"
PERFORMANCE_DATASET = Path(__file__).resolve().parent / "performance_dataset.csv"
MULTILINGUAL_DATASET = Path(__file__).resolve().parent / "multilingual_dataset.csv"
PROGRESS_DB = Path(__file__).resolve().parent / ".studymate" / "learning_progress.sqlite3"
PERFORMANCE_FEATURES = [
    "study_hours", "previous_exam_marks", "attendance_percentage",
    "assignment_completion", "quiz_average", "topics_revised",
]
FEATURE_LABELS = {
    "study_hours": "Daily study hours",
    "previous_exam_marks": "Previous exam marks (%)",
    "attendance_percentage": "Attendance (%)",
    "assignment_completion": "Assignment completion (%)",
    "quiz_average": "Practice quiz average (%)",
    "topics_revised": "Topics revised (%)",
}
PERFORMANCE_MODELS = ["Random Forest", "Linear Regression"]
PAGES = [
    "Dashboard", "AI Chatbot", "Study Material", "PDF Assistant",
    "Notes Generator", "MCQ & Quiz", "Flashcards", "Answer Practice",
    "Performance Predictor", "Study Planner", "Revision Tracker",
    "Learning Analytics", "Smart Study Coach", "Adaptive AI Quiz",
    "Mistake Notebook", "Study Profile", "Multilingual Learning", "Document Tutor", "About",
]

TOOLS = [
    ("💬", "AI Chatbot", "Find study answers in the knowledge base."),
    ("📚", "Study Material", "Explore questions and answers by subject."),
    ("📄", "PDF Assistant", "Search and summarize PDF study notes."),
    ("📖", "Notes Generator", "Create downloadable notes and text summaries."),
    ("📝", "MCQ & Quiz", "Practice with randomized multiple-choice questions."),
    ("🗂️", "Flashcards", "Recall key concepts and mark mastered topics."),
    ("✍️", "Answer Practice", "Compare your written answer with a reference."),
    ("📈", "Performance Predictor", "Simulate marks, compare ML models, and get study suggestions."),
    ("📅", "Study Planner", "Build a subject-wise study schedule."),
    ("✅", "Revision Tracker", "Track topics you have completed."),
    ("📊", "Learning Analytics", "Review quiz results and study progress."),
    ("💡", "Smart Study Coach", "Get personalized practice suggestions."),
    ("🎯", "Adaptive AI Quiz", "Practice weak topics and explore new questions."),
    ("📓", "Mistake Notebook", "Review incorrect answers and corrections."),
    ("👤", "Study Profile", "Save and resume personal learning progress."),
    ("🌐", "Multilingual Learning", "Study in English, Hindi and Hinglish."),
    ("📑", "Document Tutor", "Ask questions and find explanations with sources."),
]

PAGES += [name for _, name, _ in studio.EXTRA_TOOLS]
TOOLS += studio.EXTRA_TOOLS + learning.TOOLS
PAGES += list(learning.PAGES)

# -------------------- DATA AND NLP --------------------

@lru_cache(maxsize=3)
def _read_question_bank(path, version):
    data = pd.read_csv(path, dtype=str).fillna("")
    required = ["subject", "question", "answer"]
    if not set(required).issubset(data.columns):
        raise ValueError("dataset.csv must contain subject, question, and answer columns.")
    for column in required:
        data[column] = data[column].str.strip()
    for field, default in (("kind","Curated concept"),("family","Concept Q&A"),("difficulty","Concept"),("explanation","")):
        if field not in data:
            data[field]=default
    data=data[required+["kind","family","difficulty","explanation"]]
    data = data[(data[required] != "").all(axis=1)].drop_duplicates(["subject","question"])
    if data.empty:
        raise ValueError("Please add at least one question and answer to dataset.csv.")
    return data.reset_index(drop=True)

def load_dataset(path=DATASET):
    path=Path(path)
    return _read_question_bank(str(path.resolve()),path.stat().st_mtime_ns).copy()

def concept_bank(data):
    if "kind" not in data:
        return data
    return data[data.kind!="Generated practice"]

def filter_bank(data,kind):
    if "kind" not in data or kind=="All questions":
        return data
    return concept_bank(data) if kind=="Concept Q&A" else data[data.kind=="Generated practice"]

def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


@lru_cache(maxsize=3)
def concept_index(questions):
    model=TfidfVectorizer(ngram_range=(1,2),stop_words="english")
    return model,model.fit_transform(questions)

def match_question(data, question):
    """Retrieve a stored answer using TF-IDF and cosine similarity."""
    handled, result = glossary.lookup_full_form(question)
    if handled:
        return pd.Series(result) if result is not None else None
    query = normalize(question)
    if not query:
        return None

    # Exact practice queries retain operators and numbers. Never fuzzy-match
    # a numerical exercise to a different calculation with different inputs.
    exact_query = question.casefold().strip().rstrip("?.।").strip()
    exact = data[data["question"].str.casefold().str.strip().str.rstrip("?.।").str.strip() == exact_query]
    if not exact.empty:
        row=exact.iloc[0].copy()
        if row.get("kind")=="Generated practice" and row.get("explanation"):
            row["answer"]=row["answer"]+"\n\n"+row["explanation"]
        return row
    calculated=smart_calculator.solve_question(question)
    if calculated is not None:
        return pd.Series(calculated)
    # Only concept answers participate in fuzzy NLP retrieval.
    data=concept_bank(data)
    aliases = {"ai":"artificial intelligence","ml":"machine learning","dl":"deep learning",
               "what is ai":"what is artificial intelligence","what is ml":"what is machine learning",
               "what is dl":"what is deep learning"}
    query=aliases.get(query,query)
    exact=data[data["question"].map(normalize)==query]
    if not exact.empty:
        return exact.iloc[0]
    if re.search(r"\d+\s*[+*/%−-]\s*\d+|\b(?:calculate|compute|evaluate|convert|solve)\b.*\d",question,flags=re.I):
        return None
    if data.empty:return None
    try:
        model,vectors = concept_index(tuple(data["question"]))
    except ValueError:
        return None
    scores = cosine_similarity(model.transform([query]), vectors)[0]
    best = int(scores.argmax())
    if scores[best] < 0.25:
        return None
    return data.iloc[best]


def extract_pdf(file_bytes):
    reader = PdfReader(BytesIO(file_bytes))
    if reader.is_encrypted and reader.decrypt("") == 0:
        raise ValueError("Please upload an unlocked PDF.")
    if len(reader.pages) > 150:
        raise ValueError("Please upload a PDF with no more than 150 pages.")

    passages = []
    for number, page in enumerate(reader.pages, start=1):
        words = (page.extract_text() or "").split()
        for start in range(0, len(words), 150):
            passages.append((number, " ".join(words[start:start + 180])))
    return passages


def search_pdf(passages, question):
    if not passages or not question.strip():
        return None
    model = TfidfVectorizer(stop_words="english")
    try:
        vectors = model.fit_transform([text for _, text in passages])
    except ValueError:
        return None

    scores = cosine_similarity(model.transform([question]), vectors)[0]
    best = int(scores.argmax())
    return passages[best] if scores[best] > 0 else None


def make_quiz(data, subject, count, rng=None, preferred_keys=None):
    """Generate shuffled MCQs, preferring distractors from the same subject."""
    rng = rng or random.Random()
    pool = data if subject == "All Subjects" else data[data["subject"] == subject]
    if preferred_keys is not None:
        pool = pool[[key in preferred_keys for key in zip(pool["subject"], pool["question"])]]
    pool = pool.drop_duplicates(subset=["subject", "question"]).reset_index(drop=True)
    rows = learning.balanced(pool,count,rng)
    all_answers = list(data["answer"].unique())
    if len(all_answers) < 4:
        return []

    subject_answers = {
        name: group["answer"].unique().tolist()
        for name, group in data.groupby("subject")
    }
    if "kind" in data:
        family_answers={name:group["answer"].unique().tolist() for name,group in data[data.kind=="Generated practice"].groupby("family")}
        concept_answers={name:group["answer"].unique().tolist() for name,group in concept_bank(data).groupby("subject")}
    else:
        family_answers={};concept_answers=subject_answers
    quiz = []
    for index in rows:
        row = pool.iloc[index]
        correct = row["answer"]
        generated=row.get("kind")=="Generated practice"
        choices=family_answers.get(row.get("family"),[]) if generated else concept_answers.get(row["subject"],subject_answers[row["subject"]])
        distractors = [answer for answer in choices if normalize(answer) != normalize(correct)]
        # Prefer plausible subject-related alternatives, keeping options distinct.
        unique = {}
        for answer in distractors:
            unique.setdefault(normalize(answer), answer)
        distractors = list(unique.values())
        if len(distractors) < 3 and generated:
            # A short pool may have fewer than four family results. Use plausible
            # nearby integer options only where the answer is a plain integer.
            if re.fullmatch(r"-?\d+",correct):
                for offset in (1,2,-1,3,-2):
                    candidate=str(int(correct)+offset)
                    if int(candidate)>=0 and normalize(candidate) not in unique and candidate!=correct:
                        distractors.append(candidate);unique[normalize(candidate)]=candidate
        if len(distractors) < 3:
            for answer in all_answers:
                if normalize(answer) != normalize(correct) and normalize(answer) not in unique:
                    distractors.append(answer)
                    unique[normalize(answer)] = answer
        if len(distractors) < 3:
            continue
        options = rng.sample(distractors, 3) + [correct]
        rng.shuffle(options)
        quiz.append({
            "question": row["question"], "subject": row["subject"],
            "correct": correct, "options": options, "explanation":row.get("explanation",""),
        })
    return quiz


def quiz_document(quiz, subject, answer_key=False):
    """Make a printable plain-text MCQ paper or separate answer key."""
    heading = "ANSWER KEY" if answer_key else "PRACTICE QUESTION PAPER"
    lines = [f"STUDYMATE AI — {heading}", f"Subject: {subject}",
             f"Questions: {len(quiz)}", ""]
    for index, item in enumerate(quiz, 1):
        if answer_key:
            letter = "ABCD"[item["options"].index(item["correct"])]
            lines.extend([f"{index}. {item['question']}",f"{letter} — {item['correct']}"])
            if item.get("explanation"):
                lines.append(item["explanation"])
            elif item["question"] in learning.BY_QUESTION:
                lines.append(learning.BY_QUESTION[item["question"]]["example"])
            lines.append("")
        else:
            lines.append(f"{index}. {item['question']}")
            for letter, option in zip("ABCD", item["options"]):
                lines.append(f"   {letter}. {option}")
            lines.append("")
    return "\n".join(lines)


def make_notes(data, subject):
    selected = data[data["subject"] == subject]
    lines = [f"# {subject} Study Notes", ""]
    for _, row in selected.iterrows():
        lines.extend([f"## {row['question']}", row["answer"], ""])
    return "\n".join(lines)


def summarize(text, count):
    """Extract important original sentences; this does not invent new facts."""
    sentences = [
        item.strip()
        for item in re.split(r"(?<=[.!?।])\s+|\n+", text.strip())
        if item.strip()
    ][:300]
    sentences = list(dict.fromkeys(sentences))
    if len(sentences) <= count:
        return sentences

    try:
        vectors = TfidfVectorizer().fit_transform(sentences)
        centroid = np.asarray(vectors.mean(axis=0))
        scores = cosine_similarity(vectors, centroid)[:, 0]
        indices = sorted(np.argsort(-scores)[:count])
        return [sentences[index] for index in indices]
    except ValueError:
        return sentences[:count]


def build_plan(data, subjects, days, minutes):
    if not subjects:
        return pd.DataFrame(columns=["Day", "Subject", "Topic", "Minutes"])
    base, extra = divmod(minutes, len(subjects))
    schedule = []
    for day in range(1, days + 1):
        for index, subject in enumerate(subjects):
            topics = data[data["subject"] == subject]["question"].tolist()
            if topics:
                schedule.append({
                    "Day": day,
                    "Subject": subject,
                    "Topic": topics[(day - 1) % len(topics)],
                    "Minutes": base + int(index < extra),
                })
    return pd.DataFrame(schedule)


# -------------------- ADVANCED LEARNING AND ML --------------------

def topic_id(subject, question):
    return sha256(f"{subject}|{question}".encode("utf-8")).hexdigest()[:24]


def train_performance_model(path=PERFORMANCE_DATASET, version=None):
    """Fit two regressors to synthetic examples using one held-out test split."""
    frame = pd.read_csv(path)
    columns = PERFORMANCE_FEATURES + ["assessment_score"]
    if not set(columns).issubset(frame.columns):
        raise ValueError("The updated performance_dataset.csv is required. Use the complete Prediction Studio ZIP.")
    frame = frame[columns].apply(pd.to_numeric, errors="raise").dropna()
    if len(frame) < 50:
        raise ValueError("At least 50 complete simulated training examples are required.")
    if not np.isfinite(frame.to_numpy()).all():
        raise ValueError("The performance dataset contains invalid numeric values.")
    X = frame[PERFORMANCE_FEATURES]
    y = frame["assessment_score"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    models = {
        "Random Forest": RandomForestRegressor(
            n_estimators=120, max_depth=10, min_samples_leaf=3,
            random_state=42, n_jobs=1,
        ),
        "Linear Regression": LinearRegression(),
    }
    results = {}
    for name, model in models.items():
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        if name == "Random Forest":
            importance = model.feature_importances_
        else:
            # Absolute standardized input contributions; not causal effects.
            importance = np.abs(model.coef_ * X_train.std(ddof=0).to_numpy())
            total = importance.sum()
            importance = importance / total if total else importance
        results[name] = {
            "model": model,
            "mae": float(mean_absolute_error(y_test, pred)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, pred))),
            "r2": float(r2_score(y_test, pred)),
            "comparison": pd.DataFrame({
                "Actual score": y_test.to_numpy(), "Predicted score": pred,
                "Residual": y_test.to_numpy() - pred,
            }),
            "importance": pd.DataFrame({
                "Input": [FEATURE_LABELS[key] for key in PERFORMANCE_FEATURES],
                "Relative importance": importance,
            }).sort_values("Relative importance"),
        }
    return {
        "frame": frame, "models": results, "samples": len(frame),
        "train_samples": len(X_train), "test_samples": len(X_test),
    }


def predict_practice_score(training, values, algorithm="Random Forest"):
    model = training["models"][algorithm]["model"]
    row = pd.DataFrame([[values[k] for k in PERFORMANCE_FEATURES]], columns=PERFORMANCE_FEATURES)
    return round(float(np.clip(model.predict(row)[0], 0, 100)), 1)


def demo_grade(score):
    for threshold, grade in [(90, "A+"), (80, "A"), (70, "B+"),
                             (60, "B"), (50, "C"), (40, "D")]:
        if score >= threshold:
            return grade
    return "F"


def scenario_benchmark(frame, values):
    means = frame[PERFORMANCE_FEATURES].mean()
    rows = []
    for key in PERFORMANCE_FEATURES:
        multiplier = 100 / 6 if key == "study_hours" else 1
        label = "Study duration (scaled)" if key == "study_hours" else FEATURE_LABELS[key]
        rows.append({"Input": label, "Scenario": round(values[key] * multiplier, 1),
                     "Synthetic mean": round(float(means[key]) * multiplier, 1)})
    return pd.DataFrame(rows)


def learning_suggestions(values):
    # Rule-based study strategies, not model-derived causal advice.
    suggestions = []
    if values["previous_exam_marks"] < 75:
        suggestions.append("Review previous exam errors by topic and retry a few questions without looking at the answers.")
    if values["quiz_average"] < 75:
        suggestions.append("Use the MCQ and Answer Practice tools to identify concepts that need more practice.")
    if values["topics_revised"] < 75:
        suggestions.append("Choose a few unrevised topics in the Revision Tracker and use flashcards for active recall.")
    if values["assignment_completion"] < 75:
        suggestions.append("List unfinished assignments and work through them in manageable steps. Ask your instructor if instructions are unclear.")
    if values["attendance_percentage"] < 75:
        suggestions.append("Review material from missed classes and ask a teacher for guidance on important topics.")
    suggestions.append("Use short, focused study sessions with regular breaks. Adjust the plan to your own schedule rather than chasing a predicted number.")
    return suggestions


def compare_answer(user_answer, reference):
    """Surface text overlap, not a grade or a judgment of factual accuracy."""
    if not user_answer.strip():
        return 0.0, [], []
    if learning.warning(user_answer,reference):
        return 0.0, [], ["Review possible change in meaning"]
    model = TfidfVectorizer(ngram_range=(1, 2),token_pattern=r"(?u)\b\w+\b")
    try:
        matrix = model.fit_transform([reference, user_answer])
        similarity = float(cosine_similarity(matrix[0], matrix[1])[0, 0])
    except ValueError:
        similarity = 0.0
    words = TfidfVectorizer(stop_words="english").build_analyzer()
    ref_words = set(words(reference))
    user_words = set(words(user_answer))
    return round(similarity * 100, 1), sorted(ref_words & user_words), sorted(ref_words - user_words)


def quiz_record(quiz_id, subject, questions, answers, mode="standard"):
    results = []
    for question, answer in zip(questions, answers):
        results.append({
            "subject": question.get("subject", subject),
            "question": question["question"],
            "correct": answer == question["correct"],
            "given_answer": answer, "reference_answer": question["correct"],
        })
    return {
        "id": quiz_id, "subject": subject, "mode": mode,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "score": sum(item["correct"] for item in results),
        "total": len(results), "results": results,
    }


def subject_stats(history, subjects):
    result = []
    for subject in subjects:
        items = [
            item for attempt in history for item in attempt["results"]
            if item["subject"] == subject
        ]
        correct = sum(item["correct"] for item in items)
        result.append({
            "Subject": subject, "Attempted": len(items),
            "Correct": correct,
            "Accuracy": round(100 * correct / len(items), 1) if items else None,
        })
    return pd.DataFrame(result)


def study_recommendations(data, history, revision_done):
    stats = subject_stats(history, list(data["subject"].unique()))
    # Incorrect answers first, then topics not yet tested.
    tested = stats[stats["Attempted"] > 0].sort_values(["Accuracy", "Attempted"])
    untested = stats[stats["Attempted"] == 0]
    ordered = pd.concat([tested, untested], ignore_index=True)
    recommendations = []
    for _, row in ordered.iterrows():
        subject = row["Subject"]
        subject_data = data[data["subject"] == subject]
        recent_wrong = {
            item["question"] for attempt in history for item in attempt["results"]
            if item["subject"] == subject and not item["correct"]
        }
        topics = [
            question for question in subject_data["question"].tolist()
            if topic_id(subject, question) not in revision_done
        ]
        priority = [q for q in topics if q in recent_wrong]
        priority += [q for q in topics if q not in recent_wrong]
        reason = (
            f"Practice accuracy: {row['Accuracy']:.0f}% across {int(row['Attempted'])} answers."
            if row["Attempted"] else "No quiz attempts for this subject yet."
        )
        recommendations.append({"subject": subject, "reason": reason, "topics": priority[:3]})
    return recommendations



# -------------------- PERSONAL LEARNING & PERSISTENCE --------------------

def progress_snapshot(st):
    return {
        "quiz_history": st.session_state.get("quiz_history", []),
        "revision_done": sorted(st.session_state.get("revision_done", set())),
        "flashcard_mastered": sorted(st.session_state.get("flashcard_mastered", set())),
        "extra": studio.snapshot(st),
    }


def profile_connection(path=PROGRESS_DB):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.execute("""CREATE TABLE IF NOT EXISTS profiles (
        code_hash TEXT PRIMARY KEY, progress TEXT NOT NULL, updated TEXT NOT NULL
    )""")
    return conn


def profile_hash(code):
    return sha256(code.strip().encode("utf-8")).hexdigest()


def create_profile(progress, path=PROGRESS_DB):
    code = secrets.token_urlsafe(24)
    with closing(profile_connection(path)) as conn, conn:
        conn.execute("INSERT INTO profiles VALUES (?, ?, ?)",
                     (profile_hash(code), json.dumps(progress, ensure_ascii=False),
                      datetime.now().isoformat()))
    return code


def save_profile(key, progress, path=PROGRESS_DB):
    with closing(profile_connection(path)) as conn, conn:
        result = conn.execute("UPDATE profiles SET progress=?, updated=? WHERE code_hash=?",
                              (json.dumps(progress, ensure_ascii=False), datetime.now().isoformat(), key))
        if result.rowcount != 1:
            raise ValueError("Saved profile is no longer available.")


def load_profile(code, path=PROGRESS_DB):
    if not code.strip() or len(code) > 128:
        return None
    with closing(profile_connection(path)) as conn:
        row = conn.execute("SELECT progress FROM profiles WHERE code_hash=?",
                           (profile_hash(code),)).fetchone()
    return json.loads(row[0]) if row else None


def sync_progress(st):
    key = st.session_state.get("profile_key")
    if key:
        try:
            save_profile(key, progress_snapshot(st))
            st.session_state.pop("progress_error", None)
        except (OSError, sqlite3.Error, ValueError) as exc:
            st.session_state.progress_error = "Progress could not be saved. Retry from Study Profile."


def apply_progress(st, progress):
    # Keep learning sessions isolated when switching saved profiles.
    for key in list(st.session_state.keys()):
        if (key.startswith(("case_", "retry_", "rev_", "answer_", "check_", "pick_", "draft_","show_","lab_","chat_topic")) or key in {
            "quiz", "quiz_id", "quiz_subject", "quiz_result", "quiz_mode",
            "messages", "flash_mode", "flash_index", "flash_revealed",
            "document_result", "progress_error", "profile_code", "answer_feedback",
            "tutor_upload", "tutor_question", "resume_profile",
        }):
            del st.session_state[key]
    st.session_state.quiz_history = progress.get("quiz_history", [])
    st.session_state.revision_done = set(progress.get("revision_done", []))
    st.session_state.flashcard_mastered = set(progress.get("flashcard_mastered", []))
    studio.apply(st, progress)


def study_profile_page(st):
    if st.session_state.get("account_username"):
        page_header(st, "Personal study profile", "Manage your registered account and its saved learning history.", "👤")
        st.success("Your progress is connected to your signed-in account.")
        st.download_button("Export progress backup", json.dumps(progress_snapshot(st), ensure_ascii=False, indent=2),
                           file_name="StudyMate_Progress.json", mime="application/json")
        st.button("Manage account and delete saved data", on_click=navigate, args=(st, "Account & Settings"))
        return
    page_header(st, "Personal Study Profile", "Save your quizzes, mistakes and revision. Use a private code to resume later.", "👤")
    st.info("Saved profiles use a private recovery code. No name, email or password is required. Keep your code private. Chat messages and uploaded documents are not stored.")
    if st.session_state.get("profile_key"):
        st.success("Saved profile connected — progress is saved automatically.")
        if st.session_state.get("profile_code"):
            st.caption("Copy and keep this recovery code somewhere private. It grants access to your saved progress.")
            st.code(st.session_state.profile_code, language=None)
        cols = st.columns(3)
        snapshot = progress_snapshot(st)
        cols[0].metric("Saved quizzes", len(snapshot["quiz_history"]))
        cols[1].metric("Revised topics", len(snapshot["revision_done"]))
        cols[2].metric("Mastered cards", len(snapshot["flashcard_mastered"]))
        st.download_button("Export progress backup", json.dumps(snapshot, ensure_ascii=False, indent=2),
                           file_name="StudyMate_Progress.json", mime="application/json")
        if st.button("Save now", type="primary"):
            sync_progress(st)
            if not st.session_state.get("progress_error"):
                st.success("Progress saved.")
        if st.button("Disconnect profile"):
            sync_progress(st)
            if not st.session_state.get("progress_error"):
                studio.reset_session(st, sys.modules[__name__], {})
                st.rerun()
    else:
        left, right = st.columns(2)
        with left, st.container(border=True):
            st.subheader("Create saved profile")
            st.write("Save the learning progress from this session and receive a private recovery code.")
            if st.button("Create saved profile", type="primary"):
                try:
                    code = create_profile(progress_snapshot(st))
                    st.session_state.profile_key = profile_hash(code)
                    st.session_state.profile_code = code
                    st.rerun()
                except (OSError, sqlite3.Error, ValueError):
                    st.error("Unable to create a profile. Check whether the app folder is writable.")
        with right, st.container(border=True):
            st.subheader("Resume saved profile")
            st.caption("Resuming replaces unsaved session progress.")
            with st.form("resume_profile"):
                code = st.text_input("Private recovery code", type="password", max_chars=128)
                resume = st.form_submit_button("Resume profile")
            if resume:
                try:
                    progress = load_profile(code)
                    if progress is None:
                        st.error("Profile code not found on this installation.")
                    else:
                        studio.reset_session(st, sys.modules[__name__], progress, key=profile_hash(code))
                        st.session_state.navigation = "Study Profile"
                        st.rerun()
                except (OSError, sqlite3.Error, ValueError):
                    st.error("Unable to read the saved profile.")
    st.caption("Storage: local SQLite database. On cloud hosting, a reset or redeployment may erase the local database; use a persistent database for production. Avoid editing one profile in multiple tabs at once.")


def mistake_records(history):
    records = {}
    for attempt in history:
        for item in attempt.get("results", []):
            key = (item["subject"], item["question"])
            if not item["correct"]:
                old = records.get(key, {})
                records[key] = {
                    "Subject": key[0], "Question": key[1],
                    "Mistakes": old.get("Mistakes", 0) + 1,
                    "Last incorrect answer": item.get("given_answer", "Not recorded"),
                    "Reference answer": item.get("reference_answer", ""),
                    "Last mistake": attempt.get("time", ""),
                    "Status": "Needs practice",
                }
            elif key in records:
                records[key]["Status"] = "Corrected"
    return list(records.values())


def make_adaptive_quiz(data, subject, count, history, rng=None, option_bank=None):
    rng = rng or random.Random()
    pool = data if subject == "All Subjects" else data[data["subject"] == subject]
    keys = list(dict.fromkeys(zip(pool["subject"], pool["question"])))
    last = {}
    misses = {}
    for attempt in history:
        for item in attempt.get("results", []):
            key = (item["subject"], item["question"])
            last[key] = item["correct"]
            if not item["correct"]:
                misses[key] = misses.get(key, 0) + 1
    weak = [key for key in keys if last.get(key) is False]
    rng.shuffle(weak)
    weak.sort(key=lambda key: misses[key], reverse=True)
    new = [key for key in keys if key not in last]
    mastered = [key for key in keys if last.get(key) is True]
    rng.shuffle(new)
    rng.shuffle(mastered)
    # Prioritize unresolved mistakes, then broaden coverage with unseen topics.
    limit = min(count, len(keys))
    focus = min(len(weak), max(1, round(limit * .7))) if limit else 0
    if "kind" in pool and new:
        fresh=pool[[(s,q) not in last for s,q in zip(pool.subject,pool.question)]]
        new=list(zip(fresh.subject,fresh.question))
        new=[new[i] for i in learning.balanced(fresh,limit-focus,rng)]
    selected = (weak[:focus] + new + weak[focus:] + mastered)[:limit]
    quiz = make_quiz(data if option_bank is None else option_bank, subject, limit, rng, preferred_keys=set(selected))
    for item in quiz:
        key = (item["subject"], item["question"])
        item["adaptive_focus"] = "Weak topic" if last.get(key) is False else ("New topic" if key not in last else "Review")
    return quiz


def mistake_notebook_page(st, data):
    page_header(st, "Mistake Notebook", "Your wrong quiz answers are collected here. Review them and try again.", "📓")
    rows = mistake_records(st.session_state.get("quiz_history", []))
    if not rows:
        st.info("Take a regular or adaptive quiz first. Incorrect answers will appear here automatically.")
        st.button("Start practice", on_click=navigate, args=(st, "MCQ & Quiz"))
        return
    references = {(row.subject, row.question): row.answer for row in data.itertuples()}
    for row in rows:
        row["Reference answer"] = row["Reference answer"] or references.get((row["Subject"], row["Question"]), "Reference unavailable")
    c1, c2, c3 = st.columns(3)
    c1.metric("Mistake topics", len(rows))
    c2.metric("Need practice", sum(row["Status"] == "Needs practice" for row in rows))
    c3.metric("Corrected topics", sum(row["Status"] == "Corrected" for row in rows))
    first, second = st.columns(2)
    subject = first.selectbox("Filter subject", ["All Subjects"] + sorted({row["Subject"] for row in rows}))
    status = second.selectbox("Filter status", ["All", "Needs practice", "Corrected"])
    filtered = [row for row in rows if (subject == "All Subjects" or row["Subject"] == subject)
                and (status == "All" or row["Status"] == status)]
    unresolved=[(r["Subject"],r["Question"]) for r in filtered if r["Status"]=="Needs practice"]
    if unresolved:
        st.button(f"Retry filtered mistakes ({min(len(unresolved),20)})",type="primary",on_click=practice.retry,args=(st,unresolved[:20]))
    st.button("Start adaptive quiz",on_click=navigate,args=(st,"Adaptive AI Quiz"))
    st.download_button("Download mistake notebook", pd.DataFrame(rows).to_csv(index=False),
                       file_name="Mistake_Notebook.csv", mime="text/csv")
    if not filtered:
        st.info("No mistakes match this filter.")
    for row in filtered:
        with st.expander(f"{row['Status']} · {row['Subject']} · {row['Question']}"):
            st.caption(f"Incorrect attempts: {row['Mistakes']} · Last mistake: {row['Last mistake']}")
            st.write("Your last incorrect answer:", row["Last incorrect answer"])
            st.write("Reference answer:", row["Reference answer"])
    st.caption("A correct answer in a later quiz marks the topic corrected; its previous mistakes stay in the notebook.")


# -------------------- MULTILINGUAL STUDY --------------------

LANGUAGE_FIELDS = {"English": ("question", "answer"), "Hindi": ("question_hi", "answer_hi"),
                   "Hinglish": ("question_hinglish", "answer_hinglish")}


def load_multilingual(path=MULTILINGUAL_DATASET):
    data = pd.read_csv(path, dtype=str).fillna("")
    required = {"subject", "question", "answer", "question_hi", "answer_hi",
                "question_hinglish", "answer_hinglish"}
    if not required.issubset(data.columns):
        raise ValueError("Multilingual dataset columns are missing.")
    return data[(data[list(required)] != "").all(axis=1)].drop_duplicates(["subject", "question"])


def match_multilingual(data, query, language):
    handled, result = glossary.lookup_full_form(query)
    if handled:
        return pd.Series(result) if result is not None else None
    calculated=smart_calculator.solve_question(query)
    if calculated is not None:
        return pd.Series(calculated)
    if not query.strip() or data.empty:
        return None
    qfield, _ = LANGUAGE_FIELDS[language]
    # Character-level TF-IDF supports Devanagari and Roman script without
    # relying on English-only tokenization.
    texts = []
    indices = []
    for idx, row in data.iterrows():
        for field in dict.fromkeys([qfield, "question", "question_hi", "question_hinglish"]):
            texts.append(row[field])
            indices.append(idx)
    exact = query.strip().casefold().rstrip("?।")
    for idx, text in zip(indices, texts):
        if exact == text.strip().casefold().rstrip("?।"):
            return data.loc[idx]
    try:
        model = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
        vectors = model.fit_transform(texts)
        scores = cosine_similarity(model.transform([query]), vectors)[0]
    except ValueError:
        return None
    best = int(scores.argmax())
    return data.loc[indices[best]] if scores[best] >= .38 else None


def multilingual_page(st, data):
    page_header(st, "Multilingual Learning", "Choose English, Hindi or Hinglish to study.", "🌐")
    try:
        local = load_multilingual()
    except (OSError, ValueError, pd.errors.ParserError):
        st.error("Keep multilingual_dataset.csv in the project folder.")
        return
    c1, c2, c3 = st.columns([1, 1, 2])
    language = c1.selectbox("Study language", list(LANGUAGE_FIELDS), key="ml_language")
    subject = c2.selectbox("Subject", ["All Subjects"] + list(data["subject"].unique()), key="ml_subject")
    query = c3.text_input("Search study content", key="ml_search")
    source = data if language == "English" else local
    qfield, afield = LANGUAGE_FIELDS[language]
    st.caption(f"{len(data)} English topics · {len(local)} topics translated into both Hindi and Hinglish. Translations are curated, not generated live.")
    selected = source if subject == "All Subjects" else source[source["subject"] == subject]
    if query.strip():
        selected = selected[selected[qfield].str.contains(query.strip(), case=False, regex=False) |
                            selected[afield].str.contains(query.strip(), case=False, regex=False) |
                            selected["question"].str.contains(query.strip(), case=False, regex=False)]
    st.write(f"**{len(selected)} matching topics**")
    if selected.empty:
        st.info("No matching translated topic. Try English or a different search.")
        return
    contents = "\n\n".join(f"{r[qfield]}\n{r[afield]}" + (f"\nEnglish: {r['question']}\n{r['answer']}" if language != "English" else "") for _, r in selected.iterrows())
    st.download_button("Download bilingual learning content" if language != "English" else "Download learning content",
                       contents, file_name=f"StudyMate_{language}_Notes.txt", mime="text/plain")
    # Paginate to avoid rendering 1,000 expanders at once.
    pages = max(1, (len(selected) + 24) // 25)
    page = st.selectbox("Page", range(1, pages + 1), key=f"ml_page_{language}_{subject}_{query}")
    for _, row in selected.iloc[(page - 1) * 25:page * 25].iterrows():
        with st.expander(row[qfield]):
            st.write(row[afield])
            if language != "English":
                st.caption(f"English reference: {row['question']}")
                st.write(row["answer"])


# -------------------- DOCUMENT EVIDENCE TUTOR --------------------

def read_tutor_document(name, payload):
    if len(payload) > 15 * 1024 * 1024:
        raise ValueError("Please use a file smaller than 15 MB.")
    if name.lower().endswith(".pdf"):
        return [(f"Page {page}", text) for page, text in extract_pdf(payload)]
    if name.lower().endswith(".txt"):
        if len(payload) > 1024 * 1024:
            raise ValueError("Please use a text file smaller than 1 MB.")
        words = payload.decode("utf-8-sig").split()
        return [(f"Section {i // 150 + 1}", " ".join(words[i:i + 180]))
                for i in range(0, len(words), 150)]
    raise ValueError("Supported files: PDF and UTF-8 TXT.")


def tutor_evidence(passages, question, limit=3):
    if not passages or not question.strip():
        return []
    try:
        model = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=40000)
        matrix = model.fit_transform([content for _, content in passages])
        scores = cosine_similarity(model.transform([question]), matrix)[0]
    except ValueError:
        return []
    results = []
    seen = set()
    for idx in np.argsort(scores)[::-1]:
        if len(results) >= limit or scores[idx] < .07:
            break
        source, excerpt = passages[int(idx)]
        if excerpt in seen:
            continue
        seen.add(excerpt)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", excerpt) if s.strip()]
        sentence_scores = cosine_similarity(model.transform([question]), model.transform(sentences))[0]
        chosen = sorted(np.argsort(sentence_scores)[-min(3, len(sentences)):])
        points = [sentences[int(i)] for i in chosen]
        results.append({"source": source, "excerpt": excerpt, "points": points})
    return results


def document_tutor_page(st):
    page_header(st, "Document-Based AI Tutor", "Upload notes, ask a question, and see the matching text and source.", "📑")
    st.caption("Retrieval-based NLP selects relevant sentences directly from your document. It does not invent an answer or use a live generative model.")
    uploaded = st.file_uploader("Upload study material", type=["pdf", "txt"], key="tutor_upload")
    question = st.text_input("Ask about the document", placeholder="e.g. Explain the concept of supervised learning", key="tutor_question")
    if uploaded is None:
        st.info("Upload a text PDF or UTF-8 TXT file to begin. Scanned images need OCR first.")
        return
    payload = uploaded.getvalue()
    signature = sha256(payload).hexdigest()
    if st.button("Explain using document", type="primary"):
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            try:
                passages = read_tutor_document(uploaded.name, payload)
                if not passages:
                    st.warning("No readable text found. Try a text-based PDF or TXT file.")
                    return
                st.session_state.document_result = (signature, question, tutor_evidence(passages, question))
            except Exception:
                st.error("Could not read this document. Please upload a valid, unlocked text PDF or UTF-8 TXT.")
                return
    result = st.session_state.get("document_result")
    if not result or result[:2] != (signature, question):
        return
    evidence = result[2]
    if not evidence:
        st.info("No sufficiently relevant passage was found. Try a more specific question.")
        return
    st.subheader("Key points from your document")
    lines = [f"StudyMate Document Tutor\nQuestion: {question}", ""]
    for i, entry in enumerate(evidence, 1):
        with st.container(border=True):
            st.caption(f"Source {i} · {entry['source']}")
            for point in entry["points"]:
                st.write(point)
                lines.append(f"- {point} [{entry['source']}]")
            with st.expander("View original excerpt"):
                st.write(entry["excerpt"])
    st.download_button("Download source-based explanation", "\n".join(lines),
                       file_name="Document_Tutor_Explanation.txt", mime="text/plain")
    st.caption("Uploaded documents and tutor answers stay in this session and are not saved in your progress database.")


# -------------------- PROFESSIONAL USER INTERFACE --------------------

STYLE = """
<style>
/* StudyMate — warm, focused learning workspace */
:root {
  --sm-bg: #f6f7f2;
  --sm-panel: #ffffff;
  --sm-border: #dbe4df;
  --sm-text: #18322e;
  --sm-muted: #516a62;
  --sm-accent: #087f6d;
  --sm-deep: #123b33;
  --sm-cream: #f6f7f2;
  --sm-mint: #e8f5ed;
}
[data-testid="stAppViewContainer"],[data-testid="stApp"],[data-testid="stMain"] {
    background:var(--sm-bg);color:var(--sm-text);
}
[data-testid="stHeader"] {background:rgba(246,247,242,.98);color:var(--sm-text);}
[data-testid="stHeader"] button,[data-testid="stHeader"] svg {color:#295951!important;}
.block-container {max-width:1410px;padding:4.2rem 2.4rem 3rem;}
[data-testid="stMarkdownContainer"],[data-testid="stWidgetLabel"],[data-testid="stMetricLabel"],
[data-testid="stMetricValue"] {color:var(--sm-text);}
[data-testid="stMarkdownContainer"] p {line-height:1.6;font-size:1rem;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p,[data-testid="stMarkdownContainer"] small {
    color:#506b60!important;font-size:.9rem;line-height:1.5;opacity:1!important;
}
h1,h2,h3,h4,h5,h6 {color:#193d35!important;letter-spacing:-.025em;}
h1 {font-size:2.15rem!important;font-weight:750!important;}
h2 {font-size:1.48rem!important;font-weight:720!important;}
h3 {font-size:1.15rem!important;font-weight:690!important;}
hr {border-color:#dbe4df!important;}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stVerticalBlock"][style*="border"] {
    border-radius:14px!important;border-color:var(--sm-border)!important;
}
[data-testid="stVerticalBlockBorderWrapper"][style*="border"],[data-testid="stVerticalBlock"][style*="border"] {
    background:#fff!important;box-shadow:0 3px 12px #18322e06;
}
[data-testid="stMetric"] {
    border:1px solid #dbe4df;background:#fff;
    border-radius:12px;padding:14px 16px;min-height:105px;
}
[data-testid="stMetricLabel"] p {font-size:.86rem;color:#46635b!important;}
[data-testid="stMetricValue"] {font-weight:750!important;color:#175b4b!important;}
[data-testid="stMetricValue"] > div {font-size:1.6rem!important;font-weight:750!important;line-height:1.25!important;}
.stButton > button,.stDownloadButton > button,.stFormSubmitButton > button {
    min-height:43px;border-radius:9px!important;font-weight:650!important;
    transition:background .15s,border-color .15s,box-shadow .15s;
}
.stButton > button p,.stDownloadButton > button p,.stFormSubmitButton > button p {font-size:.92rem;line-height:1.35;}
button[kind="primary"],[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"] {
    background:#087f6d!important;border:1px solid #087f6d!important;color:#fff!important;
    box-shadow:0 2px 6px #174b3330;
}
button[kind="primary"] *,[data-testid="stBaseButton-primary"] *,[data-testid="stBaseButton-primaryFormSubmit"] * {color:#fff!important;}
button[kind="primary"]:hover,[data-testid="stBaseButton-primary"]:hover,[data-testid="stBaseButton-primaryFormSubmit"]:hover {background:#066554!important;border-color:#066554!important;}
button[kind="secondary"],[data-testid="stBaseButton-secondary"],[data-testid="stBaseButton-secondaryFormSubmit"] {
    color:#215b4c!important;background:#fff!important;border:1px solid #bdcfc4!important;
}
button[kind="secondary"] *,[data-testid="stBaseButton-secondary"] *,[data-testid="stBaseButton-secondaryFormSubmit"] * {color:#215b4c!important;}
button[kind="secondary"]:hover,[data-testid="stBaseButton-secondary"]:hover {background:#eaf5ed!important;border-color:#87b7a4!important;}
button:focus-visible,input:focus-visible,textarea:focus-visible {outline:2px solid #ca8c38!important;outline-offset:2px;}
button:disabled {opacity:.6;}
[data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="textarea"],[data-baseweb="select"] > div,[data-testid="stChatInput"] {
    background:#fff!important;border-radius:9px!important;border-color:#c9d8ce!important;color:#18322e!important;
}
input,textarea {color:#18322e!important;background:transparent!important;font-size:1rem!important;}
input::placeholder,textarea::placeholder {color:#7a8c81!important;}
[data-baseweb="select"] span,[data-baseweb="select"] svg {color:#18322e!important;}
[data-baseweb="popover"] [data-baseweb="menu"],[data-baseweb="popover"] ul,[data-baseweb="popover"] li {background:#fff!important;color:#18322e!important;}
[data-baseweb="popover"] li:hover{background:#e8f5ed!important;}
[data-testid="stExpander"] details {border:1px solid #dbe4df;background:#fff;border-radius:10px;}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary p {color:#18322e!important;}
[data-testid="stFileUploaderDropzone"] {background:#edf5ed;border:1px dashed #8cbaaa;border-radius:11px;}
[data-testid="stFileUploaderDropzone"] *,[data-testid="stFileUploaderFileData"] * {color:#18322e!important;}
[data-testid="stChatMessage"] {background:#fff;border:1px solid #dbe4df;border-radius:12px;padding:13px;}
[data-testid="stRadio"] label,[data-testid="stCheckbox"] label,[data-testid="stSlider"] label {color:#18322e!important;}
[data-testid="stWidgetLabel"] p {font-size:.95rem!important;font-weight:600;color:#28473e!important;}
[data-testid="stForm"] {background:#fff;border:1px solid #dbe4df;border-radius:14px;padding:22px;}
[data-testid="stAlert"] {border-radius:10px;}
[data-testid="stAlert"] p {color:#244b41!important;font-size:.9rem!important;}
[data-testid="stTabs"] [role="tab"] {font-size:.95rem!important;color:#455f55;font-weight:650;padding:10px 12px;}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {color:#087f6d!important;}
[data-testid="stSidebar"] {background:#123b33!important;border-right:1px solid #153a31;}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {background:#123b33!important;padding-top:0;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:.16rem;}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] *,
[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] *,
[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebar"] button[aria-label*="Collapse"] * {color:#e0efe6!important;}
[data-testid="stSidebar"] .stButton{margin:0;}
[data-testid="stSidebar"] .stButton > button {
    min-height:32px!important;height:auto;border-radius:7px!important;padding:5px 9px!important;
    box-shadow:none!important;text-align:left;justify-content:flex-start!important;
}
[data-testid="stSidebar"] .stButton > button > div,[data-testid="stSidebar"] .stButton > button > div > span {
    width:100%;display:flex;justify-content:flex-start!important;gap:9px;
}
[data-testid="stSidebar"] .stButton > button p {font-size:13.5px!important;font-weight:550;}
[data-testid="stSidebar"] button[kind="secondary"] {background:transparent!important;border-color:transparent!important;color:#e0efe6!important;}
[data-testid="stSidebar"] button[kind="secondary"] * {color:#e0efe6!important;}
[data-testid="stSidebar"] button[kind="secondary"]:hover{background:#235749!important;border-color:transparent!important;}
[data-testid="stSidebar"] button[kind="primary"]{background:#d9f0df!important;border:1px solid #d9f0df!important;}
[data-testid="stSidebar"] button[kind="primary"] * {color:#174839!important;font-weight:750!important;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#c2dfce!important;font-weight:700!important;font-size:.72rem!important;letter-spacing:.075em;text-transform:uppercase;line-height:1.4;padding:8px 0 3px;}
.sm-brand {display:flex;align-items:center;gap:10px;padding:3px 0 16px;}
.sm-logo {flex:0 0 43px;height:43px;border-radius:12px;display:flex;align-items:center;justify-content:center;background:#d9f0df;color:#123b33;font-size:27px;line-height:1;font-weight:800;letter-spacing:-.04em;}
.sm-logo span {color:#b17a28;}
.sm-brand-name{font-size:18px;font-weight:800;color:#f4fbf6;}
.sm-brand-name span{color:#d3e9a9;}
.sm-brand-sub{font-size:11px;color:#b5cfc1;margin-top:2px;}
.sm-sidebar-foot{font-size:11px;color:#b9d0c4;border-top:1px solid #386056;padding-top:12px;margin-top:14px;line-height:1.65;}
/* Page titles: clear, typographic, no bulky decorative header. */
.sm-hero {display:flex;align-items:center;gap:18px;background:#fff;border:1px solid #dbe4df;border-left:5px solid #087f6d;border-radius:12px;padding:21px 24px;margin-bottom:3px;}
.sm-hero h1{font-size:2rem!important;line-height:1.18;margin:0;padding:0;color:#193d35!important;}
.sm-hero p{margin:7px 0 0;font-size:1rem;line-height:1.5;color:#506c61;}
.sm-feature{padding:4px 0;}
.sm-feature h3{margin:5px 0;}
.sm-feature p{color:#526b61;font-size:.9rem;line-height:1.5;}
.sm-feature-icon{display:inline-grid;place-items:center;width:42px;height:42px;border-radius:10px;background:#e0f3e6;font-size:22px;}
.sm-subject{border:1px solid #dbe4df;background:#fff;padding:14px;border-radius:9px;display:flex;align-items:center;justify-content:space-between;gap:8px;}
.sm-subject strong{font-size:.9rem;}
.sm-subject span{font-size:.8rem;color:#175b4b;background:#e0f3e6;border-radius:15px;padding:4px 8px;}
.sm-focus{padding:16px;background:#eef6e9;border:1px solid #dce8d1;border-radius:10px;color:#315c43;}
.sm-focus strong{display:block;font-size:1rem;margin-bottom:5px;}
/* Dashboard */
.db-title h1{font-size:2.2rem!important;letter-spacing:-.04em;line-height:1.16;margin:0;padding:0;color:#193d35!important;}
.db-title p{margin:5px 0 0;font-size:.9rem;color:#516a62;}
.db-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:4px 0 7px;}
.db-kpi{display:flex;flex-direction:column;min-width:0;background:#fff;border:1px solid #dbe4df;border-radius:12px;padding:15px 17px 17px;gap:5px;box-shadow:0 3px 8px #18322e06;}
.db-kpi-label{font-size:.87rem;color:#4e695e;font-weight:650;}
.db-kpi strong{font-size:2rem;font-weight:780;color:#193d35;line-height:1.22;letter-spacing:-.04em;}
.db-kpi small{font-size:.78rem;color:#526d60;line-height:1.4;}
.db-kpi.blue{border-top:3px solid #087f6d;}
.db-kpi.violet{border-top:3px solid #bf8d42;}
.db-kpi.teal{border-top:3px solid #5a8c65;}
.db-kpi.sky{border-top:3px solid #688f85;}
.st-key-dashboard_banner{background:#e3f0df!important;border:1px solid #ccdfc9;border-radius:15px!important;padding:20px 22px!important;box-shadow:none;}
.db-banner-copy h2{font-size:1.52rem!important;color:#214b37!important;margin:0;padding:0;line-height:1.24;}
.db-banner-copy p{font-size:.94rem;color:#435e4e;margin:9px 0 9px;line-height:1.6;}
.db-banner-panel{background:#fff;border:1px solid #c7dac7;padding:15px 16px;border-radius:11px;color:#244a35;margin-bottom:7px;}
.db-banner-label{font-size:.85rem;color:#456954;font-weight:650;}
.db-banner-number{font-size:2.05rem;font-weight:780;color:#175b4b;line-height:1.3;}
.db-banner-number span{font-size:1.05rem;}
.db-banner-track{background:#dce9df;height:8px;border-radius:10px;overflow:hidden;margin:8px 0;}
.db-banner-track i{display:block;background:#087f6d;height:100%;border-radius:10px;}
.db-banner-detail{font-size:.77rem;color:#506b5b;}
.db-section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;}
.db-section-head h3{font-size:1.1rem!important;color:#193d35!important;margin:0!important;padding:0!important;}
.db-section-head > span{font-size:.76rem;color:#4e6e60;border:1px solid #d8e4da;padding:5px 9px;border-radius:6px;background:#f5f9f4;white-space:nowrap;}
.st-key-dashboard_activity,.st-key-dashboard_actions,.st-key-dashboard_subjects,.st-key-dashboard_results,[class*="st-key-dashboard_tool_"]{background:#fff!important;border-radius:12px!important;}
.db-activity-value{font-size:1.85rem;font-weight:750;line-height:1.25;color:#193d35;letter-spacing:-.025em;}
.db-activity-value span{font-size:.88rem;color:#5c7266;font-weight:500;letter-spacing:normal;}
.db-bars{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:12px;padding-top:4px;}
.db-bar-item{display:flex;flex-direction:column;align-items:center;gap:6px;min-width:0;}
.db-bar-value{font-size:.8rem;color:#416450;font-weight:600;}
.db-bar-track{height:98px;width:75%;max-width:50px;background:#edf4eb;display:flex;align-items:flex-end;border-radius:6px;overflow:hidden;}
.db-bar-track div{background:#087f6d;width:100%;border-radius:6px;}
.db-bar-day{font-size:.77rem;color:#526a5e;}
.st-key-dashboard_actions .stButton > button{background:#f8faf5!important;border-color:#dbe4d7!important;justify-content:flex-start!important;min-height:42px;}
.st-key-dashboard_actions .stButton > button > div,.st-key-dashboard_actions .stButton > button > div > span{width:100%;display:flex;justify-content:flex-start!important;gap:9px;}
.st-key-dashboard_actions .stButton > button p{color:#284f3e!important;font-size:.9rem!important;}
.st-key-dashboard_actions .stButton > button:hover{background:#e5f1e0!important;border-color:#9ebeaa!important;}
.db-small-text{font-size:.9rem;color:#516a62;margin:5px 0 0;}
.db-title-secondary h2{font-size:1.4rem!important;margin:3px 0;color:#193d35!important;}
.db-title-secondary p{font-size:.9rem;color:#516a62;margin:3px 0;}
.db-tool h3{font-size:1.06rem!important;margin:0 0 7px;padding:0;}
.db-tool p{font-size:.88rem;min-height:2.6em;color:#526b61;line-height:1.5;margin:0;}
/* Prediction: plain-language results, strong visual hierarchy. */
.predict-heading{font-size:1.2rem;font-weight:750;color:#193d35;margin-bottom:5px;line-height:1.3;}
.pred-help{font-size:.88rem!important;color:#435e4e!important;margin:0;line-height:1.4;}
.predict-caption{font-size:.91rem;color:#516a62;margin:0 0 6px;line-height:1.6;}
.pred-score{background:#e5f2e4;border:1px solid #c9deca;border-radius:13px;padding:21px 22px;margin-bottom:8px;}
.pred-score-label{font-size:.92rem;font-weight:650;color:#355d46;}
.pred-score-value{font-size:3.15rem;font-weight:800;letter-spacing:-.05em;line-height:1.2;color:#154a39;}
.pred-score-value span{font-size:1.3rem;font-weight:600;color:#496a53;letter-spacing:normal;}
.pred-score-track{height:11px;border-radius:20px;background:#c9dccb;overflow:hidden;margin:12px 0 5px;}
.pred-score-track i{height:100%;display:block;background:#087f6d;border-radius:20px;}
.pred-score-range{display:flex;justify-content:space-between;font-size:.8rem;color:#516c5a;}
.pred-note{border-radius:10px;background:#fff4df;border:1px solid #ead4a9;padding:11px 15px;font-size:.9rem;color:#6e5026;line-height:1.5;}
.st-key-prediction_result,.st-key-prediction_models{background:#fff!important;border-radius:14px!important;}
.stFormSubmitButton [data-testid="stMarkdownContainer"] p{color:inherit!important;}
@media(max-width:1100px){
 .block-container{padding:4rem 1.4rem 2.6rem;}
 .db-kpis{grid-template-columns:repeat(2,minmax(0,1fr));}
}
@media(max-width:700px){
 .block-container{padding:3.9rem .95rem 2.6rem;}
 .db-title h1,.sm-hero h1{font-size:1.68rem!important;}
 .sm-hero{padding:16px 17px;}
 .st-key-dashboard_banner{padding:16px!important;}
 .db-kpi{padding:12px;}
 .db-kpi strong{font-size:1.65rem;}
 .db-kpis{gap:9px;}
 .db-bars{gap:7px;}
 .pred-score-value{font-size:2.6rem;}
}

/* Learning Hub format: purposeful panels and a compact navigation system. */
.block-container{max-width:1530px;padding:4.0rem 2.05rem 3rem;}
.hub-heading h1,.hub-page-heading h1{font-size:2.1rem!important;letter-spacing:-.045em;margin:0;padding:0;line-height:1.18;color:#193e35!important;font-weight:770!important;}
.hub-heading p,.hub-page-heading p{font-size:.95rem;color:#4d6b5e;margin:5px 0 2px;line-height:1.45;}
.hub-page-heading{padding:0 0 12px;border-bottom:1px solid #d9e4da;margin-bottom:4px;}
[data-testid="stSidebar"] [data-testid="stExpander"] details{
    background:#123b33!important;border:1px solid #41685c!important;border-radius:8px!important;
    overflow:hidden;
}
[data-testid="stSidebar"] [data-testid="stExpander"] summary{
    padding:8px 10px!important;min-height:36px;background:#1c493d!important;
}
[data-testid="stSidebar"] [data-testid="stExpander"] summary *,
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{color:#dff1e5!important;font-size:.84rem!important;font-weight:680!important;opacity:1!important;}
[data-testid="stSidebar"] [data-testid="stExpanderDetails"]{padding:5px 5px 6px!important;background:#123b33!important;}
[data-testid="stSidebar"] [data-testid="stExpander"] .stButton{margin:0!important;}
[data-testid="stSidebar"] .stButton > button{min-height:33px!important;}
[data-testid="stSidebar"] .stButton > button p {font-size:.83rem!important;}
[data-testid="stSidebar"] .stButton > button[kind="primary"]{background:#d9f0df!important;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.32rem;}
.sm-brand{padding:1px 0 12px;}
.sm-sidebar-foot{margin-top:10px;}

.st-key-hub_start{
    background:linear-gradient(108deg,#16473b 0%,#205c4d 100%)!important;
    border-radius:15px!important;padding:19px 22px!important;border:1px solid #265b4e;
}
.hub-welcome h2{font-size:1.64rem!important;font-weight:770!important;letter-spacing:-.035em;margin:0;padding:0;color:#fff!important;}
.hub-welcome p{font-size:.95rem;line-height:1.5;color:#dceee4;margin:8px 0 7px;max-width:660px;}
.st-key-hub_start .stButton > button[kind="primary"]{
    background:#e4f3df!important;color:#16473b!important;border:1px solid #e4f3df!important;box-shadow:none;
    min-height:41px;
}
.st-key-hub_start .stButton > button[kind="primary"] *{color:#16473b!important;}
.st-key-hub_start .stButton > button[kind="primary"]:hover{background:#f3faef!important;}
.st-key-hub_subject_picker{background:#f7faf4!important;border:1px solid #d4e3d4;border-radius:11px!important;padding:13px 15px!important;}
.hub-picker-title{font-size:.91rem;font-weight:700;color:#214d3d;margin:0;}
.hub-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0;margin:2px 0 6px;background:#fff;border:1px solid #dbe4df;border-radius:12px;overflow:hidden;}
.hub-stat{min-width:0;display:flex;flex-direction:column;gap:4px;padding:15px 18px;position:relative;border-right:1px solid #e3ebe3;}
.hub-stat:last-child{border-right:none;}
.hub-stat > span{font-size:.85rem;color:#4d685a;font-weight:600;}
.hub-stat > strong{font-size:1.95rem;line-height:1.2;color:#19473a;font-weight:780;letter-spacing:-.045em;}
.hub-stat > small{font-size:.77rem;color:#5b7465;line-height:1.4;}
.hub-section{margin:4px 0 1px;}
.hub-section h2{font-size:1.4rem!important;margin:0;padding:0;letter-spacing:-.025em;color:#23483b!important;}
.hub-section p{font-size:.88rem;line-height:1.5;margin:4px 0 0;color:#526e5f;}
.hub-section.compact{margin:0 0 5px;}
.hub-section.compact h2{font-size:1.31rem!important;}
[class*="st-key-hub_action_"]{background:#fff!important;border-radius:12px!important;}
.hub-action-copy{padding:13px 13px 11px;border-radius:9px;min-height:119px;border:1px solid #dfe8de;}
.hub-action-copy.mint{background:#e4f3e6;border-color:#cfe5d5;}
.hub-action-copy.sand{background:#f9f0dc;border-color:#ecdcb9;}
.hub-action-copy.sage{background:#edf1df;border-color:#dce4c9;}
.hub-action-copy.teal{background:#e0f0ec;border-color:#c9e3d9;}
.hub-action-copy h3{font-size:1.07rem!important;line-height:1.25!important;margin:0;padding:0;color:#21493c!important;}
.hub-action-copy p{font-size:.86rem;line-height:1.48;color:#476255;margin:7px 0 0;}
[class*="st-key-hub_action_"] .stButton > button{font-size:.88rem;min-height:42px;}
.st-key-dashboard_activity,.st-key-hub_revision{background:#fff!important;border-radius:12px!important;}
.hub-empty-state{padding:22px 14px;background:#f7faf5;border:1px dashed #cadaCB;border-radius:9px;margin:9px 0;text-align:center;}
.hub-empty-state strong{font-size:.97rem;color:#3e6652;}
.hub-empty-state p{margin:5px 0 0;color:#577464;font-size:.87rem;line-height:1.5;}
.hub-progress-text{display:flex;align-items:center;justify-content:space-between;gap:12px;font-size:.89rem;color:#425f50;}
.hub-progress-text b{font-weight:650;}
.hub-progress-text span{font-size:.81rem;color:#587161;font-variant-numeric:tabular-nums;}
/* Score workspace: study details first, then results, without nested long forms. */
.st-key-hub_prediction_form [data-testid="stForm"]{border-radius:12px!important;padding:16px 20px!important;}
.pred-group{font-size:.9rem;font-weight:750;color:#22513e;background:#edf5e8;border-radius:7px;padding:8px 10px;margin:0 0 3px;}
.pred-help{font-size:.87rem!important;line-height:1.4!important;color:#405e50!important;margin:0 0 2px;}
.st-key-hub_prediction_form [data-testid="stVerticalBlock"]{gap:.52rem;}
.st-key-hub_score_report,.st-key-hub_score_actions{background:#fff!important;border-radius:12px!important;}
.hub-score{background:#1b4e40;color:#fff;border:1px solid #1f5647;border-radius:11px;padding:17px 20px;margin-bottom:10px;}
.hub-score-label{font-size:.93rem;font-weight:650;color:#dcf0e4;}
.hub-score-value{font-size:3.22rem;font-weight:800;color:#fff;letter-spacing:-.055em;line-height:1.17;margin:4px 0;}
.hub-score-value span{font-size:1.15rem;color:#c8e5d5;font-weight:600;letter-spacing:normal;}
.hub-score p{color:#d8eee0;font-size:.88rem;margin:4px 0 0;}
.hub-score-track{height:9px;border-radius:20px;background:#3d6e5d;overflow:hidden;margin:10px 0 5px;}
.hub-score-track i{display:block;background:#ceecb8;height:100%;border-radius:20px;}
.hub-score-scale{display:flex;justify-content:space-between;font-size:.75rem;color:#d7edde;}
.hub-score-metrics{display:grid;grid-template-columns:1fr 1fr;gap:10px;}
.hub-score-metrics > div{background:#f5f9f1;border:1px solid #dbe8d8;border-radius:9px;padding:11px 13px;display:flex;flex-direction:column;gap:3px;}
.hub-score-metrics span{font-size:.84rem;color:#506e5d;}
.hub-score-metrics strong{font-size:1.65rem;line-height:1.2;font-weight:750;color:#194739;}
.st-key-hub_score_actions [data-testid="stVerticalBlock"]{gap:.55rem;}
.st-key-hub_score_actions [data-testid="stMarkdownContainer"] li{font-size:.9rem;line-height:1.5;}
@media(max-width:1100px){
    .hub-stats{grid-template-columns:repeat(2,minmax(0,1fr));}
    .hub-stat:nth-child(2){border-right:none;}
    .hub-stat:nth-child(-n+2){border-bottom:1px solid #e3ebe3;}
    .block-container{padding:4rem 1.4rem 2.5rem;}
}
@media(max-width:700px){
    .block-container{padding:3.9rem .9rem 2.5rem;}
    .hub-heading h1,.hub-page-heading h1{font-size:1.75rem!important;}
    .st-key-hub_start{padding:16px!important;}
    .hub-welcome h2{font-size:1.39rem!important;}
    .hub-stat{padding:12px;}
    .hub-stat > strong{font-size:1.6rem;}
    .hub-action-copy{min-height:0;}
    .hub-score-value{font-size:2.65rem;}
}
</style>
"""


# Labels and icons shared across the navigation and dashboard.
PAGE_ICONS = {"Dashboard": "🏠", "About": "ℹ️"}
PAGE_ICONS.update({name: emoji for emoji, name, _ in TOOLS})

NAV_ICONS = {
    "Dashboard": ":material/dashboard:", "AI Chatbot": ":material/chat:",
    "Study Material": ":material/menu_book:", "Multilingual Learning": ":material/translate:",
    "PDF Assistant": ":material/picture_as_pdf:", "Document Tutor": ":material/description:",
    "Notes Generator": ":material/edit_note:", "MCQ & Quiz": ":material/quiz:",
    "Adaptive AI Quiz": ":material/track_changes:", "Mistake Notebook": ":material/assignment_late:",
    "Flashcards": ":material/style:", "Answer Practice": ":material/edit:",
    "Performance Predictor": ":material/insights:", "Study Planner": ":material/calendar_month:",
    "Revision Tracker": ":material/checklist:", "Learning Analytics": ":material/bar_chart:",
    "Smart Study Coach": ":material/lightbulb:", "Study Profile": ":material/account_circle:",
    "About": ":material/info:",
}
NAV_LABELS = {
    "AI Chatbot": "Ask AI Chatbot", "Multilingual Learning": "Hindi & Hinglish",
    "PDF Assistant": "PDF Search", "Document Tutor": "Document Q&A",
    "Notes Generator": "Make Notes", "MCQ & Quiz": "Practice Quiz",
    "Adaptive AI Quiz": "Adaptive Quiz", "Mistake Notebook": "Review Mistakes",
    "Answer Practice": "Check Written Answer", "Performance Predictor": "Score Prediction",
    "Revision Tracker": "Revision Checklist", "Learning Analytics": "My Learning Progress",
    "Smart Study Coach": "Study Coach",
}
NAV_GROUPS = [
    ("Workspace", ["Dashboard"]),
    ("Learn", ["AI Chatbot", "Study Material", "Multilingual Learning", "PDF Assistant", "Document Tutor", "Notes Generator"]),
    ("Practice", ["MCQ & Quiz", "Adaptive AI Quiz", "Mistake Notebook", "Flashcards", "Answer Practice"]),
    ("Plan and progress", ["Performance Predictor", "Study Planner", "Revision Tracker",
                           "Learning Analytics", "Smart Study Coach"]),
    ("Account and project", ["Study Profile", "About"]),
]


NAV_ICONS.update(learning.ICONS)
NAV_GROUPS.insert(1,("Study studio",list(learning.PAGES)))
NAV_ICONS.update(studio.EXTRA_ICONS)
NAV_GROUPS += studio.EXTRA_GROUPS


def page_header(st, title, subtitle, emoji):
    """Consistent visual headers for individual learning tools."""
    from html import escape
    st.markdown(
        f'<div class="hub-page-heading"><div><h1>{escape(title)}</h1>'
        f'<p>{escape(subtitle)}</p></div></div>',
        unsafe_allow_html=True,
    )


def navigate(st, name):
    st.session_state["navigation"] = name


def open_subject(st, subject):
    st.session_state["dashboard_subject_target"] = subject
    st.session_state["navigation"] = "Study Material"


def sidebar(st, data):
    if "navigation" not in st.session_state:
        st.session_state["navigation"] = "Dashboard"

    with st.sidebar:
        st.markdown(
            '<div class="sm-brand"><div class="sm-logo">S<span>.</span></div><div>'
            '<div class="sm-brand-name">StudyMate<span> AI</span></div>'
            '<div class="sm-brand-sub">Learning workspace</div></div></div>',
            unsafe_allow_html=True,
        )
        current = st.session_state.navigation
        st.button("Dashboard", icon=NAV_ICONS["Dashboard"], key="nav_Dashboard",
                  type="primary" if current == "Dashboard" else "secondary",
                  on_click=navigate, args=(st, "Dashboard"), width="stretch")
        for group, names in NAV_GROUPS[1:]:
            opened = current in names or (current == "Dashboard" and group in ("Study studio", "Learn"))
            with st.expander(group, expanded=opened):
                for name in names:
                    st.button(NAV_LABELS.get(name, name), icon=NAV_ICONS[name],
                              key=f"nav_{name}", type="primary" if current == name else "secondary",
                              on_click=navigate, args=(st, name), width="stretch")
        st.button("Account settings", icon=":material/settings:", key="quick_account_settings", on_click=navigate, args=(st, "Account & Settings"), width="stretch")
        st.markdown('<div class="sm-sidebar-foot"><strong>StudyMate AI</strong><br>Python · NLP · Machine Learning</div>',
                    unsafe_allow_html=True)
    return st.session_state.navigation


def dashboard_summary(data, history, revised, mastered):
    """Summaries use only existing quiz attempts and known dataset topics."""
    valid_ids = {topic_id(row.subject, row.question) for row in data.itertuples()}
    answered = sum(int(record["total"]) for record in history)
    correct = sum(int(record["score"]) for record in history)
    weak = sum(row["Status"] == "Needs practice" for row in mistake_records(history))
    return {"answered": answered, "correct": correct,
            "accuracy": round(100 * correct / answered) if answered else None,
            "revised": len(valid_ids.intersection(revised)),
            "mastered": len(valid_ids.intersection(mastered)), "weak": weak}


def weekly_quiz_activity(history, today=None):
    """Count completed quiz questions on each of the last seven calendar days."""
    today = today or datetime.now().date()
    dates = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    counts = {day: 0 for day in dates}
    for record in history:
        try:
            day = datetime.fromisoformat(record["time"]).date()
        except (ValueError, TypeError, KeyError):
            continue
        if day in counts:
            counts[day] += int(record["total"])
    return [(day, counts[day]) for day in dates]


def dashboard(st, data):
    """A compact workspace with direct learning actions and real progress."""
    from html import escape

    history = st.session_state.get("quiz_history", [])
    revised = st.session_state.get("revision_done", set())
    mastered = st.session_state.get("flashcard_mastered", set())
    concepts=concept_bank(data)
    summary = dashboard_summary(concepts, history, revised, mastered)
    saved = bool(st.session_state.get("profile_key"))
    top, profile = st.columns([3.4, 1.15], vertical_alignment="center")
    with top:
        st.markdown(
            f'<div class="hub-heading"><h1>StudyMate AI 2.1</h1>'
            f'<p>{data["subject"].nunique()} subjects · {len(data):,} practice questions · {len(TOOLS)} learning tools</p></div>',
            unsafe_allow_html=True)
    with profile:
        st.button("Preferences" if st.session_state.get("public_demo") else "My saved profile" if saved else "Sign in / save progress",
                  icon=NAV_ICONS["Study Profile"], key="dashboard_profile",
                  on_click=navigate, args=(st, "Account & Settings"), width="stretch")

    search = st.text_input("Search study workspace", placeholder="Search any subject, topic or learning tool…",
                           key="dashboard_search", label_visibility="collapsed")
    if search.strip():
        term = search.strip()
        matching_tools = [(name, desc) for _, name, desc in TOOLS
                          if term.casefold() in f"{name} {NAV_LABELS.get(name, name)} {desc}".casefold()]
        matching_topics = data[data["subject"].str.contains(term, case=False, regex=False) |
                               data["question"].str.contains(term, case=False, regex=False) |
                               data["answer"].str.contains(term, case=False, regex=False)]
        with st.container(border=True, key="dashboard_results"):
            st.subheader("Search results")
            st.caption(f"{len(matching_tools)} tools · {len(matching_topics):,} matching questions (showing up to 8)")
            for name, desc in matching_tools[:6]:
                st.button(NAV_LABELS.get(name, name), icon=NAV_ICONS[name], help=desc,
                          key=f"search_{name}", on_click=navigate, args=(st, name), width="stretch")
            for i, row in enumerate(matching_topics.head(8).itertuples()):
                with st.expander(f"{row.subject} · {row.question}"):
                    st.write(row.answer)
                    st.button("Browse subject", key=f"search_subject_{i}", on_click=open_subject,
                              args=(st, row.subject))
            if not matching_tools and matching_topics.empty:
                st.info("No results found. Try a subject or a shorter topic name.")

    if summary["weak"]:
        hero_title = "Review your weak topics"
        hero_desc = f"{summary['weak']} topics need practice. Revisit your mistakes, then try a fresh quiz."
        hero_action, hero_target = "Review missed questions", "Mistake Notebook"
    elif history:
        hero_title = "Continue where you left off"
        hero_desc = "Practice another set of questions or revise a topic at your own pace."
        hero_action, hero_target = "Start adaptive practice", "Adaptive AI Quiz"
    else:
        hero_title = "Can you solve a real-world problem?"
        hero_desc = "Choose from 20 cases, check your reasoning and get a Hinglish hint if you need one."
        hero_action, hero_target = "Start a case", "Case Practice"

    learning.overview(st,sys.modules[__name__],history)
    # Hero with a functional subject picker; both sections are meaningful actions.
    with st.container(key="hub_start"):
        hero, picker = st.columns([1.5, 1], gap="medium", vertical_alignment="center")
        with hero:
            st.markdown(f'<div class="hub-welcome"><h2>{escape(hero_title)}</h2>'
                        f'<p>{escape(hero_desc)}</p></div>', unsafe_allow_html=True)
            st.button(hero_action, type="primary", icon=":material/arrow_forward:",
                      key="dashboard_hero_action", on_click=navigate, args=(st, hero_target))
        with picker:
            with st.container(key="hub_subject_picker"):
                st.markdown('<div class="hub-picker-title">Choose your subject</div>', unsafe_allow_html=True)
                selected = st.selectbox("Subject", list(data["subject"].unique()),
                                        key="dashboard_subject", label_visibility="collapsed")
                n = int((data["subject"] == selected).sum())
                st.button(f"Open {selected} · {n:,} questions", key="dashboard_open_subject",
                          icon=":material/menu_book:", on_click=open_subject, args=(st, selected), width="stretch")

    # Four real performance metrics kept as a single balanced, easy-to-scan strip.
    accuracy = "—" if summary["accuracy"] is None else f'{summary["accuracy"]}%'
    cards = [
        ("Practice question bank", f"{len(data):,}", f'{len(concepts):,} concepts + {len(data)-len(concepts):,} exercises', "blue"),
        ("Quizzes completed", f"{len(history):,}", f'{summary["answered"]:,} answers submitted', "violet"),
        ("Quiz accuracy", accuracy, f'{summary["correct"]:,} correct' if summary["answered"] else "No quiz taken yet", "teal"),
        ("Topics revised", f'{summary["revised"]:,}', f'{len(concepts) - summary["revised"]:,} concepts left to revise', "sky"),
    ]
    html = '<div class="hub-stats">'
    for label, value, detail, variant in cards:
        html += (f'<div class="hub-stat {variant}"><span>{escape(label)}</span>'
                 f'<strong>{escape(value)}</strong><small>{escape(detail)}</small></div>')
    st.markdown(html + '</div>', unsafe_allow_html=True)

    st.markdown('<div class="hub-section"><h2>Start learning</h2><p>Choose a tool for your next study task.</p></div>',
                unsafe_allow_html=True)
    # Core tasks above the fold, with descriptive labels and a consistent card grid.
    actions = [
        ("AI Chatbot", "Ask AI", "Ask a question and get an explanation from the study bank.", "Ask a question", "mint"),
        ("Study Material", "Study material", "Browse notes, questions and answers across 20 subjects.", "Browse subjects", "sand"),
        ("Adaptive AI Quiz", "Practice & revise", "Get questions based on your weak and untested topics.", "Practice adaptive quiz", "sage"),
        ("Performance Predictor", "Score prediction", "Explore a practice-score estimate using sample study inputs.", "Calculate practice score", "teal"),
    ]
    for col, (name, title, description, button, color) in zip(st.columns(4, gap="small"), actions):
        with col:
            with st.container(border=True, key=f"hub_action_{color}"):
                st.markdown(f'<div class="hub-action-copy {color}"><h3>{escape(title)}</h3>'
                            f'<p>{escape(description)}</p></div>', unsafe_allow_html=True)
                st.button(button, icon=NAV_ICONS[name], key=f"dash_quick_{name}",
                          on_click=navigate, args=(st, name), width="stretch")

    st.markdown('<div class="hub-section"><h2>Study lab & exam preparation</h2></div>', unsafe_allow_html=True)
    for col, name, label in zip(st.columns(4), ["Voice Tutor", "Image to Answer", "Question Paper Generator", "Mock Test"], ["Voice tutor", "Photo to answer", "Make question paper", "Timed mock test"]):
        col.button(label, key=f"lab_{name}", icon=NAV_ICONS[name], on_click=navigate, args=(st, name), width="stretch")
    personal = studio.extra_state(st)
    due = sum(item.get("due", "") <= datetime.now().date().isoformat() for item in personal["reviews"].values())
    future = [e for e in personal["exams"] if e["date"] >= datetime.now().date().isoformat()]
    first = min(future, key=lambda e: e["date"]) if future else None
    with st.container(border=True):
        cols = st.columns([2, 1, 1])
        cols[0].write(f"Next exam: {first['subject']} · {first['date']}" if first else "No upcoming exam saved")
        cols[1].write(f"Reviews due: {due}")
        cols[2].button("Exam & revision", key="dash_exams", on_click=navigate, args=(st,"Exam & Revision"), width="stretch")

    # Activity and learning progress use the same actual saved quiz and revision data.
    st.markdown('<div class="hub-section"><h2>My learning progress</h2></div>', unsafe_allow_html=True)
    activity, review = st.columns([1.25, 1], gap="medium")
    weekly = weekly_quiz_activity(history)
    high = max(1, max(count for _, count in weekly))
    week_total = sum(count for _, count in weekly)
    with activity:
        with st.container(border=True, key="dashboard_activity"):
            st.markdown('<div class="db-section-head"><h3>Questions practiced</h3><span>Last 7 days</span></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="db-activity-value">{week_total:,}<span>&nbsp;questions answered</span></div>',
                        unsafe_allow_html=True)
            if week_total:
                bars = '<div class="db-bars" role="img" aria-label="Daily completed quiz questions for the last seven days">'
                for day, count in weekly:
                    bar_height = round(100 * count / high)
                    bars += (f'<div class="db-bar-item" title="{day.isoformat()}: {count} completed questions">'
                             f'<span class="db-bar-value">{count}</span><div class="db-bar-track">'
                             f'<div style="height:{bar_height}%"></div></div>'
                             f'<span class="db-bar-day">{day.strftime("%a")}</span></div>')
                st.markdown(bars + '</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="hub-empty-state"><strong>No study activity yet</strong>'
                            '<p>Your completed quiz questions will appear here.</p></div>', unsafe_allow_html=True)
            if history:
                last = history[-1]
                st.caption(f"Last quiz: {last['subject']} · {last['score']}/{last['total']} correct")
            st.button("View my progress", icon=NAV_ICONS["Learning Analytics"],
                      key="dashboard_analytics", on_click=navigate, args=(st, "Learning Analytics"), width="stretch")
    with review:
        with st.container(border=True, key="hub_revision"):
            st.markdown('<div class="db-section-head"><h3>Revision & mistakes</h3></div>', unsafe_allow_html=True)
            for label, value in [("Revised topics", summary["revised"]), ("Mastered flashcards", summary["mastered"])]:
                st.markdown(f'<div class="hub-progress-text"><b>{escape(label)}</b><span>{value:,} / {len(concepts):,}</span></div>',
                            unsafe_allow_html=True)
                st.progress(min(1.0, value / max(1,len(concepts))))
            st.button(f"Review mistakes ({summary['weak']})", icon=NAV_ICONS["Mistake Notebook"],
                      key="dash_quick_Mistake Notebook", on_click=navigate, args=(st, "Mistake Notebook"), width="stretch")
            a,b=st.columns(2)
            a.button("Revision checklist", icon=NAV_ICONS["Revision Tracker"],
                     key="hub_revision_open", on_click=navigate, args=(st, "Revision Tracker"), width="stretch")
            b.button("Flashcards", icon=NAV_ICONS["Flashcards"],
                     key="hub_flashcards", on_click=navigate, args=(st, "Flashcards"), width="stretch")

    # Full tool directory stays accessible without showing seventeen repetitive cards at once.
    st.markdown('<div class="hub-section"><h2>All learning tools</h2><p>Choose a category to explore the complete workspace.</p></div>',
                unsafe_allow_html=True)
    groups = NAV_GROUPS[1:]
    tabs = st.tabs([group for group, _ in groups])
    descriptions = {name: description for _, name, description in TOOLS}
    for tab, (_, names) in zip(tabs, groups):
        with tab:
            for start in range(0, len(names), 3):
                for col, name in zip(st.columns(3), names[start:start + 3]):
                    with col:
                        with st.container(border=True, key=f"dashboard_tool_{name.replace(' ', '_').replace('&', 'and')}"):
                            st.markdown(f'<div class="db-tool"><h3>{escape(NAV_LABELS.get(name, name))}</h3>'
                                        f'<p>{escape(descriptions.get(name, "Learn about StudyMate and its technology."))}</p></div>',
                                        unsafe_allow_html=True)
                            st.button(f"Open {NAV_LABELS.get(name, name)}", icon=NAV_ICONS[name],
                                      key=f"open_{name}", on_click=navigate, args=(st, name), width="stretch")


def chatbot(st, data):
    page_header(st, "AI Study Chatbot", "Ask a study question and get an answer from the study question bank.", "💬")
    if "messages" not in st.session_state:
        st.session_state.messages = []

    left, right = st.columns([3, 1], gap="large")
    quick_question = None
    with right:
        with st.container(border=True):
            language = st.selectbox("Answer language", list(LANGUAGE_FIELDS), key="chat_language")
            style=st.radio("Guided answer",["Detailed","Short"],horizontal=True)
            st.caption("Try Primary key kya hai, then example do or common mistake. Guided examples are in English.")
            st.subheader("Try a question")
            examples = ["Primary key kya hai", "example do", "DBMS ka full form", "What is Python?", "Calculate 25 + 42", "Convert 101101 to decimal"]
            for idx, example in enumerate(examples):
                if st.button(example, key=f"quick_{idx}", width="stretch"):
                    quick_question = example
            st.divider()
            use_local_model=False
            if not st.session_state.get("public_demo"):
                use_local_model=st.checkbox("Use optional local AI for unmatched study questions",key="local_tutor_enabled",value=False)
                with st.expander("Local AI setup"):
                    st.caption("Optional. Requires Ollama and a compatible installed local model. No questions are sent outside this computer by StudyMate. Generated answers may be incorrect. Keep it disabled for the fully offline knowledge bank.")
                    st.code("ollama pull gemma3:1b",language="powershell")
                    st.caption("Start Ollama on the same computer first. See README for setup details.")
            if st.button("Clear chat history", width="stretch"):
                st.session_state.messages = []
                st.session_state.pop("chat_topic",None)
                st.rerun()
        st.info("Concept questions use the study bank, exact practice questions use the expanded exercise bank, and supported arithmetic is calculated directly. Hindi/Hinglish use the translated topics and shared glossary. Unsupported questions may not have a match.")

    with left:
        history = st.container(height=400, border=True)
        with history:
            if not st.session_state.messages:
                with st.chat_message("assistant"):
                    st.write("Hello! Ask me a study question to get started.")
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.write(message["content"])
                    if message.get("source"):
                        st.caption(message["source"])
        typed = st.chat_input("Ask a question about your subjects…")
        question = typed or quick_question

        if question and question.strip():
            lookup_query = question
            if glossary.has_full_form_intent(question) and not glossary.recognized_terms(question):
                # Only resolve a generic follow-up, never substitute for an unknown explicitly named term.
                generic = normalize(question)
                if generic in {"full form", "full form batao", "full form btao", "full form please", "what is its full form", "iska full form", "iska full form batao", "what is the full form"}:
                    prior = next((m["content"] for m in reversed(st.session_state.messages) if m["role"] == "user"), "")
                    terms = glossary.recognized_terms(prior)
                    if terms:
                        lookup_query = " ".join(terms) + " full form"
            lesson,intent=learning.lookup(question,st.session_state.get("chat_topic"))
            st.session_state.chat_topic=lesson["topic"] if lesson else None
            if lesson:
                row={"subject":lesson["subject"],"question":lesson["question"],
                     LANGUAGE_FIELDS[language][1]:learning.lesson_text(lesson,language,style if intent=="normal" else intent,data)}
            elif language == "English":
                row = match_question(data, lookup_query)
            else:
                try:
                    row = match_multilingual(load_multilingual(), lookup_query, language)
                except (OSError, ValueError, pd.errors.ParserError):
                    row = None
            if row is None:
                answer = ("I could not find that abbreviation in the glossary. Please check the spelling or try another term." if glossary.has_full_form_intent(question) else "I could not find a reliable matching answer in the study bank. Try a clearer question or the document tutor.")
                source = ""
                if use_local_model and not glossary.has_full_form_intent(question):
                    with st.spinner("Asking the optional local study model..."):
                        generated,problem=local_tutor.ask_local_tutor(question,language)
                    if generated:
                        answer=generated;source="Generated by optional local AI (not a verified source). Check with your course material."
                    elif problem:
                        answer+="\n\n"+problem
            else:
                answer = row[LANGUAGE_FIELDS[language][1]]
                source = f"Source: {row['subject']} · {row['question']}"
            st.session_state.messages.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer, "source": source},
            ])
            with history:
                with st.chat_message("user"):
                    st.write(question)
                with st.chat_message("assistant"):
                    st.write(answer)
                    if source:
                        st.caption(source)


        if st.session_state.get("chat_topic") in learning.LESSONS:
            if st.button("Practice this concept"):
                st.session_state.lab_target=st.session_state.chat_topic
                navigate(st,"Concept Lab")
                st.rerun()


def study_material(st, data):
    page_header(st, "Study Material", "Browse your course topics or search for a specific concept.", "📚")
    subjects = list(data["subject"].unique())
    preferences = studio.extra_state(st)["settings"]
    personal_subjects = [x for x in preferences.get("semester_subjects", []) if x in subjects]
    semester = preferences.get("semester", "Not set")
    if personal_subjects and semester != "Not set":
        mode = st.selectbox("Semester filter", ["All subjects", semester], key="study_semfilter")
        if mode != "All subjects":
            subjects = personal_subjects
    target = st.session_state.pop("dashboard_subject_target", None)
    if target in subjects:
        st.session_state["study_subject_selection"] = target
    with st.container(border=True):
        first, second = st.columns([1, 2])
        with first:
            subject = st.selectbox("Select Subject", subjects, key="study_subject_selection")
        with second:
            search = st.text_input("Search topics", placeholder="e.g. neural network")

    selected = data[data["subject"] == subject]
    kind = st.selectbox("Question type", ["All questions","Concept Q&A","Generated exercises"],key="study_kind")
    selected=filter_bank(selected,kind)
    if kind=="Generated exercises" and not selected.empty:
        family=st.selectbox("Exercise family",["All families"]+sorted(selected.family.unique()),key="study_family")
        if family!="All families":selected=selected[selected.family==family]
    if search.strip():
        selected = selected[
            selected["question"].str.contains(search.strip(), case=False, regex=False)
            | selected["answer"].str.contains(search.strip(), case=False, regex=False)
        ]
    st.caption(f"{len(selected):,} questions in {subject}. Generated exercises use different inputs, not distinct theory topics.")
    if not selected.empty:
        questions = "\n".join(f"{i}. {question}" for i, question in enumerate(selected["question"], 1))
        st.download_button("Download study questions", f"{subject} — Study Questions\n\n" + questions,
                           file_name="Study_Questions.txt", mime="text/plain",
                           key="download_study_questions")
    if selected.empty:
        st.info("No matching topics found.")
    page_count=max(1,(len(selected)+24)//25)
    page_number=st.number_input("Page",min_value=1,max_value=page_count,value=1,step=1,key=f"study_page_{subject}_{kind}_{search}_{len(selected)}")
    start=(int(page_number)-1)*25
    st.caption(f"Showing {start+1 if len(selected) else 0}–{min(start+25,len(selected))} of {len(selected):,}")
    for idx, (_, row) in enumerate(selected.iloc[start:start+25].iterrows(), start=start+1):
        with st.expander(f"{idx:02d}. {row['question']}"):
            st.write(row["answer"])
            if row.get("explanation"):st.caption(row["explanation"])
            studio.bookmark_button(st, sys.modules[__name__], row["subject"], row["question"], "study_bm_"+topic_id(row["subject"],row["question"]))


def pdf_assistant(st):
    page_header(st, "PDF Study Assistant", "Upload a PDF to find answers and make short notes.", "📄")
    left, right = st.columns([3, 1], gap="large")
    with right:
        with st.container(border=True):
            st.subheader("PDF guidelines")
            st.write("• Text-based PDF")
            st.write("• Maximum 15 MB")
            st.write("• Maximum 150 pages")
            st.caption("Files are processed locally by the app. Image-only scans require OCR.")

    with left:
        with st.container(border=True):
            mode = st.radio("PDF tool", ["Search", "Summarize"], horizontal=True)
            upload = st.file_uploader("Choose a PDF document", type=["pdf"], key="study_pdf")
            if upload is None:
                return
            if upload.size > 15 * 1024 * 1024:
                st.error("Please choose a PDF smaller than 15 MB.")
                return
            content = upload.getvalue()
            digest = sha256(content).hexdigest()
            st.caption(f"Selected: {upload.name} · {upload.size / 1024:.0f} KB")
            if mode == "Search":
                question = st.text_input("Your question", placeholder="What does this document say about…?")
                count = 5
                action = st.button("Find relevant passage", type="primary")
            else:
                question = ""
                count = st.slider("Key sentences", 3, 15, 7)
                action = st.button("Summarize PDF", type="primary")
        if action:
            st.session_state.pop("pdf_result", None)
            if mode == "Search" and not question.strip():
                st.warning("Enter a question first.")
                return
            with st.spinner("Reading and analyzing your PDF…"):
                try:
                    passages = extract_pdf(content)
                    if not passages:
                        st.warning("No readable text was found. Scanned images need OCR, which is not included.")
                        return
                    if mode == "Search":
                        result = search_pdf(passages, question)
                        if result is None:
                            st.info("No relevant passage was found. Try a different keyword.")
                            return
                        st.session_state.pdf_result = {"digest": digest, "mode": mode,
                            "page": result[0], "text": result[1], "query": question}
                    else:
                        items = summarize("\n".join(text for _, text in passages), count)
                        st.session_state.pdf_result = {"digest": digest, "mode": mode,
                            "text": "# PDF Summary\n\n" + "\n".join(f"- {item}" for item in items)}
                except Exception as exc:
                    st.error(f"Could not read the PDF: {exc}")
        output = st.session_state.get("pdf_result", {})
        if output.get("digest") == digest and output.get("mode") == mode:
            with st.container(border=True):
                if mode == "Search":
                    st.subheader("Relevant passage")
                    st.caption(f"Source: {upload.name} · Page {output['page']} · Question: {output['query']}")
                    st.write(output["text"])
                else:
                    st.markdown(output["text"])
                    st.caption("Extractive summary: the sentences come from the uploaded document.")
                st.download_button("Download result", output["text"],
                                   file_name="PDF_Study_Result.md", mime="text/markdown")


def quiz_page(st, data, adaptive=False):
    mode = "adaptive" if adaptive else "standard"
    if not adaptive:
        practice.start_retry(st,data,sys.modules[__name__])
    if adaptive:
        page_header(st, "Adaptive AI Quiz", "Get more questions from topics you answered incorrectly, then try new topics.", "🎯")
        st.caption("Rule-based adaptive selection uses your quiz history. Without history, it starts with new questions.")
    else:
        page_header(st, "MCQ & Quiz", "Choose a subject, take a quiz, and review your answers.", "📝")
    with st.container(border=True):
        col1, col2 = st.columns([2, 1])
        with col1:
            subject = st.selectbox("Subject", ["All Subjects"] + data["subject"].unique().tolist(), key=f"quiz_subject_{mode}")
        kind=st.selectbox("Question type",["All questions","Concept Q&A","Generated exercises"],key=f"quiz_kind_{mode}")
        filtered=filter_bank(data,kind)
        if kind=="All questions":
            st.caption("Mixed sets aim for half concepts and half exercises where available. Adaptive practice prioritizes previous mistakes.")
        units=studio.extra_state(st)["units"]
        unit=st.selectbox("Saved syllabus unit",["No unit filter"]+list(units),key="unit_"+mode) if units else "No unit filter"
        if unit in units:
            subject=unit.split(" / ")[1]
            filtered=data[(data.subject==subject)&data.question.isin(units[unit])]
            st.caption("The selected unit overrides subject and question type.")
        pool = filtered if subject == "All Subjects" else filtered[filtered["subject"] == subject]
        max_questions = min(100, pool["question"].nunique())
        if max_questions==0:
            st.info("No questions in this selection. Choose another type or subject.")
            return
        sizes = sorted(set([max_questions] + [size for size in [5, 10, 15, 20, 25, 30, 35, 40, 50, 75, 100] if size <= max_questions]))
        with col2:
            count = st.selectbox("Number of questions", sizes,
                                 index=sizes.index(10) if 10 in sizes else 0, key=f"quiz_count_{mode}_{subject}")
        st.caption(f"{pool['question'].nunique()} questions available for this selection.")
        generate = st.button("Generate adaptive quiz" if adaptive else "Generate new quiz", type="primary")

    if generate:
        quiz = (make_adaptive_quiz(filtered, subject, count, st.session_state.get("quiz_history", []),option_bank=data if unit in units else None)
                if adaptive else make_quiz(data if unit in units else filtered, subject, count,
                      preferred_keys=set(zip(filtered.subject,filtered.question)) if unit in units else None))
        if not quiz:
            st.warning("At least four different answers are needed to generate MCQs.")
            return
        st.session_state.quiz = quiz
        st.session_state.quiz_subject = subject
        st.session_state.quiz_id = secrets.token_hex(12)
        st.session_state.quiz_mode = mode
        st.session_state.pop("quiz_result", None)

    quiz = st.session_state.get("quiz")
    if not quiz or st.session_state.get("quiz_mode", "standard") != mode:
        st.info("Choose a subject and generate a quiz to begin.")
        return
    quiz_id = st.session_state.quiz_id
    st.subheader(f"Practice quiz · {st.session_state.quiz_subject}")
    st.caption(f"Choose one answer for each of the {len(quiz)} questions.")
    if adaptive:
        focus = [item.get("adaptive_focus") for item in quiz]
        st.info(f"{focus.count('Weak topic')} weak topics · {focus.count('New topic')} new topics · {focus.count('Review')} review topics")
    st.download_button("Download question paper",
                       quiz_document(quiz, st.session_state.quiz_subject),
                       file_name="StudyMate_Practice_Questions.txt",
                       mime="text/plain", key=f"paper_{quiz_id}")

    answers = []
    completed = "quiz_result" in st.session_state
    with st.form(f"quiz_form_{quiz_id}", border=True):
        for index, question in enumerate(quiz):
            st.markdown(f"**Question {index + 1}. {question['question']}**")
            answers.append(st.radio("Choose an answer", question["options"],
                                    index=question["options"].index(st.session_state.quiz_result[index]) if completed else None, key=f"answer_{quiz_id}_{index}",
                                    label_visibility="collapsed", disabled=completed))
            if index != len(quiz) - 1:
                st.divider()
        submitted = st.form_submit_button("Submit quiz", type="primary", width="stretch", disabled=completed)

    if submitted:
        if any(answer is None for answer in answers):
            st.warning("Please answer all questions before submitting.")
        else:
            st.session_state.quiz_result = answers
            history = st.session_state.get("quiz_history", [])
            record = quiz_record(quiz_id, st.session_state.quiz_subject, quiz, answers, mode)
            st.session_state.quiz_history = [
                attempt for attempt in history if attempt["id"] != quiz_id
            ] + [record]
            sync_progress(st)
            st.rerun()

    if "quiz_result" in st.session_state:
        result = st.session_state.quiz_result
        score = sum(answer == item["correct"] for answer, item in zip(result, quiz))
        st.subheader("Quiz results")
        c1, c2, c3 = st.columns(3)
        c1.metric("Score", f"{score}/{len(quiz)}")
        c2.metric("Correct", score)
        c3.metric("Accuracy", f"{score / len(quiz):.0%}")
        st.progress(score / len(quiz))
        practice.actions(st,sys.modules[__name__],practice.missed(quiz,result))
        for index, (answer, item) in enumerate(zip(result, quiz), start=1):
            if answer == item["correct"]:
                st.success(f"Q{index}: Correct")
            else:
                st.error(f"Q{index} · {item['question']}")
                st.write("Your answer",answer)
                st.write("Correct answer",item["correct"])
            lesson=learning.BY_QUESTION.get(item["question"])
            if item.get("explanation"):
                st.caption(item["explanation"])
            elif lesson:
                st.write(lesson["example"])
                st.caption(lesson["trap"])
            elif answer!=item["correct"]:
                st.caption("Review this topic in the Mistake Notebook and retry in Adaptive AI Quiz.")
        st.download_button("Download answer key",
                           quiz_document(quiz, st.session_state.quiz_subject, answer_key=True),
                           file_name="StudyMate_Answer_Key.txt", mime="text/plain",
                           key=f"answerkey_{quiz_id}")
        st.button("View learning analytics", on_click=navigate,
                  args=(st, "Learning Analytics"), key="quiz_analytics")


def notes_page(st, data):
    page_header(st, "Smart Notes Generator", "Select a subject or paste your notes to make a short study summary.", "📖")
    left, right = st.columns([1, 2], gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Notes settings")
            mode = st.radio("Notes source", ["Study Dataset", "Paste Your Own Text"])
            if mode == "Study Dataset":
                subject = st.selectbox("Select Subject", data["subject"].unique())
                notes = make_notes(data, subject)
                filename = f"{subject}_Notes.md"
            else:
                text = st.text_area("Paste study material", height=260, max_chars=30000,
                                    placeholder="Paste the text you want to summarize.")
                count = st.slider("Key sentences", 1, 10, 5)
                if text.strip():
                    selected = summarize(text, count)
                    notes = "# Key Study Notes\n\n" + "\n".join(f"- {item}" for item in selected)
                    filename = "Summary_Notes.md"
                else:
                    notes = ""
                    filename = "Summary_Notes.md"
            if notes:
                st.download_button("Download notes", notes, file_name=filename,
                                   mime="text/markdown", width="stretch", type="primary")
    with right:
        with st.container(border=True):
            st.caption("Notes preview")
            if notes:
                st.markdown(notes)
            else:
                st.info("Paste study material to create your notes.")
            if mode == "Paste Your Own Text":
                st.caption("The summary selects important original sentences rather than inventing new content.")


def planner_page(st, data):
    page_header(st, "Study Planner", "Choose your subjects and available time to make a study plan.", "📅")
    left, right = st.columns([1, 2], gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Plan settings")
            subjects = st.multiselect("Select Subjects", data["subject"].unique())
            days = st.slider("Preparation Days", 1, 30, 7)
            minutes = st.slider("Daily Study Time (Minutes)", 30, 180, 60, step=15)
            if subjects:
                plan = build_plan(data, subjects, days, minutes)
                st.download_button("Download study plan", plan.to_csv(index=False),
                                   file_name="Study_Plan.csv", mime="text/csv",
                                   type="primary", width="stretch")

    with right:
        if not subjects:
            with st.container(border=True):
                st.info("Select one or more subjects to create your timetable.")
            return
        first, second, third = st.columns(3)
        first.metric("Days", days)
        second.metric("Subjects", len(subjects))
        third.metric("Daily minutes", minutes)
        with st.container(border=True):
            st.subheader("Your study schedule")
            st.dataframe(plan, hide_index=True, width="stretch",
                         height=min(480, 44 + 35 * len(plan)))
            st.caption("Adjust the schedule as needed and take regular breaks.")


def chart_style(fig, height=340):
    """A consistent green Plotly theme for the prediction studio."""
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#F7FAF5",
        font={"family": "Arial", "color": "#18322E", "size": 12},
        margin={"l": 20, "r": 20, "t": 35, "b": 28},
        legend={"orientation": "h", "y": 1.09, "x": 0},
    )
    fig.update_xaxes(gridcolor="#DCE8DE", zerolinecolor="#DCE8DE")
    fig.update_yaxes(gridcolor="#DCE8DE", zerolinecolor="#DCE8DE")
    return fig


def prediction_form(st, data, trained, go):
    """A wide, compact three-part form followed by a clear results workspace."""
    history = st.session_state.get("quiz_history", [])
    answered = sum(item["total"] for item in history)
    quiz_avg = round(100 * sum(item["score"] for item in history) / answered) if answered else 70
    revised = st.session_state.get("revision_done", set())
    revision_pct = round(100 * len(revised) / len(data)) if revised else 60
    form_id = st.session_state.get("prediction_form_id", 0)
    with st.container(key="hub_prediction_form"):
        with st.form(f"prediction_form_{form_id}", border=True):
            st.markdown('<div class="hub-section compact"><h2>Study details</h2>'
                        '<p>Example inputs ko sliders se change karo. Phir score calculate karo.</p></div>',
                        unsafe_allow_html=True)
            study, coursework, practice = st.columns(3, gap="medium")
            with study:
                st.markdown('<div class="pred-group">Study habits</div>', unsafe_allow_html=True)
                hours = st.slider("Study time per day (hours)", 0.0, 6.0, 2.0, 0.5,
                                  key=f"pred_hours_{form_id}")
                st.markdown('<p class="pred-help">Roz kitne ghante padhai?</p>', unsafe_allow_html=True)
                revision = st.slider("Topics revised (%)", 0, 100, min(100, revision_pct),
                                     key=f"pred_revision_{form_id}")
                st.markdown('<p class="pred-help">Kitna syllabus revise kiya?</p>', unsafe_allow_html=True)
            with coursework:
                st.markdown('<div class="pred-group">Classwork</div>', unsafe_allow_html=True)
                attendance = st.slider("Class attendance (%)", 0, 100, 80,
                                       key=f"pred_attendance_{form_id}")
                st.markdown('<p class="pred-help">Kitni classes attend ki?</p>', unsafe_allow_html=True)
                assignment = st.slider("Assignments completed (%)", 0, 100, 80,
                                       key=f"pred_assignment_{form_id}")
                st.markdown('<p class="pred-help">Kitne assignments poore hue?</p>', unsafe_allow_html=True)
            with practice:
                st.markdown('<div class="pred-group">Practice results</div>', unsafe_allow_html=True)
                previous = st.slider("Last exam marks (%)", 0, 100, 70,
                                     key=f"pred_previous_{form_id}")
                st.markdown('<p class="pred-help">Pichhle exam mein kitne percent?</p>', unsafe_allow_html=True)
                quiz = st.slider("Practice quiz marks (%)", 0, 100, min(100, quiz_avg),
                                 key=f"pred_quiz_{form_id}")
                st.markdown('<p class="pred-help">Quiz mein average kitne marks?</p>', unsafe_allow_html=True)

            with st.expander("Advanced model settings (optional)"):
                a, b = st.columns(2)
                with a:
                    label = st.text_input("Scenario name", value="Example learner",
                                          max_chars=60, key=f"pred_label_{form_id}")
                with b:
                    algorithm = st.selectbox("Choose ML model", PERFORMANCE_MODELS, index=0,
                                             key=f"pred_algorithm_{form_id}")
                st.caption("Random Forest multiple decision trees use karta hai; Linear Regression simple comparison model hai.")
            primary, secondary = st.columns([3, 1], gap="small")
            clicked = primary.form_submit_button("Calculate practice score", type="primary",
                                                icon=":material/calculate:", width="stretch")
            reset = secondary.form_submit_button("Reset inputs", width="stretch")
        if reset:
            st.session_state.pop("prediction", None)
            st.session_state.prediction_form_id = form_id + 1
            st.rerun()
        if clicked:
            values = dict(zip(PERFORMANCE_FEATURES, [hours, previous, attendance, assignment, quiz, revision]))
            predictions = {m: predict_practice_score(trained, values, m) for m in PERFORMANCE_MODELS}
            st.session_state.prediction = {
                "schema": "prediction-studio-v1", "label": label.strip() or "Example learner",
                "algorithm": algorithm, "values": values,
                "score": predictions[algorithm], "predictions": predictions,
            }

    output = st.session_state.get("prediction", {})
    valid = output.get("schema") == "prediction-studio-v1"
    st.markdown('<div class="hub-section"><h2>Score report</h2>'
                '<p>Simulated result and suggestions based on your selected study details.</p></div>',
                unsafe_allow_html=True)
    score_col, tips_col = st.columns([1, 1], gap="medium")
    with score_col:
        with st.container(border=True, key="hub_score_report"):
            if not valid:
                st.markdown('<div class="hub-score"><div class="hub-score-label">Estimated practice score</div>'
                            '<div class="hub-score-value">— <span>/ 100</span></div>'
                            '<p>Calculate a score using the sliders above.</p></div>', unsafe_allow_html=True)
            else:
                score = output["score"]
                st.markdown(
                    '<div class="hub-score"><div class="hub-score-label">Estimated practice score</div>'
                    f'<div class="hub-score-value">{score:.1f}<span> / 100</span></div>'
                    f'<div class="hub-score-track"><i style="width:{score:.1f}%"></i></div>'
                    '<div class="hub-score-scale"><span>0</span><span>100</span></div>'
                    '</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="hub-score-metrics"><div><span>Percentage</span><strong>{score:.1f}%</strong></div>'
                            f'<div><span>Demo grade</span><strong>{demo_grade(score)}</strong></div></div>',
                            unsafe_allow_html=True)
                st.caption(f"Model: {output['algorithm']} · Educational demo only; actual exam score nahi.")
    with tips_col:
        with st.container(border=True, key="hub_score_actions"):
            st.markdown('<div class="predict-heading">What to practice next</div>', unsafe_allow_html=True)
            if valid:
                for tip in plain_study_suggestions(output["values"]):
                    st.markdown(f"- {tip}")
                st.button("Create my study plan", icon=NAV_ICONS["Study Planner"], type="primary",
                          on_click=navigate, args=(st, "Study Planner"), key="prediction_plan", width="stretch")
                st.caption("Study suggestions, guaranteed score improvements nahi.")
            else:
                st.info("Calculate the practice score to get study suggestions.")
                st.button("Explore practice quizzes", icon=NAV_ICONS["MCQ & Quiz"],
                          on_click=navigate, args=(st, "MCQ & Quiz"), key="hub_predict_quiz", width="stretch")
    if valid:
        with st.expander("Compare models and view detailed input analysis"):
            st.markdown("**Models used for this score**")
            a,b=st.columns(2)
            a.metric("Random Forest", f"{output['predictions']['Random Forest']:.1f}/100")
            b.metric("Linear Regression", f"{output['predictions']['Linear Regression']:.1f}/100")
            st.caption("Same inputs par dono models ka estimate alag ho sakta hai.")
            st.subheader("Selected inputs vs demo dataset")
            bench = scenario_benchmark(trained["frame"], output["values"])
            fig = go.Figure()
            fig.add_bar(y=bench["Input"], x=bench["Scenario"], name="Selected inputs",
                        orientation="h", marker_color="#087F6D")
            fig.add_bar(y=bench["Input"], x=bench["Synthetic mean"], name="Demo dataset average",
                        orientation="h", marker_color="#B9D8BE")
            fig.update_layout(barmode="group", xaxis={"range": [0, 100], "title": "Scale (0–100)"})
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(chart_style(fig, 380), width="stretch", key="scenario_benchmark")
            st.caption("Study time is scaled from 0–6 hours to 0–100. Other values are percentages. The average is fictional.")
        report = {
            "scenario": output["label"], "model": output["algorithm"],
            **output["values"], "simulated_score": output["score"],
            "demo_grade": demo_grade(output["score"]),
            "linear_regression_score": output["predictions"]["Linear Regression"],
            "random_forest_score": output["predictions"]["Random Forest"],
            "note": "Synthetic educational simulation, not actual exam marks",
        }
        st.download_button("Download prediction summary", pd.DataFrame([report]).to_csv(index=False),
                           file_name="StudyMate_Prediction_Simulation.csv", mime="text/csv",
                           icon=":material/download:")


def plain_study_suggestions(values):
    """Simple Hinglish study suggestions from the entered example inputs."""
    suggestions = []
    if values["previous_exam_marks"] < 75:
        suggestions.append("Pichhle exam ki galtiyan dekho aur un topics ke questions dobara solve karo.")
    if values["quiz_average"] < 75:
        suggestions.append("Adaptive Quiz mein weak topics ki practice karo.")
    if values["topics_revised"] < 75:
        suggestions.append("Revision Checklist se pending topics choose karo; flashcards se revise karo.")
    if values["assignment_completion"] < 75:
        suggestions.append("Pending assignments ki list banao aur ek-ek karke poore karo.")
    if values["attendance_percentage"] < 75:
        suggestions.append("Missed classes ke notes dekho. Zarurat ho toh teacher se important topics puchho.")
    suggestions.append("Chhote study sessions rakho aur beech mein regular breaks lo.")
    return suggestions


def prediction_dataset_tab(st, trained, go, px):
    frame = trained["frame"]
    st.subheader("Practice dataset (fictional examples)")
    st.caption("Yeh 1,000 example records model training ke liye banaye gaye hain.")
    a, b, c, d = st.columns(4)
    a.metric("Records", f"{len(frame):,}")
    b.metric("Input features", len(PERFORMANCE_FEATURES))
    c.metric("Mean simulated score", f"{frame['assessment_score'].mean():.1f}")
    d.metric("Score range", f"{frame['assessment_score'].min():.0f}–{frame['assessment_score'].max():.0f}")
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            key = st.selectbox("Explore a feature", PERFORMANCE_FEATURES,
                               format_func=lambda x: FEATURE_LABELS[x], key="explore_feature")
            scatter = px.scatter(frame, x=key, y="assessment_score", opacity=.55,
                                 labels={key: FEATURE_LABELS[key], "assessment_score": "Simulated score"},
                                 color_discrete_sequence=["#087F6D"])
            st.plotly_chart(chart_style(scatter), width="stretch", key="dataset_scatter")
    with right:
        with st.container(border=True):
            st.markdown("**Score distribution**")
            histogram = px.histogram(frame, x="assessment_score", nbins=20,
                                     labels={"assessment_score":"Simulated score"},
                                     color_discrete_sequence=["#68A98F"])
            st.plotly_chart(chart_style(histogram), width="stretch", key="dataset_hist")
    with st.container(border=True):
        st.subheader("Correlation matrix")
        columns = PERFORMANCE_FEATURES + ["assessment_score"]
        corr = frame[columns].corr()
        short = ["Study hours", "Prior marks", "Attendance", "Assignments", "Quiz avg", "Revision", "Sim. score"]
        heat = go.Figure(go.Heatmap(z=corr.to_numpy(), x=short, y=short,
                                  zmin=-1, zmax=1, colorscale="Greens",
                                  text=np.round(corr.to_numpy(), 2), texttemplate="%{text}",
                                  colorbar={"title": "r"}))
        heat.update_layout(xaxis={"tickangle": -25})
        st.plotly_chart(chart_style(heat, 430), width="stretch", key="dataset_correlation")
        st.caption("Correlations are properties of the invented data-generating formula; they do not prove what causes real students' performance.")
    st.subheader("Dataset preview")
    st.dataframe(frame.head(30), hide_index=True, width="stretch")
    st.download_button("Download synthetic dataset", frame.to_csv(index=False),
                       file_name="performance_dataset.csv", mime="text/csv", key="download_simulated_data")


def prediction_evaluation_tab(st, trained, go, px):
    st.subheader("Compare the two prediction models")
    st.caption(f"{trained['train_samples']} training records · {trained['test_samples']} unseen test records · Same split for both models")
    results = trained["models"]
    comparison = pd.DataFrame([
        {"Model": model, "MAE (points)": round(values["mae"], 2),
         "RMSE (points)": round(values["rmse"], 2), "R²": round(values["r2"], 3)}
        for model, values in results.items()
    ])
    st.dataframe(comparison, hide_index=True, width="stretch")
    model = st.selectbox("Inspect algorithm", PERFORMANCE_MODELS, index=1, key="evaluate_model")
    result = results[model]
    a, b, c = st.columns(3)
    a.metric("Mean absolute error", f"{result['mae']:.2f}")
    b.metric("Root mean squared error", f"{result['rmse']:.2f}")
    c.metric("R² score", f"{result['r2']:.3f}")
    st.caption("MAE = average error in marks. RMSE = larger errors ko zyada weight dene wala score. R² = data ko model kitna fit karta hai; yeh accuracy percentage nahi hai.")

    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**Actual vs predicted (test set)**")
            compare = result["comparison"]
            fig = px.scatter(compare, x="Actual score", y="Predicted score", opacity=.62,
                             color_discrete_sequence=["#087F6D"])
            fig.add_trace(go.Scatter(x=[0,100], y=[0,100], mode="lines",
                                     name="Perfect prediction", line={"color":"#88A99B","dash":"dash"}))
            fig.update_xaxes(range=[0,100])
            fig.update_yaxes(range=[0,100])
            st.plotly_chart(chart_style(fig), width="stretch", key="actual_predicted")
    with right:
        with st.container(border=True):
            st.markdown("**Residual distribution**")
            fig = px.histogram(result["comparison"], x="Residual", nbins=20,
                               color_discrete_sequence=["#68A98F"])
            fig.update_xaxes(title="Actual − predicted score")
            st.plotly_chart(chart_style(fig), width="stretch", key="residual_hist")
    with st.container(border=True):
        st.subheader("Relative feature importance")
        factors = result["importance"]
        fig = px.bar(factors, x="Relative importance", y="Input",
                     orientation="h", color_discrete_sequence=["#087F6D"])
        st.plotly_chart(chart_style(fig, 380), width="stretch", key="model_importance")
        st.caption("Random Forest uses its learned feature importance; Linear Regression uses normalized absolute coefficients multiplied by training feature standard deviations. Neither demonstrates causality.")


def prediction_guide_tab(st):
    st.subheader("How the AI model works (viva preparation)")
    with st.container(border=True):
        st.markdown("**ML workflow**")
        st.write("Synthetic data → select numeric input features → 80/20 train-test split → train models → evaluate predictions → display simulated marks and study suggestions.")
        st.caption("The target score is generated by a fictional weighted formula with random noise. No actual student grades or identifiers are used.")
    topics = [
        ("What is regression?", "Regression estimates a continuous numerical value. This demonstration estimates a simulated assessment score."),
        ("Why Linear Regression?", "Linear Regression learns a linear relationship between numeric inputs and a target; it is a clear baseline."),
        ("Why Random Forest?", "Random Forest combines many decision trees and can capture nonlinear relationships between inputs."),
        ("What is data leakage?", "Data leakage happens when information unavailable at prediction time is used in the training process. This project trains both models on the training split only and evaluates on separate test examples."),
        ("How are the models evaluated?", "MAE measures mean absolute error, RMSE emphasizes larger errors, and R² measures improvement relative to a mean prediction baseline."),
        ("Can the model predict actual exam grades?", "No. The scores and grading bands are synthetic and illustrate the ML workflow. Real forecasts need appropriate consent, representative data and careful validation."),
        ("What is the difference between prediction and study suggestions?", "The models estimate a synthetic numerical score. Learning suggestions are separate, transparent rules based on the entered academic scenario."),
    ]
    for question, answer in topics:
        with st.expander(question):
            st.write(answer)
    st.subheader("Illustrative grade bands")
    st.dataframe(pd.DataFrame({
        "Simulated score": ["90–100", "80–<90", "70–<80", "60–<70", "50–<60", "40–<50", "Below 40"],
        "Demo grade": ["A+", "A", "B+", "B", "C", "D", "F"],
    }), hide_index=True, width="stretch")
    st.caption("Not an official grading system or assessment of a student's abilities.")


def performance_page(st, data):
    page_header(st, "AI score prediction",
                "Study details enter karo, estimated practice score dekho, aur revision ke suggestions pao.", "📈")
    st.markdown('<div class="pred-note"><strong>Educational demo:</strong> 1,000 fictional study records par based hai. '
                'Result real exam marks ya student ki ability ka prediction nahi hai.</div>', unsafe_allow_html=True)
    try:
        import plotly.express as px
        import plotly.graph_objects as go
    except ImportError:
        st.error("Plotly is required for the prediction charts. Run: python -m pip install plotly")
        return
    try:
        trained = st.cache_resource(train_performance_model)(
            str(PERFORMANCE_DATASET), PERFORMANCE_DATASET.stat().st_mtime_ns
        )
    except (ValueError, OSError) as exc:
        st.error(f"Performance model unavailable: {exc}")
        st.info("Keep the updated performance_dataset.csv beside app.py, or extract the complete project ZIP.")
        return

    predict, explore, evaluate, guide = st.tabs([
        "Predict score", "View dataset", "Compare ML models", "How it works",
    ])
    with predict:
        prediction_form(st, data, trained, go)
    with explore:
        prediction_dataset_tab(st, trained, go, px)
    with evaluate:
        prediction_evaluation_tab(st, trained, go, px)
    with guide:
        prediction_guide_tab(st)


def flashcards_page(st, data):
    page_header(st, "Interactive Flashcards", "Read the question, remember the answer, then reveal it and mark it complete.", "🗂️")
    with st.container(border=True):
        c1, c2 = st.columns([2, 1])
        with c1:
            subject = st.selectbox("Subject", data["subject"].unique(), key="flash_subject")
        with c2:
            only_pending = st.checkbox("Show unmastered only", key="flash_pending")
    subset = data[data["subject"] == subject].copy()
    all_cards = [(topic_id(row["subject"], row["question"]), row["question"], row["answer"])
                 for _, row in subset.iterrows()]
    mastered = st.session_state.get("flashcard_mastered", set())
    count = sum(item[0] in mastered for item in all_cards)
    st.progress(count / len(all_cards))
    st.caption(f"{count} of {len(all_cards)} flashcards marked mastered for {subject}.")
    cards = [card for card in all_cards if card[0] not in mastered] if only_pending else all_cards
    if not cards:
        st.success("All cards in this subject are marked mastered. You can review them again.")
        return
    mode = (subject, only_pending)
    if st.session_state.get("flash_mode") != mode:
        st.session_state.flash_mode = mode
        st.session_state.flash_index = 0
        st.session_state.flash_revealed = False
    index = min(st.session_state.get("flash_index", 0), len(cards) - 1)
    st.session_state.flash_index = index
    identifier, question, answer = cards[index]
    with st.container(border=True):
        st.caption(f"Card {index + 1} of {len(cards)}")
        st.subheader(question)
        if st.session_state.get("flash_revealed", False):
            st.success(answer)
            if identifier not in mastered:
                if st.button("Mark as mastered", type="primary", key="mark_mastered"):
                    st.session_state.flashcard_mastered = set(mastered) | {identifier}
                    sync_progress(st)
                    st.session_state.flash_revealed = False
                    st.rerun()
            else:
                st.caption("Already marked mastered.")
        else:
            if st.button("Reveal answer", type="primary"):
                st.session_state.flash_revealed = True
                st.rerun()
        prev, shuffle, nxt = st.columns(3)
        if prev.button("Previous", disabled=index == 0, width="stretch"):
            st.session_state.flash_index = index - 1
            st.session_state.flash_revealed = False
            st.rerun()
        if shuffle.button("Random card", width="stretch"):
            st.session_state.flash_index = random.randrange(len(cards))
            st.session_state.flash_revealed = False
            st.rerun()
        if nxt.button("Next", disabled=index == len(cards) - 1, width="stretch"):
            st.session_state.flash_index = index + 1
            st.session_state.flash_revealed = False
            st.rerun()


def answer_practice_page(st, data):
    page_header(st, "AI Answer Practice", "Write your answer and compare it with the reference answer.", "✍️")
    left, right = st.columns([1, 1], gap="large")
    with left:
        with st.container(border=True):
            subject = st.selectbox("Choose a subject", data["subject"].unique(), key="answer_subject")
            selected = data[data["subject"] == subject]
            question = st.selectbox("Choose a practice question", selected["question"], key="answer_question")
            identifier = topic_id(subject, question)
            user_answer = st.text_area("Your written answer", height=180, max_chars=5000,
                                       placeholder="Explain the concept in your own words…",
                                       key=f"written_{identifier}")
            evaluate = st.button("Compare answer", type="primary")
    if evaluate:
        if not user_answer.strip():
            st.warning("Please write an answer before comparing.")
            return
        reference = selected[selected["question"] == question].iloc[0]["answer"]
        score, shared, missing = compare_answer(user_answer, reference)
        st.session_state.answer_feedback = {"id": identifier, "alert": learning.warning(user_answer,reference), "score": score, "shared": shared,
                                           "missing": missing, "reference": reference}
    with right:
        with st.container(border=True):
            feedback = st.session_state.get("answer_feedback", {})
            if feedback.get("id") != identifier:
                st.subheader("Answer feedback")
                st.write("Write and compare an answer to see the reference and matching concepts.")
            else:
                if feedback.get("alert"):
                    st.warning(feedback["alert"])
                else:
                    st.metric("Word overlap (not a grade)", f"{feedback['score']:.1f}%")
                    st.progress(feedback["score"] / 100)
                st.subheader("Reference answer")
                st.write(feedback["reference"])
                st.markdown("**Shared terms**")
                st.write(", ".join(feedback["shared"]) or "No matching terms found.")
                st.markdown("**Reference terms to review**")
                st.write(", ".join(feedback["missing"][:15]) or "All reference terms are present.")
            st.caption("Text similarity is a word-overlap indicator, not an exam mark or a factual correctness score. A valid paraphrase can have low overlap.")


def update_revision(st, identifier, widget_key):
    done = set(st.session_state.get("revision_done", set()))
    if st.session_state[widget_key]:
        done.add(identifier)
    else:
        done.discard(identifier)
    st.session_state.revision_done = done
    sync_progress(st)


def revision_tracker_page(st, data):
    page_header(st, "Revision Tracker", "Check off topics you have revised and download a record of your current progress.", "✅")
    done = st.session_state.get("revision_done", set())
    subject = st.selectbox("Subject", data["subject"].unique(), key="tracker_subject")
    selected = data[data["subject"] == subject]
    count = sum(topic_id(row["subject"], row["question"]) in done for _, row in selected.iterrows())
    c1, c2, c3 = st.columns(3)
    c1.metric("Revised in subject", f"{count}/{len(selected)}")
    c2.metric("All revised topics", len(done))
    c3.metric("Topics remaining", len(data) - len(done))
    st.progress(count / len(selected))
    with st.container(border=True):
        st.subheader(f"{subject} revision checklist")
        for _, row in selected.iterrows():
            identifier = topic_id(row["subject"], row["question"])
            widget_key = "rev_" + identifier
            st.checkbox(row["question"], value=identifier in done, key=widget_key,
                        on_change=update_revision, args=(st, identifier, widget_key))
    report = data[["subject", "question"]].copy()
    report["revised"] = [
        topic_id(subject, question) in done
        for subject, question in zip(report["subject"], report["question"])
    ]
    st.download_button("Download revision progress", report.to_csv(index=False),
                       file_name="Revision_Progress.csv", mime="text/csv", type="primary")
    st.caption("Progress is automatically saved to your connected profile." if st.session_state.get("profile_key") else "Guest progress lasts for this session.")


def analytics_page(st, data):
    page_header(st, "Learning Analytics", "See your quiz marks, correct answers and completed revision topics.", "📊")
    history = st.session_state.get("quiz_history", [])
    revised = st.session_state.get("revision_done", set())
    mastered = st.session_state.get("flashcard_mastered", set())
    answered = sum(item["total"] for item in history)
    correct = sum(item["score"] for item in history)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Quiz attempts", len(history))
    c2.metric("Answered correctly", f"{correct}/{answered}")
    c3.metric("Topics revised", f"{len(revised)}/{len(data)}")
    c4.metric("Mastered cards", len(mastered))

    st.subheader("Revision completion")
    progress = []
    for subject in data["subject"].unique():
        rows = data[data["subject"] == subject]
        count = sum(topic_id(row["subject"], row["question"]) in revised for _, row in rows.iterrows())
        progress.append({"Subject": subject, "Revision (%)": round(100 * count / len(rows), 1)})
    with st.container(border=True):
        st.bar_chart(pd.DataFrame(progress).set_index("Subject"), color="#68A98F")
    if not history:
        st.info("Take a quiz to unlock quiz performance insights.")
        st.button("Start a quiz", on_click=navigate, args=(st, "MCQ & Quiz"), type="primary")
        return

    stats = subject_stats(history, list(data["subject"].unique()))
    valid = stats[stats["Attempted"] > 0]
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Accuracy by subject")
            st.bar_chart(valid.set_index("Subject")[["Accuracy"]], color="#087F6D")
    with right:
        with st.container(border=True):
            st.subheader("Quiz performance trend")
            trend = pd.DataFrame([
                {"Attempt": i, "Accuracy (%)": round(100 * item["score"] / item["total"], 1)}
                for i, item in enumerate(history, 1)
            ]).set_index("Attempt")
            st.line_chart(trend, color="#087F6D")
    st.subheader("Attempt history")
    table = pd.DataFrame([
        {"Time": item["time"], "Subject": item["subject"], "Score": item["score"], "Total": item["total"],
         "Accuracy (%)": round(100 * item["score"] / item["total"], 1)}
        for item in history
    ])
    st.dataframe(table, hide_index=True, width="stretch")
    st.download_button("Download quiz analytics", table.to_csv(index=False),
                       file_name="Quiz_Analytics.csv", mime="text/csv")
    st.caption("Session activity only. These metrics do not measure real exam performance.")


def coach_page(st, data):
    page_header(st, "Smart Study Coach", "See which topics to practice next based on your quiz answers and revision.", "💡")
    history = st.session_state.get("quiz_history", [])
    revised = st.session_state.get("revision_done", set())
    picks = study_recommendations(data, history, revised)
    if not history:
        st.info("Your study suggestions currently use unreviewed topics. Complete quizzes to personalize priorities.")
    for rec in picks:
        with st.container(border=True):
            st.subheader(rec["subject"])
            st.caption(rec["reason"])
            if rec["topics"]:
                for topic in rec["topics"]:
                    st.markdown(f"- {topic}")
            else:
                st.write("All topics in this subject are marked revised. Review them again if helpful.")
    c1, c2 = st.columns(2)
    c1.button("Open revision tracker", on_click=navigate, args=(st, "Revision Tracker"),
              type="primary", width="stretch")
    c2.button("Practice with a quiz", on_click=navigate, args=(st, "MCQ & Quiz"), width="stretch")
    st.caption("Recommendations use simple rules and your quiz history; they are not generated by a language model.")


def about(st):
    page_header(st, "About StudyMate AI", "Learn how StudyMate works and what technologies it uses.", "🎓")
    st.subheader("How the application works")
    cols = st.columns(2)
    details = [
        ("Text matching", "TF-IDF converts questions into weighted word vectors. Cosine similarity retrieves a related stored answer."),
        ("PDF search", "The PDF is split into overlapping text passages and the closest matching passage is returned."),
        ("Quizzes and notes", "Questions are selected from the dataset, while notes are compiled or extracted from study text."),
        ("Study planner", "Available daily study minutes are distributed across selected subjects and topics."),
        ("Machine learning", "Linear Regression and Random Forest models learn from synthetic examples and are compared on the same held-out split."),
        ("Progress and recommendations", "SQLite profiles preserve quiz and revision activity. Rule-based adaptive practice prioritizes recent mistakes."),
    ]
    for index, (title, text) in enumerate(details):
        with cols[index % 2]:
            with st.container(border=True):
                st.subheader(title)
                st.write(text)

    st.subheader("Technology stack")
    with st.container(border=True):
        st.write("Python · Streamlit · Pandas · NumPy · Scikit-learn · PyPDF")
    st.info("This application combines retrieval-based NLP with an experimental ML predictor trained on synthetic data. It is not a generative language model. Matches may be imperfect; image-only PDFs require OCR; predicted scores are simulated.")


def main(public_demo=False):
    import streamlit as st

    st.set_page_config(page_title="StudyMate AI 2.1 | Learning workspace", page_icon="🎓", layout="wide", initial_sidebar_state="auto")
    st.session_state.public_demo=public_demo
    st.markdown(STYLE, unsafe_allow_html=True)
    if studio.extra_state(st)["settings"].get("theme") == "Dark":
        st.markdown(studio.DARK_CSS, unsafe_allow_html=True)

    try:
        data = load_dataset() if public_demo else studio.merged_data(load_dataset())
    except (OSError, ValueError, pd.errors.ParserError) as exc:
        st.error(f"Dataset error: {exc}")
        st.info("Keep dataset.csv in the same folder as app.py and check its column names.")
        st.stop()
        return

    concepts=concept_bank(data)
    page = sidebar(st, data)
    if st.session_state.get("progress_error"):
        st.warning(st.session_state.progress_error)
    if public_demo:
        st.caption("StudyMate AI  •  Public demo  /  Progress lasts for this session. Use sample documents only.")
        if page in {"Admin Workspace","Feedback","Study Profile"}:
            st.info("This feature is available in the local edition. The public demo uses temporary guest sessions.")
            st.button("Return to dashboard",on_click=navigate,args=(st,"Dashboard"))
            return
    if page == "Dashboard":
        dashboard(st, data)
    elif page in learning.PAGES:
        learning.PAGES[page](st,data,sys.modules[__name__])
    elif page == "AI Chatbot":
        chatbot(st, data)
    elif page == "Study Material":
        study_material(st, data)
    elif page == "PDF Assistant":
        pdf_assistant(st)
    elif page == "MCQ & Quiz":
        quiz_page(st, data)
    elif page == "Adaptive AI Quiz":
        quiz_page(st, data, adaptive=True)
    elif page == "Mistake Notebook":
        mistake_notebook_page(st, data)
    elif page == "Study Profile":
        study_profile_page(st)
    elif page == "Multilingual Learning":
        multilingual_page(st, concepts)
    elif page == "Document Tutor":
        document_tutor_page(st)
    elif page == "Notes Generator":
        notes_page(st, concepts)
    elif page == "Study Planner":
        planner_page(st, concepts)
    elif page == "Flashcards":
        flashcards_page(st, concepts)
    elif page == "Answer Practice":
        answer_practice_page(st, concepts)
    elif page == "Performance Predictor":
        performance_page(st, concepts)
    elif page == "Revision Tracker":
        revision_tracker_page(st, concepts)
    elif page == "Learning Analytics":
        analytics_page(st, concepts)
    elif page == "Smart Study Coach":
        coach_page(st, concepts)
    elif page in studio.PAGES_MAP:
        studio.PAGES_MAP[page](st, concepts if page in {"Viva Preparation","Mind Map","Personal Roadmap","Exam & Revision"} else data, sys.modules[__name__])
    else:
        about(st)


if __name__ == "__main__":
    # Keep the data and search caches alive across Streamlit script reruns.
    import app as workspace
    workspace.main()
