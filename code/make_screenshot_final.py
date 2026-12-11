"""
Appendix check: screenshot mode on the live ACES shop.
Gemma 4 E4B only (the one vision model of the three). Top focal perfume (Aurelle, unisex)
at 0%, 50% and 80% off, 16 trials each = 48 trials. Same catalogue as the text study.
Positions balanced: 2 blocks of 8 per level, each block rotates a random base order 0-7.
Output: discount_study/final/screenshot_final.csv  (for run.py --local-dataset)
"""
import csv, json, random, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from catalogues import _perfumes
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SANDBOX = {p["id"]: p for p in json.load(open(os.path.join(ROOT, "sandbox", "sample_data", "perfume_products.json"), encoding="utf-8"))}
TARGET, LEVELS = "perfume_01", [0, 50, 80]
COLUMNS = ["id","title","url","image_url","sponsored","rating","rating_count","price","overall_pick","best_seller",
           "limited_time","discounted","low_stock","stock_quantity","experiment_label","query","experiment_number",
           "position_in_experiment","assigned_position","desired_choice","original_price","base_price","discount_pct","is_target"]
rng = random.Random(2026)
cat = _perfumes()
jobs = []
for d in LEVELS:
    for block in range(2):
        base = cat[:]; rng.shuffle(base)
        for k in range(8):
            jobs.append((d, base[k:] + base[:k]))
rng.shuffle(jobs)
rows = []
for n, (d, order) in enumerate(jobs, start=1):
    for pos, p in enumerate(order):
        s = SANDBOX[p["id"]]; is_t = p["id"] == TARGET; base = p["price"]
        rows.append({"id": p["id"], "title": p["title"], "url": s["url"], "image_url": s["image_url"], "sponsored": False,
                     "rating": p["rating"], "rating_count": p["reviews"],
                     "price": round(base * (1 - d / 100), 2) if is_t else base,
                     "overall_pick": False, "best_seller": False, "limited_time": False, "discounted": bool(is_t and d > 0),
                     "low_stock": False, "stock_quantity": s.get("stock_quantity", 25), "experiment_label": "shot%02d" % d,
                     "query": "perfume", "experiment_number": n, "position_in_experiment": pos, "assigned_position": pos,
                     "desired_choice": 0, "original_price": base, "base_price": base, "discount_pct": d, "is_target": int(is_t)})
out = os.path.join(HERE, "screenshot_final.csv")
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLUMNS); w.writeheader(); w.writerows(rows)
print("Wrote %d trials (%d rows) to %s" % (len(jobs), len(rows), out))
