# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import digitalhub.entities._mixin.material.files as material_files
import digitalhub.entities._mixin.material.utils as material_utils
import digitalhub.entities._processors.context.crud as context_crud
import digitalhub.entities._processors.context.material as context_material
import digitalhub.entities.dataitem.table.processor as table_processor
from digitalhub.entities._mixin.material.mixin import MaterialMixin
from digitalhub.entities._processors.context.crud import ContextEntityCRUDProcessor
from digitalhub.entities._processors.context.material import ContextEntityMaterialProcessor
from digitalhub.factory.entity import entity_factory
from digitalhub.stores.data.sql.store import SqlStore
from digitalhub.utils.exceptions import BackendError, EntityError, EntityErrorFileNotFound


class MaterialEntityForTest(MaterialMixin):
    ENTITY_TYPE = "artifact"

    def __init__(self) -> None:
        self.project = "my-project"
        self.id = "entity-id"
        self.status = SimpleNamespace(files=None)
        self.update = Mock()


def _context(monkeypatch, files_info: list[dict] | None = None) -> SimpleNamespace:
    """Fake project context of the material processor, whose files API lists ``files_info``."""
    context = SimpleNamespace(name="my-project", root=Path("/context"), client=Mock())
    context.client.list.return_value = files_info
    monkeypatch.setattr(context_material, "get_context", Mock(return_value=context))
    monkeypatch.setattr(context_material, "resolve_client", Mock(return_value=context.client))
    return context


def _patch_entity(entity, payload: dict):
    """Fake Core PATCH: count it and merge the status of ``payload`` into ``entity``."""
    entity.update()
    for key, value in payload.get("status", {}).items():
        setattr(entity.status, key, value)
    return entity


def _configure_material_upload(monkeypatch, store) -> None:
    monkeypatch.setattr(context_material, "get_store", Mock(return_value=store))
    monkeypatch.setattr(ContextEntityCRUDProcessor, "patch_context_entity", staticmethod(_patch_entity))


def test_init_extensions_defaults_to_empty_list() -> None:
    entity = MaterialEntityForTest()

    entity._init_extensions()

    assert entity.extensions == []


def test_as_file_downloads_to_store_temp_directory_and_cleans_up(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    download_dirs = []

    def download(_src, dst):
        download_dirs.append(dst)
        return str(dst)

    store.download.side_effect = download
    monkeypatch.setattr(context_material, "get_store", Mock(return_value=store))

    with entity.as_file() as result:
        assert result == str(download_dirs[0])
        assert download_dirs[0].is_dir()

    assert not download_dirs[0].exists()
    store.download.assert_called_once_with("store://material", dst=download_dirs[0])


@pytest.mark.parametrize(
    ("destination", "expected_destination"),
    [(None, Path("/context/artifact")), ("/tmp/download", Path("/tmp/download"))],
)
def test_download_uses_context_or_explicit_destination(
    destination: str | None,
    expected_destination: Path,
    monkeypatch,
) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    store.download.return_value = "/downloaded"
    monkeypatch.setattr(context_material, "get_store", Mock(return_value=store))
    monkeypatch.setattr(
        context_material,
        "get_context",
        Mock(return_value=SimpleNamespace(root=Path("/context"))),
    )

    result = entity.download(destination=destination, overwrite=True)

    assert result == "/downloaded"
    store.download.assert_called_once_with(
        "store://material",
        expected_destination,
        overwrite=True,
    )


def test_upload_sets_ready_state_and_logs_file_info(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    store.upload.return_value = ["file.txt"]
    store.get_file_info.return_value = [{"path": "file.txt"}]
    _configure_material_upload(monkeypatch, store)

    entity.upload("/source", keep_dir_structure=True)

    assert entity.status.state == "READY"
    assert entity.status.message is None
    assert entity.status.files == [{"path": "file.txt"}]
    assert entity.update.call_count == 2
    entity.update.assert_any_call()
    store.upload.assert_called_once_with(
        "/source",
        "store://material",
        keep_dir_structure=True,
    )
    store.get_file_info.assert_called_once_with("store://material", ["file.txt"])


def test_upload_stores_large_file_metadata_in_backend(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    files_info = [{"path": f"file-{index}"} for index in range(101)]
    store = Mock()
    store.upload.return_value = [file_info["path"] for file_info in files_info]
    store.get_file_info.return_value = files_info
    _configure_material_upload(monkeypatch, store)
    context = _context(monkeypatch)

    entity.upload("/source")

    assert entity.status.state == "READY"
    assert entity.status.files == []
    context.client.put.assert_called_once_with(
        "/api/v1/-/my-project/artifacts/entity-id/files/info", payload=files_info
    )


def test_upload_converts_missing_source_to_entity_error(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    store.upload.side_effect = FileNotFoundError("missing.txt")
    _configure_material_upload(monkeypatch, store)

    with pytest.raises(EntityErrorFileNotFound, match="missing.txt"):
        entity.upload("/missing")

    assert entity.status.state == "ERROR"
    assert "Please verify" in entity.status.message
    assert entity.update.call_count == 2


def test_upload_converts_store_errors_to_entity_error(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    store.upload.side_effect = ValueError("invalid source")
    _configure_material_upload(monkeypatch, store)

    with pytest.raises(EntityError, match="invalid source"):
        entity.upload("/source")

    assert entity.status.state == "ERROR"
    assert entity.status.message == "Upload failed: invalid source"
    assert entity.update.call_count == 2


def test_upload_converts_unexpected_errors_and_persists_error_state(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    store.upload.side_effect = RuntimeError("unexpected storage failure")
    _configure_material_upload(monkeypatch, store)

    with pytest.raises(EntityError, match="unexpected storage failure") as error:
        entity.upload("/source")

    assert isinstance(error.value.__cause__, RuntimeError)
    assert entity.status.state == "ERROR"
    assert entity.status.message == "Upload failed: unexpected storage failure"
    assert entity.update.call_count == 2


def test_upload_surfaces_error_status_persistence_failure(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    store = Mock()
    store.upload.side_effect = RuntimeError("unexpected storage failure")
    _configure_material_upload(monkeypatch, store)

    def fail_error_status_patch(upload_entity, payload: dict):
        if payload["status"]["state"] == "ERROR":
            upload_entity.update()
            raise OSError("status update failed")
        return _patch_entity(upload_entity, payload)

    monkeypatch.setattr(ContextEntityCRUDProcessor, "patch_context_entity", staticmethod(fail_error_status_patch))

    with pytest.raises(EntityError, match="failed to persist ERROR status: status update failed") as error:
        entity.upload("/source")

    assert isinstance(error.value.__cause__, OSError)
    assert entity.status.state == "ERROR"
    assert "unexpected storage failure" in entity.status.message
    assert entity.update.call_count == 2


def test_upload_delegates_to_material_processor(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    upload_material = Mock()
    monkeypatch.setattr(
        ContextEntityMaterialProcessor,
        "upload_material",
        upload_material,
    )

    entity.upload("/source", keep_dir_structure=True)

    upload_material.assert_called_once_with(
        entity,
        "/source",
        keep_dir_structure=True,
    )


def test_track_upload_runs_the_upload_between_uploading_and_ready() -> None:
    processor = context_material.ContextEntityMaterialProcessor(Mock())
    entity = SimpleNamespace(status=SimpleNamespace(state=None, message="old", files=None))
    steps = []
    processor.crud_processor.patch_context_entity.side_effect = lambda obj, payload: steps.append(payload["status"])

    result = processor.track_upload(entity, lambda: steps.append("upload") or "written")

    assert steps == [{"state": "UPLOADING"}, "upload", {"state": "READY", "message": None, "files": None}]
    assert result == "written"


def test_files_reads_backend_info_and_falls_back_to_status(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="store://material")
    entity.status.files = [{"path": "status.txt"}]
    context = _context(monkeypatch, [{"path": "backend.txt"}])

    backend_files = entity.files
    assert backend_files[0].path == "backend.txt"
    assert backend_files[0].name is None
    assert entity.status.files == [{"path": "status.txt"}]
    context.client.list.assert_called_once_with("/api/v1/-/my-project/artifacts/entity-id/files/info")

    context.client.list.reset_mock()
    context.client.list.side_effect = BackendError("backend unavailable")

    status_files = entity.files
    assert status_files[0].path == "status.txt"
    assert entity.status.files == [{"path": "status.txt"}]


@pytest.mark.parametrize(
    ("material_path", "file_path", "expected_source"),
    [
        ("s3://bucket/material", "nested/file.txt", "s3://bucket/material"),
        (
            "s3://bucket/material/",
            "nested/file.txt",
            "s3://bucket/material/nested/file.txt",
        ),
        (
            "s3://bucket/artifact/untitled/id/Untitled.ipynb",
            "Untitled.ipynb",
            "s3://bucket/artifact/untitled/id/Untitled.ipynb",
        ),
    ],
)
@pytest.mark.parametrize(
    ("destination", "expected_destination"),
    [(None, Path("/context/artifact")), ("/tmp/download", Path("/tmp/download"))],
)
def test_material_file_download_uses_material_path_and_destination(
    material_path: str,
    file_path: str,
    expected_source: str,
    destination: str | None,
    expected_destination: Path,
    monkeypatch,
) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path=material_path)
    entity.status.files = [{"path": "status.txt"}]
    _context(monkeypatch, [{"path": file_path}])
    store = Mock()
    store.download.return_value = "/downloaded/file.txt"
    get_store = Mock(return_value=store)
    monkeypatch.setattr(material_files, "get_store", get_store)

    result = entity.files[0].download(destination=destination, overwrite=True)

    assert result == "/downloaded/file.txt"
    get_store.assert_called_once_with(material_path, entity.project)
    store.download.assert_called_once_with(
        expected_source,
        expected_destination,
        overwrite=True,
    )


def test_material_file_as_file_downloads_and_cleans_up(monkeypatch) -> None:
    entity = MaterialEntityForTest()
    entity.spec = SimpleNamespace(path="s3://bucket/material/")
    entity.status.files = [{"path": "status.txt"}]
    _context(monkeypatch, [{"path": "nested/file.txt"}])
    store = Mock()
    download_dirs = []

    def download(_src, dst):
        download_dirs.append(dst)
        return str(dst / "file.txt")

    store.download.side_effect = download
    get_store = Mock(return_value=store)
    monkeypatch.setattr(material_files, "get_store", get_store)

    with entity.files[0].as_file() as result:
        assert result == str(download_dirs[0] / "file.txt")
        assert download_dirs[0].is_dir()

    assert not download_dirs[0].exists()
    get_store.assert_called_once_with("s3://bucket/material/", entity.project)
    store.download.assert_called_once_with(
        "s3://bucket/material/nested/file.txt",
        dst=download_dirs[0],
    )


def test_material_file_repr_shows_non_none_metadata_as_dict() -> None:
    file = material_files.MaterialFile(
        path="trick.txt",
        name="trick.txt",
        content_type="text/plain",
        size=643,
        hash=None,
        last_modified=None,
        material_path="s3://bucket/material/",
        context_root=Path("/context/artifact"),
    )

    assert repr(file) == "{'path': 'trick.txt', 'name': 'trick.txt', 'content_type': 'text/plain', 'size': 643}"


def test_build_sql_path_adds_database_and_project_schema_to_a_table(monkeypatch) -> None:
    get_store = Mock(return_value=object.__new__(SqlStore))
    monkeypatch.setattr(material_utils, "get_store", get_store)
    monkeypatch.setattr(SqlStore, "database", "digitalhub")

    assert material_utils.build_sql_path("my-project", "sql://sales") == "sql://digitalhub/my-project/sales"
    get_store.assert_called_once_with("sql://sales", "my-project")


@pytest.mark.parametrize("path", ["sql://db/analytics/sales", "postgresql://db/analytics/sales"])
def test_build_sql_path_keeps_paths_with_a_database(monkeypatch, path) -> None:
    get_store = Mock()
    monkeypatch.setattr(material_utils, "get_store", get_store)

    assert material_utils.build_sql_path("my-project", path) == path
    get_store.assert_not_called()


@pytest.mark.parametrize("path", ["sql://db/sales", "sql://db/analytics/sales/extra"])
def test_build_sql_path_rejects_other_forms(monkeypatch, path) -> None:
    monkeypatch.setattr(material_utils, "get_store", Mock())

    with pytest.raises(ValueError, match="Invalid SQL path"):
        material_utils.build_sql_path("my-project", path)


def _stored(entity_type: str, kind: str, path: str) -> dict:
    """An entity as Core stores it, without the local changes of the tests."""
    return {
        "project": "my-project",
        "kind": kind,
        "name": "data",
        "id": "entity-id",
        "key": f"store://my-project/{entity_type}/{kind}/data:entity-id",
        "metadata": {"project": "my-project"},
        "spec": {"path": path},
        "status": {"state": "READY"},
    }


def _core(monkeypatch, stored: dict) -> Mock:
    """Fake Core client: reads return ``stored``, PATCHes merge their status into it."""
    client = Mock()
    client.get.return_value = stored
    client.patch.side_effect = lambda path, payload: {**stored, "status": {**stored["status"], **payload["status"]}}
    monkeypatch.setattr(context_crud, "resolve_client", Mock(return_value=client))
    return client


def test_download_keeps_local_changes_without_reading_the_entity(monkeypatch, tmp_path) -> None:
    stored = _stored("artifact", "artifact", "s3://bucket/data.csv")
    client = _core(monkeypatch, stored)
    store = Mock()
    store.download.return_value = str(tmp_path / "data.csv")
    monkeypatch.setattr(context_material, "get_store", Mock(return_value=store))
    artifact = entity_factory.build_entity_from_dict(stored, entity_type="artifact")
    artifact.set_description("not saved yet")

    artifact.download(destination=str(tmp_path))

    client.get.assert_not_called()
    assert artifact.metadata.description == "not saved yet"


def test_as_df_keeps_local_changes_without_reading_the_entity(monkeypatch) -> None:
    stored = _stored("dataitem", "table", "s3://bucket/data.parquet")
    client = _core(monkeypatch, stored)
    store = Mock()
    monkeypatch.setattr(table_processor, "get_store", Mock(return_value=store))
    table = entity_factory.build_entity_from_dict(stored, entity_type="dataitem")
    table.set_description("not saved yet")

    table.as_df()

    client.get.assert_not_called()
    assert table.metadata.description == "not saved yet"


def test_upload_saves_its_status_without_reading_the_entity_first(monkeypatch, tmp_path) -> None:
    stored = _stored("artifact", "artifact", "s3://bucket/data.csv")
    client = _core(monkeypatch, stored)
    store = Mock()
    store.upload.return_value = [("s3://bucket/data.csv", "data.csv")]
    store.get_file_info.return_value = [{"path": "data.csv", "size": 1}]
    monkeypatch.setattr(context_material, "get_store", Mock(return_value=store))
    artifact = entity_factory.build_entity_from_dict(stored, entity_type="artifact")
    source = tmp_path / "data.csv"
    source.write_text("a")

    artifact.upload(str(source))

    client.get.assert_not_called()
    assert [c.kwargs["payload"]["status"]["state"] for c in client.patch.call_args_list] == ["UPLOADING", "READY"]
    assert artifact.status.files == [{"path": "data.csv", "size": 1}]
