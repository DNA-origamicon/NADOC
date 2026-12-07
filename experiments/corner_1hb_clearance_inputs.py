"""Corrected isolated canonical references with full retained fixed-atom clearance.

All molecular topology is authored with Extrude, Move/Rotate, strand-end resize,
and explicit reciprocal ligation/insert commands. No private history features.
"""
from dataclasses import dataclass
import numpy as np
from scipy.spatial.transform import Rotation

from experiments.corner_1hb_library import PERIODS, ANGLES, POLARITIES


@dataclass(frozen=True)
class Condition:
    family: str
    incoming: int
    outgoing: int
    angle: int
    polarity: str

    def __post_init__(self):
        p=PERIODS[self.family]
        if any(type(v) is not int or not 0<=v<p for v in (self.incoming,self.outgoing)):
            raise ValueError('Intersection phases must be whole bases within the period')
        if self.angle not in ANGLES or self.polarity not in POLARITIES:
            raise ValueError('Unsupported angle/polarity')

    @property
    def name(self):
        return f'{self.family}-a{self.angle}-{self.polarity}-in{self.incoming}-out{self.outgoing}'


def conditions():
    for angle in ANGLES:
        for family,p in PERIODS.items():
            for polarity in POLARITIES:
                for incoming in range(p):
                    for outgoing in range(p):
                        yield Condition(family,incoming,outgoing,angle,polarity)


def create(condition, *, extra_retreat=(0, 0), extra_insert=0):
    from backend.api import headless_build as hb, state
    from backend.api.crud import patch_forced_ligation_extra_bases, CrossoverExtraBasesRequest
    from backend.core.models import LatticeType
    from backend.core.atomistic import build_atomistic_model, VDW_RADIUS, DEFAULT_VDW_RADIUS
    from backend.core.constants import BDNA_RISE_PER_BP, SSDNA_CONTOUR_PER_NT_NM
    from backend.core.corner_junction_geometry import endpoint_from_full_sites, native_seam_candidate
    from backend.core.design_geometry import native_full_arrays_for_helix
    from scripts.benchmark_corner_warm_start import clear

    c=condition;lattice=LatticeType.HONEYCOMB if c.family=='hc' else LatticeType.SQUARE
    origin=84 if c.family=='hc' else 96
    incoming, outgoing=origin+c.incoming,origin+c.outgoing
    col=0 if c.polarity=='FORWARD' else 1
    rotation=Rotation.from_euler('y',c.angle,degrees=True)
    axis=rotation.apply([0.,0.,1.]);normal=np.array([0.,0.,1.])+axis;normal/=np.linalg.norm(normal)
    with hb.scratch_session(lattice):
        hb.create_bundle([[0,col],[0,col+2]],192,lattice=lattice,separate_fresh_extrusions=False)
        d=state.get_or_404();a,b=d.helices
        assert a.direction.value==b.direction.value==c.polarity
        hids=(a.id,b.id)
        pa=a.axis_start.to_array()+(incoming-a.bp_start)*BDNA_RISE_PER_BP*np.array([0.,0.,1.])
        pb=b.axis_start.to_array()+(outgoing-b.bp_start)*BDNA_RISE_PER_BP*np.array([0.,0.,1.])
        hb.add_cluster('Canonical incoming arm',[a.id])
        d=hb.add_cluster('Canonical outgoing arm',[b.id]);owner=d.cluster_transforms[-1].id
        hb.transform_cluster(owner,translation=(pa-pb).tolist(),rotation=rotation.as_quat().tolist(),pivot=pb.tolist(),log=True)
        d=state.get_or_404();clear();raw=build_atomistic_model(d)
        tips=[]
        for hid,station,is_incoming in ((a.id,incoming,True),(b.id,outgoing,False)):
            # Every retained fixed atom must clear the miter plane. Only the
            # actual terminal movable phosphate atoms may be excluded.
            supports = {}; terminal_supports = {}
            for atom in raw.atoms:
                if atom.helix_id != hid:
                    continue
                sign = np.dot(np.array([atom.x, atom.y, atom.z])-pa, normal)
                radius = VDW_RADIUS.get(atom.element, DEFAULT_VDW_RADIUS)
                value = sign+radius if is_incoming else sign-radius
                supports.setdefault(atom.bp_index, []).append(value)
                three_prime = (atom.direction == 'FORWARD') == is_incoming
                movable_names = {"O3'"} if three_prime else {'P', 'OP1', 'OP2', "O5'"}
                if atom.name not in movable_names:
                    terminal_supports.setdefault(atom.bp_index, []).append(value)
            def clears(candidate):
                stations = range(candidate-31, candidate+1) if is_incoming else range(candidate, candidate+32)
                if min(stations) < 0 or max(stations) >= 192:
                    return False
                values = [v for bp in stations for v in (terminal_supports[bp] if bp == candidate else supports[bp])]
                return max(values) <= 1e-9 if is_incoming else min(values) >= -1e-9
            choices = [bp for bp in supports if (bp <= station if is_incoming else bp >= station) and clears(bp)]
            if not choices:
                raise ValueError('No full fixed-atom clearance with32bp retained material')
            closest = max(choices) if is_incoming else min(choices)
            retreat = extra_retreat[0 if is_incoming else 1]
            choices = [bp for bp in choices if (bp <= closest-retreat if is_incoming else bp >= closest+retreat)]
            if not choices:
                raise ValueError('No requested additional clearance')
            tip = max(choices) if is_incoming else min(choices); tips.append(tip)
            # Retain 32 bp of straight duplex on each side, after clearance.
            lo,hi=(tip-31,tip) if is_incoming else (tip,tip+31)
            if lo<0 or hi>=192:raise ValueError('Insufficient 32bp duplex support')
            strands=[s.id for s in d.strands if len(s.domains)==1 and s.domains[0].helix_id==hid]
            for sid in strands:
                strand=state.get_or_404().find_strand(sid);dom=strand.domains[0]
                for end,target in [('5p',lo if dom.direction.value=='FORWARD' else hi),
                                   ('3p',hi if dom.direction.value=='FORWARD' else lo)]:
                    current=state.get_or_404().find_strand(sid).domains[0]
                    bp=current.start_bp if end=='5p' else current.end_bp
                    if target!=bp:hb.resize_strand_end(sid,hid,end,target-bp)
        d=state.get_or_404()
        arrays={h.id:native_full_arrays_for_helix(h,d) for h in d.helices}
        lengths=[]
        for direction,first,second in [('FORWARD',0,1),('REVERSE',1,0)]:
            def strand(hid):
                return next(s for s in state.get_or_404().strands if len(s.domains)==1
                            and s.domains[0].helix_id==hid and s.domains[0].direction.value==direction)
            s1,s2=strand(hids[first]),strand(hids[second])
            ep1=endpoint_from_full_sites(arrays[hids[first]],tips[first],direction)
            ep2=endpoint_from_full_sites(arrays[hids[second]],tips[second],direction)
            count=next((n for n in range(1,9) if native_seam_candidate(ep1,ep2,'T'*n).max_backbone_length_nm<=SSDNA_CONTOUR_PER_NT_NM),None)
            if count is None:raise ValueError('No native connector within eight inserted bases')
            count += extra_insert
            if count > 8:raise ValueError('Requested connector exceeds eight bases')
            hb.force_ligate(s1.id,s2.id)
            fl=state.get_or_404().forced_ligations[-1]
            patch_forced_ligation_extra_bases(fl.id,CrossoverExtraBasesRequest(sequence='T'*count));lengths.append(count)
        design,_=state.copy_for_persist()
        from backend.core.deformation import deformed_nucleotide_arrays
        for helix,station in zip(design.helices,(incoming,outgoing)):
            sites=deformed_nucleotide_arrays(helix,design)
            point=sites['axis_points'][0]+(station-sites['bp_indices'][0])*BDNA_RISE_PER_BP*sites['axis_tangents'][0]
            np.testing.assert_allclose(point,pa,rtol=0,atol=1e-8)
        tangents=[deformed_nucleotide_arrays(h,design)['axis_tangents'][0] for h in design.helices]
        actual_angle=float(np.rad2deg(np.arccos(np.clip(np.dot(*tangents),-1,1))))
        np.testing.assert_allclose(actual_angle,c.angle,rtol=0,atol=1e-8)
    return design,dict(intersections_bp=[incoming,outgoing],intersection_nm=pa.tolist(),
        angle_deg=c.angle,verified_axis_angle_deg=actual_angle,azimuth_deg=0,polarity=c.polarity,retained_tips_bp=tips,
        retained_offsets_bp=[tips[0]-incoming,tips[1]-outgoing],insert_counts=lengths,
        arm_helix_ids=list(hids),duplex_bp_per_arm=32,
        clearance_policy='All atoms across32retained stations; exclude only terminal atoms actually movable by the seam fitter',
        requested_extra_retreat_bp=list(extra_retreat),requested_extra_insert=extra_insert,
        junction_intent='Two explicitly selected reciprocal corner seams; both arms have matching native helix polarity. No ordinary lattice crossover is substituted.')
