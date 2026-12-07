"""Stress coverage and conditional azimuth admission cannot hide failures."""
import json
from scripts.stress_corner_cross_sections import cases,cell_list
from scripts.report_corner_cross_section_stress import report


def test_primary_grid_has_each_phase_angle_and_size_once():
    grid=cases();assert len(grid)==3975
    for family,period in [('hc',21),('square',32)]:
        for size in (6,12,24):
            rows=[r for r in grid.values() if r['family']==family and r['size']==size]
            assert {(r['phase'],r['angle']) for r in rows}=={(phase,angle) for phase in range(period) for angle in range(30,151,5)}
            assert len(cell_list(family,size))==size


def test_pending_and_failed_cases_block_azimuth_gate(tmp_path):
    names=list(cases())[:2];spec={name:cases()[name] for name in names}
    (tmp_path/'manifest.json').write_text(json.dumps(dict(cases=spec,limits='test')))
    for name in names:(tmp_path/'cases'/name).mkdir(parents=True)
    path=tmp_path/'cases'/names[0]/'result.json';path.write_text(json.dumps(dict(status='passed',apply_ms=1,total_resolve_ms=2)))
    initial=report(tmp_path);assert not initial['complete'] and not initial['azimuth_eligible']
    path=tmp_path/'cases'/names[1]/'result.json';path.write_text(json.dumps(dict(status='failed',apply_ms=1,total_resolve_ms=5)))
    failed=report(tmp_path);assert failed['complete'] and not failed['azimuth_eligible']
    path.write_text(json.dumps(dict(status='passed',apply_ms=1,total_resolve_ms=5)))
    passed=report(tmp_path);assert passed['complete'] and passed['azimuth_eligible']
    assert (tmp_path/'report.csv').exists() and (tmp_path/'report.html').exists()
