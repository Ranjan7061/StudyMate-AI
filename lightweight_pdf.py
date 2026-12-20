"""PDF export using the project's existing pypdf dependency, no reportlab needed."""
import io
import textwrap
import unicodedata
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject

def _literal(text):
    substitutions={"—":"-","–":"-","→":"->","≤":"<=","≥":">=","×":"x","÷":"/","·":"|","“":'"',"”":'"',"’":"'","…":"..."}
    for old,new in substitutions.items():text=text.replace(old,new)
    text=unicodedata.normalize("NFKD",text)
    raw=text.encode("cp1252",errors="replace").decode("cp1252")
    return "(" + raw.replace("\\","\\\\").replace("(","\\(").replace(")","\\)").replace("\r"," ").replace("\n"," ") + ")"

def fallback_pdf(title, sections):
    writer=PdfWriter()
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica"),NameObject("/Encoding"):NameObject("/WinAnsiEncoding")})
    bold=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica-Bold"),NameObject("/Encoding"):NameObject("/WinAnsiEncoding")})
    fontref=writer._add_object(font);boldref=writer._add_object(bold)
    pages=[];ops=[];y=728
    def line(x,yy,text,size=10,em=False,color="0.10 0.21 0.17"):
        ops.append(f"{color} rg BT /{'F2' if em else 'F1'} {size} Tf 1 0 0 1 {x} {yy} Tm {_literal(str(text))} Tj ET")
    def start():
        nonlocal ops,y
        ops=["0.09 0.32 0.25 rg 0 764 595 78 re f"]
        line(46,810,"STUDYMATE AI",11,True,"1 1 1")
        line(46,785, str(title)[:75],19,True,"1 1 1")
        y=731
    def finish():
        ops.append("0.78 0.86 0.81 RG 46 39 m 549 39 l S")
        line(46,22,"StudyMate AI | Learning resource",9,False,"0.32 0.42 0.38")
        line(520,22,str(len(pages)+1),9,False,"0.32 0.42 0.38")
        pages.append("\n".join(ops).encode("cp1252",errors="replace"))
    def wrapped(value,heading=False):
        nonlocal y
        width=70 if heading else 96
        for text in textwrap.wrap(str(value),width=width,break_long_words=True,break_on_hyphens=False) or [""]:
            if y<63:
                finish();start()
            line(46,y,text,12 if heading else 10,heading,"0.09 0.32 0.25" if heading else "0.10 0.21 0.17")
            y-=19 if heading else 15
    start()
    for heading,content in sections:
        if y<110:finish();start()
        wrapped(heading,True)
        for text in str(content).splitlines():
            if text.strip():wrapped(text)
        y-=11
    finish()
    for body in pages:
        page=writer.add_blank_page(width=595,height=842)
        page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):fontref,NameObject("/F2"):boldref})})
        stream=DecodedStreamObject();stream.set_data(body)
        page[NameObject("/Contents")]=writer._add_object(stream)
    out=io.BytesIO();writer.write(out)
    return out.getvalue()
