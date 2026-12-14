"""Génère le compte rendu PDF du projet (HTML + KaTeX, imprimé par Microsoft Edge en mode headless).

Usage (depuis la racine du projet, avec le venv du projet) :
    python docs/rapport/build_report.py

1. relance toute la chaîne M1 -> M8 sur les scénarios du rapport (résultats réels, pas recopiés) ;
2. lit les membres du groupe dans docs/rapport/membres.json (photos dans docs/rapport/photos/) ;
3. découpe les captures d'écran de docs/captures_interface/ en morceaux de la hauteur d'une page ;
4. écrit docs/rapport/rapport.html puis docs/Rapport_complet_GPU_Cloud_Optimizer.pdf.
"""
import html as H
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core import data, pipeline  # noqa: E402
from run_pipeline import SCENARIOS  # noqa: E402

HERE = Path(__file__).resolve().parent
CAPS = ROOT / "docs" / "captures_interface"
BUILD = HERE / "build"
OUT_HTML = HERE / "rapport.html"
OUT_PDF = ROOT / "docs" / "Rapport_complet_GPU_Cloud_Optimizer.pdf"
EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]


# ---------------------------------------------------------------- outils
def fr(x, dec=0):
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s


def pct(x, dec=0):
    return fr(100 * x, dec) + " %"


def table(head, rows, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


def sidebar_edge(im):
    """Abscisse de la bordure droite de la barre latérale (changement de fond)."""
    g = np.asarray(im.convert("L"), dtype=np.int16)[20]
    ref = g[40]
    for x in range(120, im.size[0] // 2):
        if abs(int(g[x]) - int(ref)) > 6:
            return x + 2
    return 0


def split_capture(path, max_h=2350, crop_sidebar=False):
    """Découpe une capture haute en morceaux, en coupant sur des lignes vides de la zone principale."""
    im = Image.open(path).convert("RGB")
    if crop_sidebar:
        x = sidebar_edge(im)
        im = im.crop((x, 0, im.size[0], im.size[1]))
    w, h = im.size
    g = np.asarray(im.convert("L"), dtype=np.int16)
    x0, x1 = (int(0.05 * w) if crop_sidebar else int(0.24 * w)), int(0.97 * w)
    blank = (g[:, x0:x1].max(axis=1) - g[:, x0:x1].min(axis=1)) < 8
    parts, top = [], 0
    while h - top > max_h:
        cut = top + max_h
        y = cut
        while y > top + max_h * 0.45 and not blank[y]:
            y -= 1
        if y <= top + max_h * 0.45:
            y = cut
        parts.append((top, y))
        top = y
    parts.append((top, h))
    out = []
    for i, (a, b) in enumerate(parts):
        zone = g[a:b, x0:x1]
        if b - a < 60 or (zone.max(axis=1) - zone.min(axis=1) >= 8).sum() < 25:
            continue  # morceau vide
        p = BUILD / f"{path.stem}_{i}.png"
        im.crop((0, a, w, b)).save(p, optimize=True)
        out.append(p)
    return out


def figure(stem, caption, crop_sidebar=False):
    path = CAPS / f"{stem}.png"
    if not path.exists():
        return f'<p class="warn">Capture manquante : {stem}.png</p>'
    parts = split_capture(path, max_h=2000 if crop_sidebar else 2350, crop_sidebar=crop_sidebar)
    blocks = []
    for i, p in enumerate(parts):
        cap = caption if len(parts) == 1 else f"{caption} ({i + 1}/{len(parts)})"
        blocks.append(f'<figure class="shot"><img src="build/{p.name}"><figcaption>{cap}</figcaption></figure>')
    return "".join(blocks)


# ---------------------------------------------------------------- calculs
SCENS = SCENARIOS + [{"nom": "Carbone 150 TND/t", "prix_co2_t": 150}]
SCEN_DESC = {
    "Référence": "Données de base, aucun paramètre modifié.",
    "Panne 1 nœud H100": "Un serveur H100 du pool de Tunis est indisponible (pannes = {TUN-H100 : 1}).",
    "Électricité +60 %": "Tous les tarifs d'électricité multipliés par 1,6 (M4, M6, M7).",
    "Budget -25 %": "Budget d'achat des GPU ramené de 3 M à 2,25 M TND (M1).",
    "Câble international coupé": "Capacité des liens internationaux réduite à 20 % (câble Bizerte–Marseille endommagé, M5).",
    "Deadlines avancées 1 j": "Toutes les dates limites avancées d'un jour (M6).",
    "Durées +30 %": "Durées d'entraînement sous-estimées : +30 % sur tous les jobs (M1 à M6).",
    "Panne du site de Tunis": "Le data center de Tunis tombe en panne au jour 5 : ses serveurs s'arrêtent (M6) et il ne réplique plus après le jour 4 (M9).",
    "Carbone 150 TND/t": "Prix du carbone porté de 40 à 150 TND/t (M7).",
}


def run_all():
    d = data.load_folder()
    res = {}
    for sc in SCENS:
        r = pipeline.run(d, sc)
        print(f"  {sc['nom']:<28} {r['status']}")
        res[sc["nom"]] = r
    return d, res


# ---------------------------------------------------------------- schémas
def pipeline_svg():
    import ui  # noqa: E402  (le même schéma que dans l'interface)
    captured = []
    ui.html = lambda s: captured.append(s)
    ui.pipeline_svg(done=True, animate=False)
    return captured[0]


ARCHI_SVG = """
<svg class="archi" viewBox="0 0 1000 470" xmlns="http://www.w3.org/2000/svg">
<defs><marker id="a2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#1e1e1c"/></marker></defs>
<g font-family="IBM Plex Sans, sans-serif" font-size="13" fill="#1e1e1c">
<text x="20" y="22" font-weight="600" fill="#5f5d57" font-size="12">DONNÉES</text>
<rect x="20" y="34" width="220" height="120" fill="#fff" stroke="#1e1e1c"/>
<text x="34" y="58" font-weight="600">data/</text>
<text x="34" y="80">11 tables CSV</text><text x="34" y="100">donnees_completes.xlsx</text><text x="34" y="120">parametres.json</text><text x="34" y="140" fill="#5f5d57">ou import dans l'interface</text>
<text x="300" y="22" font-weight="600" fill="#5f5d57" font-size="12">CALCUL (core/)</text>
<rect x="300" y="34" width="400" height="300" fill="#fff" stroke="#1e1e1c"/>
<rect x="320" y="50" width="160" height="40" fill="#f3f1ec" stroke="#8a877f"/><text x="332" y="75">data.py · chargement</text>
<rect x="520" y="50" width="160" height="40" fill="#f3f1ec" stroke="#8a877f"/><text x="532" y="75">common.py · horizon</text>
<rect x="320" y="110" width="360" height="150" fill="#fff" stroke="#8a877f" stroke-dasharray="4 3"/>
<text x="332" y="130" fill="#5f5d57" font-size="12">9 modèles gurobipy, une fonction solve() chacun</text>
<g font-size="12">
<rect x="332" y="138" width="74" height="32" fill="#fff" stroke="#1e1e1c"/><text x="345" y="159">m1_flotte</text>
<rect x="416" y="138" width="74" height="32" fill="#fff" stroke="#1e1e1c"/><text x="424" y="159">m2_projets</text>
<rect x="500" y="138" width="74" height="32" fill="#fff" stroke="#1e1e1c"/><text x="507" y="159">m3_quotas</text>
<rect x="584" y="138" width="84" height="32" fill="#fff" stroke="#1e1e1c"/><text x="590" y="159">m4_affectation</text>
<rect x="332" y="178" width="74" height="32" fill="#fff" stroke="#1e1e1c"/><text x="338" y="199">m5_transfert</text>
<rect x="416" y="178" width="74" height="32" fill="#fff" stroke="#1e1e1c"/><text x="420" y="199">m6_ordonnanc.</text>
<rect x="500" y="178" width="74" height="32" fill="#fff" stroke="#1e1e1c"/><text x="508" y="199">m7_energie</text>
<rect x="584" y="178" width="84" height="32" fill="#fff" stroke="#1e1e1c"/><text x="588" y="199">m8_maintenance</text>
<rect x="332" y="218" width="84" height="32" fill="#fff" stroke="#1e1e1c"/><text x="337" y="239">m9_resilience</text>
</g>
<rect x="320" y="276" width="220" height="44" fill="#1d4e6e"/><text x="332" y="303" fill="#fff">pipeline.py · enchaîne M1 → M9 + KPI</text>
<rect x="560" y="276" width="120" height="44" fill="#f3f1ec" stroke="#8a877f"/><text x="572" y="303">export.py · Excel</text>
<text x="770" y="22" font-weight="600" fill="#5f5d57" font-size="12">PRÉSENTATION</text>
<rect x="770" y="34" width="210" height="160" fill="#fff" stroke="#1e1e1c"/>
<text x="784" y="58" font-weight="600">app.py + ui.py</text>
<text x="784" y="80">Streamlit : 11 pages</text><text x="784" y="100">KPI, cartes Folium,</text><text x="784" y="120">graphiques Plotly, Gantt</text><text x="784" y="140">tableaux éditables</text><text x="784" y="160">scénarios, export</text>
<rect x="770" y="230" width="210" height="90" fill="#fff" stroke="#1e1e1c"/>
<text x="784" y="254" font-weight="600">run_pipeline.py</text>
<text x="784" y="276">ligne de commande :</text><text x="784" y="296">8 scénarios → results/</text>
<line x1="240" y1="94" x2="318" y2="70" stroke="#1e1e1c" marker-end="url(#a2)"/>
<line x1="540" y1="298" x2="558" y2="298" stroke="#1e1e1c" marker-end="url(#a2)"/>
<line x1="700" y1="290" x2="768" y2="120" stroke="#1e1e1c" marker-end="url(#a2)"/>
<line x1="700" y1="300" x2="768" y2="276" stroke="#1e1e1c" marker-end="url(#a2)"/>
<path d="M875 194 L875 214 L500 214" fill="none" stroke="#8a877f" stroke-dasharray="4 3"/>
<text x="20" y="380" font-weight="600" fill="#5f5d57" font-size="12">FLUX D'UNE EXÉCUTION</text>
<g font-size="12.5">
<rect x="20" y="392" width="150" height="56" fill="#fff" stroke="#1e1e1c"/><text x="32" y="415">1. Données chargées</text><text x="32" y="433" fill="#5f5d57">ou modifiées</text>
<rect x="190" y="392" width="150" height="56" fill="#fff" stroke="#1e1e1c"/><text x="202" y="415">2. Scénario choisi</text><text x="202" y="433" fill="#5f5d57">paramètres modifiés</text>
<rect x="360" y="392" width="170" height="56" fill="#fff" stroke="#1e1e1c"/><text x="372" y="415">3. pipeline.run()</text><text x="372" y="433" fill="#5f5d57">M1 … M9 résolus</text>
<rect x="550" y="392" width="200" height="56" fill="#fff" stroke="#1e1e1c"/><text x="562" y="415">4. Résultats en session</text><text x="562" y="433" fill="#5f5d57">un dictionnaire par scénario</text>
<rect x="770" y="392" width="210" height="56" fill="#fff" stroke="#1e1e1c"/><text x="782" y="415">5. Affichage + comparaison</text><text x="782" y="433" fill="#5f5d57">export Excel</text>
<line x1="170" y1="420" x2="188" y2="420" stroke="#1e1e1c" marker-end="url(#a2)"/>
<line x1="340" y1="420" x2="358" y2="420" stroke="#1e1e1c" marker-end="url(#a2)"/>
<line x1="530" y1="420" x2="548" y2="420" stroke="#1e1e1c" marker-end="url(#a2)"/>
<line x1="750" y1="420" x2="768" y2="420" stroke="#1e1e1c" marker-end="url(#a2)"/>
</g></g></svg>
"""


# ---------------------------------------------------------------- modèles mathématiques
def model_block(code, titre, typ, probleme, ensembles, parametres, variables, objectif, contraintes, sortie, taille):
    cons = "".join(f"<tr><td class='cn'>({code}.{i + 1})</td><td class='cf'>$$\\textstyle {c}$$</td><td class='cd'>{dsc}</td></tr>"
                   for i, (c, dsc) in enumerate(contraintes))
    t = taille
    return f"""
<section class="model">
<h3>{code} · {titre} <span class="typ">{typ}</span></h3>
<p>{probleme}</p>
<div class="grid2">
<div><h4>Ensembles</h4><ul>{''.join(f'<li>{e}</li>' for e in ensembles)}</ul></div>
<div><h4>Variables de décision</h4><ul>{''.join(f'<li>{v}</li>' for v in variables)}</ul></div>
</div>
<h4>Paramètres</h4><ul class="cols">{''.join(f'<li>{p}</li>' for p in parametres)}</ul>
<h4>Fonction objectif</h4><div class="obj">$${objectif}$$</div>
<h4>Contraintes</h4><table class="cons">{cons}</table>
<p class="out"><b>Transmis à la suite de la chaîne :</b> {sortie}<br>
<b>Taille de l'instance résolue (référence) :</b> {t['variables']} variables dont {t['entieres']} entières, {t['contraintes']} contraintes.</p>
</section>"""


def models(r):
    T = {k: r[k]["taille"] for k in ["m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8", "m9"]}
    out = []
    out.append(model_block(
        "M1", "Achat de la flotte GPU", "PLNE · sac à dos multidimensionnel",
        "L'opérateur dispose d'un budget d'investissement et doit décider combien de serveurs (8 GPU chacun) de chaque type acheter "
        "et sur quel site les installer. Chaque site est limité en racks et en puissance électrique (PUE compris). La flotte doit couvrir "
        "la demande prévisionnelle d'heures de calcul par classe de mémoire, et contenir au moins une grande grappe 80 Go (gros jobs LLM) "
        "et un pool 80 Go sur un site souverain (données de santé et bancaires).",
        ["$g \\in G$ : types de GPU (H100, A100, L40S, RTX 4090)", "$s \\in S$ : sites (Tunis, Sfax, Marseille) ; $S^{souv} \\subset S$ sites souverains",
         "$c \\in C = \\{80, 48, 24\\}$ : classes de mémoire (Go)", "$G_c = \\{g : mem_g \\ge c\\}$"],
        ["$c_g$ : prix d'un serveur (TND)", "$v_g$ : vitesse (équivalent A100)", "$P_g$ : puissance d'un GPU (kW)", "$p_0 = 1{,}2$ kW : puissance hors GPU d'un serveur",
         "$R_s$ : racks disponibles", "$W_s$ : puissance maximale (kW)", "$PUE_s$ : efficacité énergétique du site", "$B$ : budget (3 000 000 TND)",
         "$H = 168$ h : horizon ; $\\rho = 0{,}85$ : taux d'utilisation", "$\\underline n_g, \\overline n_g$ : bornes sur le nombre de serveurs",
         "$D_c$ : demande prévisionnelle (h A100-éq.) de la classe $c$", "$N^{80} = 3$, $N^{48} = 4$ : minimums de serveurs par mémoire ; $K = 3$ : taille d'une grande grappe"],
        ["$n_{gs} \\in \\mathbb{Z}_+$, $n_{gs} \\le \\overline n_g$ : serveurs de type $g$ sur le site $s$",
         "$b_{gs} \\in \\{0,1\\}$ : le pool $(g,s)$ est une grande grappe", "$b'_{gs} \\in \\{0,1\\}$ : le pool $(g,s)$ est un pool souverain",
         "$u_c \\in \\mathbb{Z}_+$, $u_c \\le D_c$ : capacité utile servie à la classe $c$",
         "Capacité (expression) : $\\mathrm{Cap}_c = \\sum_{g \\in G_c} \\sum_s 8\\, v_g H \\rho \\, n_{gs}$"],
        "\\max \\; \\sum_{c} u_c \\;+\\; 0{,}01\\,\\mathrm{Cap}_{24} \\;-\\; 10^{-6} \\sum_{g,s} c_g\\, n_{gs}",
        [("\\sum_s n_{gs} \\ge \\underline n_g \\quad \\forall g", "nombre minimum de serveurs par type"),
         ("\\sum_g n_{gs} \\le R_s \\quad \\forall s", "racks disponibles"),
         ("\\sum_g (8P_g + p_0)\\, PUE_s\\, n_{gs} \\le W_s \\quad \\forall s", "puissance électrique du site"),
         ("\\sum_{g,s} c_g\\, n_{gs} \\le B", "budget d'investissement"),
         ("\\sum_{g \\in G_{80}} \\sum_s n_{gs} \\ge N^{80}, \\;\\; \\sum_{g \\in G_{48}} \\sum_s n_{gs} \\ge N^{48}", "parc minimal de GPU à grande mémoire"),
         ("n_{gs} \\ge K\\, b_{gs}, \\;\\; \\sum_{g \\in G_{80}} \\sum_s b_{gs} \\ge 1", "au moins une grappe 80 Go d'au moins 3 serveurs"),
         ("n_{gs} \\ge 2\\, b'_{gs}, \\;\\; \\sum_{g \\in G_{80}} \\sum_{s \\in S^{souv}} b'_{gs} \\ge 1", "au moins un pool 80 Go souverain d'au moins 2 serveurs"),
         ("u_{80} \\le \\mathrm{Cap}_{80}, \\;\\; u_{80} + u_{48} \\le \\mathrm{Cap}_{48}, \\;\\; u_{80}+u_{48}+u_{24} \\le \\mathrm{Cap}_{24}", "imbrication des classes : un GPU 80 Go sert aussi les jobs 48 et 24 Go")],
        "liste des pools (site, type, nœuds, mémoire, vitesse, PUE, souveraineté) et capacité de chaque pool en h A100-éq.", T["m1"]))
    out.append(model_block(
        "M2", "Sélection des projets IA", "PLNE · sac à dos multi-contraintes",
        "Les 5 équipes proposent 16 projets, chacun composé de jobs d'entraînement. La demande dépasse la capacité : il faut choisir le "
        "portefeuille de valeur maximale qui tient dans la capacité de la flotte achetée en M1, par classe de mémoire et pour les données "
        "sensibles, en respectant les prérequis (P02 exige P01), les exclusivités (P07 ou P08) et en servant chaque équipe au moins une fois.",
        ["$p \\in P$ : projets ; $e \\in E$ : équipes ; $P_e$ : projets de l'équipe $e$", "$P^{sens} \\subset P$ : projets à données sensibles",
         "$X \\subset P \\times P$ : paires de projets exclusifs", "$j \\in J_p$ : jobs du projet $p$"],
        ["$V_p$ : valeur du projet (kTND)", "$h_p = \\sum_{j \\in J_p} n_j d_j$ : heures A100-éq. demandées", "$h^{80}_p$, $h^{48}_p$ : heures des jobs exigeant plus de 48 Go / plus de 24 Go",
         "$K, K^{80}, K^{48}, K^{souv}, K^{souv80}$ : capacités issues de M1", "$\\alpha = 0{,}9$ : marge de capacité", "$pre(p)$ : projet prérequis", "$m_e = 1$ : minimum de projets par équipe"],
        ["$x_p \\in \\{0,1\\}$ : le projet $p$ est retenu"],
        "\\max \\; \\sum_{p \\in P} V_p\\, x_p",
        [("\\sum_p h_p x_p \\le \\alpha K", "capacité totale"),
         ("\\sum_p h^{80}_p x_p \\le \\alpha K^{80}, \\;\\; \\sum_p h^{48}_p x_p \\le \\alpha K^{48}", "capacité par classe de mémoire"),
         ("\\sum_{p \\in P^{sens}} h_p x_p \\le \\alpha K^{souv}, \\;\\; \\sum_{p \\in P^{sens}} h^{80}_p x_p \\le \\alpha K^{souv80}", "souveraineté des données"),
         ("x_p \\le x_{pre(p)} \\quad \\forall p", "prérequis"),
         ("x_p + x_q \\le 1 \\quad \\forall (p,q) \\in X", "projets exclusifs"),
         ("\\sum_{p \\in P_e} x_p \\ge m_e \\quad \\forall e", "chaque équipe a au moins un projet"),
         ("x_p = 0 \\;\\text{ si un job de } p \\text{ ne tient sur aucun pool}", "faisabilité technique (mémoire, nombre de GPU, souveraineté)")],
        "liste des projets retenus (et donc des jobs à placer).", T["m2"]))
    out.append(model_block(
        "M3", "Quotas d'heures GPU par équipe", "PL · équité max-min",
        "M3 décide combien d'heures GPU chaque équipe peut consommer, par type de GPU et par jour. L'objectif principal est l'équité : "
        "maximiser le taux de satisfaction minimal $\\lambda$ commun à toutes les équipes, puis, à équité égale, servir les équipes prioritaires. "
        "Les heures sont facturées en interne et limitées par le budget de chaque équipe. Ces quotas encadrent ensuite l'affectation (M4).",
        ["$e \\in E'$ : équipes ayant au moins un projet retenu", "$g \\in G'$ : types de GPU achetés en M1", "$G'_{80}, G'_{48}$ : types à 80 Go et à 48 Go ou plus",
         "$t \\in \\{1,\\dots,7\\}$ : jours"],
        ["$D_e, D^{80}_e, D^{48}_e$ : demande de l'équipe (h A100-éq.)", "$K_g$ : capacité hebdomadaire du type $g$ (M1)", "$\\pi_g$ : prix interne (TND/h)",
         "$B_e$ : budget interne de l'équipe", "$w_e$ : priorité de l'équipe", "$\\Omega = 2000$ : poids de l'équité", "$0{,}35$ : part maximale d'une journée (lissage)"],
        ["$a_{egt} \\ge 0$ : heures allouées à l'équipe $e$ sur le type $g$ le jour $t$", "$\\lambda \\in [0,1]$ : niveau d'équité"],
        "\\max \\; \\Omega\\, \\lambda + \\sum_{e,g,t} w_e\\, a_{egt}",
        [("\\sum_e a_{egt} \\le K_g / 7 \\quad \\forall g,t", "capacité journalière par type"),
         ("\\sum_{g,t} a_{egt} \\le D_e \\quad \\forall e", "pas plus que la demande"),
         ("\\sum_{g,t} a_{egt} \\ge \\lambda D_e \\quad \\forall e", "équité globale"),
         ("\\sum_{g \\in G'_{80},t} a_{egt} \\ge \\lambda D^{80}_e, \\;\\; \\sum_{g \\in G'_{48},t} a_{egt} \\ge \\lambda D^{48}_e \\quad \\forall e", "équité par classe de mémoire"),
         ("\\sum_{g,t} \\pi_g\\, a_{egt} \\le B_e \\quad \\forall e", "budget interne"),
         ("\\sum_g a_{egt} \\le 0{,}35\\, D_e \\quad \\forall e,t", "lissage sur la semaine")],
        "quotas $Q_{eg} = \\sum_t a_{egt}$ par équipe et type, et prix ombre des budgets (valeur d'un dinar de budget supplémentaire).", T["m3"]))
    out.append(model_block(
        "M4", "Affectation des jobs aux pools", "PLNE · affectation généralisée",
        "Chaque job des projets retenus doit être placé sur un pool (site, type de GPU) compatible : mémoire suffisante, assez de GPU, "
        "site souverain si les données sont sensibles. La durée dépend de la vitesse du GPU. Le coût combine l'énergie, le rapatriement "
        "des données si le dataset est dans une autre région, et la durée pondérée par la valeur. Les quotas de M3 sont respectés avec une "
        "tolérance de 10 % ; un dépassement reste possible mais pénalisé par paquets de 10 h.",
        ["$j \\in J$ : jobs des projets retenus ; $e(j)$ : équipe du job", "$q \\in Q$ : pools issus de M1 ; $g(q)$, $s(q)$ : type et site du pool",
         "$A = \\{(j,q) : mem_q \\ge m_j,\\; 8N_q \\ge n_j,\\; souv_q = 1 \\text{ ou } sens_j = 0\\}$ : couples compatibles"],
        ["$n_j$ : nombre de GPU ; $d_j$ : durée sur A100 (h) ; $h_j = n_j d_j$", "$\\Delta = 4$ h : durée d'un créneau",
         "$d_{jq} = \\lceil d_j / (v_{g(q)}\\Delta) \\rceil$ : durée en créneaux sur le pool $q$", "$N_q$ : serveurs disponibles du pool ; $\\rho = 0{,}85$",
         "$C_{jq} = n_j P_q\\, \\Delta d_{jq}\\, PUE_q\\, \\bar\\pi + \\tau_j \\kappa_{jq} + 2\\,\\Delta d_{jq} V_j/100$ : coût estimé",
         "$\\bar\\pi = 0{,}4$ TND/kWh ; $\\tau_j$ taille du dataset ; $\\kappa_{jq} = 15$ si le dataset est dans une autre région, 1 sinon",
         "$Q_{eg}$ : quotas de M3 ; tolérance $0{,}1$", "$pred(j)$ : job prédécesseur (reprise d'un checkpoint)"],
        ["$x_{jq} \\in \\{0,1\\}$, $(j,q) \\in A$ : le job $j$ tourne sur le pool $q$", "$\\varepsilon_{eg} \\in \\mathbb{Z}_+$ : dépassement du quota (paquets de 10 h)"],
        "\\min \\; \\sum_{(j,q) \\in A} C_{jq}\\, x_{jq} + 400 \\sum_{e,g} \\varepsilon_{eg}",
        [("\\sum_{q:(j,q) \\in A} x_{jq} = 1 \\quad \\forall j", "chaque job est affecté une fois"),
         ("\\sum_j n_j\\, \\Delta d_{jq}\\, x_{jq} \\le 8N_q \\cdot 168 \\cdot \\rho \\quad \\forall q", "capacité hebdomadaire du pool"),
         ("\\sum_{j: e(j)=e} \\sum_{q: g(q)=g} h_j\\, x_{jq} \\le 1{,}1\\, Q_{eg} + 10\\, \\varepsilon_{eg} \\quad \\forall e,g", "quotas de M3"),
         ("\\sum_{q: s(q)=s} x_{jq} = \\sum_{q: s(q)=s} x_{pred(j),q} \\quad \\forall j, s", "localité des checkpoints : même site que le prédécesseur")],
        "pool, site, durée en créneaux et dataset de chaque job.", T["m4"]))
    out.append(model_block(
        "M5", "Transfert des datasets", "PL · flot multi-produits à coût minimum, indexé par jour",
        "Une fois les jobs placés, chaque couple (dataset, site de calcul) devient un produit à acheminer depuis sa source (laboratoire, "
        "hôpital, usine, cloud européen) à travers le réseau (point d'échange tunisien, station de Bizerte, câble sous-marin vers Marseille). "
        "Les liens ont une capacité journalière et un coût au téraoctet. Les données sensibles ne doivent jamais emprunter un lien international. "
        "Le modèle cherche à livrer tôt les données les plus urgentes au moindre coût ; un volume non livré est autorisé mais très pénalisé.",
        ["$k \\in K$ : produits (dataset, site) issus de M4 ; $o_k$ source, $s_k$ destination", "$a = (i,l) \\in \\mathcal{A}$ : arcs du réseau ; $\\mathcal{A}_k$ arcs utilisables par $k$ (sans les arcs internationaux si $k$ est sensible)",
         "$v \\in V_k$ : nœuds de transit du produit $k$", "$t \\in \\{0,\\dots,6\\}$ : jours"],
        ["$u_a$ : capacité (To/jour) ; $c_a$ : coût (TND/To)", "$\\sigma_k$ : taille du dataset (To)", "$\\delta_k$ : date limite la plus proche des jobs qui l'utilisent",
         "$\\beta = 3$ : poids de l'arrivée précoce", "$M = 10^4$ : pénalité par To non livré"],
        ["$f_{kat} \\ge 0$ : flux du produit $k$ sur l'arc $a$ le jour $t$", "$A_{kt} \\ge 0$ : volume arrivé à destination le jour $t$", "$r_k \\ge 0$ : volume non livré"],
        "\\min \\; \\sum_{k,a,t} c_a\\, f_{kat} + \\beta \\sum_{k,t} \\frac{(t+1)\\, A_{kt}}{\\delta_k} + M \\sum_k r_k",
        [("\\sum_{a \\in \\delta^-(v)} f_{kat} = \\sum_{a \\in \\delta^+(v)} f_{kat} \\quad \\forall k, v \\in V_k, t", "conservation du flot aux nœuds de transit"),
         ("A_{kt} = \\sum_{a \\in \\delta^-(s_k)} f_{kat} \\quad \\forall k,t", "volume arrivé au data center"),
         ("\\sum_t A_{kt} + r_k = \\sigma_k \\quad \\forall k", "livraison du dataset complet"),
         ("\\sum_k f_{kat} \\le u_a \\quad \\forall a,t", "capacité journalière des liens"),
         ("f_{kat} = 0 \\quad \\forall a \\notin \\mathcal{A}_k", "données sensibles : aucun lien international")],
        "jour d'arrivée complète de chaque dataset, converti en date de disponibilité $r_j$ (créneau) de chaque job.", T["m5"]))
    out.append(model_block(
        "M6", "Ordonnancement des entraînements", "PLM · modèle indexé par le temps",
        "La semaine est découpée en 42 créneaux de 4 h. Pour chaque job placé, on choisit son créneau de démarrage après l'arrivée de ses "
        "données (M5) et après la fin de son prédécesseur, sans dépasser le nombre de GPU du pool. Un job peut être reporté à la semaine "
        "suivante (pénalité forte) ; un retard sur la date limite est pénalisé selon la valeur du projet. Les serveurs sont allumés et éteints "
        "(variables entières) avec un coût d'allumage et une consommation de veille.",
        ["$j \\in J$ : jobs ; $q(j)$ : pool du job ; $i = pred(j)$ : prédécesseur", "$q \\in Q$ : pools", "$t \\in T = \\{0,\\dots,41\\}$ : créneaux de 4 h"],
        ["$r_j$ : créneau de disponibilité (M5)", "$p_j$ : durée en créneaux (M4)", "$\\bar d_j$ : créneau limite ($6 \\times$ jour limite)", "$n_j$ : GPU ; $V_j$ : valeur du projet",
         "$N_q$ : serveurs disponibles (moins les pannes)", "$c^{on} = 120$ TND : coût d'allumage", "$e_q = p_0\\, \\Delta\\, PUE_q\\, \\bar\\pi$ : coût d'un serveur allumé sur un créneau", "$\\omega = 50$ : pénalité de report"],
        ["$s_{jt} \\in \\{0,1\\}$, $t \\in [r_j, |T| - p_j]$ : le job $j$ démarre en $t$", "$\\rho_j \\in \\{0,1\\}$ : le job est reporté", "$T_j \\ge 0$ : retard (créneaux)",
         "$k_{qt} \\in \\mathbb{Z}_+$ : serveurs allumés ; $z_{qt} \\ge 0$ : allumages", "Début (expression) : $S_j = \\sum_t t\\, s_{jt}$"],
        "\\min \\; \\sum_j V_j T_j + \\omega \\sum_j V_j \\rho_j + \\sum_{q,t} \\left(c^{on} z_{qt} + e_q\\, k_{qt}\\right) + 0{,}01 \\sum_j S_j",
        [("\\sum_t s_{jt} + \\rho_j = 1 \\quad \\forall j", "le job démarre une fois ou est reporté"),
         ("T_j \\ge S_j + p_j - \\bar d_j - |T|\\, \\rho_j \\quad \\forall j", "retard sur la date limite"),
         ("\\rho_j \\ge \\rho_i, \\;\\; S_j \\ge S_i + p_i - |T|\\, \\rho_j \\quad \\forall j, i = pred(j)", "précédence et report en chaîne"),
         ("\\sum_{j: q(j)=q} n_j \\sum_{u = t-p_j+1}^{t} s_{ju} \\le 8\\, k_{qt} \\quad \\forall q,t", "GPU occupés ≤ GPU des serveurs allumés"),
         ("k_{qt} \\le N_q \\quad \\forall q,t", "serveurs disponibles"),
         ("z_{qt} \\ge k_{qt} - k_{q,t-1} \\quad \\forall q,t", "comptage des allumages")],
        "Gantt, charge informatique (kW) par site et par créneau (vers M7), GPU occupés par pool et par créneau (vers M8), jobs planifiés et leurs checkpoints (vers M9).", T["m6"]))
    out.append(model_block(
        "M7", "Gestion de l'énergie", "PL · dispatch avec stockage",
        "À partir de la charge planifiée par M6 (multipliée par le PUE du site), le module décide à chaque créneau combien acheter au réseau "
        "(tarif heures pleines / creuses), combien produire en solaire, quand charger ou décharger la batterie, et quelle part flexible de la "
        "charge (15 %) décaler dans la journée. Le coût du carbone s'ajoute au prix de l'électricité ; le délestage n'est permis qu'en dernier recours.",
        ["$s \\in S$ : sites ; $t \\in T$ : créneaux ; $T_d$ : créneaux du jour $d$"],
        ["$L_{st} = PUE_s \\times$ charge IT (M6) en kW", "$p_{st}$ : tarif (TND/kWh) ; $\\gamma_s$ : intensité carbone (g/kWh) ; $\\sigma = 40$ TND/t",
         "$W_s$ : puissance souscrite ; $PV_s$ : solaire installé (kWc) ; $\\varphi_t$ : facteur solaire", "$E_s$ : capacité batterie (kWh) ; $\\bar P_s$ : puissance batterie (kW) ; $\\eta = 0{,}92$",
         "$\\phi = 0{,}15$ : part flexible ; $\\Delta = 4$ h ; $M = 5$ TND/kWh délesté"],
        ["$g_{st}, pv_{st}, ch_{st}, dch_{st}, soc_{st}, l_{st} \\ge 0$ : réseau, solaire, charge, décharge, état de charge, délestage", "$\\delta_{st} \\in [-\\phi L_{st},\\, 2\\phi L_{st}]$ : décalage de charge"],
        "\\min \\; \\sum_{s,t} \\Delta \\left( p_{st}\\, g_{st} + \\sigma\\, \\frac{\\gamma_s\\, g_{st}}{10^6} + M\\, l_{st} \\right)",
        [("g_{st} + pv_{st} + dch_{st} - ch_{st} + l_{st} = L_{st} + \\delta_{st} \\quad \\forall s,t", "équilibre offre / demande"),
         ("g_{st} \\le W_s, \\;\\; pv_{st} \\le PV_s\\, \\varphi_t, \\;\\; ch_{st}, dch_{st} \\le \\bar P_s, \\;\\; soc_{st} \\le E_s", "bornes physiques"),
         ("soc_{st} = soc_{s,t-1} + \\Delta \\left(\\eta\\, ch_{st} - dch_{st}/\\eta\\right), \\;\\; soc_{s,-1} = 0{,}5\\, E_s", "dynamique de la batterie"),
         ("\\sum_{t \\in T_d} \\delta_{st} = 0 \\quad \\forall s, d", "la charge décalée est rendue dans la journée"),
         ("soc_{s,|T|-1} \\ge 0{,}5\\, E_s \\quad \\forall s", "batterie à mi-charge en fin de semaine")],
        "profil de puissance par site et créneau (charge après décalage), utilisé par M8 pour placer les interventions sur l'infrastructure.", T["m7"]))
    out.append(model_block(
        "M8", "Planification de la maintenance", "PLM · ordonnancement à ressources",
        "Huit interventions (firmware, refroidissement, onduleurs, test de reprise…) doivent être faites dans leur fenêtre de jours. Une "
        "intervention sur des GPU coûte les heures GPU qu'elle interrompt (lues dans M6) ; une intervention sur le site coûte selon la charge "
        "du site à ce moment (lue dans M7). Les techniciens travaillent sur les créneaux de 8 h, 12 h et 16 h ; en dehors, il faut payer des "
        "heures supplémentaires.",
        ["$k \\in \\mathcal{K}$ : interventions (celles dont la cible existe dans la flotte) ; $s(k)$ : site", "$T_k$ : créneaux de démarrage dans la fenêtre", "$T^{ouv}$ : créneaux ouvrés"],
        ["$p_k$ : durée (créneaux) ; $\\tau_k$ : techniciens requis", "$R_s$ : techniciens du site", "$c^{hs} = 180$ TND : coût d'un technicien en heures sup. sur un créneau",
         "$C_{kt} = \\sum_{u=t}^{t+p_k-1} c_k(u)$ : coût d'interruption", "$c_k(u) = \\Delta \\cdot 6 \\cdot \\mathrm{GPU}^{occ}_{k,u}$ (cible GPU) ou $400\\, L_{s,u} / \\max_u L_{s,u}$ (cible site)"],
        ["$y_{kt} \\in \\{0,1\\}$, $t \\in T_k$ : l'intervention $k$ démarre en $t$", "$o_{st} \\ge 0$ : techniciens en heures supplémentaires"],
        "\\min \\; \\sum_{k,t} C_{kt}\\, y_{kt} + c^{hs} \\sum_{s,t} o_{st}",
        [("\\sum_{t \\in T_k} y_{kt} = 1 \\quad \\forall k", "chaque intervention est réalisée une fois dans sa fenêtre"),
         ("\\sum_{k: s(k)=s} \\tau_k \\sum_{u=t-p_k+1}^{t} y_{ku} \\le R_s\\, \\mathbb{1}[t \\in T^{ouv}] + o_{st} \\quad \\forall s,t", "capacité en techniciens")],
        "plan d'interventions (créneau, coût d'interruption), transmis à M9 avec le reste de la chaîne.", T["m8"]))
    out.append(model_block(
        "M9", "Sécurité et résilience des données", "PLNE · réplication sous budget",
        "Une panne de site ferait perdre les checkpoints des jobs en cours (calcul à refaire) et les datasets livrés (transfert à refaire). "
        "Le module choisit, pour chaque checkpoint planifié par M6 (site issu de M4) et chaque dataset livré par M5, un site de copie, ou "
        "accepte de le laisser sans copie. Les copies consomment le stockage libre du site d'arrivée, la bande passante des liens de "
        "réplication et un budget hebdomadaire ; les données sensibles ne sont copiées que sur un site souverain (Tunis ↔ Sfax). "
        "Dans le scénario « panne d'un site au jour $J$ », le site touché ne peut répliquer que pendant les $J-1$ premiers jours et ses éléments "
        "sont pondérés plus fortement ; M6 éteint aussi ses serveurs à partir de ce jour.",
        ["$i \\in I$ : éléments à protéger (checkpoints, datasets) ; $s(i)$ : site d'origine", "$K$ : sites ; $L$ : liens de réplication $(s,k)$",
         "$K_i = \\{k \\ne s(i) : (s(i),k) \\in L$, et $k$ souverain si $i$ est sensible$\\}$"],
        ["$v_i$ : taille (To) : $n_j \\times 40$ Go pour un checkpoint, volume livré pour un dataset",
         "$\\pi_i$ : perte si $i$ est perdu : $n_j\\, h_j \\times 6$ TND (heures GPU à refaire) ou $150\\, v_i$ TND (retransfert)",
         "$\\omega_i = 3$ si $s(i)$ est le site menacé, 1 sinon", "$C_k$ : stockage libre du site $k$ (capacité − données déjà présentes)",
         "$D_{sk} = 0{,}5 \\times$ débit$_{sk} \\times$ jours disponibles : bande passante réservée à la réplication",
         "$c_{ik} = v_i\\,(cs_k + cl_{s(i)k})$ : coût de stockage et de transfert ; $f_k$ : coût d'activation du site $k$ ; $B = 3\\,000$ TND"],
        ["$y_{ik} \\in \\{0,1\\}$, $k \\in K_i$ : $i$ est copié sur $k$", "$z_k \\in \\{0,1\\}$ : le site $k$ reçoit des copies", "$u_i \\in \\{0,1\\}$ : $i$ reste sans copie"],
        "\\min \\; \\sum_k f_k z_k + \\sum_{i,k} c_{ik}\\, y_{ik} + \\sum_i \\omega_i\\, \\pi_i\\, u_i",
        [("\\sum_{k \\in K_i} y_{ik} + u_i = 1 \\quad \\forall i", "une copie au plus, sinon l'élément est exposé"),
         ("y_{ik} \\le z_k \\quad \\forall i, k \\in K_i", "activation du site de réplication"),
         ("\\sum_i v_i\\, y_{ik} \\le C_k \\quad \\forall k", "stockage libre"),
         ("\\sum_{i : s(i)=s} v_i\\, y_{ik} \\le D_{sk} \\quad \\forall (s,k) \\in L", "bande passante des liens de réplication"),
         ("\\sum_k f_k z_k + \\sum_{i,k} c_{ik}\\, y_{ik} \\le B", "budget de réplication")],
        "plan de réplication (site de copie de chaque élément) et simulation de la panne de chaque site : perte avec et sans réplication, jobs relançables ailleurs.", T["m9"]))
    return "".join(out)


# ---------------------------------------------------------------- document
CSS = r"""
@page{size:A4;margin:16mm 16mm 16mm 16mm}
*{box-sizing:border-box}
body{font-family:'IBM Plex Sans',system-ui,sans-serif;color:#1e1e1c;font-size:10.3pt;line-height:1.5;margin:0}
h1,h2,h3,h4{font-family:'Source Serif 4',Georgia,serif;font-weight:600;color:#1e1e1c;break-after:avoid}
h2{font-size:18pt;margin:0 0 10px;padding-bottom:5px;border-bottom:1.5px solid #1e1e1c;break-before:page}
h3{font-size:13pt;margin:20px 0 6px}
h4{font-size:10.5pt;margin:12px 0 4px;font-family:'IBM Plex Sans',sans-serif;color:#1d4e6e}
p{margin:0 0 8px;text-align:justify}
ul{margin:2px 0 8px;padding-left:18px} li{margin:1px 0}
ul.cols{columns:2;column-gap:28px}
.cover{height:262mm;display:flex;flex-direction:column;justify-content:space-between}
.cover .top{border-top:3px solid #1e1e1c;padding-top:12px;font-size:10pt;color:#5f5d57}
.cover h1{font-size:30pt;line-height:1.12;margin:40px 0 10px}
.cover .sub{font-size:13pt;color:#3d3c38;max-width:150mm}
.cover .meta{font-size:10pt;color:#5f5d57;border-top:1px solid #d8d5cc;padding-top:10px}
.members{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:14px}
.member{text-align:center}
.member .ph{width:100%;aspect-ratio:3/4;border:1px solid #8a877f;display:flex;align-items:center;justify-content:center;color:#8a877f;font-size:9pt;overflow:hidden;background:#f6f5f1}
.member img{width:100%;height:100%;object-fit:cover}
.member .nm{margin-top:6px;font-weight:600;font-size:10pt}
table{border-collapse:collapse;width:100%;margin:6px 0 12px;font-size:9pt;break-inside:auto}
th{background:#ecebe5;text-align:left;font-weight:600;border-bottom:1px solid #1e1e1c}
th,td{padding:4px 7px;border-bottom:1px solid #d8d5cc;vertical-align:top}
tr{break-inside:avoid}
td.r,th.r{text-align:right}
table.num td:not(:first-child),table.num th:not(:first-child){text-align:right;font-variant-numeric:tabular-nums}
.model{margin-top:26px;padding-top:6px;border-top:1px solid #d8d5cc}
.model h4,.obj,.out{break-inside:avoid}
.model .grid2{break-inside:avoid}
.typ{font-family:'IBM Plex Sans',sans-serif;font-size:9pt;font-weight:500;color:#1d4e6e;border:1px solid #1d4e6e;padding:1px 6px;margin-left:6px;vertical-align:middle}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:22px}
.obj{border-left:3px solid #1d4e6e;background:#f6f5f1;padding:2px 10px;margin:4px 0 6px}
table.cons{font-size:9.6pt} table.cons td{border-bottom:1px solid #ecebe5;vertical-align:middle;padding:1px 6px}
td.cn{width:52px;color:#5f5d57;white-space:nowrap} td.cd{width:31%;color:#3d3c38;font-size:8.8pt}
td.cf .katex-display{margin:3px 0;text-align:left} td.cf .katex-display>.katex{text-align:left}
.out{background:#f6f5f1;border:1px solid #d8d5cc;padding:7px 10px;font-size:9.4pt;margin-top:8px}
.katex{font-size:1.03em}
figure{margin:8px 0 14px;break-inside:avoid}
figure img{width:100%;border:1px solid #bdb9ae;display:block}
figcaption{font-size:8.8pt;color:#5f5d57;margin-top:4px;text-align:center}
.shot img{max-height:236mm;object-fit:contain}
.diagram{border:1px solid #d8d5cc;padding:10px}
.pipe text{font-family:'Instrument Sans',sans-serif}
.pipe .code{font-size:13px;font-weight:600}.pipe .ttl{font-size:14px}.pipe .typ{font-size:11px;fill:#5f5d57;border:0;padding:0;margin:0}
.pipe .lab{font-size:11.5px;font-style:italic;fill:#5f5d57}.pipe-cap{font-size:8.6pt;color:#5f5d57;margin-top:4px}
.pipe-wrap svg,.archi{width:100%}
.pipe-wrap{border:0;padding:0}
.toc{columns:1;font-size:10.5pt} .toc li{margin:3px 0}
.note{font-size:9pt;color:#5f5d57}
.warn{color:#b5473a}
.kv{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid #d8d5cc;margin:8px 0 12px}
.kv div{padding:7px 10px;border-left:1px solid #d8d5cc}.kv div:first-child{border-left:0}
.kv b{display:block;font-size:13pt;font-weight:500;font-variant-numeric:tabular-nums}.kv span{font-size:8.6pt;color:#5f5d57}
.avoid{break-inside:avoid}
"""


def build():
    BUILD.mkdir(exist_ok=True)
    print("Résolution des scénarios…")
    d, res = run_all()
    ref = res["Référence"]
    k = {n: r["kpi"] for n, r in res.items() if r.get("status") == "ok"}

    # --- membres
    membres = json.loads((HERE / "membres.json").read_text(encoding="utf-8"))
    cards = []
    for m in membres:
        ph = HERE / m.get("photo", "")
        img = f'<img src="{H.escape(m["photo"])}">' if m.get("photo") and ph.is_file() else "Photo d'identité"
        cards.append(f'<div class="member"><div class="ph">{img}</div><div class="nm">{H.escape(m["prenom"])} {H.escape(m["nom"])}</div></div>')
    members_html = f'<div class="members">{"".join(cards)}</div>'

    # --- tableaux de données
    S, E, G = d["sites"], d["equipes"], d["gpu_types"]
    sites_t = table(["Site", "Racks", "P. max (kW)", "PUE", "CO₂ (g/kWh)", "Solaire (kWc)", "Batterie (kWh)", "Souverain"],
                    [[s.nom, s.racks_max, s.puissance_max_kW, fr(s.pue, 2), s.co2_g_kWh, s.pv_kWc, s.batterie_kWh, "oui" if s.souverain else "non"] for s in S.itertuples()], "num")
    gpu_t = table(["Type", "Mémoire (Go)", "Vitesse (A100-éq.)", "kW / GPU", "Prix d'un serveur 8 GPU (TND)"],
                  [[g.nom, g.memoire_GB, fr(g.vitesse_A100eq, 1), fr(g.puissance_kW, 2), fr(g.prix_noeud_TND)] for g in G.itertuples()], "num")
    eq_t = table(["Équipe", "Priorité", "Budget interne (TND)", "Projets candidats"],
                 [[e.nom, fr(e.priorite, 1), fr(e.budget_interne_TND), int((d["projets"].equipe == e.id).sum())] for e in E.itertuples()], "num")
    data_files = table(["Fichier", "Contenu", "Lignes"], [
        ["gpu_types.csv", "types de GPU : mémoire, vitesse, puissance, prix", len(G)], ["sites.csv", "data centers : racks, puissance, PUE, CO₂, solaire, batterie, techniciens, stockage", len(S)],
        ["equipes.csv", "équipes IA : priorité, budget interne", len(E)], ["projets.csv", "projets : valeur, deadline, prérequis, exclusivité, sensibilité", len(d["projets"])],
        ["jobs.csv", "jobs : GPU, durée sur A100, mémoire, dataset, prédécesseur", len(d["jobs"])], ["datasets.csv", "datasets : taille (To), nœud source", len(d["datasets"])],
        ["reseau_noeuds.csv / reseau_arcs.csv", "réseau de transfert : capacité (To/jour), coût, lien international", f'{len(d["reseau_noeuds"])} / {len(d["reseau_arcs"])}'],
        ["tarifs.csv", "prix de l'électricité et facteur solaire par site et tranche de 4 h", len(d["tarifs"])], ["maintenance.csv", "interventions : site, cible, durée, techniciens, fenêtre", len(d["maintenance"])],
        ["liens_replication.csv", "liens de réplication entre sites : débit (To/jour), coût (TND/To), international", len(d["liens_replication"])],
        ["parametres.json", "paramètres des 9 modèles (budget, pénalités, rendements…)", "—"]])
    io_t = table(["Module", "Problème", "Type", "Reçoit", "Transmet"],
                 [["M1", "Achat de la flotte GPU", "PLNE", "données", "pools (site, type, nœuds), capacités"], ["M2", "Sélection des projets", "PLNE", "capacités (M1)", "projets retenus"],
                  ["M3", "Quotas par équipe", "PL", "M1, M2", "quotas Q[équipe, type], prix ombre"], ["M4", "Affectation des jobs", "PLNE", "M1, M2, M3", "pool et durée de chaque job"],
                  ["M5", "Transfert des datasets", "PL", "M4", "date de disponibilité des jobs"], ["M6", "Ordonnancement", "PLM", "M1, M4, M5", "Gantt, charge kW, GPU occupés"],
                  ["M7", "Énergie", "PL", "M6", "profil de puissance par site"], ["M8", "Maintenance", "PLM", "M1, M6, M7", "plan d'interventions"],
                  ["M9", "Sécurité et résilience", "PLNE", "M1, M4, M5, M6", "plan de réplication, perte si panne"]])

    # --- résultats de référence
    r1, r2, r3, r4, r5, r6, r7, r8, r9 = (ref[f"m{i}"] for i in range(1, 10))
    pools_t = table(["Pool", "Serveurs", "GPU", "Capacité (h A100-éq.)", "Investissement (TND)"],
                    [[p.pool, p.noeuds, p.gpus, fr(p.capacite_A100eq_h), fr(p.investissement)] for p in r1["pools"].itertuples()], "num")
    pr = r2["projets"]
    ecartes = pr[pr.retenu == 0]
    syn = r3["synthese"]
    syn_t = table(["Équipe", "Demande (h)", "Allouées (h)", "Satisfaction", "Prix ombre du budget"],
                  [[s.equipe, fr(s.demande), fr(s.allouees), pct(s.satisfaction, 1), fr(r3["prix_ombre_budget"][s.equipe], 3)] for s in syn.itertuples()], "num")
    aff = r4["affectation"]
    aff_t = table(["Pool", "Jobs affectés", "GPU·h"],
                  [[q, ", ".join(g.job), fr((g.nb_gpu * g.duree_h).sum())] for q, g in aff.groupby("pool")], "")
    tps = ref["temps"]
    size_t = table(["Module", "Type", "Variables", "dont entières", "Contraintes", "Statut", "Temps (s)"],
                   [[f"M{i}", t, ref[f"m{i}"]["taille"]["variables"], ref[f"m{i}"]["taille"]["entieres"], ref[f"m{i}"]["taille"]["contraintes"],
                     ref[f"m{i}"]["status"], fr(tps[f"m{i}"], 2)] for i, t in zip(range(1, 10), ["PLNE", "PLNE", "PL", "PLNE", "PL", "PLM", "PL", "PLM", "PLNE"])], "num")
    m8_t = table(["Intervention", "Site", "Cible", "Créneau", "Coût d'interruption (TND)"],
                 [[t.nom, t.site, t.cible, slot_lbl(t.debut_slot), fr(t.cout_interruption, 1)] for t in r8["planning"].itertuples()], "num")
    m9_t = table(["Site en panne", "Éléments", "Volume (To)", "Perte sans réplication (TND)", "Perte avec le plan M9 (TND)", "Checkpoints", "Jobs relançables"],
                 [[s.site, s.elements, fr(s.volume_TB, 1), fr(s.perte_sans_replication), fr(s.perte_avec_replication), s.checkpoints, s.jobs_relancables]
                  for s in r9["impact"].itertuples()], "num")

    # --- scénarios
    scen_def = table(["Scénario", "Modification", "Modules touchés en premier"],
                     [[n, SCEN_DESC[n], first_mod(sc)] for n, sc in ((s["nom"], s) for s in SCENS)])
    cols = [("Projets retenus", "Projets", 0), ("Valeur livrée (kTND)", "Valeur livrée (kTND)", 0), ("Équité entre équipes", "Équité", None),
            ("Jobs planifiés", "Planifiés", 0), ("Jobs reportés", "Reportés", 0), ("Jobs en retard", "En retard", 0), ("Données non livrées (TB)", "Non livré (To)", 1),
            ("Coût énergie (TND)", "Énergie (TND)", 0), ("CO2 (t)", "CO₂ (t)", 2), ("Protection des données", "Protection", None),
            ("Perte si panne de site (TND)", "Perte panne (TND)", 0), ("Coût d'exploitation hebdo (TND)", "Exploitation (TND/sem.)", 0)]
    scen_rows = []
    for n, kk in k.items():
        row = [n]
        for key, _, dec in cols:
            v = kk[key]
            row.append(pct(v) if dec is None else fr(v, dec))
        scen_rows.append(row)
    scen_t = table(["Scénario"] + [c[1] for c in cols], scen_rows, "num")
    kr = k["Référence"]

    def delta(n, key):
        return k[n][key] - kr[key]

    ana = analysis(k, kr, delta, res)

    kv = (f'<div class="kv"><div><b>{fr(kr["Investissement GPU (TND)"])}</b><span>TND investis ({kr["GPU installés"]:.0f} GPU)</span></div>'
          f'<div><b>{kr["Projets retenus"]:.0f} / {len(pr)}</b><span>projets retenus</span></div>'
          f'<div><b>{fr(kr["Valeur livrée (kTND)"])} kTND</b><span>valeur livrée</span></div>'
          f'<div><b>{fr(sum(tps.values()), 2)} s</b><span>pour résoudre les 9 modèles</span></div></div>')

    captures = "".join([
        "<h3>Accueil et données</h3><p>La page d'accueil présente le contexte, le schéma de la chaîne et les indicateurs du scénario affiché. "
        "Les données s'importent depuis un classeur Excel complet ou table par table (CSV, XLSX, JSON) et se modifient directement dans les tableaux.</p>",
        figure("00_accueil_avant", "Figure 4 — Accueil avant la première résolution (aucun scénario en mémoire)"),
        figure("01_accueil", "Figure 5 — Accueil après « Lancer la chaîne complète » : indicateurs du scénario de référence et temps de résolution par module (barre latérale)"),
        "<h3>Pages des modules</h3><p>Chaque module a sa page : rappel du problème, entrées et sorties, indicateurs, panneau « Modifier » "
        "(tableaux et paramètres du module, puis relance de toute la chaîne), graphiques et tableau détaillé des résultats.</p>",
        figure("02_m1", "Figure 6 — M1 : carte des sites, serveurs achetés par site et par type, détail des pools", crop_sidebar=True),
        figure("03_m2", "Figure 7 — M2 : valeur des projets en fonction des heures GPU demandées (retenus / écartés)", crop_sidebar=True),
        figure("04_m3", "Figure 8 — M3 : quotas par équipe et type de GPU, demande contre allocation, profil journalier, prix ombre", crop_sidebar=True),
        figure("05_m4", "Figure 9 — M4 : répartition site → pool → job et tableau des affectations", crop_sidebar=True),
        figure("06_m5", "Figure 10 — M5 : réseau de transfert coloré selon la saturation des liens, volumes arrivés par jour", crop_sidebar=True),
        figure("07_m6", "Figure 11 — M6 : diagramme de Gantt par pool (traits noirs = dates limites) et GPU occupés", crop_sidebar=True),
        figure("08_m7", "Figure 12 — M7 : bilan de puissance (réseau, solaire, batterie, charge décalée, prix) et état de charge de la batterie", crop_sidebar=True),
        figure("09_m8", "Figure 13 — M8 : interventions de maintenance placées dans les creux d'activité", crop_sidebar=True),
        figure("10_m9", "Figure 14 — M9 : copies planifiées entre sites, perte en cas de panne de chaque site avec et sans réplication, plan détaillé", crop_sidebar=True),
        "<h3>Scénarios et comparaison</h3><p>Sept scénarios prédéfinis se lancent en un clic ; un formulaire permet de composer un scénario "
        "personnalisé (budget, prix de l'électricité, capacité internationale, durées, deadlines, prix du carbone, techniciens, pannes de serveurs, panne d'un site entier). "
        "Tous les scénarios résolus sont comparés sur un radar normalisé, des graphiques et un tableau exportable.</p>",
        figure("11_scénarios", "Figure 15 — Page Scénarios après le lancement des 7 scénarios prédéfinis : 8 scénarios comparés"),
    ])

    doc = TEMPLATE
    rep = {
        "%%MEMBRES%%": members_html, "%%DATAFILES%%": data_files, "%%SITES%%": sites_t, "%%GPU%%": gpu_t, "%%EQUIPES%%": eq_t,
        "%%PIPE%%": pipeline_svg(), "%%IO%%": io_t, "%%MODELS%%": models(ref), "%%ARCHI%%": ARCHI_SVG, "%%CAPTURES%%": captures,
        "%%SIZE%%": size_t, "%%KV%%": kv, "%%POOLS%%": pools_t, "%%SYN%%": syn_t, "%%AFF%%": aff_t, "%%M8%%": m8_t, "%%M9%%": m9_t,
        "%%SCENDEF%%": scen_def, "%%SCEN%%": scen_t, "%%ANALYSE%%": ana,
        "%%REF_TXT%%": reference_text(ref, kr, pr, ecartes, d),
        "%%NB_PROJ%%": str(len(pr)), "%%NB_JOBS%%": str(len(d["jobs"])),
    }
    for a, b in rep.items():
        doc = doc.replace(a, b)
    doc = doc.replace("%%CSS%%", CSS)
    OUT_HTML.write_text(doc, encoding="utf-8")
    print("HTML :", OUT_HTML)
    edge = next((e for e in EDGE if Path(e).exists()), shutil.which("msedge"))
    if not edge:
        print("Microsoft Edge introuvable : ouvrez rapport.html dans un navigateur et imprimez en PDF.")
        return
    subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=25000",
                    "--run-all-compositor-stages-before-draw", f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, timeout=180)
    print("PDF  :", OUT_PDF)


def slot_lbl(t):
    jours = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    return f"{jours[t // 6]} {(t % 6) * 4:02d} h"


def first_mod(sc):
    if "panne_site" in sc:
        return "M6 (serveurs arrêtés) puis M7 à M9"
    if "pannes" in sc or "mult_budget" in sc:
        return "M1 (flotte) puis toute la chaîne"
    if "mult_duree" in sc:
        return "M1 à M6 (demande en heures)"
    if "mult_prix_elec" in sc:
        return "M4, M6, M7"
    if "mult_capacite_internationale" in sc:
        return "M5 puis M6 à M8"
    if "decalage_deadline_jours" in sc:
        return "M6 puis M7, M8"
    if "prix_co2_t" in sc:
        return "M7 puis M8"
    return "—"


def reference_text(ref, kr, pr, ecartes, d):
    r1, r2, r3, r6, r7, r8 = ref["m1"], ref["m2"], ref["m3"], ref["m6"], ref["m7"], ref["m8"]
    pools = r1["pools"]
    po = r3["prix_ombre_budget"]
    top = max(po, key=po.get)
    exc = ", ".join(f"{e.id} ({e.nom})" for e in ecartes.itertuples())
    k7 = r7["kpi"]
    achats = ", ".join(f"{p.noeuds} serveur{'s' if p.noeuds > 1 else ''} {p.type} à {p.site}" for p in pools.itertuples())
    return (
        f"<p><b>M1.</b> Avec un budget de {fr(r1['kpi']['budget'])} TND, le modèle achète {achats}, "
        f"soit {r1['kpi']['gpus']} GPU pour {fr(r1['kpi']['investissement'])} TND ({pct(r1['kpi']['investissement'] / r1['kpi']['budget'], 1)} du budget). "
        f"La capacité utile ({fr(r1['kpi']['capacite_A100eq_h'])} h A100-éq.) couvre {pct(r1['kpi']['couverture_demande'])} de la demande prévisionnelle par classe de mémoire. "
        "Le H100 domine : il est le plus cher par serveur mais le moins cher par heure de calcul (2,5 fois un A100), ce qui économise racks et puissance. "
        "Sfax ne reçoit aucun serveur : Tunis, souverain et assez puissant, suffit pour les données sensibles.</p>"
        f"<p><b>M2.</b> {kr['Projets retenus']:.0f} projets sur {len(pr)} sont retenus pour {fr(r2['kpi']['valeur_retenue'])} kTND ; projet écarté : {exc}. "
        f"La flotte est chargée à {pct(r2['kpi']['taux_charge'])} de sa capacité.</p>"
        f"<p><b>M3.</b> Le niveau d'équité atteint λ = {pct(r3['kpi']['equite'], 1)} : toutes les équipes sont servies à 100 % sauf l'équipe {top}, "
        f"limitée par son budget interne (prix ombre {fr(po[top], 3)}, contre {fr(min(po.values()), 3)} pour les autres). "
        "Augmenter ce budget serait donc la mesure la plus rentable pour l'équité.</p>"
        f"<p><b>M4.</b> Les {ref['m4']['kpi']['jobs']} jobs sont affectés ; les jobs à données sensibles restent à Tunis (site souverain). Les jobs qui se contentent "
        f"de 24 Go de mémoire (détecteur de défauts textiles, synthèse vocale) partent sur les RTX 4090 de Marseille, ce qui libère les H100 de Tunis pour les gros modèles. Un dépassement de quotas de {fr(ref['m4']['kpi']['depassement_quota_h'])} h est accepté : les quotas de M3 sont calculés en heures A100-équivalent "
        "par type, alors que les jobs sont indivisibles.</p>"
        f"<p><b>M5.</b> {fr(ref['m5']['kpi']['TB_transferes'], 1)} To sont acheminés pour {fr(ref['m5']['kpi']['cout_transfert'], 1)} TND ; le dernier dataset arrive le jour {ref['m5']['kpi']['jour_arrivee_max']}. "
        "Le plus gros dataset (images Sentinel-2, 25 To, stockées à Francfort) n'arrive complètement à Tunis que le jour 4 : "
        "le câble Marseille–Bizerte ne transporte que 12 To par jour.</p>"
        f"<p><b>M6.</b> {r6['kpi']['jobs_planifies']} jobs sont planifiés, {r6['kpi']['jobs_en_retard']} en retard ; "
        f"{'job reporté : ' + ', '.join(r6['reportes']) if r6['reportes'] else 'aucun job reporté'} (le pool H100 est saturé et le report coûte moins que le retard d'un projet plus valorisé). "
        f"L'utilisation moyenne des GPU sur la semaine est de {pct(kr['Utilisation GPU'])}.</p>"
        f"<p><b>M7.</b> La facture d'énergie passe de {fr(k7['cout_sans_optimisation'])} TND (achat au réseau sans optimisation) à {fr(k7['cout_energie'])} TND, soit "
        f"{pct(k7['economie'] / k7['cout_sans_optimisation'])} d'économie. Le solaire couvre {pct(k7['part_solaire'])} de la charge ; la batterie se charge en heures creuses "
        f"et la charge flexible est décalée hors des heures pleines. Émissions : {fr(k7['co2_t'], 2)} t de CO₂, sans aucun délestage.</p>"
        f"<p><b>M8.</b> Les {r8['kpi']['taches']} interventions applicables sont placées sans heures supplémentaires pour un coût d'interruption de {fr(r8['kpi']['cout_interruption'])} TND : "
        "les mises à jour de firmware tombent dans des créneaux où les GPU ciblés sont libres.</p>"
        f"<p><b>M9.</b> {fr(ref['m9']['kpi']['volume_replique_TB'], 1)} To sont copiés pour {fr(ref['m9']['kpi']['cout_replication'])} TND ; "
        f"{pct(ref['m9']['kpi']['protection'])} de la valeur exposée est protégée et {ref['m9']['kpi']['elements_non_proteges']} éléments restent sans copie. "
        f"La contrainte limitante est la bande passante qui sort de Tunis, pas le budget : Tunis porte presque toutes les données. Une panne de Tunis coûterait "
        f"{fr(ref['m9']['kpi']['perte_panne'])} TND au lieu de {fr(ref['m9']['kpi']['perte_panne_sans'])} TND sans réplication. Les données sensibles ne peuvent "
        "être copiées qu'à Sfax, seul autre site souverain ; les autres sont réparties entre Sfax et Marseille selon le coût du lien et la place libre.</p>")


def analysis(k, kr, delta, res):
    def g(n, key):
        return k[n][key] if n in k else float("nan")
    p = []
    n = "Panne 1 nœud H100"
    p.append(f"<p><b>Panne d'un serveur H100.</b> La perte d'un serveur réduit la capacité en amont : M2 retient {g(n, 'Projets retenus'):.0f} projets au lieu de {kr['Projets retenus']:.0f} "
             f"et la valeur livrée baisse de {fr(-delta(n, 'Valeur livrée (kTND)'))} kTND ({pct(-delta(n, 'Valeur livrée (kTND)') / kr['Valeur livrée (kTND)'])}). "
             f"Moins de projets signifie aussi une demande plus facile à servir : l'équité monte à {pct(g(n, 'Équité entre équipes'))}. C'est l'effet de chaîne attendu : "
             "une panne au niveau de l'infrastructure se traduit dès la sélection des projets, et pas seulement en retards.</p>")
    n = "Électricité +60 %"
    p.append(f"<p><b>Électricité +60 %.</b> Le plan informatique ne change pas (mêmes projets, {g(n, 'Jobs planifiés'):.0f} jobs planifiés) : l'énergie pèse peu face à la valeur des projets. "
             f"Le coût de l'énergie passe de {fr(kr['Coût énergie (TND)'])} à {fr(g(n, 'Coût énergie (TND)'))} TND, et M7 compense en partie en exploitant davantage la batterie "
             f"et le décalage (économie de {fr(g(n, 'Économie énergie (TND)'))} TND contre {fr(kr['Économie énergie (TND)'])} TND en référence).</p>")
    n = "Budget -25 %"
    p.append(f"<p><b>Budget −25 %.</b> M1 change de stratégie : il achète {g(n, 'GPU installés'):.0f} GPU (contre {kr['GPU installés']:.0f}) mais moins rapides. "
             f"Plus de GPU ne veut pas dire plus de calcul : {g(n, 'Projets retenus'):.0f} projets, valeur livrée {fr(g(n, 'Valeur livrée (kTND)'))} kTND "
             f"({pct(delta(n, 'Valeur livrée (kTND)') / kr['Valeur livrée (kTND)'])}), {g(n, 'Jobs en retard'):.0f} jobs en retard. "
             "Ce scénario montre l'intérêt de raisonner en heures A100-équivalent plutôt qu'en nombre de GPU.</p>")
    n = "Câble international coupé"
    p.append(f"<p><b>Câble international coupé.</b> Avec 20 % de la capacité des liens internationaux, {fr(g(n, 'Données non livrées (TB)'), 1)} To ne peuvent pas arriver dans la semaine. "
             f"Les jobs qui dépendent de données européennes sont reportés ({g(n, 'Jobs reportés'):.0f} reportés, {g(n, 'Jobs en retard'):.0f} en retard) et la valeur livrée baisse de "
             f"{fr(-delta(n, 'Valeur livrée (kTND)'))} kTND. M5 est le module qui encaisse le choc, mais l'effet se lit en M6.</p>")
    n = "Deadlines avancées 1 j"
    p.append(f"<p><b>Deadlines avancées d'un jour.</b> M6 réordonne les jobs pour limiter les dégâts : la valeur livrée ne change pas, mais {g(n, 'Jobs en retard'):.0f} jobs finissent "
             f"en retard ({fr(g(n, 'Retard cumulé (h)'))} h cumulées). La capacité est suffisante ; c'est la date d'arrivée des données (M5) qui empêche de commencer plus tôt.</p>")
    n = "Durées +30 %"
    p.append(f"<p><b>Durées +30 %.</b> C'est, avec la panne du site de Tunis, le scénario le plus pénalisant : la demande augmente partout, M2 ne retient que {g(n, 'Projets retenus'):.0f} projets, "
             f"la valeur livrée chute à {fr(g(n, 'Valeur livrée (kTND)'))} kTND ({pct(delta(n, 'Valeur livrée (kTND)') / kr['Valeur livrée (kTND)'])}) et l'équité tombe à "
             f"{pct(g(n, 'Équité entre équipes'))}. Il montre la sensibilité de la chaîne à l'estimation des durées d'entraînement, notre principale hypothèse.</p>")
    n = "Panne du site de Tunis"
    if n in k:
        r9 = res[n]["m9"]["kpi"]
        p.append(f"<p><b>Panne du site de Tunis (jour 5).</b> Les serveurs de Tunis s'arrêtent le jour 5 : M6 ne peut planifier que {g(n, 'Jobs planifiés'):.0f} jobs "
                 f"(contre {kr['Jobs planifiés']:.0f}), {g(n, 'Jobs reportés'):.0f} sont reportés et la valeur livrée tombe à {fr(g(n, 'Valeur livrée (kTND)'))} kTND "
                 f"({pct(delta(n, 'Valeur livrée (kTND)') / kr['Valeur livrée (kTND)'])}). Côté données, Tunis n'a que 4 jours pour répliquer : M9 copie "
                 f"{fr(r9['volume_replique_TB'], 1)} To et protège {pct(r9['protection'])} de la valeur exposée. La perte due à la panne est de {fr(r9['perte_panne'])} TND, "
                 f"contre {fr(r9['perte_panne_sans'])} TND sans réplication. Aucun job ne peut être relancé ailleurs pendant la semaine : Sfax, seul site autorisé "
                 "pour les données sensibles, n'a aucun GPU. Ce scénario montre l'intérêt d'installer au moins un petit pool à Sfax, ce que M1 ne fait pas "
                 "aujourd'hui car il ne connaît pas le risque de panne.</p>")
    n = "Carbone 150 TND/t"
    if n in k:
        p.append(f"<p><b>Carbone à 150 TND/t.</b> Seul M7 réagit directement : les émissions passent de {fr(kr['CO2 (t)'], 2)} à {fr(g(n, 'CO2 (t)'), 2)} t. "
                 "La marge de manœuvre est faible, car la charge est fixée par M6 et que le décalage reste limité à la journée.</p>")
    p.append("<p><b>Bilan.</b> Les scénarios confirment que les modules sont réellement couplés : une perturbation en amont (flotte, durées) "
             "se propage jusqu'à l'énergie, la maintenance et la protection des données, alors qu'une perturbation en aval (prix de l'électricité, carbone) reste absorbée "
             "par les derniers modules. Chaque scénario se résout en moins de 3 secondes, ce qui permet une utilisation interactive.</p>")
    return "".join(p)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Compte rendu · GPU Cloud Optimizer</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700..800&family=Instrument+Sans:wght@400;600;700&family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
 onload="renderMathInElement(document.body,{delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],throwOnError:false})"></script>
<style>%%CSS%%</style></head><body>

<section class="cover">
<div><div class="top">Projet de Recherche Opérationnelle · GL3 · Année universitaire 2026–2027</div>
<h1>GPU Cloud Optimizer</h1>
<div class="sub">Suite intégrée d'aide à la décision pour un cloud GPU dédié à l'entraînement de modèles d'IA : neuf modèles d'optimisation
Gurobi interconnectés et une interface Streamlit.</div></div>
<div><h3 style="margin-bottom:0">Membres du groupe</h3>%%MEMBRES%%</div>
<div class="meta">Compte rendu · Python 3.12, gurobipy, Streamlit · Décembre 2026</div>
</section>

<h2>Sommaire</h2>
<ol class="toc">
<li>Présentation des membres du groupe (page de garde)</li>
<li>Domaine, problématique et architecture globale</li>
<li>Modèles mathématiques des neuf problèmes</li>
<li>Architecture de l'application et présentation de l'interface</li>
<li>Scénarios testés, résultats et analyse</li>
<li>Limites du travail et perspectives d'amélioration</li>
<li>Annexe : preuves d'exécution et reproduction des résultats</li>
</ol>
<p class="note" style="margin-top:18px">Tous les chiffres de ce document sont recalculés au moment de sa génération par le script
<code>docs/rapport/build_report.py</code>, qui relance la chaîne complète sur chaque scénario. Les captures d'écran proviennent de l'application en cours d'exécution.</p>

<h2>1. Domaine, problématique et architecture globale</h2>
<h3>1.1 Domaine</h3>
<p>L'entraînement de modèles d'intelligence artificielle (grands modèles de langue, vision, parole, santé) repose sur des grappes de GPU
coûteuses, gourmandes en électricité et partagées entre plusieurs équipes. Nous considérons un opérateur tunisien de cloud GPU qui exploite
trois data centers (Tunis, Sfax et une colocation à Marseille) et entraîne chaque semaine les modèles de cinq équipes : NLP et LLM en derja,
vision par ordinateur, parole, IA santé, recommandation et fraude.</p>
%%SITES%%
%%GPU%%
%%EQUIPES%%
<h3>1.2 Problématique</h3>
<p>L'opérateur doit prendre une suite de décisions liées entre elles, de l'investissement jusqu'à l'exploitation quotidienne :</p>
<ul>
<li><b>Ressources rares et chères :</b> un serveur de 8 H100 coûte 820 000 TND ; le budget ne permet pas de tout acheter, et chaque site est limité en racks et en puissance.</li>
<li><b>Demande supérieure à l'offre :</b> les %%NB_PROJ%% projets candidats (%%NB_JOBS%% jobs) demandent plus d'heures GPU que la flotte ne peut en fournir ; il faut choisir et partager équitablement.</li>
<li><b>Contraintes techniques :</b> mémoire GPU minimale, nombre de GPU par job, enchaînement des phases d'entraînement (checkpoints), dates limites.</li>
<li><b>Souveraineté des données :</b> les données de santé et bancaires doivent rester en Tunisie et ne jamais emprunter un lien international.</li>
<li><b>Données volumineuses :</b> les datasets (jusqu'à 25 To) doivent être transférés sur un réseau à capacité limitée avant le début des entraînements.</li>
<li><b>Énergie et carbone :</b> l'électricité suit un tarif horaire ; le solaire, les batteries et le décalage de charge permettent de réduire la facture et les émissions.</li>
<li><b>Maintenance :</b> les interventions doivent se faire sans interrompre les entraînements et avec un nombre limité de techniciens.</li>
<li><b>Résilience :</b> une panne de site ne doit pas faire perdre les checkpoints ni les datasets ; les copies des données sensibles restent en Tunisie.</li>
</ul>
<p>Un modèle unique serait trop gros et difficile à maintenir. Nous avons donc découpé la décision en neuf sous-problèmes, chacun avec son
propre modèle mathématique, enchaînés de sorte que les résultats d'un module deviennent les paramètres des suivants. L'horizon opérationnel
est d'une semaine découpée en 42 créneaux de 4 heures.</p>
<h3>1.3 Architecture globale : interconnexion des modules</h3>
<figure class="diagram">%%PIPE%%<figcaption>Figure 1 — Schéma d'interconnexion des neuf modules (la même figure, animée, est affichée sur la page d'accueil de l'application)</figcaption></figure>
%%IO%%
<p>Les trois familles de programmes linéaires sont couvertes : PL (M3, M5, M7), PLNE (M1, M2, M4, M9) et PLM (M6, M8, qui mêlent variables
binaires, entières et continues). M3 et M4 sont complémentaires : M3 décide <i>combien</i> d'heures GPU chaque équipe peut consommer
(budget continu par jour et par type), M4 décide <i>où</i> tourne chaque job (choix binaire d'un pool) en respectant ces quotas.</p>
<h3>1.4 Données</h3>
<p>Toutes les données sont dans le dossier <code>data/</code> ; un classeur Excel unique regroupe toutes les tables et les paramètres,
et l'interface permet de les remplacer ou de les modifier.</p>
%%DATAFILES%%

<h2>2. Modèles mathématiques</h2>
<p>Pour chaque problème : description, ensembles, paramètres, variables de décision, fonction objectif et contraintes. Les notations
correspondent au code des fichiers <code>core/m1_flotte.py</code> à <code>core/m9_resilience.py</code> ; les valeurs numériques citées
sont celles de <code>data/parametres.json</code>.</p>
%%MODELS%%

<h2>3. Architecture de l'application et interface</h2>
<h3>3.1 Architecture logicielle</h3>
<p>L'application est écrite en Python et organisée en trois couches : les données, le calcul (un module Python par modèle d'optimisation,
plus un orchestrateur) et la présentation (interface Streamlit et script en ligne de commande). Chaque modèle expose une fonction
<code>solve(données, scénario, résultats des modules précédents)</code> qui construit le modèle gurobipy, le résout et renvoie un dictionnaire
(statut, tableaux de résultats, indicateurs, taille du modèle). Un scénario est un simple dictionnaire de modifications (multiplicateurs,
pannes, décalage des dates limites) lu par les modules concernés.</p>
<figure class="diagram">%%ARCHI%%<figcaption>Figure 2 — Architecture de l'application et déroulement d'une exécution</figcaption></figure>
<table><thead><tr><th>Fichier</th><th>Rôle</th></tr></thead><tbody>
<tr><td>app.py</td><td>interface Streamlit : navigation, 11 pages, import et édition des données, lancement des scénarios, export</td></tr>
<tr><td>ui.py</td><td>thème visuel, composants (en-têtes, indicateurs, schéma de la chaîne), gabarit des graphiques Plotly</td></tr>
<tr><td>core/data.py</td><td>chargement CSV / Excel / JSON, remplacement d'une table, modèle de classeur</td></tr>
<tr><td>core/common.py</td><td>horizon temporel (créneaux), durées effectives selon la vitesse du GPU</td></tr>
<tr><td>core/m1_flotte.py … m9_resilience.py</td><td>les neuf modèles gurobipy</td></tr>
<tr><td>core/pipeline.py</td><td>enchaînement M1 → M9, arrêt si un module est infaisable, indicateurs globaux</td></tr>
<tr><td>core/export.py</td><td>export Excel d'un scénario (une feuille par module) et de la comparaison</td></tr>
<tr><td>run_pipeline.py</td><td>exécution sans interface des scénarios, résultats dans <code>results/</code></td></tr>
</tbody></table>
<p><b>Technologies :</b> Python 3.12, gurobipy 14 (licence restreinte suffisante, chaque modèle restant sous 2 000 variables et contraintes),
pandas, Streamlit, Plotly (graphiques, Gantt), Folium / OpenStreetMap (cartes), openpyxl (export Excel).</p>
<h3>3.2 Taille des modèles et temps de résolution</h3>
%%SIZE%%
<h3>3.3 Présentation de l'interface</h3>
<p>Les captures suivantes ont été prises sur l'application en fonctionnement (navigateur Microsoft Edge, 1 500 px de large), après
résolution de la chaîne. Pour les pages des modules, la barre latérale (identique d'une page à l'autre) est retirée afin d'agrandir le contenu. La barre latérale donne accès aux 11 pages, lance la chaîne, choisit le scénario affiché, affiche le temps de
résolution de chaque module et exporte les résultats en Excel.</p>
%%CAPTURES%%

<h2>4. Scénarios testés, résultats et analyse</h2>
<h3>4.1 Scénarios</h3>
%%SCENDEF%%
<h3>4.2 Résultats du scénario de référence</h3>
%%KV%%
%%REF_TXT%%
<div class="grid2"><div><h4>Flotte achetée (M1)</h4>%%POOLS%%</div><div><h4>Équité et budgets (M3)</h4>%%SYN%%</div></div>
<h4>Affectation des jobs (M4)</h4>%%AFF%%
<h4>Plan de maintenance (M8)</h4>%%M8%%
<h4>Impact d'une panne de chaque site (M9)</h4>%%M9%%
<h3>4.3 Comparaison des scénarios</h3>
%%SCEN%%
<p class="note">Valeur livrée : valeur des projets retenus dont aucun job n'est reporté. Protection : part de la valeur exposée (calcul et transferts à refaire) couverte par une copie. Perte panne : perte si le site le plus exposé (ou le site en panne du scénario) tombe. Exploitation : transfert + énergie + maintenance + réplication sur la semaine.</p>
<h3>4.4 Analyse</h3>
%%ANALYSE%%

<h2>5. Limites et perspectives</h2>
<h3>5.1 Limites</h3>
<ul>
<li><b>Optimisation séquentielle :</b> les modules sont résolus l'un après l'autre. La solution est cohérente mais pas un optimum global : par exemple, M4 ne sait pas que son affectation provoquera un report en M6.</li>
<li><b>Agrégation des quotas :</b> M3 raisonne en heures continues alors que M4 place des jobs indivisibles, d'où des dépassements de quotas tolérés et pénalisés.</li>
<li><b>Granularité du temps :</b> des créneaux de 4 h sont grossiers pour des jobs courts, et le transfert est raisonné à la journée.</li>
<li><b>Données déterministes et fictives :</b> les durées d'entraînement, les tarifs et la production solaire sont supposés connus ; les données sont réalistes mais inventées.</li>
<li><b>Réseau simplifié :</b> pas de latence, pas de partage de bande passante avec d'autres clients, pas de reprise sur erreur.</li>
<li><b>Résilience simplifiée :</b> M9 copie une seule fois chaque élément (pas de copie multiple ni de versions) et ne replanifie pas les jobs interrompus sur le site de secours.</li>
<li><b>Pas de préemption :</b> un job démarré tourne jusqu'au bout ; il ne peut pas être suspendu puis repris depuis un checkpoint.</li>
<li><b>Horizon d'une semaine :</b> les jobs reportés ne sont pas réinjectés automatiquement dans la semaine suivante.</li>
</ul>
<h3>5.2 Perspectives</h3>
<ul>
<li><b>Bouclage entre modules :</b> renvoyer à M4 les reports et retards observés en M6 (coupes ajoutées, itérations), ou décomposition de Benders entre affectation et ordonnancement.</li>
<li><b>Incertitude :</b> optimisation robuste ou stochastique sur les durées d'entraînement et la production solaire ; scénarios de pannes aléatoires.</li>
<li><b>Ordonnancement préemptif :</b> autoriser l'interruption des jobs aux checkpoints pour mieux remplir les créneaux libres.</li>
<li><b>Flotte robuste aux pannes :</b> intégrer à M1 le risque de panne d'un site (par exemple un petit pool à Sfax pour relancer les jobs sensibles) et relancer M6 sur le site de secours à partir des copies de M9.</li>
<li><b>Horizon glissant :</b> réoptimiser chaque jour avec les données réelles et reporter automatiquement les jobs non terminés.</li>
<li><b>Données réelles :</b> prévision de la demande par apprentissage, prix de l'électricité en temps réel, mesures de consommation des serveurs.</li>
<li><b>Mise en production :</b> conteneur Docker, base PostgreSQL pour l'historique des scénarios, comptes utilisateurs par équipe.</li>
</ul>

<h2>Annexe : preuves d'exécution et reproduction</h2>
<p>Les résultats de ce rapport proviennent d'une exécution réelle de la chaîne :</p>
<ul>
<li>le tableau 3.2 donne, pour chaque modèle, le statut renvoyé par Gurobi, la taille de l'instance et le temps de résolution mesuré ;</li>
<li>les figures 4 à 15 sont des captures automatiques de l'application (pilotée par Playwright dans Microsoft Edge) : le temps de résolution de chaque module apparaît dans la barre latérale et les résultats affichés correspondent aux tableaux de la partie 4 ;</li>
<li>chaque scénario peut être exporté en Excel depuis l'interface (une feuille par module) ; <code>run_pipeline.py</code> régénère les mêmes classeurs dans <code>results/</code>.</li>
</ul>
<p><b>Reproduire :</b></p>
<table><tbody>
<tr><td>Installer</td><td><code>python -m venv venv</code> puis <code>pip install -r requirements.txt</code></td></tr>
<tr><td>Lancer l'interface</td><td><code>streamlit run app.py</code>, puis « Lancer la chaîne complète »</td></tr>
<tr><td>Scénarios sans interface</td><td><code>python run_pipeline.py</code></td></tr>
<tr><td>Régénérer ce rapport</td><td><code>python docs/rapport/build_report.py</code></td></tr>
</tbody></table>
<p class="note">Remarque : M6 est résolu avec un écart d'optimalité de 1 % et une limite de 90 s ; d'une exécution à l'autre, une solution
différente de même qualité peut être renvoyée, ce qui modifie légèrement les chiffres de M6 à M8 (de l'ordre de 1 à 2 %).</p>
</body></html>
"""

if __name__ == "__main__":
    build()
