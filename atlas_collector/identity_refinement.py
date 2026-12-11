"""Conservative XR model refinement from already attributed inventory.

The recovered XR initialization task reads inventory and uses its first chassis
description/PID. Atlas deliberately derives after its existing collection plan,
matches the whole word ``chassis``, and requires exactly one supported record.
Its narrow name grammar and component refusal do not qualify Cisco hardware.
It preserves the banner fingerprint, platform admission and command plan. This
module is independent code; it issues no command and executes no vendor source.
"""
from __future__ import annotations

import re

from .contracts import CollectionError, Fingerprint
from .profiles import resolve_plan
from .provenance import ObservationIndex

MAX_CANDIDATES = 32
MAX_REASONS = 16
_CHASSIS = re.compile(r'\bchassis\b', re.I)
_PRODUCT_ID = re.compile(r'[A-Za-z0-9_./+=-]{1,256}')
_CHASSIS_NAME = re.compile(r'(?:chassis|(?:rack|chassis) (0|[1-9][0-9]{0,3}))', re.I | re.A)
_COMPONENT = re.compile(
    r'\b(?:fans?|fan[ _-]*trays?|power[ _-]*suppl(?:y|ies)|psus?|'
    r'line[ _-]*cards?|route[ _-]*processors?|modules?|transceivers?|'
    r'adapters?|sensors?|controllers?)\b', re.I)


def _text(value, limit: int, *, blank=False) -> bool:
    return (type(value) is str and len(value) <= limit
            and (blank or bool(value.strip()))
            and not any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value))


def derive_identity_refinement(identity: dict, index: ObservationIndex) -> dict:
    """Return a bounded model candidate without changing either input.

``candidate_count`` counts rows with an eligible whole-word chassis description,
including malformed or missing-PID rows. ``candidates`` contains only safe,
attributed projections; a missing PID is represented by ``None``. Their omission
count includes malformed rows and the display limit. All rows are examined up to
the ObservationIndex budget, so a later conflict cannot hide behind that limit.

    Promotion also requires exact case-insensitive ``Chassis``, ``Chassis <n>``
    or ``Rack <n>`` with one ASCII space and canonical decimal n in 0..4095.
    Clear component descriptions (for example chassis fan tray) remain candidates.
    These are independently chosen Atlas forms, not Cisco-wide completeness.

    An effective model exists only for fully consumed, valid inventory with one
    supported record and a nonblank PID. It can fill an unobserved banner model or
    corroborate an exactly equal one. It describes the supported inventory-based
    observation, not hardware qualification. Partial, conflicting or absent
    evidence never authorizes a merged model. base_model is not itself a new result.
"""
    identity = identity if type(identity) is dict else {}
    supplied_model = identity.get('model')
    base_model = supplied_model if _text(supplied_model, 256) else None
    result = {
        'schema_version': 1, 'key': 'identity_refinement',
        'policy': 'xr_inventory_chassis_v1', 'status': 'not_applicable',
        'base_model': base_model, 'effective_model': None, 'basis': None,
        'dependencies': [], 'candidates': [], 'candidate_count': 0,
        'omitted_candidates': 0, 'reasons': [], 'provenance': [],
    }

    def reason(code: str):
        if code not in result['reasons'] and len(result['reasons']) < MAX_REASONS:
            result['reasons'].append(code)

    if identity.get('vendor') != 'cisco' or identity.get('os') != 'iosxr':
        reason('family_not_applicable')
        return result
    version = identity.get('version')
    if (identity.get('confidence') != 'signature' or not _text(version, 128)):
        reason('identity_not_qualified')
        return result
    try:
        # Reuse admission syntax without changing or authorizing the base identity.
        resolve_plan(Fingerprint(vendor='cisco', os='iosxr', version=version))
    except CollectionError:
        reason('identity_not_qualified')
        return result

    inventory = index.get('inventory', commands=('show inventory all',), parser='xr_inventory')
    result['dependencies'] = [inventory.summary('required')]
    result['status'] = 'blocked'
    if inventory.state not in ('observed', 'partial'):
        reason('inventory_' + inventory.state)
        return result
    if supplied_model is not None and base_model is None:
        reason('invalid_base_model')
        return result

    result['status'] = 'partial'
    if inventory.state == 'partial':
        reason('inventory_partial_parse')

    valid_rows = True
    promotion_supported = True
    seen = set()
    product_ids = set()
    selected = None
    for row_index, row in enumerate(inventory.rows):
        description = row.get('description')
        description_valid = description is None or _text(description, 2048, blank=True)
        eligible = description_valid and description is not None and _CHASSIS.search(description) is not None
        if eligible:
            result['candidate_count'] += 1
        name, product_id = row.get('name'), row.get('product_id')
        fields_valid = (_text(name, 512) and description_valid
                        and (product_id is None or
                             (type(product_id) is str and _PRODUCT_ID.fullmatch(product_id) is not None)))
        try:
            source = inventory.source(row_index)
        except CollectionError:
            source = None
            reason('invalid_inventory_row_provenance')
        if not fields_valid or source is None:
            valid_rows = False
            reason('malformed_chassis_candidate' if eligible else 'malformed_inventory_row')
            continue
        if not eligible:
            continue

        candidate = {'row_index': row_index, 'name': name,
                     'product_id': product_id, 'source': source}
        if len(result['candidates']) < MAX_CANDIDATES:
            result['candidates'].append(candidate)
        identity_key = (name, product_id)
        if identity_key in seen:
            reason('duplicate_chassis_candidates')
        seen.add(identity_key)
        if product_id is None:
            reason('chassis_product_id_unobserved')
        else:
            product_ids.add(product_id)
        name_match = _CHASSIS_NAME.fullmatch(name)
        if name_match is None or (name_match.group(1) is not None and int(name_match.group(1)) > 4095):
            promotion_supported = False
            reason('chassis_record_name_unqualified')
        if _COMPONENT.search(name) or _COMPONENT.search(description):
            promotion_supported = False
            reason('chassis_component_ambiguous')
        selected = candidate

    result['omitted_candidates'] = result['candidate_count'] - len(result['candidates'])
    if result['candidate_count'] > MAX_CANDIDATES:
        reason('candidate_display_limit')
    if result['candidate_count'] > 1:
        reason('multiple_chassis_candidates')
    if len(product_ids) > 1:
        reason('conflicting_chassis_product_ids')
    if result['candidate_count'] == 0 and valid_rows:
        reason('inventory_chassis_not_observed')

    if (inventory.state != 'observed' or not valid_rows or not promotion_supported
            or result['candidate_count'] != 1 or selected is None
            or selected['product_id'] is None):
        return result
    if base_model is not None and base_model != selected['product_id']:
        reason('banner_inventory_model_conflict')
        return result

    result['status'] = 'complete'
    result['effective_model'] = selected['product_id']
    result['basis'] = 'inventory' if base_model is None else 'corroborated'
    result['provenance'] = [dict(selected['source'])]
    return result
