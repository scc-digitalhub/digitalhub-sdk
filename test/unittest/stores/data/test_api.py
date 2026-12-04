# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock

import digitalhub.stores.data.api as data_api
from digitalhub.entities.project._base.spec import ProjectSpec
from digitalhub.stores.client.common.enums import ConfigurationVars


def _identity(monkeypatch, values: dict) -> Mock:
    identity = Mock()
    identity.get_credentials_and_config.return_value = values
    monkeypatch.setattr(data_api, "get_session", Mock(return_value=Mock(identity=Mock(return_value=identity))))
    return identity


def test_default_store_uri_prefers_project_config(monkeypatch) -> None:
    var = ConfigurationVars.DEFAULT_FILES_STORE.value
    key = var.lower().replace("dhcore_", "")
    identity = _identity(monkeypatch, {})

    assert data_api.get_default_store_uri({key: "s3://project-store"}) == "s3://project-store"
    identity.get_credentials_and_config.assert_not_called()


def test_default_store_uri_reads_the_config_of_a_project_spec() -> None:
    # The spec turned a non-empty config into a ProfileConfig, which has no get().
    spec = ProjectSpec.from_dict({"config": {"default_files_store": "s3://project-store"}})

    assert spec.config == {"default_files_store": "s3://project-store"}
    assert data_api.get_default_store_uri(spec.config) == "s3://project-store"


def test_default_store_uri_falls_back_to_the_identity_config(monkeypatch) -> None:
    var = ConfigurationVars.DEFAULT_FILES_STORE.value
    identity = _identity(monkeypatch, {var: "s3://client-store"})

    assert data_api.get_default_store_uri({}) == "s3://client-store"
    identity.get_credentials_and_config.assert_called_once_with()
