"""Read saved RGB labels, without Three.js or the renderer. Run from repo root."""
import hashlib, json, sys
from pathlib import Path as P
from PIL import Image

root = P(sys.argv[1])
st = json.loads(P('data/state.json').read_bytes())
doc = json.loads((root / 'label-manifest.json').read_bytes())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for k, v in doc['hashes'].items():
    assert sha(P(k)) == v, k
assert len(st['days']) == doc['end']
assert doc['w'] == 3840 and doc['h'] == 2160
lookup = {tuple(v): k for k, v in doc['codes'].items()}
assert len(lookup) == len(doc['codes']) and (0, 0, 0) not in lookup
assert set(lookup.values()) == {r['id'] for r in st['modules'] + st['crew']}
records = []
for f in doc['frames']:
    name = f['name']
    def check(suffix, digest):
        file = root / (name + suffix + '.png')
        assert sha(file) == digest, file
        im = Image.open(file)
        assert im.size == (doc['w'], doc['h'])
        im.load()
        return im.convert('RGB')
    check('', f['picture'])
    c = check('-ids', f['labels']).getcolors(4096)
    assert c and sum(n for n, rgb in c) == doc['w']*doc['h']
    pixels = {lookup[rgb]: n for n,rgb in c if rgb != (0,0,0)}
    day = st['days'][f['sol']-1]
    modules = {m['id'] for m in st['modules'] if m['sol'] <= day['sol']}
    crew = {p['id'] for p in st['crew'] if p['sol'] <= day['sol']}
    assert modules == set(day['active']) == set(f['active'])
    assert len(crew) == day['population']
    assert set(pixels) <= modules | crew and len(pixels) > 0
    seen = modules & pixels.keys()
    if f['mode'] == 'whole':
        assert seen == modules, sorted(modules - seen)
        assert min(pixels[m] for m in seen) >= 64
    records.append(dict(name=name, sol=f['sol'], frame=f['f'], modules=len(seen),
        crew=len(crew & pixels.keys()), smallestModule=min((pixels[i],i) for i in seen) if seen else None,
        installedOutsideOrHidden=sorted(modules-seen), peopleOutsideOrHidden=sorted(crew-pixels.keys()),
        pixels=dict(sorted(pixels.items())), labels=f['labels'], picture=f['picture']))
assert len(records) == len({v['name'] for v in records})
print(json.dumps(dict(result='PASS', criterion='Direct surfaces with depth, opaque glass. Any pixel counts. Overview requires >=64 pixels for every installed unit. Not readability or a simultaneous census.',
    end=doc['end'], width=doc['w'], height=doc['h'], records=records), indent=2))
