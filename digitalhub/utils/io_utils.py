# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path

import yaml

##############################
# Writers
##############################


def write_yaml(filepath: str | Path, obj: dict | list[dict]) -> None:
    """
    Write a dict, or a list of dicts as separate documents, to a YAML file.
    """
    with open(filepath, "w", encoding="utf-8") as out_file:
        if isinstance(obj, list):
            yaml.dump_all(obj, out_file, sort_keys=False, default_flow_style=False)
        else:
            yaml.dump(obj, out_file, sort_keys=False)


def write_text(filepath: Path, text: str) -> None:
    """
    Write text to a file.
    """
    filepath.write_text(text, encoding="utf-8")


##############################
# Readers
##############################


class NoDatesSafeLoader(yaml.SafeLoader):
    """
    Safe loader that reads timestamps as strings, because entities are later serialized as JSON.
    """


# A filtered copy, so SafeLoader keeps its own resolvers.
NoDatesSafeLoader.yaml_implicit_resolvers = {
    first_letter: [(tag, regexp) for tag, regexp in mappings if tag != "tag:yaml.org,2002:timestamp"]
    for first_letter, mappings in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def read_yaml(filepath: str | Path) -> dict:
    """
    Read a YAML file with a single document.
    """
    with open(filepath, "r", encoding="utf-8") as in_file:
        return yaml.load(in_file, Loader=NoDatesSafeLoader)


def read_yaml_documents(filepath: str | Path) -> list[dict]:
    """
    Read a YAML file with one or more documents.
    """
    with open(filepath, "r", encoding="utf-8") as in_file:
        return list(yaml.load_all(in_file, Loader=NoDatesSafeLoader))


def read_text(filepath: str | Path) -> str:
    """
    Read a file and return its text content.
    """
    return Path(filepath).read_text(encoding="utf-8")
