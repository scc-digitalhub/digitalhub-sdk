from datetime import datetime
from io import BytesIO
from unittest.mock import Mock, call

import pytest
from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import ClientError, EndpointConnectionError

import digitalhub.stores.data.s3.store as s3_store_module
from digitalhub.stores.data.s3.store import S3Store
from digitalhub.utils.exceptions import StoreError


def test_download_partition_skips_folder_markers(tmp_path) -> None:
    # A folder marker ("prefix/") was downloaded onto the destination folder itself.
    store = object.__new__(S3Store)
    client = Mock()
    store._check_factory = Mock(return_value=(client, "bucket"))
    store._list_objects = Mock(return_value=["partition/", "partition/v1.0/", "partition/v1.0/table.csv"])
    store._download_file = Mock()
    destination = tmp_path / "out"

    store.download("s3://bucket/partition/", destination)

    store._download_file.assert_called_once_with(
        "partition/v1.0/table.csv",
        destination / "v1.0" / "table.csv",
        client,
        "bucket",
    )
    assert (destination / "v1.0").is_dir()


def test_upload_dir_uses_posix_relative_keys(tmp_path) -> None:
    source = tmp_path / "source"
    nested = source / "nested"
    nested.mkdir(parents=True)
    file = nested / "data.csv"
    file.write_text("data")
    store = object.__new__(S3Store)
    store._upload_file = Mock()
    client = Mock()

    paths = store._upload_dir(str(source), "target/", client, "bucket")

    assert paths == [("target/nested/data.csv", "nested/data.csv")]
    store._upload_file.assert_called_once_with(str(file), "target/nested/data.csv", client, "bucket")


def test_upload_file_list_keeps_relative_structure_without_absolute_prefixes(tmp_path) -> None:
    source = tmp_path / "source"
    left = source / "left" / "a.txt"
    right = source / "right" / "b.txt"
    left.parent.mkdir(parents=True)
    right.parent.mkdir(parents=True)
    left.write_text("a")
    right.write_text("b")
    store = object.__new__(S3Store)
    store._upload_file = Mock()
    client = Mock()

    paths = store._upload_file_list(
        [str(left), str(right)],
        "target/",
        client,
        "bucket",
        keep_dir_structure=True,
    )

    assert paths == [
        ("target/left/a.txt", "left/a.txt"),
        ("target/right/b.txt", "right/b.txt"),
    ]
    assert [call.args[1] for call in store._upload_file.call_args_list] == [
        "target/left/a.txt",
        "target/right/b.txt",
    ]


@pytest.mark.parametrize(
    ("dst", "key"),
    [
        ("s3://bucket/project/artifact/name/id/data.csv", "project/artifact/name/id/data.csv"),
        ("s3://bucket/target/", "target/data.csv"),
    ],
)
def test_upload_list_with_one_file_is_a_single_file(tmp_path, dst: str, key: str) -> None:
    file = tmp_path / "data.csv"
    file.write_text("data")
    store = object.__new__(S3Store)
    store._upload_file = Mock()
    client = Mock()
    store._check_factory = Mock(return_value=(client, "bucket"))

    paths = store.upload([str(file)], dst)

    assert paths == [(key, "data.csv")]
    store._upload_file.assert_called_once_with(str(file), key, client, "bucket")


def test_download_file_wraps_botocore_errors(tmp_path) -> None:
    client = Mock()
    error = EndpointConnectionError(endpoint_url="https://s3.example")
    client.download_file.side_effect = error

    with pytest.raises(StoreError, match="S3 download file failed") as raised:
        S3Store._download_file("key", tmp_path / "file.txt", client, "bucket")

    assert raised.value.__cause__ is error


def test_upload_file_wraps_boto3_transfer_errors(tmp_path) -> None:
    source = tmp_path / "file.txt"
    source.write_text("data")
    client = Mock()
    error = S3UploadFailedError("upload failed")
    client.upload_file.side_effect = error

    with pytest.raises(StoreError, match="S3 upload file failed") as raised:
        S3Store._upload_file(str(source), "key", client, "bucket")

    assert raised.value.__cause__ is error


def test_get_file_info_wraps_client_errors() -> None:
    store = object.__new__(S3Store)
    client = Mock()
    error = ClientError({"Error": {"Code": "AccessDenied", "Message": "denied"}}, "HeadObject")
    client.head_object.side_effect = error
    store._check_factory = Mock(return_value=(client, "bucket"))

    with pytest.raises(StoreError, match="S3 get file metadata failed") as raised:
        store.get_file_info("s3://bucket/", [("s3://bucket/key", "key")])

    assert raised.value.__cause__ is error


def test_get_file_info_leaves_out_files_whose_metadata_cannot_be_read() -> None:
    store = object.__new__(S3Store)
    client = Mock()
    # The second object has no ETag, so its file info cannot be built.
    metadata = {"ContentLength": 4, "ETag": '"abc"', "ContentType": "text/csv", "LastModified": datetime(2026, 1, 1)}
    client.head_object.side_effect = [metadata, {**metadata, "ETag": None}]
    store._check_factory = Mock(return_value=(client, "bucket"))

    infos = store.get_file_info("s3://bucket/", [("s3://bucket/a.csv", "a.csv"), ("s3://bucket/b.csv", "b.csv")])

    assert [info["path"] for info in infos] == ["a.csv"]


def test_check_factory_wraps_bucket_access_errors(monkeypatch) -> None:
    store = object.__new__(S3Store)
    store._configurator = Mock()
    store._configurator.get_client_config.return_value = {}
    store._configurator.eval_retry.return_value = False
    error = EndpointConnectionError(endpoint_url="https://s3.example")
    client = Mock()
    client.head_bucket.side_effect = error
    monkeypatch.setattr(s3_store_module.boto3, "client", Mock(return_value=client))

    with pytest.raises(StoreError, match="S3 access check failed: No access to 'bucket' s3 bucket!") as raised:
        store._check_factory("s3://bucket/")

    assert raised.value.__cause__ is error


def test_check_factory_retries_a_bounded_number_of_times(monkeypatch) -> None:
    # Each refresh that reported success started a new check, without a limit.
    store = object.__new__(S3Store)
    store._configurator = Mock()
    store._configurator.get_client_config.return_value = {}
    store._configurator.eval_retry.return_value = True
    client = Mock()
    client.head_bucket.side_effect = EndpointConnectionError(endpoint_url="https://s3.example")
    monkeypatch.setattr(s3_store_module.boto3, "client", Mock(return_value=client))

    with pytest.raises(StoreError, match="S3 access check failed"):
        store._check_factory("s3://bucket/")

    assert client.head_bucket.call_count == s3_store_module.MAX_S3_ACCESS_RETRIES


def test_read_df_partition_infers_each_extension_and_skips_nonfiles(monkeypatch) -> None:
    store = object.__new__(S3Store)
    reader = Mock()
    reader.read_df.side_effect = ["csv-frame", "json-frame"]
    reader.concat_dfs.return_value = "combined"
    monkeypatch.setattr(s3_store_module, "get_reader_by_engine", Mock(return_value=reader))
    client = Mock()
    store._check_factory = Mock(return_value=(client, "bucket"))
    store._list_objects = Mock(
        return_value=[
            "partition/table.csv",
            "partition/nested/table.json",
            "partition/.hidden.csv",
            "partition/nested/",
        ]
    )
    file_objects = [BytesIO(b"csv"), BytesIO(b"json")]
    store._download_fileobject = Mock(side_effect=file_objects)

    assert store.read_df("s3://bucket/partition/", engine="pandas") == "combined"

    assert [call.kwargs["extension"] for call in reader.read_df.call_args_list] == ["csv", "json"]
    store._download_fileobject.assert_has_calls(
        [
            call("partition/table.csv", client, "bucket"),
            call("partition/nested/table.json", client, "bucket"),
        ]
    )
    assert all(file_object.closed for file_object in file_objects)


def test_download_fileobject_streams_to_spooled_file() -> None:
    store = object.__new__(S3Store)
    client = Mock()
    body = Mock()
    first_chunk = b"a" * (1024 * 1024)
    body.read.side_effect = [first_chunk, b"last", b""]
    client.get_object.return_value = {"Body": body}

    with store._download_fileobject("key", client, "bucket") as file_object:
        assert file_object.read() == first_chunk + b"last"

    body.read.assert_has_calls([call(1024 * 1024)] * 3)
    body.close.assert_called_once_with()


def test_read_df_empty_s3_partition_raises_store_error(monkeypatch) -> None:
    store = object.__new__(S3Store)
    monkeypatch.setattr(s3_store_module, "get_reader_by_engine", Mock(return_value=Mock()))
    store._check_factory = Mock(return_value=(Mock(), "bucket"))
    store._list_objects = Mock(return_value=[])

    with pytest.raises(StoreError, match="No readable data files found"):
        store.read_df("s3://bucket/empty/", engine="pandas")


def test_read_df_empty_s3_file_list_raises_store_error() -> None:
    store = object.__new__(S3Store)

    with pytest.raises(StoreError, match="No readable data files found"):
        store.read_df([], engine="pandas")
