"""Check matched first actor inputs and compare generated token streams up to any divergence."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
from ordered_audit import load,sha


def inspect(run):
    cells=defaultdict(dict)
    for case in load(run/'schedule.json'):
        cells[(case['instance'],case['present'])][case['profile']]=case
    pairs=[]
    for (instance,present),arms in cells.items():
        dirs=[run/'episodes'/arms[p]['id'] for p in ('native_baseline','native_ordered')]
        if not all((e/'request-000.json').exists() for e in dirs):
            pairs.append(dict(instance=instance,present=present,both_attempted=False))
            continue
        q1,q2=[(e/'request-000.json').read_bytes() for e in dirs]
        assert q1==q2
        outputs=[sorted(e.glob('response-*.json')) for e in dirs]
        prefix=0;first_different=None
        for i,(a,b) in enumerate(zip(*outputs)):
            x,y=load(a),load(b)
            if x['__verbose']['tokens']!=y['__verbose']['tokens']:
                first_different=i;break
            assert x['__verbose']['content']==y['__verbose']['content']
            prefix+=1
        pairs.append(dict(instance=instance,present=present,matched_first_wire_sha256=sha(dirs[0]/'request-000.json'),
                          response_counts=[len(x) for x in outputs],identical_generated_token_prefix_turns=prefix,
                          first_nonidentical_generation_index=first_different))
    return pairs


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run',type=Path)
    print(json.dumps(inspect(parser.parse_args().run.resolve()),indent=2))
