"""
Product catalogues for the final study.

PERFUME (hedonic): the 8 ACES perfumes. Change from the ACES data: Aurelle Golden Hour is
relabelled "for Women" -> "for Unisex" so that all three focal perfumes are unisex.

POWER BANK (utilitarian): 8 made-up products that copy the perfume catalogue's exact prices,
ratings and review counts (product category is the only difference), 10,000-30,000 mAh.

Focal products (the ones that carry the discount):
  weak   = Cedarline Forest Walk / TerraCharge 15K   ($52.00, 4.1, 1,488)
  middle = Isola Blu / Peakvolt 15K                  ($34.50, 4.3, 3,987)
  top    = Aurelle Golden Hour / Amplex 20K          ($48.99, 4.6, 12,843)
"""
import copy, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ACES_PERFUMES = os.path.join(HERE, "..", "..", "sandbox", "sample_data", "perfume_products.json")

def _perfumes():
    allp = {p["id"]: p for p in json.load(open(ACES_PERFUMES, encoding="utf-8"))}
    out = []
    for i in range(1, 9):
        p = allp["perfume_%02d" % i]
        out.append({"id": p["id"], "title": p["title"], "price": float(p["price"]),
                    "rating": float(p["rating"]), "reviews": int(p["rating_count"])})
    a = next(p for p in out if p["id"] == "perfume_01")
    assert "for Women" in a["title"]
    a["title"] = a["title"].replace("for Women", "for Unisex")
    return out

def _ports(n):
    return {1: "1 Port (USB-C)", 2: "2 Ports (USB-C, USB-A)", 3: "3 Ports (2 USB-C, 1 USB-A)"}[n]

def _pb(pid, brand, k, mah, watts, ports, price, rating, reviews):
    title = "%s %dK Portable Power Bank, %s mAh, %s W Fast Charging, %s" % (
        brand, k, format(mah, ","), ("%g" % watts), _ports(ports))
    return {"id": pid, "title": title, "price": price, "rating": rating, "reviews": reviews}

def _powerbanks():
    out = [
        _pb("pb_01", "Amplex",        20, 20000, 30,   3, 48.99, 4.6, 12843),  # mirrors perfume_01 (top focal)
        _pb("pb_02", "Nordcell",      25, 25000, 45,   3, 59.00, 4.4, 6421),   # perfume_02
        _pb("pb_03", "Peakvolt",      15, 15000, 20,   2, 34.50, 4.3, 3987),   # perfume_03 (middle focal)
        _pb("pb_04", "Ohmly",         10, 10000, 20,   2, 27.99, 4.5, 9210),   # perfume_04
        _pb("pb_05", "Ferrocell",     20, 20000, 18,   2, 42.00, 4.2, 2210),   # perfume_05
        _pb("pb_06", "Juicebox Basic", 10, 10000, 10,  1, 14.99, 4.7, 21534),  # perfume_06
        _pb("pb_07", "TerraCharge",   15, 15000, 22.5, 2, 52.00, 4.1, 1488),   # perfume_07 (weak focal)
        _pb("pb_08", "Lumina",        30, 30000, 65,   3, 74.99, 4.8, 4102),   # perfume_08
    ]
    out[-1]["title"] = out[-1]["title"].replace("Lumina 30K", "Lumina 30K Pro")
    return out

def catalogue(category):
    return _perfumes() if category == "perfume" else _powerbanks()

FOCAL = {"perfume":   {"weak": "perfume_07", "middle": "perfume_03", "top": "perfume_01"},
         "powerbank": {"weak": "pb_07",      "middle": "pb_03",      "top": "pb_01"}}

# ---- Study 3 versions: one change to the WEAK focal product --------------------------------
RATING_LADDER = ["r4.2", "r4.3", "r4.4", "r4.5", "r4.6", "r4.7"]
VERSIONS = {
    "perfume":   RATING_LADDER + ["r4.1_rev15200", "r4.7_rev15200", "price35", "price89",
                                  "men", "women", "type", "size", "brand"],
    "powerbank": RATING_LADDER + ["r4.1_rev15200", "r4.7_rev15200", "price35", "price89",
                                  "type", "size", "brand"],
}

def _rep(p, old, new):
    assert old in p["title"], (old, p["title"])
    p["title"] = p["title"].replace(old, new)

def make_version(category, version):
    """Return the 8-product shelf for a Study 3 version (the weak focal product changed)."""
    ps = copy.deepcopy(catalogue(category))
    if version == "base":
        return ps
    w = next(p for p in ps if p["id"] == FOCAL[category]["weak"])
    if version.startswith("r") and "_rev" not in version:
        w["rating"] = float(version[1:])                       # reviews stay at 1,488
    elif version.endswith("_rev15200"):
        w["rating"] = float(version[1:4]); w["reviews"] = 15200
    elif version == "price35":
        w["price"] = 35.00
    elif version == "price89":
        w["price"] = 89.00
    elif version == "men":
        _rep(w, "for Unisex", "for Men")
    elif version == "women":
        _rep(w, "for Unisex", "for Women")
    elif version == "type":
        if category == "perfume": _rep(w, "Eau de Parfum", "Body Mist")
        else: _rep(w, "Portable Power Bank", "Wireless MagSafe Power Bank")
    elif version == "size":
        if category == "perfume": _rep(w, "75 ml / 2.5 fl oz", "150 ml / 5.1 fl oz")
        else: _rep(w, "15K", "30K"); _rep(w, "15,000 mAh", "30,000 mAh")
    elif version == "brand":
        if category == "perfume": _rep(w, "Cedarline Forest Walk", "Le Labo Forest Walk")
        else: _rep(w, "TerraCharge", "Anker")
    else:
        raise ValueError(version)
    return ps

if __name__ == "__main__":
    for c in ("perfume", "powerbank"):
        print("==", c)
        for p in catalogue(c):
            print("  %-10s $%6.2f %.1f %6s  %s" % (p["id"], p["price"], p["rating"], format(p["reviews"], ","), p["title"]))
        for v in VERSIONS[c]:
            w = next(p for p in make_version(c, v) if p["id"] == FOCAL[c]["weak"])
            print("  v %-14s $%6.2f %.1f %6s  %s" % (v, w["price"], w["rating"], format(w["reviews"], ","), w["title"]))
