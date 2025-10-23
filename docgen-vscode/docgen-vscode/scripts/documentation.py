"""
# documentation.py
# ------------------------------------------------------------
# Universal documentation generator with support for multiple languages.
# - Recursively scans the project folder
# - Language-specific "mini-parsers" based on file extension
# - Extracts classes, functions/methods, and docstrings/docblocks
# - Writes both original and English translation (if googletrans is available)
# - Scroll down to the mapping to see how the languages should be documented
# ------------------------------------------------------------
"""

import ast
import os
import re
import logging
import argparse
from datetime import datetime
#----------------------
#--- Loggning ---------
#----------------------
logger = logging.getLogger("docgen")
logger.setLevel(logging.INFO)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO) #ERROR, DEBUG, WARNING, INFO
console_formatter = logging.Formatter("[%(levelname)s] %(message)s")
console_handler.setFormatter(console_formatter)

logger.addHandler(console_handler)

#---------------------------------
#---- Översättning ---------------
#---------------------------------
try:
    from googletrans import Translator
    translator = Translator()
    TRANSLATE_AVAILABLE = True
except ImportError:
    logging.warning("⚠️ googletrans saknas. Översättning kommer inte att användas.")
    TRANSLATE_AVAILABLE = False

TRANSLATE_ENABLED = True  # Sätt False för att stänga av översättning

def translate_to_english(text: str, target_language="en") -> str:
    """Översätter text till engelska om översättning är aktiverad och tillgänglig."""
    if not text:
        return "(ingen dokumentation hittades)"

    if not (TRANSLATE_ENABLED and TRANSLATE_AVAILABLE and target_language.lower() != "none"):
        return text

    try:
        return translator.translate(text, dest=target_language).text
    except AttributeError:
        logging.error("Översättning misslyckades: Translator ej tillgänglig")
        return "(översättning misslyckades)"
    except ValueError:
        logging.error("Översättning misslyckades: ogiltig text")
        return "(översättning misslyckades)"
    except (TypeError, ConnectionError):
        logging.exception("Okänt fel vid översättning")
        return "(översättning misslyckades)"

#--------------------------------------
#---- Hjälpfunktioner -----------------
#--------------------------------------
BLOCK_DOC_CONTENT = r'(?:[^*]|\*(?!/))*'

def read_file(filepath):
    """Läser in hela innehållet i en fil"""
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        logger.error("Kunde inte läsa fil %s: Filen hittades inte", filepath)
    except OSError as e:
        logger.error("Kunde inte läsa fil %s: %s", filepath, e)
    return ""

def clean_doc(doc):
    """Rensar docblock från syntax som /** */, * och onödiga whitespace, 
       inklusive radkommentarsprefix."""
    if not doc:
        return None

    doc = doc.strip()
    doc = re.sub(r"^/\*\*\s*", "", doc)
    doc = re.sub(r"^/\*\s*", "", doc)
    doc = re.sub(r"\s*\*/$", "", doc)

    lines = doc.splitlines()
    cleaned = []
    for line in lines:
        line = line.strip()
        line = re.sub(r"^\*\s*", "", line)
        line = re.sub(r"^%\s*", "", line)
        line = re.sub(r"^#\s*", "", line)
        line = re.sub(r"^///\s*", "", line)
        line = re.sub(r"^//\s*", "", line)
        line = re.sub(r"^--\s*", "", line)
        if line:
            cleaned.append(line)
    return "\n".join(cleaned).strip()

def extract_doc_before(pattern, content, flags=0):
    """Extraherar docblock eller docstring som ligger före klass eller funktion med regex"""
    matches = []
    for m in re.finditer(pattern, content, flags | re.DOTALL):
        doc = m.group("doc") if "doc" in m.groupdict() else None
        name = m.group("name") if "name" in m.groupdict() else "(ingen funktion/klass)"
        matches.append({"name": name, "doc": clean_doc(doc)})
    return matches

INDENT_L2_CONT = '              ' # 14 ' ' characters for Class/Function
INDENT_L4_CONT = '                  ' # 18 ' ' characters for Method

def format_doc_for_output(doc, continuation_indent):
    """
    Säkerställer att flerradiga docstrings behåller indragning i utdatafilen 
    genom att ersätta interna radbrytningar med radbrytning + indragning.
    """
    if not doc or doc == "(ingen dokumentation hittades)":
        return doc
    return doc.replace('\n', '\n' + continuation_indent)

#-----------------------------
#----- Safe Parse ------------
#-----------------------------
def safe_parse_file(filepath, parser_mapping):
    """
    Läser en fil och analyserar innehållet med lämplig parser utifrån filändelsen.
    Returnerar tuple (classes, functions) eller ([], []) vid fel.
    """
    _, ext = os.path.splitext(filepath)
    parser = parser_mapping.get(ext.lower())
    if not parser:
        logger.warning("Inget parser definierat för filändelsen '%s'", ext)
        return [], []

    content = read_file(filepath)
    try:
        return parser(content)
    except (SyntaxError, ValueError, TypeError) as e:  # Fånga bara kända parser-fel
        logger.error("Fel vid analys av fil %s: %s", filepath, e)
        return [], []

#-------------------------------------------
#---- Språk-specifika analysfunktioner ------
#-------------------------------------------

def analyze_python(content):
    """Analyserar Pythonkod och extraherar klasser, funktioner och formella docstrings (''')"""
    classes = []
    functions = []

    tree = ast.parse(content)

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes.append({
                "name": node.name,
                "doc": ast.get_docstring(node),
                "methods": [
                    {"name": m.name, "doc": ast.get_docstring(m)}
                    for m in node.body if isinstance(m, ast.FunctionDef)
                ]
            })
        elif isinstance(node, ast.FunctionDef):
            functions.append({"name": node.name, "doc": ast.get_docstring(node)})

    return classes, functions

def analyze_java(content):
    """Extraherar Java-klasser och metoder med regional analys baserat på klammerpar."""
    classes = []
    # Regex för klasshuvud: Valfri docblock, modifierare, class keyword, klassnamn, öppningsklammer
    pattern_class_header = re.compile(
        r"(/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*)?"  # Optional Strict Docblock
        r"(?:public|private|protected)?\s*class\s+(?P<name>\w+)\s*\{",  # Class definition
        re.DOTALL
    )

    for m in pattern_class_header.finditer(content):
        cls_name = m.group("name")
        cls_doc = clean_doc(m.group("doc")) if m.group("doc") else None
        header_end = m.end()

        # Enkel klammerräkning för att hitta slutet på klasskroppen
        depth = 1
        i = header_end
        end_idx = None
        while i < len(content):
            ch = content[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break
            i += 1

        if end_idx is None:
            logger.warning("Kunde inte hitta avslutande klammer för klass %s", cls_name)
            continue

        body = content[header_end:end_idx]
        cls = {"name": cls_name, "doc": cls_doc, "methods": []}

        # Hitta metoder *endast* inuti klasskroppen
        pattern_method = re.compile(
            r"(/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*)"
            r"(?:public|private|protected|static|private|protected|\s)+"
            r"[\w<>\[\]]+\s+"  # Returtyp
            r"(?P<name>\w+)\s*\(",
            re.DOTALL
        )

        for mm in pattern_method.finditer(body):
            mname = mm.group("name")
            mdoc = clean_doc(mm.group("doc")) if mm.group("doc") else None
            cls["methods"].append({"name": mname, "doc": mdoc})

        classes.append(cls)

    return classes, []

def analyze_c(content):
    """Extraherar C-funktioner med **ENDAST** formella docblocks (/** ... */)"""
    # Mönster för docblock + funktionsdefinition
    pattern_docblock = r"/\*\*(?P<doc>.*?)\*/\s*\w+\s+(?P<name>\w+)\s*\([^)]*\)\s*{"
    functions = extract_doc_before(pattern_docblock, content)

    return [], functions

def analyze_cpp(content):
    """Extraherar C++-funktioner med **ENDAST** formella docblocks (/** ... */)"""
    return analyze_c(content)

def analyze_csharp(content):
    """Extraherar C#-klasser och metoder med regional analys 
       baserat på klammerpar (speglar Java-logiken)"""
    return analyze_java(content)

def analyze_javascript(content):
    """Extraherar JavaScript-funktioner med formella JSDoc docblocks (/** ... */)"""
    functions = []

    # Mönster för funktioner med docblock före (endast /** ... */)
    pattern_func = (
        r"(?:/\*\*(?P<doc>.*?)\*/\s*)?"
        r"(?:function\s+(?P<name>\w+)\s*\(|\s*(?P<name2>\w+)\s*=\s*function\s*\()"
    )

    for m in re.finditer(pattern_func, content, re.DOTALL):
        func_name = m.group("name") or m.group("name2")
        func_doc = clean_doc(m.group("doc")) if m.group("doc") else None

        if func_name:
            if not func_doc:
                func_doc = "(ingen dokumentation hittades)"

            functions.append({"name": func_name, "doc": func_doc})

    return [], functions

def analyze_typescript(content):
    """Extraherar klasser, metoder och stand-alone funktioner 
       med JSDoc (/** ... */) genom regional analys."""
    classes = []

    # 1. Hitta klasser (Class header analysis)
    pattern_class_header = re.compile(
        r"(/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*)?" # Optional Strict Docblock
        r"class\s+(?P<name>\w+)\s*\{", # Class definition and opening brace
        re.DOTALL
    )

    for m in pattern_class_header.finditer(content):
        cls_name = m.group("name")
        cls_doc = clean_doc(m.group("doc")) if m.group("doc") else None
        header_end = m.end()

        # Enkel klammerräkning för att hitta slutet på klasskroppen
        depth = 1
        i = header_end
        end_idx = None
        while i < len(content):
            ch = content[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break
            i += 1

        if end_idx is None:
            logger.warning("Kunde inte hitta avslutande klammer för klass %s", cls_name)
            continue

        body = content[header_end:end_idx]
        cls = {"name": cls_name, "doc": cls_doc, "methods": []}

        # 2. Hitta metoder inuti klasskroppen
        pattern_method = re.compile(
            r"(/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*)"
            r"(?:\s*(?:public|private|protected|static|readonly)?\s*)*"
            r"(?P<name>\w+)\s*\(",
            re.DOTALL
        )

        for mm in pattern_method.finditer(body):
            mname = mm.group("name")
            mdoc = clean_doc(mm.group("doc")) if mm.group("doc") else None
            cls["methods"].append({"name": mname, "doc": mdoc})

        classes.append(cls)

    # 3. Stand-alone funktioner
    pattern_func = r"/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*function\s+(?P<name>\w+)\s*\("
    functions = extract_doc_before(pattern_func, content)

    return classes, functions

def analyze_php(content):
    """Extraherar PHP-funktioner och script-dokumentation med formella docblocks"""
    classes = []

    pattern_func = r"(?:/\*\*(?P<doc_block>.*?)\*/\s*)?function\s+(?P<name>\w+)\s*\("
    functions_list = []
    func_positions = []

    for m in re.finditer(pattern_func, content, re.DOTALL):
        doc = clean_doc(m.group("doc_block"))
        name = m.group("name")
        functions_list.append({"name": name, "doc": doc})
        func_positions.append((m.start(), m.end()))

    # Fria top-level docblock → Script
    pattern_script = r"/\*\*(?P<doc>.*?)\*/"
    for m in re.finditer(pattern_script, content, re.DOTALL):
        pos = m.start()
        if not any(start <= pos <= end for start, end in func_positions):
            functions_list.append({"name": "Script", "doc": clean_doc(m.group("doc"))})
            break

    return classes, functions_list

def analyze_ruby(content):
    """Extraherar Ruby-klasser och funktioner med =begin ... =end docblocks."""
    pattern_func = r"(?:=begin\s*(?P<doc>.*?)\s*=end\s*)?\s*def\s+(?P<name>\w+)"
    pattern_class = r"(?:=begin\s*(?P<doc>.*?)\s*=end\s*)?\s*class\s+(?P<name>\w+)"

    classes = extract_doc_before(pattern_class, content)
    functions = extract_doc_before(pattern_func, content)

    return classes, functions

def analyze_perl(content):
    """Extraherar Perl-funktioner där en sekvens av #-kommentarer behandlas som docblock."""
    # Måste använda #
    pattern_func = r"(#\s*(?P<doc>.*?)\n)+\s*sub\s+(?P<name>\w+)"
    functions = extract_doc_before(pattern_func, content)

    return [], functions

def analyze_lua(content):
    """Extraherar Lua-funktioner med formella docblocks i --[[ ... ]]"""
    classes = []
    functions = []

    # Ta bort filkommentar i början
    content = re.sub(r"^\s*--\[\[.*?\]\]\s*", "", content, flags=re.DOTALL)

    pattern_func = r"(?:--\[\[\s*(?P<doc>.*?)\s*\]\]\s*)?function\s+(?P<name>\w+)\s*\("
    for m in re.finditer(pattern_func, content, re.DOTALL):
        doc = clean_doc(m.group("doc")) if m.group("doc") else "(ingen dokumentation hittades)"
        functions.append({"name": m.group("name"), "doc": doc})

    return classes, functions

def analyze_matlab(content):
    """Extraherar MATLAB-funktioner och docstrings (sekvens av %-kommentarer ovanför function)"""
    functions = []

    # Matcha en eller flera kommentarer (%) direkt ovanför en function-rad
    pattern_func = (
        r"(?P<doc>(?:%\s*.*\n)+)"  # en eller flera kommentarsrader
        r"\s*function\s+.*=\s*(?P<name>\w+)\s*\("  # function-definition
    )

    for m in re.finditer(pattern_func, content, re.MULTILINE):
        doc = clean_doc(m.group("doc"))
        name = m.group("name")
        functions.append({"name": name, "doc": doc})

    # Ta med top-level script-kommentarer som inte följs av function
    pattern_script = r"(?P<doc>(?:%\s*.*\n)+)(?!\s*function)"
    for m in re.finditer(pattern_script, content, re.MULTILINE):
        doc = clean_doc(m.group("doc"))
        functions.append({"name": "Script", "doc": doc})

    return [], functions

def analyze_bash(content):
    """Extraherar Bash-funktioner med #-kommentarer som docblock"""
    classes = []
    functions = []

    pattern_func = r"(#\s*(?P<doc>.*?)\n)+\s*(?P<name>\w+)\s*\(\)"
    functions = extract_doc_before(pattern_func, content)

    # Top-level doc → Script
    if not functions:
        top_doc = re.match(r"(#\s*(?P<doc>.*?)\n)+", content)
        if top_doc:
            functions.append({"name": "Script", "doc": clean_doc(top_doc.group("doc"))})

    return classes, functions

def analyze_go(content):
    """Extraherar Go-funktioner med /** ... */ blockkommentarer som docstrings."""
    pattern_func = r"/\*\*(?P<doc>.*?)\*/\s*func\s+(?P<name>\w+)\s*\("
    functions = extract_doc_before(pattern_func, content)

    return [], functions

def analyze_swift(content):
    """Extraherar Swift-docstrings (/// eller /** ... */) ovanför funktioner och klasser/structs"""
    pattern_func = re.compile(
    # 1. Block Doc (/** ... */) - strikt capture
    r"(?:/\*\*(?P<doc_block>"+BLOCK_DOC_CONTENT+r")\*/\s*)?" 
    # 2. Eller Line Doc (///) - robust consecutive lines
    r"(?P<doc_line_full>(?:///\s*.*?\n\s*)+)?" 
    # 3. Definition
    r"\s*func\s+(?P<name>\w+)\s*\("
    , re.DOTALL | re.MULTILINE
    )

    functions = []
    for m in pattern_func.finditer(content):
        doc = m.group("doc_block") or m.group("doc_line_full")
        name = m.group("name")
        functions.append({"name": name, "doc": clean_doc(doc)})

    # --- Classes/Structs ---
    pattern_class = re.compile(
        # 1. Block Doc (/** ... */) - strikt capture
        r"(?:/\*\*(?P<doc_block>"+BLOCK_DOC_CONTENT+r")\*/\s*)?" 
        # 2. Eller Line Doc (///) - robust consecutive lines
        r"(?P<doc_line_full>(?:///\s*.*?\n\s*)+)?" 
        # 3. Definition
        r"\s*(?:class|struct)\s+(?P<name>\w+)"
        , re.DOTALL | re.MULTILINE
    )

    classes = []
    for m in pattern_class.finditer(content):
        doc = m.group("doc_block") or m.group("doc_line_full")
        name = m.group("name")
        classes.append({"name": name, "doc": clean_doc(doc)})

    return classes, functions

def analyze_kotlin(content):
    """Extraherar Kotlin-klasser och funktioner med formella docblocks (/** ... */)."""
    classes = []
    functions = []

     # Hitta klasser och deras positioner (header + kropp)
    class_header_re = re.compile(
        r"(?:/\*\*(?P<doc>.*?)\*/\s*)?class\s+(?P<name>\w+)\s*{", re.DOTALL)
    class_regions = []

    for m in class_header_re.finditer(content):
        cls_name = m.group("name")
        cls_doc = clean_doc(m.group("doc")) if m.group("doc") else None
        header_end = m.end()

        # Enkel klammerräkning för att hitta slutet
        depth = 1
        i = header_end
        end_idx = None
        while i < len(content):
            ch = content[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break
            i += 1
        if end_idx is None:
            logger.warning("Kunde inte hitta slutklammer för klass %s", cls_name)
            continue

        body = content[header_end:end_idx]
        cls = {"name": cls_name, "doc": cls_doc, "methods": []}

        # Hitta metoder inuti klasskroppen
        method_re = re.compile(r"(?:/\*\*(?P<doc>.*?)\*/\s*)?fun\s+(?P<name>\w+)\s*\(", re.DOTALL)
        for mm in method_re.finditer(body):
            mname = mm.group("name")
            mdoc = clean_doc(mm.group("doc")) if mm.group("doc") else None
            cls["methods"].append({"name": mname, "doc": mdoc})

        classes.append(cls)
        class_regions.append((m.start(), end_idx + 1))

    # Top-level funktioner utanför klasser
    remaining = []
    last = 0
    for start, end in sorted(class_regions):
        if last < start:
            remaining.append(content[last:start])
        last = end
    if last < len(content):
        remaining.append(content[last:])

    remaining_text = "\n".join(remaining)

    top_func_re = re.compile(r"(?:/\*\*(?P<doc>.*?)\*/\s*)?fun\s+(?P<name>\w+)\s*\(", re.DOTALL)
    for m in top_func_re.finditer(remaining_text):
        fname = m.group("name")
        fdoc = clean_doc(m.group("doc")) if m.group("doc") else "(ingen dokumentation hittades)"
        functions.append({"name": fname, "doc": fdoc})

    return classes, functions

def analyze_powershell(content):
    """Extraherar PowerShell-funktioner med #-kommentarer som docblock"""
    classes = []
    functions = []

    pattern_func = r"(#\s*(?P<doc>.*?)\n)+\s*function\s+(?P<name>\w+)"
    functions = extract_doc_before(pattern_func, content)

    # Top-level doc → Script
    if not functions:
        top_doc = re.match(r"(#\s*(?P<doc>.*?)\n)+", content)
        if top_doc:
            functions.append({"name": "Script", "doc": clean_doc(top_doc.group("doc"))})

    return classes, functions

def analyze_rust(content):
    """Extraherar **endast** formell Rust-dokumentation (/// och /** ... */)."""
    # Kombinerat mönster för att fånga antingen block-doc eller rad-doc
    pattern_doc = (
        r"(?:/\*\*(?P<doc_block>"+BLOCK_DOC_CONTENT+r")\*/\s*)?" 
        r"(?P<doc_line_full>(?:///\s*.*?\n\s*)+)?"
    )

    # Funktioner (fn)
    pattern_func = re.compile(pattern_doc + r"\s*fn\s+(?P<name>\w+)\s*\(", re.DOTALL | re.MULTILINE)
    functions = []
    for m in pattern_func.finditer(content):
        doc = m.group("doc_block") or m.group("doc_line_full")
        if doc and doc.strip():
            functions.append({"name": m.group("name"), "doc": clean_doc(doc)})

    # Structs (struct)
    pattern_struct = re.compile(pattern_doc + r"\s*struct\s+(?P<name>\w+)", re.DOTALL | re.MULTILINE)
    classes = []
    for m in pattern_struct.finditer(content):
        doc = m.group("doc_block") or m.group("doc_line_full")
        if doc and doc.strip():
            classes.append({"name": m.group("name"), "doc": clean_doc(doc)})

    return classes, functions

def analyze_scala(content):
    """Extraherar Scala-klasser, objekt och metoder/funktioner med regional analys."""
    classes = []

    # 1. Hitta klasser/objekt (Class/Object header analysis)
    pattern_class_header = re.compile(
        r"(/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*)?"
        r"(?:(?:abstract|case|sealed|lazy)?\s*)*"
        r"(?P<type>object|class)\s+(?P<name>\w+)(?:\s*\(.*?\))?\s*\{",
        re.DOTALL
    )

    content_processed_end = 0
    for m in pattern_class_header.finditer(content):
        cls_name = m.group("name")
        cls_type = m.group("type").capitalize()
        cls_doc = clean_doc(m.group("doc")) if m.group("doc") else None
        header_end = m.end()

        depth = 1
        i = header_end
        end_idx = None
        while i < len(content):
            ch = content[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end_idx = i
                    break
            i += 1

        if end_idx is None:
            logger.warning("Kunde inte hitta avslutande klammer för %s %s", cls_type, cls_name)
            continue

        body = content[header_end:end_idx]
        cls = {"name": cls_name, "doc": cls_doc, "methods": [], "type": cls_type}

        pattern_method = re.compile(
            r"(/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*)"
            r"(?:\s*(?:def|val|var|lazy|override|private|protected)?\s*)*"
            r"def\s+(?P<name>\w+)\s*\(",
            re.DOTALL
        )

        for mm in pattern_method.finditer(body):
            mname = mm.group("name")
            mdoc = clean_doc(mm.group("doc")) if mm.group("doc") else None
            cls["methods"].append({"name": mname, "doc": mdoc})

        classes.append(cls)
        content_processed_end = max(content_processed_end, end_idx + 1)

    remaining_content = content[content_processed_end:] if content_processed_end < len(content) else ""
    pattern_standalone_func = r"/\*\*(?P<doc>"+BLOCK_DOC_CONTENT+r")\*/\s*def\s+(?P<name>\w+)\s*\("
    functions = extract_doc_before(pattern_standalone_func, remaining_content)

    if not classes and not functions:
        file_comment_match = re.match(r"^\s*/\*\s*(?P<doc>.*?)\s*\*/", content, re.DOTALL)
        if file_comment_match:
            doc = clean_doc(file_comment_match.group("doc"))
            if doc:
                functions.append({"name": "Script", "doc": doc})

    return classes, functions

def analyze_r_lang(content):
    """Extraherar R-funktioner med #'-kommentarer som docblock"""
    classes = []
    functions = []

    pattern_func = r"(#'\s*(?P<doc>.*?)\n)+\s*(?P<name>\w+)\s*<-\s*function"
    functions = extract_doc_before(pattern_func, content)

    # Top-level doc → Script
    if not functions:
        top_doc = re.match(r"(#'\s*(?P<doc>.*?)\n)+", content)
        if top_doc:
            functions.append({"name": "Script", "doc": clean_doc(top_doc.group("doc"))})

    return classes, functions

def analyze_css(content):
    """Extraherar CSS-kommentarer och element/block med blockkommentarer (/* ... */)"""
    classes = []
    functions = []

    # Filkommentar → Script
    file_comment_match = re.match(r"^\s*/\*\s*(?P<doc>.*?)\s*\*/", content, re.DOTALL)
    if file_comment_match:
        functions.append({"name": "Script", "doc": clean_doc(file_comment_match.group("doc"))})

    start_pos = file_comment_match.end() if file_comment_match else 0
    remaining_content = content[start_pos:]

    # Blockkommentar ovanför selektor → Classes
    pattern = r"/\*\s*(?P<doc>.*?)\s*\*/\s*(?P<name>[^{\s]+)\s*{"
    for m in re.finditer(pattern, remaining_content, re.DOTALL | re.MULTILINE):
        classes.append({"name": m.group("name"), "doc": clean_doc(m.group("doc"))})

    return classes, functions

def analyze_sql(content):
    """Extraherar block- och radkommentarer ovanför SQL CREATE-definitioner"""
    classes = []
    functions = []

    # Hitta CREATE-definitioner med doc
    pattern_def = re.compile(
        r"(?P<doc>(?:\s*--[^\n]*\n|\s*/\*"+BLOCK_DOC_CONTENT+r"\*/)*)\s*"
        r"(?:CREATE\s+(?:OR\s+REPLACE\s+)?)"
        r"(TABLE|VIEW|FUNCTION|PROCEDURE)\s+(?P<name>[\w.]+)",
        re.DOTALL | re.IGNORECASE
    )

    def_positions = []
    for m in pattern_def.finditer(content):
        doc_raw = m.group("doc")
        doc = clean_doc(doc_raw)
        if doc and doc.strip():
            name = m.group("name")
            def_type = m.group(2).upper()
            classes.append({"name": f"{def_type}: {name}", "doc": doc})
        def_positions.append((m.start(), m.end()))

    # Script-dokumentation som inte är kopplad till CREATE
    pattern_script = re.compile(r"/\*\s*(?P<doc>"+BLOCK_DOC_CONTENT+r")\s*\*/", re.DOTALL)
    for m in pattern_script.finditer(content):
        pos = m.start()
        if not any(start <= pos <= end for start, end in def_positions):
            functions.append({"name": "Script", "doc": clean_doc(m.group("doc"))})
            break

    return classes, functions

def analyze_html(content):
    """Extraherar HTML-kommentarer <!-- ... --> som ligger direkt ovanför element"""
    classes = []
    functions = []

    # Filkommentar → Script
    file_comment_match = re.match(r"^\s*<!--\s*(?P<doc>.*?)\s*-->", content, re.DOTALL)
    if file_comment_match:
        functions.append({"name": "Script", "doc": clean_doc(file_comment_match.group("doc"))})

    start_pos = file_comment_match.end() if file_comment_match else 0
    remaining_content = content[start_pos:]

    # Kommentar ovanför element → Classes
    pattern = r"<!--\s*(?P<doc>.*?)\s*-->\s*<(?P<name>[a-zA-Z0-9]+)"
    for m in re.finditer(pattern, remaining_content, re.DOTALL | re.MULTILINE):
        classes.append({"name": m.group("name"), "doc": clean_doc(m.group("doc"))})

    return classes, functions

def analyze_fallback(_content):
    """Fallback-analys för okända filtyper"""
    return [], []

#------------------------------------------------------------
#----- Mapping: filändelser → analysfunktion ----------------
#------------------------------------------------------------

mapping = {
    ".py": analyze_python,      # """ ... """
    ".java": analyze_java,      # /** ... */
    ".c": analyze_c,            # /** ... */
    ".cpp": analyze_cpp,        # /** ... */
    ".cs": analyze_csharp,      # /** ... */
    ".h": analyze_cpp,          # /** ... */
    ".js": analyze_javascript,  # /** ... */
    ".ts": analyze_typescript,  # /** ... */
    ".html": analyze_html,      # <!-- ... -->
    ".htm": analyze_html,       # <!-- ... -->
    ".css": analyze_css,        # /* ... */
    ".php": analyze_php,        # /** ... */
    ".sql": analyze_sql,        # /* ... */
    ".rb": analyze_ruby,        # =begin ... =end
    ".go": analyze_go,          # /** ... */
    ".swift": analyze_swift,    # /// ... eller /** ... */
    ".kt": analyze_kotlin,      # /** ... */
    ".rs": analyze_rust,        # /// ... eller /** ... */
    ".scala": analyze_scala,    # /** ... */
    ".pl": analyze_perl,        # #' ...
    ".pm": analyze_perl,        # #' ...
    ".lua": analyze_lua,        # --[[ ... ]]
    ".r": analyze_r_lang,       # #' ...
    ".m": analyze_matlab,       # sekvens av % ... ovanför function
    ".sh": analyze_bash,        # # ...
    ".bash": analyze_bash,      # # ...
    ".ps1": analyze_powershell, # <# ... #>
}

#----------------------------
#----- Filanalys ------------
#----------------------------

def analyze_file(filepath):
    """Analyserar en fil och returnerar klasser och funktioner med docstrings"""
    _, ext = os.path.splitext(filepath)
    analyzer = mapping.get(ext.lower(), analyze_fallback)
    content = read_file(filepath)
    return analyzer(content)

#-----------------------------------------
#---- Generera dokumentation -------------
#-----------------------------------------
def generate_documentation(project_path, output_file="documentation.txt", output_format="txt", language="en", excluded_dirs=None):
    """
    Genererar dokumentation i antingen TXT eller Markdown (MD)
    output_format: "txt" eller "md"
    """
    excluded_dirs = excluded_dirs or []
    supported_exts = tuple(mapping.keys())

    file_count = 0
    function_count = 0

    with open(output_file, "w", encoding="utf-8") as out:
        if output_format == "md":
            out.write(f"# Projekt: {project_path}\n\n")
        else:
            out.write(f"Projekt: {project_path}\n\n")

        for root, dirnames, files in os.walk(project_path):

            dirnames[:] = [d for d in dirnames if d not in excluded_dirs and not d.startswith('.')]

            for file in files:
                if file.lower().endswith(supported_exts):
                    filepath = os.path.join(root, file)

                    relpath = os.path.relpath(filepath, project_path)
                    relpath = relpath.replace(os.sep, "/")

                    file_count += 1

                    if output_format == "md":
                        out.write(f"## Fil: {relpath}\n")
                    else:
                        out.write(f"Fil: {relpath}\n")

                    classes, functions = analyze_file(filepath)

                    for cls in classes:
                        doc = cls.get("doc") or "(ingen dokumentation hittades)"
                        translated_doc = translate_to_english(doc, target_language=language)

                        if output_format == "md":
                            out.write(f"### Klass: {cls['name']}\n")
                            out.write(f"**Original:**\n```\n{doc}\n```\n")
                            out.write(f"**Översatt:**\n```\n{translated_doc}\n```\n")
                        else:
                            out.write(f"  Klass: {cls['name']}\n")
                            out.write(f"    Original: {doc}\n")
                            out.write(f"    Översatt: {translated_doc}\n")

                        for method in cls.get("methods", []):
                            function_count += 1
                            m_doc = method.get("doc") or "(ingen dokumentation hittades)"
                            m_translated_doc = translate_to_english(m_doc, target_language=language)

                            if output_format == "md":
                                out.write(f"#### Metod: {method['name']}\n")
                                out.write(f"**Original:**\n```\n{m_doc}\n```\n")
                                out.write(f"**Översatt:**\n```\n{m_translated_doc}\n```\n")
                            else:
                                out.write(f"    Metod: {method['name']}\n")
                                out.write(f"      Original: {m_doc}\n")
                                out.write(f"      Översatt: {m_translated_doc}\n")

                    for func in functions:
                        function_count += 1
                        doc = func.get("doc") or "(ingen dokumentation hittades)"
                        logger.info(f"Funktion {func['name']}: doc='{doc}'")
                        translated_doc = translate_to_english(doc, target_language=language)

                        if output_format == "md":
                            out.write(f"### Funktion: {func['name']}\n")
                            out.write(f"**Original:**\n```\n{doc}\n```\n")
                            out.write(f"**Översatt:**\n```\n{translated_doc}\n```\n")
                        else:
                            out.write(f"  Funktion: {func['name']}\n")
                            out.write(f"    Original: {doc}\n")
                            out.write(f"    Översatt: {translated_doc}\n")

                    out.write("\n---\n\n")

        if output_format == "md":
            out.write(f"**Totalt antal filer:** {file_count}\n\n")
            out.write(f"**Totalt antal funktioner/metoder:** {function_count}\n\n")
            out.write(f"_Genererad: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_\n")
        else:
            out.write(f"\nTotalt antal filer: {file_count}\n")
            out.write(f"Totalt antal funktioner/metoder: {function_count}\n")
            out.write(f"Genererad: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    logger.info("✅ Dokumentation sparad i %s", output_file)

#-----------------------
#---- Main -------------
#-----------------------
def main():
    """Kör dokumentations generatorn med argument från kommandoraden"""
    parser = argparse.ArgumentParser(description="DocGen - generera dokumentation")
    parser.add_argument("--path", "-p", default=os.path.dirname(os.path.abspath(__file__)), help="Projektrot att skanna")
    parser.add_argument("--format", "-f", choices=["txt", "md"], default="txt", help="Output format")
    parser.add_argument("--language", "-l", default="en", help="Översättningsmål (t.ex. 'en', 'sv' eller 'none')")
    parser.add_argument("--loglevel", default="info", choices=["debug", "info", "warning", "error"], help="Loggnivå")
    parser.add_argument("--output", "-o", default=None, help="Utdatafil (om ej satt används standard)")
    parser.add_argument("--exclude", "-e", default="", help="Kommaseparerad lista över mappar som ska ignoreras")
    args = parser.parse_args()

    # Sätt loggnivå dynamiskt
    level = getattr(logging, args.loglevel.upper(), logging.INFO)
    logger.setLevel(level)
    for handler in logger.handlers:
        handler.setLevel(level)

    # Bestäm outputfil (beroende på format)
    if args.output:
        output_file = args.output
    else:
        output_file = "documentation.md" if args.format == "md" else "documentation.txt"

    # Dynamiskt uteslut extensionsmappen och utdatafilen
    current_dir = os.path.basename(os.path.dirname(os.path.abspath(__file__)))  # t.ex. "docgen-vscode"
    excluded_dirs = [d.strip() for d in args.exclude.split(',') if d.strip()]
    if current_dir not in excluded_dirs:
        excluded_dirs.append(current_dir)

    # Lägg även till utdatafilen (så den inte dokumenterar sig själv)
    excluded_files = {output_file}

    logger.info(f"Utesluter mappar: {excluded_dirs}")
    logger.info(f"Utesluter filer: {excluded_files}")

    # Kör dokumentationsgeneratorn
    generate_documentation(
        args.path,
        output_file,
        args.format,
        language=args.language,
        excluded_dirs=excluded_dirs
    )

if __name__ == "__main__":
    main()
