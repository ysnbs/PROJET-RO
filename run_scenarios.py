"""Exécution en ligne de commande : scénarios, analyses de sensibilité, figures et tables du rapport.

Usage : python run_scenarios.py            (résultats dans results/, figures/tables dans rapport/)
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from smartfood import export, pipeline
from smartfood.data import load_folder
from smartfood.viz import SERIES, PRODUCT_COLORS, depot_colors

ROOT = Path(__file__).resolve().parent
RES, FIG, TAB = ROOT / "results", ROOT / "rapport" / "figures", ROOT / "rapport" / "tables"
for d in (RES, FIG, TAB):
    d.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#c2c2c2", "axes.labelcolor": "#444", "xtick.color": "#555",
                     "ytick.color": "#555", "axes.grid": True, "grid.color": "#e7e7e7", "grid.linewidth": 0.6,
                     "axes.axisbelow": True, "figure.dpi": 150, "savefig.bbox": "tight"})


def tex(s) -> str:
    return str(s).replace("%", r"\%").replace("&", r"\&").replace("_", r"\_").replace("#", r"\#")


def num(v, d=0):
    return f"{v:,.{d}f}".replace(",", r"\,")


# ------------------------------------------------------------------- figures
def plot_network(r, path, title):
    ds = r["dataset"]
    col = depot_colors(r)
    ent = r["m1"]["entrepots"].set_index("entrepot")
    sm, fo, sites = ds.supermarches.set_index("id"), ds.fournisseurs.set_index("id"), ds.sites_candidats.set_index("id")
    aff = r["m1"]["affectation"].set_index("supermarche")["entrepot"]
    fig, ax = plt.subplots(figsize=(6.2, 8))
    fl = r["m2"]["flux"].groupby(["fournisseur", "entrepot"], as_index=False)["quantite"].sum()
    for _, f in fl.iterrows():
        a, b = fo.loc[f.fournisseur], ent.loc[f.entrepot]
        ax.plot([a.lon, b.lon], [a.lat, b.lat], ls=":", color="#008a17", alpha=0.45, lw=0.6 + 4 * f.quantite / fl.quantite.max())
    for d in r["m4"]["depots"]:
        for rt in d.get("routes", []):
            seq = ["D"] + rt["arrets"] + ["D"]
            ax.plot([d["coords"][s]["lon"] for s in seq], [d["coords"][s]["lat"] for s in seq], color=col[d["entrepot"]], lw=1.8)
    nr = sites[~sites.index.isin(ent.index)]
    ax.scatter(nr.lon, nr.lat, marker="s", s=60, facecolor="none",
               edgecolor=np.where(nr.disponible == 0, "#ec4647", "#9c9c9c"), lw=1.5, label="Site candidat non retenu", zorder=3)
    for w, s in nr.iterrows():
        ax.annotate(w + (" (panne)" if s.disponible == 0 else ""), (s.lon, s.lat), xytext=(5, -9),
                    textcoords="offset points", fontsize=7, color="#9c9c9c")
    ax.scatter(sm.lon, sm.lat, s=sm["format"].map({"Hyper": 70, "Super": 42}).fillna(22),
               c=[col.get(aff.get(c), "#666") for c in sm.index], edgecolor="white", lw=0.8, zorder=4, label="Supermarché")
    ax.scatter(fo.lon, fo.lat, marker="D", s=55, color="#008a17", edgecolor="white", zorder=5, label="Fournisseur")
    for f, s in fo.iterrows():
        ax.annotate(f, (s.lon, s.lat), xytext=(5, 3), textcoords="offset points", fontsize=7, color="#006c10")
    ax.scatter(ent.lon, ent.lat, marker="*", s=380, c=[col[w] for w in ent.index], edgecolor="#191919", lw=1, zorder=6,
               label="Entrepôt ouvert")
    for w, e in ent.iterrows():
        ax.annotate(f"{w} ({e.taille})", (e.lon, e.lat), xytext=(8, 6), textcoords="offset points", fontsize=8.5,
                    weight="bold", color="#191919")
    ax.set_xlim(8.4, 11.4)
    ax.set_aspect(1.2)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(title, fontsize=11, loc="left")
    ax.legend(loc="lower left", fontsize=7.5, frameon=False)
    fig.savefig(path)
    plt.close(fig)


def plot_costs(res, path):
    parts = [("Coût fixe entrepôts / horizon", "Coût fixe entrepôts"), ("Coût de commande", "Commandes"),
             ("Coût de stockage", "Stockage"), ("Coût ventes perdues", "Ventes perdues"),
             ("Coût distribution / horizon", "Distribution (tournées)")]
    names = list(res)
    short = [n.split(" - ")[0] for n in names]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    bottom = np.zeros(len(names))
    for i, (k, lab) in enumerate(parts):
        v = np.array([res[n]["kpi"][k] / 1000 for n in names])
        ax.bar(short, v, bottom=bottom, color=SERIES[i], label=lab, width=0.6, edgecolor="white", lw=1)
        bottom += v
    for x, b in zip(short, bottom):
        ax.text(x, b + 8, f"{b:.0f}", ha="center", fontsize=8, color="#444")
    ax.set_ylabel("kTND sur l'horizon (hors achats)")
    ax.legend(fontsize=7.5, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.savefig(path)
    plt.close(fig)


def plot_m1(r, path):
    e = r["m1"]["entrepots"]
    x = np.arange(len(e))
    fig, ax = plt.subplots(figsize=(5.5, 2.8))
    ax.bar(x - 0.18, e.taux_util_froid * 100, 0.34, color=SERIES[0], label="Froid")
    ax.bar(x + 0.18, e.taux_util_sec * 100, 0.34, color=SERIES[1], label="Sec")
    ax.set_xticks(x, e.entrepot + " (" + e.taille + ")")
    ax.axhline(100, color="#c2c2c2", lw=1)
    ax.set_ylabel("Utilisation du débit (%)")
    ax.legend(frameon=False, fontsize=8)
    fig.savefig(path)
    plt.close(fig)


def plot_m2(r, path):
    fl = r["m2"]["flux"]
    piv = fl.pivot_table(index="fournisseur", columns="entrepot", values="quantite", aggfunc="sum", fill_value=0)
    d = r["m2"]["duals_capacite"]
    d = d[d.prix_dual > 1e-6].sort_values("prix_dual")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.5, 3.3), gridspec_kw={"width_ratios": [1.1, 1]})
    im = a1.imshow(piv.values, cmap=matplotlib.colors.LinearSegmentedColormap.from_list(
        "b", ["#ffffff", "#cce3fd", "#84b9f3", "#257de0", "#0e3d7e"]), aspect="auto")
    a1.set_xticks(range(len(piv.columns)), piv.columns)
    a1.set_yticks(range(len(piv.index)), piv.index)
    a1.grid(False)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            v = piv.values[i, j]
            if v > 0.5:
                a1.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7, color="white" if v > piv.values.max() * 0.55 else "#191919")
    a1.set_title("Palettes livrées (horizon)", fontsize=10, loc="left")
    a2.barh(d.fournisseur + "·" + d.produit, d.prix_dual, color=SERIES[0], height=0.6)
    a2.set_xlabel("TND / palette de capacité")
    a2.set_title("Prix duaux des capacités saturées", fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_m3(r, depot, path):
    p = r["m3"]["plan"]
    p = p[p.entrepot == depot]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.2))
    bottom = np.zeros(12)
    for pr, g in p.groupby("produit", sort=False):
        a1.bar(g.semaine, g.commande, bottom=bottom, color=PRODUCT_COLORS[pr], label=pr, width=0.7, edgecolor="white", lw=0.6)
        bottom += g.commande.values
        a2.plot(g.semaine, g.stock, marker="o", ms=4, lw=1.8, color=PRODUCT_COLORS[pr], label=pr)
    tot = p.groupby("semaine").demande.sum()
    a1.plot(tot.index, tot.values, ls="--", color="#191919", lw=1.4, label="Demande")
    a1.set_title(f"Commandes vs demande – {depot}", fontsize=10, loc="left")
    a1.set_xlabel("Semaine"); a1.set_ylabel("Palettes")
    a2.set_title(f"Stock de fin de semaine – {depot}", fontsize=10, loc="left")
    a2.set_xlabel("Semaine")
    a1.legend(fontsize=7, frameon=False, ncol=3)
    a2.legend(fontsize=7, frameon=False, ncol=5, loc="upper left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_m4(r, path):
    col = depot_colors(r)
    rows = [(d["entrepot"], rt) for d in r["m4"]["depots"] for rt in d.get("routes", [])]
    fig, ax = plt.subplots(figsize=(8, 0.32 * len(rows) + 1))
    for i, (w, rt) in enumerate(rows):
        ax.barh(i, rt["duree_min"] / 60, left=rt["depart"] / 60, color=col[w], height=0.6)
        ax.text(rt["depart"] / 60 + rt["duree_min"] / 60 + 0.1, i, rt["sequence"].replace("D → ", "").replace(" → D", "")
                + f"  ({rt['charge_pal']} pal.)", va="center", fontsize=7, color="#444")
    ax.set_yticks(range(len(rows)), [f"{w}-T{rt['tournee']}" for w, rt in rows], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlim(4, 19)
    ax.set_xlabel("Heure")
    ax.axvline(14, color="#ec4647", lw=1, ls=":")
    ax.text(14.1, -0.75, "fin de service max.", color="#ec4647", fontsize=7)
    fig.savefig(path)
    plt.close(fig)


def plot_sensitivity(df, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.5, 3))
    a1.plot(df.mult, df.cout / 1e6, marker="o", color=SERIES[0], lw=2)
    a1.set_xlabel("Multiplicateur des coûts de transport"); a1.set_ylabel("Coût total (M TND)")
    a2.step(df.mult, df.nb, where="mid", color=SERIES[1], lw=2)
    a2.scatter(df.mult, df.nb, color=SERIES[1], s=20, zorder=3)
    for _, r in df.iterrows():
        pass
    a2.set_xlabel("Multiplicateur des coûts de transport"); a2.set_ylabel("Entrepôts ouverts")
    a2.set_yticks(range(int(df.nb.min()), int(df.nb.max()) + 1))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# -------------------------------------------------------------------- tables
def write_tables(res):
    ref = "S0 - Référence"
    names = list(res)
    rows = [("Configuration", lambda k: tex(k["Configuration"]).replace(", ", r"\newline ")),
            ("Coût fixe (kTND)", lambda k: num(k["Coût fixe entrepôts / horizon"] / 1e3, 1)),
            ("Achats rendus (kTND)", lambda k: num(k["Coût achats rendus (M3)"] / 1e3, 1)),
            ("Commandes + stock (kTND)", lambda k: num((k["Coût de commande"] + k["Coût de stockage"]) / 1e3, 1)),
            ("Ventes perdues (kTND)", lambda k: num(k["Coût ventes perdues"] / 1e3, 1)),
            ("Distribution (kTND)", lambda k: num(k["Coût distribution / horizon"] / 1e3, 1)),
            (r"\textbf{Coût total (kTND)}", lambda k: r"\textbf{" + num(k["Coût logistique total"] / 1e3, 1) + "}"),
            (r"$\Delta$ vs S0", lambda k: f"{(k['Coût logistique total'] / res[ref]['kpi']['Coût logistique total'] - 1) * 100:+.2f}\\,\\%"),
            ("Coût / palette (TND)", lambda k: num(k["Coût par palette"], 0)),
            ("Taux de service", lambda k: f"{k['Taux de service'] * 100:.2f}\\,\\%"),
            ("Qualité moyenne", lambda k: f"{k['Qualité moyenne pondérée']:.2f}"),
            ("Dist. moy. service (km)", lambda k: f"{k['Distance moyenne de service (km)']:.1f}"),
            ("Camions/jour (loués)", lambda k: f"{k['Camions / jour (pointe)']} ({k['Camions loués']})"),
            ("Nb lancements", lambda k: str(k["Nb commandes"]))]
    head = " & ".join(n.split(" - ")[0] for n in names)
    lines = [r"\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}p{3.6cm}" + "C" * len(names) + "}", r"\toprule", f"Indicateur & {head} \\\\", r"\midrule"]
    for lab, fn in rows:
        lines.append(lab + " & " + " & ".join(fn(res[n]["kpi"]) for n in names) + r" \\")
    lines += [r"\bottomrule", r"\end{tabularx}"]
    (TAB / "kpi_scenarios.tex").write_text("\n".join(lines), encoding="utf-8")

    r = res[ref]
    e = r["m1"]["entrepots"]
    L = [r"\begin{tabular}{llcccccc}", r"\toprule",
         r"Entrepôt & Site & Taille & Clients & Froid (pal/sem) & Sec (pal/sem) & Coût fixe/an & CAPEX \\", r"\midrule"]
    for _, x in e.iterrows():
        L.append(f"{x.entrepot} & {tex(x.nom)} & {x.taille} & {x.nb_clients} & {x.charge_froid:.1f}/{x.cap_froid:.0f} & "
                 f"{x.charge_sec:.1f}/{x.cap_sec:.0f} & {num(x.cout_fixe_an)} & {num(x.capex)} \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "m1_entrepots.tex").write_text("\n".join(L), encoding="utf-8")

    cr = r["m2"]["cout_rendu"].pivot(index="entrepot", columns="produit", values="cout_rendu")
    L = [r"\begin{tabular}{l" + "c" * len(cr.columns) + "}", r"\toprule", "Entrepôt & " + " & ".join(cr.columns) + r" \\", r"\midrule"]
    for w, x in cr.iterrows():
        L.append(w + " & " + " & ".join(num(v, 0) for v in x) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "m2_cout_rendu.tex").write_text("\n".join(L), encoding="utf-8")

    rt = r["m4"]["routes"]
    L = [r"\begin{tabular}{llcccc}", r"\toprule", r"Dépôt & Séquence & Charge (pal.) & Remplissage & Distance (km) & Durée (h) \\", r"\midrule"]
    for _, x in rt.iterrows():
        L.append(f"{x.entrepot} & {x.sequence.replace('→', '$\\to$')} & {x.charge_pal} & {x.taux_remplissage * 100:.0f}\\,\\% & "
                 f"{x.distance_km:.0f} & {x.duree_min / 60:.1f} \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "m4_tournees.tex").write_text("\n".join(L), encoding="utf-8")

    sizes = [("M1 Localisation", "PLNE", r["m1"]["model_size"], r["m1"]["temps_s"]),
             ("M2 Approvisionnement", "PL", r["m2"]["model_size"], r["m2"]["temps_s"]),
             ("M3 Stocks", "PLM", r["m3"]["model_size"], r["m3"]["temps_s"])]
    m4s = [d["model_size"] for d in r["m4"]["depots"]]
    agg = {k: sum(s[k] for s in m4s) for k in m4s[0]}
    sizes.append((f"M4 Tournées ({len(m4s)} dépôts)", "PLNE", agg, sum(d["temps_s"] for d in r["m4"]["depots"])))
    L = [r"\begin{tabular}{llccccc}", r"\toprule", r"Module & Classe & Variables & Binaires & Entières & Contraintes & Temps (s) \\", r"\midrule"]
    for n, c, s, t in sizes:
        L.append(f"{n} & {c} & {s['variables']} & {s['binaires']} & {s['entieres']} & {s['contraintes']} & {t:.2f} \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "tailles_modeles.tex").write_text("\n".join(L), encoding="utf-8")


def main():
    ds = load_folder()
    res = {}
    for n, sc in pipeline.SCENARIOS.items():
        print("→", n)
        r = pipeline.run(ds, sc)
        assert r["status"] == "ok", (n, r["status"])
        res[n] = r
        export.save_sqlite(r, n)
    kp = pd.DataFrame({n: r["kpi"] for n, r in res.items()})
    kp.to_csv(RES / "kpi_scenarios.csv")
    for n, r in res.items():
        (RES / f"resultats_{n.split(' - ')[0]}.xlsx").write_bytes(export.to_excel(r))
    print(kp.to_string())

    ref = res["S0 - Référence"]
    plot_network(ref, FIG / "carte_S0.png", "S0 – Référence")
    plot_network(res["S2 - Panne entrepôt La Manouba"], FIG / "carte_S2.png", "S2 – Panne de l'entrepôt W2")
    plot_costs(res, FIG / "couts_scenarios.png")
    plot_m1(ref, FIG / "m1_utilisation.png")
    plot_m2(ref, FIG / "m2_flux_duals.png")
    plot_m3(ref, "W2", FIG / "m3_W2.png")
    plot_m3(res["S5 - Budget achats -25 %"], "W2", FIG / "m3_W2_S5.png")
    plot_m4(ref, FIG / "m4_gantt.png")
    write_tables(res)

    # sensibilité au coût de transport (M1 → M4 complet)
    sens = []
    for m in [0.6, 0.8, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0]:
        r = pipeline.run(ds, {"mult_transport": m})
        sens.append({"mult": m, "cout": r["kpi"]["Coût logistique total"], "nb": r["kpi"]["Entrepôts ouverts"],
                     "config": r["kpi"]["Configuration"]})
    sens = pd.DataFrame(sens)
    sens.to_csv(RES / "sensibilite_transport.csv", index=False)
    print(sens)
    plot_sensitivity(sens, FIG / "sensibilite_transport.png")
    L = [r"\begin{tabular}{ccc}", r"\toprule", r"Multiplicateur & Configuration M1 & Coût total (kTND) \\", r"\midrule"]
    for _, x in sens.iterrows():
        L.append(f"{x.mult:.1f} & {x.config} & {num(x.cout / 1e3, 1)} \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (TAB / "sensibilite.tex").write_text("\n".join(L), encoding="utf-8")
    print("Terminé.")


if __name__ == "__main__":
    main()
