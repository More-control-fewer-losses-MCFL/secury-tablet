"""Configuração simples de logging (sem dados sensíveis)."""

import logging

# Bibliotecas que registram a URL completa de cada requisição em INFO. A URL do
# Apps Script é o único segredo que protege a escrita na planilha, então estas
# bibliotecas só aparecem no log a partir de WARNING.
_QUIET_LOGGERS = ("httpx", "httpcore")


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
