"""Module 4 — Tournées de livraison avec fenêtres de temps (PLNE).

Pour chaque entrepôt ouvert (module 1) et les supermarchés qui lui sont
affectés, on résout un VRP capacitaire à fenêtres de temps souples
(formulation à deux indices, élimination des sous-tours de Miller-Tucker-Zemlin
sur les charges). Les quantités à livrer proviennent du plan de demande de la
semaine choisie (module 3). Flotte propre bornée (taille de l'entrepôt) et
location possible de camions supplémentaires. Temps, charges, retards et
nombre de camions loués sont des variables entières : modèle PLNE pur.
"""
from __future__ import annotations

import math

import gurobipy as gp
from gurobipy import GRB
import pandas as pd

from .data import Dataset, distance_matrix


def delivery_quantities(ds: Dataset, m1: dict, m3: dict, week: int) -> pd.DataFrame:
    freq = ds.params["m4"]["livraisons_par_semaine"]
    wd = ds.weekly_demand()
    wd = wd[wd["semaine"] == week].groupby("supermarche", as_index=False)["demande"].sum()
    wd = wd.merge(m1["affectation"][["supermarche", "entrepot"]], on="supermarche")
    wd["palettes"] = (wd["demande"] / freq).apply(math.ceil)
    return wd


def solve_depot(ds: Dataset, depot: pd.Series, clients: pd.DataFrame, verbose=False) -> dict:
    p, sc = ds.params["m4"], ds.params["scenario"]
    sm = ds.supermarches.set_index("id").loc[clients["supermarche"]]
    nodes = pd.concat([pd.DataFrame({"id": ["D"], "lat": [depot["lat"]], "lon": [depot["lon"]]}),
                       sm.reset_index()[["id", "lat", "lon"]]], ignore_index=True)
    V = list(nodes["id"])
    N = V[1:]
    dist = distance_matrix(nodes, nodes, ds.params["facteur_sinuosite"])
    tt = {(i, j): math.ceil(dist.loc[i, j] / p["vitesse_kmh"] * 60) for i in V for j in V if i != j}
    dem = dict(zip(clients["supermarche"], clients["palettes"]))
    Q = p["capacite_camion_pal"]
    serv = {i: p["service_fixe_min"] + p["service_par_pal_min"] * dem[i] for i in N}
    serv["D"] = 0
    a = sm["tw_debut"].to_dict()
    b = sm["tw_fin"].to_dict()
    t0, H = p["depart_min"], p["duree_max_tournee_min"]
    BIG = 24 * 60
    ckm = p["cout_km"] * sc.get("mult_transport", 1.0)
    K = int(depot["flotte"])

    m = gp.Model(f"M4_vrptw_{depot['entrepot']}")
    m.Params.OutputFlag = int(verbose)
    m.Params.TimeLimit = p["temps_limite_s"]
    m.Params.MIPGap = 0.01
    A = [(i, j) for i in V for j in V if i != j]
    x = m.addVars(A, vtype=GRB.BINARY, name="x")
    u = m.addVars(N, vtype=GRB.INTEGER, lb={i: dem[i] for i in N}, ub=Q, name="u")
    t = m.addVars(N, vtype=GRB.INTEGER, lb={i: a[i] for i in N}, ub=BIG, name="t")
    late = m.addVars(N, vtype=GRB.INTEGER, lb=0, name="retard")
    rent = m.addVar(vtype=GRB.INTEGER, lb=0, ub=p["max_location"], name="location")

    km = gp.quicksum(dist.loc[i, j] * x[i, j] for (i, j) in A)
    n_routes = gp.quicksum(x["D", j] for j in N)
    m.setObjective(ckm * km + p["cout_fixe_camion"] * n_routes
                   + (p["cout_location_camion"] - p["cout_fixe_camion"]) * rent
                   + p["penalite_retard_min"] * late.sum(), GRB.MINIMIZE)

    m.addConstrs((gp.quicksum(x[i, j] for i in V if i != j) == 1 for j in N), "entree")
    m.addConstrs((gp.quicksum(x[i, j] for j in V if j != i) == 1 for i in N), "sortie")
    m.addConstr(n_routes == gp.quicksum(x[i, "D"] for i in N), "depot")
    m.addConstr(n_routes <= K + rent, "flotte")
    m.addConstr(n_routes >= math.ceil(sum(dem.values()) / Q), "nb_min_camions")
    m.addConstrs((u[j] >= u[i] + dem[j] - Q * (1 - x[i, j]) for i in N for j in N if i != j), "mtz_charge")
    m.addConstrs((t[j] >= t0 + tt["D", j] - BIG * (1 - x["D", j]) for j in N), "temps_depot")
    m.addConstrs((t[j] >= t[i] + serv[i] + tt[i, j] - BIG * (1 - x[i, j]) for i in N for j in N if i != j), "temps")
    m.addConstrs((t[i] <= b[i] + late[i] for i in N), "fenetre")
    m.addConstrs((t[i] + serv[i] + tt[i, "D"] <= t0 + H + BIG * (1 - x[i, "D"]) for i in N), "duree_max")
    m.optimize()
    if m.SolCount == 0:
        return {"status": "infaisable", "entrepot": depot["entrepot"], "model_size": _size(m)}

    succ = {i: j for (i, j) in A if x[i, j].X > 0.5}
    routes = []
    starts = [j for j in N if x["D", j].X > 0.5]
    for k, s in enumerate(starts, 1):
        seq, cur = ["D", s], s
        while cur != "D":
            cur = succ[cur]
            seq.append(cur)
        stops = seq[1:-1]
        length = sum(dist.loc[seq[i], seq[i + 1]] for i in range(len(seq) - 1))
        last = stops[-1]
        retour = t[last].X + serv[last] + tt[last, "D"]
        routes.append({
            "entrepot": depot["entrepot"], "tournee": k, "sequence": " → ".join(seq),
            "arrets": stops, "nb_arrets": len(stops), "charge_pal": sum(dem[i] for i in stops),
            "taux_remplissage": sum(dem[i] for i in stops) / Q, "distance_km": length,
            "depart": t0, "retour": retour, "duree_min": retour - t0,
            "retard_min": sum(late[i].X for i in stops),
            "horaires": {i: int(round(t[i].X)) for i in stops},
        })
    coords = nodes.set_index("id")[["lat", "lon"]].to_dict("index")
    return {
        "status": "optimal" if m.Status == GRB.OPTIMAL else "réalisable", "entrepot": depot["entrepot"],
        "cout": m.ObjVal, "km": km.getValue(), "nb_tournees": len(routes), "location": int(round(rent.X)),
        "retard_total": float(sum(v.X for v in late.values())), "routes": routes, "coords": coords,
        "termes": {"km": ckm * km.getValue(), "camions": p["cout_fixe_camion"] * n_routes.getValue(),
                   "location": (p["cout_location_camion"] - p["cout_fixe_camion"]) * rent.X,
                   "retard": p["penalite_retard_min"] * sum(v.X for v in late.values())},
        "gap": m.MIPGap, "temps_s": m.Runtime, "model_size": _size(m),
    }


def solve(ds: Dataset, m1: dict, m3: dict, week: int | None = None, verbose=False) -> dict:
    if week is None:  # semaine de pointe
        week = int(m3["plan"].groupby("semaine")["demande"].sum().idxmax())
    q = delivery_quantities(ds, m1, m3, week)
    res = []
    for _, dep in m1["entrepots"].iterrows():
        cl = q[q["entrepot"] == dep["entrepot"]]
        if len(cl):
            res.append(solve_depot(ds, dep, cl, verbose))
    ok = [r for r in res if r["status"] != "infaisable"]
    routes = pd.DataFrame([{k: v for k, v in rt.items() if k not in ("arrets", "horaires")}
                           for r in ok for rt in r["routes"]])
    freq = ds.params["m4"]["livraisons_par_semaine"]
    return {
        "status": "optimal" if all(r["status"] == "optimal" for r in res) else
                  ("réalisable" if ok else "infaisable"),
        "semaine": week, "quantites": q, "depots": res, "routes": routes,
        "cout_jour": sum(r["cout"] for r in ok), "km_jour": sum(r["km"] for r in ok),
        "cout_horizon": sum(r["cout"] for r in ok) * freq * len(ds.T),
        "nb_camions": sum(r["nb_tournees"] for r in ok), "nb_location": sum(r["location"] for r in ok),
        "retard_total": sum(r["retard_total"] for r in ok),
        "termes": {t: sum(r["termes"][t] for r in ok) for t in ("km", "camions", "location", "retard")},
        "taux_remplissage": float(routes["taux_remplissage"].mean()) if len(routes) else 0.0,
    }


def _size(m: gp.Model) -> dict:
    return {"variables": m.NumVars, "binaires": m.NumBinVars, "entieres": m.NumIntVars - m.NumBinVars,
            "contraintes": m.NumConstrs}
