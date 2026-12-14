"""Module 3 - Répartition des heures GPU entre équipes (PL).

Quotas continus d'heures A100-équivalent par équipe, type de GPU et jour,
avec un niveau d'équité commun (max-min) et des budgets internes.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import jobs_enrichis


def solve(d, scen, r1, r2):
    p = d["params"]["m3"]
    E = d["equipes"].set_index("id")
    J = jobs_enrichis(d, scen)
    J = J[J.projet.isin(r2["selection"])]
    pools = r1["pools"]
    G = d["gpu_types"].set_index("id")
    types = list(pools.type.unique())
    nj = int(d["params"]["general"]["nb_jours"])
    D = list(range(1, nj + 1))
    capday = {g: pools.loc[pools.type == g, "capacite_A100eq_h"].sum() / nj for g in types}
    dem = J.groupby("equipe").heures_A100eq.sum().reindex(E.index, fill_value=0)
    d80 = J[J.memoire_GB > 48].groupby("equipe").heures_A100eq.sum().reindex(E.index, fill_value=0)
    d48 = J[J.memoire_GB > 24].groupby("equipe").heures_A100eq.sum().reindex(E.index, fill_value=0)
    T80 = [g for g in types if G.at[g, "memoire_GB"] >= 80]
    T48 = [g for g in types if G.at[g, "memoire_GB"] >= 48]
    teams = [e for e in E.index if dem[e] > 0]

    m = gp.Model("M3_quotas")
    m.Params.OutputFlag = 0
    a = m.addVars(teams, types, D, name="quota")
    lam = m.addVar(ub=1.0, name="equite")
    m.addConstrs((a.sum("*", g, j) <= capday[g] for g in types for j in D), "capacite")
    for e in teams:
        tot = a.sum(e, "*", "*")
        m.addConstr(tot <= dem[e], f"besoin[{e}]")
        m.addConstr(tot >= lam * dem[e], f"equite[{e}]")
        m.addConstr(gp.quicksum(a[e, g, j] for g in T80 for j in D) >= lam * d80[e], f"equite80[{e}]")
        m.addConstr(gp.quicksum(a[e, g, j] for g in T48 for j in D) >= lam * d48[e], f"equite48[{e}]")
        m.addConstr(gp.quicksum(p["prix_interne_A100eq_h"][g] * a[e, g, j] for g in types for j in D)
                    <= E.at[e, "budget_interne_TND"] * scen.get("mult_budget_equipes", 1.0), f"budget[{e}]")
        m.addConstrs((a.sum(e, "*", j) <= p.get("part_max_journee", 0.35) * dem[e] for j in D), f"lissage[{e}]")
    m.setObjective(p["poids_equite"] * lam + gp.quicksum(E.at[e, "priorite"] * a[e, g, j] for e in teams for g in types for j in D), GRB.MAXIMIZE)
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        return {"status": "infaisable"}
    rows = [{"equipe": e, "type": g, "jour": j, "heures": a[e, g, j].X} for e in teams for g in types for j in D]
    quotas = pd.DataFrame(rows)
    synth = quotas.groupby("equipe").heures.sum().to_frame("allouees")
    synth["demande"] = dem[synth.index]
    synth["satisfaction"] = synth.allouees / synth.demande
    duals = {e: m.getConstrByName(f"budget[{e}]").Pi for e in teams}
    kpi = {"equite": lam.X, "heures_allouees": quotas.heures.sum(), "satisfaction_moy": synth.satisfaction.mean()}
    return {"status": "optimal", "quotas": quotas, "synthese": synth.reset_index(), "quota_type": quotas.groupby(["equipe", "type"]).heures.sum(),
            "prix_ombre_budget": duals, "kpi": kpi, "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
