import { ChevronDown, ChevronUp, List as ListIcon, MessageCircle, Search, Table2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { VariableSizeList as VirtualList, type ListChildComponentProps } from "react-window";
import type { Message, MessageFilters } from "../types";

const VIEWPORT_HEIGHT = 560;
const EXPANDED_MAX_HEIGHT = 720;
const COMPACT_TABLE_ROW_HEIGHT = 38;
const STANDARD_TABLE_ROW_HEIGHT = 52;
const COMPACT_LIST_ROW_HEIGHT = 34;
const STANDARD_LIST_ROW_HEIGHT = 46;
const EXPANDED_ROW_HEIGHT = 132;
const LONG_MESSAGE_LENGTH = 96;

interface Props {
  messages: Message[];
  total: number;
  page: number;
  pageSize: number;
  loading: boolean;
  senders: string[];
  filters: MessageFilters;
  highlightedMessageId: number | null;
  jumpLoading: boolean;
  jumpNotice: { type: "error" | "filter"; text: string; messageId?: number } | null;
  onFiltersChange: (filters: MessageFilters) => void;
  onPageChange: (page: number) => void;
  onLoadMore: () => void;
  onClearFiltersAndJump: (messageId: number) => void;
}

export function MessageTable({
  messages,
  total,
  page,
  pageSize,
  loading,
  senders,
  filters,
  highlightedMessageId,
  jumpLoading,
  jumpNotice,
  onFiltersChange,
  onPageChange,
  onLoadMore,
  onClearFiltersAndJump,
}: Props) {
  const [expanded, setExpanded] = useState(false);
  const [density, setDensity] = useState<"compact" | "standard">("compact");
  const [viewMode, setViewMode] = useState<"table" | "list" | "chat">("list");
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());
  const listRef = useRef<VirtualList>(null);
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const hasMore = page < totalPages;
  const showTypeColumn = messages.some((message) => message.message_type !== "text") || filters.message_type !== "all";

  useEffect(() => {
    listRef.current?.resetAfterIndex(0);
  }, [density, expandedIds, messages, showTypeColumn]);

  useEffect(() => {
    if (!highlightedMessageId) return;
    const targetIndex = messages.findIndex((message) => message.id === highlightedMessageId);
    if (targetIndex >= 0) {
      listRef.current?.scrollToItem(targetIndex, "center");
      document.getElementById(`message-${highlightedMessageId}`)?.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }, [highlightedMessageId, messages]);

  const visibleHeight = Math.min(
    messages.reduce((sum, message) => sum + rowHeight(message, expandedIds, expanded, density, viewMode), 0),
    expanded ? EXPANDED_MAX_HEIGHT : VIEWPORT_HEIGHT,
  );

  const itemData = useMemo(
    () => ({
      messages,
      density,
      viewMode,
      showTypeColumn,
      highlightedMessageId,
      expandAll: expanded,
      expandedIds,
      onToggleMessage: (id: number) => {
        setExpandedIds((current) => {
          const next = new Set(current);
          if (next.has(id)) next.delete(id);
          else next.add(id);
          return next;
        });
      },
    }),
    [density, expanded, expandedIds, highlightedMessageId, messages, showTypeColumn, viewMode],
  );

  return (
    <section className={`panel table-panel density-${density}`} id="message-table">
      <div className="message-toolbar-title">
        <h2>消息明细</h2>
        <span>{total.toLocaleString()} 条结果 · 已加载 {messages.length.toLocaleString()} 条</span>
      </div>
      <div className="message-toolbar">
        <label className="search-field">
          <Search size={16} />
          <input value={filters.keyword} onChange={(event) => onFiltersChange({ ...filters, keyword: event.target.value })} placeholder="搜索消息或发送者" />
        </label>
        <select value={filters.sender} onChange={(event) => onFiltersChange({ ...filters, sender: event.target.value })}>
          <option value="all">全部发送者</option>
          {senders.map((sender) => <option value={sender} key={sender}>{sender}</option>)}
        </select>
        <select value={filters.message_type} onChange={(event) => onFiltersChange({ ...filters, message_type: event.target.value as MessageFilters["message_type"] })}>
          <option value="all">全部类型</option>
          <option value="text">文本</option>
          <option value="media">媒体</option>
          <option value="system">系统</option>
        </select>
        <div className="view-toggle" aria-label="视图">
          <span>视图</span>
          <button className={viewMode === "table" ? "active" : ""} onClick={() => setViewMode("table")} title="表格视图">
            <Table2 size={15} /> 表格
          </button>
          <button className={viewMode === "list" ? "active" : ""} onClick={() => setViewMode("list")} title="列表视图">
            <ListIcon size={15} /> 列表
          </button>
          <button className={viewMode === "chat" ? "active" : ""} onClick={() => setViewMode("chat")} title="聊天视图">
            <MessageCircle size={15} /> 聊天
          </button>
        </div>
        <div className="density-toggle" aria-label="显示密度">
          <span>密度</span>
          <button className={density === "compact" ? "active" : ""} onClick={() => setDensity("compact")}>紧凑</button>
          <button className={density === "standard" ? "active" : ""} onClick={() => setDensity("standard")}>标准</button>
        </div>
        <button className="subprimary-button compact-action" onClick={() => setExpanded((value) => !value)}>
          {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          {expanded ? "收起全部" : "展开全部"}
        </button>
      </div>
      {jumpLoading && <div className="jump-status">正在定位消息，最多等待 5 秒...</div>}
      {jumpNotice && (
        <div className={`jump-status ${jumpNotice.type}`}>
          <span>{jumpNotice.text}</span>
          {jumpNotice.type === "filter" && jumpNotice.messageId ? (
            <button onClick={() => onClearFiltersAndJump(jumpNotice.messageId!)}>清空筛选并跳转</button>
          ) : null}
        </div>
      )}
      {viewMode === "chat" ? (
        <div className="chat-view" style={{ maxHeight: expanded ? EXPANDED_MAX_HEIGHT : VIEWPORT_HEIGHT }}>
          {messages.map((message) => {
            const isExpanded = expandedIds.has(message.id) || (expanded && isLongMessage(message));
            return (
              <button
                id={`message-${message.id}`}
                key={message.id}
                className={`chat-message ${highlightedMessageId === message.id ? "highlighted" : ""}`}
                onClick={() => toggleExpanded(setExpandedIds, message.id)}
              >
                <span className="chat-message-meta">
                  <span title={message.sender ?? "系统"}>{truncateSender(message.sender)}</span>
                  <span title={formatFullTime(message.timestamp)}>{formatShortTime(message.timestamp)}</span>
                </span>
                <span className={`chat-message-content ${isExpanded ? "expanded" : ""}`}>{message.content || message.raw_line}</span>
              </button>
            );
          })}
        </div>
      ) : (
        <div className="table-scroll">
          {viewMode === "table" && (
            <div className={`message-grid-header ${showTypeColumn ? "" : "without-type"}`}>
              <span>时间</span>
              <span>发送者</span>
              {showTypeColumn && <span>类型</span>}
              <span>内容</span>
            </div>
          )}
          <div className={`virtual-table ${expanded ? "expanded" : ""}`}>
            {messages.length ? (
              <VirtualList
                ref={listRef}
                height={Math.max(120, visibleHeight)}
                itemCount={messages.length}
                itemData={itemData}
                itemSize={(index) => rowHeight(messages[index], expandedIds, expanded, density, viewMode)}
                width="100%"
              >
                {viewMode === "table" ? MessageRow : ListRow}
              </VirtualList>
            ) : (
              <p className="muted table-empty">暂无匹配消息</p>
            )}
          </div>
        </div>
      )}
      <div className="pagination-bar">
        <button disabled={page <= 1 || loading} onClick={() => onPageChange(Math.max(1, page - 1))}>上一页</button>
        <span>第 {page} / {totalPages} 页</span>
        <button disabled={page >= totalPages || loading} onClick={() => onPageChange(Math.min(totalPages, page + 1))}>下一页</button>
        <button disabled={!hasMore || loading} onClick={onLoadMore}>{loading ? "加载中..." : "加载更多"}</button>
      </div>
    </section>
  );
}

function MessageRow({
  index,
  style,
  data,
}: ListChildComponentProps<{
  messages: Message[];
  density: "compact" | "standard";
  viewMode: "table" | "list" | "chat";
  showTypeColumn: boolean;
  highlightedMessageId: number | null;
  expandAll: boolean;
  expandedIds: Set<number>;
  onToggleMessage: (id: number) => void;
}>) {
  const message = data.messages[index];
  const isExpanded = data.expandedIds.has(message.id) || (data.expandAll && isLongMessage(message));
  return (
    <button
      style={style}
      className={`message-grid-row ${data.showTypeColumn ? "" : "without-type"} ${data.highlightedMessageId === message.id ? "highlighted" : ""}`}
      id={`message-${message.id}`}
      onClick={() => data.onToggleMessage(message.id)}
    >
      <span title={formatFullTime(message.timestamp)}>{formatShortTime(message.timestamp)}</span>
      <span title={message.sender ?? "系统"}>{truncateSender(message.sender)}</span>
      {data.showTypeColumn && <span>{typeLabel(message.message_type)}</span>}
      <span className={`message-content ${isExpanded ? "expanded" : ""}`}>{message.content || message.raw_line}</span>
    </button>
  );
}

function ListRow({
  index,
  style,
  data,
}: ListChildComponentProps<{
  messages: Message[];
  density: "compact" | "standard";
  viewMode: "table" | "list" | "chat";
  showTypeColumn: boolean;
  highlightedMessageId: number | null;
  expandAll: boolean;
  expandedIds: Set<number>;
  onToggleMessage: (id: number) => void;
}>) {
  const message = data.messages[index];
  const isExpanded = data.expandedIds.has(message.id) || (data.expandAll && isLongMessage(message));
  return (
    <button
      style={style}
      className={`message-list-row ${data.highlightedMessageId === message.id ? "highlighted" : ""}`}
      id={`message-${message.id}`}
      onClick={() => data.onToggleMessage(message.id)}
    >
      <span title={formatFullTime(message.timestamp)}>{formatShortTime(message.timestamp)}</span>
      <span title={message.sender ?? "系统"}>{truncateSender(message.sender)}</span>
      <span className={`message-content ${isExpanded ? "expanded" : ""}`}>{message.content || message.raw_line}</span>
    </button>
  );
}

function toggleExpanded(setExpandedIds: Dispatch<SetStateAction<Set<number>>>, id: number) {
  setExpandedIds((current) => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  });
}

function typeLabel(type: Message["message_type"]) {
  if (type === "deleted") return "Deleted";
  if (type === "unknown") return "Unknown";
  if (type === "media") return "媒体";
  if (type === "system") return "系统";
  return "文本";
}

function rowHeight(message: Message, expandedIds: Set<number>, expandAll: boolean, density: "compact" | "standard", viewMode: "table" | "list" | "chat") {
  if ((expandedIds.has(message.id) || expandAll) && isLongMessage(message)) return EXPANDED_ROW_HEIGHT;
  if (viewMode === "list") return density === "compact" ? COMPACT_LIST_ROW_HEIGHT : STANDARD_LIST_ROW_HEIGHT;
  return density === "compact" ? COMPACT_TABLE_ROW_HEIGHT : STANDARD_TABLE_ROW_HEIGHT;
}

function isLongMessage(message: Message) {
  const content = message.content || message.raw_line || "";
  return content.length > LONG_MESSAGE_LENGTH || content.includes("\n");
}

function formatShortTime(timestamp: string) {
  const date = new Date(timestamp);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hour = String(date.getHours()).padStart(2, "0");
  const minute = String(date.getMinutes()).padStart(2, "0");
  return `${month}/${day} ${hour}:${minute}`;
}

function formatFullTime(timestamp: string) {
  return new Date(timestamp).toLocaleString();
}

function truncateSender(sender: string | null) {
  if (!sender) return "系统";
  if (sender.length <= 16) return sender;
  return `${sender.slice(0, 7)}...${sender.slice(-5)}`;
}
