"""Bounded named-VRF route planning from one accepted inventory attempt.

The recovered IOS/IOS XE builder establishes an individual named command.
These admission, collision and budget policies are independently chosen Atlas
rules. Neither an accepted inventory nor a completed plan proves that every
VRF on a device was observed.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict

from .contracts import (CollectionError, CommandSpec, InventorySource,
                        RouteContext, safe_vrf_name)

MAX_INVENTORY_ROWS = 4096
VRF_ROUTE_EVIDENCE = ('SRC-RTE05', 'SRC-VRF01', 'SRC-VRF02')


def plan_vrf_routes(*, enabled: bool, max_vrf_routes: int,
                    inventory_status: str, inventory: dict | None = None,
                    inventory_attempt: dict | None = None,
                    inventory_attempt_index: int | None = None,
                    unavailable_reason: str | None = None) -> tuple[tuple[CommandSpec, ...], dict]:
    """Return immutable executable specs plus bounded, explicit decisions.

    Only a wholly supported successful inventory response is eligible. An
    unsupported, denied, unknown or partially parsed inventory is visible but
    cannot authorize commands. Original observed order controls the budget;
    all members of duplicate/casefold-colliding groups are withheld.
    """
    if type(enabled) is not bool:
        raise CollectionError('invalid_collect_vrf_routes')
    if type(max_vrf_routes) is not int or not 1 <= max_vrf_routes <= 64:
        raise CollectionError('invalid_max_vrf_routes')
    parsed = inventory if type(inventory) is dict else {}
    all_rows = parsed.get('rows', [])
    if type(all_rows) is not list:
        all_rows = []
    rows = all_rows[:MAX_INVENTORY_ROWS]
    recognized = parsed.get('recognized') is True
    unparsed_count = parsed.get('unparsed_count')
    skipped_internal = parsed.get('skipped_internal_count', 0)
    diagnostics = {'recognized': recognized,
                   'unparsed_count': unparsed_count if type(unparsed_count) is int else None,
                   'skipped_internal_count': skipped_internal if type(skipped_internal) is int else None,
                   'returned_row_count': len(all_rows)}

    base = None
    if type(inventory_attempt) is dict:
        attempt = inventory_attempt
        try:
            if (attempt.get('status') != 'success' or attempt.get('key') != 'vrfs'
                    or attempt.get('ordinal') != inventory_attempt_index):
                raise CollectionError('invalid_vrf_inventory_source')
            probe = InventorySource(
                command_key='vrfs', attempt_index=inventory_attempt_index,
                command=attempt.get('command'), raw_path=attempt.get('raw_path'),
                sha256=attempt.get('sha256'), row_index=0, start_line=1, end_line=1,
                snapshot_id=attempt.get('snapshot_id'), address=attempt.get('address'),
                device_attempt=attempt.get('attempt'))
            base = {key: value for key, value in asdict(probe).items()
                    if key not in ('row_index', 'start_line', 'end_line')}
        except CollectionError:
            pass

    if not enabled:
        blocked = 'policy_disabled'
    elif unavailable_reason:
        blocked = unavailable_reason
    elif inventory_status != 'success':
        blocked = 'inventory_' + inventory_status
    elif not recognized or not rows:
        blocked = 'inventory_empty_or_unknown'
    elif (type(unparsed_count) is not int or unparsed_count != 0
          or type(skipped_internal) is not int or skipped_internal != 0):
        blocked = 'inventory_incomplete'
    elif len(all_rows) > MAX_INVENTORY_ROWS:
        blocked = 'inventory_row_budget_exceeded'
    elif base is None:
        blocked = 'inventory_provenance_invalid'
    else:
        blocked = None

    names = Counter(row.get('name').casefold() for row in rows
                    if type(row) is dict and safe_vrf_name(row.get('name')))
    specs: list[CommandSpec] = []
    outcomes: list[dict] = []
    for index, row in enumerate(rows):
        row = row if type(row) is dict else {}
        name = row.get('name')
        span = row.get('source_span')
        span = span if type(span) is dict else {}
        outcome = {'row_index': index,
                   'name': name[:256] if type(name) is str else None,
                   'source_span': {key: span.get(key) if type(span.get(key)) is int else None
                                   for key in ('start_line', 'end_line')},
                   'status': 'omitted', 'reason': blocked}
        source = None
        reason = blocked
        if reason is None and not safe_vrf_name(name):
            reason = 'unsafe_vrf_name'
        if reason is None and (names[name.casefold()] != 1 or row.get('duplicate_name')
                               or row.get('conflicting_fields')):
            reason = 'ambiguous_vrf_name'
        if reason is None:
            try:
                source = InventorySource(**base, row_index=index,
                    start_line=span.get('start_line'), end_line=span.get('end_line'))
            except CollectionError:
                reason = 'inventory_row_provenance_invalid'
        if reason is None and len(specs) >= max_vrf_routes:
            reason = 'vrf_route_budget_exceeded'
        if reason is None:
            context = RouteContext('ipv4', 'vrf', name, 'show ip route vrf ' + name)
            # Identifiers never contain a device-supplied name. The local
            # inventory order and accepted count give collision-free keys.
            key = f'routes_vrf_{len(specs) + 1:04d}'
            specs.append(CommandSpec(key, (context.command,), ('identity', 'vrfs'), 'routes',
                evidence=VRF_ROUTE_EVIDENCE, context=context, inventory_source=source))
            outcome.update(status='planned', reason='accepted_inventory_observation',
                           command_key=key, context=asdict(context), inventory_source=asdict(source))
        else:
            outcome['reason'] = reason
        outcomes.append(outcome)

    omitted = len(all_rows) - len(specs)
    status = ('disabled' if not enabled else 'blocked' if blocked else
              'partial' if omitted else 'planned')
    summary = {'enabled': enabled, 'status': status,
               'reason': blocked or ('candidate_omissions' if omitted else 'accepted_inventory_observations'),
               'inventory_status': inventory_status, 'inventory_source': base,
               'inventory_diagnostics': diagnostics, 'max_vrf_routes': max_vrf_routes,
               'candidate_count': len(all_rows), 'planned_count': len(specs),
               'omitted_count': omitted, 'unlisted_candidate_count': len(all_rows) - len(rows),
               'candidate_outcomes': outcomes, 'coverage': 'observed_inventory_only'}
    return tuple(specs), summary
