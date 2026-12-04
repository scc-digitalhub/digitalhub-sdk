# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import pytest

from digitalhub.stores.client.paths import (
    PAGE_SIZE,
    PAGE_SORT,
    PAGE_START,
    base_path,
    context_path,
    list_params,
    search_params,
    search_path,
)


def test_paths_of_the_core_api() -> None:
    assert base_path("project") == "/api/v1/projects"
    assert base_path("project", "demo") == "/api/v1/projects/demo"
    assert context_path("demo", "artifact") == "/api/v1/-/demo/artifacts"
    assert context_path("demo", "artifact", "a1") == "/api/v1/-/demo/artifacts/a1"
    assert search_path("demo") == "/api/v1/-/demo/solr/search/item"


def test_list_params_send_only_the_set_filters() -> None:
    params = list_params(q="demo", state="READY", labels=["team:a", "env:test"])

    assert params == {"q": "demo", "labels": ["team:a", "env:test"], "state": "READY"}


def test_list_params_reject_unknown_filters() -> None:
    with pytest.raises(TypeError):
        list_params(unknown="value")


def test_search_params_build_the_solr_filters_and_the_first_page() -> None:
    params = search_params(query="demo", entity_types=["artifact", "model"], labels=["team:a", "env:test"])

    assert params == {
        "q": "demo",
        "fq": [
            "type:(artifact OR model)",
            "metadata.updated:[* TO *]",
            "metadata.labels:(team:a AND env:test)",
        ],
        "page": PAGE_START,
        "size": PAGE_SIZE,
        "sort": PAGE_SORT,
    }


def test_search_params_reject_unknown_filters() -> None:
    with pytest.raises(TypeError):
        search_params(unknown="value")
