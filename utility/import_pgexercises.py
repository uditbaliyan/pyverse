# ruff: noqa: B905,BLE001,E401,E501,E731,EM102,FBT003,I001,INP001,RUF021,S603,S607,S608,T201,TRY003,TRY301
"""Import pgexercises (CC BY-SA 3.0, Alisdair Owens) as SQLite challenges.

python utility/import_pgexercises.py <clone of AlisdairO/pgexercises>

Needs a local PostgreSQL (psql as user postgres): a question is imported only
when its SQLite solution returns the same rows as the original on Postgres.
"""
import json, re, sqlite3, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parents[1] / "pyverse" / "playground"
OUT = ROOT / "challenges" / "sqlite"
SRC = Path(sys.argv[1])
CATS = {"basic": ("Basics", "Easy"), "joins": ("Joins and subqueries", "Medium"),
        "updates": ("Modifying data", "Easy"), "aggregates": ("Aggregation", "Medium"),
        "date": ("Dates", "Medium"), "string": ("Strings", "Easy"), "recursive": ("Recursive", "Hard")}
overrides_file = Path(__file__).with_name("pgexercises_sqlite.json")
OVERRIDES = json.loads(overrides_file.read_text()) if overrides_file.exists() else {}
HIDDEN = "DELETE FROM bookings WHERE bookid % 7 = 0;\nDELETE FROM members WHERE memid % 5 = 3;\n"

dump = (SRC / "database" / "clubdata.sql").read_text()
schema = ""
tables = {}
for name, cols, body in re.findall(r"^COPY (\w+) \((.*?)\) FROM stdin;\n(.*?)^\\\.$", dump, re.M | re.S):
    ddl = re.search(rf"CREATE TABLE {name} \((.*?)\n\);", dump, re.S)[1]
    key = cols.split(",")[0]
    ddl = ddl.replace(" numeric ", " REAL ")
    ddl = re.sub(rf"\b{key} integer NOT NULL", f"{key} integer PRIMARY KEY", ddl)
    lit = lambda v: "NULL" if v == r"\N" else v if re.fullmatch(r"-?\d+(\.\d+)?", v) and not v.startswith("0") or v == "0" else "'" + v.replace("'", "''") + "'"
    rows = ["(" + ",".join(map(lit, line.split("\t"))) + ")" for line in body.splitlines()]
    schema += f"CREATE TABLE {name}({' '.join(ddl.split())});\n"
    schema += f"INSERT INTO {name} VALUES\n" + ",\n".join(rows) + ";\n"

def psql(sql, db="exercises"):
    return subprocess.run(["su", "postgres", "-c", f"psql -X -q -A -t -F '\x1f' -P null=NULL -v ON_ERROR_STOP=1 -d {db}"],
                          input=sql, capture_output=True, text=True, check=True).stdout

def norm(v):
    if v is None:
        return "NULL"
    try:
        return f"{float(v):.6f}"
    except ValueError:
        return str(v)

def lite(sql, check, setup=""):
    db = sqlite3.connect(":memory:")
    db.executescript(schema + setup)
    buf, rows = "", []
    for line in [*sql.splitlines(True), "\n;"]:
        buf += line
        if sqlite3.complete_statement(buf):
            cur = db.execute(buf)
            if cur.description:
                rows = cur.fetchall()
            buf = ""
    if check:
        rows = db.execute(check).fetchall()
    return [tuple(map(norm, r)) for r in rows]

def clean(text):
    text = re.sub(r"<[^>]+>", "", text)
    return " ".join(text.split())

skipped, done, n, seen = [], 0, 100, set()
for folder, (category, level) in CATS.items():
    for file in sorted((SRC / "questions" / folder).glob("*.ex")):
        parts = re.split(r"^\|(\w+)\|\s*$", file.read_text(), flags=re.M)
        q = {k: v.strip() for k, v in zip(parts[1::2], parts[2::2])}
        cid = "club-" + file.stem.split("-", 1)[1]
        if cid in seen:  # pgexercises reuses a few names across categories
            cid = f"{cid}-{folder}"
        seen.add(cid)
        pg = q["QUERY"].rstrip().rstrip(";")
        sql = OVERRIDES.get(cid) or re.sub(r"\bilike\b", "like", pg.replace("cd.", ""), flags=re.I)
        sql = sql.rstrip().rstrip(";") + ";"
        check = ""
        if q.get("WRITEABLE") == "1":
            table = re.search(r"(?:insert into|update|delete from)\s+cd\.(\w+)", pg, re.I)[1]
            check = f"SELECT * FROM {table} ORDER BY 1"
        try:
            if check:
                raw = psql(f"BEGIN READ WRITE;\n{pg};\n{check.replace('FROM ', 'FROM cd.')};\nROLLBACK;")
            else:
                raw = psql(pg + ";")
            want = [tuple(map(norm, line.split("\x1f"))) for line in raw.splitlines()]
            got = lite(sql, check)
            ordered = q.get("SORTED") == "1"
            if (got != want) if ordered else (sorted(got) != sorted(want)):
                raise ValueError(f"differs: {got[:2]} != {want[:2]}")
        except Exception as exc:
            skipped.append((cid, str(getattr(exc, "stderr", exc))[:150], pg))
            continue
        hidden = ""
        if not check:
            try:
                if lite(sql, "", HIDDEN) not in (got, []):
                    hidden = HIDDEN
            except sqlite3.Error:
                pass
        n += 1
        done += 1
        row = {"id": cid, "title": q["QUESTIONNAME"], "difficulty": level, "category": category,
               "prompt": clean(q["QUESTION"]), "explanation": clean(q.get("ANSWER", ""))}
        body = "".join(f"{k} = {json.dumps(v)}\n" for k, v in row.items())
        if ordered:
            body += "ordered = true\n"
        if check:
            body += f"check = {json.dumps(check)}\n"
        body += f"solution = '''\n{sql}\n'''\n"
        if hidden:
            body += f"hidden = '''\n{hidden}'''\n"
        (OUT / f"{n}-{cid}.toml").write_text(body)

(ROOT / "library_configs" / "sqlite.club.sql").write_text(schema)
print("imported", done, "skipped", len(skipped), "schema chars", len(schema))
for s in skipped:
    print("##", *s, sep="\n")
