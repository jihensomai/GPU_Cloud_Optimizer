"""Chargement des données (CSV, Excel, JSON) et calculs géographiques."""
import copy
import io
import json
import math
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TABLES = ["gpu_types", "sites", "equipes", "projets", "jobs", "datasets", "reseau_noeuds", "reseau_arcs", "tarifs", "maintenance",
          "liens_replication"]


def dist_m(a, b):
    """Distance orthodromique en mètres entre deux objets possédant lat / lon."""
    r = 6371000.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def load_folder(folder=DATA_DIR):
    folder = Path(folder)
    d = {t: pd.read_csv(folder / f"{t}.csv") for t in TABLES}
    d["params"] = json.loads((folder / "parametres.json").read_text(encoding="utf-8"))
    return d


def _set_params(p, df):
    for _, row in df.iterrows():
        parts = str(row["cle"]).split(".")
        tgt = p
        for k in parts[:-1]:
            tgt = tgt.setdefault(k, {})
        v = row["valeur"]
        try:
            v = float(v)
        except (TypeError, ValueError):
            pass
        tgt[parts[-1]] = v
    return p


def load_excel(file_like, params=None):
    """Classeur Excel : une feuille par table + feuille optionnelle 'parametres' (cle, valeur)."""
    xls = pd.read_excel(file_like, sheet_name=None)
    base = load_folder()
    d = {t: xls.get(t, base[t]) for t in TABLES}
    p = copy.deepcopy(params or base["params"])
    d["params"] = _set_params(p, xls["parametres"]) if "parametres" in xls else p
    return d


def replace_table(d, name, uploaded):
    fname = getattr(uploaded, "name", str(uploaded)).lower()
    if fname.endswith(".csv"):
        d[name] = pd.read_csv(uploaded)
    elif fname.endswith((".xlsx", ".xls")):
        d[name] = pd.read_excel(uploaded)
    elif fname.endswith(".json"):
        raw = uploaded.read() if hasattr(uploaded, "read") else Path(uploaded).read_bytes()
        d[name] = pd.read_json(io.BytesIO(raw))
    else:
        raise ValueError("Format non supporté : " + fname)
    return d


def export_excel_template(d, path):
    with pd.ExcelWriter(path) as w:
        for t in TABLES:
            d[t].to_excel(w, sheet_name=t, index=False)
        rows = []
        for sec, vals in d["params"].items():
            for k, v in vals.items():
                if not isinstance(v, (list, dict)):
                    rows.append({"cle": f"{sec}.{k}", "valeur": v})
        pd.DataFrame(rows).to_excel(w, sheet_name="parametres", index=False)
