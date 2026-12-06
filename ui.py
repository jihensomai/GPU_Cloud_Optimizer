"""Couche visuelle de GPU Cloud Optimizer : thème « Silicon Nocturne », composants HTML et gabarit Plotly."""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------- palette
BG, INK, MUTED = "#07081a", "#eceeff", "#9ba1cc"
VIOLET, CYAN, PINK, AMBER, MINT, BLUE, LILAC, CORAL = (
    "#8b7bff", "#3ee0f0", "#ff5fa2", "#ffb547", "#3ef0a8", "#5b8cff", "#c084fc", "#ff7a59")
PAL = [VIOLET, CYAN, PINK, AMBER, MINT, BLUE, LILAC, CORAL]
TEAM_COL = {"NLP": VIOLET, "VIS": PINK, "PAR": CYAN, "SAN": CORAL, "REC": AMBER}
# une teinte par module, du violet au rose en passant par le cyan
MOD_COL = ["#8b7bff", "#7a8cff", "#5ba8ff", "#3ec7f0", "#3ee0d0", "#3ef0a8", "#ffb547", "#ff5fa2"]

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
]

# ---------------------------------------------------------------- icônes (traits 24×24)
_ICONS = {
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
    "send": '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/>',
    "down": '<polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/><polyline points="16 17 22 17 22 11"/>',
    "flag": '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1zM4 22v-7"/>',
    "star": '<polygon points="12 2 15.1 8.3 22 9.3 17 14.1 18.2 21 12 17.8 5.8 21 7 14.1 2 9.3 8.9 8.3"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
}


def icon(name, size=18):
    return (f'<svg class="ico" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{_ICONS.get(name, _ICONS["pulse"])}</svg>')


def html(s):
    """Insère du HTML (aplati sur une ligne pour que Markdown ne l'interprète pas comme du code)."""
    st.markdown(" ".join(line.strip() for line in s.splitlines() if line.strip()), unsafe_allow_html=True)


# ---------------------------------------------------------------- feuille de style
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300..800&family=Space+Grotesk:wght@400..700&family=JetBrains+Mono:wght@400..700&display=swap');
:root{--bg:#07081a;--bg2:#0d0f26;--ink:#eceeff;--muted:#9ba1cc;--dim:#6b7099;--line:rgba(139,123,255,.16);--line2:rgba(139,123,255,.28);
--glass:linear-gradient(160deg,rgba(28,31,72,.72),rgba(14,16,40,.62));--violet:#8b7bff;--cyan:#3ee0f0;--pink:#ff5fa2;--amber:#ffb547;--mint:#3ef0a8;
--grad:linear-gradient(100deg,#8b7bff 0%,#3ee0f0 55%,#ff5fa2 100%);--r:20px;--head:'Space Grotesk',sans-serif;--mono:'JetBrains Mono',monospace}

/* ---------- fond : aurores + grille de circuit ---------- */
.stApp{background:var(--bg);color:var(--ink);font-family:'Inter',sans-serif}
.stApp::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
 background:radial-gradient(900px 520px at 12% -8%,rgba(139,123,255,.30),transparent 60%),
 radial-gradient(800px 600px at 105% 20%,rgba(62,224,240,.14),transparent 60%),
 radial-gradient(700px 500px at 60% 115%,rgba(255,95,162,.14),transparent 60%);animation:aurora 18s ease-in-out infinite alternate}
.stApp::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;opacity:.55;
 background-image:linear-gradient(rgba(139,123,255,.06) 1px,transparent 1px),linear-gradient(90deg,rgba(139,123,255,.06) 1px,transparent 1px);
 background-size:44px 44px;-webkit-mask-image:radial-gradient(ellipse at 50% 0%,#000 20%,transparent 75%);mask-image:radial-gradient(ellipse at 50% 0%,#000 20%,transparent 75%)}
@keyframes aurora{0%{transform:translate3d(0,0,0) scale(1)}100%{transform:translate3d(-2%,3%,0) scale(1.08)}}
[data-testid="stHeader"]{background:transparent}
[data-testid="stAppDeployButton"],[data-testid="stDecoration"]{display:none}
[data-testid="stMainBlockContainer"]{padding-top:2.2rem;padding-bottom:5rem;max-width:1420px;position:relative;z-index:1}
h1,h2,h3,h4{font-family:var(--head)!important;letter-spacing:-.02em}
::selection{background:rgba(139,123,255,.45)}

/* ---------- barre latérale ---------- */
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0b0d26 0%,#080a1e 100%);border-right:1px solid var(--line)}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1rem}
.brand{display:flex;align-items:center;gap:12px;margin:0 0 1.6rem}
.brand svg{filter:drop-shadow(0 0 12px rgba(139,123,255,.55))}
.brand-name{font-family:var(--head);font-weight:700;font-size:1.15rem;line-height:1.05;color:var(--ink)}
.brand-name span{display:block;font-family:var(--mono);font-size:.62rem;font-weight:500;letter-spacing:.32em;color:var(--cyan);margin-top:4px}
[data-testid="stSidebar"] [role="radiogroup"]{gap:2px}
[data-testid="stSidebar"] [role="radiogroup"]>div{position:relative;width:100%}
[data-testid="stSidebar"] [data-testid="stRadioOption"]{width:100%;padding:9px 12px;border-radius:12px;margin:0;
 border:1px solid transparent;transition:all .25s ease;cursor:pointer}
[data-testid="stSidebar"] [data-testid="stRadioOption"]>div>div:not([data-testid="stMarkdownContainer"]){display:none}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p{font-size:.9rem;color:var(--muted);transition:color .25s}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover{background:rgba(139,123,255,.08)}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover p{color:var(--ink)}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"]{background:linear-gradient(90deg,rgba(139,123,255,.22),rgba(62,224,240,.06));
 border-color:var(--line2);box-shadow:inset 3px 0 0 var(--violet),0 8px 24px -12px rgba(139,123,255,.6)}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p{color:#fff;font-weight:600}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(1){margin-top:22px}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(2),[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(10){margin-top:34px}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(1)::before,
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(2)::before,
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(10)::before{position:absolute;top:-21px;left:12px;font-family:var(--mono);
 font-size:.62rem;letter-spacing:.22em;color:var(--dim);pointer-events:none}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(1)::before{content:"DÉMARRER"}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(2)::before{content:"CHAÎNE D'OPTIMISATION"}
[data-testid="stSidebar"] [role="radiogroup"]>div:nth-child(10)::before{content:"ANALYSE"}
[data-testid="stSidebar"] hr{border-color:var(--line);margin:1.3rem 0}
.side-card{background:var(--glass);border:1px solid var(--line);border-radius:16px;padding:14px 14px 12px;margin:.3rem 0 .8rem}
.side-card .lbl{font-family:var(--mono);font-size:.62rem;letter-spacing:.2em;color:var(--dim)}
.side-card .scen{font-family:var(--head);font-weight:600;font-size:1.02rem;margin:4px 0 10px;display:flex;align-items:center;gap:8px}
.side-card .scen i{width:8px;height:8px;border-radius:50%;background:var(--mint);box-shadow:0 0 10px var(--mint);animation:blink 2s infinite}
.tbar{display:grid;grid-template-columns:26px 1fr 44px;align-items:center;gap:8px;margin:5px 0;font-family:var(--mono);font-size:.68rem;color:var(--muted)}
.tbar b{font-weight:500;color:var(--ink)} .tbar em{font-style:normal;text-align:right}
.tbar div{height:5px;border-radius:9px;background:rgba(255,255,255,.06);overflow:hidden}
.tbar div span{display:block;height:100%;border-radius:9px;background:var(--c);box-shadow:0 0 8px var(--c);animation:grow 1s cubic-bezier(.2,.8,.2,1) both}
.side-empty{font-size:.8rem;color:var(--dim);line-height:1.5;margin-top:.6rem}
@keyframes grow{from{width:0!important}}
@keyframes blink{50%{opacity:.35}}

/* ---------- boutons ---------- */
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:12px;font-weight:600;transition:all .25s ease;
 border:1px solid var(--line2);background:rgba(139,123,255,.06);color:var(--ink)}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stFormSubmitButton"]>button:hover{border-color:var(--violet);color:#fff;
 background:rgba(139,123,255,.14);transform:translateY(-1px);box-shadow:0 10px 28px -14px rgba(139,123,255,.9)}
button[kind="primary"],button[kind="primaryFormSubmit"]{position:relative;overflow:hidden;border:0!important;color:#fff!important;
 background:linear-gradient(100deg,#7b6bff,#5b8cff 50%,#2fc9e0)!important;box-shadow:0 10px 30px -12px rgba(123,107,255,.9),inset 0 1px 0 rgba(255,255,255,.25)}
button[kind="primary"]::after,button[kind="primaryFormSubmit"]::after{content:"";position:absolute;top:0;left:-60%;width:40%;height:100%;
 background:linear-gradient(100deg,transparent,rgba(255,255,255,.35),transparent);transform:skewX(-20deg);animation:shine 3.6s ease-in-out infinite}
button[kind="primary"]:hover{filter:brightness(1.1);transform:translateY(-1px)}
@keyframes shine{0%,60%{left:-60%}100%{left:130%}}

/* ---------- héros ---------- */
.hero{position:relative;display:grid;grid-template-columns:1.35fr .9fr;gap:2rem;align-items:center;padding:2.6rem 2.6rem 2.2rem;
 border-radius:28px;border:1px solid var(--line);background:linear-gradient(135deg,rgba(29,30,80,.7),rgba(10,12,34,.55));overflow:hidden;
 box-shadow:0 40px 80px -40px rgba(0,0,0,.8),inset 0 1px 0 rgba(255,255,255,.06);animation:rise .8s cubic-bezier(.2,.8,.2,1) both}
.hero::before{content:"";position:absolute;width:520px;height:520px;right:-120px;top:-180px;border-radius:50%;
 background:radial-gradient(circle,rgba(62,224,240,.18),transparent 65%);pointer-events:none}
.eyebrow{display:inline-flex;align-items:center;gap:10px;padding:6px 14px 6px 10px;border-radius:99px;border:1px solid var(--line2);
 background:rgba(139,123,255,.08);font-family:var(--mono);font-size:.72rem;letter-spacing:.08em;color:var(--muted)}
.pulse{width:8px;height:8px;border-radius:50%;background:var(--mint);box-shadow:0 0 0 0 rgba(62,240,168,.7);animation:ping 2s infinite}
@keyframes ping{70%{box-shadow:0 0 0 10px rgba(62,240,168,0)}100%{box-shadow:0 0 0 0 rgba(62,240,168,0)}}
.hero-title{font-family:var(--head);font-weight:700;font-size:clamp(2rem,4.2vw,3.5rem);line-height:1.02;letter-spacing:-.035em;margin:1.1rem 0 1rem;color:#fff}
.grad{white-space:nowrap;background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent;background-size:200% auto;animation:flow 6s linear infinite}
@keyframes flow{to{background-position:200% center}}
.hero-sub{color:var(--muted);font-size:1.02rem;line-height:1.65;max-width:620px;margin:0}
.hero-sub b{color:var(--ink);font-weight:600}
.hero-stats{display:flex;flex-wrap:wrap;gap:10px;margin-top:1.6rem}
.hstat{padding:9px 14px;border-radius:14px;border:1px solid var(--line);background:rgba(7,8,26,.45);min-width:84px}
.hstat b{display:block;font-family:var(--mono);font-size:1.35rem;font-weight:600;color:#fff}
.hstat span{font-size:.72rem;color:var(--muted);letter-spacing:.02em}
.chip-art{width:100%;max-width:360px;justify-self:center}
.chip-art .core{animation:core 2.4s ease-in-out infinite}
.chip-art .trace{stroke-dasharray:6 140;animation:trace 3.2s linear infinite}
@keyframes core{0%,100%{opacity:.25}50%{opacity:1}}
@keyframes trace{to{stroke-dashoffset:-146}}
.chip-art .spin{transform-origin:160px 160px;animation:spin 30s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}

/* ---------- titres de section ---------- */
.sec{display:flex;align-items:baseline;gap:14px;margin:2.6rem 0 1rem}
.sec .k{font-family:var(--mono);font-size:.7rem;letter-spacing:.22em;color:var(--cyan)}
.sec .t{font-family:var(--head);font-size:1.45rem;font-weight:600;color:#fff;letter-spacing:-.02em}
.sec .l{flex:1;height:1px;background:linear-gradient(90deg,var(--line2),transparent)}
.sec .s{color:var(--muted);font-size:.85rem}

/* ---------- pipeline ---------- */
.pipe-wrap{border-radius:24px;border:1px solid var(--line);background:var(--glass);padding:14px 10px 4px;overflow-x:auto;animation:rise .9s .1s both}
.pipe{min-width:920px;width:100%;display:block}
.pipe text{font-family:'Inter',sans-serif}
.pipe .code{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:600}
.pipe .ttl{font-size:13px;font-weight:600;fill:#eceeff}
.pipe .typ{font-family:'JetBrains Mono',monospace;font-size:9.5px;fill:#9ba1cc;letter-spacing:.12em}
.pipe .lab{font-family:'JetBrains Mono',monospace;font-size:10px;fill:#8d93c2}
.pipe .flow{stroke-dasharray:3 7;animation:dash 1.4s linear infinite}
.pipe .node{transition:transform .3s}
.pipe .node:hover{transform:translateY(-3px)}
@keyframes dash{to{stroke-dashoffset:-20}}

/* ---------- en-tête de module ---------- */
.mod{position:relative;display:grid;grid-template-columns:auto 1fr;gap:1.6rem;align-items:center;padding:1.8rem 2rem;border-radius:26px;
 border:1px solid var(--line);background:var(--glass);overflow:hidden;animation:rise .7s cubic-bezier(.2,.8,.2,1) both}
.mod::before{content:"";position:absolute;inset:0;background:radial-gradient(600px 220px at 0% 0%,color-mix(in srgb,var(--a) 28%,transparent),transparent 70%);pointer-events:none}
.mod::after{content:"";position:absolute;left:0;right:0;top:0;height:2px;background:linear-gradient(90deg,var(--a),transparent 70%)}
.mod-num{position:relative;font-family:var(--head);font-weight:700;font-size:5.4rem;line-height:.85;letter-spacing:-.06em;
 color:transparent;-webkit-text-stroke:1.5px var(--a);text-shadow:0 0 40px color-mix(in srgb,var(--a) 45%,transparent)}
.mod-body{position:relative;min-width:0}
.mod-kick{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-family:var(--mono);font-size:.72rem;letter-spacing:.16em;color:var(--muted)}
.badge{padding:3px 10px;border-radius:99px;font-family:var(--mono);font-size:.68rem;font-weight:600;letter-spacing:.1em;color:var(--a);
 border:1px solid color-mix(in srgb,var(--a) 55%,transparent);background:color-mix(in srgb,var(--a) 12%,transparent)}
.mod-title{font-family:var(--head);font-weight:700;font-size:clamp(1.6rem,2.8vw,2.35rem);letter-spacing:-.03em;color:#fff;margin:.45rem 0 .35rem;line-height:1.1}
.mod-desc{color:var(--muted);font-size:.95rem;line-height:1.55;max-width:820px}
.mod-io{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:.95rem;font-size:.75rem;color:var(--dim)}
.mod-io .tag{padding:3px 10px;border-radius:8px;background:rgba(255,255,255,.05);border:1px solid var(--line);color:var(--ink);font-size:.75rem}
.mod-io .arrow{color:var(--a);margin:0 6px;font-weight:700}
.rail{display:flex;gap:5px;margin-top:1.1rem}
.rail span{height:4px;flex:1;max-width:46px;border-radius:9px;background:rgba(255,255,255,.08)}
.rail span.done{background:color-mix(in srgb,var(--a) 45%,transparent)}
.rail span.on{background:var(--a);box-shadow:0 0 12px var(--a)}

/* ---------- KPI ---------- */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin:1.2rem 0 1.3rem}
.kpi{position:relative;padding:18px 18px 16px;border-radius:20px;border:1px solid var(--line);background:var(--glass);overflow:hidden;
 transition:transform .3s,border-color .3s,box-shadow .3s;animation:rise .7s cubic-bezier(.2,.8,.2,1) both}
.kpi:hover{transform:translateY(-3px);border-color:color-mix(in srgb,var(--a) 60%,transparent);box-shadow:0 20px 40px -24px var(--a)}
.kpi::after{content:"";position:absolute;width:140px;height:140px;right:-50px;top:-60px;border-radius:50%;
 background:radial-gradient(circle,color-mix(in srgb,var(--a) 35%,transparent),transparent 70%)}
.kpi-top{display:flex;align-items:center;gap:10px;color:var(--muted);font-size:.8rem;font-weight:500;position:relative;z-index:1}
.kpi-ico{display:grid;place-items:center;width:32px;height:32px;border-radius:10px;color:var(--a);
 background:color-mix(in srgb,var(--a) 14%,transparent);border:1px solid color-mix(in srgb,var(--a) 30%,transparent)}
.kpi-val{font-family:var(--mono);font-weight:600;font-size:1.75rem;color:#fff;margin-top:14px;letter-spacing:-.02em;white-space:nowrap;position:relative;z-index:1}
.kpi-val small{font-size:.8rem;color:var(--muted);font-weight:500;margin-left:6px}
.kpi-hint{font-size:.72rem;color:var(--dim);margin-top:4px;position:relative;z-index:1}
.kpi-bar{height:3px;border-radius:9px;margin-top:12px;background:rgba(255,255,255,.06);overflow:hidden;position:relative;z-index:1}
.kpi-bar span{display:block;height:100%;background:linear-gradient(90deg,var(--a),color-mix(in srgb,var(--a) 40%,#fff));animation:grow 1.2s .2s cubic-bezier(.2,.8,.2,1) both}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}

/* ---------- état vide ---------- */
.empty{text-align:center;padding:3.4rem 2rem 2.2rem;border-radius:26px;border:1px dashed var(--line2);background:var(--glass);margin-top:1.4rem}
.empty .ring{width:86px;height:86px;margin:0 auto 1.2rem;border-radius:50%;display:grid;place-items:center;color:var(--cyan);
 background:radial-gradient(circle,rgba(62,224,240,.15),transparent 70%);border:1px solid var(--line2);animation:breathe 3s ease-in-out infinite}
.empty h3{font-size:1.4rem;margin:0 0 .4rem;color:#fff}
.empty p{color:var(--muted);margin:0 auto;max-width:520px}
@keyframes breathe{50%{box-shadow:0 0 0 14px rgba(62,224,240,.05),0 0 40px rgba(62,224,240,.25)}}

/* ---------- conteneurs Streamlit ---------- */
[data-testid="stPlotlyChart"]{border-radius:var(--r);border:1px solid var(--line);background:var(--glass);padding:10px 8px 4px;
 overflow:hidden}
[data-testid="stIFrame"],iframe{border-radius:var(--r);border:1px solid var(--line)!important}
[data-testid="stDataFrame"],[data-testid="stDataFrameResizable"]{border-radius:16px;overflow:hidden;border:1px solid var(--line)}
[data-testid="stExpander"] details{border-radius:18px;border:1px solid var(--line);background:rgba(14,16,40,.55);overflow:hidden}
[data-testid="stExpander"] summary{padding:.85rem 1.1rem}
[data-testid="stExpander"] summary:hover{background:rgba(139,123,255,.07)}
[data-testid="stExpander"] summary p{font-weight:500}
[data-testid="stForm"]{border-radius:24px;border:1px solid var(--line);background:var(--glass);padding:1.4rem 1.6rem}
[data-testid="stFileUploaderDropzone"]{border-radius:16px;border:1px dashed var(--line2);background:rgba(139,123,255,.04)}
[data-testid="stTabs"] [role="tablist"]{gap:6px;border-bottom:1px solid var(--line);flex-wrap:wrap}
[data-testid="stTabs"] button[role="tab"]{border-radius:10px 10px 0 0;padding:6px 14px;font-family:var(--mono);font-size:.78rem}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{background:rgba(139,123,255,.12)}
[data-testid="stProgress"]>div>div>div>div{background:var(--grad)!important}
[data-testid="stAlert"]{border-radius:16px}
[data-testid="stCaptionContainer"]{color:var(--dim)}
.st-key-presets button{min-height:84px;justify-content:flex-start;text-align:left;padding:14px 18px;border-radius:18px;
 background:var(--glass);border:1px solid var(--line)}
.st-key-presets button p{font-family:var(--head);font-size:1rem}
.st-key-presets button [data-testid="stIconMaterial"]{color:var(--cyan);font-size:1.5rem}
@media (max-width:900px){.hero{grid-template-columns:1fr;padding:1.8rem}.chip-art{max-width:240px}.mod{grid-template-columns:1fr}.mod-num{font-size:3.6rem}}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- gabarit Plotly
def _plotly_template():
    t = go.layout.Template(pio.templates["plotly_dark"])
    axis = dict(gridcolor="rgba(139,123,255,.09)", zerolinecolor="rgba(139,123,255,.18)", linecolor="rgba(139,123,255,.22)",
                tickfont=dict(color=MUTED, size=11), title=dict(font=dict(color=MUTED, size=12)))
    t.layout.update(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=PAL,
        font=dict(family="Inter, sans-serif", color="#c9cbef", size=12),
        title=dict(font=dict(family="Space Grotesk, sans-serif", size=16, color="#ffffff"), x=0.015, xanchor="left", y=0.97),
        xaxis=axis, yaxis=axis, legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#c9cbef"), title=dict(font=dict(color=MUTED))),
        hoverlabel=dict(bgcolor="#14173a", bordercolor=VIOLET, font=dict(family="JetBrains Mono, monospace", color="#fff", size=12)),
        margin=dict(l=12, r=12, t=58, b=12), bargap=0.28, barcornerradius=6,
        coloraxis=dict(colorscale=[[0, "#0d0f26"], [0.35, "#3b2f9e"], [0.7, VIOLET], [1, CYAN]]),
        polar=dict(bgcolor="rgba(0,0,0,0)", angularaxis=dict(gridcolor="rgba(139,123,255,.15)", linecolor="rgba(139,123,255,.25)"),
                   radialaxis=dict(gridcolor="rgba(139,123,255,.12)", linecolor="rgba(0,0,0,0)", tickfont=dict(color=MUTED, size=9))),
    )
    return t


pio.templates["nocturne"] = _plotly_template()
pio.templates.default = "nocturne"


def chart(fig, height=None):
    """Affiche une figure Plotly avec le thème maison (le thème Streamlit est désactivé)."""
    fig.update_traces(marker_line_width=0, selector=dict(type="bar"))
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, theme=None, width="stretch", config={"displaylogo": False})


# ---------------------------------------------------------------- composants
LOGO = """<svg width="42" height="42" viewBox="0 0 48 48"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#8b7bff"/><stop offset=".6" stop-color="#3ee0f0"/><stop offset="1" stop-color="#ff5fa2"/></linearGradient></defs>
<path d="M24 3 42 13.5v21L24 45 6 34.5v-21z" fill="rgba(139,123,255,.12)" stroke="url(#lg)" stroke-width="2"/>
<rect x="16" y="16" width="16" height="16" rx="3" fill="none" stroke="url(#lg)" stroke-width="2"/>
<rect x="21" y="21" width="6" height="6" rx="1" fill="url(#lg)"/>
<path d="M20 12v4M28 12v4M20 32v4M28 32v4M12 20h4M12 28h4M32 20h4M32 28h4" stroke="url(#lg)" stroke-width="1.8" stroke-linecap="round"/></svg>"""


def brand():
    html(f'<div class="brand">{LOGO}<div class="brand-name">GPU Cloud<span>OPTIMIZER</span></div></div>')


def side_status(nom, temps):
    total = sum(temps.values()) or 1.0
    mx = max(temps.values()) or 1.0
    bars = "".join(
        f'<div class="tbar"><b>{k.upper()}</b><div><span style="width:{max(4, 100 * v / mx):.0f}%;--c:{MOD_COL[i]}"></span></div><em>{v:.2f}s</em></div>'
        for i, (k, v) in enumerate(temps.items()))
    html(f'''<div class="side-card"><div class="lbl">SCÉNARIO ACTIF</div><div class="scen"><i></i>{nom}</div>
    {bars}<div class="tbar" style="margin-top:9px"><b>Σ</b><div style="background:none"></div><em style="color:#fff">{total:.2f}s</em></div></div>''')


def side_empty():
    html('<div class="side-empty">Aucun scénario résolu pour l\'instant. Lancez la chaîne pour enchaîner les 8 modèles Gurobi.</div>')


def section(titre, kicker="", sous=""):
    html(f'<div class="sec">{f"<span class=k>{kicker}</span>" if kicker else ""}<span class="t">{titre}</span>'
         f'{f"<span class=s>{sous}</span>" if sous else ""}<span class="l"></span></div>')


def module_header(i):
    m, a = MODULES[i], MOD_COL[i]
    rail = "".join(f'<span class="{"on" if j == i else "done" if j < i else ""}"></span>' for j in range(len(MODULES)))
    io = ('<span>Reçoit</span>' + "".join(f'<span class="tag">{x}</span>' for x in m["recoit"]) + '<span class="arrow">→</span><span>Transmet</span>'
          + "".join(f'<span class="tag">{x}</span>' for x in m["transmet"]))
    html(f'''<div class="mod" style="--a:{a}"><div class="mod-num">{i + 1:02d}</div><div class="mod-body">
    <div class="mod-kick">MODULE {i + 1} / 8 <span class="badge">{m["type"]}</span></div>
    <div class="mod-title">{m["titre"]}</div><div class="mod-desc">{m["desc"]}</div>
    <div class="mod-io">{io}</div><div class="rail">{rail}</div></div></div>''')


def kpis(items, accent=None):
    """items : liste de (libellé, valeur, unité, icône[, indice, ratio 0–1])."""
    cards = []
    for j, it in enumerate(items):
        label, val, unit, ico = it[:4]
        hint = it[4] if len(it) > 4 else ""
        ratio = it[5] if len(it) > 5 else None
        a = accent[j % len(accent)] if accent else PAL[j % len(PAL)]
        bar = f'<div class="kpi-bar"><span style="width:{max(0, min(1, ratio)) * 100:.0f}%"></span></div>' if ratio is not None else ""
        cards.append(f'''<div class="kpi" style="--a:{a};animation-delay:{j * 70}ms"><div class="kpi-top"><span class="kpi-ico">{icon(ico)}</span>{label}</div>
        <div class="kpi-val">{val}{f"<small>{unit}</small>" if unit else ""}</div>{f'<div class="kpi-hint">{hint}</div>' if hint else ""}{bar}</div>''')
    html(f'<div class="kpis">{"".join(cards)}</div>')


def empty_state():
    html(f'''<div class="empty"><div class="ring">{icon("cpu", 38)}</div><h3>La chaîne n'a pas encore tourné</h3>
    <p>Résolvez les 8 modèles d'optimisation M1 → M8 pour explorer la flotte, les projets, les plannings et l'énergie.</p></div>''')


def hero(d):
    p = d["params"]
    budget = p["m1"]["budget_TND"] / 1e6
    stats = [(len(d["sites"]), "data centers"), (len(d["equipes"]), "équipes IA"), (len(d["gpu_types"]), "types de GPU"),
             (len(d["projets"]), "projets candidats"), (len(d["jobs"]), "jobs"), (f"{budget:.1f}".replace(".", ",") + " M", "TND de budget")]
    st_html = "".join(f'<div class="hstat"><b>{v}</b><span>{l}</span></div>' for v, l in stats)
    cores = "".join(
        f'<rect class="core" x="{122 + c * 20}" y="{122 + r * 20}" width="14" height="14" rx="3" fill="url(#cg)" style="animation-delay:{(r * 4 + c) * 0.15 % 2.4:.2f}s"/>'
        for r in range(4) for c in range(4))
    traces = []
    for k, (x, y, dx, dy) in enumerate([(130, 110, 0, -1), (160, 110, 0, -1), (190, 110, 0, -1), (130, 210, 0, 1), (160, 210, 0, 1), (190, 210, 0, 1),
                                        (110, 130, -1, 0), (110, 160, -1, 0), (110, 190, -1, 0), (210, 130, 1, 0), (210, 160, 1, 0), (210, 190, 1, 0)]):
        l1, l2 = 34 + (k % 3) * 10, 22
        bend = 1 if k % 2 else -1
        x1, y1 = x + dx * l1, y + dy * l1
        x2, y2 = (x1 + bend * l2, y1 + dy * l2) if dy else (x1 + dx * l2, y1 + bend * l2)
        path = f"M{x} {y} L{x1} {y1} L{x2} {y2}"
        col = PAL[k % 3]
        traces.append(f'<path d="{path}" stroke="rgba(139,123,255,.28)" stroke-width="1.5" fill="none"/>'
                      f'<path class="trace" d="{path}" stroke="{col}" stroke-width="2" fill="none" style="animation-delay:{k * 0.27:.2f}s"/>'
                      f'<circle cx="{x2}" cy="{y2}" r="3.2" fill="#07081a" stroke="{col}" stroke-width="1.5"/>')
    chip = f'''<svg class="chip-art" viewBox="0 0 320 320"><defs>
    <linearGradient id="cg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8b7bff"/><stop offset="1" stop-color="#3ee0f0"/></linearGradient>
    <linearGradient id="cs" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8b7bff"/><stop offset=".5" stop-color="#3ee0f0"/><stop offset="1" stop-color="#ff5fa2"/></linearGradient>
    <radialGradient id="glow"><stop offset="0" stop-color="rgba(139,123,255,.55)"/><stop offset="1" stop-color="rgba(139,123,255,0)"/></radialGradient></defs>
    <circle cx="160" cy="160" r="150" fill="url(#glow)" opacity=".55"/>
    <g class="spin"><circle cx="160" cy="160" r="138" fill="none" stroke="rgba(62,224,240,.25)" stroke-dasharray="2 10"/>
    <circle cx="160" cy="22" r="4" fill="#3ee0f0"/><circle cx="298" cy="160" r="3" fill="#ff5fa2"/></g>
    {"".join(traces)}
    <rect x="108" y="108" width="104" height="104" rx="16" fill="#0d0f26" stroke="url(#cs)" stroke-width="2.5"/>
    <rect x="116" y="116" width="88" height="88" rx="10" fill="rgba(139,123,255,.06)"/>{cores}
    <text x="160" y="232" text-anchor="middle" font-family="JetBrains Mono" font-size="8" fill="#9ba1cc" letter-spacing="2">GUROBI · M1→M8</text></svg>'''
    html(f'''<div class="hero"><div><div class="eyebrow"><span class="pulse"></span>RECHERCHE OPÉRATIONNELLE · 8 MODÈLES GUROBI</div>
    <div class="hero-title">Orchestrer un <span class="grad">cloud GPU</span><br>pour l'entraînement d'IA</div>
    <p class="hero-sub">Un opérateur tunisien exploite des GPU sur <b>{len(d["sites"])} data centers</b> pour <b>{len(d["equipes"])} équipes IA</b>.
    De l'achat des serveurs à la maintenance, chaque module résout un problème d'optimisation et transmet ses résultats au suivant.</p>
    <div class="hero-stats">{st_html}</div></div>{chip}</div>''')


def pipeline_svg(done=False):
    """Schéma animé de la chaîne M1 → M8 avec ses flux d'information."""
    W, cy, w, h = 1200, 168, 124, 78
    cx = [75 + i * 150 for i in range(8)]
    top, bot = cy - h / 2, cy + h / 2
    defs = "".join(f'<linearGradient id="e{i}" x1="0" x2="1"><stop offset="0" stop-color="{MOD_COL[i]}"/><stop offset="1" stop-color="{MOD_COL[min(i + 1, 7)]}"/></linearGradient>'
                   for i in range(8))
    parts = []
    main = ["capacités", "projets", "quotas", "site des données", "dates de dispo", "charge kW", "charge site"]
    for i, lab in enumerate(main):
        x1, x2 = cx[i] + w / 2, cx[i + 1] - w / 2
        parts.append(f'<line x1="{x1}" y1="{cy}" x2="{x2}" y2="{cy}" stroke="rgba(139,123,255,.25)" stroke-width="2"/>'
                     f'<line class="flow" x1="{x1}" y1="{cy}" x2="{x2 - 4}" y2="{cy}" stroke="url(#e{i})" stroke-width="2.4"/>'
                     f'<path d="M{x2 - 7} {cy - 4} L{x2} {cy} L{x2 - 7} {cy + 4}" fill="none" stroke="{MOD_COL[i + 1]}" stroke-width="2"/>'
                     f'<line x1="{(x1 + x2) / 2}" y1="{cy + 4}" x2="{(x1 + x2) / 2}" y2="{bot + 18}" stroke="rgba(139,123,255,.22)" stroke-dasharray="2 3"/>'
                     f'<text class="lab" x="{(x1 + x2) / 2}" y="{bot + 32}" text-anchor="middle">{lab}</text>')
    for a, b, peak, lab, col in [(0, 3, 28, "pools", MOD_COL[0]), (3, 5, 58, "durées", MOD_COL[3]), (5, 7, 58, "GPU libres", MOD_COL[5])]:
        xa, xb = cx[a] + 18, cx[b] - 18
        d = f"M{xa} {top} C{xa} {peak} {xb} {peak} {xb} {top - 6}"
        parts.append(f'<path d="{d}" fill="none" stroke="rgba(139,123,255,.2)" stroke-width="1.6"/>'
                     f'<path class="flow" d="{d}" fill="none" stroke="{col}" stroke-width="2" opacity=".9"/>'
                     f'<path d="M{xb - 4} {top - 12} L{xb} {top - 5} L{xb + 4} {top - 12}" fill="none" stroke="{col}" stroke-width="2"/>'
                     f'<rect x="{(xa + xb) / 2 - 38}" y="{peak + 13}" width="76" height="18" rx="9" fill="#0d0f26" stroke="rgba(139,123,255,.3)"/>'
                     f'<text class="lab" x="{(xa + xb) / 2}" y="{peak + 25.5}" text-anchor="middle" fill="#c9cbef">{lab}</text>')
    for i, m in enumerate(MODULES):
        c = MOD_COL[i]
        status = (f'<circle cx="{cx[i] + w / 2 - 12}" cy="{top + 12}" r="3.5" fill="#3ef0a8"><animate attributeName="opacity" values="1;.3;1" dur="2s" '
                  f'begin="{i * 0.2:.1f}s" repeatCount="indefinite"/></circle>') if done else ""
        parts.append(f'<g class="node"><rect x="{cx[i] - w / 2}" y="{top}" width="{w}" height="{h}" rx="16" fill="#0d0f26" stroke="{c}" stroke-opacity=".75" stroke-width="1.5"/>'
                     f'<rect x="{cx[i] - w / 2}" y="{top}" width="{w}" height="{h}" rx="16" fill="{c}" fill-opacity=".08"/>'
                     f'<rect x="{cx[i] - 22}" y="{top}" width="44" height="2.5" rx="1" fill="{c}"/>{status}'
                     f'<text class="code" x="{cx[i]}" y="{top + 24}" text-anchor="middle" fill="{c}">{m["code"]}</text>'
                     f'<text class="ttl" x="{cx[i]}" y="{top + 45}" text-anchor="middle">{m["court"]}</text>'
                     f'<text class="typ" x="{cx[i]}" y="{top + 63}" text-anchor="middle">{m["type"]}</text></g>')
    html(f'<div class="pipe-wrap"><svg class="pipe" viewBox="0 0 {W} 260"><defs>{defs}</defs>{"".join(parts)}</svg></div>')
