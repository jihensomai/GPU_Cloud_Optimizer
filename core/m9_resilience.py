"""Module 9 - Sécurité et résilience : réplication des checkpoints et des datasets (PLNE).

Les éléments à protéger sont les checkpoints des jobs planifiés (site issu de M4, jobs retenus par M6) et les
datasets livrés sur chaque site (M5). Pour chacun, le modèle choisit un site de réplication, ou accepte de le
laisser sans copie (perte en cas de panne du site), sous la capacité de stockage libre des sites, le débit des
liens de réplication sur la semaine et un budget. Les données sensibles ne sont répliquées que sur un site
souverain (Tunis <-> Sfax). Une simulation de panne mesure ensuite, site par site, ce qui serait perdu.
"""
import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .common import horizon


def _elements(d, p, r4, r5, r6):
    """Checkpoints et datasets à protéger : site d'origine, taille (To), sensibilité, perte si non protégés (TND)."""
    _, hs, _ = horizon(d)
    proj = d["projets"].set_index("id")
    sens_ds = set(d["jobs"].merge(d["projets"], left_on="projet", right_on="id").query("donnees_sensibles == 1").dataset)
    aff = r4["affectation"].set_index("job")
    rows = []
    for r in r6["planning"].itertuples():
        heures = (r.fin_slot - r.debut_slot) * hs
        rows.append({"element": f"ckpt-{r.job}", "nature": "checkpoint", "ref": r.job, "site": r.site,
                     "taille_TB": r.nb_gpu * p["taille_checkpoint_Go_par_GPU"] / 1000,
                     "sensible": int(proj.at[aff.at[r.job, "projet"], "donnees_sensibles"]),
                     "perte_TND": r.nb_gpu * heures * p["valeur_gpu_h"]})
    for r in r5["produits"].itertuples():
        livre = r.taille_TB - r.non_livre_TB
        if livre > 1e-6:
            rows.append({"element": f"data-{r.k}", "nature": "dataset", "ref": r.dataset, "site": r.site, "taille_TB": livre,
                         "sensible": int(r.dataset in sens_ds), "perte_TND": livre * p["penalite_retransfert_TB"]})
    return pd.DataFrame(rows)


def solve(d, scen, r1, r4, r5, r6):
    p = d["params"]["m9"]
    nj = int(d["params"]["general"]["nb_jours"])
    S = d["sites"].set_index("id")
    sites = list(S.index)
    liens = {(r.origine, r.destination): r for r in d["liens_replication"].itertuples()}
    I = _elements(d, p, r4, r5, r6)
    if I.empty:
        return {"status": "optimal", "plan": I, "impact": pd.DataFrame(), "kpi": {k: 0.0 for k in (
            "volume_replique_TB", "cout_replication", "perte_exposee", "protection", "perte_panne", "jobs_relancables")},
            "site_panne": None, "taille": {"variables": 0, "contraintes": 0, "entieres": 0}}
    I = I.set_index("element")
    risque = scen.get("panne_site")
    poids = {i: p["poids_site_a_risque"] if I.at[i, "site"] == risque else 1.0 for i in I.index}
    occupe = I.groupby("site").taille_TB.sum().reindex(sites, fill_value=0.0)
    libre = {k: max(0.0, S.at[k, "stockage_TB"] - occupe[k]) for k in sites}
    cand = [(i, k) for i in I.index for k in sites
            if k != I.at[i, "site"] and (I.at[i, "site"], k) in liens and (not I.at[i, "sensible"] or S.at[k, "souverain"] == 1)]

    def cout(i, k):
        return I.at[i, "taille_TB"] * (S.at[k, "cout_stockage_TB"] + liens[I.at[i, "site"], k].cout_TB)

    m = gp.Model("M9_resilience")
    m.Params.OutputFlag = 0
    y = m.addVars(cand, vtype=GRB.BINARY, name="replique")
    z = m.addVars(sites, vtype=GRB.BINARY, name="site_replication")
    u = m.addVars(I.index, vtype=GRB.BINARY, name="non_protege")
    m.addConstrs((y.sum(i, "*") + u[i] == 1 for i in I.index), "protection")
    m.addConstrs((y[i, k] <= z[k] for (i, k) in cand), "ouverture")
    m.addConstrs((gp.quicksum(I.at[i, "taille_TB"] * y[i, k] for (i, kk) in cand if kk == k) <= libre[k] for k in sites), "stockage")
    # un site qui tombe en panne au jour J ne peut répliquer que pendant les J-1 premiers jours
    jours = {s: (min(nj, int(scen.get("jour_panne", 5)) - 1) if s == risque else nj) for s in sites}
    for (o, de), l in liens.items():
        terms = [I.at[i, "taille_TB"] * y[i, k] for (i, k) in cand if k == de and I.at[i, "site"] == o]
        if terms:
            m.addConstr(gp.quicksum(terms) <= l.debit_TB_jour * jours.get(o, nj) * p["part_bande_passante"], f"bande_passante[{o}>{de}]")
    depense = gp.quicksum(S.at[k, "cout_ouverture_replication"] * z[k] for k in sites) + gp.quicksum(cout(i, k) * y[i, k] for (i, k) in cand)
    m.addConstr(depense <= p["budget_TND"] * scen.get("mult_budget_replication", 1.0), "budget")
    m.setObjective(depense + gp.quicksum(poids[i] * I.at[i, "perte_TND"] * u[i] for i in I.index), GRB.MINIMIZE)
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable"}

    copie = {i: next((k for (ii, k) in cand if ii == i and y[ii, k].X > 0.5), "") for i in I.index}
    plan = I.reset_index()
    plan["copie_sur"] = plan.element.map(copie)
    plan["protege"] = (plan.copie_sur != "").astype(int)
    plan["cout_TND"] = [cout(i, copie[i]) if copie[i] else 0.0 for i in plan.element]

    # simulation : panne de chaque site, avec et sans réplication
    pools = r1["pools"][r1["pools"].gpus > 0]
    aff = r4["affectation"].set_index("job")
    jobs = d["jobs"].set_index("id")
    impact = []
    for s in sites:
        sub = plan[plan.site == s]
        relance = 0
        for r in sub[sub.nature == "checkpoint"].itertuples():
            if not r.copie_sur:
                continue
            ok = pools[(pools.site == r.copie_sur) & (pools.memoire_GB >= jobs.at[r.ref, "memoire_GB"]) & (pools.gpus >= aff.at[r.ref, "nb_gpu"])
                       & ((pools.souverain == 1) | (r.sensible == 0))]
            relance += int(len(ok) > 0)
        impact.append({"site": s, "elements": len(sub), "volume_TB": sub.taille_TB.sum(),
                       "perte_sans_replication": sub.perte_TND.sum(), "perte_avec_replication": sub.loc[sub.protege == 0, "perte_TND"].sum(),
                       "checkpoints": int((sub.nature == "checkpoint").sum()), "jobs_relancables": relance})
    impact = pd.DataFrame(impact)
    impact["perte_evitee"] = impact.perte_sans_replication - impact.perte_avec_replication
    site_panne = risque if risque in sites else impact.sort_values("perte_avec_replication").site.iloc[-1]
    row = impact.set_index("site").loc[site_panne]
    kpi = {"volume_replique_TB": float(plan.loc[plan.protege == 1, "taille_TB"].sum()), "cout_replication": float(depense.getValue()),
           "perte_exposee": float(plan.loc[plan.protege == 0, "perte_TND"].sum()),
           "protection": float(plan.loc[plan.protege == 1, "perte_TND"].sum() / max(1e-9, plan.perte_TND.sum())),
           "elements_non_proteges": int((plan.protege == 0).sum()), "perte_panne": float(row.perte_avec_replication),
           "perte_panne_sans": float(row.perte_sans_replication), "jobs_relancables": int(row.jobs_relancables),
           "checkpoints_site_panne": int(row.checkpoints), "sites_ouverts": int(sum(z[k].X > 0.5 for k in sites))}
    return {"status": "optimal", "plan": plan, "impact": impact, "site_panne": site_panne, "stockage_libre": libre, "kpi": kpi,
            "taille": {"variables": m.NumVars, "contraintes": m.NumConstrs, "entieres": m.NumIntVars}}
