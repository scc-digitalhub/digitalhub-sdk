from io import StringIO

import pytest

from digitalhub.utils.exceptions import ReaderError


def test_read_df_wraps_unsupported_extension() -> None:
    pytest.importorskip("pandas")
    from digitalhub.stores.readers.data.pandas.reader import DataframeReaderPandas

    with pytest.raises(ReaderError, match=r"Unsupported extension 'unknown' for reading\.") as error:
        DataframeReaderPandas().read_df("data.unknown", "unknown")

    assert isinstance(error.value.__cause__, ValueError)


def test_read_df_preserves_pandas_value_error() -> None:
    pytest.importorskip("pandas")
    from digitalhub.stores.readers.data.pandas.reader import DataframeReaderPandas

    with pytest.raises(ReaderError, match=r"Unable to read 'csv' data:.*Usecols do not match") as error:
        DataframeReaderPandas().read_df(StringIO("a,b\n1,2\n"), "csv", usecols=["missing"])

    assert isinstance(error.value.__cause__, ValueError)
    assert "Usecols do not match" in str(error.value)


def test_write_df_writes_parquet_without_extension() -> None:
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    from io import BytesIO

    from digitalhub.stores.readers.data.pandas.reader import DataframeReaderPandas

    dst = BytesIO()
    DataframeReaderPandas().write_df(pd.DataFrame({"a": [1, 2]}), dst)

    dst.seek(0)
    assert pd.read_parquet(dst)["a"].tolist() == [1, 2]


def test_get_preview_of_an_empty_dataframe_has_empty_columns() -> None:
    pd = pytest.importorskip("pandas")
    from digitalhub.stores.readers.data.pandas.reader import DataframeReaderPandas

    preview = DataframeReaderPandas.get_preview(pd.DataFrame({"a": [], "b": []}))

    assert preview == {"cols": [{"name": "a", "value": []}, {"name": "b", "value": []}], "rows": 0}
