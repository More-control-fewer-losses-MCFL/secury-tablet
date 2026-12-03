"""Envio de e-mails de aviso pelo mesmo app da Web do Apps Script da planilha.

O Apps Script (MailApp) manda o e-mail com a conta dona do script. O servidor só pede o
envio: quem conhece a URL mas não a senha (`NOTIFY_EMAIL_TOKEN`) não consegue mandar
e-mail. O envio é melhor esforço e roda em segundo plano: uma falha aqui nunca desfaz uma
manutenção nem um agendamento.
"""

import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import httpx

from armario_tablets.config import Settings
from armario_tablets.integrations.google_tablet_sheet import WEBAPP_PREFIX, post_to_webapp

logger = logging.getLogger(__name__)

# Chamado com (chave da mensagem, enviou?) quando cada envio termina.
ResultCallback = Callable[[int, bool], None]


@dataclass(frozen=True)
class EmailMessage:
    key: int  # identifica a mensagem para quem pediu o envio (ex.: id do aviso)
    to: str
    subject: str
    body: str


class AppsScriptMailer:
    def __init__(
        self,
        url: str | None,
        token: str | None,
        *,
        transport=None,
        background: bool = True,
        timeout: float = 15.0,
    ) -> None:
        self._url = url if url and url.startswith(WEBAPP_PREFIX) else None
        self._token = token or None
        self._transport = transport
        self._background = background
        self._timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings, **kwargs) -> "AppsScriptMailer":
        url = settings.tablets_sheets_webapp_url
        token = settings.notify_email_token
        return cls(
            url.get_secret_value() if url else None,
            token.get_secret_value() if token else None,
            **kwargs,
        )

    @property
    def enabled(self) -> bool:
        return self._url is not None and self._token is not None

    def send_in_background(
        self, messages: Sequence[EmailMessage], on_result: ResultCallback | None = None
    ) -> None:
        """Melhor esforço: nunca levanta erro e nunca atrasa quem pediu."""
        if not messages:
            return
        if not self.enabled:
            self._report(messages, on_result, ok=False)
            return
        if self._background:
            threading.Thread(
                target=self._run, args=(list(messages), on_result), daemon=True
            ).start()
        else:
            self._run(list(messages), on_result)

    def _run(self, messages: list[EmailMessage], on_result: ResultCallback | None) -> None:
        reported = 0
        try:
            with httpx.Client(
                timeout=self._timeout, follow_redirects=False, transport=self._transport
            ) as client:
                for message in messages:
                    ok = self._send_one(client, message)
                    reported += 1
                    self._report([message], on_result, ok=ok)
        except Exception:
            logger.exception("Falha inesperada no envio de e-mails de aviso.")
            self._report(messages[reported:], on_result, ok=False)

    def _send_one(self, client: httpx.Client, message: EmailMessage) -> bool:
        payload = {
            "token": self._token,
            "email": {"to": message.to, "subject": message.subject, "body": message.body},
        }
        try:
            post_to_webapp(client, self._url, payload)
        except (httpx.HTTPError, OSError, ValueError):
            # Sem detalhes: a mensagem original pode conter a URL secreta.
            logger.warning("O e-mail de aviso %s não foi confirmado pelo Apps Script.", message.key)
            return False
        return True

    @staticmethod
    def _report(
        messages: Sequence[EmailMessage], on_result: ResultCallback | None, *, ok: bool
    ) -> None:
        if on_result is None:
            return
        for message in messages:
            try:
                on_result(message.key, ok)
            except Exception:
                logger.exception("Falha ao registrar o resultado do e-mail de aviso.")
