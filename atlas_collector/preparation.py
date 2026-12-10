"""Exact session preparation commands, separate from observation command DAGs.

Fresh source behavior is linked by the SRC-PREP evidence IDs: IOS XE uses one
pagination command, and its parser accepts only a response empty after trimming.
Requiring an already qualified IOS XE 16/17 collection profile is Atlas policy;
the recovered dispatch itself has no version predicate. Width changes and
privilege escalation are outside this contract.
"""
from __future__ import annotations

from .contracts import CollectionError, Fingerprint, SessionPreparationSpec
from .profiles import resolve_plan


IOSXE_PREPARATION = (
    SessionPreparationSpec('session_paging', 'terminal length 0',
                           ('SRC-PREP01', 'SRC-PREP02', 'SRC-PREP03')),
)
_ALLOWED_COMMANDS = {'session_paging': 'terminal length 0'}


def resolve_preparation(identity: Fingerprint) -> tuple[SessionPreparationSpec, ...]:
    """Use the same conservative qualification boundary as observations."""
    resolve_plan(identity)
    return IOSXE_PREPARATION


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
