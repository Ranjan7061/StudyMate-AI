"""Offline Python examples and follow-up routing for StudyMate."""
import re
import math
from fractions import Fraction
import smart_calculator as calc

# Alias list, definition, walkthrough, Python snippet, expected standard output.
LESSONS = [
    ("python|python programming|python language|python programming language",
     "Python is a high-level, general-purpose programming language designed for readable code.",
     "Guido van Rossum first released Python in 1991. Python uses indentation to group statements. Values have types, but you can assign a value without declaring a type first. Python supports functions, classes and modules.\n\n"
     "**Uses**\n\nStudents use Python to automate tasks, build websites, analyse data and train machine learning models. StudyMate itself uses Python and Streamlit.\n\n"
     "**How this program works**\n\nThe list holds three marks. The loop visits each mark, adding it to a running total. Dividing 240 by the number of marks gives 80.0.",
     "marks = [70, 80, 90]\ntotal = 0\nfor mark in marks:\n    total += mark\nprint(total / len(marks))", "80.0"),
    ("addition|add|sum", "Addition combines numbers to find their total.",
     "Use + for two numbers or sum() for a collection. Starting at 8, add 5 to get 13, then 8 to get 21, then 9 to get 30, and finally 4 to get 34.",
     "print(8 + 5 + 8 + 9 + 4)", "34"),
    ("subtraction|subtract|minus", "Subtraction finds the difference between numbers.",
     "Order matters. If you have 25 rupees and spend 9, you have 16 left. Reversing the operands gives −16.",
     "print(25 - 9)", "16"),
    ("multiplication|multiply|product", "Multiplication finds the product of numbers.",
     "Four groups of six give 6 + 6 + 6 + 6 = 24. Python uses the star operator for multiplication.",
     "print(4 * 6)", "24"),
    ("division|divide", "Division splits a quantity into equal parts.",
     "In Python, / gives the quotient, // rounds the quotient down and % gives the remainder. Dividing 17 by 5 gives 3 whole groups with 2 left over. You cannot divide by zero.",
     "print(17 / 5, 17 // 5, 17 % 5)", "3.4 3 2"),
    ("percentage|percent|percentage calculation", "A percentage expresses a fraction out of 100.",
     "Percentage = (obtained marks ÷ total marks) × 100. For 425 marks out of 500, divide 425 by 500 to get 0.85 and multiply by 100. To find 20% of 500 instead, multiply 500 by 20/100.",
     "marks, total = 425, 500\nprint(marks / total * 100, '%')", "85.0 %"),
    ("average|mean|arithmetic mean", "The arithmetic mean is the sum of all values divided by their count.",
     "For 10, 20 and 30, the total is 60. Divide by 3 to get 20. Count zeros too. An empty list has no arithmetic mean.",
     "values = [10, 20, 30]\nprint(sum(values) / len(values))", "20.0"),
    ("fibonacci|fibonacci series|fibonacci sequence", "The Fibonacci series starts with 0 and 1. Each next term is the sum of the previous two.",
     "Print the first value, then move the second value into the first position and their sum into the second. The pairs go from (0, 1) to (1, 1), (1, 2) and (2, 3). Python evaluates both right-hand values before assigning them.",
     "a, b = 0, 1\nfor i in range(10):\n    print(a, end=' ')\n    a, b = b, a + b", "0 1 1 2 3 5 8 13 21 34"),
    ("loop|loops|looping|types of loops|for loop|for", "A loop repeats a block of code. Python has for and while loops.",
     "A for loop visits each item of a sequence. A while loop repeats while a condition is true. Here range(1, 4) produces 1, 2 and 3 because the stop value is excluded.",
     "for i in range(1, 4):\n    print(i)", "1\n2\n3"),
    ("while|while loop", "A while loop repeats a block while its condition is true.",
     "The condition is checked before each iteration. Decrease n after printing it so the loop stops at zero.",
     "n = 3\nwhile n > 0:\n    print(n)\n    n -= 1", "3\n2\n1"),
    ("if|if statement|if else|if else condition|if else statement|condition|conditional statements|if elif else|elif", "An if statement runs a block when its condition is true. Else handles the remaining cases.",
     "Python checks conditions from top to bottom. Only the first matching branch runs. Use elif for another condition. Here 65 is below 75 but at least 40, so the second branch runs.",
     "marks = 65\nif marks >= 75:\n    print('Distinction')\nelif marks >= 40:\n    print('Pass')\nelse:\n    print('Fail')", "Pass"),
    ("even odd|odd even|even or odd|odd or even", "An even integer is divisible by 2 without a remainder.",
     "Check the remainder using %. A remainder of 0 means even. Otherwise the number is odd.",
     "n = 17\nif n % 2 == 0:\n    print('Even')\nelse:\n    print('Odd')", "Odd"),
    ("factorial|factorial of a number", "The factorial of a positive integer n is the product of the integers from 1 through n.",
     "Start with 1 and multiply by each integer up to n. For 5 the product is 1 × 2 × 3 × 4 × 5 = 120. Zero factorial is 1.",
     "n = 5\nresult = 1\nfor i in range(1, n + 1):\n    result *= i\nprint(result)", "120"),
    ("prime|prime number|prime numbers", "A prime number is an integer greater than 1 with exactly two positive factors.",
     "Test possible divisors from 2 up to the square root of n. A factor above that bound must have a partner below it.",
     "from math import isqrt\nn = 17\nprime = n > 1 and all(n % i for i in range(2, isqrt(n) + 1))\nprint(prime)", "True"),
    ("function|functions", "A function is a reusable block of code that can accept inputs and return a result.",
     "def creates the function. The call passes 6 to n. The return statement sends the result back to the caller.",
     "def square(n):\n    return n * n\nprint(square(6))", "36"),
    ("multiplication table|table", "A multiplication table shows successive multiples of a number.",
     "Multiply the same number by each integer from 1 through 10.",
     "for i in range(1, 11):\n    print(5 * i, end=' ')", "5 10 15 20 25 30 35 40 45 50"),
    ("palindrome|palindrome number", "A palindrome reads the same forwards and backwards.",
     "The slice with step −1 reverses a string. Compare the result to the original.",
     "word = 'level'\nprint(word == word[::-1])", "True"),
    ("break and continue|break continue|continue|break", "break exits a loop. continue skips to the next iteration.",
     "Here 2 is skipped and the loop stops at 4, before printing it.",
     "for i in range(1, 6):\n    if i == 2:\n        continue\n    if i == 4:\n        break\n    print(i)", "1\n3"),
    ("variable|variables", "A Python variable is a name that refers to a value.",
     "Use = to bind a name to a value. Assigning a new value changes what that name refers to. Here the second assignment adds 5 to the old score.",
     "score = 70\nscore = score + 5\nprint(score)", "75"),
    ("list|lists", "A list is an ordered, changeable collection of values.",
     "The first element has index 0. append adds one item to the end. We can replace an item by assigning to its index.",
     "marks = [50, 70]\nmarks[0] = 60\nmarks.append(80)\nprint(marks)", "[60, 70, 80]"),
    ("tuple|tuples", "A tuple is an ordered collection whose items cannot be reassigned.",
     "A tuple can hold coordinates. Unpacking gives a separate name to each item. A one-item tuple needs a trailing comma.",
     "point = (3, 4)\nx, y = point\nprint(x + y)", "7"),
    ("set|sets", "A set stores distinct hashable values.",
     "Repeated entries count once. Use a set for membership checks or to remove duplicates. Set iteration order is not guaranteed.",
     "subjects = {'DBMS', 'Python', 'DBMS'}\nprint(len(subjects))", "2"),
    ("dictionary|dictionaries|dict", "A dictionary associates unique keys with values.",
     "Use a key to find the corresponding value. Updating the same key replaces its value. The get method can supply a default when a key is missing.",
     "marks = {'Maths': 85, 'Python': 90}\nprint(marks.get('Python', 0))", "90"),
    ("string|strings", "A string is an immutable sequence of Unicode characters.",
     "Strings store text. Indexing extracts a character, slicing extracts part of a string, and methods like upper return a new string.",
     "word = 'Python'\nprint(word[:3].upper())", "PYT"),
    ("exception handling|try except", "Exception handling lets a program respond to specific errors.",
     "Put the operation inside try. A matching except block handles the error so the program can continue. Catch the specific error you expect.",
     "try:\n    print(5 / 0)\nexcept ZeroDivisionError:\n    print('Cannot divide by zero')", "Cannot divide by zero"),
    ("class|object|class and object|classes and objects", "A class defines a type. An object is an instance of that type.",
     "The initializer stores a separate name on each student. The self parameter refers to the instance being initialized.",
     "class Student:\n    def __init__(self, name):\n        self.name = name\n\ns = Student('Asha')\nprint(s.name)", "Asha"),
    ("swap|swap two numbers|swapping", "Swapping exchanges the values of two variables.",
     "Python evaluates the two values on the right first, then assigns them in reverse order. This works without an extra named variable.",
     "a, b = 3, 8\na, b = b, a\nprint(a, b)", "8 3"),
    ("largest of three numbers|largest number|maximum", "The maximum is the largest value in a collection.",
     "Start with the first number. Replace it whenever you find a larger value. Python also provides the built-in max function.",
     "values = [7, 21, 14]\nlargest = values[0]\nfor n in values[1:]:\n    if n > largest:\n        largest = n\nprint(largest)", "21"),
    ("nested loop|nested loops", "A nested loop runs one loop inside another.",
     "The outer loop selects a row. For each row the inner loop prints one star per column. The final print moves to the next line.",
     "for row in range(1, 4):\n    for col in range(row):\n        print('*', end='')\n    print()", "*\n**\n***"),
]
TOPICS = {alias: item for item in LESSONS for alias in item[0].split("|")}
LONG = r"(?:long|detailed|full|big)(?: (?:ans(?:w(?:e(?:r)?)?)?|explanation))?|explain in detail|explain more|expand on that|expand|in detail|detail (?:me|mein)(?: samjhao)?|aur batao+|विस्तार से"
SHORT = r"short(?: ans(?:wer)?)?|short me|briefly|संक्षेप में"
CODE = r"(?:python )?(?:code|program|example)(?: do| with output| dikhao)?|give (?:me )?an example|with example|उदाहरण दो"


# Costs use fixed-width arithmetic and exclude the input and printed output.
FLOWS = {
    "python": ("Read n marks", "Add each mark once to total", "Divide by n when n is positive", "O(n)", "O(1)"),
    "fibonacci": ("Set a = 0 and b = 1", "Print a, then replace (a, b) with (b, a + b)", "Repeat for n terms. The first four outputs are 0, 1, 1, 2", "O(n)", "O(1)"),
    "loop": ("Create a range of n values", "Visit and print each value once", "Stop before the upper bound", "O(n)", "O(1)"),
    "while": ("Start with n = 3", "Print and decrement while n is positive", "Stop at zero after 3, 2, 1", "O(n)", "O(1)"),
    "if": ("Compare 65 with 75", "Since the first test fails, compare 65 with 40", "Print Pass and skip the remaining branch", "O(1)", "O(1)"),
    "factorial": ("Start the product at 1", "Multiply by each integer from 1 to n", "For n = 5 the products are 1, 2, 6, 24, 120", "O(n)", "O(1)"),
    "prime": ("Reject n below 2", "Try factors up to the integer square root of n", "Stop on a divisor. For 17 none of 2, 3 or 4 divides evenly", "O(√n)", "O(1)"),
    "nested loop": ("Visit rows 1 through n", "Print as many stars as the row number", "The total is n(n + 1)/2 stars", "O(n²)", "O(1)"),
    "average": ("Count n values", "Sum the values in one pass", "Divide the sum by n if n is positive", "O(n)", "O(1)"),
    "palindrome": ("Read a string of length n", "Build its reversed copy", "Compare the copy with the original", "O(n)", "O(n)"),
    "largest of three numbers": ("Start with the first of n values", "Compare each remaining value with the current largest", "Keep the larger value each time", "O(n)", "O(1)"),
    "multiplication table": ("Choose a base number", "Multiply by each index from 1 to n", "Print each product in order", "O(n)", "O(1)"),
    "break and continue": ("Visit each value in order", "Skip 2 and stop at 4", "Only 1 and 3 are printed", "O(n) worst case for n iterations", "O(1)"),
    "even odd": ("Read the integer", "Compute its remainder modulo 2", "Choose Even for zero and Odd otherwise", "O(1)", "O(1)"),
    "function": ("Pass 6 to square", "Multiply the argument by itself", "Return and print 36", "O(1)", "O(1)"),
    "swap": ("Read a and b", "Evaluate the pair b, a", "Assign both values together", "O(1)", "O(1)"),
}


def walkthrough(topic):
    if topic not in FLOWS:
        return ""
    first, second, third, time, space = FLOWS[topic]
    return (f"**Step by step**\n\n1. {first}.\n2. {second}.\n3. {third}."
            f"\n\n**Time complexity** {time} · **Auxiliary space** {space}"
            "\n\n_Assumes constant-cost arithmetic and excludes input and printed output._")


def explain(text, state, detailed=False, language="English", translations=None):
    q = re.sub(r"[-_\s]+", " ", text.casefold().strip(" ?!.।")).strip()
    q = re.sub(r"\bf[ie]b+[oa]n+a?c+h?i\b", "fibonacci", q)
    q = re.sub(r" (?:please|chahiye|batao+|do)$", "", q)
    q = re.sub(r"^(?:please )?(?:(?:give|show|tell) me |mujhe )?(?:a |an )?", "", q)
    mode = None
    follow_up = False
    for kind, pattern in (("steps", r"(?:time |space |time and space )?complexity|step by step|explain the logic|dry run"), ("long", LONG), ("short", SHORT), ("code", CODE)):
        if re.fullmatch(pattern, q):
            mode = kind
            follow_up = True
            q = state.get("chat_topic") or ""
            break
        match = re.fullmatch(rf"(.+?) (?:{pattern})", q)
        if match:
            mode, q = kind, match[1]
            break
    q = re.sub(r"^(?:what is|what are|explain|define|write|give me|show me) (?:an? |the )?", "", q)
    q = re.sub(r"^(?:python )?(?:program|code) (?:for |of |to (?:print |find )?)?", "", q)
    q = re.sub(r" (?:in python|kya hai|kya h|samjhao|क्या है|ka program)$", "", q)
    q = re.sub(r" (?:ka|with|using (?:a )?(?:for |while )?loop)$", "", q)
    q = re.sub(r" (?:of two numbers|of 2 numbers|two numbers|of numbers)$", "", q)
    item = TOPICS.get(q)
    if not item:
        return None
    aliases, summary, detail, code, output = item
    state["chat_topic"] = aliases.split("|")[0]
    if language != "English" and translations is not None:
        data = translations()
        term = state["chat_topic"]
        keys = {f"what is {prefix}{term}?" for prefix in ("", "a ", "an ")}
        matches = data[(data.subject == "Python") & data.question.str.lower().isin(keys)]
        if not matches.empty:
            summary = matches.iloc[0]["answer_hi" if language == "Hindi" else "answer_hinglish"]
    if mode == "short":
        return summary
    if mode is None and not detailed:
        return summary
    flow = walkthrough(state["chat_topic"])
    if mode == "steps" and flow:
        return flow
    parts = [] if follow_up else [summary]
    if follow_up and mode == "long":
        # Extend an already detailed example with a new exercise.
        previous = next((m["content"] for m in reversed(state.get("messages", []))
                         if m.get("role") == "assistant" and m.get("source") == "StudyMate · Python examples"), "")
        if detail in previous:
            extra = {
                "fibonacci": "Trace a fifth iteration. After printing 0, 1, 1, 2, the pair is (3, 5). Print 3 and advance to (5, 8). With zero requested terms the loop prints nothing. Storing the full sequence instead of printing each term needs O(n) slots.",
                "loop": "Try range(2, 9, 2). Start at 2 and add 2 after each pass. You get 2, 4, 6, 8. The next value is 10, so the loop stops. A positive step with a start above the stop produces no iterations.",
                "while": "Set n to 0 before entering the loop. The first condition is false, so nothing prints. Now try n = 2. It prints 2 and 1. Removing the decrement would leave the condition true indefinitely.",
                "if": "Check the boundaries. A score of 39 fails, 40 passes, 74 passes and 75 earns a distinction. Testing the lower threshold first would incorrectly send 75 to the Pass branch.",
                "nested loop": "For four rows the inner loop runs 1 + 2 + 3 + 4 = 10 times. Eight rows require 36 iterations. Doubling the row count nearly quadruples the work for large inputs.",
                "python": "Consider an empty marks list. Its length is zero, so the division would fail. Check that marks contains values before computing the mean. For a single mark, the mean equals that mark.",
            }.get(state["chat_topic"])
            if extra:
                return "**Try a variation**\n\n" + extra + "\n\n" + flow
    if mode == "long" or (detailed and mode != "code" and q != "python"):
        parts.append(detail)
    if flow and mode != "code":
        parts.append(flow)
    parts.append("**Python example**\n\n```python\n" + code + "\n```\n\n**Output**\n\n```text\n" + output + "\n```")
    return "\n\n".join(parts)


def calculate(text, state):
    """Handle chat-specific numeric requests without executing any user code."""
    pending = state.pop("chat_pending", "")
    q = text.strip().lower().rstrip(" ?।")
    if len(q) > 240:
        return None
    number = r"[+-]?\d{1,12}(?:\.\d{1,8})?"
    if pending and re.fullmatch(number, q):
        q = pending + q
    q = re.sub(r"^(?:please |calculate |find |what is |what's )", "", q)
    q = re.sub(r"\s*(?:kitna hai|kitna hoga|batao+|nikalo|karo|=)$", "", q).strip()
    factorial = re.fullmatch(r"(?:factorial (?:of )?(\d{1,3})|(\d{1,3})!|(\d{1,3}) ka factorial)", q)
    if factorial:
        n = int(next(x for x in factorial.groups() if x))
        state["chat_topic"] = "factorial"
        return f"{n}! = {math.factorial(n)}" if n <= 100 else "Choose an integer from 0 to 100."
    table = re.fullmatch(r"(?:(?:multiplication )?table (?:of )?(\d{1,6})|(\d{1,6}) ka table)", q)
    if table:
        n = int(table[1] or table[2])
        state["chat_topic"] = "multiplication table"
        return "  \n".join(f"{n} × {i} = {n*i}" for i in range(1, 11))
    series = re.fullmatch(r"(?:first )?(?:(\d{1,3}) )?f[ie]b+[oa]n+a?c+h?i(?: series| sequence)?(?: (?:of |for )?(\d{1,3}))?(?: terms| numbers)?", q)
    if series and any(series.groups()):
        n = int(series[1] or series[2])
        if not 1 <= n <= 100:
            return "Choose between 1 and 100 Fibonacci terms."
        a, b = 0, 1
        values = []
        for _ in range(n):
            values.append(str(a))
            a, b = b, a + b
        state["chat_topic"] = "fibonacci"
        return ", ".join(values)
    ratio = re.fullmatch(rf"(?:percentage of )?({number}) (?:out of|is what percent of) ({number})(?: percentage| in percent| in percentage)?", q)
    if ratio:
        state["chat_topic"] = "percentage"
        a, b = map(Fraction, ratio.groups())
        if not b:
            return "The total cannot be zero."
        return f"{calc._format(a / b * 100)}%\n\n({ratio[1]} ÷ {ratio[2]}) × 100"
    pct = re.fullmatch(rf"({number}) ka ({number})\s*(?:%|percent|percentage)", q)
    if pct:
        q = f"{pct[2]}% of {pct[1]}"
    q = re.sub(r"(?<=\d)\s*[x×](?=\s*\d)", "*", q)
    for word, sign in [("plus", "+"), ("minus", "-"), ("times", "*"),
                       ("multiplied by", "*"), ("divided by", "/")]:
        q = q.replace(" " + word + " ", sign)
    words = re.fullmatch(r"(sum|addition|add|subtract|subtraction|multiply|product|multiplication|divide|division|average|mean|avg)(?: of)?\s+(.+)", q)
    topic = None
    if words:
        op, args = words.groups()
        sep = r"(?:\s*,\s*|\s+(?:(?:and|by|from|aur|to)\s+)?)"
        if not re.fullmatch(rf"{number}(?:{sep}{number}){{1,19}}", args):
            return None
        nums = re.findall(number, args)
        if " from " in args and op == "subtract":
            nums.reverse()
        if op in ("average", "mean", "avg"):
            state["chat_topic"] = "average"
            total = sum(map(Fraction, nums))
            return f"{calc._format(total / len(nums))}\n\nTotal = {calc._format(total)} · Count = {len(nums)}"
        topic, symbol = next((name, sign) for name, sign, keys in [
            ("addition", "+", ("sum", "addition", "add")),
            ("subtraction", "-", ("subtract", "subtraction")),
            ("multiplication", "*", ("multiply", "product", "multiplication")),
            ("division", "/", ("division", "divide"))] if op in keys)
        q = symbol.join(nums)
    if re.fullmatch(r"(?:\d+(?:\.\d+)?\s*\+\s*){1,20}", q):
        nums = q[:-1].split("+")
        if all(re.fullmatch(number, n.strip()) for n in nums):
            state["chat_pending"] = q
            state["chat_topic"] = "addition"
            return f"Total so far = **{calc._format(sum(map(Fraction, nums)))}**. What number should I add next?"
    if not re.search(r"\d", q):
        return None
    result = calc.solve_question(q)
    if result is None:
        return None
    if not topic:
        topic = next((name for sign, name in [("% of", "percentage"), ("percent", "percentage"),
                     ("+", "addition"), ("*", "multiplication"), ("/", "division"), ("-", "subtraction")]
                      if sign in q), None)
    state["chat_topic"] = topic
    return result["answer"]
