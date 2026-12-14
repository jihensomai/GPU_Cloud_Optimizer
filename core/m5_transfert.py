"""Module 5 - Transfert des datasets sur le réseau (PL, flot multi-produits à coût minimum, jour par jour).

Chaque couple (dataset, site) requis par l'affectation (M4) est un produit à acheminer
de sa source vers le data center. Le jour d'arrivée complète fixe la date de
disponibilité (release) des jobs pour l'ordonnancement (M6).
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd


def _arcs_utiles(arcs, src, dst, interdit_international):
    A = [a for a in arcs if not (interdit_international and a[3])]
    fwd, bwd = {src}, {dst}
    for _ in range(len(A)):
        fwd |= {a[1] for a in A if a[0] in fwd and a[0] != dst}
        bwd |= {a[0] for a in A if a[1] in bwd and a[1] != src}
    return [a for a in A if a[0] in fwd and a[1] in bwd and a[1] != src and a[0] != dst]


def solve(d, scen, r4):
    p = d["params"]["m5"]
    nj = int(d["params"]["general"]["nb_jours"])
    D = list(range(nj))
    nodes = d["reseau_noeuds"].set_index("id")
    site_node = {r.site: r.Index for r in nodes.itertuples() if isinstance(r.site, str)}
    ds = d["datasets"].set_index("id")
    sens = set(d["jobs"].merge(d["projets"], left_on="projet", right_on="id").query("donnees_sensibles == 1").dataset)
    mult_int = scen.get("mult_capacite_internationale", 1.0)
    arcs = [(r.origine, r.destination, r.capacite_TB_jour * (mult_int if r.international else 1.0), int(r.international), r.cout_TB)
            for r in d["reseau_arcs"].itertuples()]
    aff = r4["affectation"]
    # urgence : la date limite la plus proche parmi les jobs qui utilisent le produit
    K = aff.groupby(["dataset", "site"]).deadline_jour.min().reset_index()
    K["k"] = K.dataset + "@" + K.site
    K = K.set_index("k")

    m = gp.Model("M5_transfert")
    m.Params.OutputFlag = 0
    f, A, usable, miss = {}, {}, {}, {}
    for k in K.index:
        src, dst = ds.at[K.at[k, "dataset"], "source"], site_node[K.at[k, "site"]]
        usable[k] = _arcs_utiles(arcs, src, dst, K.at[k, "dataset"] in sens)
        for a in usable[k]:
            for t in D:
                f[k, a[0], a[1], t] = m.addVar(name=f"flux[{k},{a[0]}>{a[1]},{t}]")
        for t in D:
            A[k, t] = m.addVar(name=f"arrivee[{k},{t}]")
        size = ds.at[K.at[k, "dataset"], "taille_TB"]
        inner = {a[0] for a in usable[k]} | {a[1] for a in usable[k]}
        for t in D:
            for v in inner - {src, dst}:
                m.addConstr(gp.quicksum(f[k, a[0], a[1], t] for a in usable[k] if a[1] == v)
                            == gp.quicksum(f[k, a[0], a[1], t] for a in usable[k] if a[0] == v), f"conservation[{k},{v},{t}]")
            m.addConstr(A[k, t] == gp.quicksum(f[k, a[0], a[1], t] for a in usable[k] if a[1] == dst), f"arrivee[{k},{t}]")
        miss[k] = m.addVar(name=f"non_livre[{k}]")
        m.addConstr(gp.quicksum(A[k, t] for t in D) + miss[k] == size, f"livraison[{k}]")
    for a in arcs:
        for t in D:
            terms = [f[k, a[0], a[1], t] for k in K.index if (k, a[0], a[1], t) in f]
            if terms:
                m.addConstr(gp.quicksum(terms) <= a[2], f"capacite[{a[0]}>{a[1]},{t}]")
    cost = gp.quicksum(a[4] * v for (k, o, de, t), v in f.items() for a in arcs if a[0] == o and a[1] == de)
    # arrivée précoce : pénalité croissante avec le jour, pondérée par l'urgence (1 / date limite)
    retard = gp.quicksum((t + 1) * A[k, t] / K.at[k, "deadline_jour"] for k in K.index for t in D)
    m.setObjective(cost + p["poids_arrivee_precoce"] * retard + p.get("penalite_non_livre_TB", 1e4) * gp.quicksum(miss.values()), GRB.MINIMIZE)
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        return {"status": "infaisable"}
    _, _, spd = (None, None, 24 // int(d["params"]["general"]["heures_par_slot"]))
    K["non_livre_TB"] = [miss[k].X for k in K.index]
    K["jour_arrivee"] = [max([t for t in D if A[k, t].X > 1e-6], default=0) if miss[k].X < 1e-6 else nj for k in K.index]
    K["release_slot"] = K.jour_arrivee * spd + spd // 2  # disponible au milieu du jour d'arrivée (hors horizon si non livré)
    K["taille_TB"] = [ds.at[x, "taille_TB"] for x in K.dataset]
    K["cout_transfert"] = [sum(a[4] * f[k, a[0], a[1], t].X for a in usable[k] for t in D) for k in K.index]
    flows = pd.DataFrame([{"produit": k, "origine": o, "destination": de, "jour": t, "TB": v.X}
                          for (k, o, de, t), v in f.items() if v.X > 1e-6])
    use = flows.groupby(["origine", "destination"]).TB.sum().reset_index() if len(flows) else pd.DataFrame(columns=["origine", "destination", "TB"])
    capw = {(a[0], a[1]): a[2] * nj for a in arcs}
    use["taux_utilisation"] = [r.TB / capw[(r.origine, r.destination)] if capw[(r.origine, r.destination)] else 0 for r in use.itertuples()]
    kpi = {"cout_transfert": cost.getValue(), "TB_transferes": K.taille_TB.sum(), "jour_arrivee_max": int(K.jour_arrivee.max()) + 1,
           "non_livre_TB": float(K.non_livre_TB.sum())}
    return {"status": "optimal", "produits": K.reset_index(), "flux": flows, "utilisation_liens": use, "kpi": kpi,
            "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
