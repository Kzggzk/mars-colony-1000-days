import {finalePose,finaleSpec} from '../scene/finale.js'
import {latchPose} from '../scene/latch.js'
import {atFrame} from '../film/timeline.js'
export function relayRead(d,frame){
 const {seconds}=atFrame(frame),q=finalePose(d,seconds)
 const s=latchPose(q.latchSeconds)
 const key=d.sol===1000?'千日联调':'联调设备已安装'
 if(!q.eligible)return ''
 return `<div class="instruments" id="relayRead" data-frame="${frame}" data-out="${q.signals.filter(Boolean).length}" data-in="${q.echoes.filter(Boolean).length}" data-seal="${Number(q.sealed)}" data-gap="${s.gap}">
  <div class="group"><b>${key}</b><small>第 ${d.sol} 日</small></div>
  <p>从 I07 发出信号，P10 远端应答。H01 屋顶按逆序转青，能在首舱的金属镜面里看到。只检验外联锁，气密门始终关闭。</p>
  <div class="chain" aria-label="参与联调的 8 个节点">${finaleSpec.relays.map((r,i)=>`<button title="定位到 ${r.id} 第一帧" data-final="${Math.ceil(Math.round(r.at*48000)/2000)}" class="${q.echoes[i]?'echo':q.signals[i]?'active':''}">${r.id}</button>`).join('')}</div>
  <div class="gridlink"><button data-final="${d.sol===1000?frame:3264}">同步四屏</button><button data-final="3347">远端亮灯</button><button data-final="3373">镜中回传</button></div>
  <div class="gridlink"><button data-final="3416">闭合前</button><button data-final="3417">闭合</button><button data-final="3421">回稳</button></div></div>`
}
