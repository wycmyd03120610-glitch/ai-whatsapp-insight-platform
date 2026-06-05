import { Image, Laugh, MessageSquareText, UsersRound } from "lucide-react";
import type { Overview } from "../types";

export function OverviewCards({ overview, loading }: { overview: Overview | null; loading: boolean }) {
  const cards = [
    {
      label: "总消息数",
      value: overview?.total_messages ?? 0,
      helper: "当前范围内的有效聊天消息",
      icon: MessageSquareText,
    },
    {
      label: "参与人数",
      value: overview?.participant_count ?? 0,
      helper: "识别到的发送者数量",
      icon: UsersRound,
    },
    {
      label: "Emoji 数量",
      value: overview?.emoji_count ?? 0,
      helper: "情绪表达和互动热度参考",
      icon: Laugh,
    },
    {
      label: "媒体消息",
      value: overview?.media_message_count ?? 0,
      helper: "图片、视频、语音等媒体记录",
      icon: Image,
    },
  ];
  return (
    <section className="overview-grid" aria-busy={loading}>
      {cards.map(({ label, value, helper, icon: Icon }) => (
        <article className="metric panel" key={label}>
          <div className="metric-icon"><Icon size={20} /></div>
          <span>{label}</span>
          <strong>{value.toLocaleString()}</strong>
          <p>{helper}</p>
        </article>
      ))}
    </section>
  );
}
