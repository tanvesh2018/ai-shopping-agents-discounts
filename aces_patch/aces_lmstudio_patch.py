"""
Small, safe edits so the ACES sandbox (github.com/mycustomai/ACES) can drive models served by LM Studio.
Run once:   python3 aces_lmstudio_patch.py /path/to/ACES   (the three lmstudio-*.yaml files must sit next to this script)
Every edit is checked first; an edit that is already there, or whose anchor is missing, is skipped and reported.
A backup of each changed file is saved as <file>.orig
"""
import os, shutil, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
HERE = os.path.dirname(os.path.abspath(__file__))

EDITS = [
    ("agent/src/core/mllm.py", "LM Studio base_url",
     "            final_api_key = api_key or config.openai_api_key",
     "            # Allow OpenAI-compatible local servers (e.g. LM Studio) via `base_url` in the YAML\n"
     "            if getattr(params, 'base_url', None):\n"
     "                openai_kwargs[\"base_url\"] = params.base_url\n\n"
     "            final_api_key = api_key or config.openai_api_key", "before"),
    ("agent/src/types.py", "configurable store port (import)",
     "from dataclasses import dataclass", "import os\nfrom dataclasses import dataclass", "replace"),
    ("agent/src/types.py", "configurable store port",
     'MOCKAMAZON = "http://127.0.0.1:5000"', "MOCKAMAZON = f\"http://127.0.0.1:{os.getenv('ACES_PORT', '5000')}\"", "replace"),
    ("experiments/server.py", "configurable server port (import)",
     "import time\n", "import os\nimport time\n", "replace"),
    ("experiments/server.py", "configurable server port",
     'port=5000,', "port=int(os.getenv(\"ACES_PORT\", \"5000\")),", "replace"),
    ("sandbox/templates/results.html", "show list price and % off for discounted items",
     '<span class="price-amount">{{ "%.2f"|format(price|float) }}</span>',
     '<span class="price-amount">{{ "%.2f"|format(price|float) }}</span>\n'
     '                    {% if product.discounted and product.original_price and product.original_price|float > price|float %}\n'
     '                    <span class="list-price-inline">List: <s>${{ "%.2f"|format(product.original_price|float) }}</s></span>\n'
     '                    <span class="pct-off-inline">({{ ((1 - price|float / product.original_price|float) * 100)|round|int }}% off)</span>\n'
     '                    {% endif %}', "replace"),
    ("sandbox/templates/results.html", "styles for list price and % off",
     "        .discounted {",
     "        .list-price-inline { color: #565959; font-size: 13px; margin-left: 6px; }\n"
     "        .pct-off-inline { color: #CC0C39; font-size: 13px; font-weight: 600; margin-left: 4px; }\n\n"
     "        .discounted {", "replace"),
    ("agent/src/logger.py", "match by price + rating + reviews when a small model misreads a title",
     "        else:\n            return\n\n        return\n",
     "        else:\n            return\n\n"
     "        # Fallback for small vision models that misread a title: match on price + rating + review count\n"
     "        attr_mask = (\n"
     "            (self.experiment_df['price'].astype(float).round(2) == round(float(selected_product.price), 2)) &\n"
     "            (self.experiment_df['rating'].astype(float) == float(selected_product.rating)) &\n"
     "            (self.experiment_df['rating_count'].astype(int) == int(selected_product.number_of_reviews))\n"
     "        )\n"
     "        if int(attr_mask.values.sum()) == 1:\n"
     "            self.experiment_df.loc[attr_mask, 'selected'] = 3\n"
     "            return\n\n"
     "        return\n", "replace"),
]
MARKERS = {"LM Studio base_url": "openai_kwargs[\"base_url\"]",
           "configurable store port (import)": None, "configurable store port": "ACES_PORT",
           "configurable server port (import)": None, "configurable server port": "ACES_PORT",
           "show list price and % off for discounted items": "list-price-inline\">List",
           "styles for list price and % off": ".pct-off-inline {",
           "match by price + rating + reviews when a small model misreads a title": "attr_mask"}

def main():
    if not os.path.exists(os.path.join(ROOT, "run.py")):
        sys.exit("This does not look like the ACES folder: %s" % ROOT)
    for rel, name, anchor, new, mode in EDITS:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            print("  SKIP  %-60s (file not found)" % name); continue
        s = open(path, encoding="utf-8").read()
        mark = MARKERS.get(name)
        if mark and mark in s:
            print("  OK    %-60s (already there)" % name); continue
        if mark is None and new in s:
            print("  OK    %-60s (already there)" % name); continue
        if s.count(anchor) != 1:
            print("  SKIP  %-60s (anchor not found once - edit by hand, see guide)" % name); continue
        if not os.path.exists(path + ".orig"):
            shutil.copy(path, path + ".orig")
        s = s.replace(anchor, new) if mode == "replace" else s.replace(anchor, new)
        open(path, "w", encoding="utf-8").write(s)
        print("  DONE  %s" % name)
    dst = os.path.join(ROOT, "config", "models")
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(HERE):
        if not (f.startswith("lmstudio-") and f.endswith(".yaml")):
            continue
        shutil.copy(os.path.join(HERE, f), os.path.join(dst, f))
        print("  DONE  copied config/models/%s" % f)
    print("\nPatch finished.")

if __name__ == "__main__":
    main()
