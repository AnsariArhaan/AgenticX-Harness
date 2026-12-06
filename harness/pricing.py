import json
import os
import re

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prices.json")
PROVIDER_PREFIXES = ("openai/", "anthropic/", "google/", "deepseek/", "nvidia/")


def load(path=PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["models"]


def _canon(x):
    return re.sub(r"[.\-]", "-", x.lower())


def _candidates(model):
    m = model.strip().lower()
    free_suffix = m.endswith(":free")
    if free_suffix:
        m = m[: -len(":free")]
    out = [m]
    for p in PROVIDER_PREFIXES:
        if m.startswith(p):
            out.append(m[len(p):])
    return out, free_suffix


def lookup(model, table=None):
    """Return a price entry dict for the model, or None when the price is unknown.

    Models ending in :free are never billed. They get billing "free" and, when
    the base model is in the table, its rates as a notional reference.
    """
    table = table if table is not None else load()
    exact = table.get(model.strip())
    if exact:
        return dict(exact)
    cands, free_suffix = _candidates(model)
    canon = {_canon(k): k for k in table}
    for c in cands:
        key = c if c in table else canon.get(_canon(c))
        if key:
            e = dict(table[key])
            if free_suffix:
                e["billing"] = "free_tier_notional"
            return e
    if free_suffix:
        return {"provider": "openrouter", "input_per_1m": None, "output_per_1m": None, "billing": "free_unpriced"}
    return None


def compute(model, tokens_in, tokens_out, table=None):
    """Return (cost_usd or None, label). None means the cost is unknown."""
    e = lookup(model, table)
    if e is None:
        return None, "price unknown for this model (not in harness/prices.json)"
    if e["billing"] == "local":
        return 0.0, "local model, $0"
    if e["input_per_1m"] is None:
        return None, "free model, no reference price in harness/prices.json"
    cost = tokens_in * e["input_per_1m"] / 1e6 + tokens_out * e["output_per_1m"] / 1e6
    if e["billing"] == "free_tier_notional":
        return cost, "notional (free to run; real bill $0). Rates $%s in / $%s out per 1M" % (e["input_per_1m"], e["output_per_1m"])
    return cost, "paid rates $%s in / $%s out per 1M (retrieved %s)" % (e["input_per_1m"], e["output_per_1m"], e.get("retrieved", "?"))
