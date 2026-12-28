// Index by integer frame. End times are exclusive. Sol spans are inclusive.
// ID, start second, first/last sol, rig, target, lens, label, editorial handoff.
export const FPS=24, DURATION=144, FRAMES=FPS*DURATION, SEED=240919;
const rows=[
 ['01',0,1,1,'latch','T01',58,'第一声','先听见锁扣闭合，再听回复，保留帐篷外的空间。'],
 ['02',3,2,7,'front','T01',33,'4 人的气闸','从同侧看入口，保留 4 人居住尺度。'],
 ['03',7,8,12,'front','I01',32,'地表以下','给井架与取水管路一个共同方向。'],
 ['04',9,13,23,'machine','O01',42,'从空气中取氧','旋转取冰设备接压缩机，转到第二种外源。'],
 ['05',12,24,39,'street','H01',29,'第 1 座居住舱','沿支架推向气密舱，先备床位再来人。'],
 ['06A',16,40,40,'switch','G01',31,'把电送入种床','开关合位后，照明沿床架依次点亮。'],
 ['06B',410/24,41,73,'garden','G01',32,'先供电，再收获','由透明围护结构看种床，保留周围荒地。'],
 ['07A',447/24,74,75,'harvest','G01',31,'首收出库','先见空轨再推出收获箱，第一克干粮在当日入账。'],
 ['07B',495/24,76,87,'aisle','G01',24,'第 1 批收成','沿温室走道追踪第一次收成。'],
 ['08',23,88,88,'landing','D01',31,'来自近火轨道','第一次落地拍全支腿、接地、卸货。'],
 ['09',26,89,150,'camp','T01',36,'从 4 人到 12 人','侧向越过原点，给下一批落地留出足够床位。'],
 ['10',30,151,176,'cut','B01',29,'洞口之下','沿暗色断面辨认加固层，避难设施不重复算床位。'],
 ['11',34,177,177,'dock','D01',32,'24 人到齐','在落点侧面看货物到站。'],
 ['12A',36,178,202,'wellOpen','I02',32,'两口井','交代井架、共用仓与下一批人的距离。'],
 ['12B',38,203,227,'clutch','I02',40,'记住这个节奏','先让驱动器完整运行，再原位听出机械缺拍。'],
 ['13A',40,228,229,'clutch','I02',40,'少了一拍','保留同一观察轴，电路脱扣、转子制动。'],
 ['13B',41,230,235,'reserve','I02',40,'水位下降','左侧局部放大刻度显示仓量下降，右侧给绝对比例。'],
 ['14A',44,236,245,'clutch','I02',40,'井泵复机','返回断电机位，接点重新接合。'],
 ['14B',45,246,263,'wells','I02',35,'两座井再度工作','带着运行声移到双井上方，再接入一批船员。'],
 ['15',48.5,264,264,'tower','D01',34,'第 3 批接驳','从塔台看 12 人与干粮进入基地。'],
 ['16A',51,265,315,'rack','P03',32,'靠光，也靠基荷','沿阵列斜向掠过固定基座。'],
 ['16B',1283/24,316,347,'storm','P04',36,'看清远山','拿阵列与山脊作两把尺，钉住同一视点。'],
 ['17A',55,348,350,'storm','P04',36,'失去远方','远山被遮蔽，固定基座尚能看清。'],
 ['17B',1347/24,351,354,'power','P04',28,'还在转的是哪一路','沿电柜同时看光伏与基荷，两个量各有刻度。'],
 ['17C',1383/24,355,355,'storm','P04',36,'九成光伏消失','返回原位看尘锋峰值，给最近的管线留轮廓。'],
 ['18A',58,356,365,'storm','P04',36,'远山重新出现','同轴看尘雾散尽，基荷端继续运行。'],
 ['18B',1422/24,366,366,'storm','P04',36,'晴天的代价','与峰日比，采水量、人口和成熟温室数相同。'],
 ['18C',1430/24,367,376,'harvest','G04',31,'第 4 座温室交粮','同一种出库声从另一座温室传来，切到另一种补给。'],
 ['19',61,377,377,'landing','D01',33,'风暴后的着陆','接地声替代恢复的稳定节拍。'],
 ['20',1526/24,378,445,'front','O02',32,'产能与实产','先见压缩机工作。'],
 ['21A',67,446,446,'rotor','O02',36.5,'转子停下','压缩机触点弹开，制动到零。'],
 ['21B',1635/24,447,450,'oxygenLine','O02',35,'还有谁在转','轴线转向工作中的邻机，近点保持停机。'],
 ['21C',69,451,454,'oxygenGrid','O03',30.5,'产能与实产','跟着远处仍转的 O03 切近，全网表给出 3 台在役的日产上限、需求和实产。'],
 ['22A',70,455,455,'rotor','O02',36.5,'触点复位','回到脱扣机位，接通后才起转。'],
 ['22B',1696/24,456,465,'oxygenGrid','O03',30.5,'冗余恢复','同角度核对供氧上限恢复，需求与实产不变。'],
 ['23',72,466,466,'manifest','D01',29,'第 60 位居民','剖开舱壁，逐席辨认本批乘员与随船粮食。'],
 ['24',1796/24,467,534,'laboratory','L03',35,'走廊里的分工','沿实验室到走廊，转向第二个交通节点。'],
 ['25',78,535,572,'pad','D02',35,'第二发射坪','保留空坪，辨认与第一坪的间距。'],
 ['26',82,573,573,'landing','D02',30,'换一个入口','原地构图接船，核对第二坪开始使用。'],
 ['27',2054/24,574,630,'rack','P06',31,'七路发电','太阳板与传输端的秩序建立节奏。'],
 ['28',89,631,636,'tripBank','P07',36.2,'汇流排断开','耳朵先察觉缺拍，看到断开的 3 路和储电下降。'],
 ['29',94,637,669,'tripBank','P07',36.2,'重新充电','固定角度追踪恢复，电池随后回填。'],
 ['30',97,670,670,'tower','D02',33,'第 84 位居民','从已恢复的电站引向新着陆。'],
 ['31',2384/24,671,779,'homes','H06',34,'生活区向南扩展','沿居住区侧向移动，让同规格舱体成为尺子。'],
 ['32',2514/24,780,780,'dock','D02',32,'接驳频率','在舷侧核对货重。'],
 ['33',2590/24,781,871,'water','I06',31,'水的去向','回到第 6 座取冰站，看已经收回的水能省下多少新冰。'],
 ['34',2682/24,872,872,'tower','D02',34,'单次增员 16 人','俯视着陆姿态与本批名单。'],
 ['35',2770/24,873,927,'homesEast','H09',31,'从飞船到常住舱','回到已准备好的铺位。'],
 ['36',2828/24,928,936,'storm','P10',34,'第 2 次尘锋','保留近处框架，远处对比度消退。'],
 ['37',121,937,945,'inside','G10',25,'热控仍在耗电','切入温室，从内部看风暴退去。'],
 ['38',125,946,966,'pad','D02',35,'等候最后一艘船','留出空坪和无乐时间。'],
 ['39',127,967,967,'landing','D02',31,'3 吨口粮','记录完整着陆动作，最后一批进入名册。'],
 ['40',131,968,999,'line','H07',31,'最后一排常住床位','由地面观察逐段扩张，保留人的尺度。'],
 ['41',136,1000,1000,'reveal','T01',38,'赤昼 · 第 1000 个火星日','第一次交代全阵与原点，最后一声来自起点。']
];
const spans=rows.map(([id,start,lo,hi,rig,target,mm,title,why],i)=>({id,start,lo,hi,rig,target,mm,title,why,end:rows[i+1]?.[1]??DURATION,first:start*FPS,last:(rows[i+1]?.[1]??DURATION)*FPS-1}))
// Changing viewpoint during a single landing may not reset its daily physics.
// Subshots share the parent sol span and its continuous 0…1 action phase.
export const shots=spans.flatMap(s=>s.id==='15'?[
  {...s,id:'15A',last:1187,end:1188/FPS,rig:'cabin',mm:17,slot:9,crewId:'C034',title:'舷窗外的温室',why:'从 C034 的约束位看地平线上升，临近触地时转到塔台。'},
  {...s,id:'15B',first:1188,start:1188/FPS,mm:37,title:'第 3 批接驳',why:'高位保留 4 条支腿和舱门，紧跟接地、停稳与下货。'}
]:s.id==='19'?[
  {...s,id:'19A',last:1496,end:1497/FPS,rig:'approach',mm:30,title:'货舱对准接驳位',why:'沿卸载方向的右前方接近，保留足垫与地面的间距。'},
  {...s,id:'19B',first:1497,start:1497/FPS,rig:'freight',mm:32,title:'从轨道到车轮',why:'坡板展开时下切，保留每个车轴越过坡脚和刹停后的动作。'}
]:s.id==='20'?[
  {...s,id:'20A',hi:421,last:1579,end:1580/FPS,title:'制氧区',why:'用围绕 O02 的钢瓶与管线辨认位置，再对准一只转子。'},
  {...s,id:'20B',lo:422,first:1580,start:1580/FPS,rig:'rotor',mm:36.5,title:'一台运转中的压缩机',why:'保持同一方向观察叶轮和闭合触点，先听正常节律。'}
]:s.id==='23'?[
  {...s,id:'23A',last:1762,end:1763/FPS,title:'第 60 位居民',why:'剖视上层，12 个乘员位与 4 个空位随舱下落。'},
  {...s,id:'23B',first:1763,start:1763/FPS,rig:'waybill',mm:35,title:'第 5 张货单',why:'切到同一艘船的下层，卸下货车后留出货签与载员灯点。'}
]:s.id==='24'?[
  {...s,id:'24A',hi:500,last:1833,end:1834/FPS},
  {...s,id:'24B',lo:501,first:1834,start:1834/FPS,rig:'earthwork',target:'P05',mm:26,title:'东侧平场',why:'把既有 P05 当参照物，比较第 518 日新配电端接入前后的坑缘。'}
]:s.id==='25'?[
  {...s,id:'25A',hi:535,rig:'connect',mm:39,last:1896,end:1897/FPS,title:'第二坪接电',why:'接头落座后，第一组灯才获得供电。'},
  {...s,id:'25B',hi:548,rig:'beacons',mm:28,first:1897,last:1928,start:1897/FPS,end:1929/FPS,title:'引导灯自检',why:'跟着两列信号向着陆面移动。'},
  {...s,id:'25C',lo:549,rig:'dualPads',mm:33,first:1929,start:1929/FPS,title:'两个入口',why:'把旧坪、新坪和两者间的供电阵列放回同一地形。'}
]:s.id==='26'?[
  {...s,id:'26A',rig:'padShadow',last:1987,end:1988/FPS,mm:28,title:'新坪首航',why:'保持东西轴，从高处看船影与落点逐渐重叠。'},
  {...s,id:'26B',rig:'shoe',first:1988,start:1988/FPS,last:2019,end:2020/FPS,mm:31,title:'新坪承重',why:'从坪面高度看悬架压缩、回弹和舱门展开。'},
  {...s,id:'26C',rig:'billSide',first:2020,start:2020/FPS,mm:40,title:'第六批的运单',why:'沿着第一车的滚动方向，核对货单上这一航班的总量。'}
]:s.id==='27'?[
  {...s,id:'27A',hi:616,last:2115,end:2116/FPS,title:'能源区再扩建',why:'以第 6 路为前景，保留第 7 路的待建地。'},
  {...s,id:'27B',lo:617,first:2116,start:2116/FPS,rig:'tripBank',target:'P07',mm:36.2,title:'三路共用一只隔离器',why:'先看闭合母排，在切断前听到完整的机械节奏。'}
]:s.id==='28'?[
  {...s,id:'28A',hi:631,last:2155,end:2156/FPS,title:'三路缺拍',why:'保持原观察轴，三只接触器同时离开电极。'},
  {...s,id:'28B',lo:632,hi:633,first:2156,last:2195,start:2156/FPS,end:2196/FPS,rig:'busBank',mm:28,title:'仍有四路',why:'同柜核对 3 路断电，4 路仍有供给，电池没有下线。'},
  {...s,id:'28C',lo:634,first:2196,start:2196/FPS,rig:'storage',mm:45.2,title:'谁在补这 716 度电',why:'跟电流走到右侧，同一刻度对比每日发电、用电与余量。'}
]:s.id==='29'?[
  {...s,id:'29A',hi:637,last:2269,end:2270/FPS,title:'重新合闸',why:'跟着机械回声，回到切断时的位置，看横梁重新接触。'},
  {...s,id:'29B',first:2270,start:2270/FPS,rig:'storage',mm:45.2,title:'晚一天才回满',why:'同一块储电表先见 637 日的未满读数，再确认 638 日已回满。'}
]:s.id==='30'?[
  {...s,id:'30A',last:2350,end:2351/FPS,rig:'roster',mm:35,title:'12 名新成员',why:'从仓内约束位看 12 人与空余的 4 席，核对名单。'},
  {...s,id:'30B',first:2351,start:2351/FPS,rig:'verge',mm:33,title:'第 84 位居民',why:'切到灯带旁，先见脚下余隙，再看接地和卸货。'}
]:s.id==='31'?[
  {...s,hi:705,last:2419,end:2420/FPS,title:'旧住区的边界',why:'沿 H06 向南看，保留旧驻地的排列和下一处空地。'},
  {...s,id:'31B',lo:706,hi:727,first:2420,last:2442,start:2420/FPS,end:2443/FPS,target:'H09',rig:'newBerth',mm:33,title:'第 112 张床',why:'投运日切到新增 H09 的双排铺位，参照上期的常住舱。'},
  {...s,id:'31C',lo:728,hi:762,last:2478,end:2479/FPS,first:2443,start:2443/FPS,target:'G09',rig:'nursery',mm:33,title:'要再等 35 日',why:'从一排新床切到一排新苗，试种期已经开始用电，追到第一批庄稼成熟。'},
  {...s,id:'31D',lo:763,first:2479,start:2479/FPS,target:'G09',rig:'harvest',mm:23.4,title:'又一座温室开始供粮',why:'复现第一座温室的开门、滑行和抵达，接入仍需落地的大宗干粮。'}
]:s.id==='32'?[
  {...s,id:'32A',last:2548,end:2549/FPS,rig:'shoeSide',mm:33,title:'班次 E15',why:'从东侧看飞船与接收架对准，保留足垫受力、回弹与坡板。'},
  {...s,id:'32B',first:2549,start:2549/FPS,last:2561,end:2562/FPS,rig:'offload',mm:31,title:'首车进站',why:'坡板接地前切低，视线沿坡道抵达首车终点。'},
  {...s,id:'32C',first:2562,start:2562/FPS,rig:'coupler',mm:33,title:'一车与一船',why:'跟进运单。托架先升，翼板被夹住后才亮灯。整批 5600 kg 随当日到货入账。'}
]:s.id==='33'?[
  {...s,id:'33A',hi:824,last:2634,end:2635/FPS,rig:'balance',mm:34,title:'每天要补多少水',why:'由运单匹配到全站用水总表。实采与净需相等，新增温室接通时再增加 1.5 kg。'},
  {...s,id:'33B',lo:825,first:2635,start:2635/FPS,mm:34,title:'少回收 3 个百分点',why:'留出第 6 口井与邻站，核对 90% 与基准的采水上限和损失。'}
]:s.id==='34'?[
  {...s,id:'34A',last:2701,end:2702/FPS,rig:'roster',mm:32,title:'4 排全部站满',why:'同一着陆日的第 16 个乘员位。从顶剖辨认 4 排站立约束。'},
  {...s,id:'34B',first:2702,start:2702/FPS,last:2715,end:2716/FPS,rig:'cabin',mm:17,slot:15,crewId:'C112',title:'第 112 人的视线',why:'在 C112 的头盔位置听见落架压缩，固定舷框作参照。'},
  {...s,id:'34C',first:2716,start:2716/FPS,last:2734,end:2735/FPS,rig:'handover',mm:29,title:'尚未放行',why:'从艇外看首车驶出，坡板前方仍需净空。'},
  {...s,id:'34D',first:2735,start:2735/FPS,rig:'permit',mm:36,title:'地面放行',why:'首车停稳，触点完成 180 mm 行程，16 个灯位才转变。'}
]:s.id==='35'?[
  {...s,id:'35A',hi:888,last:2786,end:2787/FPS,mm:31,title:'在 H09 住下',why:'回到第 706 日装好的铺位，C101–112 从飞船移交至常住舱。'},
  {...s,id:'35B',lo:889,hi:907,first:2787,start:2787/FPS,last:2806,end:2807/FPS,rig:'sampleLab',target:'L06',mm:43,title:'检查水样',why:'从住户追到水样室。让 12 个样品位入镜，不宣称水质达标。'},
  {...s,id:'35C',lo:908,first:2807,start:2807/FPS,rig:'garden',target:'G11',mm:34,title:'接着供养 112 人',why:'从实验室导向最后一座已成熟的温室，保持极端风尘前的清晰轮廓。'}
]:s.id==='36'?[
  {...s,id:'36A',hi:931,last:2847,end:2848/FPS,rig:'storm',title:'电站外的地平线',why:'锁住第 10 座电站的正投影尺度，先看同一排近柜和远山。'},
  {...s,id:'36B',lo:932,first:2848,start:2848/FPS,last:2883,end:2884/FPS,rig:'weatherGrid',mm:35,title:'光伏减产，热控加码',why:'接到 P10 的全网表。两项同时朝不利方向变动。峰日余量仍为正。'},
  {...s,id:'36C',lo:936,first:2884,start:2884/FPS,rig:'storm',title:'尘锋峰值',why:'回到 36A 的镜头，远山消失，锁定相同底座，地面还能运转。'}
]:s.id==='37'?[
  {...s,id:'37A',hi:940,last:2946,end:2947/FPS,title:'仍在生长的冠层',why:'在 G10 冠层高度看日光回升，保留补光设施和结构遮挡。'},
  {...s,id:'37B',lo:941,hi:942,first:2947,last:2967,start:2947/FPS,end:2968/FPS,target:'I07',rig:'seventh',mm:33,title:'尘中启用第 7 座矿',why:'借视野恢复交代采冰能力和储水上限改变，区别于热控负担。'},
  {...s,id:'37C',lo:943,first:2968,start:2968/FPS,target:'P10',rig:'storm',mm:34,title:'同一段山脊',why:'复用峰值外景的原坐标，保持到下一个无尘日。'}
]:s.id==='38'?[
  {...s,id:'38A',hi:946,last:3012,end:3013/FPS,target:'P10',rig:'storm',mm:34,title:'额外遮光归零',why:'先看远景回归，保持近端设备的画幅和亮度基准。'},
  {...s,id:'38B',lo:947,first:3013,start:3013/FPS,rig:'firstYield',target:'G12',mm:37,title:'最后一座温室有收成了',why:'G12 试种满 35 日，秤面由零转为非零。接下来的问题是它能养活几人。'}
]:s.id==='39'?[
  {...s,id:'39A',last:3070,end:3071/FPS,rig:'eighteen',mm:36,title:'最后一艘船',why:'从北侧看飞船进场，正前方留出下降距离。'},
  {...s,id:'39B',first:3071,start:3071/FPS,last:3086,end:3087/FPS,rig:'cabin',mm:17,slot:15,crewId:'C128',title:'第 128 名乘员',why:'从最后一个约束位回看落地。以舷窗为固定参照听缓冲。'},
  {...s,id:'39C',first:3087,start:3087/FPS,last:3106,end:3107/FPS,rig:'freight',mm:31,title:'第 10 批口粮',why:'在车轮一侧等候坡板和后轮，声源随两个车轴过坎。'},
  {...s,id:'39D',first:3107,start:3107/FPS,rig:'permit',mm:48,title:'整船 3,000 kg',why:'同一块牌核对 16 名乘员与整批质量，待触极后才放行。'}
]:s.id==='40'?[
  {...s,id:'40A',hi:979,last:3188,end:3189/FPS,rig:'lastHomes',target:'H10',mm:25.2,title:'12 人加 4 人',why:'先看 H10 和 H11 两个门口，带出下一组的空位。'},
  {...s,id:'40B',lo:980,hi:987,first:3189,start:3189/FPS,last:3218,end:3219/FPS,rig:'foodBelt',target:'G12',mm:36,title:'12 座温室',why:'由 2 个人份的单座量向全片种植区核对，产出仍有限。'},
  {...s,id:'40C',lo:988,first:3219,start:3219/FPS,rig:'vacancy',section:true,target:'H12',mm:32,title:'有床，也得有口粮',why:'最后一个居住舱只增加床位，空铺留到千日全景。'}
]:s.id==='41'?[
  {...s,id:'41A',last:3365,end:3366/FPS,mm:35,title:'第 1000 日的全站联调',why:'完整展开 62 个单元，西井发出信号，经 8 个节点到东端，P10 亮起长灯。'},
  {...s,id:'41B',first:3366,start:3366/FPS,rig:'crown',mm:45,title:'从镜面回到第一声',why:'从凸面倒影里看 H01 的 8 盏复示灯逆序转青。不中断镜头，退到外联锁全貌，让同一只手柄在原点回稳。'}
]:s.id==='09'?[
  {...s,id:'09A',hi:105,last:650,end:651/FPS,rig:'residents',target:'H01',mm:33,title:'12 人在地面',why:'第一批新成员在 H01 门廊聚齐，装货声延续至场内。'},
  {...s,id:'09B',lo:106,hi:134,first:651,last:695,start:651/FPS,end:696/FPS,rig:'bunks',target:'H02',mm:36,title:'空出的 12 张床',why:'剖开 H02，左右各两列三层铺位。先有床位，人员随后抵达。'},
  {...s,id:'09C',lo:135,first:696,start:696/FPS,rig:'twoHomes',target:'H02',mm:31,title:'两座常住舱',why:'让两座常住舱同框，接入不增加床位的应急避难站。'}
]:[s])
// Dwell on an actuator cue while still reserving >=1 frame for every other sol.
const holdFrames={74:9,151:56,236:10,367:22,455:16,535:35,637:32,946:13}
function boundary(s,day){
 const n=s.hi-s.lo+1,f=s.last-s.first+1,hold=holdFrames[s.lo]??0,k=day-s.lo
 if(!k)return s.first
 if(n===1)return s.last+1
 // Preserve the signed prefix to Sol 250. Finish the spoken water balance
 // before switching to the arriving crew, without skipping the intervening sols.
 // Extend the first harvest of G09, preserving every day before Sol 763.
 if(s.id==='36')return s.first+(k===9?f:k*5)
 if(s.id==='31')return s.first+Math.ceil(k*112/109-1e-8)+(day>763?18:0)
 if(s.id==='14B')return s.first+(k<=5?Math.ceil(k*24/18-1e-8):7+Math.ceil((k-5)*(f-7)/13-1e-8))
 if(hold)return s.first+hold+Math.ceil((k-1)*(f-hold)/(n-1)-1e-8)
 return s.first+Math.ceil(k*f/n-1e-8)
}
// Retime the cut to the unloaded pallet. This is a strictly increasing
// bijection, including the parked interval, so every frame has its own phase.
// Piecewise points are (relative frame, kinematic phase).
const tempo={377:[[0,0],[36,36/47],[54,.9991],[61,1]],466:[[0,0],[36,36/47],[53,.9991],[67,1]],573:[[0,0],[28,.58],[36,36/47],[56,.9991],[85,1]],670:[[0,0],[32,.58],[55,1]],780:[[0,0],[46,46/47],[47,.99910],[61,.99955],[71,.9998714285714286],[75,1]],872:[[0,0],[28,.58],[36,36/47],[53,.99910],[71,.9997428571428572],[87,1]],967:[[0,0],[32,.58],[40,36/47],[59,.99910],[77,.9997428571428572],[95,1]]}
function mapTime(knots,t,inv=false){
 const a=inv?1:0,b=1-a
 if(t<=knots[0][a])return knots[0][b]
 for(let i=1;i<knots.length;i++){
   const p=knots[i-1],q=knots[i]
   if(t<=q[a])return mixTime(p[b],q[b],(t-p[a])/(q[a]-p[a]))
 }
 return knots.at(-1)[b]
}
const mixTime=(a,b,u)=>a+(b-a)*u
export const frameOf=(sol,phase=0)=>{
  const s=spans.find(s=>s.lo<=sol&&sol<=s.hi)
  if(!s)throw RangeError('Sol outside the film')
  const a=boundary(s,sol),b=boundary(s,sol+1)-1
  if(tempo[sol])return a+Math.round(mapTime(tempo[sol],phase,true))
  return a+Math.round((b-a)*Math.max(0,Math.min(1,phase)))
}
export function atFrame(value) {
 const frame=Math.min(FRAMES-1,Math.max(0,Math.round(value)))
 const shot=shots.find(s=>frame<=s.last)
 const span=spans.find(s=>frame<=s.last)
 let sol=span.lo
 while(sol<span.hi&&frame>=boundary(span,sol+1))sol++
 const a=frameOf(sol),b=frameOf(sol,1)
 return {frame,shot,sol,seconds:frame/FPS,phase:tempo[sol]?mapTime(tempo[sol],frame-a):a===b?0.8:(frame-a)/(b-a),u:(frame-shot.first)/(shot.last-shot.first)}
}
export function tc(f) {
 let a=Math.floor(f/FPS);
 return [Math.floor(a/3600),Math.floor(a/60)%60,a%60,Math.floor(f)%FPS].map(i=>String(i).padStart(2,'0')).join(':')
}
export const chapterList=[[0,'第一顶帐篷'],[16,'先耗电的温室'],[30,'熔岩管与水罐'],[51,'失去阳光'],[63,'制氧冗余'],[78,'第二发射坪'],[89,'六天储电试验'],[2590/24,'水回收率'],[2828/24,'第二次尘暴'],[127,'最后一船'],[136,'第 1000 日']]
