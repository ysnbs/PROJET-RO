"""SmartFood — suite d'aide à la décision pour la chaîne logistique alimentaire.

Lancement :  streamlit run app.py
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from smartfood import export, formulations, pipeline, viz
from smartfood.data import TABLES, load_excel, load_folder, load_uploaded, validate

st.set_page_config(page_title="SmartFood – Aide à la décision", page_icon="🥕", layout="wide")

st.markdown("""
<style>
:root { --sf-green:#008a17; --sf-ink:#191919; --sf-ink2:#666; }
.block-container { padding-top: 1.6rem; }
.sf-hero { background: linear-gradient(120deg,#0b3d1a 0%,#14632b 55%,#1f8a3c 100%); color:#fff;
           padding:18px 24px; border-radius:14px; margin-bottom:14px; }
.sf-hero h1 { color:#fff; font-size:1.7rem; margin:0; }
.sf-hero p { color:#d9f2df; margin:4px 0 0 0; }
.sf-kpi { background:#fff; border:1px solid #e7e7e7; border-radius:12px; padding:12px 14px; }
.sf-kpi .l { color:#666; font-size:.8rem; } .sf-kpi .v { color:#191919; font-size:1.45rem; font-weight:650; }
.sf-kpi .s { color:#666; font-size:.75rem; }
.sf-badge { display:inline-block; padding:2px 10px; border-radius:20px; font-size:.75rem; font-weight:600;
            margin-right:6px; background:#e8f5ea; color:#006c10; }
div[data-testid="stSidebar"] { background:#f6f8f6; }
</style>""", unsafe_allow_html=True)

ss = st.session_state
if "ds" not in ss:
    ss.ds = load_folder()
    ss.source = "Jeu de données de référence (dossier data/)"
if "results" not in ss:
    ss.results = {}


def kpi(col, label, value, sub=""):
    col.markdown(f'<div class="sf-kpi"><div class="l">{label}</div><div class="v">{value}</div>'
                 f'<div class="s">{sub}</div></div>', unsafe_allow_html=True)


def fmt_tnd(v):
    return f"{v/1e6:,.3f} M TND" if abs(v) >= 1e6 else f"{v/1e3:,.1f} k TND"


# ----------------------------------------------------------------- barre latérale
with st.sidebar:
    st.markdown("## 🥕 SmartFood")
    st.caption("Chaîne logistique alimentaire · Python + Gurobi")
    page = st.radio("Navigation", ["📂 Données", "⚙️ Optimisation & scénario", "🗺️ Résultats",
                                   "📊 Comparaison de scénarios", "💾 Export & historique"],
                    label_visibility="collapsed")
    st.divider()
    st.markdown("**Chaîne de modules**")
    st.markdown('<span class="sf-badge">M1 PLNE</span> Localisation<br>'
                '<span class="sf-badge">M2 PL</span> Approvisionnement<br>'
                '<span class="sf-badge">M3 PLM</span> Stocks & commandes<br>'
                '<span class="sf-badge">M4 PLNE</span> Tournées VRPTW', unsafe_allow_html=True)
    st.divider()
    st.caption(f"Source : {ss.source}")
    if ss.results:
        st.caption(f"Scénarios calculés : {len(ss.results)}")

st.markdown('<div class="sf-hero"><h1>SmartFood — Optimisation intégrée de la chaîne alimentaire</h1>'
            '<p>Fournisseurs → entrepôts → supermarchés : localisation, approvisionnement, stocks et tournées '
            'résolus conjointement avec Gurobi.</p></div>', unsafe_allow_html=True)

# ======================================================================= DONNÉES
if page == "📂 Données":
    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("Importer des données")
        mode = st.radio("Source", ["Jeu de référence", "Classeur Excel (.xlsx)", "Fichiers CSV / JSON"], horizontal=True)
        if mode == "Jeu de référence":
            if st.button("Recharger le jeu de référence"):
                ss.ds, ss.source, ss.results = load_folder(), "Jeu de données de référence (dossier data/)", {}
                st.success("Jeu de référence chargé.")
        elif mode == "Classeur Excel (.xlsx)":
            up = st.file_uploader("Classeur avec une feuille par table", type=["xlsx"])
            if up is not None and st.button("Charger le classeur"):
                ss.ds, ss.source, ss.results = load_excel(up, ss.ds.params), f"Excel : {up.name}", {}
                st.success(f"{up.name} chargé.")
        else:
            ups = st.file_uploader("Fichiers CSV nommés comme les tables (ex. demande.csv) et/ou parametres.json",
                                   type=["csv", "json"], accept_multiple_files=True)
            if ups and st.button("Charger les fichiers"):
                ss.ds = load_uploaded({u.name: u.getvalue() for u in ups}, ss.ds)
                ss.source, ss.results = "Fichiers importés : " + ", ".join(u.name for u in ups), {}
                st.success("Fichiers chargés (les tables non fournies sont conservées).")
        errs = validate(ss.ds)
        if errs:
            st.error("Données invalides :\n- " + "\n- ".join(errs))
        else:
            st.success("✅ Données valides et cohérentes.")
    with c2:
        st.subheader("Synthèse")
        d = ss.ds
        k = st.columns(4)
        kpi(k[0], "Sites candidats", len(d.sites_candidats))
        kpi(k[1], "Supermarchés", len(d.supermarches))
        kpi(k[2], "Fournisseurs", len(d.fournisseurs))
        kpi(k[3], "Produits", len(d.produits))
        wd = d.weekly_demand()
        st.plotly_chart(viz._layout(viz.go.Figure(viz.go.Bar(
            x=wd.groupby("semaine")["demande"].sum().index, y=wd.groupby("semaine")["demande"].sum().values,
            marker_color=viz.SERIES[0], hovertemplate="S%{x} : %{y:.0f} palettes<extra></extra>")),
            "Demande totale par semaine (palettes)", 260), use_container_width=True)

    st.subheader("Consulter / modifier les tables")
    tab = st.selectbox("Table", TABLES)
    edited = st.data_editor(ss.ds.tables[tab], num_rows="dynamic", use_container_width=True, key=f"ed_{tab}")
    if st.button("Enregistrer les modifications de la table"):
        ss.ds.tables[tab] = edited
        ss.results = {}
        st.success(f"Table « {tab} » mise à jour.")
    with st.expander("Paramètres des modèles (JSON)"):
        txt = st.text_area("parametres.json", json.dumps(ss.ds.params, indent=2, ensure_ascii=False), height=300)
        if st.button("Appliquer les paramètres"):
            ss.ds.params = json.loads(txt)
            st.success("Paramètres appliqués.")

# ================================================================== OPTIMISATION
elif page == "⚙️ Optimisation & scénario":
    st.subheader("Définir un scénario")
    d = ss.ds
    preset = st.selectbox("Partir d'un scénario prédéfini", list(pipeline.SCENARIOS))
    base = pipeline.SCENARIOS[preset]
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Coûts & demande**")
        mt = st.slider("Multiplicateur coûts de transport", 0.5, 2.0, float(base.get("mult_transport", 1.0)), 0.05)
        md = st.slider("Multiplicateur de la demande", 0.6, 1.6, float(base.get("mult_demande", 1.0)), 0.05)
    with c2:
        st.markdown("**Budgets**")
        mbc = st.slider("Budget d'investissement (× référence)", 0.4, 1.5, float(base.get("mult_budget_capex", 1.0)), 0.05)
        mba = st.slider("Budget d'achat hebdomadaire (× référence)", 0.5, 1.5, float(base.get("mult_budget_achat", 1.0)), 0.05)
    with c3:
        st.markdown("**Ruptures & pannes**")
        down = st.multiselect("Entrepôts candidats indisponibles", list(d.sites_candidats["id"]),
                              default=base.get("sites_indisponibles", []), placeholder="Aucun",
                              format_func=lambda w: f"{w} – {d.sites_candidats.set_index('id').loc[w, 'nom']}")
        fsel = st.multiselect("Fournisseurs à capacité réduite", list(d.fournisseurs["id"]),
                              default=list((base.get("mult_capacite_fournisseur") or {}).keys()), placeholder="Aucun")
        fmult = st.slider("Capacité restante des fournisseurs sélectionnés", 0.0, 1.0,
                          float(next(iter((base.get("mult_capacite_fournisseur") or {"x": 0.4}).values()))), 0.05)
    week = st.select_slider("Semaine routée par le module 4", options=["Pointe (auto)"] + d.T, value="Pointe (auto)")
    name = st.text_input("Nom du scénario", preset if preset else "Mon scénario")
    sc = {"nom": name, "mult_transport": mt, "mult_demande": md, "mult_budget_capex": mbc, "mult_budget_achat": mba,
          "sites_indisponibles": down, "mult_capacite_fournisseur": {f: fmult for f in fsel}}

    if st.button("🚀 Lancer l'optimisation intégrée (M1 → M4)", type="primary"):
        bar = st.progress(0, "Initialisation…")
        res = pipeline.run(d, sc, None if week == "Pointe (auto)" else int(week),
                           progress=lambda i, s: bar.progress(i / 4, s))
        bar.progress(1.0, "Terminé")
        if res["status"] != "ok":
            st.error(f"Résolution interrompue : {res['status']}. "
                     + res.get('m1', {}).get('message', '') + res.get('m2', {}).get('message', ''))
        else:
            ss.results[name] = res
            ss.current = name
            st.success(f"Scénario « {name} » résolu en {res['temps_total_s']:.1f} s. Voir l'onglet Résultats.")
            k = res["kpi"]
            c = st.columns(5)
            kpi(c[0], "Coût logistique total", fmt_tnd(k["Coût logistique total"]), "sur l'horizon")
            kpi(c[1], "Coût par palette", f"{k['Coût par palette']:.0f} TND")
            kpi(c[2], "Taux de service", f"{k['Taux de service']*100:.2f} %")
            kpi(c[3], "Entrepôts", k["Entrepôts ouverts"], k["Configuration"])
            kpi(c[4], "Camions jour de pointe", k["Camions / jour (pointe)"], f"dont {k['Camions loués']} loués")

# ===================================================================== RÉSULTATS
elif page == "🗺️ Résultats":
    if not ss.results:
        st.info("Aucun scénario calculé. Lancez une optimisation dans l'onglet « Optimisation & scénario ».")
        st.stop()
    names = list(ss.results)
    cur = st.selectbox("Scénario affiché", names, index=names.index(ss.get("current", names[0])))
    r = ss.results[cur]
    k = r["kpi"]
    c = st.columns(6)
    kpi(c[0], "Coût total", fmt_tnd(k["Coût logistique total"]))
    kpi(c[1], "Coût / palette", f"{k['Coût par palette']:.0f} TND")
    kpi(c[2], "Service", f"{k['Taux de service']*100:.2f} %")
    kpi(c[3], "Qualité moy.", f"{k['Qualité moyenne pondérée']:.2f}/10")
    kpi(c[4], "CO₂ appro.", f"{k['CO2 approvisionnement (t)']:.1f} t")
    kpi(c[5], "Remplissage", f"{k['Remplissage moyen camions']*100:.0f} %")
    st.write("")
    t0, t1, t2, t3, t4 = st.tabs(["🌍 Vue réseau", "M1 · Localisation", "M2 · Approvisionnement",
                                  "M3 · Stocks", "M4 · Tournées"])
    with t0:
        kind = st.radio("Type de carte", ["Schéma interactif (Plotly, hors-ligne)",
                                          "Carte géographique (Folium, nécessite Internet)"], horizontal=True)
        if kind.startswith("Carte"):
            a, b, cc = st.columns(3)
            sf = a.toggle("Flux fournisseurs", True)
            sr = b.toggle("Tournées", True)
            sa = cc.toggle("Affectations", False)
            st_folium(viz.network_map(r, sf, sr, sa), height=560, use_container_width=True, returned_objects=[])
        else:
            st.plotly_chart(viz.fig_network(r), use_container_width=True)
        a, b = st.columns(2)
        a.plotly_chart(viz.fig_cost_breakdown({cur: k}), use_container_width=True)
        b.dataframe(pd.DataFrame(k, index=["valeur"]).T.astype(str), use_container_width=True, height=460)
    with t1:
        m1 = r["m1"]
        formulations.render(st, "m1", m1)
        st.markdown(f"**Statut :** {m1['status']} · coût annuel {fmt_tnd(m1['objectif_annuel'])} "
                    f"(fixe {fmt_tnd(m1['cout_fixe_annuel'])}, transport {fmt_tnd(m1['cout_transport_annuel'])}) · "
                    f"{m1['model_size']['variables']} variables binaires · {m1['temps_s']:.2f} s")
        st.plotly_chart(viz.fig_m1_utilisation(r), use_container_width=True)
        st.dataframe(m1["entrepots"].round(2), use_container_width=True, hide_index=True)
        st.dataframe(m1["affectation"].round(1), use_container_width=True, hide_index=True)
    with t2:
        m2 = r["m2"]
        formulations.render(st, "m2", m2)
        st.markdown(f"**Statut :** {m2['status']} · achats {fmt_tnd(m2['cout_achat'])} · transport amont "
                    f"{fmt_tnd(m2['cout_transport'])} · CO₂ {m2['co2_tonnes']:.1f}/{m2['co2_max']:.0f} t "
                    f"(prix dual CO₂ : {m2['co2_dual']:.0f} TND/t)")
        a, b = st.columns([3, 2])
        a.plotly_chart(viz.fig_m2_sankey(r), use_container_width=True)
        b.plotly_chart(viz.fig_m2_duals(r), use_container_width=True)
        st.markdown("**Coûts rendus transmis au module 3 (TND/palette) et qualité moyenne**")
        st.dataframe(m2["cout_rendu"].pivot(index="entrepot", columns="produit", values="cout_rendu").round(1),
                     use_container_width=True)
    with t3:
        m3 = r["m3"]
        formulations.render(st, "m3", m3)
        st.markdown(f"**Statut :** {m3['status']} · {m3['nb_commandes']} lancements · stockage "
                    f"{fmt_tnd(m3['cout_stockage'])} · ventes perdues {m3['ventes_perdues']:.1f} pal. · "
                    f"gap {m3['gap']*100:.2f} %")
        dep = st.selectbox("Entrepôt", list(r["m1"]["entrepots"]["entrepot"]))
        a, b = st.columns(2)
        a.plotly_chart(viz.fig_m3_orders(r, dep), use_container_width=True)
        b.plotly_chart(viz.fig_m3_stock(r, dep), use_container_width=True)
        st.plotly_chart(viz.fig_m3_heatmap(r), use_container_width=True)
    with t4:
        m4 = r["m4"]
        formulations.render(st, "m4", m4)
        st.markdown(f"**Semaine routée :** S{m4['semaine']} · {m4['nb_camions']} tournées "
                    f"({m4['nb_location']} camion(s) loué(s)) · {m4['km_jour']:.0f} km · coût journalier "
                    f"{m4['cout_jour']:,.0f} TND")
        st.plotly_chart(viz.fig_m4_gantt(r), use_container_width=True)
        st.dataframe(m4["routes"].round(2), use_container_width=True, hide_index=True)

# ===================================================================== COMPARAISON
elif page == "📊 Comparaison de scénarios":
    st.subheader("Comparer des scénarios")
    if st.button("▶️ Calculer les 6 scénarios prédéfinis"):
        bar = st.progress(0.0)
        for i, (n, sc) in enumerate(pipeline.SCENARIOS.items()):
            bar.progress(i / len(pipeline.SCENARIOS), f"Résolution : {n}")
            res = pipeline.run(ss.ds, sc)
            if res["status"] == "ok":
                ss.results[n] = res
        bar.progress(1.0, "Terminé")
    ok = {n: r["kpi"] for n, r in ss.results.items() if r.get("status") == "ok"}
    if not ok:
        st.info("Calculez au moins un scénario.")
        st.stop()
    sel = st.multiselect("Scénarios à comparer", list(ok), default=list(ok), placeholder="Choisir")
    kp = {n: ok[n] for n in sel}
    df = pd.DataFrame(kp)
    ref = sel[0]
    a0, b0 = st.columns(2)
    a0.plotly_chart(viz.fig_cost_breakdown(kp), use_container_width=True)
    b0.plotly_chart(viz.fig_compare(kp, "Coût logistique total"), use_container_width=True)
    metric = st.selectbox("Indicateur", [i for i in df.index if isinstance(df.loc[i, ref], (int, float))])
    a, b = st.columns([2, 1])
    a.plotly_chart(viz.fig_compare(kp, metric), use_container_width=True)
    delta = pd.DataFrame({n: {"Δ coût total vs " + ref: kp[n]["Coût logistique total"] - kp[ref]["Coût logistique total"],
                              "Δ %": (kp[n]["Coût logistique total"] / kp[ref]["Coût logistique total"] - 1) * 100}
                          for n in sel}).T
    b.dataframe(delta.round(1), use_container_width=True)
    st.dataframe(df.astype(str), use_container_width=True)

# ======================================================================= EXPORT
else:
    st.subheader("Exporter les résultats")
    if ss.results:
        n = st.selectbox("Scénario", list(ss.results))
        r = ss.results[n]
        a, b, c = st.columns(3)
        a.download_button("⬇️ Excel (toutes les tables)", export.to_excel(r), f"smartfood_{n[:20]}.xlsx")
        b.download_button("⬇️ JSON", export.to_json(r), f"smartfood_{n[:20]}.json", "application/json")
        if c.button("💾 Enregistrer dans la base commune (SQLite)"):
            rid = export.save_sqlite(r, n)
            st.success(f"Run n° {rid} enregistré dans results/smartfood.db")
    else:
        st.info("Aucun résultat à exporter.")
    st.subheader("Historique de la base commune")
    st.dataframe(export.list_runs(), use_container_width=True, hide_index=True)
