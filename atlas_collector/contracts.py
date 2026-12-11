"""Small public contracts shared by collection, terminal, and evidence layers."""
from __future__ import annotations
from dataclasses import dataclass, field
import re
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


def safe_vrf_name(name: object) -> bool:
    """Atlas's narrow command-argument policy, not a vendor name grammar.

    Case is preserved; the special wildcard spelling ``all`` is refused in
    every case. Inventory names remain opaque observations outside this gate.
    """
    return (type(name) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}', name) is not None
            and name.casefold() != 'all')


@dataclass(frozen=True)
class RouteContext:
    """One immutable route namespace bound to an exact reviewed command."""
    address_family: str
    routing_table: str
    vrf: str | None
    command: str

    def __post_init__(self):
        if any(type(value) is not str for value in (self.address_family, self.routing_table, self.command)):
            raise CollectionError('invalid_route_context')
        if self.address_family != 'ipv4':
            raise CollectionError('invalid_route_address_family')
        if self.routing_table == 'default':
            valid = self.vrf is None and self.command == 'show ip route'
        elif self.routing_table == 'vrf':
            valid = safe_vrf_name(self.vrf) and self.command == 'show ip route vrf ' + self.vrf
        else:
            valid = False
        if not valid:
            raise CollectionError('invalid_route_context')


@dataclass(frozen=True)
class InventorySource:
    """An exact inventory attempt and row that authorized one route command."""
    command_key: str
    attempt_index: int
    command: str
    raw_path: str
    sha256: str
    row_index: int
    start_line: int
    end_line: int
    snapshot_id: str
    address: str
    device_attempt: int

    def __post_init__(self):
        valid = (type(self.command_key) is str and type(self.command) is str
                 and self.command_key == 'vrfs'
                 and self.command in ('show vrf detail', 'show ip vrf detail')
                 and type(self.attempt_index) is int and 0 <= self.attempt_index <= 1
                 and self.command == ('show vrf detail', 'show ip vrf detail')[self.attempt_index]
                 and type(self.row_index) is int and 0 <= self.row_index < 4096
                 and type(self.start_line) is int and type(self.end_line) is int
                 and 1 <= self.start_line <= self.end_line <= 50000
                 and type(self.sha256) is str and re.fullmatch(r'[a-f0-9]{64}', self.sha256) is not None
                 and type(self.snapshot_id) is str and re.fullmatch(r'[a-f0-9]{32}', self.snapshot_id) is not None
                 and type(self.address) is str and re.fullmatch(r'[0-9a-fA-F:.]{1,45}', self.address) is not None
                 and type(self.device_attempt) is int and 1 <= self.device_attempt <= 5
                 and type(self.raw_path) is str and bool(self.raw_path)
                 and not self.raw_path.startswith('/')
                 and all(p not in ('', '.', '..') for p in self.raw_path.split('/'))
                 and not any(ord(c) < 32 or c == '\\' for c in self.raw_path))
        if not valid:
            raise CollectionError('invalid_vrf_inventory_source')


@dataclass(frozen=True)
class CommandSpec:
    key: str
    alternatives: tuple[str, ...]
    requires: tuple[str, ...] = ()
    parser: str | None = None
    required: bool = False
    evidence: tuple[str, ...] = ()
    context: RouteContext | None = None
    inventory_source: InventorySource | None = None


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
