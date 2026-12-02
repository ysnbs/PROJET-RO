"""Module 3 — Planification multi-période des commandes et des stocks (PLM).

Dimensionnement de lots multi-produits, multi-entrepôts, multi-périodes avec
coûts fixes de commande (variables binaires de lancement), quantités minimales
de commande, stocks de sécurité, péremption (durée de vie), capacités de
stockage froid/sec et de réception issues du module 1, coûts rendus issus du
module 2 et budget d'achat hebdomadaire.
"""
from __future__ import annotations

import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .data import Dataset


def solve(ds: Dataset, m1: dict, m2: dict, verbose: bool = False) -> dict:
    p, sc = ds.params["m3"], ds.params["scenario"]
    ent = m1["entrepots"].set_index("entrepot")
    W, P, T = list(ent.index), ds.products, ds.T
    prod = ds.produits.set_index("code")
    froid = [pr for pr in P if prod.loc[pr, "type"] == "froid"]
    sec = [pr for pr in P if prod.loc[pr, "type"] == "sec"]
    cost = m2["cout_rendu"].set_index(["entrepot", "produit"])["cout_rendu"]

    wd = ds.weekly_demand().merge(m1["affectation"][["supermarche", "entrepot"]], on="supermarche")
    D = wd.groupby(["entrepot", "produit", "semaine"])["demande"].sum()
    D = {k: float(v) for k, v in D.items()}
    d = lambda w, pr, t: D.get((w, pr, min(t, T[-1])), 0.0)  # au-delà de l'horizon : dernière semaine
    avg = {(w, pr): sum(d(w, pr, t) for t in T) / len(T) for w in W for pr in P}
    ss = {(w, pr): prod.loc[pr, "ratio_stock_securite"] * avg[w, pr] for w in W for pr in P}
    budget = p["budget_achat_hebdo"] * sc.get("mult_budget_achat", 1.0)
    fr = p["facteur_reception"]

    m = gp.Model("M3_stocks")
    m.Params.OutputFlag = int(verbose)
    m.Params.TimeLimit = 60
    m.Params.MIPGap = 1e-4
    idx = [(w, pr, t) for w in W for pr in P for t in T]
    q = m.addVars(idx, lb=0, name="q")
    z = m.addVars(idx, vtype=GRB.BINARY, name="z")
    I = m.addVars(idx, name="I")
    l = m.addVars(idx, lb=0, name="perdu")
    ub = {}
    for (w, pr, t) in idx:
        L = int(prod.loc[pr, "duree_vie_sem"])
        shelf = sum(d(w, pr, k) for k in range(t + 1, t + L + 1))  # stock écoulable avant péremption
        I[w, pr, t].LB = ss[w, pr]
        ub[w, pr, t] = max(shelf, ss[w, pr])
        I[w, pr, t].UB = ub[w, pr, t]
        l[w, pr, t].UB = d(w, pr, t)

    pen = {(w, pr): cost[w, pr] + p["penalite_vente_perdue"] for w in W for pr in P}
    c_achat = gp.quicksum(cost[w, pr] * q[w, pr, t] for (w, pr, t) in idx)
    c_cmd = gp.quicksum(prod.loc[pr, "cout_commande"] * z[w, pr, t] for (w, pr, t) in idx)
    c_stock = gp.quicksum(prod.loc[pr, "cout_stockage"] * I[w, pr, t] for (w, pr, t) in idx)
    c_perdu = gp.quicksum(pen[w, pr] * l[w, pr, t] for (w, pr, t) in idx)
    m.setObjective(c_achat + c_cmd + c_stock + c_perdu, GRB.MINIMIZE)

    for (w, pr, t) in idx:
        prev = ss[w, pr] if t == T[0] else I[w, pr, t - 1]
        m.addConstr(I[w, pr, t] == prev + q[w, pr, t] - d(w, pr, t) + l[w, pr, t], f"bilan[{w},{pr},{t}]")
        big_m = sum(d(w, pr, k) for k in T if k >= t) + ub[w, pr, t]
        m.addConstr(q[w, pr, t] <= big_m * z[w, pr, t], f"lancement[{w},{pr},{t}]")
        m.addConstr(q[w, pr, t] >= prod.loc[pr, "moq"] * z[w, pr, t], f"moq[{w},{pr},{t}]")
    for w in W:
        for t in T:
            m.addConstr(gp.quicksum(I[w, pr, t] for pr in froid) <= ent.loc[w, "stock_froid"], f"stock_froid[{w},{t}]")
            m.addConstr(gp.quicksum(I[w, pr, t] for pr in sec) <= ent.loc[w, "stock_sec"], f"stock_sec[{w},{t}]")
            m.addConstr(gp.quicksum(q[w, pr, t] for pr in froid) <= fr * ent.loc[w, "cap_froid"], f"recep_froid[{w},{t}]")
            m.addConstr(gp.quicksum(q[w, pr, t] for pr in sec) <= fr * ent.loc[w, "cap_sec"], f"recep_sec[{w},{t}]")
    for t in T:
        m.addConstr(gp.quicksum(cost[w, pr] * q[w, pr, t] for w in W for pr in P) <= budget, f"budget[{t}]")
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable", "message": "Plan de stocks infaisable.", "model_size": _size(m)}

    plan = pd.DataFrame([{"entrepot": w, "produit": pr, "semaine": t, "demande": d(w, pr, t),
                          "commande": q[w, pr, t].X, "lancement": int(round(z[w, pr, t].X)),
                          "stock": I[w, pr, t].X, "vente_perdue": l[w, pr, t].X,
                          "stock_securite": ss[w, pr]} for (w, pr, t) in idx])
    plan["type"] = plan["produit"].map(prod["type"])
    occ = plan.groupby(["entrepot", "semaine", "type"])["stock"].sum().unstack(fill_value=0).reset_index()
    occ = occ.merge(ent[["stock_froid", "stock_sec"]], left_on="entrepot", right_index=True)
    occ["occ_froid"] = occ.get("froid", 0) / occ["stock_froid"]
    occ["occ_sec"] = occ.get("sec", 0) / occ["stock_sec"]
    tot_d = plan["demande"].sum()
    return {
        "status": "optimal" if m.Status == GRB.OPTIMAL else "réalisable",
        "objectif": m.ObjVal, "cout_achat": c_achat.getValue(), "cout_commande": c_cmd.getValue(),
        "cout_stockage": c_stock.getValue(), "cout_ventes_perdues": c_perdu.getValue(),
        "nb_commandes": int(plan["lancement"].sum()),
        "ventes_perdues": float(plan["vente_perdue"].sum()),
        "taux_service": 1 - float(plan["vente_perdue"].sum()) / tot_d if tot_d else 1.0,
        "plan": plan, "occupation": occ, "gap": m.MIPGap, "temps_s": m.Runtime, "model_size": _size(m),
    }


def _size(m: gp.Model) -> dict:
    return {"variables": m.NumVars, "binaires": m.NumBinVars, "entieres": m.NumIntVars - m.NumBinVars,
            "contraintes": m.NumConstrs}
