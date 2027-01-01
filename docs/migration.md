# 从旧仓库迁移

## 真实三维资产

新安装使用 `npx skills add youngjunning/joyally-images --skill joyally-3d`。建模、角色检查与 Blender 工作坊在 `joyally-3d` 下独立运行。Image 继续处理 3D 风格插画与建模参考图。原 Image 中的 `blender_tools.py`、`audit_character.py` 和 `blender_garden.py` 在两个技能同级安装时转发。分开放置时直接使用 3D 包内同名脚本。先验证新入口，再更新原调用方。需要旧版完整离线包时可从[拆分前的 Image](https://github.com/youngjunning/joyally-images/tree/d902b91/skills/joyally-image)恢复，使用独立目录避免覆盖当前安装。

## 从 Video 迁移 Blender 脚本

将[原 Video 脚本](https://github.com/youngjunning/joyally-skills/tree/729845a/skills/design/joyally-video/scripts)的工作目录切到 `joyally-3d`，保留 `scripts/` 下的文件名和参数。`meadow.py` 建立独立草地，`breeze.py` 提供风动，`botanical_motion.py` 和 `garden_camera.py` 依次处理花园副本。更新 Python 模块搜索路径和自动化命令，按[动画指南](../skills/joyally-3d/references/blender-animation.md)试跑。旧版 Video 无需参与运行。

## 最初的四个技能

Joyally Images 汇集 Image、Diagrams、Charts 和 Icons。技能名保持一致，四个目录直接放在 `skills/` 下。合并 Image 的图像搜索和工具栏源图检查时保留了现行的结构图、数据图和图标分流。结构图示例使用 Diagrams 中的维护版本。

| 原入口 | 现行版本 | 兼容方式 |
| --- | --- | --- |
| `youngjunning/joyally-skills` 中的四个技能 | [本仓库列表](../README.md) | 保留旧技能目录和命令。新改动在本仓库维护 |
| `youngjunning/joyally-image` | [Image 技能](../skills/joyally-image/SKILL.md) | 官网迁入本仓库 `website/`，主域名为 `images.youngjunning.com` |
| Charts 里的旧制图命令 | [Diagrams 技能](../skills/joyally-diagrams/SKILL.md) | 同时安装 Charts 和 Diagrams 后兼容命令转到 Diagrams |

官网沿用既有 Vercel 项目，生产分支为本仓库的 `main`，静态根目录为 `website/`。主域名是 [images.youngjunning.com](https://images.youngjunning.com/)。原域名 `image.youngjunning.com` 负责向新域名跳转，并保留请求路径。

在新环境先用 `npx skills add youngjunning/joyally-images --list` 检查可见技能，再选择安装目标。同一 Agent 如果已经装过旧副本，迁移时检查最终生效的来源。仓库迁移本身不会更改使用者的安装路径。

合并入口和披露检查见 [校验工作流](../.github/workflows/validate.yml)。各项校验分别覆盖目录和引用、图像本地处理、Diagrams 运行时及 Charts 转发。实际生图服务、目标产品安装与站点部署各自需要运行环境回读。
