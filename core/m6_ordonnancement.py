"""Module 6 - Ordonnancement des entraînements (PLM, modèle indexé par le temps).

Pour chaque job affecté (M4), choisir son créneau de démarrage après l'arrivée de ses
données (M5), en respectant précédences, capacité GPU des pools et dates limites.
Les nœuds sont allumés/éteints (entiers) avec coût de démarrage ; retards continus.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import horizon


def solve(d, scen, r1, r4, r5):
    p = d["params"]["m6"]
    nb, hs, spd = horizon(d)
    T = list(range(nb))
    aff = r4["affectation"].set_index("job")
    pools = r1["pools"].set_index("pool")
    prod = r5["produits"].set_index("k")
    prix = d["params"]["m4"]["cout_energie_kWh_moyen"] * scen.get("mult_prix_elec", 1.0)
    over = d["params"]["m1"]["puissance_noeud_hors_gpu_kW"]
    urg = scen.get("decalage_deadline_jours", 0)
    rel = {j: int(prod.at[aff.at[j, "dataset"] + "@" + aff.at[j, "site"], "release_slot"]) for j in aff.index}
    dur = aff.duree_slots.to_dict()
    dl = {j: max(1, (aff.at[j, "deadline_jour"] - urg)) * spd for j in aff.index}
    P = list(aff.pool.unique())

    m = gp.Model("M6_ordonnancement")
    m.Params.OutputFlag = 0
    m.Params.TimeLimit = 90
    m.Params.MIPGap = p.get("ecart_optimalite", 0.01)
    s = {(j, t): m.addVar(vtype=GRB.BINARY, name=f"debut[{j},{t}]") for j in aff.index for t in range(rel[j], nb - dur[j] + 1)}
    rej = m.addVars(aff.index, vtype=GRB.BINARY, name="reporte")
    tard = m.addVars(aff.index, name="retard")
    k = m.addVars(P, T, vtype=GRB.INTEGER, name="noeuds_allumes")
    z = m.addVars(P, T, name="allumages")
    S = {j: gp.quicksum(t * s[j, t] for t in T if (j, t) in s) for j in aff.index}
    for j in aff.index:
        m.addConstr(gp.quicksum(s[j, t] for t in T if (j, t) in s) + rej[j] == 1, f"unique[{j}]")
        m.addConstr(tard[j] >= S[j] + dur[j] - dl[j] - nb * rej[j], f"retard[{j}]")
        pr = aff.at[j, "predecesseur"]
        if pr and pr in aff.index:
            m.addConstr(rej[j] >= rej[pr], f"report_chaine[{j}]")
            m.addConstr(S[j] >= S[pr] + dur[pr] - nb * rej[j], f"precedence[{j}]")
    run = {(j, t): gp.quicksum(s[j, u] for u in range(t - dur[j] + 1, t + 1) if (j, u) in s) for j in aff.index for t in T}
    # panne d'un site (scénario) : ses serveurs sont arrêtés à partir du jour de la panne
    panne, coupure = scen.get("panne_site"), (int(scen.get("jour_panne", 5)) - 1) * spd
    for q in P:
        k_max = int(pools.at[q, "noeuds_dispo"])
        jobs_q = [j for j in aff.index if aff.at[j, "pool"] == q]
        for t in T:
            k[q, t].UB = 0 if (pools.at[q, "site"] == panne and t >= coupure) else k_max
            m.addConstr(gp.quicksum(aff.at[j, "nb_gpu"] * run[j, t] for j in jobs_q) <= 8 * k[q, t], f"capacite[{q},{t}]")
            m.addConstr(z[q, t] >= k[q, t] - (k[q, t - 1] if t else 0), f"allumage[{q},{t}]")
    w = {j: aff.at[j, "valeur"] * p["penalite_retard_slot"] for j in aff.index}
    e_node = {q: over * hs * pools.at[q, "pue"] * prix for q in P}
    obj = (gp.quicksum(w[j] * tard[j] + p["penalite_rejet"] * aff.at[j, "valeur"] * rej[j] for j in aff.index)
           + gp.quicksum(p["cout_allumage_pool"] * z[q, t] + e_node[q] * k[q, t] for q in P for t in T)
           + gp.quicksum(0.01 * S[j] for j in aff.index))
    m.setObjective(obj, GRB.MINIMIZE)
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable"}

    rows = []
    for j in aff.index:
        st = [t for t in T if (j, t) in s and s[j, t].X > 0.5]
        if st:
            t0 = st[0]
            rows.append({"job": j, "nom": aff.at[j, "nom"], "equipe": aff.at[j, "equipe"], "pool": aff.at[j, "pool"], "site": aff.at[j, "site"],
                         "nb_gpu": aff.at[j, "nb_gpu"], "debut_slot": t0, "fin_slot": t0 + dur[j], "release_slot": rel[j],
                         "deadline_slot": dl[j], "retard_slots": max(0, t0 + dur[j] - dl[j])})
    plan = pd.DataFrame(rows)
    reportes = [j for j in aff.index if rej[j].X > 0.5]
    # charge informatique (kW IT) par site et par créneau
    charge = []
    for site in pools.site.unique():
        for t in T:
            kw = 0.0
            for q in P:
                if pools.at[q, "site"] != site:
                    continue
                gpus = sum(aff.at[j, "nb_gpu"] for j in aff.index if aff.at[j, "pool"] == q and run[j, t].getValue() > 0.5)
                kw += gpus * pools.at[q, "kW_gpu"] + k[q, t].X * over
            charge.append({"site": site, "slot": t, "kW_IT": kw})
    occup = pd.DataFrame([{"pool": q, "slot": t, "noeuds_allumes": k[q, t].X,
                           "gpus_occupes": sum(aff.at[j, "nb_gpu"] for j in aff.index if aff.at[j, "pool"] == q and run[j, t].getValue() > 0.5)}
                          for q in P for t in T])
    kpi = {"jobs_planifies": len(plan), "jobs_reportes": len(reportes), "retard_total_h": float(plan.retard_slots.sum() * hs) if len(plan) else 0.0,
           "jobs_en_retard": int((plan.retard_slots > 0).sum()) if len(plan) else 0, "makespan_h": float(plan.fin_slot.max() * hs) if len(plan) else 0.0,
           "allumages": sum(z[q, t].X for q in P for t in T), "gap": m.MIPGap}
    return {"status": "optimal" if m.Status == GRB.OPTIMAL else "réalisable", "planning": plan, "reportes": reportes,
            "charge": pd.DataFrame(charge), "occupation": occup, "kpi": kpi,
            "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
