# SPDX-FileCopyrightText: © 2025 DSLab - Fondazione Bruno Kessler
#
# SPDX-License-Identifier: Apache-2.0

from digitalhub.stores.client.common.utils import sanitize_endpoint


def test_sanitize_endpoint_strips_whitespace_before_validation() -> None:
    assert sanitize_endpoint(" https://example.test/ ") == "https://example.test"
