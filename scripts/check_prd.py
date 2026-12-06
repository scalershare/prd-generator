#!/usr/bin/env python3
"""检查生成的 PRD 文档：可追溯性、待核实项、疑似密钥、必备文件。

用法：python3 check_prd.py <docs/prd 目录> [--project-root <项目根目录>]

不给 --project-root 时，若 <docs/prd>/../.. 下有 CLAUDE.md，就把它当作项目根目录。
它只做机械检查，不能替代冷读审查和攻击者视角审查。
退出码：0 无错误；1 有错误；2 用法错误。
"""
import argparse
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"(?:FR|SR)-\d{3,}")
PLACEHOLDER = r"(?:<|\[|\$\{|\{\{|your|xxx|\*{3}|example|changeme|placeholder|待|请|换成|填)"
SECRET_PATTERNS = [
    (r"sk-[A-Za-z0-9_-]{20,}", "形似模型接口密钥"),
    (r"AKIA[0-9A-Z]{16}", "形似云访问密钥"),
    (r"LTAI[0-9A-Za-z]{12,}", "形似云访问密钥"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "私钥"),
    (r"gh[pousr]_[A-Za-z0-9]{30,}", "形似代码托管平台令牌"),
    (r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}", "形似令牌"),
    (
        r"(?i)[A-Za-z_]*(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|token)[A-Za-z_]*"
        r"\s*[:=]\s*['\"]?(?!" + PLACEHOLDER + r")[A-Za-z0-9+/_@#%^&!.-]{8,}",
        "形似写死的凭证",
    ),
]
JARGON = re.compile(
    r"(?<![A-Za-z])(?:JWT|ORM|RBAC|REST|QPS|CSRF|XSS|DDL|SQL|Redis|Docker|Nginx|FastAPI|Celery|Webhook|Token)(?![A-Za-z])"
    r"|幂等|乐观锁|熔断|中间件|[见详]\s*(?:FR|SR|TM|ADR|[A-Z])-\d+",
    re.I,
)


def expand_ids(text: str) -> str:
    """把 'FR-001、002' 和 'FR-001~FR-005' 这类简写展开成完整编号。只认顿号分隔的简写。"""

    def rng(m):
        kind, a, b = m.group(1), int(m.group(2)), int(m.group(3))
        if 0 < b - a < 200:
            return "、".join(f"{kind}-{i:03d}" for i in range(a, b + 1))
        return m.group(0)

    text = re.sub(r"(FR|SR)-(\d{3,})\s*(?:~|～|–|—|至|到)\s*(?:(?:FR|SR)-)?(\d{3,})(?!\d)", rng, text)

    def lst(m):
        kind = m.group(1)
        return "、".join(f"{kind}-{n}" for n in re.findall(r"\d{3,}", m.group(0)))

    return re.sub(r"(FR|SR)-\d{3,}(?:\s*、\s*\d{3,}(?!\d))+", lst, text)


def find(d: Path, prefix: str):
    files = []
    for h in sorted(p for p in d.iterdir() if p.name.startswith(prefix)):
        files += sorted(h.rglob("*.md")) if h.is_dir() else [h]
    return files


def read(files):
    return expand_ids("\n".join(f.read_text(encoding="utf-8", errors="replace") for f in files))


def ids(text):
    return set(ID_RE.findall(text))


def section(text: str, title_pattern: str) -> str:
    m = re.search(rf"(?m)^#+ .*(?:{title_pattern}).*$", text)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"(?m)^#+ ", rest)
    return rest[: n.start()] if n else rest


def table_rows(text: str) -> int:
    rows = [l for l in text.splitlines() if l.strip().startswith("|")]
    return max(0, len([r for r in rows if not re.fullmatch(r"[|\s:-]+", r.strip())]) - 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prd_dir")
    ap.add_argument("--project-root")
    a = ap.parse_args()
    d = Path(a.prd_dir)
    if not d.is_dir():
        print(f"不是目录：{d}")
        return 2
    errors, warnings = [], []

    single = d / "PRD.md"  # S 档：技术内容合成单文件
    req, tasks, accept = find(d, "01-"), find(d, "17-"), find(d, "18-")
    record = find(d, "00-决策")
    security = find(d, "10-") or ([single] if single.exists() else [])
    for label, fs in (("00-决策记录", record), ("01-需求确认稿", req), ("17-任务清单", tasks), ("18-验收清单", accept)):
        if not fs:
            errors.append(f"缺少 {label}")
    if not security:
        errors.append("缺少 10-安全设计（S 档应在 PRD.md 中有安全设计一节）")
    if not find(d, "19-"):
        warnings.append("缺少 19-上线清单")

    req_text, task_text, acc_text = read(req), read(tasks), read(accept)
    all_files = sorted(d.rglob("*.md"))

    defined = ids(req_text)
    frs = sorted(i for i in defined if i.startswith("FR"))
    srs = sorted(i for i in defined if i.startswith("SR"))
    if req and not frs:
        errors.append("需求确认稿里没有 FR 编号")
    if req and not srs:
        errors.append('需求确认稿里没有安全需求（SR 编号）；补做"有人使坏的时候"走查')

    # 只有明确标为 P2 / 留到 V2 的需求不要求落到任务
    deferred = set()
    for line in req_text.splitlines():
        if re.search(r"[（(]\s*P2\s*[）)]|优先级\s*[:：]?\s*P2|留到\s*V2|V2\s*再做", line):
            deferred |= ids(line)

    task_ids, acc_ids = ids(task_text), ids(acc_text)
    if tasks:
        for i in sorted(defined - task_ids - deferred):
            errors.append(f"{i} 没有对应的任务")
    if accept:
        for i in sorted(defined - acc_ids - deferred):
            warnings.append(f"{i} 没有对应的验收条目")
    other_ids = ids(read([f for f in all_files if f not in req]))
    for i in sorted(other_ids - defined):
        errors.append(f"{i} 在其他文档中出现，但需求确认稿里没有定义")

    if tasks:
        found_tasks = 0
        for b in re.split(r"(?m)^#{2,4} +(?=T-)", task_text)[1:]:
            found_tasks += 1
            if "验证" not in b:
                errors.append(f"任务 {b.split()[0]} 没有写验证方式")
        # 表格式任务：只检查表头含"验证"一列的表
        col = None
        for line in task_text.splitlines():
            if not line.strip().startswith("|"):
                col = None
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if col is None:
                col = next((k for k, c in enumerate(cells) if "验证" in c), -1)
                continue
            if cells and re.fullmatch(r"T-[0-9A-Za-z]+", cells[0]):
                found_tasks += 1
                if col >= 0 and (len(cells) <= col or not cells[col]):
                    errors.append(f"任务 {cells[0]} 没有写验证方式")
        if not found_tasks:
            errors.append("任务清单里没有找到任务（T-编号）")
        if not re.search(r"安全基础|密钥扫描", task_text):
            errors.append("任务清单里没有安全基础设施任务")
        if not re.search(r"越权|访问他人|未登录", task_text):
            errors.append("任务清单的验证里没有未登录、越权或访问他人数据的测试")
        if "上线准备" not in task_text:
            warnings.append('任务清单里没有"上线准备"里程碑')
        if not re.search(r"端到端", task_text):
            warnings.append("任务清单的里程碑收尾里没有端到端走查")

    # 待核实 / 待定：正文里有，决策记录的登记表就不能是空的
    rec_text = read(record)
    body_pending = sum(len(re.findall(r"待核实|待定", f.read_text(encoding="utf-8", errors="replace")))
                       for f in all_files if f not in record)
    if record:
        registered = table_rows(section(rec_text, "待核实"))
        if body_pending and not registered:
            errors.append(f'正文中有 {body_pending} 处"待核实/待定"，但决策记录的登记表是空的')
        print(f"待核实/待定：正文 {body_pending} 处，决策记录登记 {registered} 行")
        for key in ("基础档", "上线阶段"):
            if key not in rec_text:
                warnings.append(f"决策记录里没有写明{key}")

    sec_text = read(security)
    if security:
        for pat, label in (("威胁", "威胁登记表"), ("密钥", "密钥清单"), ("限频|限流|额度", "盗刷与滥用防护"), ("验证", "安全验证方式")):
            if not re.search(pat, sec_text):
                errors.append(f"安全设计里没有{label}")

    root = Path(a.project_root) if a.project_root else d.parent.parent
    scan = list(all_files)
    extra = [root / n for n in ("CLAUDE.md", "HANDOFF.md", ".env.example")]
    scan += [p for p in extra if p.exists()]
    if not (root / "CLAUDE.md").exists():
        warnings.append(f"没有在 {root} 找到 CLAUDE.md，未扫描（可用 --project-root 指定）")
    for f in scan:
        t = f.read_text(encoding="utf-8", errors="replace")
        seen = set()
        for pat, label in SECRET_PATTERNS:
            for m in re.finditer(pat, t):
                line = t.count("\n", 0, m.start()) + 1
                if (line, label) not in seen:
                    seen.add((line, label))
                    errors.append(f"{f.name}:{line} {label}——文档里不应出现真实凭证，用占位符")

    for f in req + accept:
        hits = sorted({h for h in JARGON.findall(f.read_text(encoding="utf-8", errors="replace"))})
        if hits:
            warnings.append(f"{f.name} 是给用户看的，却出现术语：{'、'.join(hits)}（改写或加解释）")

    for w in warnings:
        print(f"[提示] {w}")
    for e in errors:
        print(f"[错误] {e}")
    print(f"需求 {len(frs)} 条，安全需求 {len(srs)} 条；错误 {len(errors)}，提示 {len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
