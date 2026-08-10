import { useEffect, useState, useCallback } from 'react'
import {
  Building2, Users, Search, Plus, Trash2, UserPlus,
  ArrowLeft, Check, X, ChevronLeft, ChevronRight,
} from 'lucide-react'
import api from '../../api/client'

const empHeaders = () => ({} as Record<string, string>)

interface Division {
  id: string; name: string; slug: string; member_count: number; created_at: string
}
interface Member {
  person_id: string; metadata: any; created_at: string
}
interface Employee {
  id: string; employee_id: string; name: string; department: string; position: string; photo_quality: number
}

const PAGE = 20

export default function Divisions() {
  // ── List view ─────────────────────────────────────────────
  const [divs, setDivs] = useState<Division[]>([])
  const [loadingList, setLoadingList] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [creating, setCreating] = useState(false)

  // ── Detail view ───────────────────────────────────────────
  const [selected, setSelected] = useState<Division | null>(null)
  const [tab, setTab] = useState<'add' | 'members'>('add')

  // ── Add tab — employee list ───────────────────────────────
  const [empSearch, setEmpSearch] = useState('')
  const [empPage, setEmpPage] = useState(0)
  const [employees, setEmployees] = useState<Employee[]>([])
  const [empTotal, setEmpTotal] = useState(0)
  const [loadingEmps, setLoadingEmps] = useState(false)
  const [checked, setChecked] = useState<Set<string>>(new Set())
  const [adding, setAdding] = useState(false)
  const [addMsg, setAddMsg] = useState('')
  const [memberIds, setMemberIds] = useState<Set<string>>(new Set())

  // ── Members tab ───────────────────────────────────────────
  const [members, setMembers] = useState<Member[]>([])
  const [loadingMembers, setLoadingMembers] = useState(false)

  // ── Slug helper ───────────────────────────────────────────
  const autoSlug = (name: string) => {
    const map: Record<string, string> = {
      'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'j','з':'z','и':'i',
      'й':'y','к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t',
      'у':'u','ф':'f','х':'x','ц':'ts','ч':'ch','ш':'sh','щ':'sh','ъ':'','ы':'i','ь':'',
      'э':'e','ю':'yu','я':'ya','ў':'o','қ':'q','ғ':'g','ҳ':'h',
    }
    return name.toLowerCase().split('').map(c => map[c] ?? c).join('')
      .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'bolim-' + Date.now().toString(36)
  }

  // ── Load divisions list ───────────────────────────────────
  const loadDivs = async () => {
    try {
      const { data } = await api.get('/divisions')
      setDivs(data)
    } catch {}
    setLoadingList(false)
  }

  useEffect(() => { loadDivs() }, [])

  // ── Create division ───────────────────────────────────────
  const createDiv = async () => {
    if (!newName.trim()) return
    setCreating(true)
    try {
      await api.post(`/divisions`, { name: newName.trim(), slug: autoSlug(newName) })
      setNewName('')
      setShowCreate(false)
      await loadDivs()
    } catch (e: any) {
      alert(e.response?.data?.detail ?? 'Xato')
    }
    setCreating(false)
  }

  const deleteDiv = async (slug: string) => {
    if (!confirm("Bo'limni o'chirasizmi?")) return
    try {
      await api.delete(`/divisions/${slug}`)
      await loadDivs()
    } catch {}
  }

  // ── Open detail ───────────────────────────────────────────
  const openDetail = (div: Division) => {
    setSelected(div)
    setTab('members')
    setChecked(new Set())
    setAddMsg('')
    setEmpSearch('')
    setEmpPage(0)
    setMemberIds(new Set())
  }

  const goBack = () => {
    setSelected(null)
    loadDivs()
  }

  // ── Load employees (Add tab) ──────────────────────────────
  const loadEmps = useCallback(async (search: string, page: number) => {
    setLoadingEmps(true)
    try {
      const params: any = { limit: PAGE, offset: page * PAGE }
      if (search.trim()) params.search = search.trim()
      const res = await fetch(`/api/employees?${new URLSearchParams(params)}`, { credentials: 'include', headers: empHeaders() })
      const data = await res.json()
      setEmployees(data.items ?? [])
      setEmpTotal(data.total ?? 0)
    } catch {}
    setLoadingEmps(false)
  }, [])

  useEffect(() => {
    if (selected && tab === 'add') loadEmps(empSearch, empPage)
  }, [selected, tab, empSearch, empPage])

  // ── Load members (Members tab) ────────────────────────────
  const loadMembers = async (slug: string) => {
    setLoadingMembers(true)
    try {
      const { data } = await api.get(`/divisions/${slug}/members`)
      setMembers(data)
      setMemberIds(new Set(data.map((m: Member) => m.person_id)))
    } catch {}
    setLoadingMembers(false)
  }

  useEffect(() => {
    if (selected && tab === 'members') loadMembers(selected.slug)
  }, [selected, tab])

  // ── Toggle employee selection ─────────────────────────────
  const toggle = (empId: string) => {
    setChecked(prev => {
      const next = new Set(prev)
      next.has(empId) ? next.delete(empId) : next.add(empId)
      return next
    })
  }

  const toggleAll = () => {
    if (checked.size === employees.length) {
      setChecked(new Set())
    } else {
      setChecked(new Set(employees.map(e => e.employee_id)))
    }
  }

  // ── Add selected employees ────────────────────────────────
  const addSelected = async () => {
    if (!selected || checked.size === 0) return
    setAdding(true)
    setAddMsg('')
    try {
      const { data } = await api.post(`/divisions/${selected.slug}/members`, {
        person_ids: Array.from(checked)
      })
      setAddMsg(`✓ ${data.added} ta hodim qo'shildi${data.not_found?.length ? `, ${data.not_found.length} ta topilmadi` : ''}`)
      const addedIds = Array.from(checked)
      setChecked(new Set())
      setMemberIds(prev => { const next = new Set(prev); addedIds.forEach(id => next.add(id)); return next })
      setSelected(prev => prev ? { ...prev, member_count: prev.member_count + data.added } : prev)
    } catch (e: any) {
      setAddMsg(e.response?.data?.detail ?? 'Xato')
    }
    setAdding(false)
  }

  // ── Remove member ─────────────────────────────────────────
  const removeMember = async (personId: string) => {
    if (!selected) return
    try {
      await api.delete(`/divisions/${selected.slug}/members/${personId}`)
      setMembers(m => m.filter(x => x.person_id !== personId))
      setMemberIds(prev => { const next = new Set(prev); next.delete(personId); return next })
      setSelected(prev => prev ? { ...prev, member_count: prev.member_count - 1 } : prev)
    } catch {}
  }

  const totalPages = Math.ceil(empTotal / PAGE)

  // ════════════════════════════════════════════════════════════
  // DETAIL VIEW
  // ════════════════════════════════════════════════════════════
  if (selected) {
    return (
      <div className="space-y-6 animate-fade-in">
        {/* Header */}
        <div className="flex items-center gap-4">
          <button onClick={goBack} className="btn-ghost gap-2 text-sm">
            <ArrowLeft className="w-4 h-4" /> Orqaga
          </button>
          <div className="flex-1">
            <h1 className="text-2xl font-bold text-white">{selected.name}</h1>
            <p className="text-muted text-sm mt-0.5">{selected.member_count} ta hodim</p>
          </div>
        </div>

        {/* Tab bar */}
        <div className="flex gap-0 border-b border-border">
          <button
            onClick={() => setTab('members')}
            className={`flex items-center gap-1.5 px-5 py-3 text-sm font-medium border-b-2 transition-all -mb-px ${tab === 'members' ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-white'}`}
          >
            <Users className="w-4 h-4" /> A'zolar
          </button>
          <button
            onClick={() => { setTab('add'); setAddMsg(''); setChecked(new Set()); setEmpPage(0); setEmpSearch('') }}
            className={`flex items-center gap-1.5 px-5 py-3 text-sm font-medium border-b-2 transition-all -mb-px ${tab === 'add' ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-white'}`}
          >
            <UserPlus className="w-4 h-4" /> Hodim qo'shish
          </button>
        </div>

        {/* ── ADD TAB ── */}
        {tab === 'add' && (
          <div className="space-y-4">
            {/* Search + add button */}
            <div className="flex gap-3">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
                <input
                  className="input pl-10"
                  placeholder="Ism yoki ID bo'yicha qidirish..."
                  value={empSearch}
                  onChange={e => { setEmpSearch(e.target.value); setEmpPage(0); setChecked(new Set()) }}
                />
              </div>
              <button
                onClick={addSelected}
                disabled={checked.size === 0 || adding}
                className="btn-primary gap-2 shrink-0"
              >
                <UserPlus className="w-4 h-4" />
                {adding ? "Qo'shilmoqda..." : `Qo'shish${checked.size > 0 ? ` (${checked.size})` : ''}`}
              </button>
            </div>

            {addMsg && (
              <p className={`text-sm px-1 ${addMsg.startsWith('✓') ? 'text-success' : 'text-warning'}`}>
                {addMsg}
              </p>
            )}

            {/* Employee table */}
            <div className="card p-0 overflow-hidden">
              {loadingEmps ? (
                <div className="py-10 text-center text-muted text-sm">Yuklanmoqda...</div>
              ) : employees.length === 0 ? (
                <div className="py-10 text-center text-muted text-sm">Hodim topilmadi</div>
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border bg-surface-2/50">
                      <th className="py-3 px-4 w-10">
                        <input
                          type="checkbox"
                          checked={checked.size === employees.length && employees.length > 0}
                          onChange={toggleAll}
                          className="rounded"
                        />
                      </th>
                      <th className="text-left py-3 px-4 text-xs text-muted font-medium">Hodim</th>
                      <th className="text-left py-3 px-4 text-xs text-muted font-medium">Bo'lim / Lavozim</th>
                      <th className="text-left py-3 px-4 text-xs text-muted font-medium">Sifat</th>
                    </tr>
                  </thead>
                  <tbody>
                    {employees.map(emp => {
                      const isChecked = checked.has(emp.employee_id)
                      const isMember = memberIds.has(emp.employee_id)
                      return (
                        <tr
                          key={emp.employee_id}
                          onClick={() => !isMember && toggle(emp.employee_id)}
                          className={`border-b border-border/40 transition-colors ${isMember ? 'opacity-40' : isChecked ? 'bg-accent/5 cursor-pointer' : 'hover:bg-surface-2/50 cursor-pointer'}`}
                        >
                          <td className="py-3 px-4">
                            {isMember ? (
                              <div className="w-4 h-4 rounded border-2 border-success bg-success/20 flex items-center justify-center">
                                <Check className="w-2.5 h-2.5 text-success" />
                              </div>
                            ) : (
                              <div className={`w-4 h-4 rounded border-2 flex items-center justify-center transition-all ${isChecked ? 'bg-accent border-accent' : 'border-border'}`}>
                                {isChecked && <Check className="w-2.5 h-2.5 text-white" />}
                              </div>
                            )}
                          </td>
                          <td className="py-3 px-4">
                            <p className={`font-medium ${isMember ? 'text-muted' : 'text-white'}`}>{emp.name}</p>
                            <p className="text-xs text-muted font-mono">{emp.employee_id !== emp.name ? emp.employee_id : ''}</p>
                          </td>
                          <td className="py-3 px-4 text-muted text-xs">
                            {emp.department || emp.position
                              ? [emp.department, emp.position].filter(Boolean).join(' / ')
                              : '—'}
                          </td>
                          <td className="py-3 px-4">
                            <span className={`text-xs font-mono ${emp.photo_quality >= 0.7 ? 'text-success' : emp.photo_quality >= 0.4 ? 'text-warning' : 'text-danger'}`}>
                              {emp.photo_quality != null ? Math.round(emp.photo_quality * 100) + '%' : '—'}
                            </span>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              )}
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between">
                <p className="text-xs text-muted">
                  Jami {empTotal} ta hodim, {empPage + 1}/{totalPages} sahifa
                </p>
                <div className="flex gap-2">
                  <button
                    onClick={() => setEmpPage(p => Math.max(0, p - 1))}
                    disabled={empPage === 0}
                    className="btn-ghost px-3 py-1.5 text-xs disabled:opacity-40"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setEmpPage(p => Math.min(totalPages - 1, p + 1))}
                    disabled={empPage >= totalPages - 1}
                    className="btn-ghost px-3 py-1.5 text-xs disabled:opacity-40"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ── MEMBERS TAB ── */}
        {tab === 'members' && (
          <div className="card p-0 overflow-hidden">
            {loadingMembers ? (
              <div className="py-10 text-center text-muted text-sm">Yuklanmoqda...</div>
            ) : members.length === 0 ? (
              <div className="py-10 text-center">
                <Users className="w-8 h-8 text-muted mx-auto mb-2" />
                <p className="text-muted text-sm">Hali hodim qo'shilmagan</p>
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-surface-2/50">
                    <th className="text-left py-3 px-4 text-xs text-muted font-medium w-10">#</th>
                    <th className="text-left py-3 px-4 text-xs text-muted font-medium">Hodim</th>
                    <th className="text-left py-3 px-4 text-xs text-muted font-medium">Qo'shilgan</th>
                    <th className="py-3 px-4 w-10"></th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((m, i) => {
                    const meta = m.metadata || {}
                    return (
                      <tr key={m.person_id} className="border-b border-border/40 hover:bg-surface-2/30">
                        <td className="py-3 px-4 text-xs text-muted font-mono">{i + 1}</td>
                        <td className="py-3 px-4">
                          <p className="text-white font-medium">{meta.name || m.person_id}</p>
                          <p className="text-xs text-muted font-mono">
                            {meta.name && meta.name !== m.person_id ? m.person_id : ''}
                          </p>
                        </td>
                        <td className="py-3 px-4 text-xs text-muted">
                          {new Date(m.created_at).toLocaleDateString('uz-UZ')}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            onClick={() => removeMember(m.person_id)}
                            className="text-muted hover:text-danger transition-colors"
                          >
                            <X className="w-4 h-4" />
                          </button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            )}
          </div>
        )}
      </div>
    )
  }

  // ════════════════════════════════════════════════════════════
  // LIST VIEW
  // ════════════════════════════════════════════════════════════
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Bo'limlar</h1>
          <p className="text-muted text-sm mt-1">{divs.length} ta bo'lim</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary gap-2">
          <Plus className="w-4 h-4" /> Yangi Bo'lim
        </button>
      </div>

      {/* Create modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
          <div className="card w-full max-w-sm">
            <h2 className="font-semibold text-white mb-4">Yangi Bo'lim</h2>
            <input
              className="input"
              placeholder="Bo'lim nomi"
              autoFocus
              value={newName}
              onChange={e => setNewName(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && createDiv()}
            />
            <p className="text-xs text-muted mt-1.5">
              Slug: <span className="text-accent font-mono">{autoSlug(newName) || '...'}</span>
            </p>
            <div className="flex gap-3 mt-4">
              <button
                onClick={createDiv}
                disabled={creating || !newName.trim()}
                className="btn-primary flex-1 justify-center"
              >
                {creating ? 'Yaratilmoqda...' : 'Yaratish'}
              </button>
              <button
                onClick={() => { setShowCreate(false); setNewName('') }}
                className="btn-ghost flex-1 justify-center"
              >
                Bekor
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Divisions list */}
      {loadingList ? (
        <div className="py-12 text-center text-muted">Yuklanmoqda...</div>
      ) : divs.length === 0 ? (
        <div className="card py-12 text-center">
          <Building2 className="w-10 h-10 text-muted mx-auto mb-3" />
          <p className="text-white font-medium">Bo'limlar yo'q</p>
          <p className="text-muted text-sm mt-1">Birinchi bo'limni yarating</p>
        </div>
      ) : (
        <div className="grid gap-3">
          {divs.map(div => (
            <div
              key={div.slug}
              className="card flex items-center gap-4 cursor-pointer hover:border-accent/50 transition-colors"
              onClick={() => openDetail(div)}
            >
              <div className="w-10 h-10 rounded-xl bg-accent/10 flex items-center justify-center shrink-0">
                <Building2 className="w-5 h-5 text-accent" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-white font-medium">{div.name}</p>
                <p className="text-xs text-muted font-mono">{div.slug}</p>
              </div>
              <span className="badge-indigo gap-1 shrink-0">
                <Users className="w-3 h-3" /> {div.member_count}
              </span>
              <button
                onClick={e => { e.stopPropagation(); deleteDiv(div.slug) }}
                className="text-muted hover:text-danger transition-colors p-1 shrink-0"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
