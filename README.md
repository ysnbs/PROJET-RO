# SmartFood — Optimisation intégrée de la chaîne d'approvisionnement alimentaire

Projet de Recherche Opérationnelle (Python + Gurobi). Quatre modules d'optimisation interconnectés :

| Module | Problème | Classe | Fichier |
|---|---|---|---|
| M1 | Localisation-dimensionnement des entrepôts (taille S/L, capacités froid/sec, budget, distance max.) | PLNE | `smartfood/m1_localisation.py` |
| M2 | Approvisionnement multi-fournisseurs, mélange qualité, diversification, plafond CO₂ + prix duaux | PL | `smartfood/m2_approvisionnement.py` |
| M3 | Commandes et stocks sur 12 semaines (coûts fixes, MOQ, péremption, capacités, budget) | PLM | `smartfood/m3_stocks.py` |
| M4 | Tournées VRP à fenêtres de temps souples (MTZ), flotte propre + location | PLNE | `smartfood/m4_tournees.py` |

Chaînage : M1 (entrepôts ouverts, affectations) → M2 (coûts rendus) → M3 (plan, semaine de pointe) → M4 (tournées).
Chaque exécution est enregistrée dans la base commune `results/smartfood.db` (SQLite).

## Installation

```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

`pip install gurobipy` fournit une licence restreinte (2 000 variables / contraintes par modèle), suffisante pour
le jeu de données fourni. Pour des instances plus grandes, installez une licence académique gratuite
(`grbgetkey`).

## Exécution

```bash
streamlit run app.py          # interface graphique → http://localhost:8501
python run_scenarios.py       # reproduit tous les résultats du rapport (6 scénarios + sensibilité)
python tools/generate_data.py # régénère le jeu de données de référence (graine fixe)
```

`run_scenarios.py` écrit les classeurs Excel et le CSV des KPI dans `results/`, les figures dans
`rapport/figures/` et les tableaux LaTeX dans `rapport/tables/`.

## Interface (5 pages)

1. **Données** : import du jeu de référence, d'un classeur Excel (une feuille par table) ou de fichiers CSV/JSON ;
   validation, édition des tables et des paramètres.
2. **Optimisation & scénario** : coûts de transport, demande, budgets, entrepôts indisponibles, fournisseurs
   défaillants, semaine routée ; lancement de M1 → M4.
3. **Résultats** : KPI, carte du réseau (schéma Plotly hors ligne ou carte Folium), un onglet par module.
4. **Comparaison de scénarios** : 6 scénarios prédéfinis, décomposition des coûts, écarts.
5. **Export & historique** : Excel, JSON, enregistrement SQLite.

## Données (`data/`)

`produits.csv`, `sites_candidats.csv`, `supermarches.csv`, `demande.csv`, `saisonnalite.csv`, `fournisseurs.csv`,
`offres.csv`, `parametres.json` et le classeur équivalent `smartfood_donnees.xlsx`. Pour importer vos propres
données, gardez les mêmes noms de fichiers/feuilles et de colonnes.

## Rapport

`rapport/rapport_detaille.tex` (compiler avec `cd rapport && latexmk -pdf rapport_detaille.tex`, nécessite le paquet
`texlive-lang-french`) ; le PDF compilé est `rapport/rapport_detaille.pdf`. Captures d'écran : `rapport/figures/captures/` ;
photos des membres : `rapport/figures/membres/membre1.jpg` … `membre7.jpg`.

## Scénarios prédéfinis

S0 référence · S1 transport +30 % · S2 panne de l'entrepôt W2 (La Manouba) · S3 laiterie du Nord −60 % ·
S4 demande +15 % · S5 budget d'achat −25 %.
