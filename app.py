"""GPU Cloud Optimizer - suite intégrée d'aide à la décision pour l'entraînement d'IA (Streamlit + Gurobi)."""
import copy
import datetime as dt

import folium
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="GPU Cloud Optimizer", layout="wide")

import ui  # noqa: E402  (après set_page_config)
from core import data as D  # noqa: E402
from core import export, pipeline  # noqa: E402
from core.common import horizon  # noqa: E402
from ui import AMBER, CORAL, CYAN, MINT, PAL, PINK, TEAM_COL, VIOLET, chart, kpis, section  # noqa: E402

ui.inject_css()
ss = st.session_state
if "data" not in ss:
    ss.data = D.load_folder()
    ss.scenarios, ss.courant = {}, None

PAGES = ["Accueil & données"] + [f"{m['code']} · {m['court']}" for m in ui.MODULES] + ["Scénarios & comparaison"]


def fmt(v, unit=""):
    if isinstance(v, float):
        if abs(v) >= 1e6:
            return f"{v / 1e6:,.2f} M".replace(".", ",") + unit
        if abs(v) >= 100:
            return f"{v:,.0f}".replace(",", " ") + unit
        if abs(v) <= 1.0 and unit == "%":
            return f"{v:.0%}"
        return f"{v:.2f}{unit}"
    return f"{v}{unit}"


def run_and_store(scen):
    bar = st.progress(0.0, text="Résolution de la chaîne M1 → M9…")
    res = pipeline.run(copy.deepcopy(ss.data), scen, progress=lambda m, x: bar.progress(min(1.0, x), text=m))
    bar.empty()
    if res["status"] != "ok":
        st.error(f"Scénario « {scen['nom']} » : {res['status']}. Modifiez les données ou paramètres.")
        return None
    ss.scenarios[scen["nom"]] = res
    ss.courant = scen["nom"]
    st.toast(f"Scénario « {scen['nom']} » résolu en {res['kpi']['Temps de calcul (s)']:.1f} s")
    return res


def current():
    return ss.scenarios.get(ss.courant)


def need():
    r = current()
    if not r:
        ui.empty_state()
        _, c, _ = st.columns([2, 1.2, 2])
        if c.button("Lancer la chaîne maintenant", type="primary", width="stretch"):
            if run_and_store({"nom": "Référence"}):
                st.rerun()
        st.stop()
    return r


def slot_time(d, t):
    nb, hs, _ = horizon(d)
    return dt.datetime.fromisoformat(d["params"]["general"]["date_debut"]) + dt.timedelta(hours=hs * t)


def edit_section(title, tables=(), params=None, key=""):
    """Panneau d'édition : tableaux de données et paramètres d'un module, puis relance."""
    with st.expander(title, expanded=False, icon=":material/tune:"):
        for t in tables:
            st.caption(f"Table « {t} »")
            ss.data[t] = st.data_editor(ss.data[t], num_rows="dynamic", width="stretch", key=f"ed_{key}_{t}")
        if params:
            vals = ss.data["params"][params]
            cols = st.columns(3)
            i = 0
            for k, v in vals.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals[k] = cols[i % 3].number_input(k, value=float(v), key=f"p_{key}_{k}")
                    i += 1
                elif isinstance(v, list) and all(isinstance(x, (int, float)) for x in v):
                    txt = cols[i % 3].text_input(f"{k} (liste)", ", ".join(str(x) for x in v), key=f"p_{key}_{k}")
                    try:
                        vals[k] = [type(v[0])(float(x)) if v else float(x) for x in txt.split(",") if x.strip()]
                    except ValueError:
                        st.warning(f"« {k} » : saisir des nombres séparés par des virgules.")
                    i += 1
                elif isinstance(v, dict):
                    for kk, vv in v.items():
                        v[kk] = cols[i % 3].number_input(f"{k} · {kk}", value=float(vv), key=f"p_{key}_{k}_{kk}")
                        i += 1
        if st.button("Relancer toute la chaîne avec ces données", key=f"rerun_{key}", type="primary", icon=":material/refresh:"):
            run_and_store({"nom": ss.courant or "Référence", **({k: v for k, v in current()["scenario"].items() if k != "nom"} if current() else {})})
            st.rerun()


def base_map(location, zoom):
    """Carte OpenStreetMap légèrement désaturée pour faire ressortir les tracés (aucune clé API nécessaire)."""
    mp = folium.Map(location=location, zoom_start=zoom, tiles="OpenStreetMap", control_scale=True)
    mp.get_root().header.add_child(folium.Element(
        "<style>.leaflet-container{font-family:'Instrument Sans',sans-serif;background:#fbf3e4}"
        ".leaflet-tile-pane{filter:sepia(.2) saturate(.75) brightness(1.03)}"
        ".leaflet-tooltip{border:1px solid #d3c5ad;border-radius:6px;box-shadow:0 4px 12px rgba(20,18,15,.12);font-weight:500}"
        ".leaflet-bar{border:1px solid #d3c5ad!important;box-shadow:0 1px 3px rgba(20,18,15,.1)}</style>"))
    return mp


def label_icon(text, color):
    return folium.DivIcon(icon_size=(160, 24), icon_anchor=(-10, 12), html=(
        f'<div style="font:600 12px Instrument Sans,sans-serif;color:#14120f;white-space:nowrap;padding:3px 9px;border-radius:8px;'
        f'background:#fffdf9;border:1px solid #d3c5ad;border-left:3px solid {color};box-shadow:0 2px 6px rgba(20,18,15,.12);display:inline-block">{text}</div>'))


# ---------------------------------------------------------------- barre latérale
with st.sidebar:
    ui.brand()
    page = st.radio("Navigation", PAGES, label_visibility="collapsed")
    st.divider()
    if st.button("Lancer la chaîne complète", type="primary", width="stretch"):
        run_and_store({"nom": "Référence"})
    if ss.scenarios:
        ss.courant = st.selectbox("Scénario affiché", list(ss.scenarios), index=list(ss.scenarios).index(ss.courant))
        ui.side_status(ss.courant, current()["temps"])
        st.download_button("Exporter ce scénario", export.result_to_excel(current()), icon=":material/download:",
                           file_name=f"resultats_{ss.courant}.xlsx", width="stretch")
    else:
        ui.side_empty()

# ---------------------------------------------------------------- pages
if page == PAGES[0]:
    ui.hero(ss.data)
    section("La chaîne d'optimisation", "PIPELINE", "chaque module alimente le suivant")
    ui.pipeline_svg(done=bool(ss.scenarios))
    if not ss.scenarios:
        _, c, _ = st.columns([2, 1.2, 2])
        if c.button("Résoudre M1 → M9", type="primary", width="stretch", key="hero_run"):
            if run_and_store({"nom": "Référence"}):
                st.rerun()
    else:
        k = current()["kpi"]
        kpis([("Valeur livrée", fmt(k["Valeur livrée (kTND)"]), "kTND", "star"),
              ("GPU installés", k["GPU installés"], "", "cpu"),
              ("Utilisation GPU", f"{k['Utilisation GPU']:.0%}", "", "pulse", "sur la semaine", k["Utilisation GPU"]),
              ("Exploitation hebdo", fmt(k["Coût d'exploitation hebdo (TND)"]), "TND", "coin"),
              ("Émissions", fmt(k["CO2 (t)"]), "t CO₂", "leaf")])

    section("Importer des données", "DONNÉES", "classeur complet ou table par table")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        up = st.file_uploader("Classeur Excel complet (une feuille par table + feuille 'parametres')", type=["xlsx"])
        if up is not None and st.button("Charger le classeur", icon=":material/upload_file:"):
            ss.data = D.load_excel(up, ss.data["params"])
            st.success("Classeur chargé.")
    with c2:
        tab = st.selectbox("…ou remplacer une seule table", D.TABLES)
        up2 = st.file_uploader("Fichier CSV, XLSX ou JSON", type=["csv", "xlsx", "json"], key="one")
        if up2 is not None and st.button("Remplacer la table", icon=":material/swap_horiz:"):
            D.replace_table(ss.data, tab, up2)
            st.success(f"Table « {tab} » remplacée.")
    if st.button("Revenir aux données d'exemple", icon=":material/restart_alt:"):
        ss.data = D.load_folder()
        st.rerun()
    section("Données courantes", "ÉDITION", "modifiables directement")
    tabs = st.tabs(D.TABLES + ["paramètres"])
    for t, tb in zip(D.TABLES, tabs):
        with tb:
            ss.data[t] = st.data_editor(ss.data[t], num_rows="dynamic", width="stretch", key=f"home_{t}")
    with tabs[-1]:
        st.json(ss.data["params"], expanded=False)
        st.caption("Les paramètres se modifient dans le panneau « Modifier » de chaque module.")

elif page == PAGES[1]:
    ui.module_header(0)
    r = need(); r1 = r["m1"]; pools = r1["pools"]
    k = r1["kpi"]
    kpis([("Investissement", fmt(k["investissement"]), "TND", "coin", f"{k['investissement'] / k['budget']:.1%} du budget", k["investissement"] / k["budget"]),
          ("Budget", fmt(k["budget"]), "TND", "target"), ("Serveurs", k["noeuds"], "nœuds", "server", "8 GPU par serveur"),
          ("GPU", k["gpus"], "", "cpu"), ("Capacité", fmt(k["capacite_A100eq_h"]), "h A100-éq.", "pulse")])
    edit_section("Modifier les types de GPU, les sites et le budget", ["gpu_types", "sites"], "m1", "m1")
    c1, c2 = st.columns([3, 2])
    with c1:
        mp = base_map([39.5, 8.5], 5)
        for _, s in ss.data["sites"].iterrows():
            sub = pools[pools.site == s.id]
            txt = "<br>".join(f"{p.type} : {p.noeuds} serveurs" for p in sub.itertuples()) or "aucun serveur"
            n = int(sub.noeuds.sum())
            folium.CircleMarker([s.lat, s.lon], radius=float(6 + 1.5 * n), color="#14120f", weight=2.5, fill=True, fill_color=VIOLET, fill_opacity=1,
                                popup=folium.Popup(f"<b>{s.nom}</b><br>{txt}", max_width=250), tooltip=s.nom).add_to(mp)
            folium.Marker([s.lat, s.lon], icon=label_icon(f"{s.nom.split('(')[0].strip()} · {n * 8} GPU", AMBER if n else "#c9b994")).add_to(mp)
        mp.fit_bounds([[33.5, 4.0], [44.5, 12.0]])
        st.iframe(mp.get_root().render(), height=440)
    with c2:
        chart(px.bar(pools, x="site", y="noeuds", color="type", title="Serveurs achetés (8 GPU chacun)"), height=440)
    section("Pools de GPU", "DÉTAIL")
    st.dataframe(pools, width="stretch", hide_index=True)

elif page == PAGES[2]:
    ui.module_header(1)
    r = need(); r2 = r["m2"]; pr = r2["projets"].copy()
    k = r2["kpi"]
    kpis([("Projets retenus", f"{k['nb_projets']}<small>/ {len(pr)}</small>", "", "check", "", k["nb_projets"] / max(1, len(pr))),
          ("Valeur retenue", fmt(float(k["valeur_retenue"])), "kTND", "star"),
          ("Heures demandées", fmt(float(k["heures_demandees"])), "h", "clock"),
          ("Charge de la flotte", f"{k['taux_charge']:.0%}", "", "pulse", "", k["taux_charge"])])
    edit_section("Modifier les projets et les jobs", ["projets", "jobs"], "m2", "m2")
    pr["statut"] = pr.retenu.map({1: "retenu", 0: "écarté"})
    fig = px.scatter(pr, x="heures_A100eq", y="valeur", color="statut", symbol="equipe", text="id", size=[18] * len(pr),
                     color_discrete_map={"retenu": MINT, "écarté": PINK}, title="Valeur vs heures GPU demandées")
    fig.update_traces(textposition="top center", textfont=dict(color="#14120f", size=11), marker=dict(line=dict(width=1, color="#fffdf9")))
    chart(fig, height=480)
    section("Portefeuille de projets", "DÉTAIL")
    st.dataframe(pr.drop(columns=["retenu"]), width="stretch", hide_index=True)

elif page == PAGES[3]:
    ui.module_header(2)
    r = need(); r3 = r["m3"]
    k = r3["kpi"]
    kpis([("Niveau d'équité λ", f"{k['equite']:.0%}", "", "scale", "pire taux de satisfaction", k["equite"]),
          ("Heures allouées", fmt(k["heures_allouees"]), "h", "clock"),
          ("Satisfaction moyenne", f"{k['satisfaction_moy']:.0%}", "", "users", "", k["satisfaction_moy"])])
    st.caption("Le module 3 fixe **combien** d'heures chaque équipe peut consommer (budget continu). Le module 4 décide **où** tourne chaque job.")
    edit_section("Modifier les équipes et leurs budgets internes", ["equipes"], "m3", "m3")
    c1, c2 = st.columns(2)
    q = r3["quotas"].groupby(["equipe", "type"]).heures.sum().reset_index()
    with c1:
        chart(px.bar(q, x="equipe", y="heures", color="type", title="Quotas par équipe et type de GPU (h A100-éq.)"), height=420)
    syn = r3["synthese"].copy()
    syn["prix_ombre_budget"] = syn.equipe.map(r3["prix_ombre_budget"])
    fig = go.Figure([go.Bar(name="Demande", x=syn.equipe, y=syn.demande, marker_color="#ead9b8"),
                     go.Bar(name="Alloué", x=syn.equipe, y=syn.allouees, marker_color=[TEAM_COL.get(e, VIOLET) for e in syn.equipe], width=.45)])
    fig.update_layout(barmode="overlay", title="Demande vs allocation", showlegend=False)
    with c2:
        chart(fig, height=420)
    hm = r3["quotas"].groupby(["equipe", "jour"]).heures.sum().unstack()
    fig = px.imshow(hm, text_auto=".0f", aspect="auto", title="Profil journalier des quotas (h)",
                    color_continuous_scale=[[0, "#fffaf0"], [0.45, "#f2b705"], [1, "#d9472b"]])
    fig.update_traces(xgap=3, ygap=3, textfont=dict(family="Instrument Sans", size=12))
    chart(fig, height=360)
    section("Synthèse par équipe", "DÉTAIL")
    st.dataframe(syn, width="stretch", hide_index=True)
    st.caption("Prix ombre du budget : gain de l'objectif pour 1 TND de budget interne supplémentaire.")

elif page == PAGES[4]:
    ui.module_header(3)
    r = need(); r4 = r["m4"]; aff = r4["affectation"]
    k = r4["kpi"]
    kpis([("Jobs affectés", k["jobs"], "", "layers"), ("GPU·heures", fmt(float(k["gpu_h"])), "", "cpu"),
          ("Dépassement de quotas", fmt(float(k["depassement_quota_h"])), "h", "alert"),
          ("Coût estimé", fmt(float(k["cout_affectation"])), "TND", "coin")])
    edit_section("Modifier les paramètres d'affectation", [], "m4", "m4")
    fig = px.sunburst(aff, path=["site", "pool", "job"], values="duree_h", color="equipe", color_discrete_map={**TEAM_COL, "(?)": "#ead9b8"},
                      title="Site → pool → job (taille = durée)")
    fig.update_traces(marker=dict(line=dict(color="#fffdf9", width=1.5)), insidetextfont=dict(family="Instrument Sans", color="#fff"))
    chart(fig, height=620)
    section("Affectations", "DÉTAIL")
    st.dataframe(aff, width="stretch", hide_index=True)

elif page == PAGES[5]:
    ui.module_header(4)
    r = need(); r5 = r["m5"]
    k = r5["kpi"]
    livre = k["TB_transferes"] - k["non_livre_TB"]
    kpis([("Volume livré", fmt(livre), "TB", "database", "", livre / k["TB_transferes"] if k["TB_transferes"] else 1),
          ("Non livré", fmt(k["non_livre_TB"]), "TB", "alert"), ("Coût", fmt(k["cout_transfert"]), "TND", "coin"),
          ("Dernière arrivée", f"J{k['jour_arrivee_max']}", "", "calendar")])
    edit_section("Modifier le réseau et les datasets", ["reseau_arcs", "datasets"], "m5", "m5")
    nodes = ss.data["reseau_noeuds"].set_index("id")
    use = r5["utilisation_liens"].set_index(["origine", "destination"])
    mp = base_map([42, 8], 5)
    for a in ss.data["reseau_arcs"].itertuples():
        tb = use.TB.get((a.origine, a.destination), 0.0)
        u = use.taux_utilisation.get((a.origine, a.destination), 0.0)
        col = PINK if u > 0.8 else AMBER if u > 0.4 else VIOLET if tb > 0 else "#b8a98a"
        pts = [[nodes.at[a.origine, "lat"], nodes.at[a.origine, "lon"]], [nodes.at[a.destination, "lat"], nodes.at[a.destination, "lon"]]]
        folium.PolyLine(pts, weight=float(1.5 + tb / 6), color=col, opacity=.95, dash_array=None if tb > 0 else "4 6",
                        tooltip=f"{a.origine} → {a.destination} : {tb:.1f} TB ({u:.0%})").add_to(mp)
    tcol = {"source": MINT, "transit": "#14120f", "site": PINK}
    for n in nodes.itertuples():
        c = tcol.get(n.type, VIOLET)
        folium.CircleMarker([n.lat, n.lon], radius=12 if n.type == "site" else 7, color=c, weight=2, fill=True, fill_color="#ffffff",
                            fill_opacity=1, tooltip=f"{n.nom} ({n.type})").add_to(mp)
        if n.type == "site":
            folium.Marker([n.lat, n.lon], icon=label_icon(n.nom, c)).add_to(mp)
    mp.fit_bounds([[nodes.lat.min() - 0.5, nodes.lon.min() - 1], [nodes.lat.max() + 0.5, nodes.lon.max() + 1]])
    c1, c2 = st.columns([3, 2])
    with c1:
        st.iframe(mp.get_root().render(), height=500)
    with c2:
        fl = r5["flux"]
        arr = fl.merge(nodes[["type"]], left_on="destination", right_index=True).query("type == 'site'").groupby("jour").TB.sum().reset_index()
        arr["jour"] = arr.jour + 1
        fig = px.bar(arr, x="jour", y="TB", title="Volume arrivé par jour (TB)", color_discrete_sequence=[CYAN])
        chart(fig, height=500)
    html_legend = (f'<div style="display:flex;gap:18px;flex-wrap:wrap;font-size:.85rem;font-weight:600;color:#14120f;margin:.6rem 0 0">'
                   f'<span><b style="color:{VIOLET}">━</b> utilisé</span><span><b style="color:{AMBER}">━</b> &gt; 40 %</span>'
                   f'<span><b style="color:{PINK}">━</b> &gt; 80 % (saturé)</span><span><b style="color:#b8a98a">┅</b> inutilisé</span></div>')
    st.markdown(html_legend, unsafe_allow_html=True)
    section("Produits transportés", "DÉTAIL")
    st.dataframe(r5["produits"], width="stretch", hide_index=True)

elif page == PAGES[6]:
    ui.module_header(5)
    r = need(); r6 = r["m6"]; d = ss.data
    k = r6["kpi"]
    kpis([("Jobs planifiés", k["jobs_planifies"], "", "check"), ("Jobs reportés", k["jobs_reportes"], "", "down"),
          ("Jobs en retard", k["jobs_en_retard"], "", "flag"), ("Retard cumulé", fmt(k["retard_total_h"]), "h", "clock"),
          ("Fin du dernier job", fmt(k["makespan_h"]), "h", "calendar")])
    edit_section("Modifier les coûts d'allumage et les pénalités", ["jobs"], "m6", "m6")
    pl = r6["planning"].copy()
    pl["Début"] = [slot_time(d, t) for t in pl.debut_slot]
    pl["Fin"] = [slot_time(d, t) for t in pl.fin_slot]
    pl["Tâche"] = pl.job + " · " + pl.nom
    fig = px.timeline(pl, x_start="Début", x_end="Fin", y="pool", color="equipe", text="job", color_discrete_map=TEAM_COL,
                      hover_data=["nom", "nb_gpu", "retard_slots"], title="Diagramme de Gantt par pool de GPU")
    fig.update_traces(marker=dict(line=dict(width=1, color="#fffdf9")), textfont=dict(family="Instrument Sans", size=11, color="#fff"),
                      selector=dict(type="bar"))
    for _, row in pl.iterrows():
        fig.add_scatter(x=[slot_time(d, row.deadline_slot)], y=[row.pool], mode="markers",
                        marker=dict(symbol="line-ns-open", size=18, color="#14120f", line=dict(width=3)),
                        showlegend=False, hoverinfo="skip")
    fig.update_layout(barmode="overlay")
    chart(fig, height=420)
    st.caption("Les traits verticaux noirs marquent les deadlines de chaque job.")
    if r6["reportes"]:
        st.warning("Jobs reportés à la semaine suivante : " + ", ".join(r6["reportes"]), icon=":material/schedule:")
    oc = r6["occupation"].copy()
    oc["temps"] = [slot_time(d, t) for t in oc.slot]
    fig = px.area(oc, x="temps", y="gpus_occupes", color="pool", title="GPU occupés par pool", line_shape="hv")
    fig.update_traces(line=dict(width=1.5))
    chart(fig, height=380)
    section("Planning détaillé", "DÉTAIL")
    st.dataframe(pl.drop(columns=["Tâche"]), width="stretch", hide_index=True)

elif page == PAGES[7]:
    ui.module_header(6)
    r = need(); r7 = r["m7"]; d = ss.data
    k = r7["kpi"]
    eco = k["economie"] / k["cout_sans_optimisation"] if k["cout_sans_optimisation"] else 0
    kpis([("Coût énergie", fmt(k["cout_energie"]), "TND", "zap"), ("Sans optimisation", fmt(k["cout_sans_optimisation"]), "TND", "coin"),
          ("Économie", fmt(k["economie"]), "TND", "down", f"−{eco:.1%} sur la facture", eco),
          ("CO₂", fmt(k["co2_t"]), "t", "leaf"), ("Part solaire", f"{k['part_solaire']:.0%}", "", "sun", "", k["part_solaire"])],
         accent=[AMBER, "#9ba1cc", MINT, CYAN, AMBER])
    edit_section("Modifier les tarifs, le solaire, les batteries", ["tarifs", "sites"], "m7", "m7")
    pf = r7["profil"].copy()
    site = st.segmented_control("Data center", list(pf.site.unique()), default=pf.site.unique()[0]) or pf.site.unique()[0]
    s = pf[pf.site == site].copy()
    s["temps"] = [slot_time(d, t) for t in s.slot]
    fig = go.Figure()
    for col, name, c in [("reseau_kW", "Réseau", "#c9b994"), ("pv_kW", "Solaire", AMBER), ("batterie_kW", "Batterie (+ décharge)", MINT)]:
        fig.add_bar(x=s.temps, y=s[col], name=name, marker_color=c)
    fig.add_scatter(x=s.temps, y=s.charge_kW, name="Charge planifiée (M6)", line=dict(color="#14120f", dash="dot", width=2))
    fig.add_scatter(x=s.temps, y=s.charge_decalee_kW, name="Charge après décalage", line=dict(color=VIOLET, width=2.5))
    fig.add_scatter(x=s.temps, y=s.prix, name="Prix (TND/kWh)", yaxis="y2", line=dict(color=PINK, shape="hv", width=2))
    fig.update_layout(barmode="relative", bargap=0.15, title=f"Bilan de puissance · {site}", yaxis_title="kW",
                      yaxis2=dict(overlaying="y", side="right", title="TND/kWh", rangemode="tozero", showgrid=False, tickfont=dict(color=PINK)),
                      legend=dict(orientation="h", y=-0.15))
    chart(fig, height=480)
    fig = px.area(s, x="temps", y="soc_kWh", title="État de charge de la batterie (kWh)", color_discrete_sequence=[MINT], line_shape="hv")
    fig.update_traces(fillcolor="rgba(92,154,46,.25)", line=dict(width=2.5))
    chart(fig, height=320)

elif page == PAGES[8]:
    ui.module_header(7)
    r = need(); r8 = r["m8"]; d = ss.data
    k = r8["kpi"]
    kpis([("Interventions", k["taches"], "", "wrench"), ("Coût total", fmt(k["cout_maintenance"]), "TND", "coin"),
          ("Coût d'interruption", fmt(k["cout_interruption"]), "TND", "alert"),
          ("Heures sup. techniciens", fmt(k["heures_sup_techniciens"]), "h", "users")], accent=[PINK, VIOLET, AMBER, CYAN])
    edit_section("Modifier les interventions et les techniciens", ["maintenance"], "m8", "m8")
    pm = r8["planning"].copy()
    pm["Début"] = [slot_time(d, t) for t in pm.debut_slot]
    pm["Fin"] = [slot_time(d, t) for t in pm.fin_slot]
    pm["ligne"] = "Maintenance " + pm.site
    pl = r["m6"]["planning"].copy()
    pl["Début"] = [slot_time(d, t) for t in pl.debut_slot]
    pl["Fin"] = [slot_time(d, t) for t in pl.fin_slot]
    pl["ligne"] = pl.pool
    pl["nom"] = pl.job
    both = pd.concat([pl.assign(nature="Entraînement"), pm.assign(nature="Maintenance")])
    fig = px.timeline(both, x_start="Début", x_end="Fin", y="ligne", color="nature", text="nom",
                      color_discrete_map={"Entraînement": "#cfe0f5", "Maintenance": PINK},
                      title="Maintenance placée dans les creux d'activité")
    fig.update_traces(marker=dict(line=dict(width=0.5, color="#fffdf9")), textfont=dict(family="Instrument Sans", size=10, color="#14120f"), selector=dict(name="Entraînement"))
    fig.update_traces(marker=dict(line=dict(width=0.5, color="#fffdf9")), textfont=dict(family="Instrument Sans", size=10, color="#fff"), selector=dict(name="Maintenance"))
    chart(fig, height=440)
    section("Plan d'interventions", "DÉTAIL")
    st.dataframe(pm.drop(columns=["ligne"]), width="stretch", hide_index=True)

elif page == PAGES[9]:
    ui.module_header(8)
    r = need(); r9 = r["m9"]; d = ss.data
    k = r9["kpi"]
    sp = r9["site_panne"]
    kpis([("Données répliquées", fmt(k["volume_replique_TB"]), "TB", "database"), ("Coût de réplication", fmt(k["cout_replication"]), "TND", "coin"),
          ("Valeur protégée", f"{k['protection']:.0%}", "", "shield", f"{k['elements_non_proteges']} élément(s) sans copie", k["protection"]),
          (f"Perte si panne {sp}", fmt(k["perte_panne"]), "TND", "alert", f"{fmt(k['perte_panne_sans'])} TND sans réplication"),
          ("Jobs relançables ailleurs", k["jobs_relancables"], f"/ {k['checkpoints_site_panne']}", "refresh")],
         accent=[ui.CYPRES, AMBER, MINT, PINK, CYAN])
    edit_section("Modifier le stockage, les liens de réplication et le budget", ["sites", "liens_replication"], "m9", "m9")
    plan, imp = r9["plan"], r9["impact"]
    sites = d["sites"].set_index("id")
    c1, c2 = st.columns([3, 2])
    with c1:
        mp = base_map([37.5, 8], 6)
        flux = plan[plan.protege == 1].groupby(["site", "copie_sur"]).agg(TB=("taille_TB", "sum"), n=("element", "count")).reset_index()
        for l in d["liens_replication"].itertuples():
            f = flux[(flux.site == l.origine) & (flux.copie_sur == l.destination)]
            if len(f) == 0 and ((flux.site == l.destination) & (flux.copie_sur == l.origine)).any():
                continue
            tb = float(f.TB.sum())
            pts = [[sites.at[l.origine, "lat"], sites.at[l.origine, "lon"]], [sites.at[l.destination, "lat"], sites.at[l.destination, "lon"]]]
            folium.PolyLine(pts, weight=float(2 + tb / 3), color=ui.CYPRES if tb > 0 else "#b8a98a", opacity=.95,
                            dash_array=None if tb > 0 else "4 6",
                            tooltip=f"{l.origine} → {l.destination} : {tb:.1f} TB copiés · {l.debit_TB_jour} TB/j · {l.cout_TB} TND/TB").add_to(mp)
        lib = r9["stockage_libre"]
        for s in sites.itertuples():
            c = PINK if s.Index == sp else (MINT if s.souverain else VIOLET)
            folium.CircleMarker([s.lat, s.lon], radius=13, color=c, weight=3, fill=True, fill_color="#ffffff", fill_opacity=1,
                                tooltip=f"{s.nom} · stockage libre {float(lib.get(s.Index, 0)):.0f} / {s.stockage_TB} TB").add_to(mp)
            folium.Marker([s.lat, s.lon], icon=label_icon(s.nom + (" · en panne" if s.Index == sp else ""), c)).add_to(mp)
        mp.fit_bounds([[sites.lat.min() - 1, sites.lon.min() - 1], [sites.lat.max() + 1, sites.lon.max() + 1]])
        st.iframe(mp.get_root().render(), height=480)
    with c2:
        im = imp.melt(id_vars="site", value_vars=["perte_sans_replication", "perte_avec_replication"], var_name="cas", value_name="TND")
        im["cas"] = im.cas.map({"perte_sans_replication": "Sans réplication", "perte_avec_replication": "Avec le plan M9"})
        fig = px.bar(im, x="site", y="TND", color="cas", barmode="group", title="Perte si le site tombe en panne (TND)",
                     color_discrete_map={"Sans réplication": PINK, "Avec le plan M9": ui.CYPRES})
        fig.update_layout(legend=dict(orientation="h", y=-0.18, title=None))
        chart(fig, height=480)
    st.markdown(f'<div style="display:flex;gap:18px;flex-wrap:wrap;font-size:.85rem;font-weight:600;color:#14120f;margin:.6rem 0 0">'
                f'<span><b style="color:{ui.CYPRES}">━</b> copies planifiées</span><span><b style="color:#b8a98a">┅</b> lien inutilisé</span>'
                f'<span><b style="color:{MINT}">●</b> site souverain</span><span><b style="color:{PINK}">●</b> site simulé en panne</span></div>',
                unsafe_allow_html=True)
    section("Plan de réplication", "DÉTAIL", "où part la copie de chaque checkpoint et dataset")
    st.dataframe(plan, width="stretch", hide_index=True)
    section("Impact d'une panne, site par site", "SIMULATION")
    st.dataframe(imp, width="stretch", hide_index=True)

else:
    ui.page_header("Analyse de sensibilité sur toute la chaîne", "Scénarios et comparaison",
                   "Chaque scénario relance toute la chaîne avec des paramètres modifiés (panne, hausse des prix, coupure réseau…), "
                   "puis les résultats sont comparés côte à côte.")
    section("Scénarios prédéfinis", "STRESS-TESTS", "un clic = une résolution complète")
    presets = {"Panne d'un serveur H100": ({"pannes": {"TUN-H100": 1}}, ":material/memory:"),
               "Électricité +60 %": ({"mult_prix_elec": 1.6}, ":material/bolt:"),
               "Budget -25 %": ({"mult_budget": 0.75}, ":material/savings:"),
               "Câble international coupé": ({"mult_capacite_internationale": 0.2}, ":material/cable:"),
               "Deadlines avancées d'1 jour": ({"decalage_deadline_jours": 1}, ":material/event_upcoming:"),
               "Durées +30 %": ({"mult_duree": 1.3}, ":material/hourglass_top:"),
               "Panne du site de Tunis": ({"panne_site": "TUN", "jour_panne": 5}, ":material/domain_disabled:")}
    with st.container(key="presets"):
        cols = st.columns(3)
        for i, (nom, (sc, ic)) in enumerate(presets.items()):
            if cols[i % 3].button(nom, width="stretch", icon=ic, key=f"preset_{i}"):
                run_and_store({"nom": nom, **sc})
    section("Scénario personnalisé", "LABORATOIRE", "composez vos propres hypothèses")
    with st.form("scen"):
        a, b, c = st.columns(3, gap="large")
        nom = a.text_input("Nom du scénario", "Mon scénario")
        mb = a.slider("Budget d'achat GPU", 0.5, 1.5, 1.0, 0.05)
        me = a.slider("Prix de l'électricité", 0.5, 2.5, 1.0, 0.1)
        mi = b.slider("Capacité des liens internationaux", 0.0, 1.5, 1.0, 0.1)
        md = b.slider("Durée des entraînements", 0.7, 1.5, 1.0, 0.05)
        dd = b.slider("Avancer les deadlines (jours)", 0, 3, 0)
        co2 = c.slider("Prix du carbone (TND/t)", 0, 300, int(ss.data["params"]["m7"]["prix_co2_t"]), 10)
        mt = c.slider("Techniciens disponibles", 0.5, 2.0, 1.0, 0.5)
        pools = current()["m1"]["pools"].pool.tolist() if current() else []
        pannes = c.multiselect("Serveurs en panne (1 nœud par pool choisi)", pools)
        sp = a.selectbox("Site entier en panne", ["Aucun"] + ss.data["sites"].id.tolist())
        jp = b.slider("Jour de la panne de site", 1, int(ss.data["params"]["general"]["nb_jours"]), 5)
        if st.form_submit_button("Lancer ce scénario", type="primary"):
            run_and_store({"nom": nom, "mult_budget": mb, "mult_prix_elec": me, "mult_capacite_internationale": mi, "mult_duree": md,
                           "decalage_deadline_jours": dd, "prix_co2_t": co2, "mult_techniciens": mt, "pannes": {p: 1 for p in pannes},
                           **({"panne_site": sp, "jour_panne": jp} if sp != "Aucun" else {})})
    if ss.scenarios:
        comp = pd.DataFrame({n: r["kpi"] for n, r in ss.scenarios.items()})
        num = comp.T.astype(float).reset_index(names="scénario")
        section("Comparaison des scénarios", "RÉSULTATS", f"{len(ss.scenarios)} scénario(s) résolu(s)")

        # radar : chaque axe normalisé sur le meilleur scénario (1 = meilleur)
        axes = {"Valeur livrée": ("Valeur livrée (kTND)", True), "Équité": ("Équité entre équipes", True),
                "Utilisation GPU": ("Utilisation GPU", True), "Jobs planifiés": ("Jobs planifiés", True),
                "Sobriété énergie": ("Coût énergie (TND)", False), "Bas carbone": ("CO2 (t)", False),
                "Coût d'exploitation": ("Coût d'exploitation hebdo (TND)", False)}
        fig = go.Figure()
        for i, row in num.iterrows():
            vals = []
            for col, up in axes.values():
                ser = num[col]
                if up:
                    vals.append(row[col] / ser.max() if ser.max() else 1)
                else:
                    vals.append(ser.min() / row[col] if row[col] else 1)
            c = PAL[i % len(PAL)]
            fig.add_scatterpolar(r=vals + vals[:1], theta=list(axes) + list(axes)[:1], name=row["scénario"], line=dict(color=c, width=2),
                                 fill="toself", fillcolor=c + "26", marker=dict(size=6, line=dict(width=1, color="#fffdf9")))
        fig.update_layout(title="Profil des scénarios (1 = meilleur scénario sur l'axe)", polar=dict(radialaxis=dict(range=[0, 1.05])),
                          legend=dict(orientation="h", y=-0.08), margin=dict(l=80, r=80, t=70, b=50))
        c0, c1 = st.columns([1.1, 1])
        with c0:
            chart(fig, height=500)
        with c1:
            chart(px.bar(num, x="scénario", y="Valeur livrée (kTND)", color="scénario", title="Valeur des projets livrés (kTND)")
                  .update_layout(showlegend=False), height=500)
        c2, c3 = st.columns(2)
        with c2:
            chart(px.bar(num.melt(id_vars="scénario", value_vars=["Coût énergie (TND)", "Coût transfert (TND)", "Coût maintenance (TND)"]),
                         x="scénario", y="value", color="variable", color_discrete_sequence=[AMBER, CYAN, PINK],
                         title="Coûts d'exploitation hebdomadaires").update_layout(legend=dict(orientation="h", y=-0.25), yaxis_title="TND"), height=440)
        with c3:
            chart(px.bar(num.melt(id_vars="scénario", value_vars=["Jobs planifiés", "Jobs reportés", "Jobs en retard"]), x="scénario", y="value",
                         color="variable", barmode="group", color_discrete_sequence=[MINT, AMBER, CORAL], title="Jobs")
                  .update_layout(legend=dict(orientation="h", y=-0.25), yaxis_title=""), height=440)
        chart(px.bar(num, x="scénario", y="CO2 (t)", color_discrete_sequence=[MINT], title="Émissions de CO₂ (t)"), height=340)
        section("Tableau comparatif", "DÉTAIL")
        st.dataframe(comp.map(lambda v: fmt(v) if isinstance(v, float) else str(v)), width="stretch")
        st.download_button("Exporter la comparaison (Excel)", export.comparison_to_excel(comp), file_name="comparaison_scenarios.xlsx",
                           icon=":material/download:")
