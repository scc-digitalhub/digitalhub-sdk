# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field

from digitalhub.entities._base._base.section import SectionModel

RESOURCE_REGEX = r"[\d]+|^([0-9])+([a-zA-Z])+$"


class VolumeType(Enum):
    """Volume type."""

    PERSISTENT_VOLUME_CLAIM = "persistent_volume_claim"
    EMPTY_DIR = "empty_dir"
    EPHEMERAL = "ephemeral"
    SHARED_VOLUME = "shared_volume"
    IMAGE = "image"
    WORKFLOW_VOLUME = "workflow_volume"


class Volume(SectionModel):
    """Volume model; ``spec`` holds the options of the volume type, such as ``size``."""

    volume_type: VolumeType
    name: str
    mount_path: str
    spec: dict[str, str] | None = None


class Resource(SectionModel):
    """Resource model."""

    cpu: Annotated[str, Field(pattern=RESOURCE_REGEX)] | int | None = None
    mem: Annotated[str, Field(pattern=RESOURCE_REGEX)] | int | None = None
    gpu: Annotated[str, Field(pattern=RESOURCE_REGEX)] | int | None = None
    disk: Annotated[str, Field(pattern=RESOURCE_REGEX)] | int | None = None


class Env(SectionModel):
    """Environment variable model."""

    name: str
    value: str


class K8s(BaseModel):
    """Kubernetes execution model shared by Task and Run specs."""

    volumes: list[Volume] | None = None
    resources: Resource | None = None
    envs: list[Env] | None = None
    secrets: list[str] | None = None
    profile: str | None = None


class AppProtocol(Enum):
    """Application protocol of a port."""

    HTTP = "http"
    WWW = "www"
    OPENINFERENCE_V2 = "openinference_v2"
    OPENAI = "openai"


class CorePort(SectionModel):
    """Port mapper model."""

    port: int
    target_port: int
    app_protocol: AppProtocol | None = None


class CoreServiceType(Enum):
    """Core service type."""

    EXTERNAL_NAME = "ExternalName"
    CLUSTER_IP = "ClusterIP"
    NODE_PORT = "NodePort"
    LOAD_BALANCER = "LoadBalancer"


class CorePullPolicy(Enum):
    """Core image pull policy."""

    ALWAYS = "Always"
    IF_NOT_PRESENT = "IfNotPresent"
    NEVER = "Never"
