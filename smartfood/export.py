"""Exportation des résultats (Excel, JSON) et base de données commune SQLite."""
from __future__ import annotations

import io
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parents[1] / "results" / "smartfood.db"


def result_tables(r: dict) -> dict[str, pd.DataFrame]:
    t = {"kpi": pd.DataFrame([r["kpi"]]).T.reset_index().set_axis(["indicateur", "valeur"], axis=1)}
    t["m1_entrepots"] = r["m1"]["entrepots"]
    t["m1_affectation"] = r["m1"]["affectation"]
    t["m2_flux"] = r["m2"]["flux"]
    t["m2_cout_rendu"] = r["m2"]["cout_rendu"]
    t["m2_duals"] = r["m2"]["duals_capacite"]
    t["m3_plan"] = r["m3"]["plan"]
    t["m4_quantites"] = r["m4"]["quantites"]
    t["m4_tournees"] = r["m4"]["routes"]
    return t


def to_excel(r: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in result_tables(r).items():
            df.astype({c: str for c in df.columns if df[c].dtype == object}).to_excel(xw, sheet_name=name[:31], index=False)
    return buf.getvalue()


def to_json(r: dict) -> str:
    return json.dumps({k: json.loads(v.to_json(orient="records", force_ascii=False))
                       for k, v in result_tables(r).items()}, ensure_ascii=False, indent=1)


def save_sqlite(r: dict, name: str, db_path: Path = DB_PATH) -> int:
    """Enregistre un run dans la base commune ; retourne l'identifiant du run.

    Chaque module lit ses entrées dans les tables écrites par le module amont
    (entrepôts/affectations -> flux/coûts rendus -> plan -> tournées)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as con:
        con.execute("CREATE TABLE IF NOT EXISTS runs (run_id INTEGER PRIMARY KEY, scenario TEXT, date TEXT, "
                    "parametres TEXT, cout_total REAL, taux_service REAL)")
        cur = con.execute("INSERT INTO runs (scenario, date, parametres, cout_total, taux_service) VALUES (?,?,?,?,?)",
                          (name, datetime.now().isoformat(timespec="seconds"),
                           json.dumps(r["scenario"], ensure_ascii=False),
                           r["kpi"]["Coût logistique total"], r["kpi"]["Taux de service"]))
        run_id = cur.lastrowid
        for t, df in result_tables(r).items():
            df = df.copy()
            for c in df.columns:
                if df[c].dtype == object:
                    df[c] = df[c].astype(str)
            df.insert(0, "run_id", run_id)
            df.to_sql(t, con, if_exists="append", index=False)
    return run_id


def list_runs(db_path: Path = DB_PATH) -> pd.DataFrame:
    if not db_path.exists():
        return pd.DataFrame()
    with sqlite3.connect(db_path) as con:
        try:
            return pd.read_sql("SELECT * FROM runs ORDER BY run_id DESC", con)
        except Exception:
            return pd.DataFrame()
