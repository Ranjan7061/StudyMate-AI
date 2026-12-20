import unittest
from datetime import date
import app
import practice as p

class PracticeTests(unittest.TestCase):
    def test_subjects_and_feedback(self):
        self.assertEqual(set(p.CASES),set(app.load_dataset().subject))
        for case in p.CASES.values():
            self.assertEqual(len({p.explain(case,case[k]) for k in ('correct','a','b')}),3)
            self.assertTrue(all(case.values()))

    def test_progress(self):
        results={}
        case=p.CASES["Python"]
        p.record(results,case,case["a"])
        p.record(results,case,case["correct"])
        self.assertEqual(results["Python"],dict(first=False,passed=True,tries=2))

    def test_reminders(self):
        s={"reviews":{}}
        for day in (4,2,3):
            p.schedule(s,[("DBMS","Q")],app,date(2026,5,day))
        self.assertEqual(len(s["reviews"]),1)
        self.assertEqual(next(iter(s["reviews"].values()))["due"],"2026-05-03")

    def test_retry_subset(self):
        data=app.load_dataset()
        items=app.make_quiz(data,"All Subjects",10)
        answers=[q["correct"] for q in items]
        answers[1]=""
        keys=p.missed(items,answers)
        retry=app.make_quiz(data,"All Subjects",len(keys),preferred_keys=set(keys))
        self.assertEqual([x["question"] for x in retry],[items[1]["question"]])
