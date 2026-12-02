# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from digitalhub.stores.client.compiler.options import (
    DeleteAllVersionsOptions,
    DeleteOptions,
    ListOptions,
    ReadAllVersionsOptions,
    SearchOptions,
    ShareOptions,
)


def test_list_options_send_only_the_set_filters() -> None:
    options = ListOptions(q="demo", state="READY", labels=["team:a", "env:test"])

    assert options.to_values() == {"q": "demo", "labels": ["team:a", "env:test"], "state": "READY"}


def test_search_options_build_the_solr_filters() -> None:
    options = SearchOptions(query="demo", entity_types=["artifact", "model"], labels=["team:a", "env:test"])

    assert options.to_values() == {
        "q": "demo",
        "fq": [
            "type:(artifact OR model)",
            "metadata.updated:[* TO *]",
            "metadata.labels:(team:a AND env:test)",
        ],
    }


def test_delete_options_send_cascade_as_lowercase_text() -> None:
    assert DeleteOptions().to_values() == {}
    assert DeleteOptions(cascade=True).to_values() == {"cascade": "true"}
    assert DeleteAllVersionsOptions(name="demo", cascade=False).to_values() == {"cascade": "false", "name": "demo"}


def test_read_all_versions_options_ask_for_every_version() -> None:
    assert ReadAllVersionsOptions(name="demo").to_values() == {"versions": "all", "name": "demo"}


def test_share_options_send_the_role_or_the_share_id() -> None:
    assert ShareOptions(user="ana").to_values() == {"user": "ana"}
    assert ShareOptions(user="ana", role="editor").to_values() == {"user": "ana", "role": "editor"}
    assert ShareOptions(user="ana", unshare=True, share_id="s1", role="editor").to_values() == {
        "user": "ana",
        "id": "s1",
    }
