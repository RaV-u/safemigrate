"""Repository package for SafeMigrate data access."""

from carrer_agent.repositories.base import SafeMigrateRepository
from carrer_agent.repositories.factory import get_repository
from carrer_agent.repositories.in_memory import InMemorySafeMigrateRepository
from carrer_agent.repositories.sql_repository import SqlSafeMigrateRepository

__all__ = [
    "InMemorySafeMigrateRepository",
    "SafeMigrateRepository",
    "SqlSafeMigrateRepository",
    "get_repository",
]
