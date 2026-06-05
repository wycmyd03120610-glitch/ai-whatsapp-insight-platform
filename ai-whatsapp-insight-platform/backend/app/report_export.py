import io
import json
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from .analysis_result import load_analysis_result


NO_DATA = "暂无数据"

# Export modules must render from analysis_result.json only.
report_sections = [
    "overview",
    "ai_native_summary",
    "ai_native_scene",
    "ai_native_keywords",
    "ai_native_sentiment",
    "ai_native_risks",
    "ai_native_recommendations",
    "daily_message_trend",
    "hourly_activity_distribution",
    "top_senders",
    "complaint_categories",
    "top_complaints",
    "risk_messages",
    "follow_up_users",
    "operation_suggestions",
    "representative_messages",
]

SECTION_TITLES = {}
SECTION_TITLES.update({
    "ai_native_summary": "AI总结",
    "ai_native_scene": "场景分析",
    "ai_native_keywords": "高频问题",
    "ai_native_sentiment": "情绪分析",
    "ai_native_risks": "风险分析",
    "ai_native_recommendations": "AI建议",
})

SECTION_TITLES = {
    "overview": "总览",
    "daily_message_trend": "每日消息数趋势",
    "hourly_activity_distribution": "24小时消息活跃分布",
    "top_senders": "发言用户 TOP10",
    "complaint_categories": "客诉分类",
    "top_complaints": "高频问题",
    "risk_messages": "风险消息",
    "follow_up_users": "待跟进用户",
    "operation_suggestions": "AI 运营建议",
    "representative_messages": "原始消息证据",
}

SECTION_TITLES.update({
    "ai_native_summary": "AI总结",
    "ai_native_scene": "场景分析",
    "ai_native_keywords": "高频问题",
    "ai_native_sentiment": "情绪分析",
    "ai_native_risks": "风险分析",
    "ai_native_recommendations": "AI建议",
})


def export_excel(analysis_result: dict, output_path: Path | str) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(render_excel(analysis_result))
    return output


def export_pdf(analysis_result: dict, output_path: Path | str) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(render_pdf(analysis_result))
    return output


def export_markdown(analysis_result: dict, output_path: Path | str) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_markdown(analysis_result), encoding="utf-8")
    return output


def export_excel_by_chat_id(chat_id: str, output_path: Path | str, *, analysis_results_dir: Path | None = None) -> Path:
    if analysis_results_dir is not None:
        return export_excel(load_analysis_result(chat_id, output_dir=analysis_results_dir), output_path)
    return export_excel(load_analysis_result(chat_id), output_path)


def export_pdf_by_chat_id(chat_id: str, output_path: Path | str, *, analysis_results_dir: Path | None = None) -> Path:
    if analysis_results_dir is not None:
        return export_pdf(load_analysis_result(chat_id, output_dir=analysis_results_dir), output_path)
    return export_pdf(load_analysis_result(chat_id), output_path)


def export_markdown_by_chat_id(chat_id: str, output_path: Path | str, *, analysis_results_dir: Path | None = None) -> Path:
    if analysis_results_dir is not None:
        return export_markdown(load_analysis_result(chat_id, output_dir=analysis_results_dir), output_path)
    return export_markdown(load_analysis_result(chat_id), output_path)


def render_json(analysis_result: dict) -> str:
    return json.dumps(analysis_result, ensure_ascii=False, indent=2)


def render_excel(analysis_result: dict) -> bytes:
    sheets = build_excel_sheets(analysis_result)
    return _build_xlsx(sheets)


def render_markdown(analysis_result: dict) -> str:
    lines = ["# WhatsApp 聊天分析报告", ""]
    for section in report_sections:
        title = SECTION_TITLES[section]
        headers, rows = section_table(analysis_result, section)
        lines += _markdown_table(title, headers, rows)
    return "\n".join(lines).strip() + "\n"


def render_pdf(analysis_result: dict) -> bytes:
    return _build_minimal_pdf(_pdf_lines(analysis_result))


def build_excel_sheets(analysis_result: dict) -> dict[str, list[list[Any]]]:
    return {
        SECTION_TITLES[section][:31]: [section_table(analysis_result, section)[0]]
        + section_table(analysis_result, section)[1]
        for section in report_sections
    }


def section_table(analysis_result: dict, section: str) -> tuple[list[str], list[list[Any]]]:
    if section == "overview":
        return _overview_table(analysis_result)
    if section == "ai_native_summary":
        ai_native = analysis_result.get("ai_native") or {}
        summary = (ai_native.get("insights") or {}).get("summary") or {}
        return ["item", "value"], [
            ["report", ai_native.get("report_markdown") or NO_DATA],
            ["chunk_count", len(summary.get("chunks") or []) if isinstance(summary, dict) else 0],
            ["ai_created_at", ai_native.get("created_at") or NO_DATA],
        ]
    if section == "ai_native_scene":
        ai_native = analysis_result.get("ai_native") or {}
        insights = ai_native.get("insights") or {}
        summary = insights.get("summary") or {}
        return ["item", "value"], [
            ["scene", ai_native.get("scene") or NO_DATA],
            ["language_distribution", insights.get("language_distribution") or NO_DATA],
            ["summary_text", summary.get("summary_text") if isinstance(summary, dict) else NO_DATA],
        ]
    if section == "ai_native_keywords":
        keywords = (analysis_result.get("ai_native") or {}).get("keywords") or {}
        return ["type", "items"], [[key, _join_items(value)] for key, value in keywords.items()] or [["keywords", NO_DATA]]
    if section == "ai_native_sentiment":
        sentiment = (analysis_result.get("ai_native") or {}).get("sentiment") or {}
        return ["metric", "value"], [[key, _cell(value)] for key, value in sentiment.items()] or [["sentiment", NO_DATA]]
    if section == "ai_native_risks":
        insights = (analysis_result.get("ai_native") or {}).get("insights") or {}
        return ["type", "items"], [
            ["risk_messages", _join_items(insights.get("risk_messages"))],
            ["critical_events", _join_items(insights.get("critical_events"))],
        ]
    if section == "ai_native_recommendations":
        modules = ((analysis_result.get("ai_native") or {}).get("modules") or {}).get("modules") or []
        return ["module", "priority"], [[item.get("type"), item.get("priority")] for item in modules] or [[NO_DATA, ""]]
    if section == "daily_message_trend":
        return (
            ["date", "message_count", "user_count", "complaint_count", "risk_count"],
            _rows(
                analysis_result.get("daily_message_trend"),
                ["date", "message_count", "user_count", "complaint_count", "risk_count"],
            ),
        )
    if section == "hourly_activity_distribution":
        return (
            ["hour", "message_count"],
            _rows(analysis_result.get("hourly_activity_distribution"), ["hour", "message_count"]),
        )
    if section == "top_senders":
        top_senders = analysis_result.get("user_activity", {}).get("top_senders") or analysis_result.get("chart_data", {}).get("top_senders")
        return ["sender", "message_count"], _rows((top_senders or [])[:10], ["sender", "message_count"])
    if section == "complaint_categories":
        return ["category", "count", "rate"], _rows(analysis_result.get("complaint_analysis", {}).get("categories"), ["category", "count", "rate"])
    if section == "top_complaints":
        return ["category", "keyword", "count", "summary"], _rows(analysis_result.get("complaint_analysis", {}).get("top_complaints"), ["category", "keyword", "count", "summary"])
    if section == "risk_messages":
        risk_rows = []
        risk = analysis_result.get("risk_analysis", {})
        for key in ("high_risk_messages", "conflict_messages", "advertising_messages", "abusive_messages"):
            for item in risk.get(key) or []:
                row = dict(item)
                row.setdefault("category", key)
                risk_rows.append(row)
        return ["message_id", "timestamp", "sender", "text", "category"], _rows(risk_rows, ["message_id", "timestamp", "sender", "text", "category"])
    if section == "follow_up_users":
        follow_up_users = analysis_result.get("follow_up_users") or analysis_result.get("risk_analysis", {}).get("negative_sentiment_users")
        return ["sender", "reason", "issue_count"], _rows(follow_up_users, ["sender", "reason", "issue_count"])
    if section == "operation_suggestions":
        suggestions = analysis_result.get("ai_insights", {}).get("operation_suggestions") or []
        rows = [{"suggestion": item} if not isinstance(item, dict) else item for item in suggestions]
        return ["suggestion", "priority"], _rows(rows, ["suggestion", "priority"])
    if section == "representative_messages":
        return (
            ["message_id", "timestamp", "sender", "text", "category_or_reason"],
            _representative_rows(analysis_result.get("representative_messages") or []),
        )
    return ["item"], [[NO_DATA]]


def core_consistency_values(analysis_result: dict) -> dict[str, Any]:
    metadata = analysis_result.get("metadata", {})
    basic = analysis_result.get("basic_stats", {})
    return {
        "total_messages": basic.get("total_messages", metadata.get("message_count", 0)),
        "total_users": basic.get("total_users", metadata.get("participant_count", 0)),
        "date_range": metadata.get("date_range", {}),
        "top_senders": analysis_result.get("user_activity", {}).get("top_senders", []),
        "complaint_total": analysis_result.get("complaint_analysis", {}).get("total_complaints", 0),
        "risk_total": _risk_total(analysis_result),
    }


def _consistency_stamp(analysis_result: dict) -> str:
    values = core_consistency_values(analysis_result)
    date_range = values["date_range"] or {}
    return (
        f"analysis_result_consistency total_messages={values['total_messages']} "
        f"total_users={values['total_users']} "
        f"date_range.start={date_range.get('start')} "
        f"date_range.end={date_range.get('end')}"
    )


def _overview_table(analysis_result: dict) -> tuple[list[str], list[list[Any]]]:
    metadata = analysis_result.get("metadata", {})
    basic = analysis_result.get("basic_stats", {})
    date_range = metadata.get("date_range") or {}
    rows = [
        ["chat_id", metadata.get("chat_id")],
        ["chat_name", metadata.get("chat_name")],
        ["source_file", metadata.get("source_file")],
        ["generated_at", metadata.get("generated_at")],
        ["total_messages", basic.get("total_messages", metadata.get("message_count"))],
        ["total_users", basic.get("total_users", metadata.get("participant_count"))],
        ["date_range.start", date_range.get("start")],
        ["date_range.end", date_range.get("end")],
        ["media_messages", basic.get("media_messages")],
        ["deleted_messages", basic.get("deleted_messages")],
        ["system_messages", basic.get("system_messages")],
        ["text_messages", basic.get("text_messages")],
        ["average_messages_per_day", basic.get("average_messages_per_day")],
        ["total_complaints", analysis_result.get("complaint_analysis", {}).get("total_complaints", 0)],
        ["risk_total", _risk_total(analysis_result)],
        ["executive_summary", analysis_result.get("ai_insights", {}).get("executive_summary") or NO_DATA],
        ["核心结论", _join_items(analysis_result.get("ai_insights", {}).get("key_findings"))],
        ["key_findings", _join_items(analysis_result.get("ai_insights", {}).get("key_findings"))],
    ]
    return ["metric", "value"], rows


def _rows(items: Any, fields: list[str]) -> list[list[Any]]:
    if not items:
        return [[NO_DATA] + [""] * (len(fields) - 1)]
    rows = []
    for item in items:
        if isinstance(item, dict):
            rows.append([_cell(item.get(field)) for field in fields])
        else:
            rows.append([_cell(item)] + [""] * (len(fields) - 1))
    return rows or [[NO_DATA] + [""] * (len(fields) - 1)]


def _representative_rows(items: list[dict]) -> list[list[Any]]:
    if not items:
        return [[NO_DATA, "", "", "", ""]]
    return [
        [
            _cell(item.get("message_id")),
            _cell(item.get("timestamp")),
            _cell(item.get("sender")),
            _cell(item.get("text")),
            _cell(item.get("category") or item.get("reason")),
        ]
        for item in items
    ]


def _risk_total(analysis_result: dict) -> int:
    risk = analysis_result.get("risk_analysis", {})
    return sum(len(risk.get(key) or []) for key in ("high_risk_messages", "conflict_messages", "advertising_messages", "abusive_messages"))


def _join_items(items: Any) -> str:
    if not items:
        return NO_DATA
    if isinstance(items, list):
        return "; ".join(str(item) for item in items) or NO_DATA
    return str(items)


def _cell(value: Any) -> Any:
    if value is None or value == "":
        return NO_DATA
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _markdown_table(title: str, headers: list[str], rows: list[list[Any]]) -> list[str]:
    safe_rows = rows or [[NO_DATA] + [""] * (len(headers) - 1)]
    lines = ["", f"## {title}", "", "| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    lines.extend("| " + " | ".join(_md_cell(cell) for cell in row) + " |" for row in safe_rows)
    return lines


def _md_cell(value: Any) -> str:
    return str(_cell(value)).replace("|", "\\|").replace("\n", " ")


def _pdf_escape(value: str) -> str:
    return escape(value).replace("\n", "<br/>")


def _pdf_lines(analysis_result: dict) -> list[str]:
    values = core_consistency_values(analysis_result)
    metadata = analysis_result.get("metadata", {})
    date_range = values.get("date_range") or {}
    lines = [
        "WhatsApp Insight Report",
        f"import/chat: {metadata.get('chat_id', NO_DATA)}",
        f"chat_name: {metadata.get('chat_name', NO_DATA)}",
        f"generated_at: {metadata.get('generated_at', NO_DATA)}",
        f"total_messages: {values['total_messages']}",
        f"total_users: {values['total_users']}",
        f"date_range.start: {date_range.get('start')}",
        f"date_range.end: {date_range.get('end')}",
        f"complaint_total: {values['complaint_total']}",
        f"risk_total: {values['risk_total']}",
        _consistency_stamp(analysis_result),
        "",
    ]
    for section in report_sections:
        title = SECTION_TITLES[section]
        headers, rows = section_table(analysis_result, section)
        lines.append(title)
        lines.append(" | ".join(headers))
        for row in rows[:12]:
            lines.append(" | ".join(str(_cell(cell)) for cell in row))
        lines.append("")
    return lines


def _build_minimal_pdf(lines: list[str]) -> bytes:
    content_lines = ["BT", "/F1 10 Tf", "50 790 Td", "14 TL"]
    for line in lines[:110]:
        content_lines.append(f"({_pdf_literal(line)}) Tj")
        content_lines.append("T*")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)


def _pdf_literal(value: Any) -> str:
    text = str(value if value is not None else "")
    text = text.encode("latin-1", errors="replace").decode("latin-1")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")[:220]


def _build_xlsx(sheets: dict[str, list[list[Any]]]) -> bytes:
    with io.BytesIO() as buffer:
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", _xlsx_content_types(len(sheets)))
            archive.writestr(
                "_rels/.rels",
                '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            )
            archive.writestr("xl/_rels/workbook.xml.rels", _xlsx_workbook_rels(len(sheets)))
            archive.writestr("xl/workbook.xml", _xlsx_workbook(list(sheets.keys())))
            archive.writestr(
                "xl/styles.xml",
                '<?xml version="1.0" encoding="UTF-8"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="1"><fill><patternFill patternType="none"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="1"><xf/></cellXfs></styleSheet>',
            )
            for index, rows in enumerate(sheets.values(), start=1):
                archive.writestr(f"xl/worksheets/sheet{index}.xml", _xlsx_sheet(rows))
        return buffer.getvalue()


def _xlsx_content_types(sheet_count: int) -> str:
    sheets = "".join(
        f'<Override PartName="/xl/worksheets/sheet{index}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for index in range(1, sheet_count + 1)
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>{sheets}</Types>'


def _xlsx_workbook_rels(sheet_count: int) -> str:
    rels = "".join(
        f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{index}.xml"/>'
        for index in range(1, sheet_count + 1)
    )
    rels += f'<Relationship Id="rId{sheet_count + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    return f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>'


def _xlsx_workbook(sheet_names: list[str]) -> str:
    sheets = "".join(
        f'<sheet name="{escape(name[:31])}" sheetId="{index}" r:id="rId{index}"/>'
        for index, name in enumerate(sheet_names, start=1)
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>{sheets}</sheets></workbook>'


def _xlsx_sheet(rows: list[list[Any]]) -> str:
    row_xml = []
    for row_index, row in enumerate(rows, start=1):
        cells = []
        for col_index, value in enumerate(row, start=1):
            ref = f"{_excel_col(col_index)}{row_index}"
            text_value = escape(str(_cell(value)))
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text_value}</t></is></c>')
        row_xml.append(f'<row r="{row_index}">{"".join(cells)}</row>')
    return f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(row_xml)}</sheetData></worksheet>'


def _excel_col(index: int) -> str:
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters
