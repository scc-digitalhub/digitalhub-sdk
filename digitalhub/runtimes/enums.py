# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from enum import Enum


class RuntimeEnvVar(Enum):
    """
    Environment variables set for the execution: the project name and the run id.
    """

    PROJECT = "PROJECT_NAME"
    RUN_ID = "RUN_ID"
