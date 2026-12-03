"""Exceções de negócio. A API converte cada uma em um status HTTP."""


class AppError(Exception):
    """Base de todos os erros esperados da aplicação."""


class ProfessorNotFoundError(AppError):
    """Crachá não cadastrado."""


class ProfessorInactiveError(AppError):
    """Cadastro do professor está inativo."""


class InsufficientAvailabilityError(AppError):
    """Mais tablets solicitados do que disponíveis."""


class CabinetNotFoundError(AppError):
    """Armário não cadastrado."""


class CabinetBusyError(AppError):
    """Já existe uma retirada em andamento neste armário."""


class SessionNotFoundError(AppError):
    """Solicitação não encontrada."""


class InvalidSessionStateError(AppError):
    """Operação não permitida no estado atual da solicitação."""


class LockError(AppError):
    """Fechadura não confirmou o comando (erro ou timeout)."""


class ReaderError(AppError):
    """Leitor de crachá/tablets falhou."""


class InvalidUidError(AppError):
    """UID com formato inválido."""


class ProfessorSourceUnavailableError(AppError):
    """The configured read-only professor source is unavailable."""


class ProfessorImportInvalidError(AppError):
    """Invalid or ambiguous professor data; nothing is imported."""


class ProfessorImportConflictError(AppError):
    """An imported badge belongs to another local professor."""


class ProfessorLoginInvalidError(AppError):
    """Generic login error that does not disclose account existence or status."""


class ProfessorEmailRequiredError(AppError):
    """O cadastro novo precisa do e-mail de contato."""


class ProfessorDeletionBlockedError(AppError):
    """O professor ainda tem tablet retirado ou retirada em andamento."""


class ProfessorRegistrationConflictError(AppError):
    """Matrícula ou crachá já vinculado a um cadastro."""


class ProfessorCredentialsConflictError(AppError):
    """A username already belongs to a different professor."""


class RfidImportInvalidError(AppError):
    """Cabeçalho ou tamanho da fonte RFID incompatível."""


class RfidSourceUnavailableError(AppError):
    """Exportação do Google Sheets temporariamente indisponível."""


class RfidSourceUnconfiguredError(AppError):
    """IDs da planilha e das abas RFID ausentes ou inválidos."""


class TabletImportInvalidError(AppError):
    """Aba Tablets com cabeçalho, tamanho ou linhas inválidas; nada é importado."""


class TabletImportConflictError(AppError):
    """Etiqueta já usada por outro tablet, ou troca de etiqueta de tablet retirado."""


class TabletSheetUnavailableError(AppError):
    """Planilha dos tablets não respondeu (leitura ou atualização)."""


class TabletSheetUnconfiguredError(AppError):
    """Falta configurar a planilha dos tablets."""


class TabletNotFoundError(AppError):
    """Tablet não cadastrado."""


class MaintenanceDateError(AppError):
    """Data de saída ou de devolução da manutenção fora do permitido."""


class TabletStateError(AppError):
    """A operação não é permitida no estado atual do tablet."""


class NotificationNotFoundError(AppError):
    """Aviso não encontrado (ou de outro professor)."""


class BookingNotFoundError(AppError):
    """Agendamento não encontrado."""


class BookingForbiddenError(AppError):
    """O agendamento pertence a outro professor."""


class BookingInvalidError(AppError):
    """Data ou horário fora do que pode ser agendado."""


class BookingUnavailableError(AppError):
    """Não há tablets livres suficientes (ou o professor já tem reserva) nesse horário."""


class BookingStateError(AppError):
    """O agendamento não permite esta operação no estado atual."""
