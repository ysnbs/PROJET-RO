"""Formulations mathématiques des quatre modules (affichées dans l'interface).

Chaque module décrit : le problème classique, les variables de décision, la fonction
objectif (avec la signification de chaque symbole qui y apparaît), les contraintes
et les techniques de modélisation à retenir.
"""
from __future__ import annotations

FORMULATIONS: dict[str, dict] = {
    # ------------------------------------------------------------------ M1
    "m1": {
        "titre": "Module 1 — Localisation-dimensionnement (PLNE)",
        "probleme": "Capacitated Facility Location Problem (CFLP) avec affectation unique et choix de taille.",
        "variables": [
            (r"y_{ws} \in \{0,1\}", "1 si le site w est ouvert en taille s ∈ {S, L}", "8 × 2 = 16 binaires"),
            (r"x_{wc} \in \{0,1\}", "1 si le magasin c est livré par le site w", "8 × 26 = 208 binaires"),
        ],
        "objectif": r"\min Z_1 = \sum_{w}\sum_{s} F_{ws}\, y_{ws} \;+\; 52\,\tau \sum_{w}\sum_{c} \delta_{wc}\, \bar d_c\, x_{wc}",
        "objectif_texte": "Coût annuel = coûts fixes des entrepôts ouverts + coût de livraison estimé "
                          "(distance × demande hebdomadaire × coût/km × 52 semaines).",
        "symboles": [
            (r"y_{ws}", "Variable", "ouverture du site w en taille s"),
            (r"x_{wc}", "Variable", "affectation du magasin c au site w"),
            (r"F_{ws}", "Paramètre", "coût fixe annuel du site w en taille s (TND/an)"),
            (r"\tau", "Paramètre", "coût de transport aval (TND par palette·km)"),
            (r"\delta_{wc}", "Paramètre", "distance entre le site w et le magasin c (km)"),
            (r"\bar d_c", "Paramètre", "demande hebdomadaire moyenne du magasin c (palettes)"),
            (r"52", "Constante", "nombre de semaines dans l'année"),
        ],
        "contraintes": [
            (r"\sum_{w} x_{wc} = 1 \quad \forall c", "chaque magasin a exactement un entrepôt (affectation unique)"),
            (r"\sum_{s} y_{ws} \le a_w \quad \forall w", "une seule taille par site ; a_w = 0 si le site est en panne"),
            (r"x_{wc} \le \sum_{s} y_{ws} \quad \forall w,c", "on ne rattache un magasin qu'à un site ouvert (liaison logique)"),
            (r"\sum_{c} \bar d^{F}_c\, x_{wc} \le \sum_{s} \Phi^{F}_{ws}\, y_{ws} \quad \forall w",
             "capacité froid (et la même pour le sec)"),
            (r"\sum_{w,s} K_{ws}\, y_{ws} \le B", "budget d'investissement"),
            (r"n_{\min} \le \sum_{w,s} y_{ws} \le n_{\max}", "nombre d'entrepôts"),
            (r"x_{wc} = 0 \ \text{ si } \ \delta_{wc} > D_{\max}", "distance maximale (fraîcheur)"),
        ],
        "parametres": [
            (r"a_w", "disponibilité du site w (1 = disponible, 0 = en panne / indisponible dans le scénario)"),
            (r"\bar d^{F}_c,\ \bar d^{S}_c", "demande hebdomadaire moyenne du magasin c en produits froids / secs (palettes)"),
            (r"\Phi^{F}_{ws},\ \Phi^{S}_{ws}", "capacité de débit froid / sec du site w en taille s (palettes par semaine)"),
            (r"K_{ws}", "coût d'investissement (CAPEX) pour ouvrir le site w en taille s (TND)"),
            (r"B", "budget d'investissement total (3 200 000 TND)"),
            (r"n_{\min},\ n_{\max}", "nombre minimal et maximal d'entrepôts ouverts (2 et 5)"),
            (r"D_{\max}", "distance maximale entrepôt → magasin pour garantir la fraîcheur (260 km)"),
            (r"\delta_{wc}", "distance routière site w → magasin c (km, distance à vol d'oiseau × 1,25)"),
        ],
        "techniques": [
            "La contrainte de liaison est écrite magasin par magasin (forme désagrégée) plutôt qu'en une seule "
            "contrainte par site : la relaxation linéaire est plus proche de l'optimum entier, donc le "
            "branch-and-bound explore moins de nœuds.",
        ],
    },
    # ------------------------------------------------------------------ M2
    "m2": {
        "titre": "Module 2 — Approvisionnement et mélange (PL)",
        "probleme": "Problème de transport (flots fournisseurs → entrepôts) combiné à un problème de mélange (qualité moyenne).",
        "variables": [
            (r"x_{fwp} \ge 0", "palettes du produit p achetées au fournisseur f pour l'entrepôt w", "72 continues"),
            (r"r_{wp} \ge 0", "demande non couverte (variable d'écart pénalisée)", "20 continues"),
        ],
        "objectif": r"\min Z_2 = \sum_{f,w,p} \left(\pi_{fp} + \tau'\,\delta_{fw}\right) x_{fwp} \;+\; \rho \sum_{w,p} r_{wp}",
        "objectif_texte": "Prix d'achat + transport amont, plus une forte pénalité si la demande n'est pas couverte.",
        "symboles": [
            (r"x_{fwp}", "Variable", "palettes de p achetées à f et livrées à w"),
            (r"r_{wp}", "Variable", "demande non couverte du produit p à l'entrepôt w"),
            (r"\pi_{fp}", "Paramètre", "prix d'achat d'une palette de p chez le fournisseur f (TND)"),
            (r"\tau'", "Paramètre", "coût de transport amont (TND par palette·km)"),
            (r"\delta_{fw}", "Paramètre", "distance fournisseur f → entrepôt w (km)"),
            (r"\rho", "Paramètre", "pénalité par palette de demande non couverte (TND)"),
        ],
        "contraintes": [
            (r"\sum_{f} x_{fwp} + r_{wp} = D_{wp} \quad \forall w,p", "satisfaire la demande de chaque entrepôt (venue de M1)"),
            (r"\sum_{w} x_{fwp} \le \kappa_{fp} \quad \forall f,p", "capacité de chaque fournisseur"),
            (r"\sum_{f} (\theta_{fp} - \underline{\theta}_p)\, x_{fwp} \ge 0 \quad \forall w,p",
             "qualité moyenne ≥ minimum (contrainte de mélange linéarisée)"),
            (r"x_{fwp} \le \alpha\, D_{wp} \quad \forall f,w,p", "au plus 75 % chez un même fournisseur (diversification)"),
            (r"\sum_{f,w,p} \frac{e\,\delta_{fw}}{1000}\, x_{fwp} \le E_{\max}", "plafond de CO₂ (tonnes)"),
        ],
        "parametres": [
            (r"D_{wp}", "demande du produit p à l'entrepôt w sur l'horizon (palettes), issue des affectations de M1"),
            (r"\kappa_{fp}", "capacité du fournisseur f pour le produit p sur l'horizon (palettes)"),
            (r"\theta_{fp}", "note de qualité du produit p chez le fournisseur f (sur 10)"),
            (r"\underline{\theta}_p", "qualité moyenne minimale exigée pour le produit p (sur 10)"),
            (r"\alpha", "part maximale de la demande achetée chez un même fournisseur (0,75)"),
            (r"e", "émission de CO₂ par palette et par km (0,08 kg) ; division par 1000 pour passer en tonnes"),
            (r"\delta_{fw}", "distance fournisseur f → entrepôt w (km)"),
            (r"E_{\max}", "plafond d'émissions de CO₂ de l'approvisionnement (44 t)"),
        ],
        "techniques": [
            "Linéarisation d'un ratio : « moyenne ≥ θ » s'écrit Σθx / Σx ≥ θ, non linéaire ; en multipliant par "
            "Σx > 0 on obtient Σ(θ − θ_min)x ≥ 0, qui est linéaire.",
            "Variable d'écart pénalisée r_wp : garantit que le modèle a toujours une solution, même si les "
            "fournisseurs ne suffisent pas.",
            "Dualité : comme c'est un PL, Gurobi fournit pour chaque contrainte un prix dual (prix fictif) = "
            "variation de l'objectif si on relâche la contrainte d'une unité. Une contrainte non saturée a un "
            "prix dual nul (écarts complémentaires).",
        ],
    },
    # ------------------------------------------------------------------ M3
    "m3": {
        "titre": "Module 3 — Dimensionnement de lots (PLM)",
        "probleme": "Capacitated Lot-Sizing Problem (CLSP), multi-produits, multi-sites, multi-périodes.",
        "variables": [
            (r"q_{wpt} \ge 0", "quantité commandée (continue)", "240 variables"),
            (r"z_{wpt} \in \{0,1\}", "1 si on passe une commande (binaire)", "240 variables"),
            (r"I_{wpt} \ge 0", "stock en fin de semaine (continue)", "240 variables"),
            (r"l_{wpt} \ge 0", "ventes perdues (continue)", "240 variables"),
        ],
        "variables_note": "w = 4 entrepôts, p = 5 produits, t = 12 semaines : 4 × 5 × 12 = 240 par famille.",
        "objectif": r"\min Z_3 = \sum_{w,p,t} \left( c_{wp}\, q_{wpt} + f_p\, z_{wpt} + h_p\, I_{wpt} + \lambda_{wp}\, l_{wpt} \right)",
        "objectif_texte": "Achats (au coût rendu de M2) + frais fixes de commande + stockage + pénalité de rupture.",
        "symboles": [
            (r"q_{wpt}", "Variable", "quantité de p commandée par w en semaine t (palettes)"),
            (r"z_{wpt}", "Variable", "lancement d'une commande (0/1)"),
            (r"I_{wpt}", "Variable", "stock de p à w en fin de semaine t (palettes)"),
            (r"l_{wpt}", "Variable", "ventes perdues de p à w en semaine t (palettes)"),
            (r"c_{wp}", "Paramètre", "coût rendu d'une palette de p à w (issu de M2, TND)"),
            (r"f_p", "Paramètre", "frais fixe de commande du produit p (TND)"),
            (r"h_p", "Paramètre", "coût de stockage d'une palette de p par semaine (TND)"),
            (r"\lambda_{wp}", "Paramètre", "pénalité par palette de vente perdue (TND)"),
        ],
        "contraintes": [
            (r"I_{wpt} = I_{wp,t-1} + q_{wpt} - D_{wpt} + l_{wpt}", "conservation du stock d'une semaine à l'autre"),
            (r"q_{wpt} \le M_{wpt}\, z_{wpt}", "on ne commande que si z = 1 (contrainte « big-M » de coût fixe)"),
            (r"q_{wpt} \ge m_p\, z_{wpt}", "si on commande, au moins la quantité minimale (MOQ)"),
            (r"ss_{wp} \le I_{wpt} \le \sum_{k=t+1}^{t+L_p} D_{wpk}",
             "stock de sécurité ; péremption (pas plus que ce qui sera vendu avant la date limite)"),
            (r"\sum_{p\,\in\,\text{froid}} I_{wpt} \le \Sigma^{F}_w \quad (\text{et sec})", "place dans l'entrepôt (taille venue de M1)"),
            (r"\sum_{p\,\in\,\text{froid}} q_{wpt} \le \Phi^{F}_w \quad (\text{et sec})", "capacité de réception des camions"),
            (r"\sum_{w,p} c_{wp}\, q_{wpt} \le B_t \quad \forall t", "budget d'achat de la semaine"),
        ],
        "parametres": [
            (r"D_{wpt}", "demande du produit p à l'entrepôt w en semaine t (palettes)"),
            (r"I_{wp,0}", "stock initial au début de l'horizon (égal au stock de sécurité ss_wp)"),
            (r"M_{wpt}", "grand M : demande restante de t à la fin de l'horizon + stock maximal autorisé"),
            (r"m_p", "quantité minimale de commande (MOQ) du produit p (palettes)"),
            (r"ss_{wp}", "stock de sécurité = ratio de sécurité du produit × demande hebdomadaire moyenne"),
            (r"L_p", "durée de vie du produit p (semaines) : borne de péremption"),
            (r"\Sigma^{F}_w,\ \Sigma^{S}_w", "capacité de stockage froid / sec de l'entrepôt w (palettes, selon la taille choisie en M1)"),
            (r"\Phi^{F}_w,\ \Phi^{S}_w", "capacité de réception froid / sec par semaine = débit du site × 1,2"),
            (r"c_{wp}", "coût rendu d'une palette (issu de M2), utilisé dans le budget"),
            (r"B_t", "budget d'achat de la semaine t (400 000 TND)"),
        ],
        "techniques": [
            "Coût fixe et big-M : un coût fixe (payer 300 TND dès qu'on commande) n'est pas linéaire. On l'exprime "
            "avec une binaire z et la contrainte q ≤ Mz. On choisit M le plus petit possible (demande restante + "
            "stock maximal) pour renforcer la relaxation.",
            "Bornes plutôt que contraintes : stock de sécurité et péremption sont des bornes sur I_wpt, ce qui ne "
            "crée pas de contrainte supplémentaire.",
            "Compromis central : coût de commande (f) contre coût de stockage (h) ; commandes hebdomadaires pour le "
            "frais, mensuelles pour l'huile.",
        ],
    },
    # ------------------------------------------------------------------ M4
    "m4": {
        "titre": "Module 4 — Tournées avec fenêtres de temps (PLNE)",
        "probleme": "Capacitated Vehicle Routing Problem with Time Windows (CVRPTW), un modèle par entrepôt (nœud 0 = dépôt).",
        "variables": [
            (r"x_{ij} \in \{0,1\}", "1 si un camion va directement de i à j", "binaires"),
            (r"u_j \in \mathbb{Z}", "charge cumulée du camion en arrivant chez j (palettes)", "entières"),
            (r"t_j \in \mathbb{Z}", "heure de début de livraison chez j (minutes)", "entières"),
            (r"\ell_j \in \mathbb{Z}_+", "minutes de retard chez j", "entières"),
            (r"k \in \{0,\dots,3\}", "nombre de camions loués", "entière"),
        ],
        "objectif": r"\min Z_4 = \gamma \sum_{i,j} \delta_{ij}\, x_{ij} \;+\; \varphi \sum_{j} x_{0j} \;+\; "
                    r"(\varphi_{loc} - \varphi)\, k \;+\; \beta \sum_{j} \ell_j",
        "objectif_texte": "Coût d'une journée = kilomètres + camions utilisés + surcoût des camions loués + "
                          "pénalité de retard. En S0 : 2718 km × 2,2 + 13 × 180 + 1 × 270 = 8589 TND.",
        "symboles": [
            (r"x_{ij}", "Variable", "arc i → j emprunté par un camion"),
            (r"x_{0j}", "Variable", "départ d'un camion du dépôt vers j (compte les camions utilisés)"),
            (r"k", "Variable", "nombre de camions loués"),
            (r"\ell_j", "Variable", "retard chez le magasin j (minutes)"),
            (r"\gamma", "Paramètre", "coût kilométrique d'un camion (TND/km)"),
            (r"\delta_{ij}", "Paramètre", "distance entre i et j (km)"),
            (r"\varphi", "Paramètre", "coût fixe journalier d'un camion propre (TND)"),
            (r"\varphi_{loc}", "Paramètre", "coût journalier d'un camion loué (TND)"),
            (r"\beta", "Paramètre", "pénalité par minute de retard (TND/min)"),
        ],
        "contraintes": [
            (r"\sum_{i} x_{ij} = 1,\quad \sum_{i} x_{ji} = 1 \quad \forall j", "chaque magasin : une arrivée, un départ (visité une fois)"),
            (r"\sum_{j} x_{0j} = \sum_{j} x_{j0} \le K + k", "autant de retours que de départs ; flotte propre + louée"),
            (r"u_j \ge u_i + q_j - Q(1 - x_{ij}),\quad q_j \le u_j \le Q",
             "capacité du camion et élimination des sous-tours (MTZ)"),
            (r"t_j \ge t_i + s_i + \vartheta_{ij} - M(1 - x_{ij})", "si j suit i, on arrive après avoir servi i et roulé"),
            (r"a_j \le t_j \le b_j + \ell_j", "fenêtre horaire « souple » : le retard est permis mais payé"),
            (r"t_i + s_i + \vartheta_{i0} \le t_0 + H + M(1 - x_{i0})", "tournée de 10 h maximum"),
            (r"\sum_{j} x_{0j} \ge \left\lceil \frac{\sum_j q_j}{Q} \right\rceil",
             "coupe : nombre minimum de camions (accélère la résolution)"),
        ],
        "parametres": [
            (r"K", "nombre de camions propres de l'entrepôt (flotte selon la taille du site)"),
            (r"q_j", "palettes à livrer au magasin j = demande de la semaine / 3 livraisons, arrondie au supérieur"),
            (r"Q", "capacité d'un camion (14 palettes)"),
            (r"s_i", "durée de service chez i = 20 min + 3 min par palette"),
            (r"\vartheta_{ij}", "temps de trajet de i à j (minutes, vitesse 65 km/h)"),
            (r"M", "grand M pour les contraintes de temps (1440 min = 24 h)"),
            (r"a_j,\ b_j", "début et fin de la fenêtre horaire de livraison du magasin j (minutes depuis minuit)"),
            (r"t_0", "heure de départ du dépôt (240 min = 4 h 00)"),
            (r"H", "durée maximale d'une tournée (600 min = 10 h)"),
            (r"\lceil \cdot \rceil", "arrondi à l'entier supérieur"),
        ],
        "techniques": [
            "MTZ (Miller–Tucker–Zemlin) : la variable de charge u_j élimine les sous-tours et impose la capacité "
            "en même temps.",
            "Fenêtres souples : la variable de retard ℓ_j garantit une solution réalisable tout en pénalisant le retard.",
            "Coupe valide sur le nombre de camions : renforce la relaxation linéaire.",
        ],
    },
}


def _fmt(v: float) -> str:
    return f"{v:,.0f}".replace(",", " ") + " TND"


def valeur_optimale(key: str, res: dict | None) -> tuple[float, str, list[tuple[str, str, float]]] | None:
    """Valeur optimale Z* du module, son unité et sa décomposition par terme de l'objectif."""
    if not res or res.get("status") == "infaisable":
        return None
    if key == "m1":
        return res["objectif_annuel"], "par an", [
            (r"\sum F_{ws} y_{ws}", "coûts fixes des entrepôts", res["cout_fixe_annuel"]),
            (r"52\tau \sum \delta_{wc}\bar d_c x_{wc}", "livraison aval", res["cout_transport_annuel"]),
        ]
    if key == "m2":
        pen = res["objectif"] - res["cout_achat"] - res["cout_transport"]
        return res["objectif"], "sur l'horizon", [
            (r"\sum \pi_{fp} x_{fwp}", "achats", res["cout_achat"]),
            (r"\sum \tau'\delta_{fw} x_{fwp}", "transport amont", res["cout_transport"]),
            (r"\rho \sum r_{wp}", "pénalité de demande non couverte", pen),
        ]
    if key == "m3":
        return res["objectif"], "sur 12 semaines", [
            (r"\sum c_{wp} q_{wpt}", "achats", res["cout_achat"]),
            (r"\sum f_p z_{wpt}", "frais fixes de commande", res["cout_commande"]),
            (r"\sum h_p I_{wpt}", "stockage", res["cout_stockage"]),
            (r"\sum \lambda_{wp} l_{wpt}", "ventes perdues", res["cout_ventes_perdues"]),
        ]
    if key == "m4":
        t = res.get("termes", {})
        return res["cout_jour"], "par jour (tous entrepôts)", [
            (r"\gamma \sum \delta_{ij} x_{ij}", "kilomètres", t.get("km", 0.0)),
            (r"\varphi \sum x_{0j}", "camions utilisés", t.get("camions", 0.0)),
            (r"(\varphi_{loc}-\varphi)\,k", "surcoût des camions loués", t.get("location", 0.0)),
            (r"\beta \sum \ell_j", "pénalité de retard", t.get("retard", 0.0)),
        ] if t else []
    return None


def render(st, key: str, res: dict | None = None) -> None:
    """Affiche la formulation du module `key` (et sa valeur optimale si `res` est fourni)."""
    F = FORMULATIONS[key]
    n = key[1]
    opt = valeur_optimale(key, res)
    titre = f"📐 Formulation mathématique — {F['titre']}"
    if opt:
        titre += f" · Z{n}* = {_fmt(opt[0])}"
    with st.expander(titre, expanded=False):
        st.markdown(f"**Problème classique :** {F['probleme']}")

        st.markdown("#### Variables de décision")
        for sym, desc, size in F["variables"]:
            a, b, c = st.columns([2, 5, 2])
            a.latex(sym)
            b.markdown(f"<div style='padding-top:.9rem'>{desc}</div>", unsafe_allow_html=True)
            c.markdown(f"<div style='padding-top:.9rem;color:#666'>{size}</div>", unsafe_allow_html=True)
        if F.get("variables_note"):
            st.caption(F["variables_note"])

        st.markdown("#### Fonction objectif")
        st.latex(F["objectif"])
        st.caption(F["objectif_texte"])

        if opt:
            z, unite, termes = opt
            st.markdown("#### Valeur optimale")
            st.latex(rf"Z_{n}^{{*}} = {z:,.0f}".replace(",", r"\,") + r"\ \text{TND}")
            statut = (res or {}).get("status", "")
            gap = (res or {}).get("gap")
            info = f"{unite} · statut : {statut}"
            if gap is not None:
                info += f" · gap {gap*100:.2f} %"
            st.caption(info)
            for sym, desc, val in termes:
                a, b, c = st.columns([3, 4, 2])
                a.latex(sym)
                b.markdown(f"<div style='padding-top:.9rem'>{desc}</div>", unsafe_allow_html=True)
                c.markdown(f"<div style='padding-top:.9rem;text-align:right;font-weight:600'>{_fmt(val)}</div>",
                           unsafe_allow_html=True)

        st.markdown("**Nom de chaque symbole de la fonction objectif**")
        for sym, kind, desc in F["symboles"]:
            a, b, c = st.columns([2, 2, 6])
            a.latex(sym)
            b.markdown(f"<div style='padding-top:.9rem;color:#666'>{kind}</div>", unsafe_allow_html=True)
            c.markdown(f"<div style='padding-top:.9rem'>{desc}</div>", unsafe_allow_html=True)

        st.markdown("#### Contraintes")
        for i, (expr, desc) in enumerate(F["contraintes"], 1):
            a, b = st.columns([5, 4])
            a.latex(rf"({i})\quad {expr}")
            b.markdown(f"<div style='padding-top:.9rem'>{desc}</div>", unsafe_allow_html=True)

        if F.get("parametres"):
            st.markdown("**Paramètres apparaissant dans les contraintes**")
            for sym, desc in F["parametres"]:
                a, b = st.columns([2, 8])
                a.latex(sym)
                b.markdown(f"<div style='padding-top:.9rem'>{desc}</div>", unsafe_allow_html=True)

        st.markdown("#### Techniques à retenir")
        for t in F["techniques"]:
            st.markdown(f"- {t}")
