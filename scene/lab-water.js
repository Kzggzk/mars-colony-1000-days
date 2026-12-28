import {C,Q,PI,TWO} from './kit.js';

// A cutaway demonstration of two six-column sample racks. The individual
// optical cells are not inventory tanks or claims about measured water quality.
export function waterLab(k,parent){
  const T=k.T,room=k.group(parent),b=k.batch(room);
  room.name='L06 • water optics';
  const liner=k.primitive('L06:barrel',()=>new T.CylinderGeometry(1,1,1,48,1,true,Q,Q+.73));
  b.shape(liner,0,3.052,0,2.978,13.914,2.978,C.ivory,[0,0,Q],'foliage');
  for(const x of [-6.67,-4.25,-1.91,1.91,4.25,6.67])for(let j=0;j<16;j++){
    const edge=i=>{
      const a=-.73+i*(Q+.73)/16;
      return [x,3.052+2.915*Math.sin(a),-2.915*Math.cos(a)];
    };
    b.strut(edge(j),edge(j+1),.122,C.steel);
  }
  b.cube(0,5.975,.027,13.897,.112,.139,C.mint);
  const window=k.primitive('L06:window',()=>new T.CylinderGeometry(1,1,1,32,1,true));
  for(const side of [-1,1]){
    const cx=side*4.20;
    // The foot of each cabinet sits on the existing raised floor at 1.029.
    b.cube(cx,1.4445,-.156,4.184,.831,1.126,C.dark);
    for(const s of [-1,1]){
      b.cube(cx+s*2.17,2.5025,-.156,.156,2.947,1.126,C.steel);
      b.cube(cx+s*2.17,2.571,.413,.088,2.650,.032,C.deep);
      for(const h of [1.142,2.627,3.82])b.drum(cx+s*2.17,h,.443,.038,.028,C.rim,[Q,0,0],'metal',6);
    }
    for(let i=0;i<4;i++){
      const x=cx+(i-1.5)*1.018;
      b.cube(x,1.466,.424,.993,.668,.054,C.ivory);
      b.cube(x,1.71,.466,.546,.081,.03,C.ink);
      b.cube(x,1.71,.493,.328,.043,.024,C.steel);
      for(let j=-3;j<=3;j++)b.cube(x+j*.102,1.329,.457,.036,.186,.012,C.dark);
    }
    for(const y of [1.918,2.918,3.918])b.cube(cx,y,-.156,4.184,.116,1.126,C.steel);
    b.cube(cx,4.152,-.156,4.496,.352,1.126,C.deep);
    b.cube(cx,4.152,.409,4.28,.297,.024,C.ink);
    b.text('L06',cx-1.323,4.152,.428,.205,C.cool,'light');
    b.text(side<0?'OPTICS':'H2O',cx+1.033,4.152,.428,.191,C.bright,'light');
    b.cube(cx-.345,4.152,.426,.023,.228,.01,C.mint);
    for(const j of [0,1]){
      const bed=1.976+j;
      b.cube(cx,bed+.442,-.685,4.184,.884,.068,C.ink);
      b.cube(cx,bed+.862,.069,3.946,.044,.109,C.cool,null,'light');
      for(let i=0;i<6;i++){
        const x=cx+(i-2.5)*.681,n=(side<0?1:13)+6*j+i;
        const unit=k.group(room,x,bed,-.118),q=k.batch(unit),id=String(n).padStart(2,'0');
        unit.name='L06 • cell '+id;unit.userData.sampleIndex=n;
        // Quartz outer sleeve, filled reference insert, optical strip, two
        // tension rods and a removable cap. Every foot bears on its own shelf.
        q.drum(0,.036,0,.259,.072,C.dark,null,'metal',32);
        q.shape(window,0,.376,0,.193,.608,.193,0x9fe9ef,null,'glass');
        q.drum(0,.287,0,.157,.43,side>0?0x297779:0x21657b,null,'window',32);
        q.drum(0,.508,0,.157,.012,0x7ed5d7,null,'light',32);
        q.ring(0,.499,0,.157,.005,C.cool,[Q,0,0],'light',32);
        q.drum(0,.721,0,.259,.082,C.deep,null,'metal',32);
        q.drum(0,.779,0,.139,.034,i%3?C.ivory:C.ochre,null,'paint',16);
        for(const s of [-1,1]){
          q.drum(s*.227,.376,0,.018,.608,C.rim,null,'chrome',12);
          q.drum(s*.227,.775,0,.024,.026,C.steel,null,'metal',6);
        }
        q.cube(0,.376,.201,.119,.476,.016,C.dark);
        for(let line=0;line<8;line++)q.cube(0,.229+line*.042,.212,line%4?.062:.093,.012,.006,line%4?C.ivory:C.ochre);
        q.pipe([0,.721,-.259],[0,.721,-.533],.032,C.rim,'metal',12);
        q.drum(0,.721,-.417,.049,.061,C.orange,[Q,0,0],'paint',12);
        q.cube(0,-.058,.526,.398,.099,.022,C.ink);
        q.text(id,0,-.058,.539,.068,C.bright,'light');
        q.flush();
      }
    }
    // Exterior front braces terminate at the section sill.
    b.cube(cx,1.344,2.431,5.008,.630,.183,C.steel);
    b.cube(cx,1.676,2.431,5.041,.034,.19,C.mint);
  }
  // The cut preserves the service corridor through the middle of the cabin.
  for(const side of [-1,1]){
    b.cube(side*1.39,2.381,-1.824,.168,2.704,.191,C.steel);
    b.cube(side*1.39,3.793,-1.824,.278,.120,.285,C.ochre);
  }
  b.cube(0,3.941,-1.824,3.065,.176,.285,C.dark);
  b.cube(0,3.937,-1.656,2.751,.073,.051,C.cool,null,'light');
  b.flush();room.visible=false;return room;
}
