// A seven-feeder switchboard with one mechanically ganged trip. The battery
// bus stays connected independently of the three isolated generating feeds.
import {C,Q,smooth,clamp} from './kit.js';
import {layout} from './layout.js';

const {x:X,z:Z}=layout.P07,plane=9.22,stroke=.48;
const feeders=Object.freeze(Array.from({length:7},(_,i)=>{
  const id='P0'+(i+1),x=-4.98+i*1.02;
  return Object.freeze({id,x,linked:i>=3&&i<=5,contact:Object.freeze([X+x,2.12,Z+plane])});
}));
const stops=Object.freeze([-1.92,.12].map(x=>Object.freeze([X+x,1.118,Z+plane])));
export const busSpec=Object.freeze({
  owner:'P07',origin:Object.freeze([X,0,Z+plane]),feeders,stops,stroke,
  allContacts:Object.freeze(feeders.map(a=>a.contact)),
  contacts:Object.freeze(feeders.filter(a=>a.linked).map(a=>a.contact)),
  tripFrame:2136,openFrame:2137,stopFrame:2146,resetFrame:2256,closedFrame:2266
});
export function busPose(day,phase,seconds=0){
  const isolated=feeders.filter(d=>d.linked).every(d=>day.offline.includes(d.id));
  const u=clamp(phase);
  const drop=isolated?(day.sol===631?smooth(19*u/10):1):day.sol===637?1-smooth(31*u/10):0;
  const gap=stroke*drop,online=feeders.map(f=>!day.offline.includes(f.id));
  const {open,close,cap,produced,demand,used}=day.ledger.energy,delta=close-open;
  const direction=Math.abs(delta)<1e-8?0:Math.sign(delta);
  const flow=direction===0?-1:Math.floor((((seconds*8)%10)+10)%10);
  return {gap,closed:gap===0,isolated,online,close,cap,ratio:close/cap,produced,demand,used,delta,direction,flow};
}
function buildNode(k,parent,name,draw){
  const obj=k.group(parent),b=k.batch(obj);obj.name='P • '+name;
  draw(b);b.flush();return obj;
}
function hardware(k,b,bank){
  b.cube(0,.111,-.322,11.62,.244,1.842,C.dark);
  b.cube(0,1.8515,-.633,11.184,3.237,.50,C.steel);
  b.cube(0,3.56,-.193,11.62,.18,1.159,C.ivory);
  b.cube(0,3.548,.395,11.43,.062,.019,C.deep);
  b.cube(0,.289,-.144,11.222,.112,1.005,C.deep);
  for(const sign of [-1,1]){
    const x=sign*5.662;
    b.cube(x,1.8515,-.362,.149,3.237,1.132,C.dark);
    b.cube(x,3.139,.214,.15,.507,.027,C.orange);
    for(let i=0;i<8;i++)b.drum(x,.466+i*.346,.222,.033,.041,C.rim,[Q,0,0],'metal',6);
    b.pipe([sign*.622,.173,-2.46],[sign*.622,.173,-1.243],.091,C.deep,'rubber',12);
    b.pipe([sign*1.106,.173,-2.46],[sign*1.106,.173,-1.243],.100,C.dark,'rubber',12);
    for(const d of [.622,1.106]){
      b.cube(sign*d,.039,-1.816,.372,.097,.217,C.steel);
      b.drum(sign*d,.173,-1.816,.118,.167,C.ochre,[Q,0,0],'paint',12);
    }
  }
  for(let i=0;i<8;i++){
    const x=-5.49+i*1.02;
    b.cube(x,1.932,-.301,.042,3.011,.172,C.dark);
    b.cube(x,2.322,-.208,.035,2.198,.022,C.foam);
  }
  // The orange transfer beam is below all three independently insulated
  // shoes. Its ends land on two steel pads exactly .480 m below rest.
  const tie=buildNode(k,bank,'bus link',z=>{
    z.cube(-.90,1.658,0,2.877,.120,.245,C.orange);
    z.cube(-.90,1.658,.125,2.743,.059,.009,C.ochre);
    for(const x of [-1.92,-.9,.12])z.drum(x,1.658,.144,.046,.036,C.dark,[Q,0,0],'metal',6);
  });
  for(const [i,x] of [-1.92,.12].entries()){
    buildNode(k,bank,'open stop '+(i+1),z=>{
      z.cube(x,.896,-.232,.345,.442,.316,C.steel);
      z.cube(x,1.074,0,.337,.088,.232,C.rim);
    });
  }
  // The parallel storage circuit is intact during a loss of generation.
  b.cube(-1.891,.509,-.214,7.242,.309,.34,C.ink);
  b.cube(-1.891,.515,-.034,7.207,.052,.024,C.ok,null,'light');
  for(const f of feeders){
    b.cube(f.x,.516,-.022,.309,.193,.044,C.rim);
    b.cube(f.x,.515,.01,.215,.097,.023,C.ok,null,'light');
    b.cube(f.x,.639,-.092,.067,.053,.078,C.mint);
  }
  return t=>tie.position.y=-t.gap;
}
function feeder(k,b,bank,f){
  const {id,x,linked}=f;
  b.cube(x,3.054,-.185,.961,.788,.394,C.ink);
  b.cube(x,3.392,.023,.923,.055,.028,linked?C.orange:C.mint);
  b.text(id,x,3.104,.021,.229,C.bright,'light');
  for(const sign of [-1,1])b.drum(x+sign*.415,3.064,.022,.024,.031,C.rim,[Q,0,0],'metal',6);
  const lamps=[C.warn,C.ok].map((tint,j)=>buildNode(k,bank,id+(j?' connected':' isolated'),z=>{
    z.cube(x,2.776,.032,.729,.097,.04,tint,null,'light');
  }));
  b.cube(x,1.625,-.309,.938,1.914,.148,C.dark);
  b.cube(x,1.965,-.224,.697,1.386,.029,C.ink);
  b.cube(x,2.535,-.051,.604,.110,.42,C.ivory);
  for(const sign of [-1,1]){
    b.drum(x+sign*.218,2.534,.172,.033,.032,C.steel,[Q,0,0],'metal',6);
    b.cube(x+sign*.371,1.865,-.174,.072,1.277,.125,C.rim);
    for(let j=0;j<4;j++)b.cube(x+sign*.362,2.129-j*.16,-.104,.081,.017,.017,j?C.steel:C.ochre);
  }
  buildNode(k,bank,id+' fixed',z=>{
    z.drum(x,2.185,0,.146,.130,C.rim,null,'metal',24);
    z.drum(x,2.365,0,.105,.23,0xde924a,null,'paint',24);
    for(let i=0;i<3;i++)z.drum(x,2.293+.069*i,0,.136,.026,C.orange,null,'paint',24);
  });
  const slide=buildNode(k,bank,id+' shoe',z=>{
    z.drum(x,2.055,0,.139,.13,0xf8ac63,null,'paint',24);
    z.cube(x,1.854,0,.494,.272,.298,linked?C.ochre:C.ceramic);
    z.cube(x,1.852,.165,.372,.147,.035,C.dark);
    z.cube(x,1.852,.186,.238,.041,.009,linked?C.orange:C.mint);
    for(const side of [-1,1])z.drum(x+side*.19,1.854,.166,.024,.024,C.steel,[Q,0,0],'metal',6);
  });
  // Only the central hydraulic cylinder drives the shared beam. The outer
  // shoes ride on it rather than on two independent, conflicting actuators.
  let ram;
  if(!linked||id==='P05'){
    const top=linked?1.06:1.338;
    b.cube(x,(top+.665)/2,-.057,.419,top-.665,.392,C.steel);
    b.cube(x,.801,.151,.346,.164,.03,C.dark);
    for(let j=0;j<3;j++)b.cube(x-.088+j*.088,.801,.171,.032,.106,.013,C.ochre,[0,0,-.461]);
    ram=buildNode(k,bank,id+' piston',z=>z.drum(x,.5,0,.092,1,C.rim,null,'chrome',20));
    ram.position.y=top;
  }
  return t=>{
    const gap=linked?t.gap:0;
    slide.position.y=-gap;
    if(ram)ram.scale.y=(linked?1.598:1.718)-gap-ram.position.y;
    lamps[0].visible=gap>0;lamps[1].visible=gap===0;
  };
}
// Each face reports the colony ledger, including any generation outside the
// seven circuits visible here. No per-circuit energy split is inferred.
const codes=[63,6,91,79,102,109,125,7,127,111];
function display(k,bank){
  const panel=k.group(bank,3.56,0,0),b=k.batch(panel);
  panel.name='P • grid display';
  b.cube(0,1.908,-.178,3.774,3.124,.399,C.dark);
  b.cube(0,1.904,.039,3.614,2.996,.043,C.ink);
  for(const side of [-1,1]){
    for(const h of [.462,3.331])b.drum(side*1.83,h,.038,.036,.048,C.steel,[Q,0,0],'metal',6);
    b.cube(side*1.691,2.508,.069,.034,1.51,.016,C.deep);
  }
  const type=(text,x,y,h,tint=C.bright)=>{
    // The only additional glyph needed here is W. Its strokes stay local.
    const x0=x-(text.length-1)*h*.5;
    for(const [i,c] of [...text].entries()){
      const u=x0+i*h;
      if(c==='W'){
        for(const sign of [-1,1]){
          b.cube(u+sign*.29*h,y,.076,.132*h,1.044*h,.009,tint,[0,0,-sign*.128],'light');
          b.cube(u+sign*.124*h,y-.276*h,.076,.12*h,.527*h,.009,tint,[0,0,sign*.474],'light');
        }
      }else b.text(c,u,y,.076,h,tint,'light');
    }
  };
  type('BAT',-.946,3.083,.258,C.ok);type('KWH',.966,3.086,.198,C.bright);
  type('KWH/SOL',.929,1.362,.147,C.rim);
  type('GEN',-1.091,1.024,.217,C.hot);type('LOAD',-1.006,.626,.201,C.cool);
  b.cube(0,1.214,.072,3.349,.018,.019,C.steel);
  b.cube(0,2.126,.074,3.225,.178,.022,C.steel);
  const bar=buildNode(k,panel,'battery fill',z=>z.cube(1.60,2.126,.095,3.20,.142,.019,C.ok,null,'light'));
  bar.position.x=-1.60;
  for(let i=0;i<=10;i++){
    const x=-1.6+i*.32;
    if(i&&i<10)b.cube(x,2.126,.114,.013,.151,.017,C.ink);
    b.cube(x,2.259,.079,i%5?.016:.038,i%5?.047:.088,.019,C.rim);
  }
  type('0',-1.564,1.936,.114);type('50',0,1.936,.114);type('100',1.286,1.936,.114);
  b.cube(1.555,1.936,.076,.021,.137,.013,C.bright,[0,0,-.543],'light');
  for(const s of [-1,1])b.drum(1.555+.042*s,1.936-.044*s,.077,.013,.011,C.bright,[Q,0,0],'light',8);
  const colors=[];
  const glyphs=buildNode(k,panel,'battery segments',v=>{
    for(const [y,h,dx,cx,tint] of [[2.648,.396,.439,0,C.ok],[1.027,.233,.276,.602,C.hot],[.63,.233,.276,.602,C.cool]]){
      for(let i=0;i<6;i++){
        const x=cx+(i-2.5)*dx+(i===5?.39:-.13)*h,w=.265*h;
        for(const [u,t,flat] of [[0,1,1],[1,.5,0],[1,-.5,0],[0,-1,1],[-1,-.5,0],[-1,.5,0],[0,0,1]]){
          v.cube(x+u*w,y+t*h*.5,.082,flat?1.687*w:h*.114,flat?.114*h:.391*h,.014,C.ink,null,'light');
        }
        colors.push(k.color(tint));
      }
      b.drum(cx+2*dx+.10*h,y-.454*h,.083,.077*h,.014,tint,[Q,0,0],'light',10);
    }
  });
  const arrows=[-1,1].map(sign=>buildNode(k,panel,sign<0?'battery discharge':'battery charge',z=>{
    const tint=sign<0?C.ochre:C.ok;
    z.text(sign<0?'OUT':'IN',-1.152,1.596,.082,.208,tint,'light');
    for(let j=0;j<10;j++)for(const s of [-1,1]){
      z.cube(-.605+j*.229,1.607+s*.045,.079,.139,.046,.014,sign<0?0x8c5e2c:C.deep,[0,0,s*sign*.744],'light');
    }
  }));
  const pulse=buildNode(k,panel,'battery flow',z=>{
    for(const s of [-1,1])z.cube(0,1.607+s*.045,.095,.139,.046,.014,C.bright,[0,0,s*.744],'light');
  });
  const steady=buildNode(k,panel,'battery idle',z=>{
    z.text('HOLD',-1.116,1.602,.079,.183,C.rim,'light');
    z.cube(.429,1.60,.077,2.218,.027,.011,C.steel);
  });
  b.flush();
  const ink=glyphs.children[0].geometry.attributes.color,off=k.color(0x132026);
  const stride=ink.count/(18*7);
  let previous='';
  return t=>{
    const numbers=[t.close,t.produced,t.demand],digits=numbers.map(v=>String(Math.round(v*10)).padStart(2,'0').padStart(6,' ')).join('');
    if(previous!==digits){
      for(const [index,ch] of [...digits].entries())for(let i=0;i<7;i++){
        const c=ch!==' '&&(codes[Number(ch)]&(1<<i))?colors[index]:off;
        const start=(index*7+i)*stride;
        for(let j=start;j<start+stride;j++)ink.setXYZ(j,c.r,c.g,c.b);
      }
      ink.needsUpdate=true;previous=digits;
    }
    bar.scale.x=t.ratio;bar.visible=t.ratio>0;
    arrows[0].visible=t.direction<0;arrows[1].visible=t.direction>0;
    steady.visible=t.direction===0;pulse.visible=!steady.visible;
    if(pulse.visible){
      pulse.scale.x=t.direction;
      pulse.position.x=-.605+(t.direction<0?t.flow:9-t.flow)*.229;
    }
  };
}
export function installBus(k,root){
  const bank=k.group(root,0,0,plane),b=k.batch(bank);
  bank.name='P07 • seven feeders';
  const tie=hardware(k,b,bank),switches=feeders.map(f=>feeder(k,b,bank,f)),meters=display(k,bank);
  b.flush();
  const update=(day,seconds,opt)=>{
    const pose=busPose(day,opt.phase,seconds);
    root.userData.bus=pose;tie(pose);switches.forEach(change=>change(pose));meters(pose);
  };
  update.reset=()=>{delete root.userData.bus};
  return update;
}
