# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from project_shortcuts import STUB, render


def test_the_types_of_the_project_shortcuts_are_up_to_date() -> None:
    # The project binds its shortcuts at runtime: editors read their types from the stub.
    assert STUB.read_text() == render(), "Regenerate it: python test/_digitalhub_test_helpers/project_shortcuts.py"
