"""Run with python smoke_chat.py. All online requests are mocked."""
from unittest.mock import patch
import os
from streamlit.testing.v1 import AppTest

a = AppTest.from_file("cloud.py", default_timeout=120)
a.session_state.navigation = "AI Chatbot"


def run():
    a.run()
    assert not a.exception, [e.value for e in a.exception]


def ask(prompt, expected):
    a.chat_input[0].set_value(prompt)
    run()
    reply = a.session_state.messages[-1]["content"]
    assert expected in reply, (prompt, reply)
    print(prompt, reply[:44])


with patch.dict(os.environ, {"STUDYMATE_OPENAI_KEY": "mock"}), patch("conversation.general_answer", return_value="Test reply") as model:
    run()
    ask("hello", "Hi")
    ask("my name is ranjan", "Ranjan")
    ask("mera naam kya hai", "Ranjan")
    ask("58+69", "127")
    ask("1+2+3", "6")
    ask("what is python", "Python is")
    ask("long answe", "Guido van Rossum")
    ask("8+5+8+9+4+", "34")
    ask("6", "40")
    ask("febbonaci series", "0 1 1 2 3")
    ask("give me a long answer", "Step by step")
    ask("time complexity", "O(n)")
    ask("if else condition", "Pass")
    ask("give me a long answer", "boundaries")
    ask("500 ka 20%", "100")
    ask("average 10 20 30", "20")
    ask("Hello, Primary key kya hai", "primary key")
    ask("thanks", "Ranjan")
    ask("example do", "Asha")
    ask("give me a long answer", "Apply it")
    ask("DBMS ka full form", "Database Management System")
    assert not model.called
    a.checkbox(key="chat_academic").check()
    run()
    ask("Suggest a topic for a speech", "Test reply")
    assert model.call_args.args[1] == []
    ask("Make it shorter", "Test reply")
    assert len(model.call_args.args[1]) == 2
    next(b for b in a.button if b.label == "Clear chat history").click()
    run()
    assert not a.session_state.messages
    ask("what is my name?", "What should I call you")
    print("PASS")
