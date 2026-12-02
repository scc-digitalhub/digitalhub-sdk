from io import BytesIO
from unittest.mock import Mock

import pytest

from digitalhub.utils.exceptions import ReaderError


@pytest.mark.parametrize(
    ("schema", "target_table"),
    [
        ("analytics", "analytics.items"),
        (None, "items"),
    ],
)
def test_write_table_uses_schema_in_target_table_name(schema: str | None, target_table: str) -> None:
    pytest.importorskip("polars")
    from digitalhub.stores.readers.data.polars.reader import DataframeReaderPolars

    dataframe = Mock()
    engine = Mock()

    DataframeReaderPolars.write_table(dataframe, "items", engine, schema=schema, if_exists="replace")

    dataframe.write_database.assert_called_once_with(
        table_name=target_table,
        connection=engine,
        if_table_exists="replace",
    )


def test_write_df_writes_parquet_without_extension() -> None:
    pl = pytest.importorskip("polars")
    from io import BytesIO

    from digitalhub.stores.readers.data.polars.reader import DataframeReaderPolars

    dst = BytesIO()
    DataframeReaderPolars().write_df(pl.DataFrame({"a": [1, 2]}), dst)

    dst.seek(0)
    assert pl.read_parquet(dst)["a"].to_list() == [1, 2]


def test_get_preview_of_an_empty_dataframe_has_empty_columns() -> None:
    pl = pytest.importorskip("polars")
    from digitalhub.stores.readers.data.polars.reader import DataframeReaderPolars

    preview = DataframeReaderPolars.get_preview(pl.DataFrame({"a": [], "b": []}))

    assert preview == {"cols": [{"name": "a", "value": []}, {"name": "b", "value": []}], "rows": 0}


def test_read_df_limits_json_rows_after_reading() -> None:
    # read_json has no n_rows, so log_table failed on a .json source.
    pytest.importorskip("polars")
    from digitalhub.stores.readers.data.polars.reader import DataframeReaderPolars

    df = DataframeReaderPolars().read_df(BytesIO(b'[{"a": 1}, {"a": 2}, {"a": 3}]'), "json", n_rows=2)

    assert df["a"].to_list() == [1, 2]


def test_read_df_limits_excel_rows_after_reading(monkeypatch) -> None:
    # read_excel has no n_rows, so log_table failed on a .xlsx source.
    pl = pytest.importorskip("polars")
    from digitalhub.stores.readers.data.polars import reader as reader_module

    read_excel = Mock(return_value=pl.DataFrame({"a": [1, 2, 3]}))
    monkeypatch.setattr(reader_module, "map_read_function", Mock(return_value=read_excel))

    df = reader_module.DataframeReaderPolars().read_df("data.xlsx", "xlsx", n_rows=2)

    read_excel.assert_called_once_with("data.xlsx")
    assert df["a"].to_list() == [1, 2]


def test_unsupported_extension_raises_reader_error() -> None:
    # Polars raised a bare ValueError, pandas a ReaderError.
    pl = pytest.importorskip("polars")
    from digitalhub.stores.readers.data.polars.reader import DataframeReaderPolars

    with pytest.raises(ReaderError, match=r"Unsupported extension 'unknown' for reading\."):
        DataframeReaderPolars().read_df("data.unknown", "unknown")
    with pytest.raises(ReaderError, match=r"Unsupported extension 'unknown' for writing\."):
        DataframeReaderPolars().write_df(pl.DataFrame({"a": [1]}), BytesIO(), extension="unknown")
