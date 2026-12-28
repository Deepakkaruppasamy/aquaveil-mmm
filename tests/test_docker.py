"""Phase 6: the Docker image gets every file that the app reads, and nothing big."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / "Dockerfile").read_text(encoding="utf-8")
COPIED = [src for line in re.findall(r"^COPY (?!--from)(.+)$", DOCKERFILE, re.M) for src in line.split()[:-1]]


def test_copied_files_exist_and_are_let_in():
    allowed = [line[1:] for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines() if line.startswith("!")]
    for src in COPIED:
        assert (ROOT / src).exists(), src
        assert any(src.rstrip("/") == a or src.startswith(a + "/") for a in allowed), f".dockerignore keeps out {src}"


def test_everything_the_app_reads_is_copied():
    main = (ROOT / "api" / "main.py").read_text(encoding="utf-8")
    for name in re.findall(r'RESULTS / "([^"]+)"', main):
        assert f"docs/model/{name}" in COPIED, name
    assert {"api/", "dashboard/", "src/planner/planner.py", "src/planner/response.py", "models/response_aquaveil_india.npz"} <= set(COPIED)


def test_the_dashboard_is_built_in_the_image():
    assert re.search(r"^COPY --from=site /site/out/ dashboard/out/$", DOCKERFILE, re.M)
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert {"dashboard/node_modules", "dashboard/.next", "dashboard/out"} <= set(ignored)           # made in the image, not copied


def test_the_image_stays_small():
    size = sum(f.stat().st_size for src in COPIED for f in ([ROOT / src] if (ROOT / src).is_file() else (ROOT / src).rglob("*")) if f.is_file() and not {"__pycache__", "node_modules", ".next", "out"} & set(f.parts))
    assert size < 5e6                                                       # without the packages


def test_every_package_has_a_fixed_version():
    fixed = {re.split("==", line)[0].lower() for line in (ROOT / "api" / "constraints.txt").read_text().splitlines() if "==" in line}
    wanted = {re.split("[>=]", line)[0].lower() for line in (ROOT / "api" / "requirements.txt").read_text().splitlines() if line and not line.startswith("#")}
    assert wanted <= fixed
