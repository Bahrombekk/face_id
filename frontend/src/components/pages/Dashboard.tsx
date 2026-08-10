import { useEffect, useState } from 'react'
import {
  Users, ShieldCheck, Activity, TrendingUp,
  Clock, CheckCircle2, XCircle, UserCheck, Zap, AlertTriangle,
} from 'lucide-react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, BarChart, Bar, Cell } from 'recharts'
import axios from 'axios'

const authHeaders = () => ({} as Record<string, string>)

const RESULT_COLORS: Record<string, string> = {
  found: 'badge-green', enrolled: 'badge-indigo', updated: 'badge-indigo',
  match: 'badge-green', not_found: 'badge-red', no_match: 'badge-red',
  no_face: 'badge-yellow', spoof: 'badge-red', error: 'badge-red',
}
const ACTION_LABELS: Record<string, string> = {
  identify: 'Aniqlash', enroll: 'Saqlash', verify: 'Tekshirish',
  compare: 'Jonli 1:1', liveness_verify: 'Liveness',
}

function fmt(n: number) {
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M'
  if (n >= 1000) return (n / 1000).toFixed(1) + 'K'
  return n.toString()
}
function fmtTime(iso: string) {
  return new Date(iso).toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' })
}
function pct(a: number, b: number) {
  if (!b) return '—'
  return ((a / b) * 100).toFixed(1) + '%'
}

export default function Dashboard() {
  const [stats, setStats] = useState<any>(null)
  const [recentLogs, setRecentLogs] = useState<any[]>([])
  const [empTotal, setEmpTotal] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)

  const hasAuth = !!localStorage.getItem('role')
  const displayName = 'NDT'

  useEffect(() => {
    if (!hasAuth) { setLoading(false); return }
    const h = authHeaders()
    Promise.all([
      axios.get('/api/logs/stats', { params: { days: 14 }, headers: h, withCredentials: true }).catch(() => null),
      axios.get('/api/logs', { params: { limit: 10 }, headers: h, withCredentials: true }).catch(() => null),
      axios.get('/api/employees', { params: { limit: 1 }, withCredentials: true }).catch(() => null),
    ]).then(([s, l, e]) => {
      if (s) setStats(s.data)
      if (l) setRecentLogs(l.data.items ?? [])
      if (e) setEmpTotal(e.data.all_total ?? e.data.total ?? null)
    }).finally(() => setLoading(false))
  }, [])

  // Correct field names from API
  const total         = stats?.totals?.all ?? 0
  const identifyCount = stats?.by_action?.identify?.total ?? 0
  const verifyCount   = stats?.by_action?.verify?.total ?? 0
  const enrollCount   = stats?.by_action?.enroll?.total ?? 0
  const foundCount    = stats?.by_action?.identify?.found ?? 0
  const matchCount    = stats?.by_action?.verify?.match ?? 0
  const errorCount    = (stats?.totals?.errors ?? 0) + (stats?.totals?.no_face ?? 0)
  const spoofCount    = stats?.totals?.spoof ?? 0
  const avgLatency    = stats?.performance?.avg_latency_ms ? Math.round(stats.performance.avg_latency_ms) : 0
  const successRate   = stats?.totals?.success_rate ?? 0

  const chartData = (stats?.daily ?? []).map((d: any) => ({ ...d, day: d.day?.slice(5) }))

  const actionData = [
    { name: 'Aniqlash', count: identifyCount, fill: '#6366f1' },
    { name: 'Saqlash',  count: enrollCount,   fill: '#22c55e' },
    { name: 'Tekshirish', count: verifyCount, fill: '#f59e0b' },
  ].filter(d => d.count > 0)

  if (!hasAuth) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          <p className="text-muted text-sm mt-1">Tizim holati va statistika</p>
        </div>
        <div className="card py-16 text-center">
          <Activity className="w-12 h-12 text-muted/30 mx-auto mb-4" />
          <p className="text-white font-medium">Tizimga kiring</p>
          <p className="text-muted text-sm mt-1">Dashboard ko'rish uchun login qiling</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Dashboard</h1>
          <p className="text-muted text-sm mt-1">{displayName} — oxirgi 14 kun statistikasi</p>
        </div>
        <div className="flex items-center gap-2">
          {spoofCount > 0 && (
            <div className="flex items-center gap-2 px-3 py-1.5 bg-danger/10 border border-danger/20 rounded-xl">
              <AlertTriangle className="w-3.5 h-3.5 text-danger" />
              <span className="text-xs text-danger font-medium">{spoofCount} soxta yuz</span>
            </div>
          )}
          <div className="flex items-center gap-2 px-3 py-1.5 bg-success/10 border border-success/20 rounded-xl">
            <span className="w-2 h-2 bg-success rounded-full animate-pulse" />
            <span className="text-xs text-success font-medium">Tizim ishlayapti</span>
          </div>
        </div>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: "Jami so'rovlar",
            value: loading ? '—' : fmt(total),
            sub: `${successRate.toFixed(1)}% muvaffaqiyat`,
            icon: Activity,
            color: 'text-accent',
            bg: 'bg-accent/10',
            trend: total > 0 ? <TrendingUp className="w-3.5 h-3.5 text-success" /> : null,
          },
          {
            label: 'Aniqlash',
            value: loading ? '—' : fmt(identifyCount),
            sub: `${pct(foundCount, identifyCount)} topildi`,
            icon: UserCheck,
            color: 'text-indigo-400',
            bg: 'bg-indigo-500/10',
          },
          {
            label: 'Tekshirish',
            value: loading ? '—' : fmt(verifyCount),
            sub: `${pct(matchCount, verifyCount)} mos`,
            icon: ShieldCheck,
            color: 'text-purple-400',
            bg: 'bg-purple-500/10',
          },
          {
            label: 'Hodimlar',
            value: loading ? '—' : (empTotal !== null ? fmt(empTotal) : '—'),
            sub: "ro'yxatda",
            icon: Users,
            color: 'text-emerald-400',
            bg: 'bg-emerald-500/10',
          },
        ].map(s => (
          <div key={s.label} className="card-sm hover:border-surface-4 transition-colors">
            <div className="flex items-start justify-between mb-3">
              <div className={`w-9 h-9 rounded-xl ${s.bg} flex items-center justify-center ${s.color}`}>
                <s.icon className="w-4.5 h-4.5" style={{ width: 18, height: 18 }} />
              </div>
              {s.trend}
            </div>
            <p className="text-2xl font-bold text-white tracking-tight">{s.value}</p>
            <p className="text-xs text-muted mt-1">{s.label}</p>
            {s.sub && <p className="text-[11px] text-muted/60 mt-0.5">{s.sub}</p>}
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Daily chart */}
        <div className="card lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-white text-sm">Kunlik so'rovlar</h2>
              <p className="text-xs text-muted mt-0.5">Oxirgi 14 kun</p>
            </div>
            {total > 0 && <span className="badge badge-indigo">{fmt(total)} jami</span>}
          </div>
          {chartData.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-muted text-sm">
              {loading ? 'Yuklanmoqda...' : "Ma'lumot yo'q"}
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="grad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="day" stroke="#52525b" tick={{ fontSize: 10, fill: '#71717a' }} />
                <YAxis stroke="#52525b" tick={{ fontSize: 10, fill: '#71717a' }} />
                <Tooltip
                  contentStyle={{ background: '#18181b', border: '1px solid #27272a', borderRadius: 10, color: '#fff', fontSize: 12 }}
                  labelStyle={{ color: '#a1a1aa' }}
                />
                <Area type="monotone" dataKey="total" stroke="#6366f1" strokeWidth={2} fill="url(#grad)" name="So'rovlar" dot={false} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Action breakdown */}
        <div className="card">
          <h2 className="font-semibold text-white text-sm mb-4">Operatsiya turlari</h2>
          {actionData.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-muted text-sm">
              {loading ? 'Yuklanmoqda...' : "Ma'lumot yo'q"}
            </div>
          ) : (
            <>
              <ResponsiveContainer width="100%" height={120}>
                <BarChart data={actionData} margin={{ top: 0, right: 0, left: -30, bottom: 0 }} barSize={28}>
                  <XAxis dataKey="name" stroke="#52525b" tick={{ fontSize: 10, fill: '#71717a' }} />
                  <YAxis stroke="#52525b" tick={{ fontSize: 10, fill: '#71717a' }} />
                  <Tooltip
                    contentStyle={{ background: '#18181b', border: '1px solid #27272a', borderRadius: 10, fontSize: 12 }}
                  />
                  <Bar dataKey="count" name="Soni" radius={[4, 4, 0, 0]}>
                    {actionData.map((entry, i) => (
                      <Cell key={i} fill={entry.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
              <div className="space-y-2 mt-3">
                {actionData.map(d => (
                  <div key={d.name} className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: d.fill }} />
                    <span className="text-xs text-muted flex-1">{d.name}</span>
                    <span className="text-xs font-medium text-white">{fmt(d.count)}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Bottom row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Quick stats */}
        <div className="card-sm space-y-3">
          <h2 className="font-semibold text-white text-sm">Qisqa statistika</h2>
          {[
            { label: 'Muvaffaqiyat darajasi', value: `${successRate.toFixed(1)}%`, icon: CheckCircle2, color: 'text-success' },
            { label: "Xato va topilmadilar", value: fmt(errorCount), icon: XCircle, color: 'text-danger' },
            { label: "Soxta yuz urinishlari", value: fmt(spoofCount), icon: AlertTriangle, color: 'text-warning' },
            { label: "O'rtacha kechikish", value: avgLatency ? `${avgLatency}ms` : '—', icon: Zap, color: 'text-accent' },
          ].map(item => (
            <div key={item.label} className="flex items-center gap-3 py-1.5 border-b border-border/50 last:border-0">
              <item.icon className={`w-4 h-4 shrink-0 ${item.color}`} />
              <span className="text-xs text-muted flex-1">{item.label}</span>
              <span className="text-xs font-semibold text-white">{item.value}</span>
            </div>
          ))}
        </div>

        {/* Recent activity */}
        <div className="card lg:col-span-2">
          <h2 className="font-semibold text-white text-sm mb-3">Oxirgi faoliyat</h2>
          {recentLogs.length === 0 ? (
            <div className="py-8 text-center text-muted text-sm">
              {loading ? 'Yuklanmoqda...' : "Hozircha so'rov yo'q"}
            </div>
          ) : (
            <div className="space-y-0">
              {recentLogs.map((log: any, i: number) => (
                <div key={log.id ?? i} className="flex items-center gap-3 py-2 border-b border-border/40 last:border-0 text-sm">
                  <Clock className="w-3.5 h-3.5 text-muted shrink-0" />
                  <span className="text-muted text-xs w-12 shrink-0 font-mono">{fmtTime(log.created_at)}</span>
                  <span className="text-white text-xs w-20 shrink-0">{ACTION_LABELS[log.action] ?? log.action}</span>
                  <span className="text-zinc-400 text-xs flex-1 truncate font-mono">{log.person_id ?? '—'}</span>
                  <span className={`badge ${RESULT_COLORS[log.result] ?? 'badge-yellow'} shrink-0`}>{log.result}</span>
                  {log.confidence != null && (
                    <span className={`text-xs font-mono shrink-0 ${log.confidence >= 0.7 ? 'text-success' : 'text-warning'}`}>
                      {(log.confidence * 100).toFixed(0)}%
                    </span>
                  )}
                  {log.latency_ms != null && (
                    <span className="text-xs text-muted shrink-0">{log.latency_ms}ms</span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
