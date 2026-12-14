"""Module 7 - Gestion de l'énergie des data centers (PL).

À partir de la charge informatique planifiée (M6) : achat réseau à tarif horaire,
production solaire, batterie, et décalage intra-journalier d'une part flexible de la charge.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import horizon


def solve(d, scen, r6):
    p = d["params"]["m7"]
    nb, hs, spd = horizon(d)
    S = d["sites"].set_index("id")
    tar = d["tarifs"].set_index(["site", "heure"])
    ch_ = r6["charge"].set_index(["site", "slot"])
    sites = list(r6["charge"].site.unique())
    T = list(range(nb))
    mp = scen.get("mult_prix_elec", 1.0)
    pco2 = scen.get("prix_co2_t", p["prix_co2_t"])
    eta = p["rendement_batterie"]
    L = {(s, t): ch_.at[(s, t), "kW_IT"] * S.at[s, "pue"] for s in sites for t in T}

    m = gp.Model("M7_energie")
    m.Params.OutputFlag = 0
    grid = m.addVars(sites, T, name="reseau")
    pv = m.addVars(sites, T, name="pv")
    c = m.addVars(sites, T, name="charge_bat")
    dch = m.addVars(sites, T, name="decharge_bat")
    soc = m.addVars(sites, T, name="soc")
    sh = m.addVars(sites, T, lb=-GRB.INFINITY, name="decalage")
    shed = m.addVars(sites, T, name="delestage")
    for s in sites:
        for t in T:
            h = (t % spd) * hs
            grid[s, t].UB = S.at[s, "puissance_max_kW"] * scen.get("mult_contrat", 1.0)
            pv[s, t].UB = S.at[s, "pv_kWc"] * tar.at[(s, h), "pv_facteur"]
            c[s, t].UB = dch[s, t].UB = S.at[s, "batterie_kW"]
            soc[s, t].UB = S.at[s, "batterie_kWh"]
            sh[s, t].LB, sh[s, t].UB = -p["part_flexible"] * L[s, t], p["part_flexible"] * L[s, t] * 2
            m.addConstr(grid[s, t] + pv[s, t] + dch[s, t] - c[s, t] + shed[s, t] == L[s, t] + sh[s, t], f"equilibre[{s},{t}]")
            prev = p.get("soc_initial", 0.5) * S.at[s, "batterie_kWh"] if t == 0 else soc[s, t - 1]
            m.addConstr(soc[s, t] == prev + hs * (eta * c[s, t] - dch[s, t] / eta), f"soc[{s},{t}]")
        for day in range(nb // spd):
            m.addConstr(gp.quicksum(sh[s, t] for t in range(day * spd, (day + 1) * spd)) == 0, f"flex_journee[{s},{day}]")
        m.addConstr(soc[s, T[-1]] >= p.get("soc_final_min", 0.5) * S.at[s, "batterie_kWh"], f"soc_final[{s}]")
    price = {(s, t): tar.at[(s, (t % spd) * hs), "prix_kWh"] * mp for s in sites for t in T}
    cost = gp.quicksum(hs * price[s, t] * grid[s, t] for s in sites for t in T)
    co2 = gp.quicksum(hs * S.at[s, "co2_g_kWh"] * grid[s, t] for s in sites for t in T) / 1e6  # tonnes
    pen = gp.quicksum(hs * p["penalite_delestage_kWh"] * shed[s, t] for s in sites for t in T)
    m.setObjective(cost + pco2 * co2 + pen, GRB.MINIMIZE)
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        return {"status": "infaisable"}
    prof = pd.DataFrame([{"site": s, "slot": t, "charge_kW": L[s, t], "charge_decalee_kW": L[s, t] + sh[s, t].X, "reseau_kW": grid[s, t].X,
                          "pv_kW": pv[s, t].X, "batterie_kW": dch[s, t].X - c[s, t].X, "soc_kWh": soc[s, t].X, "delestage_kW": shed[s, t].X,
                          "prix": price[s, t]} for s in sites for t in T])
    base_cost = sum(hs * price[s, t] * L[s, t] for s in sites for t in T)
    kpi = {"cout_energie": cost.getValue(), "cout_sans_optimisation": base_cost, "economie": base_cost - cost.getValue(),
           "co2_t": co2.getValue(), "energie_MWh": sum(L.values()) * hs / 1000, "part_solaire": prof.pv_kW.sum() / max(1e-9, prof.charge_kW.sum()),
           "delestage_kWh": prof.delestage_kW.sum() * hs}
    return {"status": "optimal", "profil": prof, "kpi": kpi, "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
