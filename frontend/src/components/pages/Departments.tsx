import { useEffect, useState } from 'react'
import {
  Plus, ChevronDown, ChevronRight, Trash2, UserPlus,
  Users, FolderTree, Building2, Search, X, Check,
} from 'lucide-react'
import api from '../../api/client'
import axios from 'axios'

interface Dept { id: string; name: string; slug: string; created_at: string; member_count: number }
interface Member { person_id: string; metadata: any; created_at: string }

export default function Departments() {
  const [depts, setDepts] = useState<Dept[]>([])
  const [expanded, setExpanded] = useState<string | null>(null)
  const [members, setMembers] = useState<Record<string, Member[]>>({})
  const [loading, setLoading] = useState(true)

  // Create
  const [showCreate, setShowCreate] = useState(false)
  const [newDept, setNewDept] = useState({ name: '', slug: '' })
  const [creating, setCreating] = useState(false)

  // Add member panel
  const [addingTo, setAddingTo] = useState<string | null>(null)
  const [addMode, setAddMode] = useState<'division' | 'user'>('division')
  const [addMsg, setAddMsg] = useState('')
  const [adding, setAdding] = useState(false)

  // Division mode
  const [divisions, setDivisions] = useState<Dept[]>([])
  const [selDivision, setSelDivision] = useState('')

  // User mode
  const [empSearch, setEmpSearch] = useState('')
  const [empResults, setEmpResults] = useState<any[]>([])
  const [searching, setSearching] = useState(false)

  const autoSlug = (name: string) => {
    const map: Record<string, string> = {
      'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'j','з':'z','и':'i',
      'й':'y','к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t',
      'у':'u','ф':'f','х':'x','ц':'ts','ч':'ch','ш':'sh','щ':'sh','ъ':'','ы':'i','ь':'',
      'э':'e','ю':'yu','я':'ya','ў':'o','қ':'q','ғ':'g','ҳ':'h',
    }
    const t = name.toLowerCase().split('').map(c => map[c] ?? c).join('')
    return t.replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'loyiha-' + Date.now().toString(36)
  }

  const loadDepts = async () => {
    try {
      const { data } = await api.get(`/departments`)
      setDepts(data)
    } catch {}
    setLoading(false)
  }

  const loadMembers = async (slug: string) => {
    try {
      const { data } = await api.get(`/departments/${slug}/members`)
      setMembers(m => ({ ...m, [slug]: data }))
    } catch {}
  }

  // Load Bo'limlar list for division picker
  const loadDivisions = async () => {
    try {
      const { data } = await api.get(`/departments`)
      setDivisions(data)
    } catch {}
  }

  useEffect(() => { loadDepts() }, [])

  const toggleExpand = async (slug: string) => {
    if (expanded === slug) { setExpanded(null); return }
    setExpanded(slug)
    if (!members[slug]) await loadMembers(slug)
  }

  const createDept = async () => {
    if (!newDept.name || !newDept.slug) return
    setCreating(true)
    try {
      await api.post(`/departments`, newDept)
      setNewDept({ name: '', slug: '' })
      setShowCreate(false)
      await loadDepts()
    } catch (e: any) {
      alert(e.response?.data?.detail ?? 'Xato')
    }
    setCreating(false)
  }

  const deleteDept = async (slug: string) => {
    if (!confirm('Loyihani o\'chirasizmi?')) return
    try {
      await api.delete(`/departments/${slug}`)
      await loadDepts()
      if (expanded === slug) setExpanded(null)
    } catch {}
  }

  const removeMember = async (slug: string, personId: string) => {
    try {
      await api.delete(`/departments/${slug}/members/${personId}`)
      await loadMembers(slug)
      await loadDepts()
    } catch {}
  }

  const openAdd = async (slug: string) => {
    setAddingTo(slug)
    setAddMode('division')
    setAddMsg('')
    setSelDivision('')
    setEmpSearch('')
    setEmpResults([])
    await loadDivisions()
  }

  // Add whole division's members to this loyiha
  const addDivision = async (loyihaSlug: string) => {
    if (!selDivision) return
    setAdding(true)
    setAddMsg('')
    try {
      // Get members of selected division
      const { data: divMembers } = await api.get(`/departments/${selDivision}/members`)
      if (!divMembers.length) { setAddMsg('Bo\'limda hodim yo\'q'); setAdding(false); return }
      const ids = divMembers.map((m: Member) => m.person_id)
      const { data } = await api.post(`/departments/${loyihaSlug}/members`, { person_ids: ids })
      setAddMsg(`✓ ${data.added} ta hodim qo'shildi${data.not_found?.length ? `, ${data.not_found.length} ta topilmadi` : ''}`)
      await loadMembers(loyihaSlug)
      await loadDepts()
    } catch (e: any) {
      setAddMsg(e.response?.data?.detail ?? 'Xato')
    }
    setAdding(false)
  }

  // Search employees
  const searchEmps = async (q: string) => {
    setEmpSearch(q)
    if (!q.trim()) { setEmpResults([]); return }
    setSearching(true)
    try {
      const { data } = await axios.get('/api/employees', {
        params: { search: q, limit: 10 }, withCredentials: true
      })
      setEmpResults(data.items)
    } catch {}
    setSearching(false)
  }

  // Add single user
  const addUser = async (loyihaSlug: string, empId: string) => {
    if (!empId.trim()) return
    setAdding(true)
    try {
      const { data } = await api.post(`/departments/${loyihaSlug}/members`, {
        person_ids: [empId.trim()]
      })
      if (data.not_found?.length) {
        setAddMsg(`Topilmadi: ${data.not_found.join(', ')}`)
      } else {
        setAddMsg('✓ Qo\'shildi')
        setEmpSearch('')
        setEmpResults([])
        await loadMembers(loyihaSlug)
        await loadDepts()
        setTimeout(() => setAddMsg(''), 2000)
      }
    } catch (e: any) {
      setAddMsg(e.response?.data?.detail ?? 'Xato')
    }
    setAdding(false)
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Loyihalar</h1>
          <p className="text-muted text-sm mt-1">{depts.length} ta loyiha</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary gap-2">
          <Plus className="w-4 h-4" /> Yangi Loyiha
        </button>
      </div>

      {/* Create modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
          <div className="card w-full max-w-md">
            <h2 className="font-semibold text-white mb-4">Yangi Loyiha</h2>
            <div className="space-y-3">
              <div>
                <label className="block text-xs text-muted mb-1.5">Nomi</label>
                <input className="input" placeholder="Loyiha nomi" autoFocus value={newDept.name}
                  onChange={e => setNewDept(d => ({ ...d, name: e.target.value, slug: autoSlug(e.target.value) }))} />
              </div>
              <div>
                <label className="block text-xs text-muted mb-1.5">Slug</label>
                <input className="input" placeholder="loyiha-slug" value={newDept.slug}
                  onChange={e => setNewDept(d => ({ ...d, slug: e.target.value }))} />
              </div>
            </div>
            <div className="flex gap-3 mt-4">
              <button onClick={createDept} disabled={creating} className="btn-primary flex-1 justify-center">
                {creating ? 'Yaratilmoqda...' : 'Yaratish'}
              </button>
              <button onClick={() => setShowCreate(false)} className="btn-ghost flex-1 justify-center">Bekor</button>
            </div>
          </div>
        </div>
      )}

      {/* List */}
      {loading ? (
        <div className="text-center py-12 text-muted">Yuklanmoqda...</div>
      ) : depts.length === 0 ? (
        <div className="card text-center py-12">
          <FolderTree className="w-10 h-10 text-muted mx-auto mb-3" />
          <p className="text-white font-medium">Loyihalar yo'q</p>
          <p className="text-muted text-sm mt-1">Birinchi loyihani yarating</p>
        </div>
      ) : (
        <div className="space-y-3">
          {depts.map(dept => (
            <div key={dept.slug} className="card p-0 overflow-hidden">
              {/* Header */}
              <div className="flex items-center gap-3 p-4">
                <button className="flex items-center gap-3 flex-1 text-left hover:opacity-80 transition-opacity"
                  onClick={() => toggleExpand(dept.slug)}>
                  <div className="w-9 h-9 rounded-xl bg-accent/10 flex items-center justify-center text-accent shrink-0">
                    <FolderTree className="w-4 h-4" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-white font-medium">{dept.name}</p>
                    <p className="text-muted text-xs font-mono">{dept.slug}</p>
                  </div>
                  <span className="badge-indigo gap-1 shrink-0">
                    <Users className="w-3 h-3" />{dept.member_count}
                  </span>
                  {expanded === dept.slug
                    ? <ChevronDown className="w-4 h-4 text-muted shrink-0" />
                    : <ChevronRight className="w-4 h-4 text-muted shrink-0" />
                  }
                </button>
                <button onClick={e => { e.stopPropagation(); deleteDept(dept.slug) }}
                  className="text-muted hover:text-danger transition-colors p-1 shrink-0">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>

              {/* Expanded */}
              {expanded === dept.slug && (
                <div className="border-t border-border p-4 space-y-4">

                  {/* Add panel */}
                  {addingTo === dept.slug ? (
                    <div className="bg-surface-2 rounded-xl p-4 space-y-3">
                      {/* Mode tabs */}
                      <div className="flex gap-1 bg-surface-3 rounded-lg p-0.5 w-fit">
                        <button onClick={() => { setAddMode('division'); setAddMsg('') }}
                          className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium transition-all ${addMode === 'division' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}>
                          <Building2 className="w-3 h-3" /> Bo'lim biriktirish
                        </button>
                        <button onClick={() => { setAddMode('user'); setAddMsg('') }}
                          className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium transition-all ${addMode === 'user' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}>
                          <UserPlus className="w-3 h-3" /> Hodim qo'shish
                        </button>
                      </div>

                      {addMode === 'division' ? (
                        <div className="space-y-2">
                          <label className="text-xs text-muted">Bo'lim tanlang</label>
                          <select className="input text-sm" value={selDivision}
                            onChange={e => setSelDivision(e.target.value)}>
                            <option value="">— Bo'lim tanlang —</option>
                            {divisions.filter(d => d.slug !== dept.slug).map(d => (
                              <option key={d.slug} value={d.slug}>
                                {d.name} ({d.member_count} ta hodim)
                              </option>
                            ))}
                          </select>
                          <button onClick={() => addDivision(dept.slug)}
                            disabled={adding || !selDivision}
                            className="btn-primary text-sm gap-2 w-full justify-center">
                            <Building2 className="w-3.5 h-3.5" />
                            {adding ? 'Qo\'shilmoqda...' : 'Bo\'lim hodimlarini qo\'shish'}
                          </button>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          <div className="relative">
                            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted" />
                            <input className="input pl-8 text-sm" placeholder="Ism yoki ID bo'yicha qidirish..."
                              value={empSearch} onChange={e => searchEmps(e.target.value)} autoFocus />
                          </div>
                          {empResults.length > 0 && (
                            <div className="bg-surface-3 rounded-lg overflow-hidden border border-border max-h-48 overflow-y-auto">
                              {empResults.map(emp => (
                                <button key={emp.employee_id}
                                  onClick={() => addUser(dept.slug, emp.employee_id)}
                                  disabled={adding}
                                  className="w-full flex items-center gap-3 px-3 py-2.5 hover:bg-surface-2 transition-colors text-left border-b border-border/40 last:border-0">
                                  <div className="w-7 h-7 rounded-lg bg-accent/10 flex items-center justify-center text-xs font-bold text-accent shrink-0">
                                    {emp.name?.[0]?.toUpperCase()}
                                  </div>
                                  <div className="flex-1 min-w-0">
                                    <p className="text-white text-sm font-medium truncate">{emp.name}</p>
                                    <p className="text-xs text-muted font-mono">{emp.employee_id !== emp.name ? emp.employee_id : ''}</p>
                                  </div>
                                  <UserPlus className="w-3.5 h-3.5 text-muted shrink-0" />
                                </button>
                              ))}
                            </div>
                          )}
                          {searching && <p className="text-xs text-muted">Qidirilmoqda...</p>}
                        </div>
                      )}

                      {addMsg && (
                        <p className={`text-xs ${addMsg.startsWith('✓') ? 'text-success' : 'text-warning'}`}>
                          {addMsg}
                        </p>
                      )}
                      <button onClick={() => { setAddingTo(null); setAddMsg(''); setEmpSearch(''); setEmpResults([]) }}
                        className="text-xs text-muted hover:text-white">Yopish</button>
                    </div>
                  ) : (
                    <button onClick={() => openAdd(dept.slug)} className="btn-ghost text-sm gap-1.5">
                      <UserPlus className="w-4 h-4" /> A'zo qo'shish
                    </button>
                  )}

                  {/* Members */}
                  {!members[dept.slug] ? (
                    <p className="text-muted text-sm">Yuklanmoqda...</p>
                  ) : members[dept.slug].length === 0 ? (
                    <p className="text-muted text-sm">A'zo yo'q</p>
                  ) : (
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-muted text-xs border-b border-border">
                          <th className="text-left py-2 pr-3">#</th>
                          <th className="text-left py-2 pr-3">Hodim</th>
                          <th className="text-left py-2 pr-3">Qo'shilgan</th>
                          <th className="text-right py-2"></th>
                        </tr>
                      </thead>
                      <tbody>
                        {members[dept.slug].map((m, i) => {
                          const meta = m.metadata || {}
                          return (
                            <tr key={m.person_id} className="border-b border-border/40 hover:bg-surface-2/30">
                              <td className="py-2.5 pr-3 text-xs text-muted font-mono">{i + 1}</td>
                              <td className="py-2.5 pr-3">
                                <p className="text-white font-medium">{meta.name || m.person_id}</p>
                                <p className="text-xs text-muted font-mono">
                                  {meta.name && meta.name !== m.person_id ? m.person_id : ''}
                                </p>
                              </td>
                              <td className="py-2.5 pr-3 text-xs text-muted">
                                {new Date(m.created_at).toLocaleDateString('uz-UZ')}
                              </td>
                              <td className="py-2.5 text-right">
                                <button onClick={() => removeMember(dept.slug, m.person_id)}
                                  className="text-muted hover:text-danger transition-colors">
                                  <X className="w-3.5 h-3.5" />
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
          ))}
        </div>
      )}
    </div>
  )
}
