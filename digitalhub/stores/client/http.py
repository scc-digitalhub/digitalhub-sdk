# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import typing
from typing import Any, NoReturn

import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import HTTPError, JSONDecodeError, RequestException
from requests.exceptions import Timeout as RequestsTimeout

from digitalhub.stores.client.common.enums import OpsType
from digitalhub.stores.client.common.logger import log_request_response
from digitalhub.utils.exceptions import (
    BackendError,
    BadRequestError,
    EntityAlreadyExistsError,
    EntityNotExistsError,
    ForbiddenError,
    MissingSpecError,
    UnauthorizedError,
)
from digitalhub.utils.logger.logger import get_logger

if typing.TYPE_CHECKING:
    from requests import Response

logger = get_logger(__name__)

# Seconds a request waits for an answer, unless it sets its own timeout.
REQUEST_TIMEOUT = 60


class HttpTransport:
    """A pool of connections, shared by the clients and the identity of a session."""

    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.mount("http://", HTTPAdapter(pool_connections=10, pool_maxsize=20))
        self._session.mount("https://", HTTPAdapter(pool_connections=10, pool_maxsize=20))

    def send(
        self,
        method: str,
        url: str,
        operation: OpsType = OpsType.HTTP_REQUEST,
        attempt: int = 1,
        **kwargs: Any,
    ) -> Response:
        """
        Send a request and log it; ``kwargs`` go to ``requests``, with ``REQUEST_TIMEOUT`` if they set no timeout.

        Connection errors and timeouts become the SDK errors; the response is returned as it is.
        """
        if kwargs.get("timeout") is None:
            kwargs["timeout"] = REQUEST_TIMEOUT
        try:
            response = self._session.request(method, url, **kwargs)
        except RequestsTimeout as error:
            raise TimeoutError("Request to DHCore backend timed out.") from error
        except RequestsConnectionError as error:
            raise ConnectionError("Unable to connect to DHCore backend.") from error
        except RequestException as error:
            raise BackendError(f"Some error occurred. {error}") from error
        log_request_response(logger, response, operation=operation, attempt=attempt)
        return response


def raise_for_response_error(response: Response) -> None:
    """Raise the SDK error matching an unsuccessful response."""
    try:
        response.raise_for_status()
    except HTTPError as error:
        _raise_backend_error(response, error)


def parse_response_json(response: Response) -> Any:
    """Return the JSON body of a successful response; an empty body is an empty dict."""
    try:
        return response.json()
    except JSONDecodeError:
        if response.text == "":
            return {}
        raise BackendError("Backend response could not be parsed.")


def _raise_backend_error(response: Response, error: HTTPError) -> NoReturn:
    text = response.text
    msg_suffix = f"Response: {text}."

    if response.status_code == 400:
        if "missing spec" in text:
            raise MissingSpecError(f"Missing spec in backend. {msg_suffix}") from error
        if "Duplicated entity" in text:
            raise EntityAlreadyExistsError(f"Entity already exists. {msg_suffix}") from error
        raise BadRequestError(f"Bad request. {msg_suffix}") from error

    if response.status_code == 401:
        raise UnauthorizedError(f"Unauthorized. {msg_suffix}") from error

    if response.status_code == 403:
        raise ForbiddenError(f"Forbidden. {msg_suffix}") from error

    if response.status_code == 404:
        if "No such " in text:
            raise EntityNotExistsError(f"Entity does not exists. {msg_suffix}") from error
        raise BackendError(f"Not found. {msg_suffix}") from error

    raise BackendError(f"Backend error. {msg_suffix}") from error
