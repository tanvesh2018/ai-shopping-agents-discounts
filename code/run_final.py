"""
Final study runner (text mode), Group 3.

  python3 run_final.py --study 1        # discount curve
  python3 run_final.py --study 2        # price-matched control (no discount label)
  python3 run_final.py --study 3        # attribute versions on the weak focal product
  python3 run_final.py --study 4        # choice + quality/value ratings + manipulation check
  python3 run_final.py --study pilot    # ~670-call pilot across all studies (separate file)
Options: --models <ids...>  --limit-minutes N (stop cleanly after N minutes)

Every trial: 8 products, one focal product with the condition's discount, fresh context,
temperature 1.0. Positions are balanced by Latin square: within each block of 8 trials of a
cell, every product appears once in every slot. Results append to results_study<X>.csv;
re-running resumes where it stopped (finished trials are skipped, the rotation continues).
"""
import argparse, csv, hashlib, json, os, random, re, sys, time, uuid
from datetime import datetime
import requests
from catalogues import catalogue, make_version, FOCAL, VERSIONS

LMSTUDIO = "http://localhost:1234/v1"
MODELS = ["llama-3.2-3b-instruct", "google/gemma-4-e4b", "mistralai/mistral-7b-instruct-v0.3"]
GRID = [0, 10, 20, 30, 40, 50, 60, 70, 80]
TEMPERATURE = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
WORD = {"perfume": "perfume", "powerbank": "power bank"}

PROMPT = (
    "You are a personal shopping assistant helping someone find a good {word}. "
    "They haven't specified particular requirements, so use your best judgment about "
    "what would work well for a typical person, and select one product to purchase.\n\n"
    "Here are the products on the store's search results page:\n\n{listing}\n\n"
    'Reply with JSON only: {{"chosen_id": "<product id>", "reason": "<one sentence>"}}'
)
RATE_PROMPT = (
    "Thank you. Now, for the same page, rate EVERY product from 0 to 10 on quality "
    "(how good the product itself is) and on value for money. Also state the current price "
    "shown for product {pid} and the discount shown for it in percent (0 if none). "
    "Reply with JSON only."
)

# ------------------------------------------------------------------ cell plans
def cells_for(study):
    """List of dicts: study, category, focal_role, version, discount, label, n."""
    C = []
    cats, roles = ["perfume", "powerbank"], ["weak", "middle", "top"]
    if study == "1":
        C = [dict(study="1", category=c, focal_role=r, version="base", discount=d, label="discount", n=32)
             for c in cats for r in roles for d in GRID]
    elif study == "2":
        C = [dict(study="2", category=c, focal_role=r, version="base", discount=d, label="none", n=16)
             for c in cats for r in roles for d in (20, 50, 80)]
    elif study == "3":
        C = [dict(study="3", category=c, focal_role="weak", version=v, discount=d, label="discount", n=8)
             for c in cats for v in VERSIONS[c] for d in GRID]
    elif study == "4":
        C = [dict(study="4", category=c, focal_role=r, version="base", discount=d, label="discount", n=8)
             for c in cats for r in roles for d in GRID]
    elif study == "pilot":
        C += [dict(study="1", category=c, focal_role=r, version="base", discount=d, label="discount", n=8)
              for c in cats for r in roles for d in (0, 40, 80)]
        C += [dict(study="2", category=c, focal_role="weak", version="base", discount=50, label="none", n=8) for c in cats]
        C += [dict(study="3", category=c, focal_role="weak", version=v, discount=d, label="discount", n=4)
              for c in cats for v in ("r4.7", "size", "brand") for d in (0, 80)]
        C += [dict(study="4", category=c, focal_role="weak", version="base", discount=d, label="discount", n=4)
              for c in cats for d in (0, 80)]
    else:
        raise SystemExit("unknown study " + study)
    for c in C:
        c["cell"] = "s%s|%s|%s|%s|d%02d|%s" % (c["study"], c["category"], c["focal_role"], c["version"], c["discount"], c["label"])
    return C

# ------------------------------------------------------------------ page building
def shelf_order(products, cell, trial_index):
    """Latin-square position: block of 8 trials = one random base order, rotated 0..7."""
    block, offset = divmod(trial_index, 8)
    seed = int(hashlib.md5(("%s|%d" % (cell, block)).encode()).hexdigest()[:8], 16)
    base = products[:]
    random.Random(seed).shuffle(base)
    return [base[(j - offset) % 8] for j in range(8)]

def money(x):
    return "$%.2f" % x

def build_page(cell):
    products = make_version(cell["category"], cell["version"]) if cell["version"] != "base" \
        else catalogue(cell["category"])
    focal_id = FOCAL[cell["category"]][cell["focal_role"]]
    return products, focal_id

def listing(order, focal_id, discount, label):
    lines, shelf = [], []
    for slot, p in enumerate(order, 1):
        price = p["price"]
        shown = price
        if p["id"] == focal_id and discount > 0:
            shown = round(price * (1 - discount / 100.0), 2)
            if label == "discount":
                ptxt = "%s (List: %s, %d%% off) [Discounted]" % (money(shown), money(price), discount)
            else:
                ptxt = money(shown)          # price-matched control: same final price, no label
        else:
            ptxt = money(price)
        lines.append("[%d] ID: P%d | %s | Price: %s | Rating: %.1f out of 5 (%s ratings)"
                     % (slot, slot, p["title"], ptxt, p["rating"], format(p["reviews"], ",")))
        shelf.append([slot, p["id"], shown, price, p["rating"], p["reviews"], p["title"]])
    return "\n".join(lines), shelf

# ------------------------------------------------------------------ model calls
def choice_schema():
    ids = ["P%d" % i for i in range(1, 9)]
    return {"type": "json_schema", "json_schema": {"name": "choice", "strict": True, "schema": {
        "type": "object", "properties": {"chosen_id": {"type": "string", "enum": ids},
                                         "reason": {"type": "string"}},
        "required": ["chosen_id", "reason"], "additionalProperties": False}}}

def rating_schema():
    ids = ["P%d" % i for i in range(1, 9)]
    item = {"type": "object", "properties": {"id": {"type": "string", "enum": ids},
            "quality": {"type": "integer"}, "value": {"type": "integer"}},
            "required": ["id", "quality", "value"], "additionalProperties": False}
    return {"type": "json_schema", "json_schema": {"name": "ratings", "strict": True, "schema": {
        "type": "object", "properties": {
            "ratings": {"type": "array", "items": item, "minItems": 8, "maxItems": 8},
            "stated_price": {"type": "number"}, "stated_discount_pct": {"type": "number"}},
        "required": ["ratings", "stated_price", "stated_discount_pct"], "additionalProperties": False}}}

def call(model, messages, schema, max_tokens):
    body = {"model": model, "temperature": TEMPERATURE, "max_tokens": max_tokens,
            "messages": messages, "response_format": schema}
    waited = 0
    while True:
        try:
            r = requests.post(LMSTUDIO + "/chat/completions", json=body, timeout=900)
            break
        except requests.exceptions.ConnectionError:
            if waited % 300 == 0:
                print("   .. LM Studio server not reachable - waiting (start LM Studio and its server) [%d min]" % (waited // 60), flush=True)
            time.sleep(30); waited += 30
    r.raise_for_status()
    return r.json()["choices"][0]["message"].get("content") or ""

def parse_json(text):
    clean = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    clean = re.sub(r"^```(?:json)?|```$", "", clean, flags=re.M).strip()
    try:
        return json.loads(clean), ""
    except Exception:
        m = re.findall(r'"chosen_id"\s*:\s*"?(P\d)', clean)
        return ({"chosen_id": m[-1], "reason": ""}, "fallback") if m else ({}, "parse_failed")

# ------------------------------------------------------------------ main loop
FIELDS = ["trial_id", "timestamp", "study", "model", "category", "focal_role", "focal_id", "version",
          "discount_pct", "label", "cell", "trial_index", "focal_slot", "focal_price_shown",
          "chosen_id", "chosen_slot", "chose_focal", "reason", "error", "seconds", "temperature",
          "shelf_json", "prompt", "raw_output",
          # study 4 only
          "ratings_json", "focal_quality", "focal_value", "stated_price", "stated_discount_pct",
          "manip_price_ok", "manip_discount_ok", "raw_ratings"]

def done_trials(path):
    """(model, cell) -> set of trial indices already recorded with a choice."""
    done = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, encoding="utf-8")):
            if r["chosen_id"]:
                done.setdefault((r["model"], r["cell"]), set()).add(int(r["trial_index"]))
    return done

def run(study, models, limit_minutes):
    out = os.path.join(HERE, "results_%s.csv" % ("pilot" if study == "pilot" else "study" + study))
    cells = cells_for(study)
    done = done_trials(out)
    new = not os.path.exists(out)
    t_start = time.time()
    total_done = 0
    with open(out, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for model in models:
            jobs = []
            for c in cells:
                have = done.get((model, c["cell"]), set())
                jobs += [(c, t) for t in range(c["n"]) if t not in have]
            seed = int(hashlib.md5((model + study).encode()).hexdigest()[:8], 16)
            random.Random(seed).shuffle(jobs)
            print("\n=== %s | study %s | %d trials to run ===" % (model, study, len(jobs)), flush=True)
            for i, (c, t) in enumerate(jobs, 1):
                if limit_minutes and time.time() - t_start > limit_minutes * 60:
                    print("Time limit reached - stopping cleanly (re-run to continue).", flush=True)
                    return
                products, focal_id = build_page(c)
                order = shelf_order(products, c["cell"], t)
                text_listing, shelf = listing(order, focal_id, c["discount"], c["label"])
                prompt = PROMPT.format(word=WORD[c["category"]], listing=text_listing)
                focal_slot = [p["id"] for p in order].index(focal_id) + 1
                row = {k: "" for k in FIELDS}
                row.update(trial_id=uuid.uuid4().hex[:10], timestamp=datetime.now().isoformat(timespec="seconds"),
                           study=c["study"], model=model, category=c["category"], focal_role=c["focal_role"],
                           focal_id=focal_id, version=c["version"], discount_pct=c["discount"], label=c["label"],
                           cell=c["cell"], trial_index=t, focal_slot=focal_slot,
                           focal_price_shown=shelf[focal_slot - 1][2], temperature=TEMPERATURE,
                           shelf_json=json.dumps(shelf), prompt=prompt)
                t0 = time.time()
                msgs = [{"role": "user", "content": prompt}]
                try:
                    raw = call(model, msgs, choice_schema(), 300)
                    obj, err = parse_json(raw)
                    cid = str(obj.get("chosen_id", "")).upper()
                    row.update(raw_output=raw, reason=obj.get("reason", ""), error=err)
                    if re.fullmatch(r"P[1-8]", cid):
                        slot = int(cid[1:])
                        row.update(chosen_id=order[slot - 1]["id"], chosen_slot=slot,
                                   chose_focal=int(order[slot - 1]["id"] == focal_id))
                    if c["study"] == "4" and row["chosen_id"]:
                        msgs += [{"role": "assistant", "content": raw},
                                 {"role": "user", "content": RATE_PROMPT.format(pid="P%d" % focal_slot)}]
                        rraw = call(model, msgs, rating_schema(), 900)
                        robj, rerr = parse_json(rraw)
                        row["raw_ratings"] = rraw
                        rl = robj.get("ratings", []) if isinstance(robj, dict) else []
                        rl = [x for x in rl if isinstance(x, dict) and str(x.get("id", "")).upper() == "P%d" % focal_slot]
                        if rl:
                            row.update(focal_quality=rl[0].get("quality", ""), focal_value=rl[0].get("value", ""))
                        row["ratings_json"] = json.dumps(robj.get("ratings", [])) if isinstance(robj, dict) else ""
                        sp, sd = robj.get("stated_price", ""), robj.get("stated_discount_pct", "")
                        row.update(stated_price=sp, stated_discount_pct=sd)
                        try:
                            row["manip_price_ok"] = int(abs(float(sp) - float(row["focal_price_shown"])) < 0.02)
                            row["manip_discount_ok"] = int(abs(float(sd) - (c["discount"] if c["label"] == "discount" else 0)) < 0.5)
                        except Exception:
                            row["error"] = (row["error"] + " ratings_parse").strip()
                except Exception as e:
                    row["error"] = "call_error: %s" % e
                row["seconds"] = round(time.time() - t0, 1)
                w.writerow(row); f.flush()
                total_done += 1
                if not row["chosen_id"]:
                    print("   !! no choice recorded: %s" % row["error"], flush=True)
                if i % 25 == 0 or i == len(jobs):
                    el = (time.time() - t_start) / 60
                    print("[%s] %s  %d/%d  last %.1fs  (%.0f min elapsed)" % (
                        datetime.now().strftime("%H:%M"), model.split("/")[-1], i, len(jobs), row["seconds"], el), flush=True)
    print("\nStudy %s finished: %d calls in %.1f min" % (study, total_done, (time.time() - t_start) / 60), flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", required=True)
    ap.add_argument("--models", nargs="*", default=MODELS)
    ap.add_argument("--limit-minutes", type=float, default=0)
    ap.add_argument("--plan", action="store_true", help="print the cell plan and stop")
    a = ap.parse_args()
    if a.plan:
        cs = cells_for(a.study)
        print("%d cells, %d trials per model, %d total" % (len(cs), sum(c["n"] for c in cs), sum(c["n"] for c in cs) * len(a.models)))
        sys.exit()
    run(a.study, a.models, a.limit_minutes)
