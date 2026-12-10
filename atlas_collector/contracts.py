"""Small public contracts shared by collection, terminal, and evidence layers."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol, Callable


class CollectionError(Exception):
    """An operational failure with a safe machine-readable reason."""
    def __init__(self, reason: str, *, retryable: bool = False):
        super().__init__(reason)
        self.reason, self.retryable = reason, retryable


@dataclass(frozen=True)
class CommandResult:
    command: str
    status: str  # success, unsupported, denied, timeout, disconnected, limit, cancelled
    raw: bytes
    text: str
    duration_ms: int = 0
    pages: int = 0
    error: str | None = None
    # Raw bytes are channel application data, not encrypted SSH packets.


class DeviceSession(Protocol):
    async def open(self) -> None: ...
    async def execute(self, command: str) -> CommandResult: ...
    async def close(self) -> None: ...


@dataclass(frozen=True)
class CommandSpec:
    key: str
    alternatives: tuple[str, ...]
    requires: tuple[str, ...] = ()
    parser: str | None = None
    required: bool = False
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class SessionPreparationSpec:
    """One reviewed session-only command, without a fact parser or alternatives."""
    key: str
    command: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Fingerprint:
    vendor: str | None = None
    os: str | None = None
    version: str | None = None
    model: str | None = None
    confidence: str = 'unknown'
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Lease:
    snapshot_id: str
    address: str
    token: str
    attempt: int
    depth: int
    deadline: float


@dataclass(frozen=True)
class Neighbor:
    address: str
    protocol: str
    command_key: str
    remote_name: str | None = None
    local_port: str | None = None
    remote_port: str | None = None


@dataclass
class DeviceResult:
    address: str
    fingerprint: Fingerprint
    outcome: str
    commands: list[dict] = field(default_factory=list)
    neighbors: list[Neighbor] = field(default_factory=list)
    facts: dict = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
