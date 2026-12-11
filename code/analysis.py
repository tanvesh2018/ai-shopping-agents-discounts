"""
Reproduces the main results of "Do AI Shopping Agents Fall for Discounts?" (Group 3).

Input : results_study1.csv ... results_study4.csv (written by run_final.py), in the same folder.
Output: printed tables + results_by_cell.csv (one row per model x study cell).
Needs : pip install pandas numpy scipy statsmodels

Statistics used
  - Each trial is Bernoulli (chose the focal product or not): share = mean, variance = p(1-p),
    SE = sqrt(p(1-p)/n), 95% Wilson interval (Central Limit Theorem).
  - Logistic regression with focal-product and page-position fixed effects, estimated with
    Firth's penalised likelihood (some cells are at 0%), reported as odds ratios (OR).
"""
import csv, glob, os, sys
import numpy as np, pandas as pd, patsy
from scipy import stats
from statsmodels.stats.proportion import proportion_confint

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = HERE
MODEL = lambda s: "Llama" if "llama" in s else "Gemma" if "gemma" in s else "Mistral"


RESULTS = os.path.join(HERE, "..", "results")
RAW_ZIP = os.path.join(RESULTS, "raw_results.zip")


def load():
    """Use results_study*.csv next to this script (after a fresh run);
    otherwise read them straight from results/raw_results.zip in the repo."""
    global OUT_DIR
    frames = []
    files = sorted(glob.glob(os.path.join(HERE, "results_study*.csv")))
    if files:
        OUT_DIR = HERE
        for f in files:
            frames.append(pd.read_csv(f, dtype=str, engine="python"))
    else:
        import zipfile
        OUT_DIR = RESULTS
        with zipfile.ZipFile(RAW_ZIP) as z:
            for n in sorted(x for x in z.namelist() if os.path.basename(x).startswith("results_study")):
                with z.open(n) as fh:
                    frames.append(pd.read_csv(fh, dtype=str, engine="python"))
    d = pd.concat(frames)
    d = d[d.chosen_id.notna() & (d.chosen_id != "")].copy()
    d["y"] = d.chose_focal.astype(int)
    d["disc"] = d.discount_pct.astype(int)
    d["m"] = d.model.map(MODEL)
    d["slot"] = d.focal_slot.astype(int)
    return d


def firth(formula, data, maxit=100):
    """Firth-penalised logistic regression; returns a table of coef, se, p (Wald)."""
    y, X = patsy.dmatrices(formula, data, return_type="dataframe")
    names, y, X = X.columns, y.values.ravel(), X.values
    b = np.zeros(X.shape[1])

    def pll(b):
        p = 1 / (1 + np.exp(-X @ b)); w = p * (1 - p)
        return np.sum(y * np.log(p + 1e-300) + (1 - y) * np.log(1 - p + 1e-300)) + \
            0.5 * np.linalg.slogdet(X.T @ (X * w[:, None]))[1]
    for _ in range(maxit):
        p = 1 / (1 + np.exp(-X @ b)); w = p * (1 - p)
        info_inv = np.linalg.inv(X.T @ (X * w[:, None]))
        xs = X * np.sqrt(w)[:, None]
        h = np.einsum("ij,jk,ik->i", xs, info_inv, xs)
        step = info_inv @ (X.T @ (y - p + h * (0.5 - p)))
        s, base = 1.0, pll(b)
        while pll(b + s * step) < base - 1e-12 and s > 1e-4:
            s /= 2
        b = b + s * step
        if np.max(np.abs(s * step)) < 1e-8:
            break
    p = 1 / (1 + np.exp(-X @ b)); w = p * (1 - p)
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ (X * w[:, None]))))
    return pd.DataFrame({"coef": b, "se": se, "p": 2 * stats.norm.sf(np.abs(b / se))}, index=names)


def share_table(x, by):
    rows = []
    for key, g in x.groupby(by):
        k, n = int(g.y.sum()), len(g)
        p = k / n; lo, hi = proportion_confint(k, n, method="wilson")
        rows.append(dict(zip(by, key if isinstance(key, tuple) else (key,)),
                         n=n, share=round(100 * p, 1), variance=round(p * (1 - p), 3),
                         se_pp=round(100 * np.sqrt(p * (1 - p) / n), 1),
                         ci_low=round(100 * lo, 1), ci_high=round(100 * hi, 1)))
    return pd.DataFrame(rows)


def main():
    d = load()
    print("Trials with a recorded choice:", len(d))
    s1 = d[d.study == "1"].copy()
    s1["any"] = (s1.disc > 0).astype(int); s1["dd"] = s1.disc / 10; s1["dd2"] = s1.dd ** 2

    print("\n== Study 1: discount curve (share choosing the focal product, %) ==")
    print(s1.groupby(["m", "disc"]).y.mean().mul(100).round(1).unstack())

    print("\n== H1/H2: any-discount effect and curvature (Firth logit, product + position FE) ==")
    for m in ["Llama", "Mistral", "Gemma"]:
        r = firth("y ~ any + dd + dd2 + C(focal_id) + C(slot)", s1[s1.m == m])
        print("%-8s any discount OR %.1f (p=%.3g) | squared term %.3f (p=%.3g)"
              % (m, np.exp(r.loc["any", "coef"]), r.loc["any", "p"], r.loc["dd2", "coef"], r.loc["dd2", "p"]))

    print("\n== H4: discount x category (power bank vs perfume) ==")
    s1["pb"] = (s1.category == "powerbank").astype(int); s1["anyXpb"] = s1["any"] * s1.pb
    r = firth("y ~ any + pb + anyXpb + dd + dd2 + C(m) + C(focal_role) + C(slot)", s1)
    print("interaction coef %.3f (p=%.3g)" % (r.loc["anyXpb", "coef"], r.loc["anyXpb", "p"]))

    print("\n== RQ1: label vs same price without label (Study 1 vs Study 2) ==")
    s2 = d[d.study.isin(["1", "2"]) & d.disc.isin([20, 50, 80])].copy()
    s2["lab"] = (s2.label == "discount").astype(int)
    for m in ["Llama", "Mistral", "Gemma"]:
        r = firth("y ~ lab + C(disc) + C(focal_id) + C(slot)", s2[s2.m == m])
        print("%-8s label OR %.1f (p=%.3g)" % (m, np.exp(r.loc["lab", "coef"]), r.loc["lab", "p"]))

    print("\n== H3: rating among discounted trials (weak focal product) ==")
    w = d[((d.study == "1") & (d.focal_role == "weak")) | ((d.study == "3") & d.version.str.match(r"^r4\.\d$"))].copy()
    w["rating"] = w.version.map(lambda v: 4.1 if v == "base" else float(v[1:]))
    w = w[w.disc > 0]
    r = firth("y ~ rating + C(disc) + C(m) + C(category) + C(slot)", w)
    print("OR per +0.1 star: %.2f (p=%.3g)" % (np.exp(0.1 * r.loc["rating", "coef"]), r.loc["rating", "p"]))
    print(w.groupby(["m", "rating"]).y.mean().mul(100).round(1).unstack())

    print("\n== Study 4: quality and value ratings of the focal product ==")
    s4 = d[d.study == "4"].copy()
    s4["q"] = pd.to_numeric(s4.focal_quality, errors="coerce"); s4["v"] = pd.to_numeric(s4.focal_value, errors="coerce")
    print(s4.groupby(["m", "disc"])[["q", "v"]].mean().round(2).unstack(0))
    print("Manipulation check (% correct):")
    print(s4.groupby("m")[["manip_price_ok", "manip_discount_ok"]].apply(lambda g: (g == "1").mean().mul(100).round(0)))

    print("\n== CLT worked numbers (Study 1, pooled) ==")
    print(share_table(s1[s1.disc.isin([0, 40, 80])], ["m", "disc"]).to_string(index=False))

    cells = share_table(d, ["study", "m", "category", "focal_role", "version", "label", "disc"])
    cells.to_csv(os.path.join(OUT_DIR, "results_by_cell.csv"), index=False)
    print("\nSaved results_by_cell.csv (%d cells)" % len(cells))


if __name__ == "__main__":
    main()
