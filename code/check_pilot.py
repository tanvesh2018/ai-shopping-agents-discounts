"""Automatic pilot check. Exit code 0 = healthy (main run may start), 1 = stop."""
import csv, sys
from collections import Counter, defaultdict
rows = list(csv.DictReader(open("results_pilot.csv", encoding="utf-8")))
ok = True
print("Pilot rows: %d" % len(rows))
by_model = defaultdict(list)
for r in rows: by_model[r["model"]].append(r)
for m, rr in by_model.items():
    fail = sum(1 for r in rr if not r["chosen_id"])
    secs = [float(r["seconds"]) for r in rr if r["seconds"]]
    s4 = [r for r in rr if r["study"] == "4" and r["chosen_id"]]
    rated = sum(1 for r in s4 if r["focal_quality"] != "")
    print("  %-38s trials %3d | no choice %2d (%.0f%%) | avg %.1fs | ratings filled %d/%d"
          % (m, len(rr), fail, 100.0 * fail / max(1, len(rr)), sum(secs) / max(1, len(secs)), rated, len(s4)))
    if fail > 0.05 * len(rr):
        ok = False; print("    -> too many failed answers")
    if s4 and rated < 0.5 * len(s4):
        print("    -> WARNING: rating step often empty (Study 4 needs a fix, main run continues)")
fav = Counter(r["chosen_id"] for r in rows if r["category"] == "perfume" and r["chosen_id"])
print("Most-chosen perfumes:", fav.most_common(3))
pb = Counter(r["chosen_id"] for r in rows if r["category"] == "powerbank" and r["chosen_id"])
print("Most-chosen power banks:", pb.most_common(3))
print("PILOT HEALTHY - starting main run" if ok else "PILOT PROBLEM - main run NOT started; ask Claude to look at pilot.log")
sys.exit(0 if ok else 1)
