import pytest
import yaml

from digitalhub.utils.io_utils import read_yaml, read_yaml_documents


def test_read_yaml_reads_one_document(tmp_path) -> None:
    path = tmp_path / "entity.yaml"
    path.write_text("kind: artifact\ncreated: 2026-01-01\n")

    assert read_yaml(path) == {"kind": "artifact", "created": "2026-01-01"}


def test_read_yaml_rejects_more_documents(tmp_path) -> None:
    path = tmp_path / "function.yaml"
    path.write_text("kind: function\n---\nkind: task\n")

    with pytest.raises(yaml.composer.ComposerError):
        read_yaml(path)


@pytest.mark.parametrize(
    ("text", "documents"),
    [
        ("kind: function\n", [{"kind": "function"}]),
        ("kind: function\n---\nkind: task\n", [{"kind": "function"}, {"kind": "task"}]),
    ],
)
def test_read_yaml_documents_reads_every_document(tmp_path, text: str, documents: list[dict]) -> None:
    path = tmp_path / "function.yaml"
    path.write_text(text)

    assert read_yaml_documents(path) == documents
