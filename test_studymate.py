"""Run with python -m unittest test_studymate.py. No real student data needed."""
import io
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from pypdf import PdfReader
import app
import advanced as studio

class StudyMateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=app.load_dataset()
    def test_datasets_and_ml(self):
        self.assertEqual(len(self.data),50000)
        self.assertEqual(len(app.concept_bank(self.data)),1000)
        self.assertEqual(self.data[self.data.kind=="Generated practice"].family.nunique(),49)
        self.assertEqual(len(self.data.drop_duplicates(["subject","question"])),50000)
        self.assertEqual(self.data.subject.nunique(),20)
        self.assertEqual(len(app.load_multilingual()),100)
        model=app.train_performance_model()
        self.assertEqual(model["test_samples"],200)
        score=app.predict_practice_score(model,dict(zip(app.PERFORMANCE_FEATURES,[2,70,80,80,70,60])))
        self.assertTrue(0<=score<=100)
    def test_retrieval(self):
        self.assertEqual(app.match_question(self.data,"What is Python?")["subject"],"Python")
        self.assertEqual(len(studio.nlp_evaluation(app,self.data)),20)
    def test_full_form_lookup(self):
        import acronym_glossary
        self.assertGreaterEqual(len(acronym_glossary.load_glossary()), 150)
        for q in ["dbms ka full form", "DBMS FULL FORM", "Full form of DBMS", "D.B.M.S. full form", "D B M S full form", "डीबीएमएस का पूरा नाम", "DBMS"]:
            self.assertIn("Database Management System", app.match_question(self.data, q)["answer"], q)
        for q, expansion in [("RDBMS full form","Relational Database Management System"),("SQL stands for?","Structured Query Language"),("CPU full form","Central Processing Unit"),("NLP full form","Natural Language Processing")]:
            self.assertIn(expansion,app.match_question(self.data,q)["answer"])
        self.assertIn("Relational Database Management System",app.match_question(self.data,"DBMS aur RDBMS ka full form")["answer"])
        self.assertIsNone(app.match_question(self.data,"XYZXYZ full form"))
        self.assertEqual(app.match_question(self.data,"What is first normal form?")["subject"],"DBMS")
        for language in ["Hindi","Hinglish"]:
            hit=app.match_multilingual(app.load_multilingual(),"DBMS ka full form",language)
            self.assertIn("Database Management System",hit[app.LANGUAGE_FIELDS[language][1]])
    def test_paper_and_pdf(self):
        rows=studio.build_paper(self.data[self.data.subject=="AI"],20,2,seed=42)
        self.assertEqual(len(rows),10)
        self.assertEqual(len({r["question"] for r in rows}),10)
        pdf=studio.pdf_bytes("Test",[(r["question"],r["answer"]) for r in rows])
        self.assertGreater(len(PdfReader(io.BytesIO(pdf)).pages),0)
        with self.assertRaises(ValueError):studio.build_paper(self.data.iloc[:2],100,1)
    def test_account_security_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"test.sqlite3"
            progress={"quiz_history":[],"extra":studio.fresh_extra()}
            progress["extra"]["bookmarks"]=["test_topic"]
            key=studio.register("test_user","test-strength-password",progress,path)
            self.assertIsNone(studio.authenticate("test_user","wrong_password",path))
            self.assertEqual(studio.authenticate("test_user","test-strength-password",path),(key,progress))
            with self.assertRaises(ValueError):studio.register("test_user","another-test-password",progress,path)
            with studio.connect(path) as c:
                row=c.execute("SELECT password_hash,salt FROM accounts").fetchone()
                self.assertNotEqual(row[0],"test-strength-password")
                c.execute("INSERT INTO feedback(owner,rating,message,created) VALUES(?,?,?,?)",(key,4,"sample","2026-12-19"))
            self.assertTrue(studio.delete_account("test_user","test-strength-password",path))
            self.assertIsNone(studio.authenticate("test_user","test-strength-password",path))
            with studio.connect(path) as c:
                self.assertEqual(c.execute("SELECT count(*) FROM feedback").fetchone()[0],0)
    def test_custom_questions(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"test.sqlite3"
            with studio.connect(db) as c:
                c.execute("INSERT INTO extra_questions(subject,question,answer) VALUES(?,?,?)",("Python","Sample test question","Sample reference"))
            self.assertEqual(len(studio.merged_data(self.data,db)),50001)
    def test_generated_practice_and_calculator(self):
        practice=self.data[self.data.kind=="Generated practice"]
        import random
        for r in practice.sample(49,random_state=42).itertuples():
            self.assertTrue(app.match_question(self.data,r.question)["answer"].startswith(r.answer))
        self.assertIn("67",app.match_question(self.data,"Calculate 25 + 42")["answer"])
        self.assertIn("45",app.match_question(self.data,"Convert 101101 to decimal")["answer"])
        self.assertIsNone(app.match_question(self.data,"calculate 13 + something 99"))
        quiz=app.make_quiz(practice,"DBMS",20,random.Random(42))
        self.assertEqual(len(quiz),20)
        self.assertTrue(all(len(set(item["options"]))==4 for item in quiz))
    def test_pdf_without_reportlab(self):
        from unittest.mock import patch
        import builtins
        orig=builtins.__import__
        def block(name,*args,**kw):
            if name.startswith("reportlab"):raise ModuleNotFoundError("simulated missing reportlab")
            return orig(name,*args,**kw)
        with patch("builtins.__import__",side_effect=block):
            pdf=studio.pdf_bytes("My learning progress",[("Overview","Questions answered: 0"),("Notes","Test")])
        result=PdfReader(io.BytesIO(pdf))
        self.assertIn("Questions answered: 0",result.pages[0].extract_text())
    def test_admin_setup(self):
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{"STUDYMATE_ADMIN_PASSWORD":""}),tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/"test.sqlite3"
            self.assertFalse(studio.owner_configured(db))
            studio.set_owner_password("private-owner-test-password",db)
            self.assertTrue(studio.owner_configured(db))
            self.assertFalse(studio.verify_owner_password("incorrect",db))
            self.assertTrue(studio.verify_owner_password("private-owner-test-password",db))
            with self.assertRaises(ValueError):studio.set_owner_password("different-long-password",db)
            with studio.connect(db) as c:
                self.assertNotEqual(c.execute("SELECT password_hash FROM owner_admin").fetchone()[0],"private-owner-test-password")
    def test_optional_local_ai(self):
        import local_tutor
        from unittest.mock import patch,MagicMock
        fake=MagicMock()
        fake.__enter__.return_value.read.return_value=b'{"message":{"content":"This is a mock answer."}}'
        opener=MagicMock();opener.open.return_value=fake
        with patch("urllib.request.build_opener",return_value=opener):
            answer,error=local_tutor.ask_local_tutor("Explain a compiler","English")
        self.assertEqual(answer,"This is a mock answer.")
        self.assertIsNone(error)
        self.assertIsNone(local_tutor.ask_local_tutor("buy alcohol","English")[0])
    def test_ocr_if_available(self):
        import shutil
        if not shutil.which("tesseract"):self.skipTest("Optional local Tesseract engine unavailable")
        im=Image.new("RGB",(900,130),"white");draw=ImageDraw.Draw(im)
        try:font=ImageFont.truetype("DejaVuSans.ttf",40)
        except OSError:font=ImageFont.load_default(size=32)
        draw.text((18,25),"What is Python?",font=font,fill="black")
        buf=io.BytesIO();im.save(buf,format="PNG")
        self.assertIn("Python",studio.ocr_image(buf.getvalue()))
    def test_quiz(self):
        quiz=app.make_quiz(self.data,"AI",10)
        self.assertEqual(len(quiz),10)
        self.assertEqual(app.quiz_record("test","AI",quiz,[q["correct"] for q in quiz])["score"],10)
if __name__=="__main__":unittest.main(verbosity=2)
