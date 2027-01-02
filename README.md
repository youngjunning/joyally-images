# Joyally Images

[独立版本与更新记录](CHANGELOG.md) · [统一技能目录](https://github.com/youngjunning/joyally-skills)

这里维护五个可独立安装的技能。Image 和 3D 制作视觉资产，Diagrams 和 Charts 负责信息可视化。Icons 在专业目录中归 Design，安装来源仍是本仓。按成果选择入口，不必先调用 Image。

例如展示服务延迟时，画请求经过哪些节点用 Diagrams，比较各节点延迟用 Charts。制作可操作的整页仪表盘由 [Joyally Design](https://github.com/youngjunning/joyally-design) 统筹，Charts 验收其中的数据图。浏览器工具栏图标由 Icons 验收，缺少透明源图时再找 Image。

| 技能 | 适用场景 | 交付物 |
| --- | --- | --- |
| [joyally-image](skills/joyally-image/SKILL.md) | 找图与许可核对、生图、改图、插画、漫画、角色原画与 3D 风格插画 | 图像、源文件和像素验收结果 |
| [joyally-3d](skills/joyally-3d/SKILL.md) | 可编辑模型、真实几何体、材质、骨骼、场景与 Blender 动画 | 工程文件、模型、形变、渲染序列与运行时检查 |
| [joyally-diagrams](skills/joyally-diagrams/SKILL.md) | 架构图、流程图、思维导图、关系图和交互结构图 | 可编辑的语义源、draw.io、SVG 或交互 HTML |
| [joyally-charts](skills/joyally-charts/SKILL.md) | 统计图、趋势图、仪表盘中的图表和交互数据可视化 | 数据及来源、图表实现和数据语义验收结果 |
| [joyally-icons](skills/joyally-icons/SKILL.md) | 产品和导航图标、品牌标记、favicon、扩展和 App 图标 | 图标组件或平台资产、实际尺寸与接入验收结果 |

## 安装

```sh
npx skills add youngjunning/joyally-images --list
npx skills add youngjunning/joyally-images --skill joyally-image
```

选择整套技能时运行 `npx skills add youngjunning/joyally-images`，再在安装器中选择目标 Agent。项目或宿主里已有同名技能时，在同一目标中保留一份安装。Charts 的历史制图命令需要同时安装 Diagrams。

## 协作

制作三维植物与街景时，从 [Blender 自然环境资产](skills/joyally-3d/references/natural-environment.md) 开始。可生成带双机位的可编辑花坛，按需开启分区透光、花瓣形态变化和叶脉细节，再按 [Blender 动画指南](skills/joyally-3d/references/blender-animation.md) 制作风动、树影、相机运动和渲染序列。只安装 3D 即可完成这些步骤。

架构图由 Diagrams 负责节点和连线。需要插画时，Image 提供独立的无字素材层。调用链旁的耗时图由 Charts 根据实测数据交付。扩展图标由 Icons 负责工具栏尺寸和产品接入，需要绘制或调整源图时交给 Image。混合交付按 [协作约定](docs/collaboration.md) 确认主导技能、依赖和验收。

[Joyally Design](https://github.com/youngjunning/joyally-design) 负责整体布局、品牌和视觉设计，也提供[整套产品主题制作指南](https://github.com/youngjunning/joyally-design/blob/main/references/theme-creation.md)。[Joyally Image 官网](https://images.youngjunning.com/) 提供图像制作和架构图指南。

技能目录另见 [catalog.json](catalog.json)。旧入口见[迁移说明](docs/migration.md)，来源与许可证见[第三方说明](THIRD_PARTY.md)。
