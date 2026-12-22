import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_thin_reports_valid_and_rebound() -> None:
    report_dirs = sorted(
        p for p in ROOT.iterdir() if p.is_dir() and p.name.endswith(".Report")
    )
    assert len(report_dirs) >= 10, f"Expected >= 10 thin reports, found {len(report_dirs)}"

    for rdir in report_dirs:
        pbir_path = rdir / "definition.pbir"
        assert pbir_path.is_file(), f"Missing definition.pbir in {rdir.name}"
        pbir = _load_json(pbir_path)
        conn = (
            pbir.get("datasetReference", {})
            .get("byConnection", {})
            .get("connectionString", "")
        )
        assert "semanticmodelid=" in conn, (
            f"{rdir.name} is not bound via byConnection semanticmodelid."
        )

        for jf in rdir.rglob("*"):
            if jf.is_file() and (jf.suffix in {".json", ".pbir"} or jf.name == ".platform"):
                parsed = _load_json(jf)
                assert isinstance(parsed, dict), f"Invalid JSON object in {jf}"


def test_org_app_and_audience_definitions() -> None:
    org_apps = [p for p in ROOT.iterdir() if p.is_dir() and p.suffix.lower() == ".orgapp"]
    assert len(org_apps) >= 1, "Missing OrgApp item directory."

    app_dir = org_apps[0]
    app_def = _load_json(app_dir / "definition.json")
    elements = app_def.get("elements", [])
    assert any(e.get("elementType") == "overview" for e in elements), "Missing overview element."
    sections = [e for e in elements if e.get("elementType") == "section"]
    assert len(sections) >= 3, "Expected >= 3 navigation sections in OrgApp."

    # Fabric Git layout: <App>.OrgApp/.children/<Audience>.OrgAppAudience/
    children_dir = app_dir / ".children"
    audiences = [
        p
        for p in (children_dir.iterdir() if children_dir.is_dir() else ROOT.rglob("*"))
        if p.is_dir() and p.suffix.lower() == ".orgappaudience"
    ]
    assert len(audiences) >= 1, "Missing OrgAppAudience item directory inside .children/."

    aud_def = _load_json(audiences[0] / "definition.json")
    parent_logical_id = _load_json(app_dir / ".platform")["config"]["logicalId"]
    assert aud_def.get("parentAppId") == parent_logical_id, (
        "OrgAppAudience parentAppId does not match OrgApp logicalId."
    )
    refs = aud_def.get("elementReferences", [])
    assert len(refs) >= 10, f"Expected >= 10 elementReferences, found {len(refs)}"


def test_no_hardcoded_secrets() -> None:
    patterns = [
        re.compile("gh" + r"p_[A-Za-z0-9]{20,}"),
        re.compile("github" + r"_pat_[A-Za-z0-9_]{20,}"),
        re.compile("AK" + r"IA[0-9A-Z]{16}"),
        re.compile("Account" + r"Key=[A-Za-z0-9+/=]{20,}"),
    ]
    exts = {".json", ".pbir", ".py", ".md", ".yml", ".yaml", ".ipynb"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts:
            continue
        if path.suffix not in exts or path == Path(__file__):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pat in patterns:
            assert not pat.search(text), f"Potential secret detected in {path}"
