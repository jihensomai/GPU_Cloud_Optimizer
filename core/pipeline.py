"""Enchaînement des 9 modules : M1 -> M2 -> ... -> M8 -> M9."""
import time

from . import m1_flotte, m2_projets, m3_quotas, m4_affectation, m5_transfert, m6_ordonnancement, m7_energie, m8_maintenance, m9_resilience

MODULES = [
    ("m1", "M1 · Flotte GPU", "PLNE", lambda d, s, r: m1_flotte.solve(d, s)),
    ("m2", "M2 · Sélection des projets", "PLNE", lambda d, s, r: m2_projets.solve(d, s, r["m1"])),
    ("m3", "M3 · Quotas par équipe", "PL", lambda d, s, r: m3_quotas.solve(d, s, r["m1"], r["m2"])),
    ("m4", "M4 · Affectation des jobs", "PLNE", lambda d, s, r: m4_affectation.solve(d, s, r["m1"], r["m2"], r["m3"])),
    ("m5", "M5 · Transfert des données", "PL", lambda d, s, r: m5_transfert.solve(d, s, r["m4"])),
    ("m6", "M6 · Ordonnancement", "PLM", lambda d, s, r: m6_ordonnancement.solve(d, s, r["m1"], r["m4"], r["m5"])),
    ("m7", "M7 · Énergie", "PL", lambda d, s, r: m7_energie.solve(d, s, r["m6"])),
    ("m8", "M8 · Maintenance", "PLM", lambda d, s, r: m8_maintenance.solve(d, s, r["m1"], r["m6"], r["m7"])),
    ("m9", "M9 · Résilience", "PLNE", lambda d, s, r: m9_resilience.solve(d, s, r["m1"], r["m4"], r["m5"], r["m6"])),
]


def run(d, scen=None, progress=None):
    scen = {"nom": "Référence", **(scen or {})}
    say = progress or (lambda *_: None)
    res, t0 = {"scenario": scen, "temps": {}}, time.time()
    for i, (key, label, _, fn) in enumerate(MODULES):
        say(f"{label}…", i / len(MODULES))
        t1 = time.time()
        res[key] = fn(d, scen, res)
        res["temps"][key] = time.time() - t1
        if res[key].get("status") == "infaisable":
            res["status"] = f"{label} : infaisable"
            return res
    k = {key: res[key]["kpi"] for key, *_ in MODULES}
    hs = d["params"]["general"]["heures_par_slot"]
    pl = res["m6"]["planning"]
    sel = res["m2"]["projets"].set_index("id")
    rep_proj = set(res["m4"]["affectation"].set_index("job").loc[res["m6"]["reportes"], "projet"]) if res["m6"]["reportes"] else set()
    valeur_livree = sel.loc[[q for q in res["m2"]["selection"] if q not in rep_proj], "valeur"].sum()
    cap = res["m1"]["pools"].gpus.sum() * d["params"]["general"]["nb_jours"] * 24
    exploitation = k["m5"]["cout_transfert"] + k["m7"]["cout_energie"] + k["m8"]["cout_maintenance"] + k["m9"]["cout_replication"]
    res["kpi"] = {
        "Investissement GPU (TND)": k["m1"]["investissement"], "GPU installés": k["m1"]["gpus"],
        "Projets retenus": k["m2"]["nb_projets"], "Valeur livrée (kTND)": float(valeur_livree),
        "Équité entre équipes": k["m3"]["equite"], "Dépassement de quotas (h)": k["m4"]["depassement_quota_h"],
        "Données transférées (TB)": k["m5"]["TB_transferes"] - k["m5"]["non_livre_TB"], "Données non livrées (TB)": k["m5"]["non_livre_TB"], "Coût transfert (TND)": k["m5"]["cout_transfert"],
        "Jobs planifiés": k["m6"]["jobs_planifies"], "Jobs reportés": k["m6"]["jobs_reportes"], "Jobs en retard": k["m6"]["jobs_en_retard"],
        "Retard cumulé (h)": k["m6"]["retard_total_h"], "Utilisation GPU": float((pl.nb_gpu * (pl.fin_slot - pl.debut_slot) * hs).sum() / cap) if len(pl) else 0.0,
        "Énergie (MWh)": k["m7"]["energie_MWh"], "Coût énergie (TND)": k["m7"]["cout_energie"], "Économie énergie (TND)": k["m7"]["economie"],
        "CO2 (t)": k["m7"]["co2_t"], "Coût maintenance (TND)": k["m8"]["cout_maintenance"],
        "Données répliquées (TB)": k["m9"]["volume_replique_TB"], "Coût réplication (TND)": k["m9"]["cout_replication"],
        "Protection des données": k["m9"]["protection"], "Perte si panne de site (TND)": k["m9"]["perte_panne"],
        "Coût d'exploitation hebdo (TND)": exploitation, "Temps de calcul (s)": time.time() - t0}
    res["status"] = "ok"
    say("Terminé", 1.0)
    return res
