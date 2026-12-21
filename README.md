# StudyMate AI

**Ranjan Pandey · BCA · Silver Oak University**

A Python and Streamlit learning app that helps students practise coursework, understand mistakes and plan revision. The performance predictor compares Linear Regression and Random Forest on 1,000 synthetic student records.

## Try a three-minute demo

1. Open **Performance Predictor**. Change attendance or practice scores and compare the two model estimates. Review MAE, RMSE and R² in the evaluation section.
2. Open **Case Practice → Data Mining**. Work through the grocery basket example to distinguish confidence from support.
3. Take an **MCQ & Quiz** set. Retry missed questions and check the **Mistake Notebook** for corrected answers.
4. Open **Guided practice → Visual binary search** on the dashboard. Explore how a sorted list is narrowed at each comparison.

## How it works

| Feature | Implementation |
| --- | --- |
| Prediction | scikit-learn regressors with a fixed 80/20 training and evaluation split |
| Study search | Exact matching, TF-IDF and cosine similarity |
| Practice | 1,000 concept questions and 49,000 generated exercises in 20 subjects |
| Revision | Quiz history, filtered retries and scheduled practice |
| Guided study | English, Hindi and Hinglish explanations for selected concepts |
| Documents | PDF text extraction and optional OCR |

The predictor is an educational simulation. Its scores do not estimate a real student's ability. Retrieval similarity is not a factual grade. Use non-sensitive sample documents in the public demo.

## Run locally

Use Python 3.12. From the repository root run

```bash
python -m pip install -r requirements.txt
python -m streamlit run cloud.py
```

For the local edition with personal profiles and owner tools, run `python -m streamlit run app.py` instead. See [local setup](LOCAL_GUIDE.md) and [Hindi demo notes](DEMO_HINDI.md).

## Streamlit Community Cloud

Upload the contents of this directory to the root of a GitHub repository. Include the voice_component directory and both dependency files. In Community Cloud choose Create app, select the repository, use branch main and set the entry point to **cloud.py**. Choose Python 3.12 under Advanced settings. No API key is required.

The public entry point uses temporary guest sessions. Accounts, saved profiles, admin tools, feedback storage and the optional local model are limited to the local edition. Keep private databases, secrets, and personal files out of Git.

## Tests

```bash
python -m unittest
python smoke_cloud.py
python smoke_dashboard.py
python smoke_test.py
```

The smoke tests run through Streamlit AppTest. Browser audio, system OCR and hosted deployment require separate checks.
