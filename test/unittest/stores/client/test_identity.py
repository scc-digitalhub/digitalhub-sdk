# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

import json
from collections.abc import Callable
from configparser import ConfigParser
from pathlib import Path
from typing import NamedTuple
from unittest.mock import Mock

import pytest
from requests import Response

import digitalhub.stores.client.identity as identity_module
from digitalhub.stores.client import config_file
from digitalhub.stores.client.common.constants import API_AUTH_CHECK, OAUTH2_GRANT_TYPE, PAT_GRANT_TYPE
from digitalhub.stores.client.common.enums import ConfigurationVars, CredentialsVars, OpsType
from digitalhub.stores.client.identity import Identity
from digitalhub.utils.exceptions import BadRequestError, ClientError
from digitalhub.utils.generic_utils import list_enum

ENDPOINT = "https://core.example"
TOKEN_URL = "https://issuer.example/token"
OAUTH = {"dhcore_client_id": "cli", "oauth2_token_endpoint": TOKEN_URL}
# Basic auth header of user "user" and password "password".
BASIC = "Basic dXNlcjpwYXNzd29yZA=="


def _response(status: int, body: dict) -> Response:
    response = Response()
    response.status_code = status
    response.url = ENDPOINT
    response.headers["Content-Type"] = "application/json"
    response._content = json.dumps(body).encode()
    return response


class Sent(NamedTuple):
    method: str
    url: str
    operation: OpsType
    kwargs: dict


class FakeCore:
    """Transport answering Core, token and discovery requests, and recording them."""

    def __init__(self, access=(), refresh=(), pat=(), basic=(), discovery=None) -> None:
        self.valid_access = set(access)
        self.valid_basic = set(basic)
        self.valid_refresh = set(refresh)
        self.valid_pat = set(pat)
        self.discovery = {"token_endpoint": TOKEN_URL} if discovery is None else discovery
        self.extra: dict = {}
        self.issued = 0
        self.requests: list[Sent] = []

    def send(
        self, method: str, url: str, operation: OpsType = OpsType.HTTP_REQUEST, attempt: int = 1, **kwargs
    ) -> Response:
        self.requests.append(Sent(method, url, operation, kwargs))
        if url.endswith("/.well-known/openid-configuration"):
            return _response(200, self.discovery)
        if url == TOKEN_URL:
            data = kwargs["data"]
            if data.get("refresh_token") in self.valid_refresh or data.get("subject_token") in self.valid_pat:
                self.valid_refresh.discard(data.get("refresh_token"))
                self.issued += 1
                tokens = {"access_token": f"A{self.issued}", "refresh_token": f"R{self.issued}"}
                self.valid_access.add(tokens["access_token"])
                self.valid_refresh.add(tokens["refresh_token"])
                return _response(200, {**tokens, **self.extra})
            return _response(400, {"error": "invalid_grant"})
        authorization = (kwargs.get("headers") or {}).get("Authorization", "")
        valid = authorization.removeprefix("Bearer ") in self.valid_access or authorization in self.valid_basic
        return _response(200 if valid else 401, {})

    def token_requests(self) -> list[dict]:
        return [sent.kwargs["data"] for sent in self.requests if sent.url == TOKEN_URL]


@pytest.fixture
def ini(monkeypatch, tmp_path) -> Callable[..., Path]:
    """Return a function writing the ``test`` profile of a credentials file, with only that file and no variables."""
    for variable in [*list_enum(ConfigurationVars), *list_enum(CredentialsVars), config_file.PROFILE_VAR]:
        monkeypatch.delenv(variable, raising=False)
    path = tmp_path / ".dhcore.ini"
    monkeypatch.setenv(ConfigurationVars.DH_CONFIG.value, str(path))

    def write(endpoint: str | None = ENDPOINT, **values: str) -> Path:
        if endpoint is not None:
            values = {"dhcore_endpoint": endpoint, **values}
        lines = ["[DEFAULT]", "current_environment = test", "", "[test]", *(f"{k} = {v}" for k, v in values.items())]
        path.write_text("\n".join(lines) + "\n")
        return path

    return write


def _profile(path: Path, profile: str = "test") -> dict:
    file = ConfigParser(interpolation=None)
    file.read(path)
    return dict(file[profile])


def _token(identity: Identity) -> str:
    return identity.authenticate()["Authorization"]


def test_file_values_win_over_environment_values(ini, monkeypatch) -> None:
    ini(dhcore_access_token="file")
    monkeypatch.setenv(CredentialsVars.DHCORE_ACCESS_TOKEN.value, "env")
    monkeypatch.setenv(CredentialsVars.DHCORE_REFRESH_TOKEN.value, "env-refresh")
    monkeypatch.setenv(ConfigurationVars.S3_BUCKET.value, "bucket")

    values = Identity(FakeCore()).get_credentials_and_config()

    assert values[CredentialsVars.DHCORE_ACCESS_TOKEN.value] == "file"
    assert values[CredentialsVars.DHCORE_REFRESH_TOKEN.value] == "env-refresh"
    assert values[ConfigurationVars.S3_BUCKET.value] == "bucket"
    assert values[ConfigurationVars.DOTENV_WRITE.value] == "false"


def test_the_endpoint_loses_spaces_and_trailing_slash(ini, monkeypatch) -> None:
    ini(endpoint=None)
    monkeypatch.setenv(ConfigurationVars.DHCORE_ENDPOINT.value, " https://example.test/ ")

    assert Identity(FakeCore()).get_endpoint() == "https://example.test"


def test_the_endpoint_is_required(ini) -> None:
    ini(endpoint=None, dhcore_access_token="A0")

    with pytest.raises(ClientError, match="DHCORE_ENDPOINT"):
        Identity(FakeCore())


def test_building_the_identity_sends_and_writes_nothing(ini) -> None:
    path = ini(**OAUTH, dhcore_personal_access_token="P0")
    content = path.read_text()
    core = FakeCore(pat={"P0"})

    Identity(core)

    assert core.requests == []
    assert path.read_text() == content


def test_requests_carry_a_bearer_token(ini) -> None:
    ini(dhcore_access_token="A0")

    assert Identity(FakeCore()).authenticate() == {"Authorization": "Bearer A0"}


def test_requests_carry_basic_auth(ini) -> None:
    ini(dhcore_user="user", dhcore_password="password")

    assert Identity(FakeCore()).authenticate() == {"Authorization": BASIC}


def test_requests_without_credentials_carry_no_header(ini) -> None:
    ini()

    assert Identity(FakeCore()).authenticate() == {}


def test_the_personal_access_token_is_exchanged_at_the_first_request_only(ini) -> None:
    ini(**OAUTH, dhcore_personal_access_token="P0")
    core = FakeCore(pat={"P0"})
    identity = Identity(core)

    assert _token(identity) == "Bearer A1"
    assert _token(identity) == "Bearer A1"
    assert [data["grant_type"] for data in core.token_requests()] == [PAT_GRANT_TYPE]

    identity.set_current_profile("test")

    assert _token(identity) == "Bearer A2"
    assert len(core.token_requests()) == 2


def test_invalidate_refreshes_and_saves_the_tokens(ini) -> None:
    path = ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(refresh={"R0"})
    identity = Identity(core)

    assert identity.invalidate(identity.authenticate()) is True

    assert _token(identity) == "Bearer A1"
    assert _profile(path)["dhcore_access_token"] == "A1"
    assert _profile(path)["dhcore_refresh_token"] == "R1"
    sent = core.requests[0]
    assert (sent.method, sent.url, sent.operation) == ("POST", TOKEN_URL, OpsType.AUTH_REFRESH)
    assert sent.kwargs["data"]["grant_type"] == OAUTH2_GRANT_TYPE
    assert sent.kwargs["data"]["client_id"] == "cli"
    assert sent.kwargs["data"]["refresh_token"] == "R0"
    assert "headers" not in sent.kwargs


def test_invalidate_does_not_refresh_credentials_replaced_after_the_request(ini) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(refresh={"R0"})
    identity = Identity(core)
    rejected = identity.authenticate()
    identity.refresh()

    assert identity.invalidate(rejected) is True
    assert len(core.token_requests()) == 1


def test_invalidate_with_a_token_check_keeps_credentials_core_still_accepts(ini) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(access={"A0"}, refresh={"R0"})
    identity = Identity(core)

    assert identity.invalidate(identity.authenticate(), check_token_validity=True) is False

    assert _token(identity) == "Bearer A0"
    assert core.token_requests() == []
    assert [sent.operation for sent in core.requests] == [OpsType.AUTH_VALIDATE]


def test_invalidate_with_a_token_check_refreshes_credentials_core_rejects(ini) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(refresh={"R0"})
    identity = Identity(core)

    assert identity.invalidate(identity.authenticate(), check_token_validity=True) is True

    assert _token(identity) == "Bearer A1"


def test_token_response_fields_are_saved_under_the_sdk_names(ini) -> None:
    path = ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(refresh={"R0"})
    core.extra = {"client_id": "cli2", "expires_in": 3600}

    Identity(core).refresh()

    assert _profile(path)["dhcore_client_id"] == "cli2"
    assert _profile(path)["expires_in"] == "3600"


def test_discovery_reads_the_token_endpoint_of_an_issuer_ending_with_a_slash(ini) -> None:
    # The slash was removed after appending the discovery path, giving "//.well-known".
    ini(
        dhcore_client_id="cli",
        dhcore_issuer="https://issuer.example/realms/dh/",
        dhcore_access_token="A0",
        dhcore_refresh_token="R0",
    )
    core = FakeCore(refresh={"R0"})

    assert Identity(core).refresh() is True
    assert [sent.url for sent in core.requests] == [
        "https://issuer.example/realms/dh/.well-known/openid-configuration",
        TOKEN_URL,
    ]


def test_discovery_without_a_token_endpoint_fails(ini) -> None:
    ini(
        dhcore_client_id="cli",
        dhcore_issuer="https://issuer.example",
        dhcore_access_token="A0",
        dhcore_refresh_token="R0",
    )

    with pytest.raises(ClientError, match="Token endpoint not set"):
        Identity(FakeCore(discovery={}))._refresh_tokens()


def test_a_rejected_refresh_raises_the_backend_error(ini) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="used")

    with pytest.raises(BadRequestError, match="invalid_grant"):
        Identity(FakeCore())._refresh_tokens()


def test_unexpected_errors_are_not_retried(ini) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    transport = Mock()
    transport.send.side_effect = RuntimeError("internal failure")

    with pytest.raises(RuntimeError, match="internal failure"):
        Identity(transport).refresh()
    assert transport.send.call_count == 1


def test_refresh_moves_to_file_credentials_changed_meanwhile(ini) -> None:
    path = ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="old")
    core = FakeCore(refresh={"new"})
    identity = Identity(core)
    path.write_text(path.read_text().replace("old", "new"))

    assert identity.refresh() is True
    assert [data["refresh_token"] for data in core.token_requests()] == ["old", "new"]
    assert _token(identity) == "Bearer A1"


def test_refresh_moves_to_a_valid_environment_access_token(ini, monkeypatch) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="used")
    monkeypatch.setenv(CredentialsVars.DHCORE_ACCESS_TOKEN.value, "Aenv")
    core = FakeCore(access={"Aenv"})
    identity = Identity(core)

    assert identity.refresh() is True
    assert _token(identity) == "Bearer Aenv"
    assert core.requests[-1].url == ENDPOINT + API_AUTH_CHECK

    with pytest.raises(ClientError, match="does not support refresh"):
        identity.refresh()


def test_refresh_stops_for_an_invalid_environment_access_token(ini, monkeypatch) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="used")
    monkeypatch.setenv(CredentialsVars.DHCORE_ACCESS_TOKEN.value, "Aenv")

    assert Identity(FakeCore()).refresh() is False


def test_refresh_uses_the_environment_refresh_token(ini, monkeypatch) -> None:
    path = ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="used")
    monkeypatch.setenv(CredentialsVars.DHCORE_ACCESS_TOKEN.value, "Aenv")
    monkeypatch.setenv(CredentialsVars.DHCORE_REFRESH_TOKEN.value, "R5")
    core = FakeCore(refresh={"R5"})
    identity = Identity(core)

    assert identity.refresh() is True
    assert _token(identity) == "Bearer A1"
    assert _profile(path)["dhcore_access_token"] == "A1"
    assert [data["refresh_token"] for data in core.token_requests()] == ["used", "R5"]


@pytest.mark.parametrize(("accepted", "expected"), [(set(), False), ({BASIC}, True)])
def test_refresh_moves_to_environment_user_and_password_if_core_accepts_them(
    ini, monkeypatch, accepted, expected
) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="used")
    monkeypatch.setenv(CredentialsVars.DHCORE_USER.value, "user")
    monkeypatch.setenv(CredentialsVars.DHCORE_PASSWORD.value, "password")
    core = FakeCore(basic=accepted)

    assert Identity(core).refresh() is expected
    assert core.requests[-1].kwargs["headers"] == {"Authorization": BASIC}


def test_refresh_does_not_move_to_an_empty_environment(ini) -> None:
    # The identity moved to the empty environment credentials, so the next
    # requests went out without credentials.
    ini(dhcore_access_token="A0")
    identity = Identity(FakeCore())

    with pytest.raises(ClientError, match="access_token_only does not support refresh"):
        identity.refresh()
    assert _token(identity) == "Bearer A0"


def test_invalidate_reports_credentials_that_cannot_be_fixed(ini, caplog) -> None:
    # A second 401 raised "Auth type no_auth does not support refresh" instead of UnauthorizedError.
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="used")
    identity = Identity(FakeCore())

    assert identity.invalidate(identity.authenticate()) is False
    assert identity.invalidate(identity.authenticate()) is False
    assert "could not be refreshed" in caplog.text
    assert _token(identity) == "Bearer A0"


def test_the_environment_fallback_ends_when_the_file_changes(ini, monkeypatch) -> None:
    # Once on the environment credentials, the identity never read the file again.
    path = ini(dhcore_access_token="Aold")
    monkeypatch.setenv(CredentialsVars.DHCORE_ACCESS_TOKEN.value, "Aenv")
    core = FakeCore(access={"Aenv"})
    identity = Identity(core)
    identity.refresh()
    rejected = identity.authenticate()
    path.write_text(path.read_text().replace("Aold", "Anew"))
    core.valid_access = {"Anew"}

    assert identity.invalidate(rejected) is True
    assert _token(identity) == "Bearer Anew"


def test_in_memory_credentials_are_kept_when_a_refresh_fails(ini, monkeypatch) -> None:
    # The identity went back to the file, whose refresh token was already used.
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    monkeypatch.setattr(config_file, "write_profile", Mock(side_effect=ClientError("read-only")))
    core = FakeCore(refresh={"R0"})
    identity = Identity(core)
    identity.refresh()
    core.valid_refresh = set()

    with pytest.raises(BadRequestError):
        identity.refresh()
    assert _token(identity) == "Bearer A1"


def test_configuration_from_a_refresh_applies_at_once(ini) -> None:
    # The new client id went to the file, but the next refresh used the old one.
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(refresh={"R0"})
    core.extra = {"client_id": "cli2"}
    identity = Identity(core)

    identity.refresh()
    identity.refresh()

    assert [data["client_id"] for data in core.token_requests()] == ["cli", "cli2"]
    assert identity.get_credentials_and_config()[ConfigurationVars.DHCORE_CLIENT_ID.value] == "cli2"


def test_refresh_keeps_a_valid_token_when_asked_to_check_it(ini) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    core = FakeCore(access={"A0"}, refresh={"R0"})

    assert Identity(core).refresh(check_token_validity=True) is False
    assert core.requests == [
        Sent("GET", ENDPOINT + API_AUTH_CHECK, OpsType.AUTH_VALIDATE, {"headers": {"Authorization": "Bearer A0"}})
    ]


def test_refreshed_credentials_stay_in_memory_when_the_file_cannot_be_written(ini, monkeypatch, caplog) -> None:
    # After the first failure the identity stopped writing, and refused to change profile.
    path = ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")
    content = path.read_text()
    write_profile = Mock(side_effect=ClientError("read-only"))
    monkeypatch.setattr(config_file, "write_profile", write_profile)
    identity = Identity(FakeCore(refresh={"R0"}))

    identity.refresh()
    identity.refresh()

    assert _token(identity) == "Bearer A2"
    assert identity.get_credentials_and_config()[CredentialsVars.DHCORE_REFRESH_TOKEN.value] == "R2"
    assert write_profile.call_count == 2
    assert caplog.text.count("kept in memory only: read-only") == 2
    assert path.read_text() == content
    identity.set_current_profile("test")
    assert _token(identity) == "Bearer A0"


def test_dotenv_write_saves_the_tokens_next_to_the_file_and_loads_them(ini, monkeypatch, tmp_path) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0", dotenv_write="true")
    (tmp_path / ".env").write_text("UNRELATED=keep\n")
    load_dotenv = Mock()
    monkeypatch.setattr(identity_module, "load_dotenv", load_dotenv)

    Identity(FakeCore(refresh={"R0"})).refresh()

    assert (tmp_path / ".env").read_text() == "UNRELATED=keep\nDHCORE_ACCESS_TOKEN=A1\nDHCORE_REFRESH_TOKEN=R1\n"
    load_dotenv.assert_called_once_with(tmp_path / ".env", verbose=True, override=True)


def test_a_loaded_dotenv_does_not_look_like_a_changed_file(ini, monkeypatch) -> None:
    # The file was read before loading the .env, whose other credentials made the file look changed.
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0", dotenv_write="true")

    def load_dotenv(*args, **kwargs) -> None:
        monkeypatch.setenv(CredentialsVars.S3_ACCESS_KEY_ID.value, "key")

    monkeypatch.setattr(identity_module, "load_dotenv", load_dotenv)
    core = FakeCore(refresh={"R0"})
    identity = Identity(core)
    identity.refresh()
    core.valid_refresh = set()

    with pytest.raises(BadRequestError):
        identity.refresh()


def test_dotenv_is_not_written_by_default(ini, tmp_path) -> None:
    ini(**OAUTH, dhcore_access_token="A0", dhcore_refresh_token="R0")

    Identity(FakeCore(refresh={"R0"})).refresh()

    assert not (tmp_path / ".env").exists()


def test_proxy_comes_from_dhcore_proxy(ini, monkeypatch) -> None:
    ini()
    assert Identity(FakeCore()).get_proxy() is None

    monkeypatch.setenv(ConfigurationVars.DHCORE_PROXY.value, "https://proxy.example/")
    assert Identity(FakeCore()).get_proxy() == "https://proxy.example"

    ini(dhcore_proxy="https://profile-proxy.example")
    assert Identity(FakeCore()).get_proxy() == "https://profile-proxy.example"


def test_set_current_profile_switches_profile_and_file(ini) -> None:
    path = ini()
    path.write_text(
        path.read_text() + "\n[other]\ndhcore_endpoint = https://other.example/\ndhcore_access_token = B0\n"
    )
    identity = Identity(FakeCore())

    identity.set_current_profile("other")

    assert identity.get_current_profile() == "other"
    assert identity.get_endpoint() == "https://other.example"
    assert _token(identity) == "Bearer B0"
    assert _profile(path, "DEFAULT")["current_environment"] == "other"

    with pytest.raises(ClientError, match="DHCORE_ENDPOINT"):
        identity.set_current_profile("missing")

    assert identity.get_current_profile() == "other"
    assert _profile(path, "DEFAULT")["current_environment"] == "other"


def test_set_current_profile_goes_back_to_the_file_after_the_environment_fallback(ini, monkeypatch) -> None:
    ini(dhcore_access_token="A0")
    monkeypatch.setenv(CredentialsVars.DHCORE_ACCESS_TOKEN.value, "Aenv")
    identity = Identity(FakeCore(access={"Aenv"}))
    identity.refresh()
    assert _token(identity) == "Bearer Aenv"

    identity.set_current_profile("test")

    assert _token(identity) == "Bearer A0"
