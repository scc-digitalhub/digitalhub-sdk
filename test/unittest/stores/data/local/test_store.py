from pathlib import Path
from unittest.mock import Mock

import pytest

import digitalhub.stores.data.local.store as local_store_module
from digitalhub.stores.data.local.store import LocalStore
from digitalhub.utils.exceptions import StoreError


def test_read_df_directory_infers_extension_per_regular_file(monkeypatch, tmp_path) -> None:
    directory = tmp_path / "data"
    directory.mkdir()
    (directory / "table.csv").write_text("csv")
    (directory / "table.json").write_text("json")
    (directory / ".hidden.csv").write_text("hidden")
    (directory / "subdirectory").mkdir()

    store = object.__new__(LocalStore)
    reader = Mock()
    reader.read_df.side_effect = ["csv-frame", "json-frame"]
    reader.concat_dfs.return_value = "combined"
    monkeypatch.setattr(local_store_module, "get_reader_by_engine", Mock(return_value=reader))

    assert store.read_df(str(directory)) == "combined"

    read_calls = {Path(call.args[0]).name: call.args[1] for call in reader.read_df.call_args_list}
    assert read_calls == {"table.csv": "csv", "table.json": "json"}
    reader.concat_dfs.assert_called_once_with(["csv-frame", "json-frame"])


def test_read_df_infers_extension_per_source_in_list(monkeypatch, tmp_path) -> None:
    csv_path = tmp_path / "table.csv"
    json_path = tmp_path / "table.json"
    csv_path.write_text("csv")
    json_path.write_text("json")

    store = object.__new__(LocalStore)
    reader = Mock()
    reader.read_df.side_effect = ["csv-frame", "json-frame"]
    reader.concat_dfs.return_value = "combined"
    monkeypatch.setattr(local_store_module, "get_reader_by_engine", Mock(return_value=reader))

    assert store.read_df([str(csv_path), str(json_path)]) == "combined"

    assert [call.args[1] for call in reader.read_df.call_args_list] == ["csv", "json"]


def test_read_df_empty_directory_raises_store_error(monkeypatch, tmp_path) -> None:
    store = object.__new__(LocalStore)
    reader = Mock()
    monkeypatch.setattr(local_store_module, "get_reader_by_engine", Mock(return_value=reader))
    directory = tmp_path / "empty"
    directory.mkdir()

    with pytest.raises(StoreError, match="No readable data files found"):
        store.read_df(str(directory))

    reader.concat_dfs.assert_not_called()


def test_get_file_info_leaves_out_files_whose_metadata_cannot_be_read(tmp_path) -> None:
    file = tmp_path / "a.csv"
    file.write_text("data")

    infos = LocalStore().get_file_info(
        str(tmp_path), [(str(file), "a.csv"), (str(tmp_path / "missing.csv"), "missing.csv")]
    )

    assert [info["path"] for info in infos] == ["a.csv"]
