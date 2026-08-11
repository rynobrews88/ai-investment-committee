from __future__ import annotations

from .broker import PaperBroker
from .config import Settings, settings
from .database import Database


def build_db(app_settings: Settings = settings) -> Database:
    return Database(app_settings.db_path, starting_cash=app_settings.starting_cash)


def build_paper_broker(db: Database) -> PaperBroker:
    return PaperBroker(db)
