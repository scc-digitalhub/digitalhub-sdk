# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from types import SimpleNamespace

import pytest

import digitalhub.runtimes._base as runtime_module
from digitalhub.runtimes._base import Runtime


def test_execute_returns_the_function_result() -> None:
    assert Runtime._execute(lambda a, b=0: a + b, 1, b=2) == 3


def test_execute_names_the_error_of_the_function() -> None:
    # The message is stored in the run status: it used to be only
    # "Something got wrong during function execution."
    def handler() -> None:
        raise ValueError("column 'age' is missing")

    with pytest.raises(RuntimeError, match="ValueError: column 'age' is missing") as error:
        Runtime._execute(handler)

    assert isinstance(error.value.__cause__, ValueError)


def test_working_dir_is_created_in_the_root_of_the_project_context(tmp_path, monkeypatch) -> None:
    get_context = lambda project: SimpleNamespace(root=tmp_path / project)
    monkeypatch.setattr(runtime_module, "get_context", get_context)
    runtime = object.__new__(type("LocalRuntime", (Runtime,), {"run": lambda self, run: {}}))
    runtime.project = "project"

    path = runtime._working_dir("runtime_local")

    assert path == tmp_path / "project" / "runtime_local"
    assert path.is_dir()
    assert runtime._working_dir("runtime_local") == path
