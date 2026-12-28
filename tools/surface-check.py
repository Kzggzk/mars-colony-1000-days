#!/usr/bin/env python3
"""Offline verification from the actual PNG files, independent of WebGL and Node.
First run: python3 -B tools/surface-check.py . OUT --prepare
After the separate CPU ray stage: python3 -B tools/surface-check.py . OUT
"""
import argparse
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def checked(path, digest):
    b=path.read_bytes()
    require(hashlib.sha256(b).hexdigest()==digest, f'Changed input {path.name}')
    return b

def load(path):
    return json.loads(path.read_bytes())

READBACK=False
def emit(path,obj):
    if READBACK:
        require(load(path)==obj,'Independent readback of '+path.name)
        return sha(path)
    path.write_bytes((json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode())
    return sha(path)

def rgb(path, shape, digest):
    require(sha(path)==digest, 'Checksum '+path.name)
    with Image.open(path) as im:
        require(im.format=='PNG' and im.size==shape and im.mode in ('RGB','RGBA'), 'Expected native RGB(A) PNG')
        if im.mode=='RGBA': require(im.getchannel('A').getextrema()==(255,255), 'Alpha channel '+path.name)
        return np.array(im.convert('RGB'),np.uint8)

def integer(rgb):
    return rgb[:,:,0].astype(np.uint32)+(rgb[:,:,1].astype(np.uint32)<<8)+(rgb[:,:,2].astype(np.uint32)<<16)

def unique(a):
    if not a.size:return 0
    seen=np.zeros(int(a.max())+1,dtype=bool)
    seen[a]=True
    seen[0]=False
    return int(seen.sum())

def u32(n):return np.zeros(n,dtype=np.uint32)
def rotate(a,i):return np.roll(np.roll(a,i[0],0),i[1],1)

def select_probes(pixels,hist,rows,code,group):
    # Select before tracing. One largest face per visible owner; separately probe
    # the main service bundle, terrain, rock and the actual reflecting patch.
    # A sample inside a 3x3 footprint is preferred over a potentially unstable edge.
    inner=np.ones(pixels.shape,dtype=bool)
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            if dy or dx:inner &= pixels==rotate(pixels,(dy,dx))
    inner[:1]=False;inner[-1:]=False;inner[:,0]=False;inner[:,-1:]=False
    points=np.flatnonzero(inner)
    stable,first=np.unique(pixels.ravel()[points],return_index=True)
    interiors={int(s):int(t) for s,t in zip(stable,points[first])}
    visible,which=np.unique(pixels,return_index=True)
    first={int(k):int(v) for k,v in zip(visible,which)}
    members=defaultdict(list)
    for s in visible:
        k=code[s]
        owner=rows[k]['owner'];kind=group[k]['kind']
        if kind=='atmosphere':continue
        members[owner or kind].append(int(s))
        if rows[k]['name']=='T01 • polished face':members['polished'].append(int(s))
        if rows[k]['transparent']:members['transparent'].append(int(s))
    samples=[]
    for key,ids in sorted(members.items()):
        s=max(ids,key=lambda t:(t in interiors,hist[t],-t))
        y,x=divmod(interiors.get(s,first[s]),pixels.shape[1])
        k=code[s]
        samples.append(dict(x=x,y=y,slot=s,owner=rows[k]['owner'],subject=key,kind=group[k]['kind'],
                           sameFace3by3=s in interiors,slotPixels=int(hist[s])))
    return samples

def dissect(output,root,run,frame,geo,geometry,wordmap):
    n=frame['name'];size=(run['width'],run['height']);height,width=size[1],size[0]
    pic=lambda suffix,key:rgb(output/(n+suffix+'.png'),size,frame[key])
    pic('','picture')
    labels=pic('-ids','labels')
    actual=integer(pic('-faces','faces'))
    require(frame['repeatedBeautyIdentical'],'Render changed')
    archiveEqual=None
    if not run['sample']:
        archive=rgb(root/('evidence/10/'+n+'-ids.png'),size,frame['originalLabels'])
        require(np.array_equal(labels,archive),'Archived mask has different pixels')
        require(frame['archivedLabelPngMatch'] and frame['labels']==frame['originalLabels'],'Archived PNG bytes')
        archiveEqual=True
        del archive
    stats=frame['stats']
    require(stats['channelBits']==[8]*3 and stats['depthBits']>=16 and stats['samples']==0 and
            not stats['dithering'] and stats['depthTest'] and not stats['antialias'],'Nonconforming graphics settings')
    slots=stats['totalSlots'];require(1<=actual.min()<=actual.max()<=slots<2**24,'Unmapped face ID')
    hist=np.bincount(actual.ravel(),minlength=slots+1).astype(np.uint32)
    rows=json.loads(checked(output/(n+'-draws.json'),frame['drawsSha256']))
    entries=geo['members'];require(len(entries)==len(rows) and geo['name']==n,'Geometry map')
    clip=np.frombuffer(gzip.decompress(checked(output/(n+'-frustum.gz'),geo['frustumSha256'])),dtype=np.uint8)
    require(len(clip)==slots+1 and clip.max()<=2 and clip[0]==0,'Clip buffer')
    # Local face, per-content triangle, geometry-reference triangle, per-placement
    # component, placement and scene row all have different identity domains.
    local,per_shape,per_ref,components,placements,code=[u32(slots+1) for _ in range(6)]
    ref_offset={};next_id=1;placed=0;parts=0;ref_size=0
    for j,(row,g) in enumerate(zip(rows,entries)):
        require(row['path']==g['path'] and row['base']==next_id,'Draw path / ID continuity')
        t=geometry['catalog'][g['shape']-1];count=t['size'];b=t['base'];mult=row['instances']
        require(t['id']==g['shape'] and count==row['size'],'Geometry slot count')
        a=row['base'];z=a+count*mult;next_id=z
        if row['ref'] not in ref_offset:
            ref_offset[row['ref']]=ref_size+1;ref_size+=count
        shape=np.arange(count,dtype=np.uint32)
        per_ref[a:z].reshape(mult,count)[:]=shape+ref_offset[row['ref']]
        per_shape[a:z].reshape(mult,count)[:]=shape+(b//2+1)
        local[a:z].reshape(mult,count)[:]=wordmap[b:b+count]
        component=wordmap[b+count:b+2*count]
        require(int(component.max())==t['components'] and int(np.count_nonzero(component==0))==t['degenerate'],'Component table')
        instances=np.arange(mult,dtype=np.uint32)[:,None]
        components[a:z].reshape(mult,count)[:]=np.where(component!=0,component+parts+instances*t['components'],0)
        placements[a:z].reshape(mult,count)[:]=placed+1+instances
        code[a:z]=j
        placed+=mult;parts+=mult*t['components']
    require(next_id==slots+1 and unique(placements)==placed and unique(components)==parts,'Placement reconciliation')
    truth=np.asarray([run['codes'].get(row['owner'],[0,0,0]) for row in rows],dtype=np.uint8)
    unmatched=0
    for y in range(0,height,128):
        sl=slice(y,y+128)
        unmatched+=int(np.any(truth[code[actual[sl]]]!=labels[sl],axis=2).sum())
    require(unmatched==0,f'{n}: {unmatched} mismatched owner pixels')
    samples=select_probes(actual,hist,rows,code,entries)
    del labels
    rowmask=lambda fn:np.asarray([fn(r,e) for r,e in zip(rows,entries)],bool)
    active=rowmask(lambda r,e:not r['exclude'])
    submitted=rowmask(lambda r,e:r['submitted'])
    eligible=active[code];eligible[0]=False
    drawn=submitted[code];drawn[0]=False
    emitted=hist>0
    inView=(clip>0)&eligible
    generated=np.ones(slots+1,bool);generated[0]=False
    require(not np.any(drawn&~eligible) and not np.any(emitted&~drawn) and not np.any(emitted&~inView),'Draw or frustum outside policy')
    require(int(drawn.sum())==stats['stats']['triangles'] and int(submitted.sum())==stats['stats']['calls'],'Submitted count')
    facilities=rowmask(lambda r,e:e['kind'] in ('module','equipment'))
    tools=rowmask(lambda r,e:e['kind']=='equipment')
    people=rowmask(lambda r,e:e['kind']=='crew')
    hardware=rowmask(lambda r,e:e['kind'] in ('module','equipment','service','vehicle'))
    personOrHardware=hardware|people
    si=np.asarray([r['base'] for r in rows],np.int64)
    areas=np.add.reduceat(hist,si,dtype=np.int64)
    viscounts=np.add.reduceat(emitted,si,dtype=np.int64)
    frcounts=np.add.reduceat(inView,si,dtype=np.int64)
    refs=np.asarray([r['ref'] for r in rows],dtype=np.uint32)
    shapes=np.asarray([g['shape'] for g in entries],dtype=np.uint32)
    gpu=rowmask(lambda r,e:r['instanced'])
    def summarize(keep):
        ii=np.flatnonzero(keep)
        if ii.size:
            marked=np.zeros(len(rows),bool);marked[code[ii]]=True
        else:marked=np.zeros(len(rows),bool)
        where=np.flatnonzero(marked)
        return dict(expandedTriangles=int(ii.size),geometryObjectTriangles=unique(per_ref[ii]),dedupTriangles=unique(per_shape[ii]),
             uniqueLocalFaces=unique(local[ii]),expandedDegenerates=int(np.count_nonzero(local[ii]==0)),
             expandedIslands=unique(components[ii]),meshNodes=len(where),placements=unique(placements[ii]),
             geometryObjects=unique(refs[where]),geometryContents=unique(shapes[where]),
             instancedNodes=int(gpu[where].sum()),gpuInstances=unique(placements[ii[gpu[code[ii]]]]),
             modules=len({rows[k]['owner'] for k in where if facilities[k]}),
             namedAssemblyRoots=len({entries[k]['assemblyPath'] for k in where if tools[k]}),
             namedAssemblyLabels=len({entries[k]['assembly'] for k in where if tools[k]}),
             crew=len({rows[k]['owner'] for k in where if people[k]}),
             transport=len({rows[k]['owner'] for k in where if entries[k]['kind']=='vehicle'}))
    stages=dict(generated=generated,eligible=eligible,submitted=drawn,inFrustum=inView,visible=emitted)
    result={}
    for key,group in [('all',None),('built',personOrHardware),('facilities',facilities),('namedEquipment',tools),('crew',people)]:
        rset=group[code] if group is not None else None
        result[key]={label:summarize(a if rset is None else (a&rset)) for label,a in stages.items()}
        keep=emitted if rset is None else (emitted&rset)
        val=result[key]['visible'];val['pixels']=int(hist[keep].sum(dtype=np.uint64))
        val['atLeastPixelsPerTriangle']={str(t):int(np.count_nonzero(keep&(hist>=t))) for t in (1,4,9,16,64)}
        val['meshNodesWithAtLeast9Pixels']=int(np.count_nonzero((areas>=9)&(group if group is not None else True)))
        val['fractionOfFrustumSlots']=val['expandedTriangles']/max(1,result[key]['inFrustum']['expandedTriangles'])
    result['byKind']={}
    for kind in sorted(set(e['kind'] for e in entries)):
        subset=rowmask(lambda r,e:e['kind']==kind)
        k=subset[code]&emitted
        a=summarize(k)
        a['pixels']=int(areas[subset].sum())
        result['byKind'][kind]=a
    for key in ('pixels','expandedTriangles','meshNodes','placements','expandedIslands'):
        require(sum(a[key] for a in result['byKind'].values())==result['all']['visible'][key],'Category totals '+key)
    require(result['all']['visible']['pixels']==width*height,'Every pixel covered')
    def composition(indices):
        who=defaultdict(list)
        for p,key in indices:who[key].append(p)
        report={}
        for key,idx in sorted(who.items()):
            hits=int(areas[idx].sum())
            report[key]=dict(pixels=hits,visibleTriangles=int(viscounts[idx].sum()),
                             frustumTriangles=int(frcounts[idx].sum()),generatedNodes=len(idx),
                             visibleNodes=int(np.count_nonzero(areas[idx])),paths=[entries[i]['path'] for i in idx if areas[i]])
        return report
    modules=composition((i,r['owner']) for i,r in enumerate(rows) if facilities[i])
    crew=composition((i,r['owner']) for i,r in enumerate(rows) if people[i])
    equipment=composition((i,g['assembly']) for i,g in enumerate(entries) if tools[i])
    require(set(modules)==set(frame['report']['visible']) and set(crew)==set(frame['report']['crew']),'Actor census')
    for key,obj in [('facilities',modules),('namedEquipment',equipment),('crew',crew)]:
        require(sum(v['pixels'] for v in obj.values())==result[key]['visible']['pixels'],'Owned pixels '+key)
        result[key]['visible']['ownersAtLeastPixels']={str(t):sum(e['pixels']>=t for e in obj.values()) for t in [1,4,9,16,64,256]}
    reflecting=[j for j,r in enumerate(rows) if r['name']=='T01 • polished face']
    reflection=dict(probe=frame['rec']['views'][0]['reflection'],shutterSamples=frame['rec']['views'][0]['exposures'],
              measuredShutterEndpointOnly=True,directMirrorPixels=int(areas[reflecting].sum()),
              directMirrorTriangles=int(viscounts[reflecting].sum()),indirectObjectsCounted=0)
    direct=np.flatnonzero(hist)
    filename=n+'-owners.json'
    owners=emit(output/filename,dict(modules=modules,crew=crew,namedEquipment=equipment))
    # Display-only permutation. The unmodified, integer-encoded face PNG remains authoritative.
    colormap=np.zeros((slots+1,3),dtype=np.uint8)
    palette=dict(module=(206,91,53),equipment=(255,170,69),service=(120,100,154),crew=(24,202,203),
                 rocks=(119,128,140),atmosphere=(16,27,43),terrain=(64,71,75),vehicle=(173,211,106))
    # Vary brightness per true ID. One patch is a raster triangle, not a manufactured object.
    seed=direct.astype(np.uint64)*2654435761
    gain=.49+.51*((seed>>16)&255)/255
    pal=np.array([palette.get(e['kind'],(22,20,20)) for e in entries])
    colormap[direct]=np.rint(pal[code[direct]]*gain[:,None]).astype(np.uint8)
    shown=output/(n+'-display.png')
    if READBACK:
        require(np.array_equal(rgb(shown,size,sha(shown)),colormap[actual]),'False colour export')
    else:
        Image.fromarray(colormap[actual]).save(shown,compress_level=4)
    record=dict(name=n,f=frame['f'],sol=frame['sol'],mode=frame['mode'],pixelCount=width*height,labelsCompared=int(actual.size),
                mismatches=unmatched,archivedMaskIdentical=archiveEqual,archivedBeautyPngMatch=frame['archivedPicturePngMatch'],
                recordedSourceTriangles=frame['report']['triangles'],rawGeometryHashesChecked=geo['verifiedRawGeometries'],
                matricesChecked=geo['verifiedObjectMatrices']+geo['verifiedInstanceMatrices'],
                submittedOutsideTriangleFrustum=int(np.count_nonzero(drawn&~inView)),
                frustumNotSubmitted=int(np.count_nonzero(inView&~drawn)),partiallyClipped=int(np.count_nonzero(eligible&(clip==2))),
                displaySha256=sha(shown),ownersSha256=owners,reflection=reflection,counts=result)
    return record,dict(name=n,mask=frame['faces'],samples=samples)

def prepare(out,root,run):
    geometry=load(out/'surface-geometry.json')
    require(geometry['measurement']==sha(out/'surface-index.json'),'Geometry measurement link')
    data=np.frombuffer(gzip.decompress(checked(out/'surface-map.gz',geometry['mapSha256'])),dtype='<u4')
    require(len(data)==sum(2*t['size'] for t in geometry['catalog']),'Local face map')
    summary=[];requests=[]
    require(len(geometry['frames'])==len(run['frames']),'Frame count')
    for f,g in zip(run['frames'],geometry['frames']):
        rec,req=dissect(out,root,run,f,g,geometry,data)
        summary.append(rec);requests.append(req)
        s=rec['counts'];m=s['facilities']['visible']
        print(rec['name'],'pixels',rec['pixelCount'],'visible faces',s['all']['visible']['expandedTriangles'],
              'facility faces',m['expandedTriangles'],'facility local',m['uniqueLocalFaces'],
              'owners',m['modules'],'equipment',m['namedAssemblyRoots'],'ray requests',len(req['samples']),flush=True)
    emit(out/'surface-probes.json',dict(frames=requests))
    emit(out/'surface-counts.json',dict(geometry=sha(out/'surface-geometry.json'),reader=sha(Path(__file__)),frames=summary))

def verify(out,root,run):
    # The verification pass treats every measurement as read-only. Recompute
    # the CSV-equivalent summaries from the PNGs; compare existing sidecars.
    global READBACK
    READBACK=True
    prepare(out,root,run)
    READBACK=False
    here=Path(__file__).resolve().parent
    scripts={q:sha(here/q) for q in ['surface-check.py','surface-measure.mjs','surface-geometry.mjs']}
    require(run['measureSha256']==scripts['surface-measure.mjs'],'Measuring script changed')
    geometry=load(out/'surface-geometry.json')
    ray=load(out/'surface-rays.json');probes=load(out/'surface-probes.json')
    require(geometry['script']==ray['script']==scripts['surface-geometry.mjs'],'Geometry source changed')
    require(ray['measurement']==sha(out/'surface-index.json') and ray['request']==sha(out/'surface-probes.json'),'Ray chain')
    summary=load(out/'surface-counts.json')
    reference=root/'evidence/milestones/1000/inventory.json'
    inventory=load(reference)
    inventoryChanges=[k for k,v in inventory['sources'].items() if sha(root/k)!=v]
    require(set(inventoryChanges)<=set(run['archiveInputDifferences']),'New inventory source drift')
    require(len(run['frames'])==len(ray['frames'])==len(probes['frames'])==len(summary['frames']),'Inconsistent frame count')
    files=['surface-index.json','surface-map.gz','surface-geometry.json','surface-counts.json','surface-probes.json','surface-rays.json']
    concise=[];different=[];stable=0;owners=0;rays=0
    for original,measured,req,result in zip(run['frames'],summary['frames'],probes['frames'],ray['frames']):
        name=original['name'];require(name==measured['name']==req['name']==result['name'],'Frame identity')
        files.extend(name+tail for tail in ('.png','-ids.png','-faces.png','-display.png','-draws.json','-owners.json','-frustum.gz'))
        source=next(z for z in inventory['summary'] if z['sol']==original['sol'])
        counts=measured['counts'];totals=counts['all'];built=counts['built'];sites=counts['facilities']
        referenceChanges={}
        for label in ('all','built'):
            observed=counts[label]['generated']
            differences={key:observed[key]-value for key,value in source[label].items() if key in observed and observed[key]!=value}
            referenceChanges[label]=differences
        if name=='1-whole':require(not referenceChanges['all'] and not referenceChanges['built'],'Day one snapshot')
        if name=='3264-film':
            require(not referenceChanges['built'],'Generated built counts changed at reveal')
            require(referenceChanges['all']['expandedTriangles']==169994+7200*36,'Northern mesas and apron basalt')
        require(len(req['samples'])==len(result['samples'])>0,'Missing ray queries')
        ownerMatches=slotMatches=interior=0
        for q,h in zip(req['samples'],result['samples']):
            require(all(h[k]==v for k,v in q.items()),'Unexpected ray sample')
            rays+=1;hit=h['hit']
            require(hit and h['matchOwner']==(hit['owner']==q['owner']) and h['matchSlot']==(hit['slot']==q['slot']),'Ray classification')
            require(h['matchOwner'],'Direct owner mismatch')
            ownerMatches+=int(h['matchOwner']);slotMatches+=int(h['matchSlot']);owners+=int(h['matchOwner'])
            if h['sameFace3by3']:
                require(h['matchSlot'],'Stable 3-by-3 face mismatch');stable+=1;interior+=1
            if not h['matchSlot']:
                different.append(dict(name=name,**h))
        require(ownerMatches==result['correctOwners'] and slotMatches==result['correctFaces'],'Ray totals')
        compact=lambda g:{k:g[k] for k in ('expandedTriangles','geometryObjectTriangles','dedupTriangles','uniqueLocalFaces',
                          'expandedDegenerates','meshNodes','placements','gpuInstances','expandedIslands','modules','crew','namedAssemblyRoots')}
        concise.append(dict(name=name,f=original['f'],sol=original['sol'],mode=original['mode'],
              sameArchiveMask=measured['archivedMaskIdentical'],sameArchiveBeauty=measured['archivedBeautyPngMatch'],
              repeatBeauty=original['repeatedBeautyIdentical'],pixels=measured['pixelCount'],ownerPixelMismatches=measured['mismatches'],
              meshInventoryChanges=referenceChanges,allGenerated=compact(totals['generated']),
              identityEligible=totals['eligible']['expandedTriangles'],submitted=totals['submitted']['expandedTriangles'],
              inFrustum=totals['inFrustum']['expandedTriangles'],visible=compact(totals['visible']),
              facilityFrustum=sites['inFrustum']['expandedTriangles'],facilityVisible=sites['visible'],
              directCrew=counts['crew']['visible'],reflection=measured['reflection'],
              cpuRays=dict(total=len(req['samples']),ownerMatches=ownerMatches,slotMatches=slotMatches,inside3by3=interior)))
    standard=['1-whole','1000-whole','3264-film','3417-film']
    native=(not run['sample'] and [a['name'] for a in concise]==standard)
    if native:
        require(sum(a['pixels'] for a in concise)==33177600,'Native pixel count')
        require(all(x['sameArchiveMask'] for x in concise),'Identity archive')
        require(rays==401 and owners==401,'Unexpected number of centre rays')
        for d in different:
            require((d['name'],d['owner'],d['x'],d['y'],d['slot'],d['hit']['slot'])==
                    ('3264-film','C061',1223,1356,788713,788081),'Unexpected face disagreement')
            c=d['comparison']
            require(c['cpu']['inside'] and c['gpu']['inside'] and c['cpu']['path']==c['gpu']['path'] and
                    0<c['idealDepthResolutionUnits']<1 and c['depthBits']==24,'Unexpected overlap')
    pieces={name:sha(out/name) for name in files}
    report=dict(schema='sol1000-direct-surfaces-v2',nativeFullSet=native,resolution=[run['width'],run['height']],
                pixelsVerified=sum(a['pixels'] for a in concise),ownerPixelDifferences=sum(a['ownerPixelMismatches'] for a in concise),
                sampleOnly=run['sample'],networkRequests=run['httpRequests'],renderer=run['frames'][0]['report']['renderer'],
                scripts=scripts,browser=run['browser'],three=geometry['three'],archiveSourceDifferences=run['archiveInputDifferences'],
                inventoryReference=dict(sha256=sha(reference),sourceDifferences=inventoryChanges),
                frames=concise,rayAudit=dict(total=rays,ownersMatched=owners,slotsMatched=rays-len(different),
                stable3by3Matched=stable,slotDisagreements=different),
                masksAudit='All pixels matched the corresponding identity mask',
                limitations=['One time sample and one depth winner per pixel. No credit for reflections, multi-exposure repeats or subsurface geometry.',
                  'An original colour PNG with a different digest is not asserted to have identical colour.',
                  'A generated or deduplicated triangle, component or placement is not a separate manufactured part or a person.'],
                files=pieces)
    emit(out/'surface-proof.json',report)
    print('readback',report['pixelsVerified'],'owner pixel disagreements',report['ownerPixelDifferences'],'rays',rays,
          'owner hits',owners,'face hits',rays-len(different),'3x3 interior',stable)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args();out=args.output.resolve();root=args.project.resolve()
    run=load(out/'surface-index.json')
    require(run['schema']=='surface-depth-v2' and not run['errors'] and not run['httpRequests'],'Measurement errors')
    require((run['width'],run['height'])==((640,360) if run['sample'] else (3840,2160)),'Unexpected framebuffer')
    for name,h in run['hashes'].items():require(sha(root/name)==h,'Source changed '+name)
    if args.prepare:
        prepare(out,root,run)
    else:
        verify(out,root,run)

if __name__=='__main__':main()
