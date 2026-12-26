"""Where `languette --version` and the doctor's version row read the command's version."""

import importlib.metadata

import pytest

from languette import host


def tree(tmp_path, monkeypatch, pyproject=None):
    """The running languette moved to a tree of its own, with `pyproject` beside it."""
    if pyproject is not None:
        (tmp_path / "pyproject.toml").write_text(pyproject)
    monkeypatch.setattr(host, "__file__", str(tmp_path / "languette/host.py"))


def package(monkeypatch, version):
    def answer(name):
        if version is None:
            raise importlib.metadata.PackageNotFoundError(name)
        return version
    monkeypatch.setattr(importlib.metadata, "version", answer)


@pytest.mark.parametrize("pyproject, installed, want", [
    ('[project]\nname = "languette"\nversion = "0.0.7"\n', "0.0.9", "0.0.7"),
    ('[project]\nname = "other"\nversion = "3.1"\n', "0.0.9", "0.0.9"),
    (None, "0.0.9", "0.0.9"),
    (None, None, None),
], ids=["a checkout wins over a package", "another project's tree", "a package alone", "neither"])
def test_command_version(tmp_path, monkeypatch, pyproject, installed, want):
    tree(tmp_path, monkeypatch, pyproject)
    package(monkeypatch, installed)
    assert host.command_version() == want


def test_an_unknown_command_version_is_said_not_guessed(monkeypatch):
    from languette import doctor
    mark, _, text, _ = doctor.version_row({"version": "0.0.7", "scope": "user"}, None)
    assert mark == doctor.WARN and "unknown" in text


def test_a_commit_install_with_no_path_is_not_placed_by_the_cwd(tmp_path, monkeypatch):
    from languette import doctor
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "languette"\nversion = "0.0.1"\n')
    monkeypatch.chdir(tmp_path)
    mark, _, text, _ = doctor.version_row({"version": "cd31356ad5db"}, "0.0.7")
    assert mark == doctor.WARN and "unknown" in text
