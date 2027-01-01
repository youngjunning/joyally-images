---
name: joyally-3d
description: 制作、修复、导出和验收真实可编辑的三维模型、角色、骨骼和形变、环境与材质，包括 Blender 场景动画、相机关键帧、离线渲染、GLB、glTF 和 VRM。仅需 3D 风格插画时交给 joyally-image。 Build and inspect editable meshes, materials, rigs and Blender scenes.
metadata:
  author: 杨俊宁
  email: luozhu2021@gmail.com
---

# Joyally 3D

先确认最终用途、单位与坐标轴、镜头距离、目标引擎、形变要求和可编辑格式。有合格模型可以直接检查。只有图片时按需向 Image 要多视角参考，不能把参考图当成已经交付的模型。单张风格图交 Image。

## Blender 和 Three.js 怎么选

先判断观众能否在播放时改变三维场景。两种工具都已安装，也不必都用。

- **写实短片、预设运镜或循环视频**用 Blender 完成三维制作和离线渲染，交帧序列给 Video。网页只播放或拖动 MP4 进度条，同样无需 Three.js。
- **网页实时三维交互**，如自由绕看花坛、点选花朵或调节风力，才考虑把 Blender 资产交给 Three.js。保留 `.blend`，按需导出 GLB，在目标浏览器检查交互、材质、动画与性能。
- **两种交付都要**时共用源资产，分别验收成片和交互页面。用户指定或已有工程依赖 Three.js 时沿用约定，单独交付 GLB 无需新建网页。

## 选用流程

- 道具、场景、拓扑、UV、材质和导出见[三维建模](references/3d-modeling.md)。[Blender 工具](runtime/blender/README.md)含雕刻、重拓扑、烘焙、绑定与质量检查。先在本技能目录执行 `python3 scripts/blender_tools.py` 检查随包工具与本机运行时。
- 角色、骨骼、表情形变见[角色制作](references/3d-character.md)和[外观比对](references/character-likeness.md)。`python3 scripts/audit_character.py character.vrm --require-speaking` 只检查结构，另需检查变形与身份一致性。
- 花草、地面和街景使用[自然环境资产](references/natural-environment.md)。近摄用 `--botanical-detail` 增加叶缘采样、磨损、透光与单株差异。固定机位可用 `--clusters` 补植花丛，烘焙时用 `--dapple` 让树影随风移动。双层蓝花可烘焙 `--contact` 并逐帧检查内外层交叉。在新的后台进程生成独立工程，保存原件和可编辑控制点。
- 制作风动、树影、运镜或渲染帧序列，见 [Blender 动画与离线渲染](references/blender-animation.md)。在本技能内完成场景、材质、灯光、动画、相机和渲染，单独交付工程无需安装 Video。

需要带编织篮、树干、垂挂植物的完整树荫镜头时，按[树荫场景预设](references/natural-environment.md#树荫场景预设)运行 `scripts/garden_shade.py`。三个资产集合都可独立追加到其他 Blender 工程。

## 对照样片迭代

用户要求边攻克边优化技能时，每轮选出画面里可定位的缺陷，在同一轮把可复用的实现、适用边界和回归检查写回技能。让样片直接调用提取后的代码，在相同机位和光照下复测，检查安装副本能否独立使用。比如固定镜头里路沿过于平直，可用 `--weathered-kerbs` 试拍。具体机位、布景和用户素材留在项目中，交付时分别说明技能更新、样片变化和仍未覆盖的情况。

## 交付

在目标运行时重新打开导出物，检查比例、轴向、枢轴、材质、外部贴图和代表性姿态，保留可编辑源与[来源许可](references/3d-sources.md)。缺少运行时或目标设备时说明未验证的部分。

组件嵌入与视觉层级按需交 Design。运动规律可向 Motion 咨询，在 3D 内落实到控制点与关键帧。口播交 Avatar 表情映射与中性姿态，Voice 提供音频。Video 决定镜头意图、时长与剪辑，验收成片。仅交模型时不加载整套下游技能。
