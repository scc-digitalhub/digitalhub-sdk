# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from digitalhub.entities._commons.enums import EntityTypes
from digitalhub.entities._mixin.versioned.builder import VersionedBuilder
from digitalhub.entities.secret._base.entity import Secret


class SecretBuilder(VersionedBuilder[Secret]):
    """
    Secret builder.
    """

    ENTITY_TYPE = EntityTypes.SECRET.value

    def build(self, kind: str, project: str, name: str, **kwargs) -> Secret:
        """
        Create a new secret, stored in Kubernetes under its name.
        """
        return super().build(kind, project, name, path=f"secret://{name}", provider="kubernetes", **kwargs)
