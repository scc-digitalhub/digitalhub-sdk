from unittest.mock import MagicMock, Mock

import pytest

import digitalhub.stores.data.remote.store as remote_store_module
from digitalhub.stores.data.remote.store import REQUEST_TIMEOUT, RemoteStore
from digitalhub.utils.exceptions import StoreError


def test_download_skips_head_and_streams_response(monkeypatch, tmp_path) -> None:
    store = object.__new__(RemoteStore)
    response = MagicMock()
    response.__enter__.return_value = response
    response.iter_content.return_value = [b"first", b"", b"last"]
    get = Mock(return_value=response)
    head = Mock()
    monkeypatch.setattr(remote_store_module.requests, "get", get)
    monkeypatch.setattr(remote_store_module.requests, "head", head)
    destination = tmp_path / "download.bin"

    assert store.download("https://example.com/download.bin", destination) == str(destination)

    assert destination.read_bytes() == b"firstlast"
    get.assert_called_once_with(
        "https://example.com/download.bin",
        stream=True,
        timeout=REQUEST_TIMEOUT,
    )
    head.assert_not_called()


def test_read_df_rejects_a_list_of_urls() -> None:
    store = object.__new__(RemoteStore)

    with pytest.raises(StoreError, match="single URL"):
        store.read_df(["https://example.com/a.csv", "https://example.com/b.csv"])
