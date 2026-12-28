"""Tests for ansible_compat.config submodule."""

import copy
import importlib
import subprocess
from pathlib import Path

import pytest
from _pytest.monkeypatch import MonkeyPatch
from packaging.version import Version

from ansible_compat.config import (
    AnsibleConfig,
    ansible_version,
    parse_ansible_version,
)
from ansible_compat.errors import InvalidPrerequisiteError, MissingAnsibleError


def test_config() -> None:
    """Checks that config vars are loaded with their expected type."""
    config = AnsibleConfig()
    assert isinstance(config.ACTION_WARNINGS, bool)
    assert isinstance(config.CACHE_PLUGIN_PREFIX, str)
    assert isinstance(config.CONNECTION_FACTS_MODULES, dict)
    assert config.ANSIBLE_COW_PATH is None
    assert isinstance(config.NETWORK_GROUP_MODULES, list)
    assert isinstance(config.DEFAULT_FORKS, int | type(None))

    # check lowercase and older name aliasing
    assert isinstance(config.collections_paths, list)
    assert isinstance(config.collections_path, list)
    assert config.collections_paths == config.collections_path

    # check if we can access the special data member
    assert config.data["ACTION_WARNINGS"] == config.ACTION_WARNINGS

    with pytest.raises(AttributeError):
        _ = config.THIS_DOES_NOT_EXIST


def test_config_with_dump() -> None:
    """Tests that config can parse given dumps."""
    config = AnsibleConfig(config_dump="ACTION_WARNINGS(default) = True")
    assert config.ACTION_WARNINGS is True


def test_config_without_subprocess(monkeypatch: MonkeyPatch) -> None:
    """Checks that settings are read without starting ansible-config."""

    def refuse(*args: object, **kwargs: object) -> None:
        pytest.fail(f"started a process: {args} {kwargs}")

    monkeypatch.setattr("subprocess.Popen", refuse)
    assert isinstance(AnsibleConfig().ACTION_WARNINGS, bool)


def test_config_from_current_directory(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Checks that ansible.cfg of the current directory is used, also in templates."""
    monkeypatch.delenv("ANSIBLE_CONFIG", raising=False)
    monkeypatch.delenv("ANSIBLE_HOME", raising=False)
    monkeypatch.delenv("ANSIBLE_GALAXY_CACHE_DIR", raising=False)
    for name in ("first", "second"):
        project = tmp_path / name
        project.mkdir(mode=0o755)
        home = project / "home"
        (project / "ansible.cfg").write_text(
            f"[defaults]\nhome = {home}\n",
            encoding="utf-8",
        )
        monkeypatch.chdir(project)
        config = AnsibleConfig()
        assert str(home) == config.ANSIBLE_HOME
        assert str(home / "galaxy_cache") == config.GALAXY_CACHE_DIR


def test_config_leaves_no_temporary_directory(
    monkeypatch: MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Checks that reading the settings leaves nothing in the temporary directory."""
    # ansible-core makes a directory of its own when it is first imported.
    importlib.import_module("ansible.constants")
    monkeypatch.setenv("ANSIBLE_LOCAL_TEMP", str(tmp_path))
    config = AnsibleConfig()
    assert Path(str(config.DEFAULT_LOCAL_TMP)).parent == tmp_path
    assert not list(tmp_path.iterdir())


def test_config_copy() -> None:
    """Checks ability to use copy/deepcopy."""
    config = AnsibleConfig()
    new_config = copy.copy(config)
    assert isinstance(new_config, AnsibleConfig)
    assert new_config is not config
    # deepcopy testing
    new_config = copy.deepcopy(config)
    assert isinstance(new_config, AnsibleConfig)
    assert new_config is not config


def test_parse_ansible_version_fail() -> None:
    """Checks that parse_ansible_version raises an error on invalid input."""
    with pytest.raises(
        InvalidPrerequisiteError,
        match="Unable to parse ansible cli version",
    ):
        parse_ansible_version("foo")


def test_ansible_version_missing(monkeypatch: MonkeyPatch) -> None:
    """Validate ansible_version behavior when ansible is missing."""
    monkeypatch.setattr(
        "subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(  # ruff:ignore[unused-lambda-argument]
            args=[],
            returncode=1,
        ),
    )
    with pytest.raises(
        MissingAnsibleError,
        match=r"Unable to find a working copy of ansible executable.",
    ):
        # bypassing lru cache
        ansible_version.__wrapped__()


def test_ansible_version() -> None:
    """Validate ansible_version behavior."""
    assert ansible_version() >= Version("1.0")


def test_ansible_version_arg() -> None:
    """Validate ansible_version behavior."""
    assert ansible_version("2.0") >= Version("1.0")
