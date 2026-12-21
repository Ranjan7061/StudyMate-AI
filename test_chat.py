import unittest
import json
from unittest.mock import patch
import conversation
import smart_calculator


class ChatTests(unittest.TestCase):
    def test_names(self):
        for intro, recall, name in [("मेरा नाम रंजन है", "मेरा नाम क्या है", "रंजन"),
                                    ("mera naam ranjan hai", "mera naam kya h", "Ranjan"),
                                    ("hello, my name is ranjan", "what's my name?", "Ranjan")]:
            state = {}
            self.assertIn(name, conversation.small_talk(intro, state, "English"))
            self.assertIn(name, conversation.small_talk(recall, state, "English"))
            self.assertNotIn(name, conversation.small_talk(recall, {}, "English"))

    def test_math(self):
        for expr, expected in [("1+2+3", "6"), ("(2+3)×5", "25"), ("1+2*3", "7"),
                               ("5/(4-4)", "Undefined"), ("0.1+0.2-0.3", "0")]:
            self.assertEqual(smart_calculator.solve_question(expr)["answer"].splitlines()[0], expected)
        self.assertIsNone(smart_calculator.solve_question("2+3+word"))

    @patch("conversation.urllib.request.build_opener")
    def test_general(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = json.dumps({"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"hello"}]}]}).encode()
        history = [{"role":"user","content":str(i)} for i in range(10)]
        self.assertEqual(conversation.general_answer("hi", history, "mock", "English", "Short"), "hello")
        payload = json.loads(opener.return_value.open.call_args.args[0].data)
        self.assertFalse(payload["store"])
        self.assertEqual(len(payload["input"]), 11)
        self.assertEqual(payload["input"][0]["content"], "0")
        for term in ("BCA", "Pandas", "auxiliary space", "nursing", "jurisdiction", "continue"):
            self.assertIn(term, payload["instructions"])
        opener.return_value.open.side_effect = TimeoutError()
        self.assertIsNone(conversation.general_answer("hi", [], "mock", "English", "Short"))

    def test_context_limits(self):
        from academic import context
        history = [{"role": "user", "content": str(i)} for i in range(48)]
        self.assertEqual(context(history), history[-40:])
        self.assertEqual(context(history, limit=8), history[-8:])
        self.assertEqual(context([{"role":"system", "content":"skip"}]), [])
