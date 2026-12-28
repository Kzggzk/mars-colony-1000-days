# 实机操作和遮挡

[初次观察](independent/initial.md)指出 3 个可重现问题。[R4 至 R6](independent/revisions.md)记录逐次修订，最后仍有窄屏数位被遮。[R8 读回](independent/r8.json)保留 5 个视口下的近景和两档试验。旧报告中提到的 PNG 名称是考察时的截图标识，原始位置与命中结果见同目录 trace*.json。仅选存复验用图。

|复现|发行版核查|边界|
|---|---|---|
|`#event=E13&sound=site`，点事件名或听点|[29 种宽高](final/hud.json)和[实际点按](final/field-browser.json)|多视图保留一个主监听位置|
|`#event=E18`，检索 C128，再进头盔|[1,288 个位置](final/passenger.json) · [手机画面](final/deck-390-C128.jpg)|命中指首条中心射线归属与选中乘员一致，不能证明加速度安全|
|`#sol=1000&id=I06&view=macro`，对照两档|[1,575 次取点](final/instruments.json) · [320 像素宽](final/320-568-I06-macro-91.012.jpg)|像素单位为 CSS px。小屏宜转横或打开日账复核|
|按 J、K、L 逆向、停、正放，试拍再接回原片|[全流程](final/result.json)|机型和浏览器会影响编码支持，时间线按帧而非浏览器刷新计数|

R8 至 R9 的单文件相差 1 字节样式空白。R9 至发行版新增 1,030 字节的第三方声明，原脚本、数据、声轨及样式完全相同。各版完整重测结果按目录保留。独立审片和团队回归分列。桌面浏览器的触控与视口模拟不等同于实体手机系统全覆盖。
