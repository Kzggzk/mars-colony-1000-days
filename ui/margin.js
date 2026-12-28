// Independent of the engine's stock recursion. Use half-kilogram integers
// and safe cross-products over every possible contiguous supply window.
// This is a necessary water bound. The full experiment also tests power.
function gcd(a,b){while(b){const c=a%b;a=b;b=c}return Math.abs(a)||1}
export function waterFrontier(days){
 let top=null, intervals=0
 const bounds=[]
 for(let i=0;i<days.length;i++){
  const t=days[i]
  if(t.sol!==i+1||t.ledger.water.delivered!==0)throw new Error('Water calendar changed')
  if(i&&t.ledger.water.cap<days[i-1].ledger.water.cap)throw new Error('Water capacity decreased')
  let gross=0,garden=0,mine=0
  for(let j=i;j>=0;j--){
   const x=days[j]
   gross+=40*x.population
   garden+=2*(x.ledger.water.demand-20*x.population)
   mine+=2*x.waterCapacity
   const start=j===0?2*days[0].ledger.water.open:2*days[j-1].ledger.water.cap
   const missing=gross+garden-mine-start
   intervals++
   if(!Number.isSafeInteger(missing)||!Number.isSafeInteger(gross))throw Error('Water unit changed')
   const delta=top?missing*top.gross-top.missing*gross:1
   if(!Number.isSafeInteger(delta))throw Error('Unsafe cross product')
   if(delta>0||(delta===0&&j+1<top.from))top={from:j+1,to:t.sol,gross,garden,mine,start,missing}
  }
  const a=Math.max(0,top.missing),b=top.gross,c=gcd(a,b)
  const low=(Math.ceil(a*100000/b)-1)/1000
  bounds.push(Object.freeze({...top,intervals,ratio:(a/c)+'/'+(b/c),percent:100*a/b,low,high:low+.001}))
 }
 return Object.freeze(bounds)
}
export function missingPrimary(day,rate){
 const r=day.ledger.water
 const net=20*day.population*(1-rate)+(r.demand-20*day.population)
 const gap=net-(r.used-r.recycled)
 if(gap<-.00001)throw Error('Water excess not explained')
 return Math.abs(gap)<1e-8?0:gap
}
