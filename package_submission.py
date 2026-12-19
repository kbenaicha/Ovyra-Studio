"""Crée une archive locale de rendu à partir d'une liste explicite. Aucun envoi."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256
from dotenv import dotenv_values
import json
import re

ROOT = Path(__file__).resolve().parent
PROJECT = """.gitignore .gitattributes .env.example .streamlit/config.toml README.md SOURCES.md
app.py ui.py audit.py catalog.py engine.py eval.py freeze_tests.py lab.py
metrics.py package_submission.py prepare.py responses.py retrieval_check.py test_api.py verify_results.py
requirements.txt requirements-experiment.txt
assets/theme.css assets/ovyra.webp assets/lotus.svg assets/explorer.svg assets/meal.svg assets/compare.svg
data/products.json data/guidelines.json data/mode.txt data/manifest.json
tests/test_audit.py tests/test_engine.py tests/test_eval.py tests/test_metrics.py tests/test_tools.py tests/test_ui.py
evaluation/freeze.json evaluation/protocol.json evaluation/test_cases.json evaluation/README.md evaluation/results.csv
evaluation/audit.json evaluation/rubric.md evaluation/analyse_erreurs.md
evaluation/pilot/engine-change.patch evaluation/pilot/protocol.json
evaluation/strict/verification.json evaluation/strict/retrieval_check.json evaluation/strict/retrieval_check.csv
evaluation/strict/assisted/README.md evaluation/strict/assisted/results.sha256
output/script-video.md output/pdf/Ovyra-Studio-etude.pdf output/Ovyra-Studio-etude.docx""".split()
EXPORTS = """annotations.csv summary.csv summary.json scores.csv comparison.csv comparison.svg by_category.csv error_analysis.csv""".split()


def members():
    yield from PROJECT
    for series in ("historical", "pilot", "strict", "strict/assisted"):
        prefix = "evaluation/" + series + "/"
        if series != "strict/assisted":
            yield prefix + "usage.json"
        for name in EXPORTS:
            yield prefix + name
        if series.startswith("strict"):
            yield prefix + "targets.json"
        if series in ("pilot", "strict"):
            yield prefix + "run.json"
            yield prefix + "results.csv"
            if (ROOT / prefix / "errors.csv").exists():
                yield prefix + "errors.csv"


def pack():
    target = ROOT / "output/Ovyra-Studio.zip"
    tmp = target.with_suffix(".tmp")
    secret = (dotenv_values(ROOT / ".env").get("OPENAI_API_KEY") or "").encode()
    if (ROOT / ".env.example").read_text().strip() != "OPENAI_API_KEY=":
        raise SystemExit("Exemple de configuration non vide")
    protocol = json.loads((ROOT / "evaluation/protocol.json").read_text())
    checks = {**protocol["sha256"], **protocol["corpus"]}
    checks["evaluation/strict/results.csv"] = (
        (ROOT / "evaluation/strict/assisted/results.sha256").read_text().strip()
    )
    for p, digest in checks.items():
        if sha256((ROOT / p).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Écart avec la série de référence pour {p}")
    files = list(members())
    missing = [name for name in files if not (ROOT / name).is_file()]
    if missing:
        raise SystemExit("Fichiers manquants dans le rendu — " + ", ".join(missing))
    with ZipFile(tmp, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
        for name in files:
            path = ROOT / name
            if path.resolve() != path:
                raise SystemExit("Lien externe refusé")
            data = path.read_bytes()
            if (secret and secret in data) or re.search(
                rb"sk-(?:proj-)?[A-Za-z0-9_-]{30,}", data
            ):
                raise SystemExit("Contenu sensible détecté, export interrompu")
            z.writestr("Ovyra-Studio/" + name, data)
    with ZipFile(tmp) as z:
        if z.testzip() is not None:
            raise SystemExit("Archive non valide")
        print(len(z.namelist()), "fichiers vérifiés")
    tmp.replace(target)
    print(target.name, target.stat().st_size, "octets")


if __name__ == "__main__":
    pack()
