import { BarChart3, Download, MoreVertical, Pencil, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";
import type { ChatType, ImportRecord } from "../types";

interface Props {
  imports: ImportRecord[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  onRename: (record: ImportRecord) => void;
  onDelete: (record: ImportRecord) => void;
  onChatTypeChange: (record: ImportRecord, chatType: ChatType) => void;
  onExportJson: (record: ImportRecord) => void;
  onExportCsv: (record: ImportRecord) => void;
  onExportExcel: (record: ImportRecord) => void;
  onExportPdf: (record: ImportRecord) => void;
  onExportMarkdown: (record: ImportRecord) => void;
  onRegenerate: (record: ImportRecord) => void;
}

export function ImportList({
  imports,
  selectedId,
  onSelect,
  onRename,
  onDelete,
  onChatTypeChange,
  onExportJson,
  onExportCsv,
  onExportExcel,
  onExportPdf,
  onExportMarkdown,
  onRegenerate,
}: Props) {
  const [openMenuId, setOpenMenuId] = useState<number | null>(null);

  function runAction(record: ImportRecord, action: () => void) {
    action();
    setOpenMenuId(null);
  }

  function cycleChatType(record: ImportRecord) {
    const nextType: Record<ChatType, ChatType> = {
      group: "direct",
      direct: "unknown",
      unknown: "group",
    };
    onChatTypeChange(record, nextType[record.chat_type]);
  }

  return (
    <aside className="sidebar panel">
      <div className="sidebar-heading">
        <h2>导入记录</h2>
        <span>{imports.length} 个会话</span>
      </div>
      <div className="import-list">
        {imports.map((item) => (
          <article key={item.id} className={`import-item ${item.id === selectedId ? "active" : ""}`}>
            <button className="import-open" onClick={() => onSelect(item.id)}>
              <span className="import-card-topline">
                <span className={`status-pill ${item.status}`}>{statusLabel(item.status)}</span>
                <span className={`chat-type-pill ${item.chat_type}`}>{chatTypeLabel(item.chat_type)}</span>
              </span>
              <strong className="import-filename" title={item.original_filename}>
                {item.original_filename}
              </strong>
              <span className="import-meta">{item.message_count.toLocaleString()} 消息 · {item.participant_count.toLocaleString()} 参与人</span>
              <span className="import-time">{new Date(item.created_at).toLocaleString()}</span>
            </button>
            <button
              className="icon-button menu-trigger"
              aria-label="更多操作"
              onClick={() => setOpenMenuId(openMenuId === item.id ? null : item.id)}
            >
              <MoreVertical size={18} />
            </button>
            {openMenuId === item.id && (
              <div className="record-menu">
                <button onClick={() => runAction(item, () => onSelect(item.id))}>
                  <BarChart3 size={16} />
                  查看分析
                </button>
                <button onClick={() => runAction(item, () => cycleChatType(item))}>
                  <RefreshCw size={16} />
                  切换群聊/1V1
                </button>
                <button onClick={() => runAction(item, () => onRename(item))}>
                  <Pencil size={16} />
                  重命名
                </button>
                <button onClick={() => runAction(item, () => onDelete(item))}>
                  <Trash2 size={16} />
                  删除记录
                </button>
                <div className="menu-label">导出报告</div>
                <div className="menu-help">推荐格式</div>
                <button onClick={() => runAction(item, () => onExportExcel(item))}>
                  <Download size={16} />
                  Excel 报表：信息最完整，适合查看和筛选
                </button>
                <button onClick={() => runAction(item, () => onExportPdf(item))}>
                  <Download size={16} />
                  PDF 报告：适合发送和汇报
                </button>
                <button onClick={() => runAction(item, () => onExportMarkdown(item))}>
                  <Download size={16} />
                  Markdown 报告：适合复制、编辑和二次整理
                </button>
                <div className="menu-help">高级格式</div>
                <button onClick={() => runAction(item, () => onExportCsv(item))}>
                  <Download size={16} />
                  CSV 明细：适合数据分析
                </button>
                <button onClick={() => runAction(item, () => onExportJson(item))}>
                  <Download size={16} />
                  JSON 原始数据：适合开发调试
                </button>
                <button onClick={() => runAction(item, () => onRegenerate(item))}>
                  <RefreshCw size={16} />
                  重新生成 AI 报告
                </button>
              </div>
            )}
          </article>
        ))}
        {!imports.length && <p className="muted">还没有导入记录，请先上传聊天文件。</p>}
      </div>
    </aside>
  );
}

function statusLabel(status: ImportRecord["status"]) {
  if (status === "success") return "已解析";
  if (status === "failed") return "解析失败";
  return "解析中";
}

function chatTypeLabel(chatType: ChatType) {
  if (chatType === "group") return "群聊";
  if (chatType === "direct") return "1V1";
  return "未知";
}
