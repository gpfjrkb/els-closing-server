import sys
from pathlib import Path


def test_python_version() -> None:
    assert sys.version_info >= (3, 14)


def test_repo_layout() -> None:
    root = Path(__file__).resolve().parents[2]
    assert (root / "pyproject.toml").is_file()
    assert (root / "AGENTS.md").is_file()
    assert (root / "src" / "els_server" / "__init__.py").is_file()
