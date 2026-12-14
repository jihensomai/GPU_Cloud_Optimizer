"""Couche visuelle de GPU Cloud Optimizer : thème « Méditerranée vive ».

Aplats de couleurs franches (bleu Sidi Bou Saïd, safran, brique, olive, turquoise, bougainvillier) sur fond crème,
contours encre épais, ombres décalées nettes, motif de zellige, et quelques animations (apparition, clic, paquets
de données qui circulent sur le schéma de la chaîne).
"""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------- palette
CREAM, PAPER, INK, MUTED = "#f7f2e9", "#fffdf9", "#14120f", "#6b6357"
BLEU, SAFRAN, BRIQUE, OLIVE, TURQ, BOUG, ORANGE, NUIT, CYPRES = (
    "#1f5fbf", "#f2b705", "#d9472b", "#5c9a2e", "#1595a0", "#d63f7a", "#ef7d22", "#183f80", "#0e6b57")
# noms historiques conservés (utilisés par app.py)
VIOLET, CYAN, PINK, AMBER, MINT, BLUE, LILAC, CORAL = BLEU, TURQ, BRIQUE, SAFRAN, OLIVE, NUIT, BOUG, ORANGE
PAL = [BLEU, SAFRAN, BRIQUE, OLIVE, TURQ, BOUG, ORANGE, NUIT]
TEAM_COL = {"NLP": BLEU, "VIS": BRIQUE, "PAR": TURQ, "SAN": OLIVE, "REC": SAFRAN}
MOD_COL = [BLEU, SAFRAN, BRIQUE, OLIVE, TURQ, BOUG, ORANGE, NUIT, CYPRES]
LIGHT = {SAFRAN, ORANGE}  # fonds clairs : texte encre


def on(color):
    """Couleur de texte lisible sur un aplat."""
    return INK if color in LIGHT else PAPER


MODULES = [
    dict(code="M1", court="Flotte GPU", titre="Achat de la flotte GPU", type="PLNE",
         desc="Sac à dos multidimensionnel : quels serveurs acheter et où les installer, sous contraintes de budget, de racks et de puissance.",
         recoit=["données"], transmet=["pools", "capacités"]),
    dict(code="M2", court="Projets", titre="Sélection des projets IA", type="PLNE",
         desc="Choisir le portefeuille de projets le plus rentable compatible avec la capacité de la flotte, les prérequis et les exclusivités.",
         recoit=["capacités M1"], transmet=["projets retenus"]),
    dict(code="M3", court="Quotas", titre="Quotas d'heures GPU par équipe", type="PL",
         desc="Répartir les heures GPU entre équipes en maximisant l'équité (max-min) sous les budgets internes.",
         recoit=["M1", "M2"], transmet=["quotas Q[équipe, type]"]),
    dict(code="M4", court="Affectation", titre="Affectation des jobs aux pools", type="PLNE",
         desc="Placer chaque job d'entraînement sur un pool de GPU en respectant mémoire, souveraineté des données et quotas.",
         recoit=["M1", "M2", "M3"], transmet=["pool et durée de chaque job"]),
    dict(code="M5", court="Transfert", titre="Transfert des datasets sur le réseau", type="PL",
         desc="Flot multi-produits à coût minimum, jour par jour, pour acheminer les datasets vers les sites de calcul.",
         recoit=["M4"], transmet=["dates de disponibilité"]),
    dict(code="M6", court="Ordonnancement", titre="Ordonnancement des entraînements", type="PLM",
         desc="Modèle indexé par le temps : quand lancer chaque job pour tenir les deadlines en limitant allumages et retards.",
         recoit=["M1", "M4", "M5"], transmet=["Gantt", "charge kW", "GPU occupés"]),
    dict(code="M7", court="Énergie", titre="Gestion de l'énergie", type="PL",
         desc="Arbitrer réseau, solaire et batterie, et décaler la charge flexible vers les heures creuses.",
         recoit=["M6"], transmet=["profil de puissance par site"]),
    dict(code="M8", court="Maintenance", titre="Planification de la maintenance", type="PLM",
         desc="Placer les interventions dans les creux d'activité en respectant fenêtres et disponibilité des techniciens.",
         recoit=["M1", "M6", "M7"], transmet=["plan d'interventions"]),
    dict(code="M9", court="Résilience", titre="Sécurité et résilience des données", type="PLNE",
         desc="Choisir où répliquer les checkpoints et les datasets pour qu'une panne de site ne fasse rien perdre, sous budget de stockage "
              "et de bande passante ; les données sensibles restent répliquées en Tunisie (Tunis ↔ Sfax).",
         recoit=["M1", "M4", "M5", "M6"], transmet=["plan de réplication", "impact d'une panne"]),
]

# ---------------------------------------------------------------- icônes (traits 24×24)
_ICONS = {
    "shield": '<path d="M12 2l8 3v6c0 5-3.5 9.5-8 11-4.5-1.5-8-6-8-11V5z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.5-4.5L3 9M3 4v5h5M4 13a8 8 0 0 0 14.5 4.5L21 15M21 20v-5h-5"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    "server": '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h.01M6 18h.01"/>',
    "coin": '<circle cx="12" cy="12" r="9"/><path d="M14.5 9a2.5 2.5 0 0 0-2.5-1.5h-1a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4h-1a2.5 2.5 0 0 1-2.5-1.5M12 6v1.5M12 16.5V18"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "pulse": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "alert": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "users": '<circle cx="9" cy="7" r="4"/><path d="M2 21v-2a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v2M16 3.1a4 4 0 0 1 0 7.8M22 21v-2a4 4 0 0 0-3-3.9"/>',
    "scale": '<path d="M12 3v18M7 21h10M4 7h16M7 7l-3 7a3 3 0 0 0 6 0zM17 7l-3 7a3 3 0 0 0 6 0z"/>',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.7 4 3 9 3s9-1.3 9-3V5M3 12c0 1.7 4 3 9 3s9-1.3 9-3"/>',
    "zap": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "leaf": '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10Z"/><path d="M2 21c0-3 1.9-5.4 5.2-6.1"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9l-3.8 3.8z"/>',
    "down": '<polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/><polyline points="16 17 22 17 22 11"/>',
    "flag": '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1zM4 22v-7"/>',
    "star": '<polygon points="12 2 15.1 8.3 22 9.3 17 14.1 18.2 21 12 17.8 5.8 21 7 14.1 2 9.3 8.9 8.3"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
}


def icon(name, size=18):
    return (f'<svg class="ico" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{_ICONS.get(name, _ICONS["pulse"])}</svg>')


def html(s):
    """Insère du HTML (aplati sur une ligne pour que Markdown ne l'interprète pas comme du code)."""
    st.markdown(" ".join(line.strip() for line in s.splitlines() if line.strip()), unsafe_allow_html=True)


# motif de zellige (étoile à huit branches), en data-URI
def _tile(color, op):
    c = color.replace("#", "%23")
    return ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'>"
            f"<g fill='none' stroke='{c}' stroke-opacity='{op}' stroke-width='1.6'>"
            "<rect x='17' y='17' width='22' height='22'/><rect x='17' y='17' width='22' height='22' transform='rotate(45 28 28)'/>"
            "<circle cx='28' cy='28' r='4'/><path d='M0 0l8 8M56 0l-8 8M0 56l8-8M56 56l-8-8'/></g></svg>\")")


TILE_SOFT, TILE_LIGHT = _tile(BLEU, 0.10), _tile(PAPER, 0.22)

# ---------------------------------------------------------------- feuille de style
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500..800&family=Instrument+Sans:wght@400;500;600;700&display=swap');
:root{--cream:#f7f2e9;--paper:#fffdf9;--ink:#14120f;--muted:#6b6357;--rule:#e4d9c6;--rule2:#d3c5ad;--bleu:#1f5fbf;--safran:#f2b705;--brique:#d9472b;
--olive:#5c9a2e;--turq:#1595a0;--boug:#d63f7a;--orange:#ef7d22;--nuit:#183f80;--line:1px solid var(--rule);
--sh:0 1px 2px rgba(20,18,15,.05),0 6px 18px -8px rgba(20,18,15,.12);
--disp:'Bricolage Grotesque',system-ui,sans-serif;--body:'Instrument Sans',system-ui,sans-serif}
.stApp{background:var(--cream);color:var(--ink);font-family:var(--body)}
[data-testid="stHeader"]{background:transparent}
[data-testid="stAppDeployButton"],[data-testid="stDecoration"]{display:none}
[data-testid="stMainBlockContainer"]{padding-top:2rem;padding-bottom:5rem;max-width:1380px}
h1,h2,h3,h4{font-family:var(--disp)!important;letter-spacing:-.01em}
::selection{background:#f9e3a0;color:var(--ink)}
@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}

/* ---------- barre latérale ---------- */
[data-testid="stSidebar"]{background:#f1eadd;border-right:var(--line)}
.brand{display:flex;align-items:center;gap:12px;margin:0 0 1.3rem}
.brand-tiles{display:grid;grid-template-columns:repeat(2,14px);gap:3px}
.brand-tiles i{width:14px;height:14px;border-radius:3px;display:block}
.brand-tiles i:nth-child(1){background:var(--bleu)}.brand-tiles i:nth-child(2){background:var(--safran)}
.brand-tiles i:nth-child(3){background:var(--brique)}.brand-tiles i:nth-child(4){background:var(--olive)}
.brand-name{font-family:var(--disp);font-weight:700;font-size:1.25rem;line-height:1;color:var(--ink)}
.brand-sub{font-size:.78rem;color:var(--muted);margin-top:4px;font-weight:500}
[data-testid="stSidebar"] [role="radiogroup"]{gap:2px}
[data-testid="stSidebar"] [role="radiogroup"]>div,[data-testid="stSidebar"] [role="radiogroup"] label{position:relative;width:100%}
[data-testid="stSidebar"] [data-testid="stRadioOption"]{width:100%;padding:6px 12px;margin:0;border-radius:7px;border-left:3px solid transparent;
 cursor:pointer;transition:background .15s}
[data-testid="stSidebar"] [data-testid="stRadioOption"]>div>div:not([data-testid="stMarkdownContainer"]){display:none}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p{font-size:.92rem;font-weight:500;color:#3a352d}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover{background:#e8dfcd}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"]{background:var(--paper);border-left-color:var(--brique);box-shadow:var(--sh)}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p{font-weight:700;color:var(--ink)}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(1),
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(2),
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(11){margin-top:28px}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(1)::before,
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(2)::before,
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(11)::before{position:absolute;top:-22px;left:12px;font-family:var(--body);
 font-size:.7rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);pointer-events:none}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(1)::before{content:"Données"}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(2)::before{content:"Modules d'optimisation"}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(11)::before{content:"Analyse"}
[data-testid="stSidebar"] hr{border-color:var(--rule2);opacity:1;margin:1.2rem 0}
.side-card{background:var(--paper);border:var(--line);border-radius:10px;box-shadow:var(--sh);padding:11px 12px 9px;margin:.3rem 0 .9rem}
.side-card .lbl{font-size:.72rem;color:var(--muted);font-weight:600;letter-spacing:.04em;text-transform:uppercase}
.side-card .scen{font-family:var(--disp);font-weight:700;font-size:1.02rem;margin:2px 0 8px}
.tbar{display:grid;grid-template-columns:24px 1fr 42px;align-items:center;gap:7px;margin:4px 0;font-size:.74rem;font-variant-numeric:tabular-nums}
.tbar b{font-weight:700} .tbar em{font-style:normal;text-align:right;color:var(--muted)}
.tbar div{height:6px;border-radius:3px;background:#ece3d3;overflow:hidden}
.tbar div span{display:block;height:100%;background:var(--c);border-radius:3px;animation:grow .8s ease-out both}
.tbar.tot{border-top:var(--line);padding-top:5px;margin-top:7px}
@keyframes grow{from{width:0!important}}
.side-empty{font-size:.82rem;color:var(--muted);line-height:1.5;margin-top:.6rem}

/* ---------- boutons ---------- */
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:8px;font-weight:600;font-family:var(--body);
 border:1px solid var(--rule2)!important;background:var(--paper);color:var(--ink);box-shadow:0 1px 2px rgba(20,18,15,.06);transition:background .15s,border-color .15s}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stFormSubmitButton"]>button:hover{background:#faf3e6;border-color:#b9a98c!important;color:var(--ink)}
button[kind="primary"],button[kind="primaryFormSubmit"]{background:var(--brique)!important;color:#fff!important;border-color:var(--brique)!important}
button[kind="primary"]:hover,button[kind="primaryFormSubmit"]:hover{background:#c23c22!important;color:#fff!important}

/* ---------- accueil ---------- */
.hero{display:grid;grid-template-columns:1.3fr 1fr;border:var(--line);border-radius:14px;box-shadow:var(--sh);overflow:hidden;
 background:var(--paper);animation:pop .4s ease-out both}
.hero-l{padding:2.3rem 2.4rem 2.1rem}
.hero-over{font-weight:700;color:var(--brique);font-size:.76rem;letter-spacing:.09em;text-transform:uppercase}
.hero-title{font-family:var(--disp);font-weight:700;font-size:clamp(2rem,3.6vw,3rem);line-height:1.06;letter-spacing:-.025em;margin:.7rem 0 1rem;color:var(--ink)}
.mark{color:var(--bleu)}
.hero-sub{font-size:1.02rem;line-height:1.6;max-width:560px;margin:0;color:#3a352d}
.hero-r{background:var(--nuit);padding:1.8rem;display:grid;grid-template-columns:1fr 1fr;align-content:center;gap:1px}
.stk{background:rgba(255,255,255,.05)!important;color:#fff!important;padding:14px 18px;border-left:3px solid var(--k);margin:6px}
.stk b{display:block;font-family:var(--disp);font-weight:700;font-size:1.75rem;line-height:1.05;font-variant-numeric:tabular-nums}
.stk span{font-size:.8rem;font-weight:500;opacity:.8}

/* ---------- titres de section ---------- */
.sec{display:flex;align-items:baseline;gap:14px;margin:2.5rem 0 1rem;flex-wrap:wrap;padding-bottom:.55rem;border-bottom:var(--line);position:relative}
.sec::after{content:"";position:absolute;left:0;bottom:-1px;width:56px;height:3px;background:var(--c,var(--brique))}
.sec .t{font-family:var(--disp);font-size:1.4rem;font-weight:700;color:var(--ink)}
.sec .s{color:var(--muted);font-size:.9rem;font-weight:500}

/* ---------- schéma de la chaîne ---------- */
.pipe-wrap{border:var(--line);border-radius:14px;background:var(--paper);box-shadow:var(--sh);padding:14px 12px 8px;overflow-x:auto;animation:pop .4s ease-out both}
.pipe{min-width:900px;width:100%;display:block}
.pipe-cap{font-size:.82rem;color:var(--muted);margin:.3rem 6px 0;font-weight:500}

/* ---------- en-tête de module ---------- */
.mod{display:grid;grid-template-columns:auto 1fr;border:var(--line);border-radius:14px;box-shadow:var(--sh);overflow:hidden;
 background:var(--paper);animation:pop .4s ease-out both}
.mod-num{background:var(--a);background-image:TILE_LIGHT;color:var(--fa);display:flex;align-items:center;justify-content:center;
 padding:0 1.5rem;font-family:var(--disp);font-weight:700;font-size:3.4rem;line-height:1;letter-spacing:-.04em;min-width:132px}
.mod-body{padding:1.3rem 1.7rem 1.2rem}
.mod-kick{display:flex;align-items:center;gap:10px;font-weight:600;color:var(--muted);font-size:.78rem;letter-spacing:.06em;text-transform:uppercase}
.badge{display:inline-block;padding:1px 8px;border:1px solid var(--rule2);border-radius:5px;background:var(--cream);color:var(--ink);
 font-weight:700;font-family:var(--body);font-size:.72rem;letter-spacing:.04em}
.mod-title{font-family:var(--disp);font-weight:700;font-size:clamp(1.6rem,2.6vw,2.15rem);color:var(--ink);margin:.35rem 0 .3rem;line-height:1.1;letter-spacing:-.02em}
.mod-desc{font-size:.98rem;line-height:1.55;max-width:860px;color:#3a352d}
.mod-io{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:.8rem;font-size:.8rem;font-weight:600;color:var(--muted)}
.chip{padding:1px 8px;border:1px solid var(--rule2);border-radius:5px;background:var(--cream);color:var(--ink);font-weight:600}
.arrow{font-weight:700;color:var(--muted);margin:0 4px}
.steps{display:flex;gap:4px;margin-top:1rem}
.steps span{width:30px;height:20px;border-radius:4px;background:#efe7d8;font-size:.66rem;font-weight:700;
 display:flex;align-items:center;justify-content:center;color:var(--muted)}
.steps span.done{background:#e2d6bf;color:#3a352d}
.steps span.on{background:var(--a);color:var(--fa)}

/* ---------- indicateurs ---------- */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:14px;margin:1.3rem 0 1.4rem}
.kpi{background:var(--paper);color:var(--ink);border:var(--line);border-top:3px solid var(--a);border-radius:10px;box-shadow:var(--sh);padding:14px 16px 14px;
 animation:pop .4s ease-out both}
.kpi-top{display:flex;align-items:center;gap:9px;font-size:.8rem;font-weight:600;color:var(--muted)}
.kpi-ico{display:grid;place-items:center;width:28px;height:28px;border-radius:7px;background:var(--a);color:var(--fa);flex:none}
.kpi-ico svg{width:16px;height:16px}
.kpi-val{font-family:var(--disp);font-weight:700;font-size:1.85rem;margin-top:10px;letter-spacing:-.02em;line-height:1.05;
 font-variant-numeric:tabular-nums;white-space:normal}
.kpi-val small{font-family:var(--body);font-size:.82rem;font-weight:600;margin-left:5px;color:var(--muted);white-space:nowrap;display:inline-block}
.kpi-hint{font-size:.76rem;font-weight:500;margin-top:4px;color:var(--muted)}
.kpi-bar{height:5px;border-radius:3px;background:#ece3d3;margin-top:10px;overflow:hidden}
.kpi-bar span{display:block;height:100%;background:var(--a);border-radius:3px;animation:grow .9s .2s ease-out both}

/* ---------- état vide ---------- */
.empty{border:var(--line);border-radius:14px;box-shadow:var(--sh);background:var(--paper);padding:2.4rem;margin-top:1.4rem;text-align:center}
.empty h3{font-size:1.45rem;margin:0 0 .4rem;font-weight:700}
.empty p{color:#3a352d;margin:0 auto;max-width:520px}

/* ---------- conteneurs Streamlit ---------- */
[data-testid="stPlotlyChart"]{border:var(--line);border-radius:12px;background:var(--paper);box-shadow:var(--sh);padding:8px 8px 4px;overflow:hidden}
[data-testid="stIFrame"],iframe{border:var(--line)!important;border-radius:12px;box-shadow:var(--sh)}
[data-testid="stDataFrame"],[data-testid="stDataFrameResizable"]{border:var(--line);border-radius:10px;overflow:hidden}
[data-testid="stExpander"] details{border:var(--line);border-radius:10px;background:var(--paper);box-shadow:var(--sh)}
[data-testid="stExpander"] summary:hover{background:#faf3e6}
[data-testid="stExpander"] summary p{font-weight:600}
[data-testid="stForm"]{border:var(--line);border-radius:14px;background:var(--paper);box-shadow:var(--sh);padding:1.4rem 1.6rem}
[data-testid="stFileUploaderDropzone"]{border:1px dashed var(--rule2);border-radius:10px;background:var(--paper)}
[data-testid="stTabs"] [role="tablist"]{gap:2px;flex-wrap:wrap;border-bottom:var(--line)}
[data-testid="stTabs"] button[role="tab"]{font-weight:600;padding:6px 12px;border-bottom:2px solid transparent;border-radius:0;margin-bottom:-1px;color:var(--muted)}
[data-testid="stTabs"] button[role="tab"]:hover{color:var(--ink)}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{color:var(--ink);border-bottom-color:var(--brique)}
[data-testid="stTabs"] [data-baseweb="tab-highlight"],[data-testid="stTabs"] [data-baseweb="tab-border"]{display:none}
[data-testid="stAlert"]{border:var(--line);border-radius:10px}
.st-key-presets button{min-height:58px;justify-content:flex-start;text-align:left;padding:12px 16px;font-family:var(--body);font-size:.95rem;font-weight:600}
.st-key-presets [data-testid="stColumn"] button{border-left:3px solid var(--bleu)!important}
.st-key-presets [data-testid="stColumn"]:nth-child(2) button{border-left-color:var(--safran)!important}
.st-key-presets [data-testid="stColumn"]:nth-child(3) button{border-left-color:var(--brique)!important}
@media (max-width:900px){.hero{grid-template-columns:1fr}.mod{grid-template-columns:1fr}
 .mod-num{font-size:2.6rem;padding:.6rem}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
""".replace("TILE_SOFT", TILE_SOFT).replace("TILE_LIGHT", TILE_LIGHT)


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- gabarit Plotly
def _plotly_template():
    t = go.layout.Template(pio.templates["plotly_white"])
    axis = dict(gridcolor="#eadfc8", zerolinecolor="#c9b994", linecolor="#c9b994", linewidth=1, showline=True, ticks="outside", tickcolor="#c9b994",
                tickfont=dict(color="#3a352d", size=11), title=dict(font=dict(color=MUTED, size=12)))
    t.layout.update(
        paper_bgcolor=PAPER, plot_bgcolor=PAPER, colorway=PAL,
        font=dict(family="Instrument Sans, sans-serif", color=INK, size=12),
        title=dict(font=dict(family="Bricolage Grotesque, sans-serif", size=16, color=INK), x=0.015, xanchor="left", y=0.965),
        xaxis=axis, yaxis=axis, legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=INK, size=12), title=dict(font=dict(color=MUTED))),
        hoverlabel=dict(bgcolor=PAPER, bordercolor="#d3c5ad", font=dict(family="Instrument Sans, sans-serif", color=INK, size=12)),
        margin=dict(l=14, r=46, t=58, b=14), bargap=0.25, barcornerradius=3,
        coloraxis=dict(colorscale=[[0, CREAM], [0.5, SAFRAN], [1, BRIQUE]]),
        polar=dict(bgcolor=PAPER, angularaxis=dict(gridcolor="#e2d5b8", linecolor="#c9b994"),
                   radialaxis=dict(gridcolor="#e2d5b8", linecolor="rgba(0,0,0,0)", tickfont=dict(color=MUTED, size=9))),
    )
    return t


pio.templates["mediterranee"] = _plotly_template()
pio.templates.default = "mediterranee"


def chart(fig, height=None):
    """Affiche une figure Plotly avec le thème maison (barres cernées d'encre)."""
    fig.update_traces(marker_line_width=0, selector=dict(type="bar"))
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, theme=None, width="stretch", config={"displaylogo": False})


# ---------------------------------------------------------------- composants
def brand():
    html('<div class="brand"><div class="brand-tiles"><i></i><i></i><i></i><i></i></div>'
         '<div><div class="brand-name">GPU Cloud<br>Optimizer</div><div class="brand-sub">Projet RO · GL3</div></div></div>')


def side_status(nom, temps):
    mx = max(temps.values()) or 1.0
    bars = "".join(
        f'<div class="tbar"><b>{k.upper()}</b><div><span style="width:{max(5, 100 * v / mx):.0f}%;--c:{MOD_COL[i]}"></span></div><em>{v:.2f} s</em></div>'
        for i, (k, v) in enumerate(temps.items()))
    html(f'''<div class="side-card"><div class="lbl">Scénario affiché</div><div class="scen">{nom}</div>{bars}
    <div class="tbar tot"><b>Σ</b><span></span><em style="color:#14120f;font-weight:700">{sum(temps.values()):.2f} s</em></div></div>''')


def side_empty():
    html('<div class="side-empty">Aucun scénario résolu pour l\'instant. Lancez la chaîne pour résoudre les 9 modèles.</div>')


_SEC = {"color": None, "n": 0}


def section(titre, kicker="", sous="", color=None):
    if not color:
        color = _SEC["color"] or [BLEU, SAFRAN, OLIVE, BRIQUE][_SEC["n"] % 4]
        _SEC["n"] += 1
    c = f' style="--c:{color}"'
    html(f'<div class="sec"><span class="t"{c}>{titre}</span>{f"<span class=s>{sous}</span>" if sous else ""}</div>')


def page_header(kick, titre, desc, io="", num="∑", color=TURQ):
    _SEC["color"] = color
    html(f'''<div class="mod" style="--a:{color};--fa:{on(color)}"><div class="mod-num">{num}</div><div class="mod-body">
    <div class="mod-kick">{kick}</div><div class="mod-title">{titre}</div><div class="mod-desc">{desc}</div>
    {f'<div class="mod-io">{io}</div>' if io else ""}</div></div>''')


def module_header(i):
    m, a = MODULES[i], MOD_COL[i]
    _SEC["color"] = a
    io = ('Reçoit ' + "".join(f'<span class="chip">{x}</span>' for x in m["recoit"]) + '<span class="arrow">→</span>Transmet '
          + "".join(f'<span class="chip">{x}</span>' for x in m["transmet"]))
    steps = "".join(f'<span class="{"on" if j == i else "done" if j < i else ""}">{x["code"]}</span>' for j, x in enumerate(MODULES))
    html(f'''<div class="mod" style="--a:{a};--fa:{on(a)}"><div class="mod-num">{i + 1:02d}</div><div class="mod-body">
    <div class="mod-kick">Module {i + 1} sur {len(MODULES)} <span class="badge">{m["type"]}</span></div>
    <div class="mod-title">{m["titre"]}</div><div class="mod-desc">{m["desc"]}</div>
    <div class="mod-io">{io}</div><div class="steps">{steps}</div></div></div>''')


def kpis(items, accent=None):
    """items : liste de (libellé, valeur, unité, icône[, indice, ratio 0–1])."""
    cols = accent or PAL
    cards = []
    for j, it in enumerate(items):
        label, val, unit, ico = it[:4]
        hint = it[4] if len(it) > 4 else ""
        ratio = it[5] if len(it) > 5 else None
        a = cols[j % len(cols)]
        if a.startswith("#9") or a.startswith("rgba"):
            a = MUTED
        bar = f'<div class="kpi-bar"><span style="width:{max(0, min(1, ratio)) * 100:.0f}%"></span></div>' if ratio is not None else ""
        cards.append(f'''<div class="kpi" style="--a:{a};--fa:{on(a) if a != PAPER else INK};animation-delay:{j * 50}ms">
        <div class="kpi-top"><span class="kpi-ico">{icon(ico)}</span>{label}</div>
        <div class="kpi-val">{val}{f"<small>{unit}</small>" if unit else ""}</div>{f'<div class="kpi-hint">{hint}</div>' if hint else ""}{bar}</div>''')
    html(f'<div class="kpis">{"".join(cards)}</div>')


def empty_state():
    html('''<div class="empty"><h3>La chaîne n'a pas encore tourné</h3>
    <p>Lancez la résolution des 9 modèles, de l'achat des GPU jusqu'à la résilience, pour remplir les pages.</p></div>''')


def hero(d):
    _SEC.update(color=None, n=0)
    p = d["params"]
    budget = p["m1"]["budget_TND"] / 1e6
    stats = [(len(d["sites"]), "data centers", TURQ), (len(d["equipes"]), "équipes IA", SAFRAN), (len(d["gpu_types"]), "types de GPU", BRIQUE),
             (len(d["projets"]), "projets candidats", OLIVE), (len(d["jobs"]), "jobs d'entraînement", BOUG),
             (f"{budget:.1f}".replace(".", ",") + " M", "TND de budget", SAFRAN)]
    stk = "".join(f'<div class="stk" style="--k:{c}"><b>{v}</b><span>{l}</span></div>' for v, l, c in stats)
    html(f'''<div class="hero"><div class="hero-l"><div class="hero-over">Projet de recherche opérationnelle · Tunis, Sfax, Marseille</div>
    <div class="hero-title">Un cloud GPU,<br><span class="mark">neuf décisions</span>,<br>une seule chaîne.</div>
    <p class="hero-sub">Un opérateur tunisien entraîne chaque semaine les modèles d'IA de {len(d["equipes"])} équipes sur {len(d["sites"])} data centers.
    De l'achat des serveurs à la protection des données, chaque module résout un problème d'optimisation Gurobi et passe ses résultats au suivant.</p></div>
    <div class="hero-r">{stk}</div></div>''')


def pipeline_svg(done=False, animate=True):
    """Schéma de la chaîne M1 → M9 : blocs colorés sur trois rangées, flèches étiquetées, paquets de données en mouvement."""
    W, bw, bh = 1180, 178, 78
    xs = [24, 330, 636, 942]
    y1, y2 = 66, 268
    y3 = 486
    pos = {i: (xs[i % 4], y1 if i < 4 else y2) for i in range(8)}
    pos[8] = (xs[1], y3)
    font = "font-family=\"Instrument Sans, sans-serif\""
    defs = (f'<marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0 0 L10 5 L0 10 z" fill="{INK}"/></marker>')
    parts, packets, labels = [], [], []

    def path(pid, pts, dash="", color=INK, pk=None, dur=2.6, delay=0.0):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        parts.append(f'<path id="{pid}" d="{d}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round" {dash} marker-end="url(#ah)"/>')
        if animate and pk:
            packets.append(f'<circle r="4.5" fill="{pk}" stroke="#fff" stroke-width="1.5"><animateMotion dur="{dur}s" begin="{delay}s" repeatCount="indefinite">'
                           f'<mpath href="#{pid}"/></animateMotion></circle>')

    def label(x, y, t):
        w = 6.6 * len(t) + 16
        labels.append(f'<rect x="{x - w / 2}" y="{y - 13}" width="{w}" height="19" rx="6" fill="{PAPER}" stroke="#d3c5ad" stroke-width="1"/>'
                     f'<text x="{x}" y="{y + 1}" text-anchor="middle" {font} font-size="11.5" font-weight="500" fill="#3a352d">{t}</text>')

    for i, lab in [(0, "capacités"), (1, "projets"), (2, "quotas"), (4, "dates dispo"), (5, "charge kW"), (6, "charge site")]:
        x, y = pos[i]
        xn = pos[i + 1][0]
        path(f"pa{i}", [(x + bw + 8, y + bh / 2 + 6), (xn - 3, y + bh / 2 + 6)], pk=MOD_COL[i], dur=1.8, delay=i * 0.3)
        label((x + bw + 8 + xn) / 2, y + bh / 2 - 14, lab)
    x4, x5 = pos[3][0] + bw / 2 - 30, pos[4][0] + bw / 2
    yb = 196
    path("pb", [(x4, y1 + bh + 6), (x4, yb), (x5, yb), (x5, y2 - 3)], pk=MOD_COL[3], dur=3.6, delay=0.5)
    label((x4 + x5) / 2, yb + 4, "affectation : site de chaque dataset")
    dash = 'stroke-dasharray="7 5"'
    xa, xb = pos[0][0] + bw / 2, pos[3][0] + bw / 2 + 30
    path("pc", [(xa, y1 - 2), (xa, 24), (xb, 24), (xb, y1 - 3)], dash, pk=MOD_COL[0], dur=4.2, delay=1.0)
    label((xa + xb) / 2, 28, "pools et capacités par site")
    xc, xd = pos[3][0] + bw / 2 + 30, pos[5][0] + bw / 2
    yc = 232
    path("pd", [(xc, y1 + bh + 6), (xc, yc), (xd, yc), (xd, y2 - 3)], dash, pk=MOD_COL[3], dur=3.4, delay=1.6)
    label((xc + xd) / 2 + 70, yc + 4, "pool et durée des jobs")
    xe, xf = pos[5][0] + bw / 2, pos[7][0] + bw / 2
    yd = y2 + bh + 38
    path("pe", [(xe, y2 + bh + 6), (xe, yd), (xf, yd), (xf, y2 + bh + 9)], dash, pk=MOD_COL[5], dur=3.0, delay=0.8)
    label((xe + xf) / 2, yd + 4, "GPU occupés par créneau")
    # M9 : reçoit les datasets livrés (M5), les jobs planifiés (M6) et les sites des jobs (M4)
    x9, ym9 = pos[8][0], y3 + bh / 2
    xm5 = pos[4][0] + bw / 2
    path("pf", [(xm5, y2 + bh + 8), (xm5, ym9), (x9 - 3, ym9)], pk=MOD_COL[4], dur=2.4, delay=0.3)
    label((xm5 + x9) / 2 + 10, ym9 - 14, "datasets livrés")
    xm6 = pos[5][0] + bw / 2 - 40
    path("pg", [(xm6, y2 + bh + 8), (xm6, y3 - 3)], pk=MOD_COL[5], dur=1.6, delay=0.9)
    label(xm6 - 64, (y2 + bh + y3) / 2 + 24, "jobs planifiés")
    xr = W - 14
    path("ph", [(pos[3][0] + bw + 8, y1 + bh / 2 - 18), (xr, y1 + bh / 2 - 18), (xr, ym9), (x9 + bw + 6, ym9)], dash, pk=MOD_COL[3], dur=5.0, delay=0.2)
    label((x9 + bw + xr) / 2 + 120, ym9 + 4, "site de chaque job")
    for i, m in enumerate(MODULES):
        x, y = pos[i]
        c, fc = MOD_COL[i], on(MOD_COL[i])
        ok = (f'<g transform="translate({x + bw - 24},{y + 22})"><circle r="9" fill="{PAPER}"/>'
              f'<path d="M-4.5 0 L-1 3.5 L5 -3.5" fill="none" stroke="{OLIVE}" stroke-width="2.6" stroke-linecap="round"/></g>') if done else ""
        parts.append(f'<g class="node"><rect x="{x + 2}" y="{y + 4}" width="{bw}" height="{bh}" rx="10" fill="{INK}" opacity=".12"/>'
                     f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="10" fill="{c}"/>'
                     f'<text x="{x + 16}" y="{y + 32}" font-family="Bricolage Grotesque, sans-serif" font-size="22" font-weight="700" fill="{fc}">{m["code"]}</text>'
                     f'<text x="{x + 64}" y="{y + 31}" {font} font-size="11" font-weight="700" fill="{fc}" opacity=".85">{m["type"]}</text>'
                     f'<text x="{x + 16}" y="{y + 60}" {font} font-size="15" font-weight="600" fill="{fc}">{m["court"]}</text>{ok}</g>')
    H = y3 + bh + 22
    cap = "Traits pleins : flux principal entre modules successifs. Pointillés : résultats transmis directement à un module plus loin dans la chaîne."
    lines = [x for x in parts if x.startswith("<path")]
    nodes = [x for x in parts if not x.startswith("<path")]
    html(f'<div class="pipe-wrap"><svg class="pipe" viewBox="0 0 {W} {H}"><defs>{defs}</defs>{"".join(lines)}{"".join(packets)}'
         f'{"".join(labels)}{"".join(nodes)}</svg>'
         f'<div class="pipe-cap">{cap}</div></div>')
