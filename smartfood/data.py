"""Chargement, validation et transformation des données SmartFood.

Les données peuvent provenir :
  * d'un dossier de fichiers CSV (+ parametres.json) ;
  * d'un classeur Excel unique (une feuille par table) ;
  * de fichiers téléversés dans l'interface (CSV / XLSX / JSON).
"""
from __future__ import annotations

import copy
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

TABLES = ["produits", "sites_candidats", "supermarches", "demande", "saisonnalite", "fournisseurs", "offres"]

REQUIRED_COLUMNS = {
    "produits": ["code", "nom", "type", "duree_vie_sem", "cout_stockage", "cout_commande", "moq",
                 "qualite_min", "ratio_stock_securite"],
    "sites_candidats": ["id", "nom", "lat", "lon", "cout_fixe_S", "cout_fixe_L", "capex_S", "capex_L",
                        "debit_froid_S", "debit_froid_L", "debit_sec_S", "debit_sec_L",
                        "stock_froid_S", "stock_froid_L", "stock_sec_S", "stock_sec_L",
                        "flotte_S", "flotte_L", "disponible"],
    "supermarches": ["id", "nom", "lat", "lon", "format", "tw_debut", "tw_fin"],
    "demande": ["supermarche", "produit", "demande_hebdo"],
    "saisonnalite": ["semaine", "coef"],
    "fournisseurs": ["id", "nom", "lat", "lon"],
    "offres": ["fournisseur", "produit", "prix", "capacite_horizon", "qualite"],
}
SIZES = ["S", "L"]
DEFAULT_DIR = Path(__file__).resolve().parents[1] / "data"


@dataclass
class Dataset:
    tables: dict[str, pd.DataFrame]
    params: dict = field(default_factory=dict)

    # accès pratiques
    def __getattr__(self, item):
        tables = self.__dict__.get("tables", {})
        if item in tables:
            return tables[item]
        raise AttributeError(item)

    def copy(self) -> "Dataset":
        return Dataset({k: v.copy() for k, v in self.tables.items()}, copy.deepcopy(self.params))

    @property
    def T(self) -> list[int]:
        return list(self.saisonnalite["semaine"].astype(int))

    @property
    def products(self) -> list[str]:
        return list(self.produits["code"])

    def product_type(self) -> dict[str, str]:
        return dict(zip(self.produits["code"], self.produits["type"]))

    def weekly_demand(self) -> pd.DataFrame:
        """Demande (palettes) par supermarché, produit, semaine, scénario appliqué."""
        mult = self.params.get("scenario", {}).get("mult_demande", 1.0)
        d = self.demande.merge(self.saisonnalite[["semaine", "coef"]], how="cross")
        d["demande"] = d["demande_hebdo"] * d["coef"] * mult
        return d[["supermarche", "produit", "semaine", "demande"]]


# ------------------------------------------------------------------ chargement
def validate(ds: Dataset) -> list[str]:
    errors = []
    for t, cols in REQUIRED_COLUMNS.items():
        if t not in ds.tables:
            errors.append(f"Table manquante : {t}")
            continue
        miss = [c for c in cols if c not in ds.tables[t].columns]
        if miss:
            errors.append(f"{t} : colonnes manquantes {miss}")
    if errors:
        return errors
    prods = set(ds.produits["code"])
    if not set(ds.demande["produit"]) <= prods:
        errors.append("demande : produits inconnus")
    if not set(ds.offres["produit"]) <= prods:
        errors.append("offres : produits inconnus")
    if not set(ds.demande["supermarche"]) <= set(ds.supermarches["id"]):
        errors.append("demande : supermarchés inconnus")
    if not set(ds.offres["fournisseur"]) <= set(ds.fournisseurs["id"]):
        errors.append("offres : fournisseurs inconnus")
    if (ds.demande["demande_hebdo"] < 0).any():
        errors.append("demande : valeurs négatives")
    return errors


def load_folder(folder: str | Path = DEFAULT_DIR) -> Dataset:
    folder = Path(folder)
    tables = {t: pd.read_csv(folder / f"{t}.csv") for t in TABLES}
    params = json.loads((folder / "parametres.json").read_text(encoding="utf-8"))
    return Dataset(tables, params)


def load_excel(source, params: dict | None = None) -> Dataset:
    sheets = pd.read_excel(source, sheet_name=None)
    tables = {t: sheets[t] for t in TABLES if t in sheets}
    if params is None:
        params = json.loads((DEFAULT_DIR / "parametres.json").read_text(encoding="utf-8"))
    return Dataset(tables, params)


def load_uploaded(files: dict[str, bytes], base: Dataset | None = None) -> Dataset:
    """files : {nom_fichier: contenu}. Les tables fournies remplacent celles de `base`."""
    ds = (base or load_folder()).copy()
    for name, content in files.items():
        stem, ext = Path(name).stem, Path(name).suffix.lower()
        if ext == ".json":
            ds.params = json.loads(content.decode("utf-8"))
        elif ext in (".xlsx", ".xls"):
            for t, df in pd.read_excel(io.BytesIO(content), sheet_name=None).items():
                if t in TABLES:
                    ds.tables[t] = df
        elif ext == ".csv" and stem in TABLES:
            ds.tables[stem] = pd.read_csv(io.BytesIO(content))
    return ds


# ------------------------------------------------------------------- géographie
def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def distance_matrix(a: pd.DataFrame, b: pd.DataFrame, sinuosity: float = 1.25) -> pd.DataFrame:
    """Distance routière estimée (km) = distance orthodromique x facteur de sinuosité."""
    d = haversine(a["lat"].values[:, None], a["lon"].values[:, None],
                  b["lat"].values[None, :], b["lon"].values[None, :]) * sinuosity
    return pd.DataFrame(d, index=a["id"].values, columns=b["id"].values)


# --------------------------------------------------------------------- scénarios
def apply_scenario(ds: Dataset, scenario: dict) -> Dataset:
    """Retourne une copie du jeu de données avec le scénario appliqué."""
    out = ds.copy()
    sc = {**ds.params.get("scenario", {}), **scenario}
    out.params["scenario"] = sc
    if sc.get("sites_indisponibles"):
        out.tables["sites_candidats"].loc[
            out.sites_candidats["id"].isin(sc["sites_indisponibles"]), "disponible"] = 0
    out.tables["offres"]["capacite_horizon"] = out.offres["capacite_horizon"].astype(float)
    for f, m in (sc.get("mult_capacite_fournisseur") or {}).items():
        mask = out.offres["fournisseur"] == f
        out.tables["offres"].loc[mask, "capacite_horizon"] = out.offres.loc[mask, "capacite_horizon"] * m
    return out
