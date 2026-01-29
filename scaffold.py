from pathlib import Path

ROOT = Path("eco_loop_orquesta")

DIRS = [
    "docs",
    "schemas",
    "src/ecoloop_orchestra/core/evidence",
    "src/ecoloop_orchestra/report/exporters",
    "src/ecoloop_orchestra/tools",
    "src/ecoloop_orchestra/data",
    "apps/api/routers",
    "apps/gui",
    "scripts",
    "tests",
]

FILES = [
    "README.md",
    "MANUAL_USO.md",
    "requirements.txt",
    "pyproject.toml",
    ".env.example",

    "docs/ARCHITECTURE.md",
    "docs/AGENT_MANUAL.md",
    "docs/INTERFACE_CONTRACT.md",
    "docs/REPORT_TEMPLATE.md",
    "docs/DATA_SOURCES_POLICY.md",

    "schemas/agent_message.schema.json",
    "schemas/blackbox_event.schema.json",
    "schemas/task.schema.json",
    "schemas/report_request.schema.json",
    "schemas/citation.schema.json",
    "schemas/artifact.schema.json",

    "src/ecoloop_orchestra/__init__.py",
    "src/ecoloop_orchestra/core/types.py",
    "src/ecoloop_orchestra/core/orchestrator.py",
    "src/ecoloop_orchestra/core/prompts.py",
    "src/ecoloop_orchestra/core/qa_gate.py",
    "src/ecoloop_orchestra/core/blackbox.py",
    "src/ecoloop_orchestra/core/evidence/__init__.py",
    "src/ecoloop_orchestra/core/evidence/evidence_manager.py",
    "src/ecoloop_orchestra/core/evidence/claim_extractor.py",

    "src/ecoloop_orchestra/report/__init__.py",
    "src/ecoloop_orchestra/report/composer.py",
    "src/ecoloop_orchestra/report/templates.py",
    "src/ecoloop_orchestra/report/exporters/docx_exporter.py",
    "src/ecoloop_orchestra/report/exporters/pdf_exporter.py",

    "src/ecoloop_orchestra/tools/__init__.py",
    "src/ecoloop_orchestra/tools/tool_registry.py",
    "src/ecoloop_orchestra/tools/web_search.py",
    "src/ecoloop_orchestra/tools/calculators.py",
    "src/ecoloop_orchestra/tools/file_artifacts.py",

    "src/ecoloop_orchestra/data/__init__.py",
    "src/ecoloop_orchestra/data/repo_interface.py",
    "src/ecoloop_orchestra/data/repo_memory.py",

    "apps/api/main.py",
    "apps/api/routers/health.py",
    "apps/api/routers/projects.py",
    "apps/api/routers/tasks.py",
    "apps/api/routers/bitacora.py",
    "apps/api/routers/orchestrate.py",
    "apps/api/routers/reports.py",

    "apps/gui/app_streamlit.py",

    "scripts/import_legacy_csv.py",
    "scripts/init_db.py",

    "tests/test_orchestrator.py",
    "tests/test_report_composer.py",
]

def ensure_file(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("", encoding="utf-8")

def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    for d in DIRS:
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    for f in FILES:
        ensure_file(ROOT / f)
    print(f"OK: scaffold creado en {ROOT.resolve()}")

if __name__ == "__main__":
    main()

