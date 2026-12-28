// One evidence card shared by the interactive cut and the subtitled finish.
// It compares the actual close of both simulated books, never an unscheduled
// future day or an isolated application of 90% to the control's opening tank.
import {simulate} from '../engine/index.js'
const trials=new WeakMap()
export function waterPair(state,c){
 if(c.shot.id!=='33B')return null
 if(!trials.has(state))trials.set(state,simulate(state.days.length,.90))
 const trial=trials.get(state)
 const d=state.days[c.sol-1],b=trial.days[c.sol-1]
 if(!b||b.sol!==d.sol||d.sol!==c.sol||d.population!==b.population||d.waterCapacity!==b.waterCapacity||
  d.dust!==b.dust||state.recovery!==.93||trial.recovery!==.90||state.seed!==trial.seed)throw Error('Unmatched comparison')
 return {frame:c.frame,sol:d.sol,unit:'kg',label:'日末存水',items:[d,b].map((q,i)=>({
  rate:i?trial.recovery:state.recovery,stored:q.ledger.water.close,missing:q.ledger.water.shortfall,net:q.ledger.water.demand-q.ledger.water.recycled,
  ice:q.ledger.water.produced,energy:q.powerLoads.water}))}
}
