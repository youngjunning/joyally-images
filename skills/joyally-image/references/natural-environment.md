# Blender 自然环境资产

交付可编辑模型时，先按[三维建模](3d-modeling.md)明确单位、画幅、镜头距离和下游引擎。最终交付是视频时，由 `joyally-video` 控制风、镜头、节奏和时间线。只需要插画时继续走图像流程。用户只有参考封面时，记录能看到的形态、色彩和光向，运动与声音保留为待核项。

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

检查 `garden.blend`、`street-0001.png` 和 `portrait-0001.png`。前者保存两台相机、程序化材质、88 株花和路缘构件。种子控制分布与几何变体，稳定的植株编号控制局部姿态。默认机位和光照围绕种子 27 调整，改种子后要重看遮挡。本例表达一种花丛造型，物种、真实工程尺寸和重力形变未做科学标定。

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
controls = plant(parts, index=120, origin=(0, 0, 0), height=.72)
```

若视频技能已提供 `breeze.py`，在动画副本中把其实际脚本目录加入模块路径，再执行下面的交接。已有场景用 `[bpy.data.objects[f"Stem.{i}.{j}"] for j in range(4)]` 取得第 i 株的控制点。花头为 `Flower.{i}`，树影控制点为 `Shade.0` 至 `Shade.8`。不要给共享网格重复写关键帧。

```python
from breeze import bake_breeze
bake_breeze(controls, controls[0].location.x, 120, 96, strength=.8)
```

从第 1 帧至第 96 帧交付一个周期，另取第 97 帧与首帧比对。回读根与梢端、接缝速度、遮挡和投影。程序化示例未求解碰撞，不能用通过脚本检查代替近景验收。
