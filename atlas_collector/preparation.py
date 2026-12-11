"""Exact session preparation commands, separate from observation command DAGs.

IOS XE accepts an empty response. IOS XR has a separate timestamp acknowledgement
branch (SRC-XRPROF07/08), narrowed here to one supported timestamp and no other
text. Profile version restrictions are Atlas policy. Width changes and privilege
escalation are outside this contract.
"""
from __future__ import annotations

from .contracts import CollectionError, Fingerprint, SessionPreparationSpec
from .profiles import resolve_plan


IOSXE_PREPARATION = (
    SessionPreparationSpec('session_paging', 'terminal length 0',
                           ('SRC-PREP01', 'SRC-PREP02', 'SRC-PREP03')),
)
IOSXR_PREPARATION = (
    SessionPreparationSpec('session_paging', 'terminal length 0',
                           ('SRC-XRPROF07', 'SRC-XRPROF08')),
)
_ALLOWED_COMMANDS = {'session_paging': 'terminal length 0'}


def resolve_preparation(identity: Fingerprint) -> tuple[SessionPreparationSpec, ...]:
    """Use the same conservative qualification boundary as observations."""
    resolve_plan(identity)
    return IOSXR_PREPARATION if identity.os == 'iosxr' else IOSXE_PREPARATION


def preparation_response(identity: Fingerprint, text: str) -> dict:
    """Separate transport framing from platform-specific acknowledgement."""
    if identity.os == 'iosxr':
        from .xr_support import paging_timestamp
        timestamp = paging_timestamp(text)
        return {'policy': 'xr_single_timestamp', 'accepted': timestamp is not None,
                'timestamp': timestamp}
    return {'policy': 'xe_empty_body', 'accepted': not text.strip()}


def validate_preparation(specs: tuple[SessionPreparationSpec, ...], *,
                         reserved=('identity',)) -> tuple[SessionPreparationSpec, ...]:
    """Validate the complete stage before sending a session-changing command.

    The exact key/command pairs are reviewed literals. This deliberately does
    not extend the observation plan's ``show`` gate to arbitrary CLI input.
    """
    if any(not isinstance(spec, SessionPreparationSpec) for spec in specs):
        raise CollectionError('invalid_preparation_spec')
    if any(not isinstance(spec.key, str) or not isinstance(spec.command, str) for spec in specs):
        raise CollectionError('unsafe_preparation_command')
    keys = [spec.key for spec in specs]
    if len(set(keys)) != len(keys) or set(keys).intersection(reserved):
        raise CollectionError('duplicate_command_key')
    if any(spec.key not in _ALLOWED_COMMANDS or _ALLOWED_COMMANDS[spec.key] != spec.command
           for spec in specs):
        raise CollectionError('unsafe_preparation_command')
    return tuple(specs)
