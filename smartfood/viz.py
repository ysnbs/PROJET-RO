"""Visualisations interactives : Plotly (graphiques) et Folium (cartes)."""
from __future__ import annotations

import folium
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

# Palette catégorielle validée (ordre fixe, jamais recyclé) + encres neutres
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
PRODUCT_COLORS = dict(zip(["LAI", "LEG", "FRU", "CER", "HUI"], SERIES))


def _layout(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    fig.update_layout(title=dict(text=title, font=dict(size=15, color=INK)), height=height,
                      template="plotly_white", margin=dict(l=50, r=20, t=50 if title else 20, b=40),
                      font=dict(color=INK2, family="Inter, Segoe UI, sans-serif"),
                      legend=dict(orientation="h", y=-0.2), hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(gridcolor=GRID, linecolor="#c2c2c2")
    fig.update_yaxes(gridcolor=GRID, linecolor="#c2c2c2")
    return fig


def depot_colors(r: dict) -> dict:
    return {w: SERIES[i % len(SERIES)] for i, w in enumerate(r["m1"]["entrepots"]["entrepot"])}


# ------------------------------------------------------------------------ carte
def network_map(r: dict, show_flows=True, show_routes=True, show_assign=False) -> folium.Map:
    ds = r["dataset"]
    col = depot_colors(r)
    fmap = folium.Map(location=[35.6, 9.9], zoom_start=7, tiles="cartodbpositron")
    ent = r["m1"]["entrepots"].set_index("entrepot")
    sites = ds.sites_candidats.set_index("id")
    sm = ds.supermarches.set_index("id")
    fo = ds.fournisseurs.set_index("id")
    aff = r["m1"]["affectation"].set_index("supermarche")["entrepot"]

    g_sites = folium.FeatureGroup("Sites candidats non retenus")
    for w, s in sites.iterrows():
        if w not in ent.index:
            folium.CircleMarker([s.lat, s.lon], radius=6, color="#9c9c9c", fill=True, fill_opacity=0.4,
                                tooltip=f"{w} – {s['nom']} (non retenu{'' if s.disponible else ', indisponible'})"
                                ).add_to(g_sites)
    g_sites.add_to(fmap)

    if show_flows and "m2" in r:
        g_f = folium.FeatureGroup("Flux d'approvisionnement (M2)")
        fl = r["m2"]["flux"].groupby(["fournisseur", "entrepot"], as_index=False)["quantite"].sum()
        mx = fl["quantite"].max()
        for _, f in fl.iterrows():
            a, b = fo.loc[f.fournisseur], ent.loc[f.entrepot]
            folium.PolyLine([[a.lat, a.lon], [b.lat, b.lon]], weight=1 + 7 * f.quantite / mx, color="#008a17",
                            opacity=0.45, dash_array="6",
                            tooltip=f"{f.fournisseur} → {f.entrepot} : {f.quantite:.0f} palettes").add_to(g_f)
        g_f.add_to(fmap)

    if show_assign:
        g_a = folium.FeatureGroup("Affectations (M1)")
        for c, w in aff.items():
            folium.PolyLine([[sm.loc[c, "lat"], sm.loc[c, "lon"]], [ent.loc[w, "lat"], ent.loc[w, "lon"]]],
                            color=col[w], weight=1, opacity=0.6).add_to(g_a)
        g_a.add_to(fmap)

    if show_routes and "m4" in r:
        g_r = folium.FeatureGroup("Tournées (M4)")
        for d in r["m4"]["depots"]:
            if d["status"] == "infaisable":
                continue
            for rt in d["routes"]:
                seq = ["D"] + rt["arrets"] + ["D"]
                pts = [[d["coords"][i]["lat"], d["coords"][i]["lon"]] for i in seq]
                folium.PolyLine(pts, color=col[d["entrepot"]], weight=3, opacity=0.85,
                                tooltip=f"{d['entrepot']} – tournée {rt['tournee']} : {rt['sequence']} "
                                        f"({rt['charge_pal']} pal., {rt['distance_km']:.0f} km)").add_to(g_r)
        g_r.add_to(fmap)

    g_c = folium.FeatureGroup("Supermarchés")
    for c, s in sm.iterrows():
        w = aff.get(c)
        folium.CircleMarker([s.lat, s.lon], radius={"Hyper": 8, "Super": 6}.get(s["format"], 4),
                            color="white", weight=1.5, fill=True, fill_color=col.get(w, "#666"), fill_opacity=0.95,
                            tooltip=f"{c} – {s['nom']} ({s['format']}) → {w}").add_to(g_c)
    g_c.add_to(fmap)

    g_fo = folium.FeatureGroup("Fournisseurs")
    for f, s in fo.iterrows():
        folium.Marker([s.lat, s.lon], tooltip=f"{f} – {s['nom']}",
                      icon=folium.Icon(color="green", icon="leaf", prefix="fa")).add_to(g_fo)
    g_fo.add_to(fmap)

    g_e = folium.FeatureGroup("Entrepôts ouverts")
    for w, e in ent.iterrows():
        folium.Marker([e.lat, e.lon], tooltip=f"{w} – {e['nom']} (taille {e['taille']}, {e['nb_clients']} clients)",
                      icon=folium.Icon(color="red", icon="warehouse", prefix="fa")).add_to(g_e)
    g_e.add_to(fmap)
    folium.LayerControl(collapsed=False).add_to(fmap)
    return fmap


# ---------------------------------------------------------------------- M1
def fig_m1_utilisation(r: dict) -> go.Figure:
    e = r["m1"]["entrepots"]
    fig = go.Figure()
    fig.add_bar(x=e["entrepot"] + " (" + e["taille"] + ")", y=e["taux_util_froid"] * 100, name="Froid",
                marker_color=SERIES[0], hovertemplate="%{x}<br>Froid : %{y:.0f} %<extra></extra>")
    fig.add_bar(x=e["entrepot"] + " (" + e["taille"] + ")", y=e["taux_util_sec"] * 100, name="Sec",
                marker_color=SERIES[1], hovertemplate="%{x}<br>Sec : %{y:.0f} %<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.08, yaxis_title="Utilisation du débit (%)")
    fig.update_yaxes(range=[0, 110])
    return _layout(fig, "Taux d'utilisation des capacités hebdomadaires")


# ---------------------------------------------------------------------- M2
def fig_m2_sankey(r: dict) -> go.Figure:
    fl = r["m2"]["flux"].groupby(["fournisseur", "entrepot"], as_index=False)["quantite"].sum()
    labels = sorted(fl["fournisseur"].unique()) + sorted(fl["entrepot"].unique())
    ix = {l: i for i, l in enumerate(labels)}
    col = depot_colors(r)
    fig = go.Figure(go.Sankey(
        node=dict(label=labels, pad=14, thickness=16,
                  color=["#00b894" if l.startswith("F") else col.get(l, "#666") for l in labels]),
        link=dict(source=fl["fournisseur"].map(ix), target=fl["entrepot"].map(ix), value=fl["quantite"],
                  color="rgba(150,150,150,0.35)",
                  hovertemplate="%{source.label} → %{target.label} : %{value:.0f} palettes<extra></extra>")))
    return _layout(fig, "Flux fournisseurs → entrepôts (palettes sur l'horizon)", 420)


def fig_m2_duals(r: dict) -> go.Figure:
    d = r["m2"]["duals_capacite"].copy()
    d["offre"] = d["fournisseur"] + "·" + d["produit"]
    d = d.sort_values("prix_dual", ascending=True)
    fig = go.Figure(go.Bar(x=d["prix_dual"], y=d["offre"], orientation="h", marker_color=SERIES[0],
                           customdata=d["taux_util"] * 100,
                           hovertemplate="%{y}<br>Prix dual : %{x:.1f} TND/palette<br>Utilisation : "
                                         "%{customdata:.0f} %<extra></extra>"))
    fig.update_layout(xaxis_title="Gain marginal d'une palette de capacité (TND)")
    return _layout(fig, "Valeur marginale des capacités fournisseurs (prix duaux)", 480)


# ---------------------------------------------------------------------- M3
def fig_m3_stock(r: dict, depot: str) -> go.Figure:
    p = r["m3"]["plan"]
    p = p[p["entrepot"] == depot]
    fig = go.Figure()
    for pr, g in p.groupby("produit"):
        fig.add_scatter(x=g["semaine"], y=g["stock"], mode="lines+markers", name=pr,
                        line=dict(width=2, color=PRODUCT_COLORS.get(pr)), marker=dict(size=8),
                        hovertemplate=f"{pr} – S%{{x}}<br>Stock fin : %{{y:.1f}} pal.<extra></extra>")
    fig.update_layout(xaxis_title="Semaine", yaxis_title="Stock de fin de semaine (palettes)", hovermode="x unified")
    return _layout(fig, f"Évolution des stocks – {depot}")


def fig_m3_orders(r: dict, depot: str) -> go.Figure:
    p = r["m3"]["plan"]
    p = p[p["entrepot"] == depot]
    fig = go.Figure()
    for pr, g in p.groupby("produit"):
        fig.add_bar(x=g["semaine"], y=g["commande"], name=pr, marker_color=PRODUCT_COLORS.get(pr),
                    hovertemplate=f"{pr} – S%{{x}}<br>Commande : %{{y:.1f}} pal.<extra></extra>")
    tot = p.groupby("semaine")["demande"].sum()
    fig.add_scatter(x=tot.index, y=tot.values, name="Demande totale", mode="lines", line=dict(color=INK, width=2, dash="dot"))
    fig.update_layout(barmode="stack", bargap=0.25, xaxis_title="Semaine", yaxis_title="Palettes")
    return _layout(fig, f"Commandes passées vs demande – {depot}")


def fig_m3_heatmap(r: dict) -> go.Figure:
    p = r["m3"]["plan"].copy()
    p["ligne"] = p["entrepot"] + " · " + p["produit"]
    piv = p.pivot_table(index="ligne", columns="semaine", values="commande", aggfunc="sum")
    fig = px.imshow(piv, color_continuous_scale=["#ffffff", "#cce3fd", "#84b9f3", "#257de0", "#0e3d7e"],
                    aspect="auto", labels=dict(color="Palettes", x="Semaine", y=""))
    fig.update_traces(hovertemplate="%{y} – S%{x}<br>Commande : %{z:.1f} pal.<extra></extra>")
    return _layout(fig, "Calendrier des commandes (lancements)", 520)


# ---------------------------------------------------------------------- M4
def fig_m4_gantt(r: dict) -> go.Figure:
    rows = []
    for d in r["m4"]["depots"]:
        for rt in d.get("routes", []):
            rows.append(dict(tournee=f"{d['entrepot']}-T{rt['tournee']}", debut=rt["depart"] / 60,
                             duree=rt["duree_min"] / 60, entrepot=d["entrepot"], seq=rt["sequence"],
                             charge=rt["charge_pal"]))
    df = pd.DataFrame(rows)
    col = depot_colors(r)
    fig = go.Figure()
    for w, g in df.groupby("entrepot"):
        fig.add_bar(y=g["tournee"], x=g["duree"], base=g["debut"], orientation="h", name=w, marker_color=col[w],
                    customdata=g[["seq", "charge"]],
                    hovertemplate="%{y}<br>%{customdata[0]}<br>Charge : %{customdata[1]} pal.<br>"
                                  "%{base:.2f} h → %{x:.2f} h de tournée<extra></extra>")
    fig.update_layout(xaxis_title="Heure de la journée", bargap=0.3)
    fig.update_xaxes(range=[3.5, 15], dtick=1)
    return _layout(fig, "Planning des tournées (jour de pointe)", 420)


# ---------------------------------------------------------------- comparaison
def fig_compare(kpis: dict[str, dict], metric: str) -> go.Figure:
    names = list(kpis)
    vals = [kpis[n][metric] for n in names]
    fig = go.Figure(go.Bar(x=names, y=vals, marker_color=SERIES[0],
                           hovertemplate="%{x}<br>%{y:,.0f}<extra></extra>"))
    return _layout(fig, metric)


def fig_cost_breakdown(kpis: dict[str, dict], with_purchases: bool = False) -> go.Figure:
    parts = ["Coût fixe entrepôts / horizon", "Coût de commande", "Coût de stockage",
             "Coût ventes perdues", "Coût distribution / horizon"]
    if with_purchases:
        parts.insert(1, "Coût achats rendus (M3)")
    fig = go.Figure()
    for i, part in enumerate(parts):
        fig.add_bar(x=list(kpis), y=[k[part] / 1000 for k in kpis.values()], name=part.replace(" / horizon", ""),
                    marker_color=SERIES[i], hovertemplate="%{x}<br>" + part + " : %{y:,.1f} kTND<extra></extra>")
    fig.update_layout(barmode="stack", yaxis_title="kTND sur l'horizon", bargap=0.35)
    return _layout(fig, "Décomposition du coût " + ("total" if with_purchases else "logistique hors achats")
                   + " par scénario", 460)


def fig_network(r: dict) -> go.Figure:
    """Carte schématique hors-ligne (Plotly, sans fond de carte) : fonctionne sans Internet."""
    ds = r["dataset"]
    col = depot_colors(r)
    ent = r["m1"]["entrepots"].set_index("entrepot")
    sm = ds.supermarches.set_index("id")
    fo = ds.fournisseurs.set_index("id")
    sites = ds.sites_candidats.set_index("id")
    aff = r["m1"]["affectation"].set_index("supermarche")["entrepot"]
    fig = go.Figure()
    fl = r["m2"]["flux"].groupby(["fournisseur", "entrepot"], as_index=False)["quantite"].sum()
    for _, f in fl.iterrows():
        a, b = fo.loc[f.fournisseur], ent.loc[f.entrepot]
        fig.add_scatter(x=[a.lon, b.lon], y=[a.lat, b.lat], mode="lines", showlegend=False, hoverinfo="skip",
                        line=dict(color="rgba(0,138,23,0.35)", width=1 + 6 * f.quantite / fl.quantite.max(), dash="dot"))
    for d in r["m4"]["depots"]:
        for i, rt in enumerate(d.get("routes", [])):
            seq = ["D"] + rt["arrets"] + ["D"]
            fig.add_scatter(x=[d["coords"][s]["lon"] for s in seq], y=[d["coords"][s]["lat"] for s in seq],
                            mode="lines", line=dict(color=col[d["entrepot"]], width=2.5), name=f"Tournées {d['entrepot']}",
                            legendgroup=d["entrepot"], showlegend=i == 0,
                            hovertemplate=f"{rt['sequence']}<br>{rt['charge_pal']} pal. · {rt['distance_km']:.0f} km<extra></extra>")
    nr = sites[~sites.index.isin(ent.index)]
    fig.add_scatter(x=nr.lon, y=nr.lat, mode="markers", name="Sites non retenus", text=nr.index + " – " + nr["nom"],
                    marker=dict(size=11, color="#c2c2c2", symbol="square-open", line=dict(width=2)),
                    hovertemplate="%{text}<extra></extra>")
    fig.add_scatter(x=sm.lon, y=sm.lat, mode="markers", name="Supermarchés",
                    text=sm.index + " – " + sm["nom"] + " → " + sm.index.map(aff),
                    marker=dict(size=sm["format"].map({"Hyper": 13, "Super": 10}).fillna(7),
                                color=[col.get(aff.get(c), "#666") for c in sm.index], line=dict(color="white", width=1.5)),
                    hovertemplate="%{text}<extra></extra>")
    fig.add_scatter(x=fo.lon, y=fo.lat, mode="markers", name="Fournisseurs", text=fo.index + " – " + fo["nom"],
                    marker=dict(size=13, color="#008a17", symbol="diamond", line=dict(color="white", width=1.5)),
                    hovertemplate="%{text}<extra></extra>")
    fig.add_scatter(x=ent.lon, y=ent.lat, mode="markers+text", name="Entrepôts ouverts", text=ent.index,
                    textposition="top center", marker=dict(size=20, color=[col[w] for w in ent.index], symbol="star",
                                                           line=dict(color=INK, width=1.5)),
                    customdata=ent[["nom", "taille"]], hovertemplate="%{text} – %{customdata[0]} (%{customdata[1]})<extra></extra>")
    fig.update_yaxes(scaleanchor="x", scaleratio=1.2, title="Latitude")
    fig.update_xaxes(title="Longitude", range=[8.3, 11.5])
    return _layout(fig, "Réseau optimisé : approvisionnement (pointillés) et tournées (traits pleins)", 640)
