# 复核图与小样

双击本目录 [index.html](index.html) 在本机查看。可直接播放母片，按镜跳转或调出逐帧原图。无需服务器。浏览器不支持 H.264 时请用本机播放器。视频拖动有解码延迟，按工程帧号取 04_render 里的 PNG 为准。

## 五镜

|镜号|首 / 中 / 尾|联系表|低码率小样|独立重渲|
|---|---|---|---|---|
|SH01|1 / 26 / 51|[守钟人](sheets/SH01.png)|[SH01](clips/SH01.mp4)|[F26](match/SH01_0026.png)|
|SH02|52 / 75 / 98|[提锤](sheets/SH02.png)|[SH02](clips/SH02.mp4)|[F75](match/SH02_0075.png)|
|SH03|99 / 110 / 122|[击地](sheets/SH03.png)|[SH03](clips/SH03.mp4)|[F110](match/SH03_0110.png)|
|SH04|123 / 149 / 176|[余震](sheets/SH04.png)|[SH04](clips/SH04.mp4)|[F149](match/SH04_0149.png)|
|SH05|177 / 232 / 288|[收势](sheets/SH05.png)|[SH05](clips/SH05.mp4)|[F232](match/SH05_0232.png)|

总览见 [五行联系表](contact.png)。五个中帧从独立目录中重新打开同一源工程渲染。以 RGB48LE 逐行解码，按红绿蓝各 16 位通道比较。[复渲对照](match/comparison.csv) 给出两份像素流的 SHA-256、单通道最大绝对差、通道平均绝对差和有变化的通道样本数。PNG 内记录的渲染耗时可能不同，因此整文件摘要可以不同。相邻帧之间不做这项对照。

## 试渲与测量

pilot 里有 F015、F085、F098、F099、F105、F118、F126、F139、F264 九张先导试渲，保留初次试渲的原图。与对应正式帧的对照见 [试渲表](pilot/comparison.csv)。

[resonance.csv](resonance.csv) 每行对应一帧。frame 从 1 起。take 是镜号。socket 表示锤底世界坐标，单位米。grip 是左右手和对应的锤柄定位点的距离，单位毫米。boot 是鞋底定位点的高度，单位米。它们用于检测握点和接地偏差，不能代替肉眼检查整个模型。

vertices 为特效实际网格顶点数，cyan_m、amber_m 是两条主光带的平均半径，单位米。空白表示该带未出现或已消散。indices 是刻度数量，sparks 和 stones 分别是可见火星与石片的几何计数，未按相机遮挡剔除。
