"""Small talk and opt-in general answers. No shared conversation state."""
import json
import re
import urllib.request
from local_tutor import RESTRICTED, _NoRedirect

GREET = re.compile(r"(?:h+i+|he+y+|h[eai]+l+o+|hlo+|namaste|namaskar|नमस्ते|नमस्कार|good (?:morning|afternoon|evening))(?=$|[\s,!?.।])[,!?.।\s]*", re.I)


def clean_question(text):
    rest = GREET.sub("", text.strip(), count=1)
    return rest or text.strip()


def small_talk(text, state, language):
    """Return None to route substantive questions to the tutor."""
    raw = text.strip()
    q = re.sub(r"\s+", " ", clean_question(raw)).strip(" !?.।,")
    key = q.casefold().replace("’", "'")
    hindi = language == "Hindi" or bool(re.search("[ऀ-ॿ]", q))
    hinglish = language == "Hinglish" or re.search(r"\b(kaise|kya|kaisa|kaisi|mera|mere|tum|aap|naam|namaste|bhai|hai|batao+|kon|kaun|shukriya|dhanyavad|yaar)\b", key)

    def say(en, roman, hi):
        return hi if hindi else roman if hinglish else en

    name = state.get("chat_name")
    who = f", {name}" if name else ""
    if GREET.fullmatch(raw) or key in ("there", "bro", "bhai", "yaar", "buddy", "sir", "studymate", "chatbot"):
        return say(f"Hi{who}! 👋 What’s on your mind today?", f"Hi{who}! 👋 Kaise ho? Aaj kya baat karein?", f"नमस्ते{who}! आज किस बारे में बात करें?")
    if re.fullmatch(r"(?:what(?:'s| is) my name|do you (?:know|remember) my name|who am i|mera na+m(?: kya (?:hai|h)| batao+)?|main? (?:kaun|kon) hun?|मेरा नाम क्या है|मेरा नाम बताओ)", key):
        if name:
            return say(f"Your name is {name}.", f"Aapka naam {name} hai.", f"आपका नाम {name} है।")
        return say("What should I call you?", "Aapko kis naam se bulaun?", "मैं आपको किस नाम से बुलाऊँ?")
    if key in ("forget my name", "mera naam bhul jao", "मेरा नाम भूल जाओ"):
        state.pop("chat_name", None)
        return say("I’ll stop using that name.", "Theek hai, ab naam use nahi karunga.", "ठीक है, अब नाम इस्तेमाल नहीं करूँगा।")
    intro = re.fullmatch(r"(?:my name is|call me|mera na+m|मेरा नाम)\s+(.+?)(?:\s+(?:hai|h|है))?", q, re.I)
    if not intro:
        intro = re.fullmatch(r"(?:main?|मैं)\s+(.+?)\s+(?:hun?|हूँ|हूं)", q, re.I)
    if intro:
        value = intro[1].strip()
        if (len(value) <= 45 and re.fullmatch(r"[A-Za-zऀ-ॿ]+(?:[ '-][A-Za-zऀ-ॿ]+){0,2}", value)
                and not set(value.casefold().split()) & {"kya","what","student","sad","happy","a","the","kaun","kon","क्या","छात्र","परेशान","and"}):
            name = state["chat_name"] = value.title()
            return say(f"Nice to meet you, {name}! What would you like to talk about?",
                       f"{name}, aapse milkar achha laga! Aaj kya seekhna hai?",
                       f"{name}, आपसे मिलकर अच्छा लगा! आज क्या सीखना चाहेंगे?")
    if re.fullmatch(r"(?:what(?:'s| is) your name|who are you|are you (?:human|a bot|an ai)|(?:tumhara|aapka|apka|tera) na+m(?: kya (?:hai|h))?|(?:aap|tum) (?:kaun|kon) ho|आपका नाम क्या है|आप कौन हैं)", key):
        return say("I’m StudyMate AI, your AI study assistant. I can explain topics, work through maths or help you revise.",
                   "Main StudyMate AI hoon. Concepts, maths aur revision mein help kar sakta hoon.",
                   "मैं StudyMate AI हूँ। मैं पढ़ाई, गणित और रिविज़न में मदद कर सकता हूँ।")
    if key in ("who made you","who developed you","who created you","tumhe kisne banaya","aapko kisne banaya","आपको किसने बनाया"):
        return "StudyMate AI was developed by Ranjan Pandey, a BCA student at Silver Oak University."
    if re.fullmatch(r"(?:how (?:are you|r u)(?: doing)?|(?:tum |aap )?kais[aei] (?:ho|hai|hain|h)(?: aap| tum| bhai)?|kya haal hai|आप कैसे हैं|कैसे हो)", key):
        return say(f"I’m ready to help{who}! How’s your day going?", f"Main badhiya hoon{who}! Aap kaise ho?", f"मैं ठीक हूँ{who}! आप कैसे हैं?")
    if key in ("i am fine", "i'm fine", "i am good", "i'm good", "fine", "main theek hu", "mai thik hu", "badhiya", "मैं ठीक हूँ"):
        return say("Glad to hear it! What are you working on today?", "Achha laga sunkar! Aaj kya padh rahe ho?", "अच्छा लगा सुनकर! आज क्या पढ़ रहे हैं?")
    if key in ("i am confused", "i don't understand", "samajh nahi aaya", "samajh nhi aaya", "समझ नहीं आया"):
        topic = state.get("chat_topic")
        if topic:
            return say(f"Let’s take {topic} step by step. Which part was unclear, the definition or the example?",
                       f"{topic} ko step by step samajhte hain. Definition mein doubt hai ya example mein?",
                       f"{topic} को धीरे-धीरे समझते हैं। परिभाषा में दिक्कत है या उदाहरण में?")
        return say("Which topic should we go through together?", "Kaunsa topic samjhaun?", "कौन सा विषय समझाऊँ?")
    if key in ("thanks","thank you","thank you so much","thx","thanks bhai","shukriya","dhanyavad","धन्यवाद"):
        return say(f"You’re welcome{who}!", f"Koi baat nahi{who}!", f"खुशी हुई{who}!")
    if key in ("bye","goodbye","good night","bye bye","alvida","अलविदा"):
        return say(f"See you soon{who}!", f"Phir milte hain{who}!", f"फिर मिलेंगे{who}!")
    if key in ("help","what can you do","tum kya kar sakte ho","आप क्या कर सकते हैं"):
        return say("Try ‘What is a primary key?’, then ‘example do’. I can also calculate expressions like (12 + 8) / 4.",
                   "‘Primary key kya hai’ pucho, phir ‘example do’. Maths ke liye (12 + 8) / 4 bhi try karo.",
                   "‘Primary key क्या है’ पूछें, फिर ‘उदाहरण दो’। गणित के लिए (12 + 8) / 4 भी लिख सकते हैं।")
    return None


def general_answer(question, history, api_key, language, style):
    """Only invoked with explicit opt-in. Never expose provider errors in the UI."""
    if not question.strip() or len(question) > 1600 or RESTRICTED.search(question):
        return None
    messages = [{"role": m["role"], "content": m["content"][:900]} for m in history[-6:]]
    messages.append({"role": "user", "content": question})
    payload = dict(model="gpt-5-mini", store=False, max_output_tokens=1200,
                   reasoning={"effort":"minimal"}, input=messages,
                   instructions=("You are StudyMate AI, a friendly AI assistant for students. "
                                 "Answer everyday and academic questions naturally. Use examples when helpful. "
                                 "Ask for clarification if needed. Do not invent facts, sources or live information. "
                                 "Keep responses suitable for minors. Avoid risky instructions and professional advice. "
                                 f"Language preference: {language}. Match Hindi or Hinglish when used. Style: {style}."))
    req = urllib.request.Request("https://api.openai.com/v1/responses", data=json.dumps(payload).encode(),
                                 headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(_NoRedirect()).open(req, timeout=30) as response:
            result = json.loads(response.read(1024 * 1024))
        if result.get("status") != "completed":
            return None
        return "\n".join(part["text"] for item in result["output"] if item.get("type") == "message"
                         for part in item["content"] if part.get("type") == "output_text").strip() or None
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return None
