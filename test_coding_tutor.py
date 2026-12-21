import unittest
import coding_tutor as tutor


class TutorTests(unittest.TestCase):
    def test_math(self):
        for text, result in [
            ("add 4 and 5", "9"), ("subtract 5 from 12", "7"),
            ("divide 24 by 4", "6"), ("multiply 6 and 8", "48"),
            ("500 ka 20%", "100"), ("425 out of 500 percentage", "85%"),
            ("average of 10, 20 and 30", "20"), ("average -10 0 10", "0"),
            ("1+2*3", "7"), ("division 7 0", "Undefined"),
            ("fibonacci series 7", "0, 1, 1, 2, 3, 5, 8")]:
            with self.subTest(text=text):
                self.assertEqual(tutor.calculate(text, {}).splitlines()[0], result)

    def test_incomplete(self):
        state = {}
        self.assertIn("34", tutor.calculate("8+5+8+9+4+", state))
        self.assertIsNone(tutor.calculate("6", {}))
        self.assertTrue(tutor.calculate("6", state).startswith("40"))
        self.assertNotIn("chat_pending", state)

    def test_topics(self):
        state = {}
        for item in tutor.LESSONS:
            title = item[0].split("|")[0]
            self.assertIn(item[1], tutor.explain(title, state))
            self.assertIn(item[2], tutor.explain("long answe", state))
            expanded = tutor.explain("give me a long answer", state)
            self.assertIn(item[2], expanded)
            self.assertFalse(expanded.startswith(item[1]))
            if title in tutor.FLOWS:
                self.assertIn("Time complexity", expanded)
                self.assertIn("Auxiliary space", tutor.explain("time complexity", state))
            self.assertEqual(item[1], tutor.explain("short answer", state))
            self.assertIn(item[4], tutor.explain("code with output", state))
        self.assertIsNone(tutor.explain("long answer", {}))
        self.assertIn("Fibonacci", tutor.explain("febbonaci series", state))
