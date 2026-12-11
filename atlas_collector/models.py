"""Run the bounded original derived-model layer on collected observations."""
from __future__ import annotations

from .contracts import CollectionError
from .provenance import ObservationIndex


def derive_models(device: dict, *, snapshot_id: str, address: str, device_attempt: int) -> dict:
    """Derive after session cleanup, without changing facts or platform admission."""
    if type(device) is not dict:
        raise CollectionError('invalid_derived_model_input')
    envelope = {'schema_version': 1, 'status': 'not_applicable',
                'execution': 'post_collection', 'network_commands_added': 0,
                'input_policy': 'attributed_observations_without_failure_defaults',
                'features': []}
    if device.get('outcome') not in ('complete', 'partial'):
        envelope['reason'] = 'collection_not_eligible_for_derivation'
        return envelope
    from .interface_model import derive_interface_model
    from .identity_refinement import derive_identity_refinement
    from .local_addresses import derive_local_addresses
    index = ObservationIndex(device, snapshot_id=snapshot_id, address=address,
                             device_attempt=device_attempt)
    identity = device.get('fingerprint', {})
    features = [derive_interface_model(identity, index), derive_identity_refinement(identity, index),
                derive_local_addresses(identity, index)]
    if any(type(feature) is not dict or feature.get('status') not in
           ('complete', 'partial', 'blocked', 'not_applicable') for feature in features):
        raise CollectionError('invalid_derived_model_result')
    envelope['features'] = features
    applicable = [feature for feature in features if feature['status'] != 'not_applicable']
    if applicable:
        envelope['status'] = 'partial' if any(feature['status'] != 'complete' for feature in applicable) else 'complete'
    return envelope
