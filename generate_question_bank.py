"""Reproducible original educational practice bank. 1,000 concepts + 49,000 exercises.
The 49 exercise families use different numerical inputs, NOT 49,000 distinct concepts.
No web scraping, real student records, or external model required.
"""
from pathlib import Path
import csv,math
from fractions import Fraction

ROOT=Path(__file__).resolve().parent
FIELDS=["subject","question","answer","kind","family","difficulty","explanation"]

def fmt(x):
    if isinstance(x,Fraction):
        return str(x.numerator) if x.denominator==1 else f"{x.numerator}/{x.denominator} ({float(x):.4f})"
    return str(x)

def generated_rows():
    for n in range(1,1001):
        a=n+10
        b=3+n%17
        c=2+n%9
        # Every family has 1,000 distinct input combinations.
        def r(subject,family,difficulty,q,ans,why):
            return dict(zip(FIELDS,[subject,q,fmt(ans),"Generated practice",family,difficulty,why]))
        yield r("Python","Integer addition","Easy",f"In Python, evaluate {a} + {b}.",a+b,f"Add {a} and {b}.")
        yield r("Python","Floor division","Easy",f"In Python, evaluate {a} // {b}.",a//b,"Floor division returns the integer quotient.")
        yield r("Python","Modulo","Easy",f"In Python, evaluate {a} % {b}.",a%b,"Modulo returns the remainder after division.")
        yield r("Python","Range length","Medium",f"How many integers are produced by Python range(0, {a}, {c})?",len(range(0,a,c)),"The stop value is excluded; count the increments from zero.")
        yield r("Python","List slicing","Medium",f"For a Python list of {a} elements, what is the length of items[::{c}]?",len(range(0,a,c)),"A slice with a positive step takes every step-th element starting at zero.")
        yield r("Python","String repetition","Easy",f"What is the length of the Python string 'abc' * {a}?",3*a,"Each repetition contributes three characters.")
        yield r("Java and OOP","Java integer division","Easy",f"In Java, with positive int operands, what is {a} / {b}?",a//b,"Java integer division discards the fractional part.")
        yield r("Java and OOP","Loop iterations","Medium",f"How many times does Java for(int i=0; i<{a}; i+={c}) execute its body?",len(range(0,a,c)),"Start at zero, add the step, and stop before the bound.")
        yield r("Data Structures","Stack size","Easy",f"An initially empty stack receives {a} pushes and then {c} pops. How many elements remain?",a-c,"A pop removes one existing stack element.")
        yield r("Data Structures","Queue size","Easy",f"A queue initially has {a} elements. After {b} enqueues and {c} dequeues, what is its size?",a+b-c,"Add enqueues and subtract dequeues.")
        yield r("Data Structures","Adjacency matrix","Medium",f"How many cells are in the adjacency matrix of a graph with {a} vertices?",a*a,"A standard adjacency matrix has one row and column per vertex.")
        yield r("Data Structures","Binary search bound","Hard",f"With standard binary search on a sorted array of {a} distinct elements, what is the maximum number of probes for a search?",a.bit_length(),"For n>0 the worst-case number of probes is floor(log2(n))+1.")
        yield r("DBMS","Cartesian product","Medium",f"Relation R contains {a} rows and relation S contains {b} rows. How many pairs does R CROSS JOIN S return?",a*b,"A Cartesian product pairs each R row with every S row.")
        yield r("DBMS","SQL COUNT","Easy",f"A SQL table contains {a} rows, with {c} NULL values in column score. What does COUNT(score) return?",a-c,"COUNT(column) counts non-NULL values.")
        yield r("DBMS","SQL aggregate sum","Medium",f"A SQL group has three numeric values {a}, {b}, and {c}. What does SUM(value) return?",a+b+c,"SUM adds the non-NULL numeric values.")
        yield r("DBMS","SQL limit","Easy",f"A SELECT query has {a} matches and uses LIMIT {b}. What maximum number of rows can it return?",min(a,b),"LIMIT restricts returned rows to at most the given number.")
        yield r("Networking","Transmission time","Medium",f"A {a*8}-kilobit payload uses an ideal {b}-kilobit/second link. Ignoring overhead, how many seconds are required?",Fraction(a*8,b),"Transmission time = data size / bit rate.")
        yield r("Networking","Propagation delay","Medium",f"A signal travels {a*200} km at {200000} km/s. What is the one-way propagation delay in milliseconds?",a,"Delay = distance / speed, then multiply seconds by 1000.")
        yield r("Networking","IPv4 hosts","Medium",f"For IPv4 subnet 10.{(n-1)//256}.{(n-1)%256}.0/{24+n%5}, how many conventional usable host addresses exist (excluding network and broadcast)?",2**(32-(24+n%5))-2,"For the given prefix, subtract network and broadcast from the address count.")
        yield r("Networking","Full mesh links","Medium",f"How many undirected links are required to connect {a} devices in a full mesh?",a*(a-1)//2,"Every unordered pair of devices needs one link.")
        yield r("Computer Organization","Bit conversion","Easy",f"How many bits are in {a} bytes?",8*a,"One byte contains eight bits.")
        yield r("Computer Organization","Memory capacity","Medium",f"A memory has {a} words and each word is {8*c} bits. What capacity does it have in bytes?",a*c,"Divide the word length in bits by eight, then multiply by word count.")
        yield r("Computer Organization","Cache blocks","Medium",f"A cache contains {a*64} bytes of data and each block is 64 bytes. How many data blocks fit?",a,"Capacity divided by block size gives the number of blocks.")
        yield r("Computer Organization","Binary to decimal","Easy",f"Convert the unsigned binary number {a:b} (base 2) to decimal.",a,"Sum the powers of two corresponding to set bits.")
        yield r("Computer Organization","Hexadecimal to decimal","Easy",f"Convert hexadecimal 0x{a:X} to decimal.",a,"Each hexadecimal digit has a place value that is a power of sixteen.")
        yield r("Statistics and Probability","Arithmetic mean","Easy",f"Find the mean of {a-c}, {a}, and {a+c}.",a,"Sum the three observations and divide by three.")
        yield r("Statistics and Probability","Median","Easy",f"Find the median of the five values {a+7}, {a-3}, {a}, {a+2}, {a-8}.",a,"Sort the observations and select the middle value.")
        yield r("Statistics and Probability","Simple probability","Medium",f"A bag contains {a} blue tokens and {b} red tokens. What is the probability of a randomly chosen blue token?",Fraction(a,a+b),"Divide favorable outcomes by all equally likely outcomes.")
        yield r("Statistics and Probability","Percentage","Easy",f"What percentage of {a*10} equals {a*c}?",f"{10*c}%","Divide part by whole and multiply by 100.")
        yield r("Statistics and Probability","Range","Easy",f"Find the range of measurements {a}, {a*2}, and {a*3+b}.",2*a+b,"Range equals maximum minus minimum.")
        yield r("Machine Learning","Classification accuracy","Medium",f"A test set contains {a+b} examples and {a} are classified correctly. Compute accuracy.",Fraction(a,a+b),"Accuracy equals correct predictions divided by total predictions.")
        yield r("Machine Learning","Precision","Medium",f"A binary classifier has TP={a} and FP={b}. Compute precision.",Fraction(a,a+b),"Precision = TP/(TP+FP).")
        yield r("Machine Learning","Recall","Medium",f"A binary classifier has TP={a} and FN={c}. Compute recall.",Fraction(a,a+c),"Recall = TP/(TP+FN).")
        yield r("Machine Learning","MAE","Medium",f"Three absolute model errors are {a}, {b}, and {c}. Compute mean absolute error.",Fraction(a+b+c,3),"Mean absolute error is the mean of absolute errors.")
        yield r("Data Mining","Association confidence","Medium",f"In {a+b} transactions containing item A, {a} also contain B. What is confidence(A -> B)?",Fraction(a,a+b),"Confidence = transactions containing A and B / transactions containing A.")
        yield r("Data Mining","Association support","Medium",f"In a dataset of {a*10} transactions, {a*c} contain both A and B. Compute support as a fraction.",Fraction(c,10),"Support = count containing both items / total transaction count.")
        yield r("Cloud","Storage replication","Easy",f"A cloud storage demo has {a} GB of logical data and {c} complete copies, including the original. How much raw storage is used?",f"{a*c} GB","Multiply logical data by total copies; ignore metadata.")
        yield r("Operating Systems","Turnaround time","Medium",f"A process arrives at time {a} ms and completes at time {a+b+c} ms. What is its turnaround time?",f"{b+c} ms","Completion time minus arrival time.")
        yield r("Operating Systems","Page count","Medium",f"A process uses {a*4096+b} bytes. With 4096-byte pages, how many pages are needed?",a+1,"Round up the memory size divided by page size.")
        yield r("Computer Graphics","Pixel count","Easy",f"An image is {a} pixels wide and {b*10} pixels high. How many pixels does it contain?",a*b*10,"Multiply width and height.")
        yield r("Computer Graphics","Uncompressed RGB image","Medium",f"An uncompressed {a} by {b} RGB image uses 3 bytes per pixel. How many pixel-data bytes are required?",a*b*3,"Width times height times three bytes, excluding headers.")
        yield r("Discrete Mathematics","Set union","Medium",f"Set A has {a} elements, set B has {b+c} elements, and their intersection has {c} elements. What is the size of their union?",a+b,"Inclusion-exclusion: |A union B| = |A|+|B|-|A intersect B|.")
        yield r("Discrete Mathematics","Unordered pairs","Medium",f"How many unordered two-element subsets can be chosen from a set of {a} elements?",a*(a-1)//2,"Choose two distinct elements without regard to order.")
        yield r("Linux and Shell","Line counting","Easy",f"A plain text file contains {a} lines, each terminated by one newline. What number does wc -l report?",a,"wc -l counts newline characters.")
        yield r("Web Development","CSS box model","Medium",f"A content-box element has width {a}px, left and right padding {b}px each, and left and right border {c}px each. What is its rendered width excluding margins?",f"{a+2*b+2*c}px","Content width plus both paddings and borders.")
        yield r("Mobile App Development","Density independent pixels","Medium",f"At screen density factor {c}, how many physical pixels correspond to {a} density-independent pixels (dp)?",a*c,"Physical pixels = dp times density factor.")
        yield r("Software Engineering","Test pass rate","Easy",f"A test suite contains {a+b} tests, of which {a} pass. What is the pass fraction?",Fraction(a,a+b),"Divide passing tests by total tests.")
        yield r("Data Science","Missing values","Easy",f"A data column has {a+b} entries, of which {b} are missing. How many observed values remain?",a,"Subtract missing values from the total.")
        yield r("AI","Search-tree level size","Medium",f"A full search tree has branching factor {a} and depth exactly 2 (root at depth 0). How many nodes are at depth 2?",a*a,"At each level each node has the given number of children; level 2 has b squared nodes.")

def build():
    with (ROOT/"core_dataset.csv").open(encoding="utf-8",newline="") as f:
        core=[dict(row,kind="Curated concept",family="Concept Q&A",difficulty="Concept",explanation="") for row in csv.DictReader(f)]
    generated=list(generated_rows())
    rows=core+generated
    assert len(core)==1000 and len(generated)==49000 and len(rows)==50000
    assert len({r["family"] for r in generated})==49
    assert len({(r["subject"],r["question"]) for r in rows})==50000
    assert all(r["answer"] and r["question"] for r in rows)
    with (ROOT/"dataset.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    print(f"Created {len(rows):,} questions: {len(core):,} curated and {len(generated):,} generated exercises.")
if __name__=="__main__":build()
