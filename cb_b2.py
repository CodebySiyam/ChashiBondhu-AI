import ast, re, sys
sys.path.insert(0, "src")
from chashibondhu.web.db import fetch_all as F
T = ["buyer_demand_requests", "harvest_matches", "harvest_forecasts"]
o = []
for r in F("SELECT table_name, column_name, data_type, is_nullable, column_default FROM information_schema.columns "
           "WHERE table_schema='public' AND table_name = ANY(%s) ORDER BY table_name, ordinal_position", (T,)):
    o.append(f"{r['table_name']}.{r['column_name']} {r['data_type']} null={r['is_nullable']} def={r['column_default']}")
for r in F("SELECT conrelid::regclass::text t, conname c, pg_get_constraintdef(oid) d FROM pg_constraint "
           "WHERE conrelid::regclass::text = ANY(%s)", (T,)):
    o.append(f"{r['t']} {r['c']}: {r['d']}")
s = open("src/chashibondhu/web/repo.py", encoding="utf8").read()
t = ast.parse(s)
k = re.compile(r"forecast|request|match|offer|expire|harvest")
o += [ast.get_source_segment(s, f) for f in t.body if isinstance(f, ast.FunctionDef) and k.search(f.name)]
open("cb-b2.txt", "w", encoding="utf8").write("\n\n".join(o))
print("ok")
