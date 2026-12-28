"""Read the depth labels from disk. Required arguments: folder, conform CSV,
and the exact intended signatures (e.g. 1:whole 750:whole 2383:film).
No access to the renderer or to the clock code."""
import csv, hashlib, json, math, re, sys
from pathlib import Path as P
from PIL import Image

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def check(root, csvfile, wanted):
    st = json.loads(P('data/state.json').read_bytes())
    doc = json.loads((root/'label-manifest.json').read_bytes())
    with csvfile.open(encoding='utf8') as stream:
        frames = list(csv.DictReader(stream))
    end = len(st['days'])
    assert doc['schema'] == 2 and end == doc['end']
    assert (doc['w'],doc['h']) == (3840,2160)
    assert [int(c['frame']) for c in frames] == list(range(len(frames)))
    assert list(dict.fromkeys(int(c['sol']) for c in frames)) == list(range(1,end+1))
    assert all(int(a['sol']) <= int(b['sol']) for a,b in zip(frames,frames[1:]))
    assert '1:whole' in wanted and str(end)+':whole' in wanted
    assert len(wanted) >= 4 and len(set(wanted)) == len(wanted)
    assert [r['name'] for r in doc['frames']] == [s.replace(':','-') for s in wanted]
    assert set(doc['hashes']) == set('data/state.json tools/identity.mjs ui/render.js ui/studio.js film/camera.js film/timeline.js scene/index.js scene/pad.js scene/cabin.js scene/crew.js scene/layout.js tools/label-check.py'.split())
    for k,v in doc['hashes'].items():
        assert sha(P(k)) == v, k
    ev = {e['start']:e['id'] for e in st['events'] if e['kind']=='supply'}
    keys = [a['id'] for a in st['modules']+st['crew']]
    keys += [v+suffix for v in ev.values() for suffix in ['-SHIP','-CART']]
    lookup = {(j+1,(37*j+71)%253+1,(151*j+17)%251+1):name for j,name in enumerate(keys)}
    assert len(keys) == len(set(keys)) == len(lookup)
    assert {v:list(k) for k,v in lookup.items()} == doc['codes'], 'codebook'
    records = []
    for term,f in zip(wanted,doc['frames']):
        assert re.fullmatch(r'[0-9]+:(film|whole)',term)
        code,mode = term.split(':')
        fi = int(code) if mode=='film' else max(i for i,q in enumerate(frames) if q['sol']==code)
        assert 0 <= fi < len(frames)
        c = frames[fi]
        sol = int(c['sol'])
        rec = f['rec']
        assert mode == f['mode'] == rec['mode'] and fi == f['f'] == rec['frame']
        assert sol == f['sol'] == rec['sol'] and abs(rec['seconds']-fi/24)<1e-9
        assert abs(rec['phase']-float(c['phase'])) <= .000001
        assert rec['width'] == doc['w'] and rec['height'] == doc['h']
        assert len(rec['views']) == 1 and rec['views'][0]['kind'] == mode
        preset = rec['views'][0]['preset']
        for key in ['eye','at']:
            assert type(preset[key]) == list and len(preset[key]) == 3
            assert all(type(v) in (int,float) and math.isfinite(v) for v in preset[key])
        for key in ['mm','aperture','focus']:
            assert type(preset[key]) in (int,float) and math.isfinite(preset[key]) and preset[key]>0
        if mode == 'film':
            view = rec['views'][0]
            for key,column in [('mm','lens_mm'),('aperture','fstop'),('focus','focus_m')]:
                assert abs(preset[key]-float(c[column])) < .000001
            assert view['target'] == c['id']
            for v,k in zip(view['preset']['eye']+view['preset']['at'],['x','y','z','tx','ty','tz']):
                assert abs(v-float(c[k])) < .000001
        day = st['days'][sol-1]
        assert day['sol'] == sol
        modules = {m['id'] for m in st['modules'] if m['sol'] <= sol}
        crew = [p['id'] for p in st['crew'] if p['sol'] <= sol]
        assert modules == set(day['active']) == set(f['active'])
        assert len(f['active']) == len(modules) == int(c['modules']) == day['moduleCount']
        assert f['crew'] == crew and len(crew) == int(c['people']) == day['population']
        crew = set(crew)
        transit = {ev[sol]+'-SHIP',ev[sol]+'-CART'} if sol in ev else set()
        def picture(suffix,digest):
            file = root/(f['name']+suffix+'.png')
            assert sha(file) == digest, file
            with Image.open(file) as im:
                assert im.size == (doc['w'],doc['h']) and im.format == 'PNG'
                im.load()
                return im.convert('RGB')
        picture('',f['picture'])
        matte = picture('-ids',f['labels'])
        # Independent ray witnesses in the original 3840 x 2160 review.
        if fi == 2383 and mode == 'film':
            for x,y,key in [(2168,224,'E14-SHIP'),(1115,1433,'E14-CART'),(530,1247,'D02')]:
                assert lookup[matte.getpixel((x,y))] == key
        counts = matte.getcolors(4096)
        assert counts and sum(n for n,rgb in counts) == doc['w']*doc['h']
        pixels = {lookup[rgb]:n for n,rgb in counts if rgb != (0,0,0)}
        assert 0 < len(pixels) and set(pixels) <= modules | crew | transit
        seen = modules & pixels.keys()
        if mode == 'whole':
            assert seen == modules, sorted(modules-seen)
            assert min(pixels[m] for m in seen) >= 64
            if not transit:
                assert crew <= pixels.keys(), sorted(crew-pixels.keys())
        records.append(dict(name=f['name'],sol=sol,frame=fi,modules=len(seen),
             crew=len(crew & pixels.keys()),smallestModule=min((pixels[i],i) for i in seen) if seen else None,
             transport={t:pixels.get(t,0) for t in sorted(transit)},
             installedOutsideOrHidden=sorted(modules-seen),peopleOutsideOrHidden=sorted(crew-pixels.keys()),
             pixels=dict(sorted(pixels.items())),labels=f['labels'],picture=f['picture']))
    return dict(result='PASS',criterion='Direct depth, opaque glass. Overview requires >=64 pixels per module and (on non-landing days) a direct surface per person. Transportation separated. Not readability.',
        end=end,width=doc['w'],height=doc['h'],conform=sha(csvfile),records=records)
if __name__ == '__main__':
    if not __debug__: raise RuntimeError('Do not disable assertions.')
    print(json.dumps(check(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3:]),indent=2))
