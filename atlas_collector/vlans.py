"""Independent parser for the bounded IOS XE VLAN brief table contract.

Column widths, name continuations, and split name/status records are grounded
in retained source evidence. Atlas accepts VLAN IDs 1..4094; the recovered
schema admits 4095 too. Header-only output has no established empty-success
grammar. Port membership is deliberately outside this command's normalized
contract: trailing text is retained by the caller's raw transcript, never
presented as an empty or complete membership list.
"""
from __future__ import annotations

import re


_HEADER = re.compile(
    r'^(?P<indent> *)(?P<vlan>VLAN) +(?P<name>Name) +(?P<status>Status)'
    r'(?: +(?P<ports>Ports))? *$', re.I)
_SEPARATOR = re.compile(r'^ *-+(?: +-+)+ *$')
_SECTION = re.compile(r'^(?:VLAN\b|Primary\b|Secondary\b|Remote +SPAN\b)', re.I)
_STATUS = re.compile(r'^[A-Za-z][A-Za-z0-9_/-]{0,63}$')
_SPLIT_NAME = re.compile(r'^ *(?P<id>[0-9]+) +(?P<name>\S+) *$')
_SPLIT_STATUS = re.compile(r'^ +(?P<status>(?:act|sus)[A-Za-z0-9_/-]+)(?: +.*)?$', re.I)
_INACTIVE = frozenset({
    'suspended', 'act/lshut', 'sus/lshut', 'act/ishut', 'sus/ishut',
    'act/unsup', 'sus/unsup',
})
_MAX_INPUT_CHARACTERS = 2_000_000
_MAX_LINES = 50_000
_MAX_ROWS = 4096


def parse_vlans(text: str) -> dict:
    """Return observed VLAN identity and state with bounded diagnostics.

    Names may contain spaces inside their header-defined column. A wrapped
    name is joined only when the preceding name fragment fills that column,
    the next line is adjacent, and its ID/status cells are blank. A name on
    its own line requires an immediately following indented act*/sus* status.
    Unsupported headings and unrelated text fence the table until a fresh
    header. Malformed numeric rows fence only that record so valid siblings
    remain usable. Repeated IDs retain each observation and report ambiguity.

    Blank names remain None. Unrecognized status tokens are retained with
    status_normalized='unknown' and a diagnostic. At most 100 diagnostics of
    512 characters are retained; unparsed_count records the full count.
    Inputs above two million characters or 50,000 lines are rejected whole;
    after 4096 complete rows, further records are omitted with a diagnostic.
    """
    rows: list[dict] = []
    diagnostics: list[str] = []
    diagnostic_count = 0
    columns: tuple[int, int, int, int | None] | None = None
    current: dict | None = None
    pending: dict | None = None
    name_may_continue = False
    separator_allowed = False
    previous: dict[int, dict] = {}

    def note(message: str, line_number: int) -> None:
        nonlocal diagnostic_count
        diagnostic_count += 1
        if len(diagnostics) < 100:
            diagnostics.append(f'Line {line_number}: {message}'[:512])

    def finish() -> None:
        nonlocal current, pending, name_may_continue
        if pending is not None:
            note('Incomplete VLAN record: missing adjacent status line',
                 pending['source_span']['start_line'])
        if current is not None:
            vlan_id = current['vlan_id']
            seen = previous.get(vlan_id)
            if seen is not None:
                line_number = current['source_span']['start_line']
                note(f'Duplicate VLAN ID: {vlan_id}', line_number)
                for key in ('name', 'status'):
                    value = current[key]
                    if key == 'status':
                        value = value.lower()
                    if value is not None and seen[key] is not None and value != seen[key]:
                        note(f'Conflicting VLAN {key} for ID {vlan_id}', line_number)
                    elif seen[key] is None:
                        seen[key] = value
            else:
                previous[vlan_id] = {'name': current['name'],
                                     'status': current['status'].lower()}
            rows.append(current)
        current = pending = None
        name_may_continue = False

    def vlan_number(value: str, line_number: int) -> int | None:
        # Bound conversion before int(), including a row with thousands of digits.
        if not re.fullmatch(r'[0-9]{1,4}', value) or not 1 <= int(value) <= 4094:
            note('VLAN ID outside Atlas range 1..4094: ' + value, line_number)
            return None
        return int(value)

    def new_row(vlan_id: int, name: str, status: str, start: int, end: int) -> dict:
        normalized = ('active' if status.lower() == 'active' else
                      'inactive' if status.lower() in _INACTIVE else 'unknown')
        if normalized == 'unknown':
            note('Unrecognized VLAN status: ' + status, end)
        return {'vlan_id': vlan_id, 'name': name or None, 'status': status,
                'status_normalized': normalized,
                'source_span': {'start_line': start, 'end_line': end}}

    if len(text) > _MAX_INPUT_CHARACTERS:
        note('VLAN input exceeds 2000000 characters; entire input omitted', 1)
        return {'rows': [], 'recognized': False, 'unparsed_lines': diagnostics,
                'unparsed_count': diagnostic_count}
    lines = text.splitlines()
    if len(lines) > _MAX_LINES:
        note('VLAN input exceeds 50000 lines; entire input omitted', 1)
        return {'rows': [], 'recognized': False, 'unparsed_lines': diagnostics,
                'unparsed_count': diagnostic_count}

    for number, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if not stripped:
            finish()
            continue
        if len(raw) > 4096 or any(ord(c) < 32 or ord(c) == 127 for c in raw):
            if (current is not None and name_may_continue and columns is not None and
                    not raw[:columns[1]].strip()):
                # A discarded continuation could contain more of the name. Do
                # not publish only its earlier fragment as a complete field.
                current = None
            finish()
            columns = None
            note('Unsupported VLAN line length or control character', number)
            continue

        header = _HEADER.fullmatch(raw)
        if header:
            finish()
            id_column, name_column, status_column = (header.start(key)
                                                      for key in ('vlan', 'name', 'status'))
            ports_column = header.start('ports') if header.group('ports') else None
            if (id_column > 64 or name_column - id_column > 32 or
                    not 4 <= status_column - name_column <= 256 or
                    (ports_column is not None and ports_column - status_column > 64)):
                columns = None
                note('VLAN header columns exceed supported widths', number)
            else:
                columns = (id_column, name_column, status_column, ports_column)
                separator_allowed = True
            continue

        if _SECTION.match(stripped):
            finish()
            columns = None
            note('Unsupported VLAN table or auxiliary section: ' + stripped, number)
            continue

        if columns is None:
            note('Line outside a supported VLAN table: ' + stripped, number)
            continue

        if _SEPARATOR.fullmatch(raw) and separator_allowed:
            separator_allowed = False
            continue
        separator_allowed = False
        id_column, name_column, status_column, ports_column = columns

        if pending is not None:
            continuation = _SPLIT_STATUS.fullmatch(raw)
            if continuation and _STATUS.fullmatch(continuation['status']):
                current = new_row(pending['vlan_id'], pending['name'],
                                  continuation['status'],
                                  pending['source_span']['start_line'], number)
                pending = None
                name_may_continue = False
                continue
            finish()

        if stripped[:1].isdigit():
            finish()
            if len(rows) >= _MAX_ROWS:
                note('VLAN record limit 4096 reached; remaining input omitted', number)
                break
            id_text = raw[id_column:name_column].strip()
            aligned = not raw[:id_column].strip() and bool(re.fullmatch(r'[0-9]+', id_text))
            # Status is a complete token beginning at its header column. The
            # unmodeled trailing column must never truncate a future token.
            status_text = (raw[status_column:].split(maxsplit=1)[0]
                           if raw[status_column:].strip() else '')
            name = raw[name_column:status_column].strip()
            if aligned and _STATUS.fullmatch(status_text):
                vlan_id = vlan_number(id_text, number)
                if vlan_id is not None:
                    current = new_row(vlan_id, name, status_text, number, number)
                    name_may_continue = (bool(name) and
                                         len(raw[name_column:status_column].rstrip()) ==
                                         status_column - name_column)
                continue

            split = _SPLIT_NAME.fullmatch(raw)
            if split and len(split['name']) <= 256:
                vlan_id = vlan_number(split['id'], number)
                if vlan_id is not None:
                    pending = {'vlan_id': vlan_id, 'name': split['name'],
                               'source_span': {'start_line': number, 'end_line': number}}
                continue
            note('Malformed VLAN row: ' + stripped, number)
            continue

        if current is not None and not raw[:name_column].strip():
            name_fragment = raw[name_column:status_column].strip()
            status_cell = (raw[status_column:ports_column] if ports_column is not None
                           else raw[status_column:])
            tail = raw[ports_column:] if ports_column is not None else ''
            if name_fragment and name_may_continue and not status_cell.strip():
                joined_name = (current['name'] or '') + name_fragment
                if len(joined_name) <= 256:
                    current['name'] = joined_name
                    current['source_span']['end_line'] = number
                    name_may_continue = (len(raw[name_column:status_column].rstrip()) ==
                                         status_column - name_column)
                    continue
                note('VLAN name exceeds the supported length', number)
                # The incomplete name must not masquerade as a complete observation.
                current = None
                name_may_continue = False
                continue
            if not name_fragment and not status_cell.strip() and tail.strip():
                # A header-labelled trailing column is ignored, not normalized as
                # port membership. Its contents cannot extend the VLAN name.
                current['source_span']['end_line'] = number
                name_may_continue = False
                continue

        finish()
        columns = None
        note('Unrecognized VLAN line: ' + stripped, number)

    finish()
    return {'rows': rows, 'recognized': bool(rows), 'unparsed_lines': diagnostics,
            'unparsed_count': diagnostic_count}
