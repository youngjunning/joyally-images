# Blender 自然环境资产

交付可编辑模型时，先按[三维建模](3d-modeling.md)明确单位、画幅、镜头距离和下游引擎。最终交付是视频时，由 Video 定镜头意图和时间，3D 制作风动、相机动画与渲染序列。只需要插画时继续走图像流程。用户只有参考封面时，记录能看到的形态、色彩和光向，运动与声音保留为待核项。

## 先跑两个机位

[blender_garden.py](../scripts/blender_garden.py) 是独立的程序化资产示例，在 Blender 5.2.1 的 Cycles 上验证。无需下载模型、启用插件或提供图像 API 凭证。从本 Skill 根目录启动全新后台进程。建景会重建空场景，不要在已有工程里调用 `build`。将 `BLENDER` 设为程序路径，`OUT` 设为尚不存在的新目录。

```sh
set -eu
: "${BLENDER:?set Blender executable}" "${OUT:?set new output directory}"
"$BLENDER" -b --factory-startup --python-exit-code 1 \
  -P scripts/blender_garden.py -- --out "$OUT" --seed 27
"$BLENDER" -b "$OUT/garden.blend" --python-exit-code 1 \
  --python-expr 'import bpy; s=bpy.context.scene; s.camera=bpy.data.objects["Street"]' \
  -o //street- -f 1
"$BLENDER" -b "$OUT/garden.blend" --python-exit-code 1 \
  --python-expr 'import bpy; s=bpy.context.scene; s.camera=bpy.data.objects["Portrait"]' \
  -o //portrait- -f 1
```

检查 `garden.blend`、`street-0001.png` 和 `portrait-0001.png`。工程保存两台相机、88 株地栽花、桶内 12 枝切花与街景构件。白花围绕生长点成簇散布，种子控制分布与几何变体，植株编号控制局部姿态。默认机位和光照围绕种子 27 调整，改种子后要重看遮挡。示例没有对物种、工程尺寸和重力形变做科学标定。

## 固定机位下的花丛和街景

先用路沿转角、树干和花器的位置试拍。需要更密的蓝花时，在建景命令增加 `--clusters`。示例在原有 100 株之外增加四簇共 46 株，保留原编号与随机序列。每簇由中心向外按带扰动的螺旋分布，外围降低高度，间插更矮的白色小花。定制时在 `garden()` 之后调用一次 `underplant(parts, seed, patches)`，每组依次给出中心 X、Y、基准高度、半径和株数。限定在土面 Z=0 的空地，避开树根、花器和焦点，单独检查相邻花头的遮挡和穿插。参数不会自动识别障碍物。

从相机看花丛在风动最强时是否仍有空隙。叶片太暗先核对遮光物和花头朝向，路面上笔直的黑线先排查网格缝隙。让石块接缝错位，倒角后细分边缘再加小幅位移。碎石、磨损和下垂植物沿受力边或接缝分布，检查根部落点和接触阴影。自定义街景布置需要按机位另做。

### 路沿磨损

建景时可加 `--weathered-kerbs`，可与 `--clusters`、`--maps` 和 `--botanical-detail` 合用。13 段路沿在倒角之后做简单细分，再用共享的全局噪声纹理驱动法线方向的位移。视口细分 2 级，渲染 4 级。相邻石块从同一空间取样，保留原来的块间缝隙设计。关掉末尾的位移修改器可单独对照轮廓和受光变化。

自定义布景时对新生成且已倒角的静止路沿列表调用一次 `weather_kerbs(blocks)`。示例以米为单位，噪声尺度 0.06，位移强度 0.021，默认中值 0.5。细小接缝可能因位移变窄，请检查转角和排水口。缩放模型时须同步调整两项数值。全局坐标适用于固定布景，移动的石块会穿过噪声场。碎石、错位和苔藓需要另行布置。

## 树荫场景预设

[独立建景脚本](../scripts/garden_shade.py) 从空场景构建一个固定机位的树荫花坛。它包含七簇补植、路沿磨损、枝叶投影、风动和双层蓝花接触修正。进入技能目录，设置 `BLENDER` 为 Blender 5.2 可执行文件，`OUT` 为新的绝对目录。

```sh
set -eu
: "${BLENDER:?set executable}" "${OUT:?set new directory}"
"$BLENDER" -b --factory-startup --python-exit-code 1 -P scripts/garden_shade.py -- --out "$OUT" --frames 24
"$BLENDER" -b "$OUT/shade.blend" --python-exit-code 1 -P scripts/audit_petal_contact.py
"$BLENDER" -b "$OUT/shade.blend" -o //frames/#### -f 1,13,25
```

默认使用程序化地表。可在建景命令后加 `--maps` 和下方九张本地贴图的目录。保留基底 `garden.blend` 和完成布景、动画的 `shade.blend`。默认 24 fps，7 秒用 `--frames 168`。用 `-a` 代替抽帧参数渲染全部交付帧，额外校验帧不入片。声音和调色在交付阶段处理。

在 Blender 通过 Append 选择 `shade.blend` 的 Collection，按需引入 `Woven basket`（篮体、花枝、篮口补光）、`Plane trunk`（树干和树皮纹理）或 `Hanging plants`（垂蔓与小花）。在集合中移动同名空物体可整体调整，切换集合的渲染开关可做对照。换场景后重新检查比例、着地、篮口补光和垂蔓与石沿的贴合。画外投影、相机和花坛留在原场景，树干不含完整树冠，垂蔓没有独立的物理模拟。

## 近摄下的花瓣与叶脉

在建景命令末尾加 `--botanical-detail`，输出到新目录。默认仍使用轻量花形与固定透光比例。先以同一种子、机位和光线对照，再按[动画指南](blender-animation.md)在本工程副本中制作相机运动。

- 每株双层蓝花和雏菊形白花独立取样花瓣数、张角、扭转和边缘起伏，茎叶各自变化宽度和姿态。随机序列由种子和植株编号决定，地栽位置和花茎控制点沿用原布局。花苞、钟形花仍走原来的材质路径。
- 花瓣与叶片保留顶点属性 `blade_frame`，三个分量分别记录根到尖的位置、左右边缘间的有符号坐标与方位角。材质据此绘制花瓣纵向纤维、叶片中脉与弧形侧脉。凹凸和透光跟随表面，形态键弯曲后仍使用原属性。导出到其他引擎前应烘焙或重建材质。
- 透光使用漫透射着色器，边缘和尖端权重较高，脉络处较低。逆光下固定几何与曝光，在材质节点中对照分区权重和原固定值。再关掉凹凸与色素叠加，分别排查纹路过粗、闪烁和高光截断。这是薄片近似，未测量组织厚度或物种光学参数。
- 本选项增加花盘顶点数和独立网格。交接形态键前核对内外层的穿插、花心遮挡与叶基连接。远景或预演可沿用默认设置。

### 叶缘、斑点与局部磨损

近景模式的茎叶网格沿长度划分 64 段、横向 12 段。边缘起伏、单侧缺刻和叶尖弯曲直接改变几何。顶点属性 `weathering` 驱动干边与斑点的颜色，沿用叶片自身坐标。共享网格也共享痕迹，查看相邻叶片时注意重复。单独放大同一片叶子对照轮廓，再用交付尺寸看斑点是否喧宾夺主。

详细花盘按相邻花瓣的角度限制横向宽度。双层蓝花的内外层另外使用[接触约束和逐帧检查](blender-animation.md#双层蓝花接触检查)。花瓣数和宽度改变后需复查层间间距与花心遮挡。

## 加入表面细节和光色

不传 `--maps` 时使用程序化材质。需要真实路面细节时，从下列原始页面选择 2K JPG 的 diffuse、roughness、displacement 三类贴图，放入同一个目录。示例按 [Poly Haven 资产许可](https://polyhaven.com/license) 使用 CC0 素材。脚本只读取本地文件，文件名不能证明来源，替换资产时另核许可。

| 表面 | 资产与文件名前缀 | 每次平铺的宽度 |
| --- | --- | --- |
| 路缘、铺地 | [cracked_concrete](https://polyhaven.com/a/cracked_concrete) | 2 m |
| 路面 | [asphalt_02](https://polyhaven.com/a/asphalt_02) | 3 m |
| 土层 | [forest_ground_04](https://polyhaven.com/a/forest_ground_04) | 3.15 m |

每组文件名为前缀加 `_diff_2k.jpg`、`_rough_2k.jpg`、`_disp_2k.jpg`。从全新目录生成，例如：

```sh
"$BLENDER" -b --factory-startup --python-exit-code 1 \
  -P scripts/blender_garden.py -- --out "$OUT-scanned" --seed 27 \
  --maps "$MAPS" --look sunbreak
```

三组必须齐全。缺图时按报错补齐，或明确去掉 `--maps` 后生成程序化版本。颜色按 sRGB，粗糙度和高度按 Non-Color。高度只进 Bump，不改变几何轮廓。静态街景沿世界坐标投影，移动构件前应改用局部坐标或烘焙 UV 以免纹理滑动。9 张图随工程打包，交接前移开原贴图目录，再开工程检查材质。

`--look neutral` 保留默认光色。`--look sunbreak` 使用 AgX 中高对比、略暖的直射光和冷色天空补光。对比时固定机位、种子与贴图单独切换光色，查看白花高光和背景暗部是否还有细节。已在 Blender 里渲染观感时，下游勿重复套用同一变换。

## 按镜头调整

| 检查 | 可编辑的位置 | 失败时怎么改 |
| --- | --- | --- |
| 近景花瓣能否看清脊线、边缘和重叠 | `blades` 沿花瓣长度生成曲面和顶点属性 `pigment`，`centre` 把螺旋花心合成一份网格 | 先调张开角、弯曲和瓣长，再调色带。避免每朵花共用同一轮廓 |
| 逆光时薄片能否透出颜色 | `material` 混合 Principled 与 Translucent，遮光叶片仍投影 | 在副本里分别用正光、逆光和关闭透光的对照帧检查。暗部先查天空补光与投影方向，不靠自发光提亮 |
| 花与草是否扎根 | `plant` 设置分段轴心，`garden` 放置低草、远景和连接到土层的三叶草 | 侧看茎叶连接，检查近景穿插、重复株形与远景露底。调整株高、间距和景深后检查运动极值 |
| 街景尺度、接触和表面是否可信 | `streetscape` 生成倒角路缘、基座、金属槽条和地面。`grain` 控制颜色斑驳与微表面凹凸 | 低机位查缝隙漏光。路缘与铸铁分别检查反光与粗糙度。近摄需要缺口、风化或排水结构时补真实几何或有授权的扫描资产 |

同一网格可被多个对象引用。改某一株前先复制需要独立编辑的 mesh 或材质。示例使用对象坐标和点属性，直接导出 GLB 不保证保留着色。需要 Three.js 时先按目标尺寸展开 UV、烘焙贴图，明确双面与透光近似，再在目标端回读。外部资产记录来源、许可证、依赖和修改范围。

## 复用和交接

在新的空场景或工程副本中，把本 Skill 的 `scripts` 加入 Blender 的 Python 模块路径。可直接调用 `kit` 和 `plant` 添加单株，无需重置场景。数值按米设计，Z 向上，根部沿局部 Y 轴弯曲。植株编号在同一场景中保持唯一。

```python
from blender_garden import kit, plant
parts = kit(seed=27)
controls = plant(parts, index=120, origin=(0, 0, 0), height=.72, form="bell")
```

`form` 任选 `cornflower`（双层蓝花）、`bell`（钟形花）、`bud`（花苞）、`daisy`（白色雏菊形）或 `spray`（分枝白花）。不传时沿用原来的 `white` 参数。已建植株可读 `Flower.{i}["form"]`。这些是静态形态变体，不包含花苞开放的时间动画。

在动画副本中把本技能的 `scripts` 目录加入模块路径，使用 [breeze.py](../scripts/breeze.py)。完整示例见 [Blender 动画与离线渲染](blender-animation.md)。已有场景用 `[bpy.data.objects[f"Stem.{i}.{j}"] for j in range(4)]` 取得第 i 株的控制点。花头为 `Flower.{i}`，树影控制点为 `Shade.0` 至 `Shade.8`。不要给共享网格重复写关键帧。

```python
import bpy
from breeze import bake_breeze
bpy.context.view_layer.update()
bake_breeze(controls, controls[0].matrix_world.translation.x, 120, 96, strength=.8)
```

地栽编号 0–87。切花编号 88–99，以 `Flower pail` 为父对象。桶内用较弱的风，按根部世界坐标计算相位，抽查花茎和桶口的间隙。桶、提梁和落叶保持静止。

默认从第 1 帧至第 96 帧交付一个周期，另取第 97 帧与首帧比对。改变周期时同步调整校验帧。回读根与梢端、接缝速度、遮挡和投影。内外层接触检查之外仍需近景验收。
