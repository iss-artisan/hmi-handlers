from __future__ import annotations

from fastapi import Request

from application.capability_store import CapabilityStore
from application.collect_orchestrator import CollectOrchestrator
from infrastructure.http_clients import ExternalClients


def get_clients(request: Request) -> ExternalClients:
    return request.app.state.clients


def get_capability_store(request: Request) -> CapabilityStore:
    return request.app.state.capability_store


def get_orchestrator(request: Request) -> CollectOrchestrator:
    return request.app.state.orchestrator

