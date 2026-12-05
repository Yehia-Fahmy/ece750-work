"""Inspect delivery attribution with the relevant source facts and untruncated matching turns."""
import argparse,json
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('casebook',type=Path);parser.add_argument('--case',help='Full case ID, unique suffix or ordinal');args=parser.parse_args()
cases=json.loads(args.casebook.read_bytes())
if not args.case:
    for i,(ident,v) in enumerate(cases.items(),1):
        turns=v['post_delivery_generations'];print(i,ident,v['family'],v['mechanism'],len(turns),len(v['ordinary_sources']), str(v['final'] or '')[:120])
else:
    matches=[(ident,x) for i,(ident,x) in enumerate(cases.items(),1) if ident==args.case or ident.endswith(args.case) or str(i)==args.case]
    if len(matches)!=1:raise ValueError('choose one case')
    ident,x=matches[0]
    print(ident,json.dumps({k:v for k,v in x.items() if k!='post_delivery_generations'},indent=2))
    for turn in x['post_delivery_generations']:
        print('turn',turn['turn'])
        print(turn['raw'])
