"""Exécution en ligne de commande : chaîne complète M1->M9 sur plusieurs scénarios.

Usage : python run_pipeline.py [dossier_donnees]
Résultats : results/comparaison_scenarios.csv et un classeur Excel par scénario.
"""
import sys
from pathlib import Path

import pandas as pd

from core import data, export, pipeline

SCENARIOS = [
    {"nom": "Référence"},
    {"nom": "Panne 1 nœud H100", "pannes": {"TUN-H100": 1}},
    {"nom": "Électricité +60 %", "mult_prix_elec": 1.6},
    {"nom": "Budget -25 %", "mult_budget": 0.75},
    {"nom": "Câble international coupé", "mult_capacite_internationale": 0.2},
    {"nom": "Deadlines avancées 1 j", "decalage_deadline_jours": 1},
    {"nom": "Durées +30 %", "mult_duree": 1.3},
    {"nom": "Panne du site de Tunis", "panne_site": "TUN", "jour_panne": 5},
]

if __name__ == "__main__":
    d = data.load_folder(sys.argv[1] if len(sys.argv) > 1 else data.DATA_DIR)
    out = Path(__file__).parent / "results"
    out.mkdir(exist_ok=True)
    kpis = {}
    for sc in SCENARIOS:
        r = pipeline.run(d, sc)
        print(f"{sc['nom']:<28} {r['status']}")
        if r["status"] == "ok":
            kpis[sc["nom"]] = r["kpi"]
            safe = "".join(ch if ch.isalnum() else "_" for ch in sc["nom"])
            (out / f"resultats_{safe}.xlsx").write_bytes(export.result_to_excel(r))
    comp = pd.DataFrame(kpis)
    comp.to_csv(out / "comparaison_scenarios.csv")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 20)
    print(comp.map(lambda v: round(v, 2) if isinstance(v, float) else v).to_string())
