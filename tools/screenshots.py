"""Captures d'écran de l'interface pour le rapport (nécessite l'app lancée sur :8501)."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "rapport" / "figures"
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"


def wait_idle(page, t=1500):
    page.wait_for_timeout(500)
    try:
        page.wait_for_selector('[data-testid="stStatusWidget"]', state="detached", timeout=120000)
    except Exception:
        pass
    page.wait_for_timeout(t)


def nav(page, label):
    page.locator('[data-testid="stSidebar"] label').filter(has_text=label).first.click()
    wait_idle(page)


with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1500, "height": 950}, device_scale_factor=1.5)
    page.goto(URL)
    page.wait_for_selector("text=SmartFood", timeout=60000)
    wait_idle(page, 3000)
    page.screenshot(path=OUT / "ui_donnees.png")

    nav(page, "Optimisation")
    page.get_by_role("button", name="Lancer l'optimisation").click()
    page.wait_for_selector("text=résolu en", timeout=180000)
    wait_idle(page, 2000)
    page.set_viewport_size({"width": 1500, "height": 1250})
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "ui_optimisation.png")
    page.set_viewport_size({"width": 1500, "height": 950})

    nav(page, "Résultats")
    wait_idle(page, 3000)
    page.set_viewport_size({"width": 1500, "height": 1300})
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "ui_resultats_carte.png")
    page.set_viewport_size({"width": 1500, "height": 950})
    for tab, fname in [("M1", "ui_m1.png"), ("M2", "ui_m2.png"), ("M3", "ui_m3.png"), ("M4", "ui_m4.png")]:
        page.get_by_role("tab").filter(has_text=tab).click()
        wait_idle(page, 2500)
        page.screenshot(path=OUT / fname)

    nav(page, "Comparaison")
    page.get_by_role("button", name="Calculer les 6").click()
    page.wait_for_selector("text=Terminé", timeout=600000)
    wait_idle(page, 4000)
    page.screenshot(path=OUT / "ui_comparaison.png")
    nav(page, "Export")
    wait_idle(page, 1500)
    page.get_by_role("button", name="Enregistrer dans la base").click()
    wait_idle(page, 2000)
    page.screenshot(path=OUT / "ui_export.png")
    b.close()
print("captures écrites dans", OUT)
