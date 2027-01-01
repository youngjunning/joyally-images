# Blender 动画与离线渲染

写实花坛短片只需 Blender 就能完成三维镜头。相机绕行、风吹花草和树影变化都能预先渲染，放进网页播放也无需 Three.js。需要观众实时改变视角或风力时，按[交付目标](../SKILL.md#blender-和-threejs-怎么选)另做交互版本。

只需安装 Joyally 3D 并准备 Blender。先确认起止构图、焦点、时长、帧率、画幅、运镜方向与是否循环。需要设计运动规律时可向 Motion 询问风向、速度、延迟和约束。已有参数或使用下方示例时直接执行。两个示例互相独立，分别使用新的输出目录。

## 可执行的风动画试验

进入本 Skill 根目录。设置 `BLENDER` 为实际可执行文件路径，`OUT` 指向一个不存在的新目录。用独立后台进程运行[示例场景](../scripts/meadow.py)，不要在工作中的场景执行建景脚本。示例在 Blender 5.2.1 验证，采用 Cycles。

```sh
set -eu
: "${BLENDER:?set Blender executable}" "${OUT:?set new output directory}"
"$BLENDER" --background --factory-startup --python-exit-code 1 \
  --python scripts/meadow.py -- --out "$OUT" --frames 96 --seed 27
"$BLENDER" --background "$OUT/meadow.blend" -a
```

输出是 768×432、24 fps 的 PNG 帧序列和可编辑源。默认 96 帧对应 4 秒。用 `-f 1,25,49,73,96` 替换 `-a` 可先看关键帧，交付完整镜头前须补齐序列。种子控制花丛分布，植株 ID 控制单株形态与响应。示例花瓣和叶片使用简化曲面，风为程序化近似，不包含碰撞求解、真实植物扫描或完整环境声。

### 迁移到自己的模型

只导入 [breeze.py](../scripts/breeze.py)。在源工程副本中先为每株建立从根到梢、父子相连的本地 XYZ 空物体，每段网格和对应叶片挂在该段控制点下，花头挂到最末端。保持局部 Z 向上、Y 为弯曲轴、X 沿风向。保留原有骨骼、约束、动画及导入资产，另建控制层。零风时先确认原姿态正确。

```python
from breeze import bake_breeze  # 将本 Skill 的 scripts 目录加入 sys.path
bake_breeze(controls, x=root_x, seed=plant_id, period=96,
            start=1, strength=0.85, travel=4.0)
```

`x` 是根部沿风向的投影，`travel` 是一个循环内阵风前进的距离，两者单位一致。相隔一个场景单位、`travel=4` 时，同一阵风相差四分之一周期。各株用稳定且不同的种子，保留共同的阵风，再叠加小幅错相。每个控制点绕局部 Y 写旋转关键帧，位置和段长不变。改变参数时从未烘焙的副本重做。远景密集植被先测实例与关键帧开销，必要时用顶点权重和着色器共用风场。

## 双层蓝花接触检查

使用当前版本生成的详细花园和 Blender 自带的 NumPy。进入技能根目录，设置 `BLENDER` 为可执行文件、`OUT` 为尚不存在的绝对目录。下面以固定机位的 7 秒、24 fps 片段为例。

```sh
set -eu
: "${BLENDER:?set Blender executable}" "${OUT:?set new output directory}"
"$BLENDER" -b --factory-startup --python-exit-code 1 \
  -P scripts/blender_garden.py -- --out "$OUT" --botanical-detail --look sunbreak
"$BLENDER" -b "$OUT/garden.blend" --python-exit-code 1 \
  -P scripts/botanical_motion.py -- --from-static --frames 168 --contact --out "$OUT/wind.blend"
"$BLENDER" -b "$OUT/wind.blend" --python-exit-code 1 -P scripts/audit_petal_contact.py
```

- `--frames` 只和 `--from-static` 一起使用。交付 1–168 帧，169 仅用于闭环检查。用户提供录屏时先区分播放器总时长、横竖屏切换、重播和原镜头的切点。用路沿或花器核对相机是否移动。
- `--contact` 保持花瓣在花头局部 XY 平面的投影，沿 Z 轴弯曲。对投影包围盒相交的面片，用外层最高点约束内层各顶点，按瓣写入 `Contact` 形态键。花瓣根部固定，单向支撑可能产生额外间距。碰到固定根部或修正过大时，先检查层间距与张角再从静态副本重做。
- [检查脚本](../scripts/audit_petal_contact.py) 暂时禁用接触键后再按保存状态复测。每朵每帧计一次，`without_contact` 与 `as_saved` 分别给出检测到的交叉次数和首个位置。保存状态仍有交叉时命令失败。脚本不写回工程。
- 限生成器的双层蓝花，内外层网格需保持原有拓扑与局部坐标。只检查整数帧的层间网格相交，不覆盖同层自碰撞、相邻植株、花心、亚帧、摩擦或双向材料动力学。切换风参数、网格或时长后要重新烘焙和验收。

## 花丛与移动树影

在上面第一条 Blender 命令末尾添加 `--clusters`，第二条末尾添加 `--dapple`。两者可独立选择。烘焙读取静态场景的 `cluster_stems` 并为新增植株生成风动，桶中第 88–99 号仍用较小振幅。只在新建景时更改分布，勿在已烘焙场景上叠加。

`--dapple` 需要 `--from-static`。九组投影叶片原本只绕各自支点摆动，靠近支点的叶片位移很小。加入沿风向依次到来的枝条平移和较弱的横向摆动，使阴影穿过固定路面。移动量按示例场景尺寸设定，改比例时一并调整。先在同一相机、曝光和采样下分别烘焙开关两版，用不含花草的路面区域观察随时间变化的亮度，另查硬边、噪点闪烁及首尾衔接。亮度变化更大本身不能证明更自然。

## 从静态花园到局部风动

使用 Blender 5.2.1 和本技能的 [花园生成器](../scripts/blender_garden.py)。输入为它生成的原始花园，包含 88 株地栽、12 枝切花和 9 个投影控制点。内置 meadow 练习、任意同名物件和导入的 GLB 不适用。进入本 Skill，设置 `OUT` 为不存在的绝对目录。以下命令生成可编辑副本和近景检查帧。

```sh
set -eu
: "${BLENDER:?set Blender executable}" "${OUT:?set new output directory}"
"$BLENDER" -b --factory-startup --python-exit-code 1 \
  -P scripts/blender_garden.py -- --out "$OUT" --look sunbreak
"$BLENDER" -b "$OUT/garden.blend" --python-exit-code 1 \
  -P scripts/botanical_motion.py -- --from-static --out "$OUT/detail.blend"
"$BLENDER" -b "$OUT/detail.blend" --python-exit-code 1 \
  --python-expr 'import bpy; bpy.context.scene.camera=bpy.data.objects["Portrait"]' \
  -o "$OUT/near/####" -f 1,25,49,73,96,97
```

- [局部运动脚本](../scripts/botanical_motion.py) 用 `--from-static` 添加主风和树影，设为 24 fps、96 帧。若输入已用同一风场烘焙主风，去掉此开关，保留原帧范围。核实阵风沿 +X、每周期前进 4 个场景单位。不要对输出重复烘焙。换相机用 `Street`，每台相机使用独立输出目录，把 `-f` 及帧号换成 `-a` 渲染完整周期。
- 保持花茎动画不变。雏菊与矢车菊花盘按方位弯曲，茎上叶片沿长度弯曲，两路形态键共享阵风包络并错相。检查局部空间的花心和叶基固定、梢端有位移。花苞、钟形花和小花簇随枝整体运动。草丛共享网格，绕根部按世界 Y 轴倾斜。用初始朝向相反的两丛草复核波峰时都向 +X 倒。近景形态键会增加文件和求值开销，不能替代碰撞求解。移植时先核对网格原点与尺度，脚本假设花盘和叶片伸展在本地 XY 面，半径约为 1。
- 默认 `--glow 0.68` 在显示变换前扩散高亮、轻微提冷暗部。已有合成树时用 `--glow 0` 保留原树。固定曝光、种子和帧号，分别检查开关效果。白花纹路消失或树荫泛灰时降低强度。先比较同一镜头的定帧，再看叶尖运动时有无高光闪烁。

### 从固定机位过渡到运镜

需要看清近景材质时，确认建景脚本支持 `--botanical-detail` 再将它加到第一条建景命令。固定的 `Street` 与 `Portrait` 先用来检查花形、叶脉和高光。用相同种子、风、焦距和帧号对比两个版本。动态镜头用于成片，单向推进不作无缝循环。

[运镜脚本](../scripts/garden_camera.py) 从上面的 `detail.blend` 复制两台无约束的原始摄像机。使用生成器的种子 27、米制尺度和 96 帧风动作为起点。原机位保留，检查对照时切回原名。每个机位独立渲染 1–96 帧。

```sh
"$BLENDER" -b "$OUT/detail.blend" --python-exit-code 1 \
  -P scripts/garden_camera.py -- --out "$OUT/shots.blend"
"$BLENDER" -b "$OUT/shots.blend" --python-exit-code 1 \
  -o "$OUT/street-move/####" -f 1,48,96
"$BLENDER" -b "$OUT/shots.blend" --python-exit-code 1 \
  --python-expr 'import bpy; bpy.context.scene.camera=bpy.data.objects["Portrait.Move"]' \
  -o "$OUT/near-move/####" -f 1,48,96
```

- `Street.Move` 沿相机右轴向左移动 0.60 米，前移 0.25 米，略微抬高。看花桶底部、路缘和远处植被的视差。裁切不合适时先改轨迹。
- `Portrait.Move` 前移 1.15 米，向右滑动 0.24 米，略微降低机身。继承原来的镜头和景深设置。焦点随花，取景只参考第一帧花心的位置，避免相机追着花茎摇动。
- 两段使用五次多项式平滑起停。更换种子、时长或镜头后复查最近对焦范围、主花留边和运动速度。若要固定机位循环，仍从原静机位渲染，另验首尾接缝。

## 交付工程与帧序列

保留可编辑源、素材来源和许可，记录 Blender 版本、单位、随机种子、相机、色彩管理、透明通道、画幅、帧率与范围。先固定模拟缓存，按[命令行渲染文档](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html)输出独立序列。乱序重取同一帧，检查接触、遮挡、对焦和运动极值。

静机位循环额外检查第 97 帧和第 1 帧的姿态，交付第 1–96 帧。运镜版本检查首中尾和起停速度。交付动画工程时到此即可。用于视频时，附上序列路径和时间规格，交给 Video 剪辑与验收。
