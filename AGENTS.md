# Joyally Images 维护约定

- `skills/` 是四个技能的维护源。技能名和包内路径供现有安装、文档和脚本使用。
- `website/` 维护 Joyally Image 官网，`vercel.json` 定义静态部署输出。域名变更后验证首页、架构图指南、CSS、canonical 和旧链接跳转。
- 按最终交付物选择主导技能。跨技能交付按 [协作约定](docs/collaboration.md) 维护。修改路由时同步检查调用方和接收方。
- 调整技能列表时同步更新 `catalog.json` 和 README。保留原许可证、第三方声明和来源链接。
- 修改文本使用 `apply_patch`。先运行 `python3 scripts/validate.py`，再按工作流运行受影响的测试。发布前审查源码、示例、资源和元数据，避免提交凭证、私有素材或本机配置。
- 提交作者使用 `杨俊宁 <luozhu2021@gmail.com>`。GitHub 推送、CI、工具安装和运行环境验收分别记录。
