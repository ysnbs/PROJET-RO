"""Orchestration de la chaîne M1 -> M2 -> M3 -> M4 et indicateurs globaux."""
from __future__ import annotations

import time

from . import m1_localisation, m2_approvisionnement, m3_stocks, m4_tournees
from .data import Dataset, apply_scenario

SCENARIOS = {
    "S0 - Référence": {},
    "S1 - Transport +30 %": {"mult_transport": 1.30},
    "S2 - Panne entrepôt La Manouba": {"sites_indisponibles": ["W2"]},
    "S3 - Défaillance laiterie du Nord (-60 %)": {"mult_capacite_fournisseur": {"F1": 0.40}},
    "S4 - Demande +15 % (pic)": {"mult_demande": 1.15},
    "S5 - Budget achats -25 %": {"mult_budget_achat": 0.75},
}


def run(ds: Dataset, scenario: dict | None = None, week: int | None = None, verbose=False,
        progress=None) -> dict:
    """Exécute la chaîne complète. `progress(étape, texte)` est un rappel optionnel."""
    if scenario is not None:
        ds = apply_scenario(ds, scenario)
    say = progress or (lambda *_: None)
    out = {"scenario": ds.params["scenario"], "dataset": ds}
    t0 = time.time()

    say(1, "Module 1 — localisation des entrepôts (PLNE)")
    out["m1"] = m1 = m1_localisation.solve(ds, verbose)
    if m1["status"] == "infaisable":
        out["status"] = "M1 infaisable"
        return out
    say(2, "Module 2 — approvisionnement & qualité (PL)")
    out["m2"] = m2 = m2_approvisionnement.solve(ds, m1, verbose)
    if m2["status"] == "infaisable":
        out["status"] = "M2 infaisable"
        return out
    say(3, "Module 3 — commandes & stocks multi-période (PLM)")
    out["m3"] = m3 = m3_stocks.solve(ds, m1, m2, verbose)
    if m3["status"] == "infaisable":
        out["status"] = "M3 infaisable"
        return out
    say(4, "Module 4 — tournées VRPTW (PLNE)")
    out["m4"] = m4 = m4_tournees.solve(ds, m1, m3, week, verbose)
    out["status"] = "ok"
    out["temps_total_s"] = time.time() - t0
    out["kpi"] = kpis(ds, out)
    return out


def kpis(ds: Dataset, r: dict) -> dict:
    H = len(ds.T)
    share = H / ds.params["semaines_par_an"]
    m1, m2, m3, m4 = r["m1"], r["m2"], r["m3"], r["m4"]
    fixe = m1["cout_fixe_annuel"] * share
    total = fixe + m3["objectif"] + m4["cout_horizon"]
    pal = m3["plan"]["demande"].sum()
    return {
        "Entrepôts ouverts": len(m1["entrepots"]),
        "Configuration": ", ".join(f"{w}({s})" for w, s in zip(m1["entrepots"]["entrepot"], m1["entrepots"]["taille"])),
        "CAPEX (TND)": m1["capex"],
        "Coût fixe entrepôts / horizon": fixe,
        "Coût achats rendus (M3)": m3["cout_achat"],
        "Coût de commande": m3["cout_commande"],
        "Coût de stockage": m3["cout_stockage"],
        "Coût ventes perdues": m3["cout_ventes_perdues"],
        "Coût distribution / horizon": m4["cout_horizon"],
        "Coût logistique total": total,
        "Coût par palette": total / pal if pal else 0,
        "Taux de service": m3["taux_service"],
        "Qualité moyenne pondérée": float((m2["flux"]["qualite"] * m2["flux"]["quantite"]).sum()
                                          / m2["flux"]["quantite"].sum()),
        "CO2 approvisionnement (t)": m2["co2_tonnes"],
        "Distance moyenne de service (km)": m1["distance_moyenne_km"],
        "Camions / jour (pointe)": m4["nb_camions"],
        "Camions loués": m4["nb_location"],
        "Remplissage moyen camions": m4["taux_remplissage"],
        "Retards cumulés (min)": m4["retard_total"],
        "Nb commandes": m3["nb_commandes"],
    }


def run_all_scenarios(ds: Dataset, scenarios: dict | None = None, verbose=False) -> dict:
    return {name: run(ds, sc, verbose=verbose) for name, sc in (scenarios or SCENARIOS).items()}
