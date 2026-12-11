"""Explicit policy validation before live connections or persisted work."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
from .contracts import CollectionError
from .scope import Scope, canonical_address


@dataclass(frozen=True)
class Config:
    seeds: tuple[str, ...]
    scope: Scope
    concurrency: int = 4
    max_attempts: int = 2
    lease_seconds: float = 60
    command_timeout: float = 30
    idle_timeout: float = 10
    connect_timeout: float = 10
    device_timeout: float = 180
    max_bytes: int = 2_000_000
    max_pages: int = 100
    port: int = 22
    username: str = ''
    known_hosts: str = ''
    password_env: str = 'ATLAS_SSH_PASSWORD'
    client_keys: tuple[str, ...] = ()
    expand_neighbors: bool = True
    collect_vrf_routes: bool = False
    max_vrf_routes: int = 16

    def __post_init__(self):
        bounds = {'concurrency': (1, 64), 'max_attempts': (1, 5), 'max_bytes': (256, 16_000_000),
                  'max_pages': (0, 1000), 'port': (1, 65535), 'max_vrf_routes': (1, 64)}
        for name, (low, high) in bounds.items():
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise CollectionError('invalid_' + name)
        for name in ('lease_seconds', 'command_timeout', 'idle_timeout', 'connect_timeout', 'device_timeout'):
            value = getattr(self, name)
            if type(value) not in (float, int) or not 0.05 <= value <= 3600:
                raise CollectionError('invalid_' + name)
        if self.lease_seconds < 0.3:
            raise CollectionError('lease_too_short')
        if not isinstance(self.scope, Scope):
            raise CollectionError('invalid_scope')
        if not isinstance(self.seeds, (list, tuple)) or not self.seeds or len(self.seeds) > self.scope.max_devices:
            raise CollectionError('invalid_seed_count')
        for seed in self.seeds:
            if self.scope.decision(seed) != 'allowed':
                raise CollectionError('seed_' + self.scope.decision(seed))
        if not isinstance(self.username, str) or any(ord(c) < 32 for c in self.username):
            raise CollectionError('invalid_username')
        if not isinstance(self.known_hosts, str):
            raise CollectionError('invalid_known_hosts')
        if not isinstance(self.client_keys, (list, tuple)) or not all(isinstance(k, str) and k for k in self.client_keys):
            raise CollectionError('invalid_client_keys')
        if type(self.expand_neighbors) is not bool:
            raise CollectionError('invalid_expand_neighbors')
        if type(self.collect_vrf_routes) is not bool:
            raise CollectionError('invalid_collect_vrf_routes')
        if not isinstance(self.password_env, str) or not self.password_env.replace('_', '').isalnum():
            raise CollectionError('invalid_password_environment_name')

    @property
    def digest(self) -> str:
        # Secrets are not part of the config, only their external references.
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()

    def require_live(self):
        if not self.username:
            raise CollectionError('username_required')
        if not self.known_hosts or not Path(self.known_hosts).is_file():
            raise CollectionError('trusted_known_hosts_required')
        for key in self.client_keys:
            if not Path(key).is_file():
                raise CollectionError('client_key_not_found')

    @classmethod
    def load(cls, path: Path):
        try:
            raw = json.loads(Path(path).read_text(encoding='utf-8'))
        except (ValueError, UnicodeError) as exc:
            raise CollectionError('invalid_config_json') from exc
        if not isinstance(raw, dict):
            raise CollectionError('config_object_required')
        allowed = set(cls.__dataclass_fields__)
        if set(raw) - allowed:
            raise CollectionError('unknown_config_fields')
        seeds = raw.get('seeds')
        if not isinstance(seeds, list) or not all(isinstance(s, str) for s in seeds):
            raise CollectionError('invalid_seeds')
        raw['seeds'] = tuple(canonical_address(s) for s in seeds)
        scope_raw = raw.get('scope')
        if not isinstance(scope_raw, dict):
            raise CollectionError('explicit_scope_required')
        if set(scope_raw) - {'include', 'exclude', 'max_devices', 'max_depth'}:
            raise CollectionError('unknown_scope_fields')
        scope_raw = dict(scope_raw)
        for key in ('include', 'exclude'):
            if key in scope_raw:
                if not isinstance(scope_raw[key], list) or not all(isinstance(n, str) for n in scope_raw[key]):
                    raise CollectionError('invalid_scope_networks')
                scope_raw[key] = tuple(scope_raw[key])
        if 'include' not in scope_raw:
            raise CollectionError('explicit_scope_required')
        raw['scope'] = Scope(**scope_raw)
        if 'client_keys' in raw:
            if not isinstance(raw['client_keys'], list) or not all(isinstance(k, str) and k for k in raw['client_keys']):
                raise CollectionError('invalid_client_keys')
            raw['client_keys'] = tuple(raw['client_keys'])
        # Paths are interpreted relative to config file, not process cwd.
        for field_name in ('known_hosts',):
            if field_name in raw and not isinstance(raw[field_name], str):
                raise CollectionError('invalid_' + field_name)
            if raw.get(field_name):
                raw[field_name] = str((Path(path).resolve().parent / raw[field_name]).resolve())
        raw['client_keys'] = tuple(str((Path(path).resolve().parent / v).resolve()) for v in raw.get('client_keys', ()))
        return cls(**raw)
