"""Safe bounded educational calculations; never evaluate arbitrary Python code."""
import re
from fractions import Fraction

def _number(s):
    value=Fraction(s)
    if abs(value)>10**12:raise ValueError("Use numbers up to one trillion.")
    return value

def _format(v):
    if isinstance(v,Fraction):
        return str(v.numerator) if v.denominator==1 else f"{v.numerator}/{v.denominator} (approximately {float(v):.8g})"
    return str(v)

def _row(q,answer,explanation):
    return {"subject":"Built-in study calculator","question":q,"answer":f"{answer}\n\n{explanation}","answer_hi":f"उत्तर: {answer}\n{explanation}","answer_hinglish":f"Answer: {answer}\n{explanation}","source_type":"calculation"}


def _expression(text):
    """Parse only a bounded tree of numbers and arithmetic operations."""
    import ast
    import operator
    text = re.sub(r"^(?:calculate|solve|evaluate|what is|find|kitna hai)\s+", "", text)
    text = re.sub(r"\s*(?:ka answer|kitna hai|kya hoga|calculate karo|=)$", "", text).strip()
    if not re.fullmatch(r"[0-9.+*/%() -]+", text) or "**" in text or "//" in text:
        return None
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.Mod: operator.mod}

    def visit(node):
        if isinstance(node, ast.Constant):
            token = ast.get_source_segment(text, node)
            if re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,8})?", token):
                return _number(token)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError

    try:
        tree = ast.parse(text, mode="eval")
        if isinstance(tree.body, ast.BinOp) and sum(1 for _ in ast.walk(tree)) <= 100:
            value = visit(tree.body)
            return _format(value), f"{text} = {_format(value)}"
    except ZeroDivisionError:
        return "Undefined", "You cannot divide by zero."
    except (SyntaxError, ValueError, OverflowError):
        pass
    return None

def solve_question(query):
    if len(query)>240:return None
    text=query.casefold().strip().rstrip("?.।")
    text=text.replace("×","*").replace("÷","/").replace("−","-")
    num=r"[-+]?\d{1,12}(?:\.\d{1,8})?"
    expr=re.fullmatch(rf"(?:in python,?\s*)?(?:(?:calculate|evaluate|solve|what is|find|kitna hai)\s+)?({num})\s*(//|\*\*|[+*/%\-])\s*({num})(?:\s*(?:ka answer|kitna hai|kya hoga|calculate karo|=))?",text)
    if expr:
        left,op,right=expr.groups()
        try:
            x,y=_number(left),_number(right)
            if op=="+" :v=x+y
            elif op=="-":v=x-y
            elif op=="*":v=x*y
            elif op=="/":v=x/y
            elif op=="//":v=x//y
            elif op=="%":v=x%y
            elif op=="**":
                if y.denominator!=1 or abs(y)>12 or abs(x)>10**6:return _row(query,"Exponent is outside the calculator's supported range.","Try an integer exponent between -12 and 12 and a modest base.")
                v=x**int(y)
            return _row(query,_format(v),f"Apply the operation {op} to {left} and {right}.")
        except ZeroDivisionError:return _row(query,"Undefined","Division or remainder by zero is undefined.")
        except (ValueError,OverflowError):return None
    result = _expression(text)
    if result:
        return _row(query, *result)
    pct=re.fullmatch(rf"(?:what is\s+|calculate\s+|find\s+)?({num})\s*(?:%|percent|percentage)\s*(?:of|of the number)\s*({num})",text)
    if pct:
        try:
            a,b=map(_number,pct.groups());return _row(query,_format(a*b/100),"Multiply the number by the percentage and divide by 100.")
        except ValueError:return None
    convert=re.fullmatch(r"(?:convert\s+)?(0b[01]{1,40}|0x[0-9a-f]{1,10}|[01]{1,40})(?:\s*\(base\s*2\))?\s*(?:to|into)\s*decimal",text)
    if convert:
        value=convert.group(1)
        base=16 if value.startswith("0x") else 2
        return _row(query,str(int(value,base)),f"Interpret the digits using base {base}.")
    binary=re.fullmatch(r"(?:convert\s+)?(\d{1,12})\s*(?:to|into)\s*(binary|hexadecimal|hex)",text)
    if binary:
        a,base=binary.groups();value=int(a);result=format(value,"b" if base=="binary" else "X")
        return _row(query,result,f"Convert the decimal integer into base {2 if base=='binary' else 16}.")
    average=re.fullmatch(r"(?:calculate\s+|find\s+|what is the\s+)?(?:mean|average)\s+of\s+([\d.,\s\-+and]+)",text)
    if average:
        try:
            vals=[_number(v) for v in re.findall(num,average.group(1))]
            if 1<=len(vals)<=20:return _row(query,_format(sum(vals)/len(vals)),"Add the observations and divide by their count.")
        except ValueError:return None
    return None
