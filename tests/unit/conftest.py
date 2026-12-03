"""Testes unitários: SQLite em memória, rápido e sem depender de PostgreSQL."""

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import armario_tablets.models  # noqa: F401
from armario_tablets.database.base import Base
from armario_tablets.services.factory import build_services
from tests.schedule_helpers import NOW


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    # Recomendação do SQLAlchemy para o SAVEPOINT/transações funcionarem direito no pysqlite.
    @event.listens_for(engine, "connect")
    def _no_implicit_begin(dbapi_connection, _):
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _emit_begin(connection):
        connection.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    yield session
    session.close()


@pytest.fixture
def clock_state():
    return {"now": NOW}


@pytest.fixture
def svc(db, hardware, settings, services, clock_state):
    """Serviços com relógio controlado (o banco já foi preenchido pela fixture `services`)."""
    return build_services(
        db, hardware, settings, poll_interval_seconds=0.01, clock=lambda: clock_state["now"]
    )
