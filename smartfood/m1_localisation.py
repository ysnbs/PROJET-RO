"""Module 1 — Localisation-dimensionnement des entrepôts (PLNE).

Problème de localisation capacitaire à affectation unique, avec choix de la
taille (S/L) de chaque entrepôt, capacités distinctes froid / sec, budget
d'investissement, distance maximale de service et nombre d'entrepôts borné.
Toutes les variables sont binaires.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .data import SIZES, Dataset, distance_matrix


def solve(ds: Dataset, verbose: bool = False) -> dict:
    p, sc = ds.params["m1"], ds.params["scenario"]
    sites = ds.sites_candidats.set_index("id")
    sm = ds.supermarches
    ptype = ds.product_type()
    weeks_year = ds.params["semaines_par_an"]

    W = list(sites.index)
    C = list(sm["id"])
    dist = distance_matrix(sites.reset_index(), sm, ds.params["facteur_sinuosite"])

    # Demande hebdomadaire moyenne par supermarché (palettes), froid / sec
    wd = ds.weekly_demand()
    wd["type"] = wd["produit"].map(ptype)
    avg = wd.groupby(["supermarche", "type"])["demande"].sum().unstack(fill_value=0) / len(ds.T)
    dF = avg.get("froid", pd.Series(0, index=C)).reindex(C, fill_value=0)
    dS = avg.get("sec", pd.Series(0, index=C)).reindex(C, fill_value=0)
    dTot = dF + dS

    tau = p["cout_transport_pal_km"] * sc.get("mult_transport", 1.0)
    budget = p["budget_capex"] * sc.get("mult_budget_capex", 1.0)

    m = gp.Model("M1_localisation")
    m.Params.OutputFlag = int(verbose)
    m.Params.TimeLimit = 60
    y = m.addVars(W, SIZES, vtype=GRB.BINARY, name="y")
    x = m.addVars(W, C, vtype=GRB.BINARY, name="x")

    fixed = gp.quicksum(sites.loc[w, f"cout_fixe_{s}"] * y[w, s] for w in W for s in SIZES)
    transport = gp.quicksum(weeks_year * tau * dist.loc[w, c] * dTot[c] * x[w, c] for w in W for c in C)
    m.setObjective(fixed + transport, GRB.MINIMIZE)

    m.addConstrs((x.sum("*", c) == 1 for c in C), "affectation")
    m.addConstrs((y.sum(w, "*") <= 1 for w in W), "une_taille")
    m.addConstrs((x[w, c] <= y.sum(w, "*") for w in W for c in C), "ouvert")
    m.addConstrs((gp.quicksum(dF[c] * x[w, c] for c in C)
                  <= gp.quicksum(sites.loc[w, f"debit_froid_{s}"] * y[w, s] for s in SIZES)
                  for w in W), "cap_froid")
    m.addConstrs((gp.quicksum(dS[c] * x[w, c] for c in C)
                  <= gp.quicksum(sites.loc[w, f"debit_sec_{s}"] * y[w, s] for s in SIZES)
                  for w in W), "cap_sec")
    m.addConstr(gp.quicksum(sites.loc[w, f"capex_{s}"] * y[w, s] for w in W for s in SIZES) <= budget, "budget")
    m.addConstr(y.sum() >= p["nb_min_entrepots"], "nb_min")
    m.addConstr(y.sum() <= p["nb_max_entrepots"], "nb_max")
    for w in W:
        if int(sites.loc[w, "disponible"]) == 0:
            for s in SIZES:
                y[w, s].UB = 0
        for c in C:
            if dist.loc[w, c] > p["distance_max_km"]:
                x[w, c].UB = 0
    m.optimize()

    if m.SolCount == 0:
        return {"status": "infaisable", "message": "Aucune configuration d'entrepôts ne respecte "
                "budget, capacités et distance maximale.", "model_size": _size(m)}

    opened = {w: s for w in W for s in SIZES if y[w, s].X > 0.5}
    assign = {c: w for c in C for w in W if x[w, c].X > 0.5}
    rows = []
    for w, s in opened.items():
        cl = [c for c in C if assign[c] == w]
        rows.append({
            "entrepot": w, "nom": sites.loc[w, "nom"], "taille": s, "lat": sites.loc[w, "lat"],
            "lon": sites.loc[w, "lon"], "nb_clients": len(cl),
            "charge_froid": float(dF[cl].sum()), "cap_froid": float(sites.loc[w, f"debit_froid_{s}"]),
            "charge_sec": float(dS[cl].sum()), "cap_sec": float(sites.loc[w, f"debit_sec_{s}"]),
            "stock_froid": float(sites.loc[w, f"stock_froid_{s}"]),
            "stock_sec": float(sites.loc[w, f"stock_sec_{s}"]),
            "flotte": int(sites.loc[w, f"flotte_{s}"]),
            "cout_fixe_an": float(sites.loc[w, f"cout_fixe_{s}"]),
            "capex": float(sites.loc[w, f"capex_{s}"]),
        })
    ent = pd.DataFrame(rows)
    ent["taux_util_froid"] = ent["charge_froid"] / ent["cap_froid"]
    ent["taux_util_sec"] = ent["charge_sec"] / ent["cap_sec"]
    aff = pd.DataFrame([{"supermarche": c, "entrepot": w, "distance_km": float(dist.loc[w, c]),
                         "demande_hebdo": float(dTot[c])} for c, w in assign.items()])
    return {
        "status": "optimal" if m.Status == GRB.OPTIMAL else "réalisable",
        "objectif_annuel": m.ObjVal,
        "cout_fixe_annuel": fixed.getValue(),
        "cout_transport_annuel": transport.getValue(),
        "capex": float(ent["capex"].sum()),
        "gap": m.MIPGap, "temps_s": m.Runtime,
        "entrepots": ent, "affectation": aff,
        "distance_moyenne_km": float((aff["distance_km"] * aff["demande_hebdo"]).sum() / aff["demande_hebdo"].sum()),
        "model_size": _size(m),
    }


def _size(m: gp.Model) -> dict:
    return {"variables": m.NumVars, "binaires": m.NumBinVars, "entieres": m.NumIntVars - m.NumBinVars,
            "contraintes": m.NumConstrs}
