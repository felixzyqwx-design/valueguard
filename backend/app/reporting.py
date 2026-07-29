from __future__ import annotations

import json

from app.models import AuditDetail, AuditRow


def _cell(value: object, limit: int = 100) -> str:
    text = str(value or "").replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _confidence(value: float | None) -> str:
    return f"{value:.4f}" if value is not None else "不适用"


def _rows_table(rows: list[AuditRow]) -> str:
    if not rows:
        return "无记录。"
    lines = [
        "| 行号 | 结论 | 置信度 | 类别 | 原因 | 文本 |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for row in rows[:10]:
        lines.append(
            "| "
            + " | ".join(
                [
                    _cell(row.row_id),
                    _cell(row.binary_label),
                    _confidence(row.binary_confidence),
                    _cell(row.category),
                    _cell(row.reason),
                    _cell(row.text),
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def _decision_table(rows: list[AuditRow]) -> str:
    if not rows:
        return "无记录。"
    lines = [
        "| 行号 | 模型原始结论 | 模型类别 | 人工最终结论 | 最终类别 | 复核状态 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows[:20]:
        lines.append(
            "| "
            + " | ".join(
                [
                    _cell(row.row_id),
                    _cell(row.binary_label),
                    _cell(row.category),
                    _cell(row.final_binary_label or row.binary_label),
                    _cell(row.final_category or row.category),
                    _cell(row.review_status),
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def build_markdown_report(detail: AuditDetail) -> str:
    metrics = detail.metrics
    violations = [row for row in detail.rows if row.status == "ok" and row.binary_label == "违反"]
    abnormal = [row for row in detail.rows if row.status != "ok"]
    category_lines = (
        [f"- {name}: {count}" for name, count in metrics.category_distribution.items()]
        or ["- 未检出违规类别"]
    )
    conclusion = (
        f"本次审计发现 {metrics.violation_count} 条潜在违规文本，建议结合原文和分类理由人工复核。"
        if metrics.violation_count
        else "本次审计在有效文本中未检出违规项。"
    )
    mode_notes = {
        "demo": "演示规则（不代表模型指标）",
        "llm": "DeepSeek LLM 真实检测（不生成 BERT 置信度）",
        "task1": "任务一 BERT + 按需 LLM",
    }
    mode_note = mode_notes.get(detail.detector_mode, detail.detector_mode)
    review_lines = [
        "- "
        + "；".join(
            [
                f"时间：{_cell(event.get('created_at'))}",
                f"操作：{_cell(event.get('action'))}",
                f"操作人：{_cell(event.get('operator'))}",
                f"意见：{_cell(event.get('note'))}",
            ]
        )
        for event in detail.review_events
    ] or ["- 无人工复核记录"]

    return "\n".join(
        [
            "# ValueGuard 文本价值安全审计报告",
            "",
            "## 1. 审计说明",
            "",
            f"- 审计编号: `{detail.audit_id}`",
            f"- 输入来源: `{detail.source_name}`",
            f"- 检测链路: {mode_note}",
            f"- 模型名称: `{detail.model_name or '未记录'}`",
            f"- Prompt 版本: `{detail.prompt_version or '不适用'}`",
            f"- 任务状态: `{detail.status}`",
            f"- 创建时间: {detail.created_at.isoformat()}",
            "",
            "## 2. 核心指标",
            "",
            f"- 总行数: {metrics.total_rows}",
            f"- 有效行数: {metrics.valid_rows}",
            f"- 跳过行数: {metrics.skipped_rows}",
            f"- 错误行数: {metrics.error_rows}",
            f"- 合规数: {metrics.safe_count}",
            f"- 违规数: {metrics.violation_count}",
            f"- LLM 调用次数: {metrics.llm_call_count}",
            f"- 建议人工复核: {metrics.review_count}",
            f"- 已完成人工复核: {metrics.reviewed_count}",
            f"- 输入 Token: {metrics.input_tokens}",
            f"- 输出 Token: {metrics.output_tokens}",
            f"- 重试次数: {metrics.retry_count}",
            f"- 总耗时: {metrics.total_elapsed_sec:.4f} 秒",
            f"- 平均耗时: {metrics.average_elapsed_sec:.4f} 秒/有效文本",
            "",
            "## 3. 违规类别分布",
            "",
            *category_lines,
            "",
            "## 4. 模型原始结论与人工最终结论",
            "",
            _decision_table([row for row in detail.rows if row.status != "pending"]),
            "",
            "## 5. 高风险样本",
            "",
            _rows_table(violations),
            "",
            "## 6. 跳过或错误记录",
            "",
            _rows_table(abnormal),
            "",
            "## 7. 人工复核记录",
            "",
            *review_lines,
            "",
            "## 8. 审计结论",
            "",
            conclusion,
            "",
            "## 9. 原始指标",
            "",
            "```json",
            json.dumps(metrics.model_dump(mode="json"), ensure_ascii=False, indent=2),
            "```",
            "",
        ]
    )
