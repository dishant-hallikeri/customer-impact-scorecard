import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload) return null;
  return (
    <div style={{
      background: "#1c1917",
      borderRadius: 8,
      padding: "10px 14px",
      color: "#fff",
      fontSize: 11,
      boxShadow: "0 4px 16px rgba(0,0,0,0.25)",
      border: "1px solid #292524",
    }}>
      <div style={{ fontWeight: 700, marginBottom: 6, color: "#fed7aa" }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: p.color, display: "inline-block" }} />
          <span style={{ color: "#d6d3d1" }}>{p.name}:</span>
          <span style={{ fontWeight: 700, marginLeft: "auto" }}>{p.value}%</span>
        </div>
      ))}
    </div>
  );
};

export default function AdherenceChart({ data }) {
  if (!data || data.length === 0) return <p className="no-data">No data available</p>;

  const byDate = {};
  data.forEach((row) => {
    if (!byDate[row.date]) {
      byDate[row.date] = { date: row.date, on_time: 0, delayed: 0, before_time: 0, gps_missing: 0, count: 0 };
    }
    byDate[row.date].on_time += row.on_time_perc || 0;
    byDate[row.date].delayed += row.delayed_perc || 0;
    byDate[row.date].before_time += row.before_time_perc || 0;
    byDate[row.date].gps_missing += row.gps_missing_perc || 0;
    byDate[row.date].count += 1;
  });

  const chartData = Object.values(byDate)
    .map((d) => ({
      date: d.date,
      "On Time %": Math.round((d.on_time / d.count) * 100),
      "Delayed %": Math.round((d.delayed / d.count) * 100),
      "Before Time %": Math.round((d.before_time / d.count) * 100),
      "GPS Missing %": Math.round((d.gps_missing / d.count) * 100),
    }))
    .sort((a, b) => a.date.localeCompare(b.date));

  return (
    <div className="chart-container">
      <h3>Schedule Adherence Trend</h3>
      <ResponsiveContainer width="100%" height={260}>
        <AreaChart data={chartData} stackOffset="expand" margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
          <defs>
            <linearGradient id="gradOnTime" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#22c55e" stopOpacity={0.8} />
              <stop offset="100%" stopColor="#22c55e" stopOpacity={0.2} />
            </linearGradient>
            <linearGradient id="gradDelayed" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#ef4444" stopOpacity={0.8} />
              <stop offset="100%" stopColor="#ef4444" stopOpacity={0.2} />
            </linearGradient>
            <linearGradient id="gradBefore" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f97316" stopOpacity={0.8} />
              <stop offset="100%" stopColor="#f97316" stopOpacity={0.2} />
            </linearGradient>
            <linearGradient id="gradGPS" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#a8a29e" stopOpacity={0.8} />
              <stop offset="100%" stopColor="#a8a29e" stopOpacity={0.2} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" vertical={false} />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 10, fill: "#78716c", fontWeight: 600 }}
            axisLine={{ stroke: "#d6d3d1" }}
            tickLine={false}
          />
          <YAxis
            tickFormatter={(v) => `${Math.round(v * 100)}%`}
            tick={{ fontSize: 10, fill: "#78716c", fontWeight: 600 }}
            axisLine={false}
            tickLine={false}
            width={40}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ stroke: "#f97316", strokeWidth: 1, strokeDasharray: "4 4" }} />
          <Legend
            iconType="circle"
            iconSize={8}
            wrapperStyle={{ fontSize: 10, fontWeight: 600, paddingTop: 4 }}
          />
          <Area type="monotone" dataKey="On Time %" stackId="1" stroke="#22c55e" strokeWidth={2} fill="url(#gradOnTime)" />
          <Area type="monotone" dataKey="Delayed %" stackId="1" stroke="#ef4444" strokeWidth={2} fill="url(#gradDelayed)" />
          <Area type="monotone" dataKey="Before Time %" stackId="1" stroke="#f97316" strokeWidth={2} fill="url(#gradBefore)" />
          <Area type="monotone" dataKey="GPS Missing %" stackId="1" stroke="#a8a29e" strokeWidth={2} fill="url(#gradGPS)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
