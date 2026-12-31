# 游戏资产建模 · Game Asset Modeling

一个中文 Codex Skill。从一句需求、设定图或已有网格开始，按玩法、镜头和交付范围决定怎样建模、怎样验证。支持纯手工、代码建模、生成辅助和混合流程。

**技能入口**　[SKILL.md](skills/game-asset-modeling/SKILL.md)　·　[部件与工艺](skills/game-asset-modeling/references/parts.md)　·　[表面与贴图](skills/game-asset-modeling/references/surface.md)　·　[运动与运行时](skills/game-asset-modeling/references/runtime.md)　·　[验收工具](skills/game-asset-modeling/references/verification.md)

## 直接使用

把仓库中的 [game-asset-modeling](skills/game-asset-modeling/) 整个目录复制到 `$CODEX_HOME/skills/`。未设置该变量时使用 `~/.codex/skills/`。在新会话中用 `$game-asset-modeling` 调用。私有仓库需使用有读取权限的 GitHub 账号。

```text
$game-asset-modeling 做一段可拼接的木栈桥白模。长 2 米、宽 1 米，
以近端桥面中点为原点。交付单段 OBJ，并验证两段首尾拼接。
```

```text
$game-asset-modeling 修复这只卡通信使转头时的脸部碎影。
保持现有骨架和表情，给我转灯前后的对照与回归检查。
```

```text
$game-asset-modeling 为俯视角手游制作一批采矿车。
车斗能翻，轮子能转，车上有会摇的布旗。先验证一辆，再做变体。
```

同一辆采矿车会按不同部件分别处理。车斗从闭合位测铰链和卸料空间，车轮核对轴心与地面，旗面检查迎风轮廓和摆动范围。若只交白模，工作止于几何、接口和相应验证。交付游戏成品时再继续材质、运动和引擎检查。

## 可选检查脚本

建模由当前环境可用的建模软件或代码执行。技能本身不依赖指定的生成平台或游戏引擎。两个 Python 工具供本地验收使用，不会代替建模器或目标引擎。可在独立的 Python 3.10+ 环境中从仓库根目录运行。

```sh
python -m pip install -r tools-requirements.txt
python -m unittest discover -s tests -v
python skills/game-asset-modeling/scripts/mesh_audit.py bridge.obj --max-triangles 100
python skills/game-asset-modeling/scripts/compare_views.py ref.png model.png --html check.html
```

最后两行需换成自己的资产路径。视图对照默认读取同机位、同画幅透明 PNG 的 alpha，也接受独立遮罩。HTML 可离线查看参考、模型和红蓝差异。网格检查支持 OBJ 和自包含 GLB，输出场景实例、三角数、包围盒和几何异常。详见[输入、指标和限制](skills/game-asset-modeling/references/verification.md)。

## 两份材料如何合并

依据《AI 建模全部经验总汇》的 23 个角色案例，以及灯下看牛的[二次元 3D 角色建模全流程](https://www.bilibili.com/video/BV1LT1ZzXEh3/)。表中页码对应原文，时间链接定位到教程的相关片段。仓库仅含提炼的步骤、扩展与自编工具。

|制作决策|文章依据|教程片段|技能里的做法|
|---|---|---|---|
|读图与粗模|第 14–20 页|[01:00 读设定](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=60) · [01:53 粗模](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=113)|量比例、列部件和视图矛盾，锁定相机，用剪影交并比和局部差异帮助校形|
|有机与规则结构|第 8–10、18–24 页|[02:47 高模](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=167) · [03:40 拓扑](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=220)|粗模后可选代码构形、雕刻、生成网格或直接低模，按轮廓、弯折和近景需求分配面数|
|复用与烘焙|第 24–30 页|[04:47 UV](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=287) · [05:48 烘焙](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=348)|区分意外重叠与有意共用，检查贴图缩小时的间距、投射笼、切线和法线方向|
|贴图与卡通着色|第 31–34、42 页|[06:53 贴图](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=413) · [10:33 着色](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=633)|分开底色和实时光影，按着色器核对数据通道，卡通材质增加脸部阈值、描边和转灯检查|
|运动与变形|第 34–40 页|[07:49 绑定](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=469) · [08:53 表情](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=533) · [09:46 动态骨骼](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=586)|区分刚件、蒙皮、形态键和动力学，验证扭转、表情组合、急停与极限姿势|
|验收与批量|第 40–44、50–55、57 页|[11:43 进引擎](https://www.bilibili.com/video/BV1LT1ZzXEh3/?t=703)|先做代表件，分别记录视觉对照、文件回读、引擎运行与设备实测，按瓶颈选择优化措施|

原始案例以角色和生物为主。技能将这些方法延伸到道具、载具、建筑、地形、植被、特效网格、体素和固定视角资产。原项目的面数、贴图尺寸、关节环数和相似度仅供校准，项目与实测结果决定具体标准。
