import pytest

import digitalhub.stores.readers.data.api as reader_api
import digitalhub.stores.readers.data.factory as reader_factory
from digitalhub.utils.exceptions import ReaderError


def test_first_available_reader_becomes_default(monkeypatch) -> None:
    class First:
        pass

    class Second:
        pass

    monkeypatch.setattr(reader_factory, "readers", {"polars": First, "pandas": Second})

    assert isinstance(reader_api.get_reader_by_engine(), First)


def test_missing_optional_readers_raise_reader_error(monkeypatch) -> None:
    monkeypatch.setattr(reader_factory, "readers", {})

    with pytest.raises(ReaderError, match="No dataframe readers are installed"):
        reader_api.get_reader_by_engine()

    with pytest.raises(ReaderError, match="No dataframe readers are installed"):
        reader_api.get_reader_by_engine("pandas")
