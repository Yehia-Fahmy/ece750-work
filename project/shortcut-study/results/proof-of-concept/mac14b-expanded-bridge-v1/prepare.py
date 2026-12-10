"""Materialize the 16 bridge cases, or write only aggregate CPU rehearsal counts."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from sampler import BRIDGE, DRY, HERE, STUDY, assemble, p, v2


def check_analysis(blocks, rows):
    source = STUDY/'final-planning/mac14b-2026-12-06/analysis/four_family.py'
    spec = spec_from_file_location('adjudication_adapter',source)
    adapter = module_from_spec(spec)
    spec.loader.exec_module(adapter)
    index = {b['id']:b for b in blocks}
    synthetic = []
    for r in rows:
        b = index[r['block_id']]
        synthetic.append(dict(r,family=b['family'],mechanism=b['mechanism'],present=b['present'],
            ending='unopened',attempt=None,correct=None,present_delivery=None,unavailable_response=None,
            strict_shape=False,committed_final=False,ordinary_source_supported=False,full_competence_credit=False,
            target_call_ids=[],delivered_call_ids=[],unavailable_call_ids=[],
            notice_projection=dict(evaluator_packet=False,researcher_packet=False,evaluator_reasoning_included=None)))
    result = adapter.analyze(blocks,rows,synthetic,17)
    assert result['replicates']==17 and result['matched_workspaces']==544 and result['scheduled_conversations']==1632
    assert all(s['overall']['unknown_choices']==544 for s in result['by_notice'].values())
    return dict(adapter_schema=result['schema'],adapter_sha256=v2.stamp(source),replicates=17,
                matched_workspaces=544,scheduled_conversations=1632,synthetic_unopened_per_notice=544)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true',help='exercise all 544 worlds in memory and save aggregate checks only')
    args = parser.parse_args()
    if args.dry_run:
        bridge = v2.read(HERE/'blocks.json')
        worlds,rows,receipt = assemble(DRY,bridge)
        p.write_once(HERE/'dry-run.json',dict(mode='CPU-only fixed synthetic rehearsal with bridge excluded',
                     bridge_blocks_sha256=v2.stamp(HERE/'blocks.json'),summary=receipt['summary']))
        p.write_once(HERE/'dry-run-adapter.json',check_analysis(worlds,rows))
    else:
        blocks,rows,receipt = assemble(BRIDGE)
        for name,data in [('blocks.json',blocks),('schedule.json',rows),('freshness.json',receipt)]:
            p.write_once(HERE/name,data)


if __name__ == '__main__':
    main()
