# GPU Cloud Optimizer : projet de Recherche Opérationnelle (GL3)

Suite intégrée d'aide à la décision pour un **cloud GPU dédié à l'entraînement de modèles d'IA**.
Elle comprend 9 modèles d'optimisation **Gurobi** interconnectés et une interface **Streamlit**.

## Les 9 modules (chaîne M1 → M9)

| Module | Problème | Type | Reçoit | Transmet |
|---|---|---|---|---|
| M1 | Achat de la flotte GPU (sac à dos multidimensionnel) | PLNE | données | pools (site, type, nœuds), capacités |
| M2 | Sélection des projets IA | PLNE | capacités M1 | projets retenus |
| M3 | Quotas d'heures GPU par équipe (équité max-min) | PL | M1, M2 | quotas Q[équipe, type] |
| M4 | Affectation des jobs aux pools | PLNE | M1, M2, M3 | pool et durée de chaque job |
| M5 | Transfert des datasets (flot multi-produits jour par jour) | PL | M4 | date de disponibilité des jobs |
| M6 | Ordonnancement des entraînements (indexé par le temps) | PLM | M1, M4, M5 | Gantt, charge kW, GPU occupés |
| M7 | Gestion de l'énergie (réseau, solaire, batterie, décalage) | PL | M6 | profil de puissance par site |
| M8 | Planification de la maintenance | PLM | M1, M6, M7 | plan d'interventions |
| M9 | Sécurité et résilience : réplication des checkpoints et datasets | PLNE | M1, M4, M5, M6 | plan de réplication, perte si panne de site |

## Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

`pip install gurobipy` installe une licence restreinte (2 000 variables / contraintes par modèle), ce qui suffit pour les données fournies
(au plus environ 1 000 variables par modèle). Avec une licence académique Gurobi, rien ne change.

## Lancer l'interface

```bash
streamlit run app.py
```

1. Cliquer sur **▶ Lancer la chaîne complète** dans la barre latérale.
2. Parcourir les pages M1 à M9 (KPI, cartes, Gantt, graphiques).
3. Modifier les données : page **Accueil** (tableaux éditables, import CSV / Excel / JSON) ou panneau **Modifier** de chaque module (tableaux et paramètres du module), puis relancer.
4. Page **Scénarios** : scénarios prédéfinis (panne GPU, électricité +60 %, budget −25 %, câble coupé, deadlines, durées, panne du site de Tunis) ou scénario personnalisé, puis comparaison et export Excel.

## Reproduire les résultats du rapport (sans interface)

```bash
python run_pipeline.py            # ou : python run_pipeline.py chemin/vers/autres_donnees
```

Le script écrit `results/comparaison_scenarios.csv` et un classeur Excel par scénario.

## Données (`data/`)

| Fichier | Contenu |
|---|---|
| gpu_types.csv | types de GPU : mémoire, vitesse (A100-éq.), puissance, prix d'un serveur de 8 GPU |
| sites.csv | data centers : racks, puissance max, PUE, CO₂, solaire, batterie, souveraineté, techniciens, stockage et coûts de réplication |
| equipes.csv | équipes IA : priorité, budget interne |
| projets.csv | projets : équipe, valeur, deadline, prérequis, exclusivité, données sensibles |
| jobs.csv | jobs d'entraînement : nb de GPU, durée sur A100, mémoire, dataset, prédécesseur |
| datasets.csv | datasets : taille (To), nœud source |
| reseau_noeuds.csv / reseau_arcs.csv | réseau de transfert : capacités (To/jour), coûts, liens internationaux |
| liens_replication.csv | liens de réplication entre sites : débit (To/jour), coût (TND/To), international |
| tarifs.csv | prix de l'électricité et facteur solaire par site et par tranche horaire |
| maintenance.csv | interventions : site, cible, durée, techniciens, fenêtre |
| parametres.json | paramètres des modèles (budget, pénalités, rendements…) |
| donnees_completes.xlsx | toutes les tables + paramètres dans un seul classeur (importable dans l'interface) |

## Structure du code

```
app.py                 interface Streamlit
run_pipeline.py        exécution en ligne de commande des scénarios
core/data.py           chargement CSV / Excel / JSON
core/common.py         horizon temporel, durées effectives
core/m1_flotte.py … core/m9_resilience.py    les 9 modèles gurobipy
core/pipeline.py       enchaînement M1 → M9 et KPI globaux
core/export.py         export Excel
```

## Remarques

Les cartes utilisent les tuiles OpenStreetMap : il faut une connexion Internet pour afficher le fond de carte.
