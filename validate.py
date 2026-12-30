"""Fail before publishing a broken feed to both mobile clients."""
from pathlib import Path
import json, math
data=json.loads(Path('events.json').read_text(encoding='utf8'))
providers={p['name'] for p in data['providers']}
assert len(providers)==len(data['providers'])
for key in ('events','agenda','transport','services'):
    ids=set()
    for row in data[key]:
        assert row['source'] in providers
        assert row['url'].startswith('https://')
        assert all(isinstance(row[k],str) and row[k].strip() for k in ['title','venue','source'])
        assert row['checked']<=data['generated']
        assert math.isfinite(row['start'])
        identity=(row['source'],row['title'],row['venue'],row['start'])
        assert identity not in ids,identity
        ids.add(identity)
        if key=='events':
            assert 54.42<row['lat']<54.77 and -6.2<row['lon']<-5.7
            assert 0<row['end']-row['start']<=57600
            assert type(row['estimate']) is bool
        else:
            assert row['group']==key and row['kind'] and type(row['timed']) is bool
            assert row['until']>=row['start']
    print(key,len(ids))
