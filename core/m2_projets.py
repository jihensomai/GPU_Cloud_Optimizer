"""Module 2 - Sélection des projets IA de la semaine (PLNE).

Variables binaires : projet retenu ou non, sous les capacités par classe de mémoire
et de souveraineté issues du module 1.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import jobs_enrichis


def solve(d, scen, r1):
    p = d["params"]["m2"]
    P = d["projets"].set_index("id")
    J = jobs_enrichis(d, scen)
    pools = r1["pools"]
    cap = lambda mask: p["marge_capacite"] * pools.loc[mask, "capacite_A100eq_h"].sum()
    cap_tot, cap80, cap48 = cap(pools.gpus >= 0), cap(pools.memoire_GB >= 80), cap(pools.memoire_GB >= 48)
    cap_souv = cap(pools.souverain == 1)
    cap_souv80 = cap((pools.souverain == 1) & (pools.memoire_GB >= 80))
    H = J.groupby("projet").heures_A100eq.sum()
    h80 = J[J.memoire_GB > 48].groupby("projet").heures_A100eq.sum().reindex(P.index, fill_value=0)
    h48 = J[J.memoire_GB > 24].groupby("projet").heures_A100eq.sum().reindex(P.index, fill_value=0)
    # plus gros job de chaque projet : il doit tenir sur au moins un pool
    m = gp.Model("M2_projets")
    m.Params.OutputFlag = 0
    x = m.addVars(P.index, vtype=GRB.BINARY, name="retenu")
    for q in P.index:
        jq = J[J.projet == q]
        ok = all(((pools.memoire_GB >= r.memoire_GB) & (pools.gpus >= r.nb_gpu) & ((pools.souverain == 1) | (r.donnees_sensibles == 0))).any()
                 for r in jq.itertuples())
        if not ok or q in scen.get("projets_exclus", []):
            x[q].UB = 0
    m.addConstr(gp.quicksum(H[q] * x[q] for q in P.index) <= cap_tot, "capacite_totale")
    m.addConstr(gp.quicksum(h80[q] * x[q] for q in P.index) <= cap80, "capacite_80GB")
    m.addConstr(gp.quicksum(h48[q] * x[q] for q in P.index) <= cap48, "capacite_48GB")
    sens = [q for q in P.index if P.at[q, "donnees_sensibles"]]
    m.addConstr(gp.quicksum(H[q] * x[q] for q in sens) <= cap_souv, "souverainete")
    m.addConstr(gp.quicksum(h80[q] * x[q] for q in sens) <= cap_souv80, "souverainete_80GB")
    for q in P.index:
        if isinstance(P.at[q, "prerequis"], str) and P.at[q, "prerequis"]:
            m.addConstr(x[q] <= x[P.at[q, "prerequis"]], f"prerequis[{q}]")
        if isinstance(P.at[q, "exclusif_avec"], str) and P.at[q, "exclusif_avec"] and q < P.at[q, "exclusif_avec"]:
            m.addConstr(x[q] + x[P.at[q, "exclusif_avec"]] <= 1, f"exclusif[{q}]")
    for e in d["equipes"].id:
        m.addConstr(gp.quicksum(x[q] for q in P.index if P.at[q, "equipe"] == e) >= p["min_projets_par_equipe"], f"equipe[{e}]")
    m.setObjective(gp.quicksum(P.at[q, "valeur"] * x[q] for q in P.index), GRB.MAXIMIZE)
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable"}
    proj = d["projets"].copy()
    proj["heures_A100eq"] = proj.id.map(H)
    proj["retenu"] = [int(x[q].X > 0.5) for q in proj.id]
    sel = proj[proj.retenu == 1]
    kpi = {"valeur_retenue": sel.valeur.sum(), "nb_projets": len(sel), "heures_demandees": sel.heures_A100eq.sum(),
           "taux_charge": sel.heures_A100eq.sum() / (cap_tot / p["marge_capacite"])}
    return {"status": "optimal", "projets": proj, "selection": list(sel.id), "kpi": kpi,
            "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
