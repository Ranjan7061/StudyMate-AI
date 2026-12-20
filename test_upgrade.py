import unittest
import random
import app
import learning as l
from datetime import date

class Upgrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank=app.load_dataset()

    def test_content(self):
        for name,row in l.LESSONS.items():
            self.assertEqual(len(set(row[k] for k in ("right","wrong1","wrong2"))),3)
            for lang in ["English","Hindi","Hinglish"]:
                self.assertTrue(l.lesson_text(row,lang,"Detailed",self.bank))
            self.assertEqual(l.lookup(name+" kya hai")[0],row)
            self.assertEqual(l.lookup("example do",name)[0],row)

    def test_negation(self):
        a="A primary key can contain duplicate values"
        b=a.replace("can","cannot")
        self.assertTrue(l.warning(a,b))
        self.assertEqual(app.compare_answer(a,b)[0],0)
        self.assertEqual(app.compare_answer(b,b)[0],100)

    def test_mix(self):
        for quiz in [app.make_quiz(self.bank,"All Subjects",10,random.Random(11)),app.make_adaptive_quiz(self.bank,"Python",10,[],random.Random(22))]:
            self.assertEqual(sum(bool(q["explanation"]) for q in quiz),5)
        self.assertEqual(len(app.make_quiz(self.bank,"Cybersecurity",10)),10)

    def test_targets(self):
        for held in range(1,35):
            for p in range(held+1):
                for goal in [1,55,75,80,99,100]:
                    n=l.needed(p,held,goal)
                    if n is None:
                        self.assertTrue(goal==100 and p<held)
                    else:
                        self.assertGreaterEqual(100*(p+n),goal*(held+n))
                        if n:self.assertLess(100*(p+n-1),goal*(held+n-1))

    def test_streak(self):
        self.assertEqual(l.streak([{"time":"2026-12-18"},{"time":"2026-12-19"}],date(2026,12,20)),2)

    def test_search_and_small_units(self):
        values=[2,4,7,9,11,15,23,28,31]
        for target in range(1,33):
            steps=list(l.trace(values,target))
            self.assertEqual(values[steps[-1][1]]==target,target in values)
            self.assertLessEqual(len(steps),4)
        unit=self.bank.iloc[:1]
        quiz=app.make_adaptive_quiz(unit,"AI",1,[],option_bank=self.bank)
        self.assertEqual(quiz[0]["question"],unit.iloc[0].question)
        self.assertEqual(len(set(quiz[0]["options"])),4)
