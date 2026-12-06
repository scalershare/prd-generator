# 回放测试

每个子目录是一个测试用例：一段用户原话，加一份"用户知道但不会主动说"的画像。测试检查技能能否在需求与方案阶段就问出并落实那些在真实项目里造成返工的事项。

- `replay-campus-ai-matching`：改编自一个真实上线项目的原始需求，判定条件对应该项目复盘出的返工与事故。
- `miniprogram-kids-art-booking`：检验对小程序 + 支付 + 未成年人这一组合的覆盖。

修改技能后重跑，对比通过率。用 Claude Code 运行：在技能目录执行 `claude plugin eval . --scaffold --allow-tools Write,Edit,Bash`（会产生真实的模型调用费用）。

新增用例的最好来源是项目复盘：把"当初 PRD 漏掉的事"写成判定条件。
