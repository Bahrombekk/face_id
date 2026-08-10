import { useState, useRef, useEffect, useCallback } from 'react'
import {
  CheckCircle, XCircle, Loader2, Trash2,
  AlertCircle, Users, RefreshCw, Search,
} from 'lucide-react'
import { makeApi } from './api'

// ── Types ─────────────────────────────────────────────────────
interface Person { id: string; external_id: string; metadata?: Record<string, any>; created_at: string }
interface DupPair { names: [string, string]; similarity: number }

// ── Helpers ───────────────────────────────────────────────────
function timeAgo(iso: string): string {
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60)    return `${diff}s oldin`
  if (diff < 3600)  return `${Math.floor(diff / 60)}m oldin`
  if (diff < 86400) return `${Math.floor(diff / 3600)}s oldin`
  return `${Math.floor(diff / 86400)}k oldin`
}

function avatarColor(name: string): string {
  const colors = ['bg-violet-500', 'bg-blue-500', 'bg-emerald-500', 'bg-rose-500', 'bg-amber-500', 'bg-cyan-500', 'bg-pink-500']
  let h = 0
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) % colors.length
  return colors[h]
}

function Avatar({ name, size = 'sm' }: { name: string; size?: 'sm' | 'xs' }) {
  const dim = size === 'xs' ? 'w-6 h-6' : 'w-8 h-8'
  const txt = size === 'xs' ? 'text-[10px]' : 'text-xs'
  return (
    <div className={`${dim} rounded-full ${avatarColor(name)} flex items-center justify-center shrink-0`}>
      <span className={`text-white ${txt} font-bold`}>{name.slice(0, 2).toUpperCase()}</span>
    </div>
  )
}

const PAGE = 100

// ── PersonsPanel ──────────────────────────────────────────────
export function PersonsPanel({ apiKey, refreshKey }: { apiKey: string; refreshKey: number }) {
  const { apiFetch } = makeApi(apiKey)
  const [persons, setPersons]         = useState<Person[]>([])
  const [totalCount, setTotalCount]   = useState<number | null>(null)
  const [offset, setOffset]           = useState(0)
  const [hasMore, setHasMore]         = useState(false)
  const [dups, setDups]               = useState<DupPair[]>([])
  const [loading, setLoading]         = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loadingDups, setLoadingDups] = useState(false)
  const [spinning, setSpinning]       = useState(false)
  const [deleting, setDeleting]       = useState<string | null>(null)
  const [loadMs, setLoadMs]           = useState<number | null>(null)
  const [removedMsg, setRemovedMsg]   = useState<string | null>(null)
  const [search, setSearch]           = useState('')
  const searchTimer                   = useRef<ReturnType<typeof setTimeout> | null>(null)

  const isProjectKey = apiKey.startsWith('proj-')

  const remove = async (externalId: string) => {
    if (isProjectKey) {
      if (!confirm(`"${externalId}" bu loyihadan chiqariladi.\nHodimlar bazasida saqlanib qoladi.\n\nDavom etasizmi?`)) return
    } else {
      if (!confirm(`"${externalId}" butunlay o'chiriladi. Davom etasizmi?`)) return
    }
    setDeleting(externalId)
    try {
      const path = isProjectKey
        ? `project-persons/${encodeURIComponent(externalId)}`
        : `persons/${encodeURIComponent(externalId)}`
      const res = await apiFetch(path, { method: 'DELETE' })
      // Faqat server tasdiqlagach UI'dan olib tashlaymiz — aks holda
      // muvaffaqiyatsiz o'chirishda odam yo'qolgandek ko'rinardi
      if (!res.ok) {
        setRemovedMsg(`Xato: "${externalId}" o'chirilmadi (${res.status})`)
        setTimeout(() => setRemovedMsg(null), 4000)
        return
      }
      setPersons(prev => prev.filter(p => p.external_id !== externalId))
      setDups(prev => prev.filter(d => !d.names.includes(externalId)))
      setTotalCount(c => c !== null ? c - 1 : c)
      if (isProjectKey) {
        setRemovedMsg(`"${externalId}" faqat bu loyihadan chiqarildi`)
        setTimeout(() => setRemovedMsg(null), 4000)
      }
    } finally { setDeleting(null) }
  }

  const fetchPage = useCallback(async (q: string, off: number, append: boolean, showSpin: boolean) => {
    if (showSpin) setSpinning(true)
    const t0 = performance.now()
    const qs = new URLSearchParams({ limit: String(PAGE), offset: String(off) })
    if (q) qs.set('search', q)
    try {
      const pRes = await apiFetch(`persons?${qs}`)
      if (pRes.ok) {
        const data: Person[] = await pRes.json()
        setPersons(prev => append ? [...prev, ...data] : data)
        setOffset(off + data.length)
        setHasMore(data.length === PAGE)
      }
    } finally {
      setLoadMs(Math.round(performance.now() - t0))
      setLoading(false)
      setSpinning(false)
      setLoadingMore(false)
    }
  }, [apiKey])

  const load = useCallback(async (showSpin = false, q = search) => {
    setLoading(true)
    setOffset(0)
    setHasMore(false)
    // fetch count + first page in parallel
    apiFetch('persons/count').then(r => r.ok ? r.json() : null).then(d => {
      if (d) setTotalCount(d.persons ?? null)
    })
    await fetchPage(q, 0, false, showSpin)
    // duplicates in background
    setLoadingDups(true)
    apiFetch('persons/duplicates?limit=500').then(r => r.ok ? r.json() : [])
      .then(d => setDups(d))
      .catch(() => {})
      .finally(() => setLoadingDups(false))
  }, [apiKey, search, fetchPage])

  const loadMore = async () => {
    setLoadingMore(true)
    await fetchPage(search, offset, true, false)
  }

  // debounced search
  const onSearch = (val: string) => {
    setSearch(val)
    if (searchTimer.current) clearTimeout(searchTimer.current)
    searchTimer.current = setTimeout(() => load(false, val), 300)
  }

  useEffect(() => { load() }, [refreshKey])

  const dupNames   = new Set(dups.flatMap(d => d.names))
  const enrolled   = persons.filter(p => p.metadata?.enrolled !== false)
  const unenrolled = persons.filter(p => p.metadata?.enrolled === false)

  const displayName = (p: Person) =>
    p.metadata?.name || p.metadata?.full_name || p.external_id

  const renderRow = (p: Person, isEnrolled: boolean) => {
    const isDup  = dupNames.has(p.external_id)
    const name   = displayName(p)
    const subId  = (p.metadata?.name || p.metadata?.full_name) ? p.external_id : null

    return (
      <div key={p.id}
        className={`flex items-center gap-3 px-3 py-2 rounded-xl transition-colors group ${
          isDup ? 'bg-warning/8 hover:bg-warning/12' : 'bg-surface-3/50 hover:bg-surface-3'
        }`}
      >
        <div className="relative shrink-0">
          <Avatar name={name} />
          {isEnrolled && (
            <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-success border-2 border-surface-1" title="Yuz saqlangan" />
          )}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1.5">
            <p className="text-sm font-medium text-white truncate">{name}</p>
            {isDup && <AlertCircle className="w-3 h-3 text-warning shrink-0" />}
          </div>
          {subId
            ? <p className="text-xs text-muted font-mono truncate">{subId}</p>
            : <p className="text-xs text-muted">{timeAgo(p.created_at)}</p>
          }
        </div>
        {isEnrolled && (
          <button
            onClick={() => remove(p.external_id)}
            disabled={deleting === p.external_id}
            className="opacity-0 group-hover:opacity-100 transition-opacity text-muted hover:text-danger disabled:opacity-40 shrink-0"
            title={isProjectKey ? "Faqat loyihadan chiqarish" : "Yuzni o'chirish"}
          >
            {deleting === p.external_id
              ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
              : <Trash2 className="w-3.5 h-3.5" />}
          </button>
        )}
      </div>
    )
  }

  return (
    <div className="card !p-0 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border">
        <div className="flex items-center gap-2 flex-wrap gap-y-1">
          <Users className="w-4 h-4 text-accent" />
          <span className="text-sm font-semibold text-white">A'zolar</span>
          {totalCount !== null && (
            <span className="text-xs font-bold bg-accent/15 text-accent px-2 py-0.5 rounded-full">
              {totalCount.toLocaleString()} ta jami
            </span>
          )}
          {!loading && enrolled.length > 0 && (
            <span className="text-xs font-bold bg-success/15 text-success px-2 py-0.5 rounded-full flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-success inline-block" />
              {search ? `${enrolled.length} natija` : `${enrolled.length} ta ko'rsatilmoqda`}
            </span>
          )}
          {loadingDups && <Loader2 className="w-3 h-3 animate-spin text-muted/50" />}
          {!loadingDups && dups.length > 0 && (
            <span className="text-xs font-bold bg-warning/15 text-warning px-2 py-0.5 rounded-full flex items-center gap-1">
              <AlertCircle className="w-3 h-3" /> {dups.length} dublikat
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {loadMs !== null && !loading && (
            <span className={`text-xs font-mono px-1.5 py-0.5 rounded-full ${
              loadMs < 100 ? 'bg-green-500/10 text-green-400' :
              loadMs < 500 ? 'bg-yellow-500/10 text-yellow-400' :
                             'bg-red-500/10 text-red-400'
            }`}>⏱ {loadMs} ms</span>
          )}
          <button onClick={() => load(true)} className="text-muted hover:text-white transition-colors" title="Yangilash">
            <RefreshCw className={`w-3.5 h-3.5 ${spinning ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Search */}
      <div className="px-3 py-2 border-b border-border">
        <div className="relative">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted" />
          <input
            type="text"
            value={search}
            onChange={e => onSearch(e.target.value)}
            placeholder="Ism yoki ID bo'yicha qidirish..."
            className="w-full bg-surface-3 text-sm text-white placeholder:text-muted rounded-lg pl-8 pr-3 py-1.5 outline-none focus:ring-1 focus:ring-accent/50"
          />
          {search && (
            <button onClick={() => onSearch('')} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-white">
              <XCircle className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {removedMsg && (
        <div className="border-b border-border bg-surface-2/50 px-3 py-2 flex items-center gap-2 text-xs text-muted">
          <CheckCircle className="w-3.5 h-3.5 text-success shrink-0" />
          <span>{removedMsg}. Hodimlar bazasida saqlanib qoldi.</span>
        </div>
      )}

      {!loadingDups && dups.length > 0 && (
        <div className="border-b border-border bg-warning/5 px-3 py-2.5 space-y-2">
          <p className="text-xs font-semibold text-warning flex items-center gap-1.5">
            <AlertCircle className="w-3.5 h-3.5" /> Bir xil yuz, turli nomlar
          </p>
          <div className="space-y-1.5">
            {dups.map((d, i) => (
              <div key={i} className="flex items-center gap-2 bg-warning/8 rounded-xl px-3 py-2">
                <Avatar name={d.names[0]} size="xs" />
                <span className="text-sm font-medium text-white">{d.names[0]}</span>
                <span className="text-warning/60 text-xs mx-0.5">↔</span>
                <Avatar name={d.names[1]} size="xs" />
                <span className="text-sm font-medium text-white">{d.names[1]}</span>
                <span className="ml-auto text-xs font-mono text-warning/80 shrink-0">{(d.similarity * 100).toFixed(1)}%</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="p-3">
        {loading ? (
          <div className="flex items-center justify-center py-6 gap-2 text-muted text-sm">
            <Loader2 className="w-4 h-4 animate-spin" /> Yuklanmoqda...
          </div>
        ) : persons.length === 0 ? (
          <div className="text-center py-6 text-muted text-sm">
            <Users className="w-8 h-8 mx-auto mb-2 opacity-30" />
            {search ? 'Qidiruv bo\'yicha natija topilmadi' : 'Loyihaga a\'zolar biriktirilmagan'}
          </div>
        ) : (
          <div className="space-y-3 max-h-96 overflow-y-auto pr-0.5">
            {enrolled.length > 0 && (
              <div className="space-y-1">
                <p className="text-[10px] font-semibold text-success/70 uppercase tracking-widest px-1">
                  Yuz saqlangan ({enrolled.length})
                </p>
                <div className="space-y-1">{enrolled.map(p => renderRow(p, true))}</div>
              </div>
            )}
            {unenrolled.length > 0 && (
              <div className="space-y-1">
                <p className="text-[10px] font-semibold text-muted/60 uppercase tracking-widest px-1">
                  Yuz saqlanmagan ({unenrolled.length})
                </p>
                <div className="space-y-1">{unenrolled.map(p => renderRow(p, false))}</div>
              </div>
            )}
            {hasMore && (
              <button
                onClick={loadMore}
                disabled={loadingMore}
                className="w-full py-2 text-xs text-muted hover:text-white bg-surface-3/50 hover:bg-surface-3 rounded-xl transition-colors flex items-center justify-center gap-1.5 disabled:opacity-50"
              >
                {loadingMore
                  ? <><Loader2 className="w-3 h-3 animate-spin" /> Yuklanmoqda...</>
                  : <>Ko'proq yuklash ({(totalCount ?? 0) - offset} ta qoldi)</>
                }
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
