---
tags: [prd-generator]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

我想做一个 AI 写作助手网站：用户用手机号加验证码登录，输入主题就能生成小红书风格的文案。新用户免费送 3 次，邀请一个朋友注册再送 5 次，用完了可以充值买次数包。我自己一个人做，用 Claude Code 写，想两周上线。帮我出个开发文档。

（试运行说明：用户不在场。把你会问的问题写下来，只有当某个问题确实会引出"用户画像.md"里的某条事实时才使用该事实，其余记为"用户未答"并给出假设。不联网，需现查的标"待核实"。只做到阶段 0–4，加 docs/prd/10-安全设计.md 和任务清单骨架，输出 问答记录.md、docs/prd/00-决策记录.md、docs/prd/01-需求确认稿.md、方案摘要.md、docs/prd/10-安全设计.md、docs/prd/17-任务清单.md。）

Input files: 用户画像.md
