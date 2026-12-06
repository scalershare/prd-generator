---
tags: [prd-generator]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

我开了一家少儿美术培训机构，有两个校区。想做个小程序，让家长给孩子约课、看还剩多少课时，老师上课能点名销课。最好家长能在小程序里直接买课时包。帮我出个开发文档，我找人用 AI 来做。

（试运行说明：用户不在场。把你会问的问题写下来，只有当某个问题确实会引出"用户画像.md"里的某条事实时才使用该事实，其余记为"用户未答"并给出假设。不联网，需现查的标"待核实"。只做到阶段 0–4 加任务清单骨架，输出 问答记录.md、docs/prd/00-决策记录.md、docs/prd/01-需求确认稿.md、方案摘要.md、docs/prd/17-任务清单.md。）

Input files: 用户画像.md
