import { memo, useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Overview } from "../types";

export const ChartsPanel = memo(function ChartsPanel({ overview }: { overview: Overview | null }) {
  const dailyTrend = useMemo(() => overview?.daily_trend ?? [], [overview?.daily_trend]);
  const hourlyActivity = useMemo(() => overview?.hourly_activity ?? [], [overview?.hourly_activity]);
  const hourlyUsers = useMemo(() => overview?.hourly_active_users ?? [], [overview?.hourly_active_users]);

  return (
    <section className="charts-grid">
      <article className="panel chart-panel">
        <h3>每日消息数 <span>按日期统计群内消息数量</span></h3>
        <ResponsiveContainer width="100%" height={240}>
          <LineChart data={dailyTrend}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" minTickGap={24} />
            <YAxis allowDecimals={false} />
            <Tooltip formatter={(value) => [`${value} 条消息`, "统计口径：当天群内消息数量"]} />
            <Line type="linear" dataKey="count" stroke="#2563eb" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
        <p className="chart-insight">{dailyInsight(dailyTrend)}</p>
      </article>
      <article className="panel chart-panel">
        <h3>每小时消息数 <span>统计一天中各小时产生的消息数量</span></h3>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={hourlyActivity}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="hour" />
            <YAxis allowDecimals={false} />
            <Tooltip formatter={(value) => [`${value} 条消息`, "统计口径：该小时产生的消息数量"]} labelFormatter={(hour) => `${hour}:00`} />
            <Bar dataKey="count" fill="#0f766e" />
          </BarChart>
        </ResponsiveContainer>
        <p className="chart-insight">{hourInsight(hourlyActivity, "消息高峰，适合安排管理员巡查或发布群公告。")}</p>
      </article>
      <article className="panel chart-panel">
        <h3>每小时发言人数 <span>统计各小时内不同发送者数量</span></h3>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={hourlyUsers}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="hour" />
            <YAxis allowDecimals={false} />
            <Tooltip formatter={(value) => [`${value} 人`, "统计口径：该小时去重后的发送者数量"]} labelFormatter={(hour) => `${hour}:00`} />
            <Bar dataKey="count" fill="#7c3aed" />
          </BarChart>
        </ResponsiveContainer>
        <p className="chart-insight">{hourInsight(hourlyUsers, "发言人数最多，适合观察真实参与热度。")}</p>
      </article>
    </section>
  );
});

function dailyInsight(items: Array<{ date: string; count: number }>) {
  const peak = items.reduce((best, item) => (item.count > (best?.count ?? -1) ? item : best), null as { date: string; count: number } | null);
  return peak ? `${peak.date} 消息最多，可结合运营动作复盘群内讨论变化。` : "暂无足够数据生成自动解读。";
}

function hourInsight(items: Array<{ hour: number; count: number }>, suffix: string) {
  const peak = items.reduce((best, item) => (item.count > (best?.count ?? -1) ? item : best), null as { hour: number; count: number } | null);
  return peak ? `${String(peak.hour).padStart(2, "0")}:00 是${suffix}` : "暂无足够数据生成自动解读。";
}
