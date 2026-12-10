"""Literal-address scope policy. No DNS or subnet sweep occurs implicitly."""
from __future__ import annotations
import ipaddress
from dataclasses import dataclass
from .contracts import CollectionError


def canonical_address(value: str) -> str:
    if not isinstance(value, str) or '%' in value:
        raise CollectionError('invalid_address')
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError as exc:
        raise CollectionError('invalid_address') from exc
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return str(address)


@dataclass(frozen=True)
class Scope:
    include: tuple[str, ...]
    exclude: tuple[str, ...] = ()
    max_devices: int = 256
    max_depth: int = 3

    def __post_init__(self):
        if not isinstance(self.include, (list, tuple)) or not isinstance(self.exclude, (list, tuple)):
            raise CollectionError('invalid_scope_networks')
        object.__setattr__(self, 'include', tuple(self.include))
        object.__setattr__(self, 'exclude', tuple(self.exclude))
        if not all(isinstance(n, str) for n in self.include + self.exclude):
            raise CollectionError('invalid_scope_networks')
        if not self.include:
            raise CollectionError('explicit_scope_required')
        if type(self.max_devices) is not int or not 1 <= self.max_devices <= 100_000:
            raise CollectionError('invalid_max_devices')
        if type(self.max_depth) is not int or not 0 <= self.max_depth <= 32:
            raise CollectionError('invalid_max_depth')
        try:
            for item in self.include + self.exclude:
                net = ipaddress.ip_network(item, strict=True)
                if isinstance(net, ipaddress.IPv6Network) and net.network_address.ipv4_mapped:
                    raise ValueError('mapped IPv6 scopes are ambiguous')
        except (ValueError, TypeError) as exc:
            raise CollectionError('invalid_scope_network') from exc

    def decision(self, address: str, depth: int = 0) -> str:
        try:
            addr = ipaddress.ip_address(canonical_address(address))
        except CollectionError:
            return 'invalid_address'
        if addr.is_multicast or addr.is_unspecified or addr.is_link_local:
            return 'unusable_address'
        if depth < 0 or depth > self.max_depth:
            return 'depth_limit'
        includes = [ipaddress.ip_network(v) for v in self.include]
        excludes = [ipaddress.ip_network(v) for v in self.exclude]
        if any(addr.version == n.version and addr in n for n in excludes):
            return 'excluded'
        if not any(addr.version == n.version and addr in n for n in includes):
            return 'outside_scope'
        return 'allowed'
