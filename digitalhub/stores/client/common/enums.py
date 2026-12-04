# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from enum import Enum


class AuthType(Enum):
    """
    Authentication types.
    """

    BASIC = "basic"
    OAUTH2 = "oauth2"
    EXCHANGE = "exchange"
    ACCESS_TOKEN = "access_token_only"
    NO_AUTH = "no_auth"


class ConfigurationVars(Enum):
    """
    List of supported configuration variables.
    """

    # Configuration
    DH_CONFIG = "DH_CONFIG"

    # S3
    S3_ENDPOINT_URL = "AWS_ENDPOINT_URL"
    S3_ENDPOINT_URL_STS = "AWS_ENDPOINT_URL_STS"
    S3_REGION = "AWS_REGION"
    S3_SIGNATURE_VERSION = "S3_SIGNATURE_VERSION"
    S3_PATH_STYLE = "S3_PATH_STYLE"
    S3_BUCKET = "S3_BUCKET"

    # SQL
    DB_HOST = "DB_HOST"
    DB_PORT = "DB_PORT"
    DB_DATABASE = "DB_DATABASE"
    DB_PLATFORM = "DB_PLATFORM"
    DB_PG_SCHEMA = "DB_SCHEMA"

    # DHCORE
    DHCORE_ENDPOINT = "DHCORE_ENDPOINT"
    DHCORE_ISSUER = "DHCORE_ISSUER"
    DHCORE_WORKFLOW_IMAGE = "DHCORE_WORKFLOW_IMAGE"
    DHCORE_CLIENT_ID = "DHCORE_CLIENT_ID"
    DEFAULT_FILES_STORE = "DHCORE_DEFAULT_FILES_STORE"
    DH_PROJECTS = "DH_PROJECTS"
    DHCORE_NAME = "DHCORE_NAME"
    DHCORE_NAMESPACE = "DHCORE_NAMESPACE"
    DHCORE_PROXY = "DHCORE_PROXY"
    DHCORE_VERSION = "DHCORE_VERSION"

    # OAUTH2
    OAUTH2_TOKEN_ENDPOINT = "OAUTH2_TOKEN_ENDPOINT"

    # DOTENV
    DOTENV_WRITE = "DOTENV_WRITE"


class CredentialsVars(Enum):
    """
    List of supported credential variables.
    """

    # S3
    S3_ACCESS_KEY_ID = "AWS_ACCESS_KEY_ID"
    S3_SECRET_ACCESS_KEY = "AWS_SECRET_ACCESS_KEY"
    S3_SESSION_TOKEN = "AWS_SESSION_TOKEN"
    S3_CREDENTIALS_EXPIRATION = "AWS_CREDENTIALS_EXPIRATION"

    # S3 Role-based credentials
    S3_ROLE_ARN = "AWS_ROLE_ARN"
    S3_WEB_IDENTITY_TOKEN_FILE = "AWS_WEB_IDENTITY_TOKEN_FILE"
    S3_WEB_IDENTITY_TOKEN = "AWS_WEB_IDENTITY_TOKEN"

    # SQL
    DB_USERNAME = "DB_USERNAME"
    DB_PASSWORD = "DB_PASSWORD"

    # DHCORE
    DHCORE_USER = "DHCORE_USER"
    DHCORE_PASSWORD = "DHCORE_PASSWORD"
    DHCORE_ACCESS_TOKEN = "DHCORE_ACCESS_TOKEN"
    DHCORE_REFRESH_TOKEN = "DHCORE_REFRESH_TOKEN"
    DHCORE_PERSONAL_ACCESS_TOKEN = "DHCORE_PERSONAL_ACCESS_TOKEN"
    DHCORE_EXPIRES_IN = "DHCORE_EXPIRES_IN"
    DHCORE_ID_TOKEN = "DHCORE_ID_TOKEN"


class OpsType(Enum):
    """Observable operation types for backend requests."""

    HTTP_REQUEST = "http.request"
    AUTH_REFRESH = "auth.refresh"
    AUTH_DISCOVERY = "auth.discovery"
    AUTH_VALIDATE = "auth.validate"
