"""Original fixture framing for derived-model contracts; no network or parser.

Tests supply their own observed rows and expected decisions. This helper only
creates an internally consistent synthetic command envelope.
"""
from copy import deepcopy
import hashlib

from atlas_collector.provenance import ObservationIndex

SID = '1' * 32
TOKEN = '2' * 32
ADDRESS = '192.0.2.1'
ATTEMPT = 1
XE = {'vendor': 'cisco', 'os': 'iosxe', 'version': '17.9.4a',
      'model': 'C9300-24T', 'confidence': 'signature', 'evidence': []}
XR = {'vendor': 'cisco', 'os': 'iosxr', 'version': '7.8.2',
      'model': None, 'confidence': 'signature', 'evidence': []}


def capture(key, command, text, *, ordinal=0, status='success'):
    raw = text.encode('utf-8')
    sha = hashlib.sha256(raw).hexdigest()
    prefix = f'artifacts/{SID}/{hashlib.sha256(ADDRESS.encode()).hexdigest()[:24]}/{ATTEMPT}-{TOKEN}'
    return {'key': key, 'ordinal': ordinal, 'command': command, 'status': status,
            'snapshot_id': SID, 'address': ADDRESS, 'attempt': ATTEMPT,
            'text': text, 'sha256': sha, 'bytes': len(raw),
            'raw_path': f'{prefix}/{key}-{ordinal}-{sha}.bin'}


def make_device(identity=None):
    return {'fingerprint': deepcopy(identity if identity is not None else XE),
            'outcome': 'complete', 'facts': {}, 'commands': [
                {'key': 'identity', 'status': 'success', 'attempts': [
                    capture('identity', 'show version', 'Authored identity fixture\n')]}]}


def add_observation(device, key, command, parser, rows, *, status='success',
                    unparsed_count=0, text=None):
    if text is None:
        last = 1
        for row in rows:
            span = row.get('source_span') or row.get('source_lines') or {}
            end = span.get('end_line', span.get('end', 1))
            if type(end) is int and 0 < end <= 50_000:
                last = max(last, end)
        text = ''.join(f'Authored source line {i}\n' for i in range(1, last + 1))
    transport_status = 'success' if status in ('success', 'partial_parse') else status
    record = {'key': key, 'status': status,
              'attempts': [capture(key, command, text, status=transport_status)],
              'parse_diagnostics': {'parser': parser, 'attempt_index': 0,
                                    'recognized': True, 'unparsed_count': unparsed_count,
                                    'unparsed_lines': []}}
    device['commands'].append(record)
    device['facts'][key] = {'recognized': True, 'rows': deepcopy(rows),
                            'unparsed_count': unparsed_count, 'unparsed_lines': []}
    return record


def index_for(device):
    return ObservationIndex(device, snapshot_id=SID, address=ADDRESS, device_attempt=ATTEMPT)
