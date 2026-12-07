"""Coverage contract for the experimental 1HB canonical library.

BP addresses are retained duplex tips, ordered by incoming/outgoing arm, never
by strand traversal or numeric helix label. Both reciprocal strands stay paired.
A covered phase key is an index into exact endpoint variants, not a placement gate.
"""
from dataclasses import dataclass
from itertools import product

PERIODS = {'hc': 21, 'square': 32}
ANGLES = tuple(range(30, 151, 5))
POLARITIES = ('FORWARD', 'REVERSE')


@dataclass(frozen=True, order=True)
class Key:
    family: str
    incoming_bp: int
    outgoing_bp: int
    angle_deg: int
    polarity: str

    def __post_init__(self):
        if self.family not in PERIODS:
            raise ValueError('Unknown lattice family')
        period = PERIODS[self.family]
        if any(type(v) is not int or not 0 <= v < period
               for v in (self.incoming_bp, self.outgoing_bp)):
            raise ValueError('Tip phases must be integer addresses within the lattice period')
        if self.angle_deg not in ANGLES or self.polarity not in POLARITIES:
            raise ValueError('Outside the declared angle/polarity domain')

    @property
    def name(self):
        return f'{self.family}/a{self.angle_deg}/{self.polarity}/in{self.incoming_bp}/out{self.outgoing_bp}'


def domain():
    for family, period in PERIODS.items():
        for incoming, outgoing, angle, polarity in product(range(period), range(period), ANGLES, POLARITIES):
            yield Key(family, incoming, outgoing, angle, polarity)


def retained_key(design, source):
    """Resolve native arm identity independently of stored pair order.

    Reads a saved document as data; does not regenerate or alter geometry.
    Requires a single recorded Corner, and verifies generated outgoing IDs.
    """
    from backend.core.corner_topology import corner_output_id

    rows = [r for r in design['feature_log'] if r.get('op_kind') == 'corner' and not r.get('suppressed')]
    if len(rows) != 1:
        raise ValueError('Seed index requires exactly one recorded Corner')
    params = rows[0]['params']
    helices = design['helices']
    labels = {h['label'] if h.get('label') is not None else i: h for i, h in enumerate(helices)}
    phase = source['phase_keys']
    pair = [labels[label] for label in phase['helix_labels']]
    bp = phase['tip_bps']
    if len(pair) != 2 or len(bp) != 2:
        raise ValueError('Expected one duplex pair')
    for incoming, outgoing in ((0, 1), (1, 0)):
        if corner_output_id(params['operation_id'], 'outgoing-helix', pair[incoming]['id']) == pair[outgoing]['id']:
            break
    else:
        raise ValueError('Cannot establish incoming/outgoing arm ownership')
    polarity = pair[incoming]['direction']
    if pair[outgoing]['direction'] != polarity:
        raise ValueError('Native Corner changed helix polarity')
    if params['angle_deg'] != source['angle'] or params['direction_deg'] != source['direction']:
        raise ValueError('Source metadata disagrees with recorded Corner')
    period = PERIODS[source['family']]
    key = Key(source['family'], bp[incoming] % period, bp[outgoing] % period,
              int(source['angle']), polarity)
    return key, dict(incoming_tip_bp=bp[incoming], outgoing_tip_bp=bp[outgoing],
                     azimuth_deg=params['direction_deg'], insert_counts=phase['insert_counts'],
                     anchor_incoming_side=incoming)
