# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from enum import Enum


class ExecutableActions(Enum):
    """
    Actions shared by the runtimes, for the executables that implement them.
    """

    BUILD = "build"
    JOB = "job"
    SERVE = "serve"
