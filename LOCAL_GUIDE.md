# StudyMate AI 2.1 | Guided learning for BCA

Educational Python/Streamlit project with 40 pages, 38 learning tools, 20 subjects and a mint-green/cream dashboard.

## Run on Windows

1. Stop the older Streamlit app with Ctrl+C in its terminal.
2. Extract the entire ZIP into a new folder. Open the extracted StudyMate-AI folder in VS Code or Google Antigravity.
3. Open its terminal and execute:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Or double-click Start_StudyMate.bat. Open the displayed local URL.
Keep every bundled file in the project folder; don't replace just app.py.
To preserve previous local profiles, back up the private .studymate folder and copy it into the extracted project before starting. Never publish that folder.

## What's new in 2.1

- Case Practice offers one short scenario for each of the 20 subjects. Each wrong choice has its own explanation. A Hinglish hint is available before submitting. Download a PDF of attempted cases. These scenarios are separate from the 50,000-question bank.
- The dashboard tracks solved cases. First-attempt results and latest outcomes are saved separately from regular quiz marks. Guests keep them only for the active session.
- After submitting a regular or adaptive quiz, retry the missed questions as a fresh attempt or schedule them for tomorrow. A retry counts in quiz history. The notebook retains the original error after correction. Filter by subject to retry up to 20 unresolved questions at once.
- Exam & Revision can start a practice set of up to 20 due questions. Use Reviewed to move a reminder forward. An earlier reminder is preserved when scheduling the same question again.
- The enhanced Windows launcher checks installed package versions before running pip. First installation requires internet. The Python dependency check was tested on Linux. The batch launcher itself needs Windows testing.
- Keep practice.py, cases.psv and check_setup.py in the root project folder. Run the included tests from this folder. smoke_test.py also checks case feedback, reminders and mistake correction.

## Guided learning in 2.0

See DEMO_HINDI.md for a three-minute walkthrough. Python 3.12 was used for the automated checks.

- Dashboard tracks a daily goal of ten submitted quiz questions and consecutive active days through today or yesterday. Open Visual binary search to explore a successful and an unsuccessful lookup.
- Concept Lab includes 15 guided lessons. Explanations are in English, Hindi and Hinglish. Examples and checks are in English. The chatbot supports short and detailed explanations for those topics. Try “Primary key kya hai” followed by “example do” or “common mistake”. A new unrelated query clears the guided topic.
- Course Builder saves personal syllabus units and exports assignments with a separate marking guide. The selected questions can be used in quizzes, mock tests, viva and the paper generator. The built-in practice units are approximate. No university syllabus is assumed.
- Interview Studio covers five Python and SQL cases with follow-ups. The code examples are static and do not execute arbitrary user input.
- Attendance Planner distinguishes the number of consecutive classes required from the minimum attendance over all remaining classes.
- Mixed quizzes aim for half concept questions when both pools allow it. Adaptive selection prioritizes past mistakes. Answer Practice and Viva flag possible negation conflicts and hide the overlap percentage in these cases. This rule can miss contradictions or flag correct paraphrases. It cannot assign grades.

### Files

The new learning.py module contains the four tools, lesson lookup and quiz sampling. lessons.psv is UTF-8 pipe-delimited content keyed to the concept bank. Keep it alongside app.py. The original Project_Report.pdf describes the earlier edition. Refer to this README for version 2.0 and 2.1 changes.

## Base edition features

- Actual 50,000 unique subject/question records (not just a dashboard display change).
- 1,000 original concept questions and 49,000 generated numerical/logic exercises, across 49 exercise families. These are not 50,000 independent concept topics. The dashboard distinguishes the two counts and 20 subjects.
- 153 acronym definitions; DBMS ka full form, D.B.M.S., full form of DBMS and supported Hindi phrases work offline.
- Exact question matching, educational TF-IDF retrieval, and a bounded calculator for supported arithmetic, percentages, averages and number-base conversions. Unsupported questions receive a not-found message rather than an invented reference.
- Practice material is paginated and filtered by subject, exercise family and question type. Revision and flashcards track concept topics separately. 
- Progress Report and Question Paper PDFs support a lightweight fallback if ReportLab is not installed. The fallback uses basic Western text fonts; TXT export preserves other scripts. Install requirements for the best PDF layout.
- Private owner setup script replaces the need to manually configure an environment password in local installations.

## Admin Workspace

1. On your own computer, run `python setup_admin.py` in the extracted folder (or double-click Setup_Admin.bat).
2. Create a private password of 16–128 characters. Input is hidden as you type. Confirm the same password.
3. Open Admin Workspace in Streamlit, click Check setup again if shown, and unlock using your private password.

No default password or public owner signup. Passwords are salted and hashed locally; failed attempts have a cooldown. To change a forgotten password on your own computer, run `python setup_admin.py --reset`. An existing owner-only STUDYMATE_ADMIN_PASSWORD environment secret is also supported. Never put passwords or the .studymate folder into GitHub.

## Optional local AI for questions outside the question bank

The default chatbot is an offline educational retrieval system, not ChatGPT. It cannot reliably answer every possible question. For broader benign academic explanations, you may separately install Ollama from its official site and download a local model:

```powershell
ollama pull gemma3:1b
```

Start Ollama, then enable the local AI fallback checkbox in AI Chatbot. Model requests use the local loopback address only; no paid API or cloud key is required by the app. The model is a separate download and is not included in the ZIP. Actual model inference depends on your hardware and installation; only the integration response/error handling was tested with mocks. Local AI answers may be inaccurate or inappropriate, so use verified educational sources and don't treat this demo as a fully moderated public service. Default (offline) mode remains available without Ollama.

Official model and API references:
- https://ollama.com/library/gemma3:1b
- https://github.com/ollama/ollama/blob/main/docs/api.md

## Bundled datasets

- dataset.csv: 50,000 English Q&A/exercises; 1,000 curated concept entries and 49,000 generated exercises.
- core_dataset.csv: original 1,000 concept entries across AI, Python, DBMS, Networking, Cloud, Data Mining, Data Structures, Operating Systems, Web Development, Software Engineering, Cybersecurity, Java and OOP, Machine Learning, Statistics and Probability, Computer Organization, Discrete Mathematics, Linux and Shell, Computer Graphics, Data Science, and Mobile App Development.
- multilingual_dataset.csv: 100 concepts with Hindi and Hinglish translations; other built-in entries are English.
- acronyms.csv: 153 computing acronym definitions.
- performance_dataset.csv: 1,000 fictional academic examples, no real student records.

Rebuild the question bank only if desired with `python generate_question_bank.py`. It uses the supplied original concept dataset and deterministic parameterized exercise templates. Built-in data is educational practice, not official exam material.

## Learning modules

The original chatbot, study material, quizzes, adaptive quiz, mistake notebook, document tutor, flashcards, answer practice, notes generator, multilingual learning, study planner, revision tracker, learning analytics, smart coach, study profile, performance predictor and other pages are retained. Advanced modules:

| Module | How it works |
|---|---|
| Voice tutor | Optional browser speech recognition and synthesis; typed question fallback; retrieves stored answers and displays the matched source. Browser support and microphone permission vary. Speech services may use the browser provider's servers. |
| Image to answer | Local Tesseract OCR, followed by editable extracted text and source-based NLP lookup. Works best on printed text; handwriting may be inaccurate. |
| Paper generator | Filter by subject, personal semester and practice unit; choose indicative difficulty and marks; download separate practice paper and answer-key PDFs. Short reference answers are not a full official marking scheme. |
| Mock test | MCQs and optional timer; saves submitted results to learning history. Late submissions are marked as untimed practice rather than automatically grading or submitting. |
| Viva practice | Random questions with reference answer and text-similarity feedback, not an examiner's grade. |
| Mind map | Editable Graphviz diagram of selected concepts and short reference explanations. |
| Roadmap | Study tasks prioritized by recent mistakes and untested topics; suggested schedule, not a prediction. |
| Timer, revision and exams | Browser focus timer, manually recorded completed sessions, countdowns and in-app spaced review reminders (not background alerts). |
| Bookmarks and report | Save topics and export actual progress as PDF. |
| Prior papers | Upload authorized text-based PDF/TXT. Paper dataset or official papers are not supplied. |
| Account and settings | Local username/password registration, PBKDF2-HMAC-SHA256 with a unique salt and 600,000 rounds, sign-in failure cooldown, light/dark style, personal semester selection, sign out, deletion and legacy recovery codes. |
| Feedback and admin | Private local feedback, delete own feedback, owner-managed additional questions with editing/deletion/CSV export. Built-in dataset remains unchanged. |
| Evaluation | Actual synthetic-dataset test metrics, manually written 20-query retrieval diagnostic, subject counts and architecture diagram. |

### Optional OCR setup (Windows)
Install Tesseract OCR from a trusted distribution and make the tesseract.exe executable available on PATH. Alternatively set the environment variable TESSERACT_CMD to its full executable location. Verify in PowerShell with `tesseract --version`. The supplied Python requirements need no OCR-specific Python package. English OCR was tested; Hindi requires the separate Hindi Tesseract language pack. If OCR is unavailable type the question into the editable field.

### Voice and audio
Use Edge or Chrome with microphone permission when available. Check “Enable browser microphone input” before pressing Start microphone. Browser speech recognition and speech playback depend on platform support and voices. Type the question if recognition is unavailable. Microphone access is opt-in; do not provide private information.

### Storage and deployment
No real student records are used. Guest work is session-only; signed-in or recovery-code profiles save selected study activity in .studymate/learning_progress.sqlite3. Accounts do not need names or emails. Sign out on shared devices. User uploads and voice/chat inputs are session-only. Delete the local account/profile to delete its saved progress and linked feedback. Never commit .studymate/ or secrets. Do not expose this local demo as a production student information system: use HTTPS, managed credentials, persistent shared storage, proper access control and security review first.

For a ZIP upgrade, back up the .studymate folder before moving it into the new extracted directory. Start a fresh app session. Existing recovery-code profiles remain compatible.

## Model evaluation and limitations

The ML predictor trains Linear Regression and Random Forest on the same fixed 80/20 split of the artificial academic dataset and displays MAE, RMSE, R², features and simulated output. It is a demonstration only, not an actual exam forecast, ranking of students or ability assessment. TF-IDF retrieves references using textual similarity; it does not prove factual correctness. Adaptive practice is rule-based. Browser speech support and microphone permission vary; OCR requires separate Tesseract setup and is best for printed images. Unit and difficulty groupings are approximate. Uploaded documents and activity should not contain sensitive information.

## Verify

Run from the extracted project directory in a fresh local test copy.

```powershell
python -m unittest
python smoke_test.py
```

The first command runs unit tests. The second uses Streamlit AppTest to visit all pages and check guided practice, unit creation, quiz generation, follow-up chat and the binary search visualization. It does not test live speech, local model inference or Windows installation. Keep private profiles, passwords and the .studymate directory out of any shared copy.
