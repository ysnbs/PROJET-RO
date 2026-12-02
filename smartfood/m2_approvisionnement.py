"""Module 2 — Approvisionnement multi-fournisseurs et mélange qualité (PL).

Flots continus fournisseurs -> entrepôts ouverts (sortie du module 1), par
produit, sur l'horizon de planification. Contraintes : satisfaction de la
demande agrégée (affectation du module 1), capacités fournisseurs, qualité
moyenne minimale du mélange (contrainte de mélange linéarisée), part maximale
d'un fournisseur (diversification du risque) et plafond d'émissions de CO2.
Le PL fournit aussi les prix duaux (valeur marginale des capacités).
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .data import Dataset, distance_matrix


def horizon_demand(ds: Dataset, affectation: pd.DataFrame) -> pd.DataFrame:
    wd = ds.weekly_demand().merge(affectation[["supermarche", "entrepot"]], on="supermarche")
    return wd.groupby(["entrepot", "produit"], as_index=False)["demande"].sum()


def solve(ds: Dataset, m1: dict, verbose: bool = False) -> dict:
    p, sc = ds.params["m2"], ds.params["scenario"]
    ent = m1["entrepots"]
    W = list(ent["entrepot"])
    P = ds.products
    fourn = ds.fournisseurs
    offres = ds.offres.set_index(["fournisseur", "produit"])
    O = list(offres.index)
    qmin = ds.produits.set_index("code")["qualite_min"]

    D = horizon_demand(ds, m1["affectation"]).set_index(["entrepot", "produit"])["demande"]
    dist = distance_matrix(fourn, ent.rename(columns={"entrepot": "id"}), ds.params["facteur_sinuosite"])
    tau = p["cout_transport_pal_km"] * sc.get("mult_transport", 1.0)
    alpha = p["part_max_fournisseur"]

    m = gp.Model("M2_approvisionnement")
    m.Params.OutputFlag = int(verbose)
    idx = [(f, w, pr) for (f, pr) in O for w in W]
    x = m.addVars(idx, lb=0.0, name="x")
    r = m.addVars(W, P, lb=0.0, name="rupture")

    unit = {(f, w, pr): offres.loc[(f, pr), "prix"] + tau * dist.loc[f, w] for (f, w, pr) in idx}
    achat = gp.quicksum(offres.loc[(f, pr), "prix"] * x[f, w, pr] for (f, w, pr) in idx)
    transp = gp.quicksum(tau * dist.loc[f, w] * x[f, w, pr] for (f, w, pr) in idx)
    m.setObjective(achat + transp + p["penalite_rupture"] * r.sum(), GRB.MINIMIZE)

    dem = m.addConstrs((x.sum("*", w, pr) + r[w, pr] == D.get((w, pr), 0.0) for w in W for pr in P), "demande")
    cap = m.addConstrs((x.sum(f, "*", pr) <= offres.loc[(f, pr), "capacite_horizon"] for (f, pr) in O), "capacite")
    qual = m.addConstrs((gp.quicksum((offres.loc[(f, pr), "qualite"] - qmin[pr]) * x[f, w, pr]
                                     for (f, pp) in O if pp == pr) >= 0
                         for w in W for pr in P), "qualite")
    n_sup = ds.offres.groupby("produit")["fournisseur"].nunique()
    m.addConstrs((x[f, w, pr] <= alpha * D.get((w, pr), 0.0) for (f, w, pr) in idx if n_sup[pr] > 1), "diversif")
    co2_expr = gp.quicksum(p["emission_kg_pal_km"] * dist.loc[f, w] / 1000 * x[f, w, pr] for (f, w, pr) in idx)
    co2 = m.addConstr(co2_expr <= p["co2_max_tonnes"], "co2")
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        return {"status": "infaisable", "message": "Le plan d'approvisionnement est infaisable.",
                "model_size": _size(m)}

    flows = pd.DataFrame([{"fournisseur": f, "entrepot": w, "produit": pr, "quantite": x[f, w, pr].X,
                           "cout_unitaire": unit[f, w, pr], "distance_km": float(dist.loc[f, w]),
                           "qualite": float(offres.loc[(f, pr), "qualite"])}
                          for (f, w, pr) in idx if x[f, w, pr].X > 1e-6])
    flows["cout_total"] = flows["quantite"] * flows["cout_unitaire"]
    g = flows.groupby(["entrepot", "produit"])
    landed = (g["cout_total"].sum() / g["quantite"].sum()).rename("cout_rendu").reset_index()
    qual_moy = (g.apply(lambda d: (d["qualite"] * d["quantite"]).sum() / d["quantite"].sum(), include_groups=False)
                .rename("qualite_moy").reset_index())
    landed = landed.merge(qual_moy, on=["entrepot", "produit"])
    # entrepôt/produit sans flux (rupture totale) : coût = pénalité
    full = pd.MultiIndex.from_product([W, P], names=["entrepot", "produit"]).to_frame(index=False)
    landed = full.merge(landed, how="left", on=["entrepot", "produit"])
    landed["cout_rendu"] = landed["cout_rendu"].fillna(p["penalite_rupture"])

    duals_cap = pd.DataFrame([{"fournisseur": f, "produit": pr,
                               "capacite": float(offres.loc[(f, pr), "capacite_horizon"]),
                               "utilise": float(sum(x[f, w, pr].X for w in W)),
                               "prix_dual": -cap[f, pr].Pi} for (f, pr) in O])
    duals_cap["taux_util"] = duals_cap["utilise"] / duals_cap["capacite"].clip(lower=1e-9)
    ruptures = pd.DataFrame([{"entrepot": w, "produit": pr, "rupture": r[w, pr].X}
                             for w in W for pr in P if r[w, pr].X > 1e-6])
    return {
        "status": "optimal", "objectif": m.ObjVal, "cout_achat": achat.getValue(),
        "cout_transport": transp.getValue(), "rupture_totale": float(sum(v.X for v in r.values())),
        "co2_tonnes": co2_expr.getValue(), "co2_max": p["co2_max_tonnes"], "co2_dual": -co2.Pi,
        "flux": flows, "cout_rendu": landed, "duals_capacite": duals_cap,
        "duals_qualite": pd.DataFrame([{"entrepot": w, "produit": pr, "prix_dual": qual[w, pr].Pi}
                                       for w in W for pr in P]),
        "ruptures": ruptures, "temps_s": m.Runtime, "model_size": _size(m),
    }


def _size(m: gp.Model) -> dict:
    return {"variables": m.NumVars, "binaires": 0, "entieres": 0, "contraintes": m.NumConstrs}
