"""Unit tests for structured application logging."""

import json
import logging

import pytest

from app.core.logging import JsonFormatter, bind_request_id, reset_request_id


pytestmark = pytest.mark.unit


def test_json_formatter_includes_event_context_and_request_id() -> None:
    formatter = JsonFormatter()
    token = bind_request_id("request-123")
    try:
        record = logging.LogRecord(
            name="app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="shipment_created",
            args=(),
            exc_info=None,
        )
        record.shipment_id = "shipment-123"

        payload = json.loads(formatter.format(record))
    finally:
        reset_request_id(token)

    assert payload["events"] == "shipment_created"
    assert payload["request_id"] == "request-123"
    assert payload["shipment_id"] == "shipment-123"
    assert payload["level"] == "INFO"
