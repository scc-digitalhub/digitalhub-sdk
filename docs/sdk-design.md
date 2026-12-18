# SDK Design: Entities, Executions, Runtimes, Data

This document explains how the DigitalHub SDK (`digitalhub`) is organized and why. It is a first, simple version for the SDK team: it covers the main ideas and points to the code, without every detail. The backend side is described in [Core Design](https://github.com/scc-digitalhub/digitalhub-core/blob/main/docs/core-design.md).

## Overview

The SDK is the Python client of DigitalHub. It runs in two places:

- in the user's notebooks and scripts, to create projects, functions and data, and to start runs;
- inside the containers of the runs, where it executes the user's code and records what the run produces.

The code is organized in layers:

| Layer | Where | Responsibility |
|---|---|---|
| Public API | `digitalhub/entities/*/crud.py`, exported by `digitalhub` | Functions such as `dh.new_function()` and `dh.log_table()`, also available as project methods (`project.log_table()`). |
| Entities | `digitalhub/entities` | Local objects with metadata, spec and status, and methods such as `save()`, `run()`, `download()`. |
| Processors | `digitalhub/entities/_processors`, and next to some entities | The operations behind entity methods: create, read, update, delete, run, upload, metrics. |
| Session and client | `digitalhub/stores/session.py`, `digitalhub/stores/client` | The connection to Core, the user's identity, one session per project. |
| Data stores | `digitalhub/stores/data`, `digitalhub/stores/readers` | Read and write files on S3, local disk, HTTP, SQL databases and Hugging Face. |
| Factory and registry | `digitalhub/factory` | Know every kind: the core ones and those of the installed runtimes. |
| Runtimes | separate packages | Add their kinds and execute their runs. |

The guiding idea: **Core decides, the SDK is a thin client.** Core owns state, validation, lifecycle and the execution of runs in the cluster. The SDK builds requests, sends them, and gives the user a convenient view of the answers. When Core already has a rule, the SDK does not repeat it: two copies of a rule drift apart, and the user gets different errors depending on which copy fires first.

## Session, projects and context

Each process has one **session** (`get_session()`), created on first use. It owns the HTTP connection pool, the user's identity, the data stores and one **project session** per project.

Every entity except the project lives inside a project, and knows it only by name. The project session keeps what the process learned about the project from Core: its configuration (for example the default store for files) and its local folder. It is created from the name without calling Core, and reads the project only when one of these is first needed. Entities reach it through the project's **context**, a light view that also gives the run currently executing, if any.

**A change of Core starts over.** `dh.set_current_profile()` drops the project sessions, so project data are read again from the new Core.

Entities and processors never keep a client. They ask for it at every operation (`resolve_client()`), so a new profile or refreshed credentials take effect everywhere at once. The functions that work on the session, like this one and the public ones on credentials and profiles, are in `stores/api.py`, next to the session: the client package does not know the session.

**The current run gives lineage for free.** Inside a run's container, the SDK finds the run through the `RUN_ID` environment variable. A run executing in the process through `run.run()` comes first; the run of `RUN_ID` applies whenever there is none. While a run is active, every entity logged in the project gets a `produced_by` relationship to it, without any work from the user.

## Entities

An entity has a **type** and a **kind**:

| Group | Types | What they are |
|---|---|---|
| Executables | function, workflow | Code to execute. Each has tasks, runs and triggers. |
| Executions | task, run | A task is an action of an executable (for example `job`, `build`, `serve`); a run is one execution of it. |
| Materials | artifact, dataitem, model | Descriptions of files (see "Data and stores"). |
| Others | project, secret, trigger, containerimage, log | |

The kind refines the type and decides the fields: a dataitem can be a `table` or a `croissant`, a function can be `python` or `container`. Function, workflow, task and run kinds come from the runtimes.

Each type has a declaration next to it (`ArtifactDef`, `FunctionDef`, `RunDef`, …, in `entities/<type>/_base/definition.py`) that defaults to the core entity, status and builder classes; a kind is declared with it by naming its spec and any class of its own. The registry in `digitalhub/factory` collects the declarations of the core and of the runtimes.

Every entity has three sections:

- **metadata**: name, version, description, labels, relationships, creation and update info;
- **spec**: what the user asked for, such as the code of a function or the path of a file;
- **status**: what happened, mostly written by Core and the runtimes, such as the state of a run and its outputs.

Most types are **versioned**: every save under the same name adds a version, and a read without a version returns the latest. Tasks and runs only have an id.

**An entity is a local copy of an object in Core.** The user changes it locally, then calls `save()` or `update()`, or rereads it with `refresh()`. `save()` creates it (POST), while `update()` and `save(update=True)` replace it (PUT); state transitions, uploads and metrics send only what they change (PATCH). Every write ends by copying what Core stored into the local object. Entities can also be exported to YAML (`export()`) and created again from it: `import_*` creates a copy, with an empty status and optionally a new id, while `load_*` creates or updates the entity as it is. Both take a target project as `context`, and a project's shortcuts pass their own, so `project.load_artifact(file)` loads into that project. Entity classes stay small: every method delegates to a processor.

**A project does not hold its entities.** Core sends the latest version of the project's artifacts, dataitems, models, functions and workflows inside its spec. The SDK drops them, so those lists in the spec are always empty. `project.functions` and the other properties ask Core at every access, with no cache, and a project's shortcuts, such as `project.log_artifact()`, do not read the project again. Only the project's `export()` reads its entities, listing each type: embedded entities go whole in the project file, the others in their own files, which the project file references. `import_project` and `load_project` create them from those files.

**Sections mirror Core.** Spec and status are Pydantic models whose fields follow Core's Java classes, not only its JSON schemas (some fields, like those a run inherits from its function, are hidden from the schemas). Two rules keep the SDK and Core compatible:

- reading is lenient: unknown fields coming from Core are kept and sent back on save, also inside nested models such as volumes and sources, and enum values the SDK does not know are kept as read. An older SDK neither drops nor rejects what a newer Core adds;
- building from user parameters is strict: an unknown parameter raises `TypeError`, and an unknown field of a nested model, an unknown enum value or an invalid source raises an error, so a typo fails at once instead of being ignored.

`build_spec` validates with a build context that turns the strict checks on; reads have none. Models nested in a section derive from `SectionModel`, and the contract check in each runtime's tests fails on a nested model that does not.

**Extensions belong to an entity.** An extension is a typed sheet attached to a project, material, executable, run or container image, with a kind, a spec, a status and optionally files: instructions for Core (such as `autoscaler` on a run) or reports for the console (such as `security-report`). Its kinds are defined by Core or by the deploy, so the SDK does not model them: `Extension` (`entities/extension/`) is a plain class with a generic spec and status, outside the factory, and the only fields it knows are `spec.path` and `status.files`. Extensions are passed at creation as `{name, kind, **spec}`, or added and removed later on the saved parent with `add_extension` and `delete_extension`; `Extension.upload` stores files in the extension folder of the parent. PUT and PATCH of the parent send `extensions: null`, so they never touch saved extensions.

## Executions

A function is executed through one of its actions:

```
function.run(action="job", ...)
│
├─ task: the function's task for the action, created if missing
├─ run: built with the kind the action declares, saved in Core
│
├─ remote (default)                       └─ local_execution=True
│    Core builds the run and executes it       the SDK builds the run spec when it
│    in the cluster; with wait=True the        creates the run, then executes it in this
│    SDK polls Core until the run ends         process, sending each state to Core
```

**Inside the container**, a small entry point reads the run (`dh.get_run(run_id, project)`) and calls `run.run()`. The runtime executes it, for example by calling the user's handler or running dbt, and returns the run's status, such as its outputs. The SDK merges that status into the run and saves it.

**A runtime leaves nothing behind.** It works in a temporary directory of the run, never in the project folder, and removes it at the end, also when the run fails, so runs in the same process never share files. A hydra job keeps its directory until its subtasks end; they find it from the job's run id (`job_ref`). A runtime that changes process state, as hydra does with `sys.argv`, restores it.

**Core owns the state of the runs it executes.** For these runs the SDK drops `state` from what the runtime returns. Only local runs have their state set by the SDK: `CREATED → BUILT → READY → RUNNING → COMPLETED` or `ERROR`. The SDK checks only these transitions; Core keeps the full state machine.

The run spec is the run's own fields, plus the task fields the run does not set, plus the function fields over all, so a run accepts every field of its function and task. Core composes it when a run it executes moves to BUILT. It skips local runs and refuses later spec changes, so the SDK composes theirs the same way before creating them.

**Serve runs** expose a service. `run.wait()` waits until Core publishes the service in the run status. `run.invoke()` then calls it: directly when it can be reached, for example from inside the cluster, otherwise through the proxy in front of the cluster (`DHCORE_PROXY`), with the user's credentials.

## Runtimes as plugins

Each runtime is a separate package: python, container, modelserve, dbt, hera, flower, hydra, ray, servicegraph, tvm. A runtime declares itself with an entry point in its `pyproject.toml`:

```toml
[project.entry-points."digitalhub.runtimes"]
python = "digitalhub_runtime_python:entity_plugins"
```

`entity_plugins` lists what the runtime brings:

- the **kinds** it adds. An executable kind comes with its actions, and each action with its task kind and run kind. Each kind is declared once with its entity, spec and status classes (`ExecFamily`, `Action`, `BuilderDef`). `FunctionDef`, `WorkflowDef`, `TaskDef`, `RunDef` and `ModelDef` default to the core classes, so a runtime names only the spec and the classes of its own;
- the **URI schemes** of a kind that the SDK does not know, such as `ollama` in modelserve (`schemes=("ollama",)`). The register of that kind keeps such a source as its path, takes the name from its path or host, and does not interpret it otherwise. Other kinds, and schemes nobody declares, still fail. There is no store for these schemes, so their files cannot be downloaded;
- its **shortcut functions**, such as `log_mlflow()` in modelserve. Only model kinds have them: functions and workflows are created with `new_function(kind=...)` and `new_workflow(kind=...)`;
- the **runtime** that executes its runs in the SDK, locally or inside the container. A runtime whose runs execute only in Core, such as container, has none.

A runtime imports from the core only `digitalhub.plugins` and the user API of `digitalhub`, such as `get_function`. A runtime built on another one, such as hydra and ray on python, does the same with that runtime: it imports its `plugins` (`digitalhub_runtime_python.plugins`) and its package, never its other modules. The contract check in each runtime's tests fails on any other import, so the core and the base runtimes can move their internals without breaking the others. The core never imports a runtime: it does not know which ones are installed.

The registry loads the runtimes on first need, after the core kinds. A few behaviors follow from this:

- **A runtime that fails to load is skipped.** Its kinds are then "not found", and `dh.configure_logging("DEBUG")` shows why.
- **Kinds of missing runtimes still read.** A run of a runtime that is not installed is read as a generic run, so the user can still list and inspect it.
- **Execution dependencies load late.** A runtime names its runtime builder by path (`"package.module:Class"`), imported when a run executes. Heavy libraries such as dbt or hera are then imported only when a run executes, and the kinds register even where those libraries are missing.
- **Shortcuts work in three ways.** `from digitalhub_runtime_modelserve import log_mlflow` is typed. `dh.log_mlflow()` and `project.log_mlflow()` also work, but are resolved at runtime, so the editor cannot type them.
- **The core works without runtimes.** Its tests use only the core kinds.

## Data and stores

Artifacts, dataitems and models describe files. Their `spec.path` is a URI that points at them. There are three ways to create them:

- `log_*` (for example `dh.log_artifact(name, source="model.pkl")`) creates the entity and uploads the source. The SDK chooses the path in the project's default store, `<store>/<project>/<type>/<name>/<id>/`. The status shows the upload: `UPLOADING`, then `READY`, or `ERROR` with a message;
- `register_*` creates the entity for files that already exist, without uploading, already `READY`;
- `new_*` creates the entity only.

The **store** is chosen by the URI scheme: S3, local files, HTTP URLs, SQL databases and Hugging Face. The session builds one store per type, on first use, and imports its libraries only then.

Tables (`dataitem` of kind `table`) are read and written as dataframes, with pandas or polars: `table.as_df()`, `table.write_df()`. Without an explicit engine, the first one installed is used.

**SQL tables** live in the database of the SQL credentials, one schema per project, as S3 files live in one bucket under the project folder. A full SQL path is `sql://<database>/<schema>/<table>`, with no other form. A table of the project can be named `sql://<table>`: when the entity is created, `register_*` and `log_table` complete it to `sql://<database>/<project>/<table>`, and `log_table(sql=...)` accepts only this form. Completing paths is a job of the entities, not of the store: the store receives only full paths, which are what Core and the other readers see. A write creates the schema if it is missing. To create a table from a dataframe, use `log_table(name, data=df, path="sql://<table>")`; `register_table` is for tables that already exist. The dbt runtime works in the schema of the run's project too.

S3 and database credentials come from the same configuration as the Core credentials, described below. Stores read them at every use, so refreshed credentials apply at once.

## Connecting to Core

**Configuration.** The Core endpoint and the credentials come from environment variables and from a profile in `.dhcore.ini`; file values win over environment values. The file is looked up in this order:

1. the path in `DH_CONFIG`;
2. `.dhcore.ini` in the working directory;
3. `.dhcore.ini` in the folder that contains the active virtual environment;
4. `~/.dhcore.ini`.

The profile is the one in `DH_NAME`, or the current one in the file; `dh.set_current_profile()` changes it.

Nothing else is configurable. Timeouts and page sizes are constants in the modules that use them: the user cannot change them, and the SDK alone decides where the file is.

**Authentication.** The session holds the user's identity: the profile, its credentials, and the way to refresh them. The SDK supports a personal access token, which it exchanges for tokens, OAuth2 access and refresh tokens, a plain access token, and user and password. When Core rejects the credentials, the SDK refreshes them once and repeats the request. If they cannot be refreshed, it moves to the file credentials, if the file changed in the meantime, or to the environment ones; when none works, the request fails as unauthorized. Refreshes run one at a time, because Core's refresh tokens work once, and the new tokens are kept in memory and saved to the profile, when the file can be written. With `DOTENV_WRITE=true` they also go to the `.env` next to the file, which is then loaded into the environment.

**The client** sends HTTP requests to Core paths, which callers build with the functions in `stores/client/paths.py`. It adds the identity's credentials as headers, and handles API versions and pagination. The requests themselves go through `stores/client/http.py`: the session's connection pool, the default timeout, a debug log that hides credentials and secrets, and the SDK exceptions for connection and response errors.

## Design principles

- **Core is the authority.** Mirror Core's models. Do not repeat a check Core already makes; before adding one, look at whether Core does it. Validate in the SDK only what Core cannot see, or what would otherwise fail silently or with an unreadable error.
- **Runtimes are plugins.** They use only `digitalhub.plugins` and the user API of `digitalhub`, and the core never depends on them.
- **Plain, explicit code.** Prefer class statements, `isinstance` and direct calls to generated types, attribute lookups by name and wrappers around a single call. Comments explain why, not what.
- **Build for current use cases.** No option, parameter or feature without a caller that needs it today. New public API is discussed before it is added.
- **Processors are created where they are used.** No shared instances. Composition, not inheritance. A processor used by a single type or kind lives next to that entity; only the shared ones stay in `entities/_processors`.
- **Typed public API.** `ty` runs in the CI of every repository, with a baseline: new code adds no diagnostics.
- **Two kinds of docstrings.** The public API (exported functions, entity methods, what the documentation renders) has full numpy docstrings with parameters and examples. Internal code has one-line docstrings.
- **Test code stays out of the package.** Shared test helpers live in `test/_digitalhub_test_helpers`.
