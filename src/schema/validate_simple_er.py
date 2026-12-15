"""Check the keys of the simple ER diagram (er_simple.py).

Builds the 13 tables in an in-memory SQLite database and checks that
every foreign key points to the primary key of the right table and that
every foreign key has a line in the diagram (and every solid line is a key).

Run: python src/schema/validate_simple_er.py
"""
import re
import sqlite3
import sys
from pathlib import Path

SPEC = Path(__file__).resolve().parent / "er_simple.py"
ns = {"__file__": str(SPEC)}
exec(SPEC.read_text().split("def esc")[0], ns)
T, RELS = ns["T"], ns["RELS"]

TYPES = {"INT": "INTEGER", "DECIMAL": "REAL", "TEXT": "TEXT", "DATE": "TEXT", "BOOL": "INTEGER"}
REF = {"zone_id": "DIM_ZONE", "week_id": "DIM_WEEK", "channel_id": "DIM_CHANNEL", "outlet_id": "DIM_OUTLET"}

ddl = []
for name, (_, _, cols) in T.items():
    defs, pk, fks = [], [], []
    for key, attr, typ, _, _ in cols:
        col = re.sub(r"[^a-z0-9_]", "_", attr.split(" (")[0].split(",")[0])
        defs.append(f"{col} {TYPES[typ]}")
        if key.startswith("PK"):
            pk.append(col)
        if "FK" in key:
            fks.append(f"FOREIGN KEY({attr}) REFERENCES {REF[attr]}({attr})")
    ddl.append(f"CREATE TABLE {name} ({', '.join(defs + ['PRIMARY KEY(' + ', '.join(pk) + ')'] + fks)});")

con = sqlite3.connect(":memory:")
con.executescript("\n".join(ddl))

problems = 0
for name in T:
    for row in con.execute(f"PRAGMA foreign_key_list({name})"):
        ref, frm, to = row[2], row[3], row[4]
        ref_pk = [c[1] for c in con.execute(f"PRAGMA table_info({ref})") if c[5] > 0]
        ok = ref_pk == [to]
        problems += not ok
        print(f"{name}.{frm} -> {ref}.{to}: {'OK' if ok else 'NOT A PRIMARY KEY'}")

drawn = {(p, c) for p, c, kind in RELS if kind == "1N"}
keys = {(r[2], n) for n in T for r in con.execute(f"PRAGMA foreign_key_list({n})")}
missing, extra = keys - drawn, drawn - keys
print(f"tables: {len(T)}  foreign keys: {len(keys)}  problems: {problems}")
print(f"foreign keys without a line: {sorted(missing) or 'none'}  lines without a foreign key: {sorted(extra) or 'none'}")
sys.exit(1 if problems or missing or extra else 0)
