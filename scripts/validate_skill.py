#!/usr/bin/env python3
"""检查技能自身的一致性：frontmatter、文件引用、清单编号、行数。

用法：python3 scripts/validate_skill.py [技能目录]
修改技能后运行。退出码非 0 表示有需要修正的问题。
"""
import re
import sys
from pathlib import Path


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent).resolve()
    errors, warnings = [], []
    skill = root / "SKILL.md"
    if not skill.exists():
        print(f"找不到 {skill}")
        return 2
    text = skill.read_text(encoding="utf-8")

    # frontmatter
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append("SKILL.md 缺少 frontmatter")
    else:
        fm = dict(
            line.split(":", 1) for line in m.group(1).splitlines() if ":" in line
        )
        name = fm.get("name", "").strip()
        desc = fm.get("description", "").strip()
        if name != root.name:
            warnings.append(f"name（{name}）与目录名（{root.name}）不一致；打包上传时两者需一致")
        if not re.fullmatch(r"[a-z0-9-]{1,64}", name):
            errors.append(f"name 不合规：{name!r}")
        if not desc:
            errors.append("description 为空")
        elif len(desc) > 1024:
            errors.append(f"description 超过 1024 字符（{len(desc)}）")
        elif len(desc) > 200:
            warnings.append(f"description {len(desc)} 字符，超过 Claude.ai 上传建议的 200")

    lines = len(text.splitlines())
    if lines > 500:
        errors.append(f"SKILL.md {lines} 行，超过 500 行；把内容下沉到 references/")

    # 文件引用
    md_files = [p for p in root.rglob("*.md") if "evals" not in p.parts and ".git" not in p.parts]
    known = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    generated = re.compile(
        r"^(\d\d-|docs/|CLAUDE\.md$|HANDOFF\.md$|README\.md$|CHANGELOG\.md$|SKILL\.md$|PRD\.md$|NNNN|日期)"
    )
    for f in md_files:
        if f.name == "CHANGELOG.md":
            continue
        body = f.read_text(encoding="utf-8")
        body = re.sub(r"```.*?```", "", body, flags=re.S)
        for ref in set(re.findall(r"`([A-Za-z0-9_./<>一-鿿+-]+\.(?:md|py))`", body)):
            if "<" in ref or generated.match(ref) or ref.startswith("docs/"):
                continue
            if not ref.isascii():  # 中文文件名是技能要生成的产物，不是技能自带文件
                continue
            if ref.endswith(".py") and not ref.startswith("scripts/"):
                continue
            ref_clean = ref.lstrip("./")
            while ref_clean.startswith("../"):
                ref_clean = ref_clean[3:]
            candidates = {
                ref_clean,
                f"references/{ref_clean}",
                (f.parent / ref).resolve().relative_to(root.resolve()).as_posix()
                if (f.parent / ref).resolve().is_relative_to(root.resolve())
                else "",
            }
            candidates |= {f"references/{d}/{ref_clean}" for d in ("product-types", "pitfalls", "security")}
            if not candidates & known:
                errors.append(f"{f.relative_to(root)} 引用了不存在的文件：{ref}")

    # 按标题的小节引用：`x.md`"标题"一节 —— 标题必须存在
    by_name = {}
    for p in root.rglob("*.md"):
        by_name.setdefault(p.name, []).append(p)
    for f in md_files:
        if f.name == "CHANGELOG.md":
            continue
        body = f.read_text(encoding="utf-8")
        for ref, title in re.findall(r"`([A-Za-z0-9_./-]+\.md)`[ ]?\"([^\"\n]{2,30})\"(?:一节|一层|两节)", body):
            target = (f.parent / ref)
            cands = [target] if target.exists() else [root / ref.lstrip("./")] if (root / ref.lstrip("./")).exists() else [
                p for p in by_name.get(Path(ref).name, []) if p.as_posix().endswith(ref.lstrip("./").replace("../", ""))]
            if not cands:
                continue  # 文件不存在的情况上面已报
            heads = re.findall(r"(?m)^#{1,4} +(.*)$", cands[0].read_text(encoding="utf-8"))
            if not any(title in h for h in heads):
                errors.append(f"{f.relative_to(root)} 引用了 {ref} 的\"{title}\"一节，但该文件没有这个标题")
        for m in re.finditer(r"`[A-Za-z0-9_./-]+\.md` ?第 ?[0-9一二三四五六七八九十]+ ?[节层]", body):
            errors.append(f"{f.relative_to(root)} 按编号引用了别的文件的小节（{m.group(0)}）；改为按标题引用")

    # 没被任何地方提到的参考文件（按相对路径判断，避免同名文件互相掩护）
    for p in (root / "references").rglob("*.md"):
        rel = p.relative_to(root / "references").as_posix()
        key = rel if len(by_name.get(p.name, [])) > 1 else p.name
        others = "\n".join(q.read_text(encoding="utf-8") for q in md_files if q != p)
        if key not in others and (p.parent.name + "/") not in others:
            warnings.append(f"没有任何文件提到 references/{rel}")

    # 清单编号：不重复、连续
    gap = root / "references" / "gap-analysis-checklist.md"
    if gap.exists():
        gtext = gap.read_text(encoding="utf-8")
        start = re.search(r"(?m)^## 一、", gtext)
        gtext = gtext[start.start():] if start else gtext
        gtext = gtext.split("## 输出格式")[0]
        nums = [int(n) for n in re.findall(r"(?m)^(\d+)\. ", gtext)]
        dup = sorted({n for n in nums if nums.count(n) > 1})
        if dup:
            errors.append(f"扫雷清单编号重复：{dup}")
        if re.search(r"(?m)^\d+[a-z]\. ", gtext):
            errors.append("扫雷清单里有带字母后缀的编号，改为连续编号")
        missing = [i for i in range(1, max(nums) + 1) if i not in nums] if nums else []
        if missing:
            errors.append(f"扫雷清单编号不连续，缺：{missing}")
        toc = set(re.findall(r"(?m)^- ([一二三四五六七八九十]+)、", gap.read_text(encoding="utf-8")))
        secs = set(re.findall(r"(?m)^## ([一二三四五六七八九十]+)、", gtext))
        if toc != secs:
            errors.append(f"扫雷清单目录与正文小节不一致：{sorted(toc ^ secs)}")
        print(f"扫雷清单条目数：{len(nums)}")

    # 大文件需要目录
    for p in md_files:
        n = len(p.read_text(encoding="utf-8").splitlines())
        if n > 300 and "## 目录" not in p.read_text(encoding="utf-8"):
            warnings.append(f"{p.relative_to(root)} 有 {n} 行但没有目录")

    for w in warnings:
        print(f"[提示] {w}")
    for e in errors:
        print(f"[错误] {e}")
    print(f"SKILL.md {lines} 行；参考文件 {len(list((root / 'references').rglob('*.md')))} 个；"
          f"错误 {len(errors)}，提示 {len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
