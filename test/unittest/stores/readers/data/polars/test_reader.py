from unittest.mock import Mock

import pytest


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
