"""Exportation des résultats en Excel."""
import io

import pandas as pd


def result_to_excel(res):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame([res["kpi"]]).T.rename(columns={0: "valeur"}).to_excel(w, sheet_name="KPI")
        pd.DataFrame([{k: str(v) for k, v in res["scenario"].items()}]).T.to_excel(w, sheet_name="Scenario")
        sheets = {"M1_flotte": res["m1"]["pools"], "M2_projets": res["m2"]["projets"], "M3_quotas": res["m3"]["quotas"],
                  "M3_synthese": res["m3"]["synthese"], "M4_affectation": res["m4"]["affectation"], "M5_produits": res["m5"]["produits"],
                  "M5_flux": res["m5"]["flux"], "M6_planning": res["m6"]["planning"], "M6_charge": res["m6"]["charge"],
                  "M7_energie": res["m7"]["profil"], "M8_maintenance": res["m8"]["planning"],
                  "M9_replication": res["m9"]["plan"], "M9_impact_pannes": res["m9"]["impact"]}
        for name, df in sheets.items():
            df.to_excel(w, sheet_name=name, index=False)
    return buf.getvalue()


def comparison_to_excel(df):
    buf = io.BytesIO()
    df.to_excel(buf, engine="openpyxl")
    return buf.getvalue()
