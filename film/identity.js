// Display only IDs that are present in the very same scene and manifest.
// Cues depend on the current shot and the recorded transfers, never on a counter.
export function cameraLabel(state,c){
 const s=c.shot,d=state.days[c.sol-1]
 if(s.rig==='cabin'){
  const who=d.arrivals[s.slot],person=state.crew.find(m=>m.id===who)
  if(!person||who!==s.crewId||person.sol!==c.sol||!d.eventIds.includes(person.event))throw Error('Unknown seat at '+c.frame)
  return {frame:c.frame,shot:s.id,sol:d.sol,kind:'visor',id:who,n:s.slot+1,manifest:d.arrivals.length,subject:s.target,event:person.event}
 }
 if(s.rig==='lastHomes'){
  const recent=state.events.filter(e=>e.kind==='supply'&&e.start<d.sol).at(-1)
  const manifest=state.crew.filter(m=>m.event===recent.id)
  const groups=[...new Set(manifest.map(m=>m.home))].map(home=>{
   const members=manifest.filter(m=>m.home===home).map(m=>m.id)
   if(!d.active.includes(home)||!members.length)throw Error('Home missing')
   return {home,members,n:members.length}
  })
  if(manifest.length!==recent.people||groups.length!==2)throw Error('Transfer record')
  return {frame:c.frame,shot:s.id,sol:d.sol,kind:'homes',event:recent.id,groups}
 }
 return null
}
