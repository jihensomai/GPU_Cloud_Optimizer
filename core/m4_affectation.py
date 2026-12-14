"""Module 4 - Affectation des jobs aux pools de GPU (PLNE).

Chaque job des projets retenus (M2) est affecté à un pool (site, type de GPU) issu de M1,
en respectant mémoire, taille, souveraineté, quotas d'équipe (M3) et capacité hebdomadaire.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import duree_slots, horizon, jobs_enrichis


def region_source(node):
    return "EU" if node in ("SRC_EU", "SRC_PAR") else "TN"


def solve(d, scen, r1, r2, r3):
    p = d["params"]["m4"]
    J = jobs_enrichis(d, scen)
    J = J[J.projet.isin(r2["selection"])].set_index("id")
    pools = r1["pools"][r1["pools"].gpus > 0].set_index("pool")
    ds = d["datasets"].set_index("id")
    nb, hs, _ = horizon(d)
    util = d["params"]["m1"]["taux_utilisation"]
    prix = p["cout_energie_kWh_moyen"] * scen.get("mult_prix_elec", 1.0)
    quota = r3["quota_type"]

    def ok(j, q):
        return (pools.at[q, "memoire_GB"] >= J.at[j, "memoire_GB"] and pools.at[q, "gpus"] >= J.at[j, "nb_gpu"]
                and (pools.at[q, "souverain"] == 1 or J.at[j, "donnees_sensibles"] == 0))

    keys = [(j, q) for j in J.index for q in pools.index if ok(j, q)]
    dur = {(j, q): duree_slots(d, J.loc[j], pools.loc[q].rename({"vitesse": "vitesse_A100eq"})) for (j, q) in keys}

    def cout(j, q):
        heures = dur[j, q] * hs
        energie = J.at[j, "nb_gpu"] * pools.at[q, "kW_gpu"] * heures * pools.at[q, "pue"] * prix
        src = ds.at[J.at[j, "dataset"], "source"]
        reg_site = "EU" if pools.at[q, "site"] == "MRS" else "TN"
        data = ds.at[J.at[j, "dataset"], "taille_TB"] * (p["cout_TB_hors_site"] if region_source(src) != reg_site else 1)
        return energie + data + p["poids_duree"] * heures * J.at[j, "valeur"] / 100

    m = gp.Model("M4_affectation")
    m.Params.OutputFlag = 0
    m.Params.TimeLimit = 60
    x = m.addVars(keys, vtype=GRB.BINARY, name="x")
    teams, types = J.equipe.unique(), pools.type.unique()
    exc = m.addVars(teams, types, vtype=GRB.INTEGER, name="depassement_10h")
    m.addConstrs((x.sum(j, "*") == 1 for j in J.index), "affectation")
    for q in pools.index:
        m.addConstr(gp.quicksum(J.at[j, "nb_gpu"] * dur[j, q] * hs * x[j, q] for j in J.index if (j, q) in x)
                    <= pools.at[q, "gpus"] * nb * hs * util, f"capacite[{q}]")
    for e in teams:
        for g in types:
            qt = float(quota.get((e, g), 0.0))
            m.addConstr(gp.quicksum(J.at[j, "heures_A100eq"] * x[j, q] for (j, q) in keys if J.at[j, "equipe"] == e and pools.at[q, "type"] == g)
                        <= (1 + p["tolerance_quota"]) * qt + p.get("paquet_depassement_h", 10) * exc[e, g], f"quota[{e},{g}]")
    # localité des checkpoints : un job et son prédécesseur s'exécutent sur le même site
    for j in J.index:
        pr = J.at[j, "predecesseur"]
        if pr and pr in J.index:
            for s in pools.site.unique():
                m.addConstr(gp.quicksum(x[j, q] for q in pools.index if pools.at[q, "site"] == s and (j, q) in x)
                            == gp.quicksum(x[pr, q] for q in pools.index if pools.at[q, "site"] == s and (pr, q) in x), f"checkpoint[{j},{s}]")
    m.setObjective(gp.quicksum(cout(j, q) * x[j, q] for (j, q) in keys) + p.get("penalite_depassement_quota", 400) * exc.sum(), GRB.MINIMIZE)
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable"}
    rows = []
    for (j, q) in keys:
        if x[j, q].X > 0.5:
            rows.append({"job": j, "nom": J.at[j, "nom"], "projet": J.at[j, "projet"], "equipe": J.at[j, "equipe"], "pool": q,
                         "site": pools.at[q, "site"], "type": pools.at[q, "type"], "nb_gpu": J.at[j, "nb_gpu"],
                         "duree_slots": dur[j, q], "duree_h": dur[j, q] * hs, "dataset": J.at[j, "dataset"],
                         "predecesseur": J.at[j, "predecesseur"], "deadline_jour": J.at[j, "deadline_jour"],
                         "valeur": J.at[j, "valeur"], "cout_estime": cout(j, q)})
    aff = pd.DataFrame(rows)
    kpi = {"cout_affectation": sum(r["cout_estime"] for r in rows), "depassement_quota_h": p.get("paquet_depassement_h", 10) * sum(v.X for v in exc.values()),
           "jobs": len(aff), "gpu_h": (aff.nb_gpu * aff.duree_h).sum()}
    return {"status": "optimal" if m.Status == GRB.OPTIMAL else "réalisable", "affectation": aff, "kpi": kpi,
            "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
