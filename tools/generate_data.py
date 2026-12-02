"""Génère le jeu de données de référence SmartFood (Tunisie).

Produit des fichiers CSV + un classeur Excel + un fichier JSON de paramètres
dans le dossier data/. Graine fixée => résultats reproductibles.
Usage : python tools/generate_data.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
DATA = Path(__file__).resolve().parents[1] / "data"
DATA.mkdir(exist_ok=True)

# ---------------------------------------------------------------- produits
produits = pd.DataFrame([
    # code, nom, type, duree_vie (sem.), prix_ref (TND/palette), cout_stockage (TND/pal/sem), cout_commande, moq, qualite_min, ss_ratio
    ["LAI", "Lait & produits laitiers", "froid", 2, 900, 30, 300, 4, 7.5, 0.30],
    ["LEG", "Légumes frais", "froid", 1, 650, 35, 250, 4, 7.0, 0.20],
    ["FRU", "Fruits frais", "froid", 2, 1000, 30, 280, 4, 7.0, 0.25],
    ["CER", "Céréales & pâtes", "sec", 12, 750, 6, 400, 8, 6.5, 0.50],
    ["HUI", "Huile d'olive", "sec", 26, 4200, 12, 450, 3, 8.0, 0.50],
], columns=["code", "nom", "type", "duree_vie_sem", "prix_ref", "cout_stockage",
            "cout_commande", "moq", "qualite_min", "ratio_stock_securite"])

# ---------------------------------------------------------- sites candidats
sites = pd.DataFrame([
    ["W1", "Ben Arous (Tunis Sud)", 36.75, 10.23, 1.15],
    ["W2", "La Manouba", 36.81, 10.10, 1.05],
    ["W3", "Bizerte - Menzel Jemil", 37.24, 9.91, 0.90],
    ["W4", "Grombalia (Cap Bon)", 36.60, 10.50, 0.92],
    ["W5", "Enfidha (Sousse)", 36.13, 10.38, 0.95],
    ["W6", "Kairouan", 35.68, 10.10, 0.80],
    ["W7", "Sfax", 34.74, 10.76, 0.98],
    ["W8", "Gabès", 33.88, 10.10, 0.82],
], columns=["id", "nom", "lat", "lon", "indice_cout"])
# Deux tailles possibles par site : S (petit) et L (grand)
for size, f, capex, thf, ths, stf, sts, flotte in [
        ("S", 160_000, 500_000, 60, 20, 90, 150, 3),
        ("L", 290_000, 900_000, 130, 40, 200, 320, 5)]:
    sites[f"cout_fixe_{size}"] = (f * sites["indice_cout"]).round(-3)
    sites[f"capex_{size}"] = (capex * sites["indice_cout"]).round(-3)
    sites[f"debit_froid_{size}"] = thf      # palettes / semaine
    sites[f"debit_sec_{size}"] = ths
    sites[f"stock_froid_{size}"] = stf      # palettes stockables
    sites[f"stock_sec_{size}"] = sts
    sites[f"flotte_{size}"] = flotte
sites = sites.drop(columns="indice_cout")
sites["disponible"] = 1

# ------------------------------------------------------------- supermarchés
sm = pd.DataFrame([
    ["C01", "Tunis Centre", 36.80, 10.18, "Super"],
    ["C02", "Ariana", 36.86, 10.19, "Hyper"],
    ["C03", "La Marsa", 36.88, 10.32, "Super"],
    ["C04", "Les Berges du Lac", 36.84, 10.27, "Hyper"],
    ["C05", "Ben Arous", 36.75, 10.22, "Super"],
    ["C06", "Manouba", 36.81, 10.09, "Proximite"],
    ["C07", "Bizerte", 37.27, 9.87, "Super"],
    ["C08", "Mateur", 37.04, 9.66, "Proximite"],
    ["C09", "Béja", 36.73, 9.18, "Super"],
    ["C10", "Jendouba", 36.50, 8.78, "Proximite"],
    ["C11", "Le Kef", 36.17, 8.70, "Proximite"],
    ["C12", "Nabeul", 36.45, 10.73, "Super"],
    ["C13", "Hammamet", 36.40, 10.61, "Hyper"],
    ["C14", "Zaghouan", 36.40, 10.14, "Proximite"],
    ["C15", "Sousse Centre", 35.83, 10.64, "Hyper"],
    ["C16", "Sousse Sahloul", 35.84, 10.59, "Super"],
    ["C17", "Monastir", 35.77, 10.83, "Super"],
    ["C18", "Mahdia", 35.50, 11.06, "Proximite"],
    ["C19", "Kairouan", 35.67, 10.09, "Super"],
    ["C20", "Siliana", 36.08, 9.37, "Proximite"],
    ["C21", "Sfax Centre", 34.73, 10.75, "Hyper"],
    ["C22", "Sfax Route de Tunis", 34.80, 10.72, "Super"],
    ["C23", "Gabès", 33.89, 10.09, "Super"],
    ["C24", "Médenine", 33.35, 10.50, "Proximite"],
    ["C25", "Gafsa", 34.42, 8.78, "Proximite"],
    ["C26", "Sidi Bouzid", 35.04, 9.48, "Super"],
], columns=["id", "nom", "lat", "lon", "format"])
fenetres = {"Hyper": (300, 600), "Super": (360, 720), "Proximite": (420, 780)}  # minutes depuis minuit
sm["tw_debut"] = sm["format"].map(lambda f: fenetres[f][0])
sm["tw_fin"] = sm["format"].map(lambda f: fenetres[f][1])

# ------------------------------------------------------------------ demande
base = {"Hyper": [5, 6, 4, 3, 0.8], "Super": [3, 4, 2.5, 2, 0.5], "Proximite": [1.5, 2, 1.2, 1, 0.25]}
rows = []
for _, c in sm.iterrows():
    for p, b in zip(produits["code"], base[c["format"]]):
        rows.append([c["id"], p, round(b * rng.uniform(0.85, 1.15), 2)])
demande = pd.DataFrame(rows, columns=["supermarche", "produit", "demande_hebdo"])

# saisonnalité sur 12 semaines (pic Ramadan + Aïd)
saison = pd.DataFrame({
    "semaine": range(1, 13),
    "coef": [1.00, 0.98, 1.02, 1.00, 1.05, 1.22, 1.28, 1.25, 1.20, 1.33, 0.95, 1.00],
    "evenement": ["", "", "", "", "", "Ramadan S1", "Ramadan S2", "Ramadan S3",
                  "Ramadan S4", "Aïd", "", ""],
})

# --------------------------------------------------------------- fournisseurs
fourn = pd.DataFrame([
    ["F1", "Coopérative laitière du Nord (Béja)", 36.73, 9.18],
    ["F2", "Laiterie du Sahel (Mahdia)", 35.55, 10.95],
    ["F3", "Primeurs du Cap Bon (Nabeul)", 36.55, 10.65],
    ["F4", "Vergers de Sidi Bouzid", 35.04, 9.48],
    ["F5", "Domaine agricole de Jendouba", 36.50, 8.78],
    ["F6", "Minoterie du Kef", 36.17, 8.70],
    ["F7", "Huilerie de Sfax", 34.74, 10.76],
    ["F8", "Oasis de Gabès", 33.88, 10.10],
    ["F9", "Centrale d'import (port de Radès)", 36.77, 10.27],
], columns=["id", "nom", "lat", "lon"])

tot = demande.groupby("produit")["demande_hebdo"].sum() * saison["coef"].sum()
# offres : fournisseur, produit, coef prix, part de capacité (de la demande totale), qualité
offres_spec = [
    ["F1", "LAI", 1.02, 0.55, 8.6], ["F2", "LAI", 0.95, 0.45, 7.2],
    ["F3", "LEG", 1.00, 0.50, 8.2], ["F3", "FRU", 1.05, 0.35, 7.8],
    ["F4", "LEG", 0.90, 0.40, 7.0], ["F4", "FRU", 0.92, 0.45, 8.3],
    ["F5", "LEG", 0.85, 0.30, 6.4], ["F5", "CER", 0.95, 0.40, 6.8],
    ["F6", "CER", 0.92, 0.55, 7.4],
    ["F7", "HUI", 0.95, 0.80, 8.9], ["F7", "CER", 1.00, 0.25, 6.2],
    ["F8", "FRU", 0.88, 0.30, 6.6], ["F8", "LEG", 0.88, 0.20, 6.5],
    ["F9", "LAI", 1.25, 0.40, 7.5], ["F9", "LEG", 1.30, 0.30, 7.4],
    ["F9", "FRU", 1.30, 0.30, 7.6], ["F9", "CER", 1.15, 0.50, 7.0],
    ["F9", "HUI", 1.20, 0.40, 7.8],
]
prix_ref = produits.set_index("code")["prix_ref"]
offres = pd.DataFrame([
    [f, p, round(prix_ref[p] * k), round(tot[p] * part), q] for f, p, k, part, q in offres_spec
], columns=["fournisseur", "produit", "prix", "capacite_horizon", "qualite"])

# --------------------------------------------------------------- paramètres
params = {
    "horizon_semaines": 12,
    "semaines_par_an": 52,
    "facteur_sinuosite": 1.25,
    "m1": {"cout_transport_pal_km": 0.35, "budget_capex": 3_200_000, "distance_max_km": 260,
           "nb_min_entrepots": 2, "nb_max_entrepots": 5},
    "m2": {"cout_transport_pal_km": 0.20, "part_max_fournisseur": 0.75,
           "emission_kg_pal_km": 0.08, "co2_max_tonnes": 44.0, "penalite_rupture": 6000},
    "m3": {"budget_achat_hebdo": 400_000, "facteur_reception": 1.20, "penalite_vente_perdue": 3000},
    "m4": {"capacite_camion_pal": 14, "cout_km": 2.2, "cout_fixe_camion": 180, "cout_location_camion": 450,
           "max_location": 3, "vitesse_kmh": 65, "service_fixe_min": 20, "service_par_pal_min": 3,
           "depart_min": 240, "duree_max_tournee_min": 600, "penalite_retard_min": 15,
           "livraisons_par_semaine": 3, "temps_limite_s": 20},
    "scenario": {"nom": "Référence", "mult_transport": 1.0, "mult_demande": 1.0,
                 "sites_indisponibles": [], "mult_capacite_fournisseur": {}, "mult_budget_capex": 1.0,
                 "mult_budget_achat": 1.0},
}

for name, df in [("produits", produits), ("sites_candidats", sites), ("supermarches", sm),
                 ("demande", demande), ("saisonnalite", saison), ("fournisseurs", fourn), ("offres", offres)]:
    df.to_csv(DATA / f"{name}.csv", index=False, encoding="utf-8")
with pd.ExcelWriter(DATA / "smartfood_donnees.xlsx") as xw:
    for name, df in [("produits", produits), ("sites_candidats", sites), ("supermarches", sm),
                     ("demande", demande), ("saisonnalite", saison), ("fournisseurs", fourn), ("offres", offres)]:
        df.to_excel(xw, sheet_name=name, index=False)
(DATA / "parametres.json").write_text(json.dumps(params, indent=2, ensure_ascii=False), encoding="utf-8")
print("Demande totale sur l'horizon (palettes) :\n", tot.round(0))
print("Fichiers écrits dans", DATA)
