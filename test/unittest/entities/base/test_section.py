import pytest
from pydantic import ValidationError

from digitalhub.entities._base._base.section import BUILD_CONTEXT
from digitalhub.entities._constructors.spec import build_spec
from digitalhub.entities._mixin.execution.spec import ServeSpecMixin
from digitalhub.entities._mixin.source.models import SourceCode
from digitalhub.entities.dataitem.table.models import TableSchema
from digitalhub.entities.project._base.spec import ProjectSpec
from digitalhub.entities.task._base.spec import TaskSpecFunction
from digitalhub.utils.exceptions import EntityError

FUNCTION = "python://project/function:id"


class ServeTaskSpec(ServeSpecMixin, TaskSpecFunction):
    """A task spec with a top-level enum, like the serve tasks of the runtimes."""


class PythonSourceCode(SourceCode):
    LANGS = ("python",)


class SourceTaskSpec(TaskSpecFunction):
    """A spec with a source, like the functions of the runtimes."""

    source: PythonSourceCode | None = None


def test_reading_keeps_fields_core_adds_to_nested_models() -> None:
    spec = {
        "function": FUNCTION,
        "envs": [{"name": "A", "value": "1", "value_from": "secret"}],
        "resources": {"cpu": "1", "gpu_type": "a100"},
        "service_ports": [{"port": 80, "target_port": 8080, "protocol": "TCP"}],
    }

    assert ServeTaskSpec.from_dict(spec).to_dict() == spec


def test_reading_keeps_enum_values_core_adds() -> None:
    spec = {
        "function": FUNCTION,
        "service_type": "Headless",
        "volumes": [{"volume_type": "nfs", "name": "data", "mount_path": "/data"}],
    }

    assert ServeTaskSpec.from_dict(spec).to_dict() == spec


def test_reading_keeps_sources_core_accepts() -> None:
    sources = [
        {"source": "main.py", "lang": "python", "checksum": "abc"},
        {"source": "main.R", "lang": "r"},
        {"lang": "python"},
    ]

    for source in sources:
        assert SourceTaskSpec.from_dict({"function": FUNCTION, "source": source}).to_dict()["source"] == source


def test_reading_keeps_project_config_fields_core_adds() -> None:
    config = {"default_files_store": "s3://bucket", "default_sql_store": "sql://database"}

    assert ProjectSpec.from_dict({"config": config}).to_dict()["config"] == config


@pytest.mark.parametrize(
    "params",
    [
        {"envs": [{"name": "A", "value": "1", "valeu_from": "secret"}]},
        {"resources": {"cpu": "1", "gpu_typ": "a100"}},
        {"service_type": "Headless"},
        {"volumes": [{"volume_type": "nfs", "name": "data", "mount_path": "/data"}]},
    ],
)
def test_building_rejects_fields_and_enum_values_the_sdk_does_not_know(params: dict) -> None:
    with pytest.raises(ValidationError):
        build_spec(ServeTaskSpec, function=FUNCTION, **params)


@pytest.mark.parametrize(
    ("source", "error"),
    [
        ({"source": "main.py", "lang": "python", "checksum": "abc"}, ValidationError),
        ({"source": "main.R", "lang": "r"}, EntityError),
        ({"lang": "python"}, EntityError),
    ],
)
def test_building_checks_the_source(source: dict, error: type[Exception]) -> None:
    with pytest.raises(error):
        build_spec(SourceTaskSpec, function=FUNCTION, source=source)


def test_building_rejects_unknown_project_config_fields() -> None:
    with pytest.raises(ValidationError, match="default_files_stor"):
        build_spec(ProjectSpec, config={"default_files_stor": "s3://bucket"})


def test_building_accepts_known_fields_and_values() -> None:
    spec = build_spec(
        ServeTaskSpec,
        function=FUNCTION,
        service_type="NodePort",
        envs=[{"name": "A", "value": "1"}],
        volumes=[{"volume_type": "empty_dir", "name": "data", "mount_path": "/data"}],
    )

    assert spec.to_dict()["service_type"] == "NodePort"


def test_building_accepts_what_core_accepts_in_nested_models() -> None:
    params = {
        "volumes": [
            {
                "volume_type": "image",
                "name": "model",
                "mount_path": "/model",
                "spec": {"reference": "registry/model:1"},
            },
            {"volume_type": "workflow_volume", "name": "shared", "mount_path": "/shared"},
            {"volume_type": "persistent_volume_claim", "name": "data", "mount_path": "/data", "spec": {"size": "1Gi"}},
        ],
        "service_ports": [{"port": 80, "target_port": 8080, "app_protocol": "openai"}],
    }

    assert build_spec(ServeTaskSpec, function=FUNCTION, **params).to_dict() == {"function": FUNCTION, **params}


def test_table_schema_fields_keep_their_constraints() -> None:
    schema = {"fields": [{"name": "age", "type": "integer", "constraints": {"minimum": 0}}]}

    built = TableSchema.model_validate(schema, context=BUILD_CONTEXT)

    assert built.model_dump(by_alias=True, exclude_none=True) == schema
