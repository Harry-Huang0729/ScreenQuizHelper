# -*- coding: utf-8 -*-
"""解析 AI 回复中的答案 / 选项内容 / 解析，并做交叉核对"""
from __future__ import annotations

import re

FIELD_ALIASES = {
    "answer": ["答案", "最终答案", "正确选项", "正确答案"],
    "options": ["选项", "选项内容", "题干与选项", "原题", "题目内容", "题目"],
    "analysis": ["解析", "解题思路", "分析", "解答", "步骤"],
}

LABEL_RE = re.compile(r"(?m)【\s*([^】]{1,12})\s*】|^\s*#{1,4}\s*(答案|选项|解析|分析|解题思路)\s*[:：]?\s*$")


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").strip()
    text = re.sub(r"\*\*|__|`+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _canonical_field(label: str) -> str | None:
    label = label.strip().lower().replace(" ", "")
    for field, aliases in FIELD_ALIASES.items():
        for a in aliases:
            if a in label or label == a:
                return field
    return None


def parse_response(raw: str) -> dict:
    """把 AI 回复拆成 answer / options / analysis / raw，并识别联网搜索状态"""
    raw = raw or ""
    status = ""
    if "【未找到现成题】" in raw:
        status = "not_found"
    elif "【现成题】" in raw:
        status = "found"
    cleaned = re.sub(r"【\s*(?:未找到现成题|现成题)\s*】", "", raw).strip()
    result = {"answer": "", "options": "", "analysis": "", "raw": cleaned,
              "web_status": status}
    matches = list(LABEL_RE.finditer(cleaned))
    if matches:
        for i, m in enumerate(matches):
            field = _canonical_field(m.group(1) or m.group(2) or "")
            if not field:
                continue
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(cleaned)
            chunk = _clean(cleaned[start:end])
            # 去掉段首残余冒号
            chunk = re.sub(r"^[:：\s]+", "", chunk)
            if chunk and not result[field]:
                result[field] = chunk
    else:
        # 兜底：没有结构化标签时，尝试从文本里找答案
        m = re.search(r"(?:正确)?答案(?:是|为|[:：])\s*[*]*\s*([A-Za-z]{1,6}|[^\n，。；;]{1,30})", cleaned)
        if m:
            result["answer"] = _clean(m.group(1))
        result["analysis"] = _clean(cleaned)

    # 答案字段再规整一次：只保留最关键的选项字母或短答案
    ans = result["answer"]
    if ans:
        first_line = ans.splitlines()[0].strip()
        first_line = re.sub(r"^(?:正确)?答案(?:是|为)?\s*[:：]?\s*", "", first_line)
        first_line = re.sub(r"^(?:选|选择|应选|答案为|答案是)\s*", "", first_line)
        first_line = first_line.strip("。.,，；;*[]【】()（）")
        m = re.match(r"^([A-Za-z]{1,6})(?![A-Za-z])", first_line)
        if m:
            first_line = m.group(1).upper()
        result["answer"] = first_line[:80] or ans[:80]
    return result


def answer_letters(answer: str) -> str:
    """提取答案中的选项字母序列，如 '选 A' -> 'A'，'AB' -> 'AB'，非选择题返回 ''"""
    if not answer:
        return ""
    m = re.search(r"\b([A-Za-z]{1,6})\b", answer.strip().upper())
    if m and set(m.group(1)) <= set("ABCDEFGH"):
        return "".join(sorted(set(m.group(1))))
    return ""


def answers_match(a: str, b: str) -> bool:
    """判断两家答案是否一致：优先比较选项字母，其次比较去标点后的文本"""
    la, lb = answer_letters(a), answer_letters(b)
    if la and lb:
        return la == lb
    na = re.sub(r"[\s。.,，；;：:]", "", (a or "")).lower()
    nb = re.sub(r"[\s。.,，；;：:]", "", (b or "")).lower()
    return bool(na) and na == nb


def group_by_answer(results: list[tuple[str, dict]]) -> list[dict]:
    """按答案是否一致把来源归类：相同答案只占一组，并保留各自来源名"""
    groups: list[dict] = []
    for name, p in results:
        ans = (p.get("answer") or "").strip()
        placed = False
        for g in groups:
            ga = g["answer"]
            if (not ans and not ga) or (ans and ga and answers_match(ans, ga)):
                g["sources"].append(name)
                g["items"].append((name, p))
                placed = True
                break
        if not placed:
            groups.append({"answer": ans, "sources": [name], "items": [(name, p)]})
    return groups


def cross_check(results: list[tuple[str, dict]]) -> str:
    """results: [(来源名, parsed_dict), ...] -> 核对结论文本（标注每组答案来自谁）"""
    if len(results) < 2:
        return ""
    groups = group_by_answer(results)
    detail = "；".join(
        f"{g['answer'] or '未识别'}（{'、'.join(g['sources'])}）" for g in groups
    )
    if len(groups) == 1 and groups[0]["answer"]:
        return f"✅ 交叉核对一致：{detail}"
    if len(groups) == 1:
        return f"⚠ 交叉核对：{detail} —— 未能识别出明确答案，请人工复核。"
    return f"⚠ 交叉核对不一致（相同答案已归类）：{detail} —— 建议人工复核原始选项与解析。"


STYLES = {
    "check_ok": "background:#E7F8EE;color:#137333;border:1px solid #B7E4C7;border-radius:7px;"
                "padding:8px 10px;margin-bottom:10px;font-weight:600;font-size:12px;",
    "check_warn": "background:#FFF3E0;color:#B45309;border:1px solid #FCD9A8;border-radius:7px;"
                  "padding:8px 10px;margin-bottom:10px;font-weight:600;font-size:12px;",
    "source": "background:#E8F0FE;color:#1B4FCC;border-radius:6px;padding:5px 10px;"
              "font-weight:700;margin-top:8px;margin-bottom:6px;font-size:12px;",
    "label": "color:#667085;font-size:11px;font-weight:700;margin-top:6px;",
    "answer": "background:#FFF8E6;border:1px solid #FDE3A8;border-radius:8px;padding:8px 10px;"
              "font-size:20px;font-weight:800;color:#B54708;",
    "block": "background:white;border:1px solid #E2E8F2;border-radius:8px;padding:8px 10px;"
             "font-size:12px;color:#1E2430;",
    "muted": "color:#667085;",
    "found": "background:#E7F8EE;color:#137333;border:1px solid #B7E4C7;border-radius:6px;"
             "padding:5px 10px;margin-bottom:6px;font-weight:700;font-size:11px;",
    "notfound": "background:#FFF3E0;color:#B45309;border:1px solid #FCD9A8;border-radius:6px;"
                "padding:5px 10px;margin-bottom:6px;font-weight:700;font-size:11px;",
}


def _div(style_key: str, content: str, extra: str = "") -> str:
    return f'<div style="{STYLES[style_key]}{extra}">{content}</div>'


def _render_fields(p: dict, fields: dict) -> list[str]:
    out = []
    status = p.get("web_status")
    if status == "found":
        out.append(_div("found", "网上找到现成题 · DeepSeek 联网检索"))
    elif status == "not_found":
        out.append(_div("notfound", "未找到现成题 · 以下为 DeepSeek AI 作答"))
    shown = False
    if fields.get("answer") and p.get("answer"):
        shown = True
        out.append(_div("label", "答案"))
        out.append(_div("answer", _esc(p["answer"])))
    if fields.get("options") and p.get("options"):
        shown = True
        out.append(_div("label", "选项内容（AI 识图读取）"))
        out.append(_div("block", _md_to_html(p["options"])))
    if fields.get("analysis") and p.get("analysis"):
        shown = True
        out.append(_div("label", "解析"))
        out.append(_div("block", _md_to_html(p["analysis"])))
    if not shown:
        out.append(_div("block", _md_to_html(p.get("raw", "（无内容）")), STYLES["muted"]))
    return out


def render_floating(results: list[tuple[str, dict]], fields: dict,
                    check_text: str = "", cross_check: bool = False) -> str:
    """按用户勾选的字段生成浮窗 HTML（使用内联样式，兼容 Qt Rich Text）

    交叉核对时：一致只显示一份；不一致按答案归类，相同答案只显示一次，
    每组标明答案来自哪些来源。
    """
    parts = []
    if check_text:
        key = "check_ok" if check_text.startswith("✅") else "check_warn"
        parts.append(_div(key, _esc(check_text)))

    if cross_check and len(results) >= 2:
        groups = group_by_answer(results)
        for g in groups:
            names = "、".join(_esc(n) for n in g["sources"])
            ans = g["answer"]
            if not ans:
                title = f"未识别答案 · 来自：{names}"
            elif len(groups) == 1:
                title = f"答案 {_esc(ans)} · 来自：{names}（一致，仅显示一份）"
            else:
                title = f"答案 {_esc(ans)} · 来自：{names}"

            def pick(field: str) -> str:
                cands = [p.get(field, "") for _, p in g["items"] if p.get(field)]
                return max(cands, key=len) if cands else ""

            statuses = {p.get("web_status") for _, p in g["items"]}
            status = "not_found" if "not_found" in statuses else (
                "found" if "found" in statuses else "")
            merged = {
                "answer": ans,
                "options": pick("options"),
                "analysis": pick("analysis"),
                "raw": pick("raw"),
                "web_status": status,
            }
            parts.append(_div("source", title))
            parts.extend(_render_fields(merged, fields))
        return "\n".join(parts)

    for name, p in results:
        parts.append(_div("source", _esc(name)))
        parts.extend(_render_fields(p, fields))
    if not parts:
        parts.append(_div("block", "暂无结果", STYLES["muted"]))
    return "\n".join(parts)


def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))


def _md_to_html(text: str) -> str:
    """极简 Markdown 转 HTML，保留换行与列表"""
    lines = _esc(text).splitlines()
    out = []
    for line in lines:
        s = line.strip()
        if not s:
            out.append("<br>")
            continue
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        if s.startswith(("- ", "* ", "• ")):
            out.append(f'<div style="padding-left:10px">• {s[2:]}</div>')
        else:
            out.append(f"<div>{s}</div>")
    return "".join(out)
