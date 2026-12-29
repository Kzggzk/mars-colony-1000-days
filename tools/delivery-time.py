"""Recompute the *measured* production and rebuild time with no double counting."""
import argparse,json
from pathlib import Path
from ledger import times,require
from measure import summary
def read(directory):
    sources=sorted((directory/'jobs').glob('*.json'))
    baseline=times(sources)
    require(baseline==json.loads((directory/'time.json').read_bytes()),'original time manifest')
    prints=[directory/'archive/rebuild-cost.json',directory/'restore/clean-cost.json']
    require(len(set(x.name for x in sources+prints))==len(sources)+len(prints),'ambiguous receipt name')
    result=times(sources+prints)
    require(result['picture']==baseline['picture'],'changed production measures')
    require(result['pictureWallSeconds']==baseline['pictureWallSeconds'],'changed production period')
    result['rebuildOnly']=summary(prints)
    result['scope']='Metered commands through the clean ProRes reprint. Later publication, manual and unmetered work excluded.'
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]/'evidence/release')
    p.add_argument('--verify',type=Path)
    o=p.parse_args()
    d=read(o.root)
    if o.verify:
        require(json.loads(o.verify.read_bytes())==d,'timeline changed')
        print('PASS',d['pictureWallSeconds'],d['pictureToFilm'],d['throughLastMeasuredJob'])
    else:print(json.dumps(d,indent=2,ensure_ascii=False))
