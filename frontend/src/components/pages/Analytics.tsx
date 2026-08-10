import { useEffect, useRef, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import { TrendingUp, Clock, CheckCircle, Calendar, Users } from 'lucide-react'
import axios from 'axios'

interface StatsData {
  period_days: number
  breakdown: Array<{
    action: string; result: string; count: number
    avg_latency_ms: number | null; avg_confidence: number | null
  }>
  daily: Array<{ day: string; total: number; unique_users: number }>
  hourly?: Array<{ hour: number; count: number }>
  totals?: {
    all: number; success: number; success_rate: number
    recognized?: number; recognition_rate?: number; unique_persons?: number
  }
  performance?: { avg_latency_ms: number }
}

type ChartMode = 'total' | 'unique_users'

const RESULT_COLORS: Record<string, string> = {
  found: '#22c55e', enrolled: '#6366f1', updated: '#6366f1',
  match: '#22c55e', not_found: '#ef4444', no_match: '#ef4444',
  no_face: '#f59e0b', spoof: '#ef4444', error: '#ef4444',
}

const ACTION_LABELS: Record<string, string> = {
  identify: 'Aniqlash', enroll: 'Saqlash', verify: 'Tekshirish',
  compare: 'Solishtirish', liveness_verify: 'Liveness',
}

export default function Analytics() {
  const [days, setDays] = useState(30)
  const [chartMode, setChartMode] = useState<ChartMode>('unique_users')
  const [data, setData] = useState<StatsData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  const load = async (d: number) => {
    if (!localStorage.getItem('role')) return
    // Oldingi so'rovni bekor qilamiz — tez almashtirishda eski javob
    // yangisini yozib yubormasin (race)
    abortRef.current?.abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setLoading(true)
    setError(null)
    try {
      const { data: res } = await axios.get(`/api/logs/stats`, {
        params: { days: d },
        withCredentials: true,
        signal: ctrl.signal,
      })
      setData(res)
      setLoading(false)
    } catch (e: any) {
      if (axios.isCancel?.(e) || e?.code === 'ERR_CANCELED') return
      setError(e?.response?.status === 401
        ? "Sessiya muddati tugagan — qaytadan kiring"
        : "Statistikani yuklab bo'lmadi")
      setLoading(false)
    }
  }

  useEffect(() => { load(days); return () => abortRef.current?.abort() }, [days])

  const total = data?.totals?.all ?? data?.breakdown?.reduce((s, r) => s + r.count, 0) ?? 0
  const recognitionRate = data?.totals?.recognition_rate != null
    ? data.totals.recognition_rate.toFixed(1)
    : (data?.totals ? data.totals.success_rate.toFixed(1) : '—')
  const avgLatency = data?.performance?.avg_latency_ms ? Math.round(data.performance.avg_latency_ms) : null
  // Backend endi bo'sh kunlarni ham qaytaradi (zero-fill) — faqat faoliyat
  // bo'lgan kunlarni sanaymiz
  const activeDays = data?.daily.filter(d => d.total > 0).length ?? 0
  // Davr bo'yicha haqiqiy noyob shaxslar (backend COUNT(DISTINCT) hisoblaydi)
  const uniquePersons = data?.totals?.unique_persons

  // Soatlik taqsimot: backend faqat faoliyat bo'lgan soatlarni qaytaradi,
  // grafikda esa sutkaning 24 soati ham ko'rinishi kerak — nol bilan to'ldiramiz.
  const hourlyData = Array.from({ length: 24 }, (_, h) => ({
    hour: h,
    label: `${String(h).padStart(2, '0')}:00`,
    count: data?.hourly?.find((x: { hour: number; count: number }) => x.hour === h)?.count ?? 0,
  }))
  const peakHour = hourlyData.reduce(
    (best, cur) => (cur.count > best.count ? cur : best),
    hourlyData[0],
  )

  if (!localStorage.getItem('role')) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <p className="text-white font-medium">Tizimga kiring</p>
        <p className="text-muted text-sm mt-1">Tahlilni ko'rish uchun login qiling</p>
      </div>
    )
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Tahlil</h1>
          <p className="text-muted text-sm mt-1">So'rovlar statistikasi</p>
        </div>
        <div className="flex gap-1 bg-surface-2 rounded-xl p-1">
          {[7, 30, 90].map(d => (
            <button key={d} onClick={() => setDays(d)}
              className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all ${days === d ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}>
              {d} kun
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="card border border-red-500/30 bg-red-500/5 text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Summary cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-4">
        {[
          { label: "Noyob hodimlar", value: loading ? '...' : (uniquePersons != null ? uniquePersons.toLocaleString() : '—'), icon: Users, color: 'text-green-400' },
          { label: "Jami so'rovlar", value: loading ? '...' : total.toLocaleString(), icon: TrendingUp, color: 'text-accent' },
          { label: "Tanilganlik (muvaffaqiyat)", value: loading ? '...' : `${recognitionRate}%`, icon: CheckCircle, color: 'text-success' },
          { label: "O'rtacha kechikish", value: loading ? '...' : avgLatency ? `${avgLatency}ms` : '—', icon: Clock, color: 'text-warning' },
          { label: "Faol kunlar", value: loading ? '...' : `${activeDays}/${days}`, icon: Calendar, color: 'text-purple-400' },
        ].map((s: any) => (
          <div key={s.label} className="card">
            <div className={`w-10 h-10 rounded-xl bg-surface-3 flex items-center justify-center ${s.color} mb-3`}>
              <s.icon className="w-5 h-5" />
            </div>
            <p className="text-2xl font-bold text-white">{s.value}</p>
            <p className="text-sm text-muted mt-1">{s.label}</p>
          </div>
        ))}
      </div>

      {/* Daily chart */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-white">
            {chartMode === 'unique_users' ? "Kunlik noyob hodimlar" : "Kunlik so'rovlar"}
          </h2>
          <div className="flex gap-1 bg-surface-2 rounded-lg p-1">
            <button
              onClick={() => setChartMode('unique_users')}
              className={`px-3 py-1 rounded text-xs font-medium transition-colors ${chartMode === 'unique_users' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}
            >
              Noyob hodimlar
            </button>
            <button
              onClick={() => setChartMode('total')}
              className={`px-3 py-1 rounded text-xs font-medium transition-colors ${chartMode === 'total' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}
            >
              Jami so'rovlar
            </button>
          </div>
        </div>
        <p className="text-muted text-xs mb-3">
          {chartMode === 'unique_users'
            ? "Bir hodim kunda bir necha marta o'tsa ham bitta deb sanaladi"
            : "Har bir face check so'rovi alohida sanaladi"}
        </p>
        {loading ? (
          <div className="h-56 flex items-center justify-center text-muted">Yuklanmoqda...</div>
        ) : (
          <ResponsiveContainer width="100%" height={220}>
            {/* barSize qattiq belgilanmaydi — 90 kunlik zero-fill'da ustunlar
                o'z-o'zidan toraysin */}
            <BarChart data={data?.daily ?? []} maxBarSize={18}>
              <XAxis dataKey="day" stroke="#6b7280" tick={{ fontSize: 10 }}
                tickFormatter={(v: string) => v.slice(5)} />
              <YAxis stroke="#6b7280" tick={{ fontSize: 10 }} allowDecimals={false} />
              <Tooltip
                contentStyle={{ background: '#1e1e1e', border: '1px solid #2a2a2a', borderRadius: 12, color: '#fff', fontSize: 12 }}
                formatter={(v: any) => [v, chartMode === 'unique_users' ? 'Noyob hodimlar' : "So'rovlar"]}
                labelFormatter={(l: string) => `Sana: ${l}`}
              />
              <Bar dataKey={chartMode} radius={[4, 4, 0, 0]}>
                {(data?.daily ?? []).map((_: any, i: number) => (
                  <Cell key={i} fill={chartMode === 'unique_users' ? '#22c55e' : '#6366f1'} fillOpacity={0.8} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Hourly chart — sutkaning qaysi soatlarida yuklama yuqori */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-white">Soatlar bo'yicha faollik</h2>
          {!loading && peakHour.count > 0 && (
            <span className="badge" style={{ background: '#f59e0b20', color: '#f59e0b' }}>
              Eng band: {peakHour.label}–{String((peakHour.hour + 1) % 24).padStart(2, '0')}:00
              {' '}({peakHour.count.toLocaleString()} so'rov)
            </span>
          )}
        </div>
        <p className="text-muted text-xs mb-3">
          Tanlangan {days} kunlik davrdagi so'rovlar sutkaning soatlari bo'yicha
          jamlangan — kun davomidagi yuklama taqsimotini ko'rsatadi
        </p>
        {loading ? (
          <div className="h-56 flex items-center justify-center text-muted">Yuklanmoqda...</div>
        ) : peakHour.count === 0 ? (
          <div className="h-56 flex items-center justify-center text-muted">Ma'lumot yo'q</div>
        ) : (
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={hourlyData} maxBarSize={22}>
              <XAxis dataKey="label" stroke="#6b7280" tick={{ fontSize: 10 }}
                interval={1} />
              <YAxis stroke="#6b7280" tick={{ fontSize: 10 }} allowDecimals={false} />
              <Tooltip
                cursor={{ fill: '#ffffff08' }}
                contentStyle={{ background: '#1e1e1e', border: '1px solid #2a2a2a', borderRadius: 12, color: '#fff', fontSize: 12 }}
                formatter={(v: any) => [v, "So'rovlar"]}
                labelFormatter={(l: string) => `Soat: ${l}`}
              />
              <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                {hourlyData.map(h => (
                  // Eng band soat ajratib ko'rsatiladi
                  <Cell key={h.hour} fill="#f59e0b"
                    fillOpacity={h.hour === peakHour.hour ? 1 : 0.55} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Breakdown table */}
      <div className="card">
        <h2 className="font-semibold text-white mb-4">Harakat bo'yicha taqqoslama</h2>
        {loading ? (
          <div className="text-center py-8 text-muted">Yuklanmoqda...</div>
        ) : !data?.breakdown.length ? (
          <div className="text-center py-8 text-muted">Ma'lumot yo'q</div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-muted text-xs border-b border-border">
                <th className="text-left py-2 pr-4">Harakat</th>
                <th className="text-left py-2 pr-4">Natija</th>
                <th className="text-right py-2 pr-4">Soni</th>
                <th className="text-right py-2 pr-4">O'rtacha kechikish</th>
                <th className="text-right py-2">O'rtacha ishonch</th>
              </tr>
            </thead>
            <tbody>
              {data.breakdown.map((row, i) => (
                <tr key={i} className="border-b border-border/50 hover:bg-surface-2/40">
                  <td className="py-2.5 pr-4 text-white">{ACTION_LABELS[row.action] ?? row.action}</td>
                  <td className="py-2.5 pr-4">
                    <span className="badge" style={{ background: `${RESULT_COLORS[row.result] ?? '#6b7280'}20`, color: RESULT_COLORS[row.result] ?? '#6b7280' }}>
                      {row.result}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4 text-right font-semibold text-white">{row.count.toLocaleString()}</td>
                  <td className="py-2.5 pr-4 text-right text-muted">{row.avg_latency_ms ? `${Math.round(row.avg_latency_ms)}ms` : '—'}</td>
                  <td className="py-2.5 text-right text-muted">{row.avg_confidence ? `${(row.avg_confidence * 100).toFixed(1)}%` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
