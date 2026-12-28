// Final cohort. The 16 assignment transformations never change, including both boots,
// knee and suit body. Angles are radians in the original collar / elbow frames.
const cues=[
 // person, gaze local yaw at rest -> response, gaze depression, left / right rest,
 // active elbow -1 / +1, start, excursion, nod, lateral hand sweep.
 [113,-.41, .94,.095,.48,.88, 1,.19, .48, .15,-.22],
 [114, .76,-.73,.085,.57,.26,-1,.59, .88, .12, .14],
 [115,-.65, .31,.069,.34,1.15,1,.72, .28, .25,-.18],
 [116, .81,-.41,.156,.21,.54,-1,.27, .61, .14, .21],
 [117, .56,-.36,.037,.37,.73, 1,.22, .63, .14,-.15],
 [118,-.75, .53,.171,.84,.37,-1,.05, .25, .09, .11],
 [119, .35,1.085,.06,.47,.53, 1,.12,1.57, .11, .23],
 [120,-.42,-.86,.095,.56,.28,-1,.69,1.12, .18,-.19],
 [121, .17,-.62,.141,.52,.92,-1,.11, .67, .04, .09],
 [122,-.34, .83,.094,.77,.42, 1,.53, .79, .22,-.20],
 [123, .64, .12,.105,.14,.55, 1,.39, .96, .17,-.17],
 [124,-.81,-.45,.065,.61,.49,-1,.73,1.09, .12, .10],
 [125,.325,1.095,.092,.40,.38, 1,.16,1.71, .14, .23],
 [126,-.64,-1.01,.121,.47,.78,-1,.59,1.36, .24,-.23],
 [127,.396,-.21,.169,.23,.56, 1,.46, .89, .14,-.18],
 [128,-.46, .56,.086,.61,.29,-1,.24, .52, .19, .21]
];
const ramp=x=>x<0?0:x>1?1:x*x*(3-2*x);
export function welcome(id,t){
 const [n,a,b,down,l,r,s,delay,lift,nod,lateral]=cues[id-113];
 const q=t-131-delay;
 const glance=ramp((q+.18)/.49)-ramp((q-1.54)/.74);
 const raise=ramp((q+.09)/.60)-ramp((q-1.16)/.69);
 const settle=ramp((q-.42)/.23)-ramp((q-.72)/.29);
 const sweep=Math.sin(q*8.4)*raise,drift=.031*Math.sin((n*5.72)+t*.89);
 return {
   head:[down+nod*settle+drift-.078*raise,a+(b-a)*glance+drift,.054*Math.cos(n*.71)+.081*s*raise],
   left:[-(l+(s<0?lift*raise: .12*settle)+drift),.413,(s<0?lateral*raise:.065)+.071*sweep],
   right:[-(r+(s>0?lift*raise:.14*settle)-drift),-.413,(s>0?lateral*raise:-.057)-.070*sweep]
 };
}
