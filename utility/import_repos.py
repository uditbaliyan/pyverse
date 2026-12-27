# ruff: noqa
"""Rebuild pyverse/playground/repos/*.json: python utility/import_repos.py <dir of clones>

<dir> holds clones named wtfpython, system-design-primer, python (exercism) and
Python (TheAlgorithms). Exercises and algorithms are kept only if they run.
"""
import ast, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
import markdown

SRC, OUT = Path(sys.argv[1]), Path(__file__).parents[1] / "pyverse" / "playground" / "repos"
OUT.mkdir(exist_ok=True)

WTF = "https://github.com/satwikkansal/wtfpython/blob/master"

def absolute(text):
    """wtfpython's root-relative links and diagrams only resolve inside its own repo."""
    text = re.sub(r'<picture>.*?srcset="(/[^"]*?)(?<!_dark_theme)\.svg".*?</picture>',
                  rf'<a href="{WTF}\1.svg">View diagram</a>', text, flags=re.S)
    return re.sub(r'(href="|\]\()/(?!/)', rf"\g<1>{WTF}/", text)

def html(text):
    text = re.sub(r"<!--.*?-->|<p[^>]*>\s*<img.*?</p>|!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", text, flags=re.S)
    text = re.sub(r"\]\(#([^)]*)\)", "](https://github.com/donnemartin/system-design-primer#\\1)", text)
    text = re.sub(r"<(script|iframe|style)\b.*?</\1>", "", text, flags=re.S | re.I)
    return markdown.markdown(text, extensions=["fenced_code", "tables"])

def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")

def runs(code):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "m.py").write_text(code)
        try:
            return subprocess.run([sys.executable, "m.py"], cwd=tmp, capture_output=True, timeout=5, stdin=subprocess.DEVNULL).returncode == 0
        except subprocess.TimeoutExpired:
            return False

def save(name, items):
    seen, out = set(), []
    for item in items:
        if item["slug"] and item["slug"] not in seen:
            seen.add(item["slug"]); out.append(item)
    (OUT / f"{name}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(name, len(out))

def gotchas():
    group = ""
    for part in re.split(r"^(?=## Section: |### ▶ )", (SRC / "wtfpython" / "README.md").read_text(), flags=re.M):
        if part.startswith("## Section: "):
            group = part.split("\n", 1)[0].removeprefix("## Section: ").strip().rstrip("!")
        if not part.startswith("### ▶ "):
            continue
        part = part.removeprefix("### ▶ ")
        title, body = part.split("\n", 1)
        body = re.split(r"^---|^## ", body, flags=re.M)[0]
        pieces = re.split(r"^#### 💡 Explanation.*$", body, maxsplit=1, flags=re.M)
        if len(pieces) == 2 and "```" in pieces[0]:
            title = re.sub(r"\\?\*|\\", "", title).strip()
            yield {"slug": slug(title), "title": title, "group": group, "front": html(absolute(pieces[0])), "back": html(absolute(pieces[1]))}

def design():
    text = (SRC / "system-design-primer" / "README.md").read_text()
    text = text[text.index("\n## Performance vs scalability"):text.index("\n## Appendix")]
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        title, body = part.split("\n", 1)
        yield {"slug": slug(title), "title": title.strip(), "back": html(body),
               "front": f"<p>Explain <b>{title.strip()}</b>: what is it, and what does it trade off?</p>"}

def exercises():
    config = json.loads((SRC / "python" / "config.json").read_text())
    levels = {e["slug"]: "Easy" if e["difficulty"] <= 3 else "Medium" if e["difficulty"] <= 6 else "Hard"
              for e in config["exercises"]["practice"]}
    for folder in sorted((SRC / "python" / "exercises" / "practice").iterdir()):
        mod = folder.name.replace("-", "_")
        stub, test, example = folder / f"{mod}.py", folder / f"{mod}_test.py", folder / ".meta" / "example.py"
        if not (stub.exists() and test.exists() and example.exists()):
            continue
        tests = re.sub(rf"^from {mod} import (\([^)]*\)|.*)$|^import {mod}$", "", test.read_text(), flags=re.M)
        tests += ("\n_suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in list(globals().values())"
                  " if isinstance(c, type) and issubclass(c, unittest.TestCase))\n"
                  "import sys\n_r = unittest.TextTestRunner(stream=sys.stdout).run(_suite)\n"
                  "print('Accepted' if _r.wasSuccessful() and _r.testsRun else 'Wrong answer')\n"
                  "assert _r.wasSuccessful()\n")
        if not runs(example.read_text() + "\n" + tests):
            continue
        docs = "\n\n".join(p.read_text() for p in [folder / ".docs" / "instructions.md", folder / ".docs" / "instructions.append.md"] if p.exists())
        yield {"slug": folder.name, "title": folder.name.replace("-", " ").title(), "group": levels[folder.name], "html": html(docs),
               "starter": stub.read_text(), "tests": "\n" + tests}

def algorithms():
    for group in "sorts searches strings maths dynamic_programming graphs backtracking data_structures ciphers bit_manipulation".split():
        kept = 0
        for file in sorted((SRC / "Python" / group).rglob("*.py")):
            code = file.read_text()
            if ">>>" not in code or file.name.startswith(("_", "test")):
                continue
            # Scripts often prompt for input; run the file's own examples instead.
            code = re.split(r"^if __name__ ==.*$", code, flags=re.M)[0].rstrip()
            code += '\n\n\nif __name__ == "__main__":\n    import doctest\n\n    print(doctest.testmod())\n'
            if kept == 40 or len(code) > 6000:
                continue
            try:
                tree = ast.parse(code)
            except SyntaxError:
                continue
            mods = {(a.name if isinstance(n, ast.Import) else n.module or ".").split(".")[0]
                    for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names[:1]}
            if not mods <= set(sys.stdlib_module_names) or re.search(r"\binput\(|\bopen\(", code) or not runs(code):
                continue
            kept += 1
            title = file.stem.replace("_", " ").capitalize()
            yield {"slug": slug(file.stem), "title": title, "group": group.replace("_", " "),
                   "html": html(ast.get_docstring(tree) or f"{title}. Read it, change the input and run it."), "starter": code}

for name, build in [("gotchas", gotchas), ("system-design", design), ("exercises", exercises), ("algorithms", algorithms)]:
    save(name, build())
for name, repo in [("wtfpython", "wtfpython"), ("system-design-primer", "system-design-primer"), ("exercism", "python"), ("thealgorithms", "Python")]:
    shutil.copy(next(p for p in (SRC / repo).iterdir() if p.name.upper().startswith("LICENSE")), OUT / f"LICENSE-{name}.txt")
