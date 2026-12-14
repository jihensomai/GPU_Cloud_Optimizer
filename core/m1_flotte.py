"""Module 1 - Achat de la flotte GPU (PLNE, sac à dos multidimensionnel).

Variables entières : nombre de serveurs (8 GPU) de chaque type installés sur chaque site.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd


def solve(d, scen):
    p = d["params"]["m1"]
    G, S = d["gpu_types"].set_index("id"), d["sites"].set_index("id")
    H = 24 * d["params"]["general"]["nb_jours"]
    m = gp.Model("M1_flotte")
    m.Params.OutputFlag = 0
    n = m.addVars(G.index, S.index, vtype=GRB.INTEGER, lb=0, name="noeuds")
    for g in G.index:
        for s in S.index:
            n[g, s].UB = G.at[g, "max_noeuds"]
        m.addConstr(n.sum(g, "*") >= G.at[g, "min_noeuds"], f"min[{g}]")
    kw = {g: 8 * G.at[g, "puissance_kW"] + p["puissance_noeud_hors_gpu_kW"] for g in G.index}
    m.addConstrs((n.sum("*", s) <= S.at[s, "racks_max"] for s in S.index), "racks")
    m.addConstrs((gp.quicksum(kw[g] * S.at[s, "pue"] * n[g, s] for g in G.index) <= S.at[s, "puissance_max_kW"] for s in S.index), "puissance")
    budget = p["budget_TND"] * scen.get("mult_budget", 1.0)
    cout = gp.quicksum(G.at[g, "prix_noeud_TND"] * n[g, s] for g in G.index for s in S.index)
    m.addConstr(cout <= budget, "budget")
    m.addConstr(gp.quicksum(n[g, s] for g in G.index if G.at[g, "memoire_GB"] >= 80 for s in S.index) >= p["min_noeuds_80GB"], "memoire_80")
    m.addConstr(gp.quicksum(n[g, s] for g in G.index if G.at[g, "memoire_GB"] >= 48 for s in S.index) >= p["min_noeuds_48GB_plus"], "memoire_48")
    # au moins un nœud 80 GB sur un site souverain (données de santé)
    # grandes grappes : au moins un pool 80 GB de >= k nœuds (jobs LLM multi-nœuds), et un pool souverain 80 GB de >= 2 nœuds
    b = m.addVars(G.index, S.index, vtype=GRB.BINARY, name="grand_pool")
    bs = m.addVars(G.index, S.index, vtype=GRB.BINARY, name="pool_souverain")
    for g in G.index:
        for s in S.index:
            m.addConstr(n[g, s] >= p["grand_pool_noeuds"] * b[g, s])
            m.addConstr(n[g, s] >= p.get("min_noeuds_pool_souverain", 2) * bs[g, s])
    m.addConstr(gp.quicksum(b[g, s] for g in G.index if G.at[g, "memoire_GB"] >= 80 for s in S.index) >= 1, "grand_pool_80")
    m.addConstr(gp.quicksum(bs[g, s] for g in G.index if G.at[g, "memoire_GB"] >= 80 for s in S.index if S.at[s, "souverain"]) >= 1, "pool_souverain_80")
    # capacité utile par classe de mémoire, plafonnée par la demande prévisionnelle (heures entières)
    J = d["jobs"]
    hj = J.nb_gpu * J.duree_h_A100 * scen.get("mult_duree", 1.0)
    dem = {80: int(hj[J.memoire_GB > 48].sum()), 48: int(hj[(J.memoire_GB > 24) & (J.memoire_GB <= 48)].sum()), 24: int(hj[J.memoire_GB <= 24].sum())}
    cap = {c: gp.quicksum(8 * G.at[g, "vitesse_A100eq"] * H * p["taux_utilisation"] * n[g, s] for g in G.index if G.at[g, "memoire_GB"] >= c for s in S.index)
           for c in (80, 48, 24)}
    u = m.addVars([80, 48, 24], vtype=GRB.INTEGER, name="capacite_utile")
    for c in (80, 48, 24):
        u[c].UB = dem[c]
    m.addConstr(u[80] <= cap[80], "utile_80")
    m.addConstr(u[80] + u[48] <= cap[48], "utile_48")
    m.addConstr(u[80] + u[48] + u[24] <= cap[24], "utile_24")
    m.setObjective(u.sum() + 0.01 * cap[24] - 1e-6 * cout, GRB.MAXIMIZE)
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable"}
    pannes = scen.get("pannes", {})  # {"TUN-H100": 1}
    rows = []
    for s in S.index:
        for g in G.index:
            k = int(round(n[g, s].X))
            if k:
                pool = f"{s}-{g}"
                dispo = max(0, k - int(pannes.get(pool, 0)))
                rows.append({"pool": pool, "site": s, "type": g, "noeuds": k, "noeuds_dispo": dispo, "gpus": 8 * dispo,
                             "memoire_GB": G.at[g, "memoire_GB"], "vitesse": G.at[g, "vitesse_A100eq"], "kW_gpu": G.at[g, "puissance_kW"],
                             "souverain": int(S.at[s, "souverain"]), "pue": S.at[s, "pue"],
                             "capacite_A100eq_h": 8 * dispo * G.at[g, "vitesse_A100eq"] * H * p["taux_utilisation"],
                             "investissement": k * G.at[g, "prix_noeud_TND"]})
    pools = pd.DataFrame(rows)
    kpi = {"investissement": cout.getValue(), "noeuds": int(pools.noeuds.sum()), "gpus": int(8 * pools.noeuds.sum()),
           "capacite_A100eq_h": pools.capacite_A100eq_h.sum(), "budget": budget,
           "demande_prev_h": sum(dem.values()), "couverture_demande": sum(u[c].X for c in u) / max(1, sum(dem.values()))}
    return {"status": "optimal", "pools": pools, "kpi": kpi,
            "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
