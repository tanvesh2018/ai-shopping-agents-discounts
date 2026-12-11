# Do AI Shopping Agents Fall for Discounts?
**Group 3 · SPJIMR · December 2026**

Code and results for a controlled experiment on how small AI shopping agents respond to discounts. Three open-weight models (Llama 3.2 3B, Mistral 7B, Gemma 4 E4B) ran locally in **LM Studio** and made **13,392 shopping decisions**. In each one, the agent saw 8 products and bought one, while we varied the discount on one product. The setup builds on the ACES sandbox ([Allouah et al., 2025](https://arxiv.org/abs/2508.02630); [github.com/mycustomai/ACES](https://github.com/mycustomai/ACES)).

## Key findings

| Finding | Evidence (Firth logistic regression, product + position fixed effects) |
|---|---|
| **Models differ** | Any discount: odds ×12.8 for Mistral, ×3.4 for Llama; no effect for Gemma |
| **The label beats the price** | Same final price, with vs without "% off": odds ×14.3 (Mistral), ×3.6 (Gemma), ×2.9 (Llama) |
| **Too cheap backfires** | Response turns down at deep discounts (Mistral, Gemma p < 0.001; Llama p = 0.04); Gemma's choice of the top product fell 94% → 44% at 80% off in screenshot mode |
| **Ratings decide** | Among discounted trials, each +0.1★ raises the odds of choice by 35% |
| Hedonic vs utilitarian | Power banks lean higher than perfume, but not significant (p = 0.14) |

## Design

| Study | What varies | Trials |
|---|---|---|
| 1. Discount curve | 2 categories (perfume, power bank) × 3 focal products (top, middle, weak) × 9 discounts (0–80%) × 3 models × 32 | 5,184 |
| 2. Price-matched control | Same low price without list price or "% off" label; 2 × 3 × 3 prices × 3 models × 16 | 864 |
| 3. Attribute versions | Weak product: rating, reviews, list price, gender label, type, size, brand (28 versions) × 9 discounts × 3 models × 8 | 6,048 |
| 4. Ratings + manipulation check | As Study 1, then quality/value ratings and the agent restates price and discount; × 8 | 1,296 |
| Screenshot check | Gemma browses the live ACES store as images; top perfume at 0/50/80% off × 16 | 48 |

- **Position balancing:** a Latin square. Every block of 8 trials rotates one random product order, so each product sits in every slot once. The focal product appeared in each of the 8 positions exactly 1,674 times.
- **Statistics:** each trial is Bernoulli, so share = average, variance = p(1−p), SE = √(p(1−p)/n). 95% Wilson intervals (Central Limit Theorem); logistic regression with Firth's method where cells are at 0%.
- Temperature 1.0, answers forced into JSON (`P1`–`P8` + a one-sentence reason), a fresh chat per trial.

## Repository layout

```
├── code/                 the experiment and the analysis
│   ├── run_final.py          runs all four studies against LM Studio (--study 1|2|3|4|pilot, --models, --plan); resumable
│   ├── catalogues.py         8 perfumes + 8 matched power banks, focal products, Study 3 versions
│   ├── check_pilot.py        health check after the pilot
│   ├── analysis.py           reproduces every number in the paper
│   ├── make_screenshot_final.py   screenshot-mode check in the ACES store
│   └── run_main.command, run_pilot.command, run_screenshot.command   Mac double-click launchers
├── aces_patch/           lets ACES drive LM Studio models (aces_lmstudio_patch.py + lmstudio-*.yaml)
├── results/
│   ├── results_by_cell.csv   share, variance, SE and 95% CI for all 1,134 cells
│   ├── screenshot_results.csv
│   └── raw_results.zip       every trial: prompt, answer, choice (Studies 1–4, pilot, screenshot)
└── paper/                the final paper (Word)
```

## Reproduce the analysis (no LM Studio needed)

```bash
pip install pandas numpy scipy statsmodels patsy
python3 code/analysis.py
```
The script reads the trials straight from `results/raw_results.zip` and prints every test in the paper.

## Re-run the experiment

1. Install [LM Studio](https://lmstudio.ai), download the three models (Q4_K_M), and switch the server on (Developer tab → Running, port 1234, Just-in-Time loading).
2. Clone [ACES](https://github.com/mycustomai/ACES). Copy everything in `code/` to `ACES/discount_study/final/`. The perfume catalogue is read from ACES's own `sandbox/sample_data/perfume_products.json`.
3. Run `python3 run_final.py --study pilot`, then double-click `run_main.command` (about 25–38 h in total on an M4 MacBook; stop and resume any time).
4. Run `python3 analysis.py` in that folder; it uses the fresh results.
5. Screenshot mode (optional): `python3 aces_patch/aces_lmstudio_patch.py /path/to/ACES`, then double-click `run_screenshot.command`.

## Reference
Allouah, A., Besbes, O., Figueroa, J. D., Kanoria, Y., & Kumar, A. (2025). *What is your AI agent buying? Evaluation, implications and emerging questions for agentic e-commerce* (arXiv:2508.02630).
