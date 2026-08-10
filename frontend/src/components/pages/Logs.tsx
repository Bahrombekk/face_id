import { useEffect, useRef, useState, useCallback } from 'react'
import {
  Activity, ChevronDown, ChevronUp, Download, Pause, Play,
  Search, Trash2, WifiOff, X, Radio, List, UserCheck, UserPlus, ShieldCheck,
} from 'lucide-react'
import axios from 'axios'
import '../../api/client'  // interceptorni global axios'ga o'rnatadi

const _ax = { withCredentials: true }

function authHeaders(): Record<string, string> {
  return {}
}

function hasAuth() {
  return !!localStorage.getItem('role')
}

const RESULT_COLORS: Record<string, string> = {
  found: 'badge-green', enrolled: 'badge-indigo', updated: 'badge-indigo',
  vector_added: 'badge-indigo',
  match: 'badge-green', not_found: 'badge-red', no_match: 'badge-red',
  no_face: 'badge-yellow', spoof: 'badge-red', error: 'badge-red',
  live: 'badge-green',
}

const ACTION_LABELS: Record<string, string> = {
  identify: 'Aniqlash', enroll: 'Saqlash', verify: 'Tekshirish', delete: "O'chirish",
  compare: 'Solishtirish', liveness_verify: 'Liveness',
}

function formatTime(iso: string) {
  return new Date(iso).toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('uz-UZ', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

function confColor(v: number | null) {
  if (v == null) return 'text-muted'
  return v >= 0.7 ? 'text-green-400' : 'text-yellow-400'
}

function latColor(v: number | null) {
  if (v == null) return 'text-muted'
  if (v < 500) return 'text-green-400'
  if (v < 1500) return 'text-yellow-400'
  return 'text-red-400'
}

interface LogItem {
  id: number
  project_key: string | null
  action: string
  person_id: string | null
  dept_slug: string | null
  result: string
  confidence: number | null
  model: string | null
  detection_model: string | null
  latency_ms: number | null
  ip_address: string | null
  created_at: string
  error_msg: string | null
  request_id: string | null
}

type WsState = 'connecting' | 'connected' | 'disconnected'

interface PhotoSlot { slot: number; photo_b64: string; quality: number; is_current: boolean }

/* ── Tabs ── */
type TabKey = 'live' | 'all' | 'identify' | 'enroll' | 'verify'

const TABS: { key: TabKey; label: string; icon: React.ReactNode; action?: string }[] = [
  { key: 'live',     label: 'Jonli',      icon: <Radio className="w-4 h-4" /> },
  { key: 'all',      label: 'Hammasi',    icon: <List className="w-4 h-4" /> },
  { key: 'identify', label: 'Aniqlash',   icon: <UserCheck className="w-4 h-4" />,   action: 'identify' },
  { key: 'enroll',   label: 'Saqlash',    icon: <UserPlus className="w-4 h-4" />,    action: 'enroll' },
  { key: 'verify',   label: 'Tekshirish', icon: <ShieldCheck className="w-4 h-4" />, action: 'verify' },
]

/* ══════════════════════════════════════════════════════════════
   Lightbox
   ══════════════════════════════════════════════════════════════ */
function Lightbox({ src, onClose }: { src: string; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/90"
      onClick={onClose}>
      <button onClick={onClose} className="absolute top-4 right-4 text-white/60 hover:text-white">
        <X className="w-6 h-6" />
      </button>
      <img src={src} className="max-w-[90vw] max-h-[90vh] rounded-2xl object-contain shadow-2xl"
        onClick={e => e.stopPropagation()} />
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════
   Log Detail Modal
   ══════════════════════════════════════════════════════════════ */
function LogDetailModal({ log, onClose }: { log: LogItem; onClose: () => void }) {
  const [photos, setPhotos] = useState<PhotoSlot[]>([])
  const [snapshot, setSnapshot] = useState<{ ref_photo: string; live_photo: string } | null>(null)
  const [lightbox, setLightbox] = useState<string | null>(null)
  const SLOT_LABELS = ['Asosiy rasm', 'Taqqoslash rasmi', 'Live rasm']

  useEffect(() => {
    if (log.request_id) {
      axios.get(`/api/compare/snapshot/${log.request_id}`, _ax)
        .then(r => setSnapshot(r.data))
        .catch(() => {})
    }
    if (log.person_id) {
      axios.get(`/api/persons/${encodeURIComponent(log.person_id)}/photos`, _ax)
        .then(r => setPhotos(r.data))
        .catch(() => {})
    }
  }, [log.id])

  return (
    <>
    {lightbox && <Lightbox src={lightbox} onClose={() => setLightbox(null)} />}
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={onClose}>
      <div className="bg-surface-1 border border-border rounded-2xl p-6 w-full max-w-lg mx-4 space-y-4" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-white">Log tafsilotlari</h3>
          <button onClick={onClose} className="text-muted hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs">
          {[
            ['Vaqt', `${formatDate(log.created_at)} ${formatTime(log.created_at)}`],
            ['Harakat', ACTION_LABELS[log.action] ?? log.action],
            ['Shaxs', log.person_id ?? '—'],
            ['Natija', log.result],
            ['Ishonch', log.confidence != null ? `${(log.confidence * 100).toFixed(1)}%` : '—'],
            ['Kechikish', log.latency_ms != null ? `${log.latency_ms}ms` : '—'],
            ['Loyiha', log.project_key ?? 'org'],
            ['IP', log.ip_address ?? '—'],
          ].map(([k, v]) => (
            <div key={k} className="bg-surface-3 rounded-lg px-3 py-2">
              <p className="text-muted mb-0.5">{k}</p>
              <p className="text-white font-medium truncate">{v}</p>
            </div>
          ))}
        </div>

        {/* Anti-spoof model ballari (liveness'da error_msg maydonida keladi) */}
        {log.error_msg && (
          <div className="bg-surface-3 rounded-lg px-3 py-2 text-xs">
            <p className="text-muted mb-0.5">Anti-spoof modellari</p>
            <p className="text-warning font-mono text-[11px] break-all">{log.error_msg}</p>
          </div>
        )}

        {snapshot && (snapshot.ref_photo || snapshot.live_photo) && (
          <div>
            <p className="text-xs text-muted mb-2">
              {log.action === 'liveness_verify'
                ? (log.result === 'spoof' ? 'Soxta yuz kadri' : 'Liveness kadri')
                : log.action === 'compare'
                  ? 'Solishtirilgan rasmlar (Jonli 1:1)'
                  : 'Yuborilgan rasm'}
            </p>
            <div className="flex gap-3">
              {snapshot.ref_photo && (
                <div className="flex flex-col items-center gap-1 cursor-zoom-in" onClick={() => setLightbox(snapshot.ref_photo!)}>
                  <img src={snapshot.ref_photo} className="w-28 h-28 rounded-xl object-cover border border-border hover:border-accent transition-colors" />
                  <span className="text-[10px] text-muted">Yuklangan rasm</span>
                </div>
              )}
              {snapshot.live_photo && (
                <div className="flex flex-col items-center gap-1 cursor-zoom-in" onClick={() => setLightbox(snapshot.live_photo!)}>
                  <img src={snapshot.live_photo} className="w-28 h-28 rounded-xl object-cover border border-border hover:border-accent transition-colors" />
                  <span className="text-[10px] text-muted">{log.action === 'liveness_verify' ? (log.result === 'spoof' ? 'Soxta kadr' : 'Live kadr') : log.action === 'compare' ? 'Live rasm' : 'Yuborilgan rasm'}</span>
                </div>
              )}
            </div>
          </div>
        )}

        {photos.length > 0 && (
          <div>
            <p className="text-xs text-muted mb-2">Hodim rasmlari (bazadagi)</p>
            <div className="flex gap-3">
              {photos.map(p => (
                <div key={p.slot} className="flex flex-col items-center gap-1 cursor-zoom-in" onClick={() => setLightbox(p.photo_b64)}>
                  <img src={p.photo_b64} className="w-20 h-20 rounded-xl object-cover border border-border hover:border-accent transition-colors" />
                  <span className="text-[10px] text-muted text-center leading-tight">
                    {SLOT_LABELS[p.slot - 1] ?? `Slot ${p.slot}`}
                  </span>
                  <span className="text-[10px] text-muted">{(p.quality * 100).toFixed(0)}%</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
    </>
  )
}

/* ══════════════════════════════════════════════════════════════
   Clear Logs Modal
   ══════════════════════════════════════════════════════════════ */
function ClearLogsModal({ onConfirm, onClose }: { onConfirm: () => void; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={onClose}>
      <div className="bg-surface-1 border border-border rounded-2xl p-6 w-full max-w-sm mx-4 space-y-4" onClick={e => e.stopPropagation()}>
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-danger/20 flex items-center justify-center shrink-0">
            <Trash2 className="w-5 h-5 text-danger" />
          </div>
          <div>
            <h3 className="font-semibold text-white">Loglarni tozalash</h3>
            <p className="text-muted text-sm">Bu amalni qaytarib bo'lmaydi.</p>
          </div>
        </div>
        <p className="text-sm text-muted">
          Barcha audit loglar o'chiriladi. Davom etasizmi?
        </p>
        <div className="flex gap-3 pt-1">
          <button onClick={onClose} className="btn-ghost flex-1">Bekor qilish</button>
          <button onClick={onConfirm} className="btn-danger flex-1 gap-2">
            <Trash2 className="w-4 h-4" />O'chirish
          </button>
        </div>
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════
   Log Table (reusable for all history tabs)
   ══════════════════════════════════════════════════════════════ */
function LogTable({
  logs, total, offset, limit, loading,
  onPageChange, onSelect, onExport,
}: {
  logs: LogItem[]; total: number; offset: number; limit: number
  loading: boolean
  onPageChange: (o: number) => void; onSelect: (l: LogItem) => void
  onExport: () => void
}) {
  if (loading) return <div className="text-center py-8 text-muted">Yuklanmoqda...</div>
  if (logs.length === 0) return <div className="text-center py-8 text-muted">Log topilmadi</div>

  return (
    <>
      <div className="flex items-center justify-between mb-3">
        <span className="text-muted text-sm">{total} ta natija</span>
        <button onClick={onExport} className="btn-ghost text-xs gap-1.5">
          <Download className="w-3.5 h-3.5" />CSV
        </button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-muted text-xs border-b border-border">
              <th className="text-left py-2 pr-3">Vaqt</th>
              <th className="text-left py-2 pr-3">Loyiha</th>
              <th className="text-left py-2 pr-3">Harakat</th>
              <th className="text-left py-2 pr-3">Shaxs</th>
              <th className="text-left py-2 pr-3">Bo'lim</th>
              <th className="text-left py-2 pr-3">Natija</th>
              <th className="text-left py-2 pr-3">Ishonch</th>
              <th className="text-left py-2 pr-3">Kechikish</th>
              <th className="text-left py-2">IP</th>
            </tr>
          </thead>
          <tbody>
            {logs.map(log => (
              <tr key={log.id} onClick={() => onSelect(log)} className="border-b border-border/40 hover:bg-surface-2/50 transition-colors cursor-pointer">
                <td className="py-2.5 pr-3 font-mono text-xs text-muted whitespace-nowrap">
                  <div>{formatDate(log.created_at)}</div>
                  <div>{formatTime(log.created_at)}</div>
                </td>
                <td className="py-2.5 pr-3 font-mono text-xs">
                  {log.project_key
                    ? <span className="text-purple-400" title={log.project_key}>{log.project_key.slice(0, 8)}…</span>
                    : <span className="text-muted">org</span>
                  }
                </td>
                <td className="py-2.5 pr-3 text-white text-xs">{ACTION_LABELS[log.action] ?? log.action}</td>
                <td className="py-2.5 pr-3 font-mono text-xs text-gray-300 max-w-[100px] truncate">{log.person_id ?? '—'}</td>
                <td className="py-2.5 pr-3 text-xs text-muted">{log.dept_slug ?? '—'}</td>
                <td className="py-2.5 pr-3">
                  <span className={`badge ${RESULT_COLORS[log.result] ?? 'badge-yellow'}`}>{log.result}</span>
                </td>
                <td className={`py-2.5 pr-3 text-xs font-mono ${confColor(log.confidence)}`}>
                  {log.confidence != null ? `${(log.confidence * 100).toFixed(1)}%` : '—'}
                </td>
                <td className={`py-2.5 pr-3 text-xs font-mono ${latColor(log.latency_ms)}`}>
                  {log.latency_ms != null ? `${log.latency_ms}ms` : '—'}
                </td>
                <td className="py-2.5 font-mono text-xs text-muted">{log.ip_address ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {total > limit && (
        <div className="flex items-center justify-between mt-4 pt-4 border-t border-border">
          <span className="text-sm text-muted">{offset + 1}–{Math.min(offset + limit, total)} / {total}</span>
          <div className="flex gap-2">
            {Array.from({ length: Math.ceil(total / limit) }, (_, i) => i).slice(
              Math.max(0, Math.floor(offset / limit) - 2),
              Math.floor(offset / limit) + 3
            ).map(page => (
              <button
                key={page}
                onClick={() => onPageChange(page * limit)}
                className={`w-8 h-8 rounded text-xs ${page * limit === offset ? 'bg-primary text-white' : 'btn-ghost'}`}
              >
                {page + 1}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <button disabled={offset === 0} onClick={() => onPageChange(offset - limit)} className="btn-ghost text-xs disabled:opacity-40">← Oldingi</button>
            <button disabled={offset + limit >= total} onClick={() => onPageChange(offset + limit)} className="btn-ghost text-xs disabled:opacity-40">Keyingi →</button>
          </div>
        </div>
      )}
    </>
  )
}

/* ══════════════════════════════════════════════════════════════
   History Tab Content (shared by all/identify/enroll/verify)
   ══════════════════════════════════════════════════════════════ */
function HistoryTab({
  actionFilter, onSelect,
}: {
  actionFilter?: string; onSelect: (l: LogItem) => void
}) {
  const [filters, setFilters] = useState({
    result: '', person_id: '', dept_slug: '',
    project_key: '', date_from: '', date_to: '',
  })
  const filtersRef = useRef(filters)
  filtersRef.current = filters

  const [showAdvanced, setShowAdvanced] = useState(false)
  const [logs, setLogs] = useState<LogItem[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(false)
  const LIMIT = 20

  const activeFilterCount = [
    filters.person_id, filters.dept_slug,
    filters.project_key, filters.date_from, filters.date_to,
    filters.result,
  ].filter(Boolean).length

  const search = useCallback(async (newOffset = 0) => {
    if (!hasAuth()) return
    setLoading(true)
    const f = filtersRef.current
    try {
      const params: Record<string, string | number> = { limit: LIMIT, offset: newOffset }
      if (actionFilter) params.action = actionFilter
      if (f.result) params.result = f.result
      if (f.person_id) params.person_id = f.person_id
      if (f.dept_slug) params.dept_slug = f.dept_slug
      if (f.project_key) params.project_key = f.project_key
      if (f.date_from) params.date_from = f.date_from
      if (f.date_to) params.date_to = f.date_to

      const { data } = await axios.get('/api/logs', { params, headers: authHeaders(), ..._ax })
      setLogs(data.items)
      setTotal(data.total)
      setOffset(newOffset)
    } catch {}
    setLoading(false)
  }, [actionFilter])

  const resetFilters = () => {
    const empty = { result: '', person_id: '', dept_slug: '', project_key: '', date_from: '', date_to: '' }
    filtersRef.current = empty
    setFilters(empty)
  }

  const handleEnter = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') search(0)
  }

  // Auto-search on result filter change
  const isFirstRender = useRef(true)
  useEffect(() => {
    if (isFirstRender.current) { isFirstRender.current = false; return }
    search(0)
  }, [filters.result])

  // Initial load
  useEffect(() => { search() }, [search])

  const exportCSV = () => {
    if (logs.length === 0) return
    const cols = ['vaqt', 'loyiha', 'harakat', 'shaxs', 'bolim', 'natija', 'ishonch', 'model', 'kechikish_ms', 'ip']
    const rows = logs.map(l => [
      l.created_at, l.project_key ?? '',
      l.action, l.person_id ?? '', l.dept_slug ?? '',
      l.result, l.confidence != null ? (l.confidence * 100).toFixed(2) : '',
      l.model ?? '', l.latency_ms ?? '', l.ip_address ?? '',
    ].join(','))
    const csv = [cols.join(','), ...rows].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `logs_${actionFilter ?? 'all'}_${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-4">
      {/* ── Filters ── */}
      <div className="space-y-3">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs text-muted mb-1">Natija</label>
            <select className="input" value={filters.result} onChange={e => setFilters(f => ({...f, result: e.target.value}))}>
              <option value="">Hammasi</option>
              <option value="found">Topildi</option>
              <option value="not_found">Topilmadi</option>
              <option value="enrolled">Saqlandi</option>
              <option value="match">Mos keldi</option>
              <option value="no_match">Mos kelmadi</option>
              <option value="no_face">Yuz yo'q</option>
              <option value="spoof">Soxta</option>
              <option value="live">Jonli (identify'siz)</option>
              <option value="error">Xato</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-muted mb-1">Shaxs ID</label>
            <input className="input" placeholder="person001" value={filters.person_id}
              onChange={e => setFilters(f => ({...f, person_id: e.target.value}))}
              onKeyDown={handleEnter} />
          </div>
          <div className="md:col-span-2 flex items-end gap-2">
            <button onClick={() => search(0)} className="btn-primary gap-2 flex-1">
              <Search className="w-4 h-4" />Qidirish
            </button>
            {activeFilterCount > 0 && (
              <button onClick={() => { resetFilters(); search(0) }} className="btn-ghost text-xs gap-1 text-danger/80 hover:text-danger">
                <X className="w-3.5 h-3.5" />Tozalash
              </button>
            )}
            <button
              onClick={() => setShowAdvanced(s => !s)}
              className={`btn-ghost gap-1.5 relative ${showAdvanced ? 'text-primary' : ''}`}
            >
              {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              Filtrlar
              {activeFilterCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-primary text-white text-[10px] flex items-center justify-center">
                  {activeFilterCount}
                </span>
              )}
            </button>
          </div>
        </div>

        {showAdvanced && (
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3 pt-3 border-t border-border/40">
            <div>
              <label className="block text-xs text-muted mb-1">Loyiha kaliti</label>
              <input className="input" placeholder="abc12345..." value={filters.project_key}
                onChange={e => setFilters(f => ({...f, project_key: e.target.value}))}
                onKeyDown={handleEnter} />
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">Bo'lim</label>
              <input className="input" placeholder="security" value={filters.dept_slug}
                onChange={e => setFilters(f => ({...f, dept_slug: e.target.value}))}
                onKeyDown={handleEnter} />
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">Boshlanish sanasi</label>
              <input type="date" className="input" value={filters.date_from}
                onChange={e => setFilters(f => ({...f, date_from: e.target.value}))} />
            </div>
            <div>
              <label className="block text-xs text-muted mb-1">Tugash sanasi</label>
              <input type="date" className="input" value={filters.date_to}
                onChange={e => setFilters(f => ({...f, date_to: e.target.value}))} />
            </div>
          </div>
        )}
      </div>

      {/* ── Table ── */}
      <LogTable
        logs={logs} total={total} offset={offset} limit={LIMIT}
        loading={loading}
        onPageChange={o => search(o)} onSelect={onSelect}
        onExport={exportCSV}
      />
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════
   Live Tab Content
   ══════════════════════════════════════════════════════════════ */
function LiveTab({ onSelect }: { onSelect: (l: LogItem) => void }) {
  const [live, setLive] = useState<LogItem[]>([])
  const [paused, setPaused] = useState(false)
  const [wsStatus, setWsStatus] = useState<WsState>('disconnected')
  const wsRef = useRef<WebSocket | null>(null)
  const pausedRef = useRef(false)
  pausedRef.current = paused

  useEffect(() => {
    if (!hasAuth()) return

    let cancelled = false

    const connect = () => {
      if (cancelled) return
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const wsUrl = `${proto}//${window.location.host}/api/logs/stream`
      const ws = new WebSocket(wsUrl)
      wsRef.current = ws
      setWsStatus('connecting')

      ws.onopen = () => setWsStatus('connected')
      ws.onclose = () => {
        setWsStatus('disconnected')
        if (!cancelled) setTimeout(connect, 3000)
      }
      ws.onerror = () => ws.close()
      ws.onmessage = (e) => {
        if (pausedRef.current) return
        try {
          const item = JSON.parse(e.data)
          setLive(prev => [item, ...prev].slice(0, 100))
        } catch {}
      }
    }

    connect()
    return () => {
      cancelled = true
      wsRef.current?.close()
    }
  }, [])

  const wsColor = wsStatus === 'connected' ? 'bg-success animate-pulse' : wsStatus === 'connecting' ? 'bg-yellow-400 animate-pulse' : 'bg-muted'
  const wsLabel = wsStatus === 'connected' ? 'Ulangan' : wsStatus === 'connecting' ? 'Ulanmoqda...' : 'Uzilgan'

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className={`w-2 h-2 rounded-full ${wsColor}`} />
          <span className="font-semibold text-white text-sm">LIVE — {wsLabel}</span>
          <span className="text-muted text-xs">({live.length} ta)</span>
        </div>
        <div className="flex items-center gap-2">
          {live.length > 0 && (
            <button onClick={() => setLive([])} className="btn-ghost text-xs gap-1.5 text-muted hover:text-white">
              <Trash2 className="w-3.5 h-3.5" />Tozalash
            </button>
          )}
          <button onClick={() => setPaused(p => !p)} className="btn-ghost text-xs gap-1.5">
            {paused ? <><Play className="w-3.5 h-3.5" />Davom etish</> : <><Pause className="w-3.5 h-3.5" />Pauza</>}
          </button>
        </div>
      </div>

      <div className="max-h-[calc(100vh-320px)] overflow-y-auto space-y-0.5 pr-1 font-mono text-xs">
        {live.length === 0 ? (
          <div className="flex items-center justify-center h-52 text-muted text-sm">
            <Activity className="w-4 h-4 mr-2" />Yangi so'rovlar kutilmoqda...
          </div>
        ) : live.map((item, i) => (
          <div key={`${item.id}-${i}`} onClick={() => onSelect(item)}
            className="flex items-center gap-2 py-1.5 border-b border-border/20 last:border-0 hover:bg-surface-2/30 cursor-pointer rounded px-1">
            <span className="text-muted w-16 shrink-0">{formatTime(item.created_at)}</span>
            <span className={`shrink-0 w-28 truncate ${item.project_key ? 'text-purple-400' : 'text-muted'}`}>
              {item.project_key ? `proj:${item.project_key.slice(0, 8)}…` : 'org'}
            </span>
            <span className="text-white w-18 shrink-0">{ACTION_LABELS[item.action] ?? item.action}</span>
            <span className="text-gray-400 w-24 truncate shrink-0">{item.person_id ?? '—'}</span>
            <span className={`badge ${RESULT_COLORS[item.result] ?? 'badge-yellow'} shrink-0`}>{item.result}</span>
            {item.confidence != null && (
              <span className={`${confColor(item.confidence)} shrink-0`}>{(item.confidence * 100).toFixed(1)}%</span>
            )}
            {item.latency_ms != null && (
              <span className={`${latColor(item.latency_ms)} ml-auto shrink-0`}>{item.latency_ms}ms</span>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

/* ══════════════════════════════════════════════════════════════
   Main Logs Page
   ══════════════════════════════════════════════════════════════ */
export default function Logs() {
  const [tab, setTab] = useState<TabKey>('live')
  const [selectedLog, setSelectedLog] = useState<LogItem | null>(null)
  const [showClearModal, setShowClearModal] = useState(false)
  const [clearing, setClearing] = useState(false)

  const clearLogs = async () => {
    setClearing(true)
    try {
      await axios.delete('/api/logs', { headers: authHeaders(), ..._ax })
    } catch {}
    setClearing(false)
    setShowClearModal(false)
  }

  if (!hasAuth()) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <WifiOff className="w-10 h-10 text-muted mb-3" />
        <p className="text-white font-medium">Tizimga kiring</p>
        <p className="text-muted text-sm mt-1">Loglarni ko'rish uchun login qiling</p>
      </div>
    )
  }

  const currentTab = TABS.find(t => t.key === tab)!

  return (
    <div className="space-y-6 animate-fade-in">
      {selectedLog && <LogDetailModal log={selectedLog} onClose={() => setSelectedLog(null)} />}
      {showClearModal && <ClearLogsModal onConfirm={clearLogs} onClose={() => setShowClearModal(false)} />}

      {/* ── Header ── */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Loglar</h1>
          <p className="text-muted text-sm mt-1">Real-time va tarixiy auditlar</p>
        </div>
        <button
          onClick={() => setShowClearModal(true)}
          disabled={clearing}
          className="btn-ghost text-xs gap-1.5 text-danger/70 hover:text-danger border border-danger/20 hover:border-danger/40"
        >
          <Trash2 className="w-3.5 h-3.5" />
          {clearing ? 'Tozalanmoqda...' : 'Tozalash'}
        </button>
      </div>

      {/* ── Tabs ── */}
      <div className="flex items-center gap-1 border-b border-border overflow-x-auto pb-px">
        {TABS.map(t => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-t-lg transition-colors whitespace-nowrap
              ${tab === t.key
                ? 'text-primary border-b-2 border-primary bg-primary/5'
                : 'text-muted hover:text-white hover:bg-surface-2/50'
              }`}
          >
            {t.icon}
            {t.label}
            {t.key === 'live' && (
              <span className="w-2 h-2 rounded-full bg-success animate-pulse" />
            )}
          </button>
        ))}
      </div>

      {/* ── Tab Content ── */}
      <div className="card">
        {tab === 'live' && (
          <LiveTab onSelect={setSelectedLog} />
        )}
        {tab !== 'live' && (
          <HistoryTab
            key={tab}
            actionFilter={currentTab.action}
            onSelect={setSelectedLog}
          />
        )}
      </div>
    </div>
  )
}
