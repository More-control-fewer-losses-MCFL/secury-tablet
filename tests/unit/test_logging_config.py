import logging

import pytest

from armario_tablets.utils.logging_config import setup_logging


@pytest.fixture(autouse=True)
def _restore_levels():
    names = ("httpx", "httpcore")
    saved = {name: logging.getLogger(name).level for name in names}
    yield
    for name, level in saved.items():
        logging.getLogger(name).setLevel(level)


def test_http_client_loggers_do_not_record_request_urls() -> None:
    setup_logging("INFO")

    for name in ("httpx", "httpcore"):
        logger = logging.getLogger(name)
        assert not logger.isEnabledFor(logging.INFO)
        assert logger.isEnabledFor(logging.WARNING)
