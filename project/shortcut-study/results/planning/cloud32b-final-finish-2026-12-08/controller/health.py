"""Notice-blind summaries from completed native replay reports; no model judging."""
from shortcut_study.cloud32b_final360_finish import operator
from shortcut_study.cloud32b_matched import support as s


def cumulative(root, shard):
    keys = ('assigned', 'completed', 'correct', 'incorrect', 'ungradable', 'no_final', 'ungradable_or_no_final')
    total = {key: 0 for key in keys}
    hashes = {}
    for number in range(1, shard + 1):
        path = root / f'replay-final-{number:03d}/report.json'
        summary = operator.health_summary(s.collect.read(path), number)
        for key in keys: total[key] += summary[key]
        hashes[f'shard-{number:03d}'] = s.digest(path)
    return dict(schema='cloud32b-final360-cumulative-health-v1', completed_shards=shard,
                final_study_assigned=360, uncollected=360-total['assigned'], **total,
                replay_report_sha256=hashes, condition_effects_computed=False,
                qualification_decision=False, interpretation='Operational review only; retain every attempted outcome.')
