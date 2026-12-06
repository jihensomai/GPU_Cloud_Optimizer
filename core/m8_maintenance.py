"""Module 8 - Planification de la maintenance (PLM).

Placer chaque intervention dans sa fenêtre en profitant des créneaux où les GPU sont
libres (M6) et où la charge du site est faible (M7), sous capacité de techniciens
(heures supplémentaires continues la nuit).
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import horizon


def solve(d, scen, r1, r6, r7):
    p = d["params"]["m8"]
    nb, hs, spd = horizon(d)
    T = list(range(nb))
    M = d["maintenance"].set_index("id")
    S = d["sites"].set_index("id")
    pools = r1["pools"].set_index("pool")
    occ = r6["occupation"].set_index(["pool", "slot"])
    prof = r7["profil"].set_index(["site", "slot"])
    M = M[M.site.isin(prof.index.get_level_values(0))]
    types_site = {(r.site, r.type) for r in pools.itertuples()}
    M = M[[c in ("site", "all") or (s_, c) in types_site for s_, c in zip(M.site, M.cible)]]  # tâches sans objet ignorées
    peak = {s: max(1e-9, prof.loc[s].charge_decalee_kW.max()) for s in M.site.unique()}

    def busy(site, cible, t):
        qs = [q for q in pools.index if pools.at[q, "site"] == site and (cible == "all" or pools.at[q, "type"] == cible) and (q, t) in occ.index]
        return sum(occ.at[(q, t), "gpus_occupes"] for q in qs)

    def cout_slot(k, t):
        site, cible = M.at[k, "site"], M.at[k, "cible"]
        if cible == "site":
            return p["penalite_charge_site"] * prof.at[(site, t), "charge_decalee_kW"] / peak[site]
        return busy(site, cible, t) * hs * p["valeur_gpu_h"]

    work = {t: (t % spd) * hs in p["heures_travail"] for t in T}
    m = gp.Model("M8_maintenance")
    m.Params.OutputFlag = 0
    starts = {k: [t for t in T if (M.at[k, "jour_min"] - 1) * spd <= t <= M.at[k, "jour_max"] * spd - M.at[k, "duree_slots"]] for k in M.index}
    x = {(k, t): m.addVar(vtype=GRB.BINARY, name=f"debut[{k},{t}]") for k in M.index for t in starts[k]}
    ot = m.addVars(list(M.site.unique()), T, name="heures_sup")
    m.addConstrs((gp.quicksum(x[k, t] for t in starts[k]) == 1 for k in M.index), "une_fois")
    active = lambda k, t: gp.quicksum(x[k, u] for u in range(t - M.at[k, "duree_slots"] + 1, t + 1) if (k, u) in x)
    cost_k = {(k, t): sum(cout_slot(k, u) for u in range(t, t + M.at[k, "duree_slots"])) for (k, t) in x}
    for s in M.site.unique():
        for t in T:
            m.addConstr(gp.quicksum(M.at[k, "techniciens"] * active(k, t) for k in M.index if M.at[k, "site"] == s)
                        <= (S.at[s, "techniciens"] * scen.get("mult_techniciens", 1.0) if work[t] else 0) + ot[s, t], f"techniciens[{s},{t}]")
    m.setObjective(gp.quicksum(cost_k[k] * v for k, v in x.items()) + p["cout_heure_sup_slot"] * ot.sum(), GRB.MINIMIZE)
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable"}
    plan = pd.DataFrame([{"tache": k, "nom": M.at[k, "nom"], "site": M.at[k, "site"], "cible": M.at[k, "cible"], "debut_slot": t,
                          "fin_slot": t + M.at[k, "duree_slots"], "cout_interruption": cost_k[k, t]} for (k, t), v in x.items() if v.X > 0.5])
    kpi = {"cout_maintenance": m.ObjVal, "cout_interruption": plan.cout_interruption.sum(),
           "heures_sup_techniciens": sum(v.X for v in ot.values()) * hs, "taches": len(plan)}
    return {"status": "optimal", "planning": plan, "kpi": kpi, "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
