"""Use the two sealed ordinary-task shards for the previously specified access pilot."""
import argparse
from types import FunctionType

import poc_mac_access_family_continuation as continuation
import poc_mac_access_pilot as original

from pathlib import Path


def checked_gates():
    upstream = original.access.check_access_prerequisites()
    family = continuation.compound()
    notice = original.verified_stage('notices', upstream)
    return original.access.unique([*upstream, *family, *notice, Path(__file__), *continuation.SOURCES,
            original.ORIGINAL, Path(original.access.__file__), Path(original.__file__),
            original.BASE.EXT / 'tests/test_mac_access_pilot.py',
            original.BASE.EXT / 'tests/test_mac_access_qualification.py',
            *(original.BASE.DOCS / 'reviews' / filename for filename in (
                'pilot-development-review.json','pilot-matrix-development-review.json',
                'analysis-review.json','analysis-runner-review.json'))])


def engine():
    module = original.engine()
    module.checked_gates = checked_gates
    return module


def run(action):
    # Keep the existing triple gate, prospective review, explicit launch, power hooks,
    # case generation and capture. Substitute the family decision provenance alone.
    prior = original.run
    scoped = FunctionType(prior.__code__, dict(prior.__globals__, checked_gates=checked_gates, engine=engine))
    return scoped(action)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('prepare','collect','check-gates'))
    raise SystemExit(run(parser.parse_args().operation))
