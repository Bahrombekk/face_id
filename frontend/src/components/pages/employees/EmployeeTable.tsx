import {
  Search, AlertTriangle, UserX, X, Trash2,
  Users, Code2, RotateCcw, UserPlus, FileJson, CheckCircle2,
} from 'lucide-react'
import { Employee, fmtDate, PAGE_SIZE } from './types'

// ── Quality badge (shared) ──

export function QualityBadge({ q, noPhoto }: { q: number | null; noPhoto: boolean }) {
  if (noPhoto) return (
    <span className="flex items-center gap-1 text-xs text-gray-500">
      <UserX className="w-3.5 h-3.5" /> Rasm yo'q
    </span>
  )
  if (q === null) return null
  if (q >= 0.65) return (
    <span className="flex items-center gap-1 text-xs text-success">
      <CheckCircle2 className="w-3.5 h-3.5" /> {(q * 100).toFixed(0)}%
    </span>
  )
  return (
    <span className="flex items-center gap-1 text-xs text-warning font-medium">
      <AlertTriangle className="w-3.5 h-3.5" /> {(q * 100).toFixed(0)}% past
    </span>
  )
}

// ── Props ──

interface EmployeeTableProps {
  employees: Employee[]
  total: number
  allTotal: number
  lowTotal: number
  noPhotoTotal: number
  viaApiTotal: number
  page: number
  loading: boolean
  activeTab: 'all' | 'low' | 'no_photo' | 'via_api'
  searchInput: string
  deleting: string | null
  reindexing: boolean
  reindexMsg: string
  clearingAll: boolean
  onSetPage: (p: number) => void
  onSetActiveTab: (tab: 'all' | 'low' | 'no_photo' | 'via_api') => void
  onSetSearchInput: (v: string) => void
  onSearch: (q: string, pg: number, tab?: 'all' | 'low' | 'no_photo' | 'via_api') => void
  onOpenDetail: (emp: Employee) => void
  onDeleteEmp: (emp: Employee) => void
  onReindexQuality: () => void
  onClearAll: () => void
  onOpenAddModal: () => void
  onOpenImport: () => void
  onDismissReindexMsg: () => void
  search: string
}

export default function EmployeeTable({
  employees, total, allTotal, lowTotal, noPhotoTotal, viaApiTotal,
  page, loading, activeTab, searchInput, deleting,
  reindexing, reindexMsg, clearingAll,
  onSetPage, onSetActiveTab, onSetSearchInput, onSearch,
  onOpenDetail, onDeleteEmp, onReindexQuality, onClearAll,
  onOpenAddModal, onOpenImport, onDismissReindexMsg, search,
}: EmployeeTableProps) {
  const displayed = employees

  return (
    <>
      {/* ── Header ── */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Hodimlar</h1>
          <p className="text-muted text-sm mt-1">Jami: {total} ta hodim</p>
        </div>
        <div className="flex gap-2 flex-wrap justify-end">
          {total > 0 && (
            <button onClick={onReindexQuality} disabled={reindexing}
              className="btn-ghost gap-2 text-sm">
              <RotateCcw className={`w-4 h-4 ${reindexing ? 'animate-spin' : ''}`} />
              {reindexing ? 'Baholanmoqda...' : 'Sifatni qayta baholash'}
            </button>
          )}
          {total > 0 && (
            <button onClick={onClearAll} disabled={clearingAll}
              className="btn-ghost gap-2 text-sm text-red-400 hover:text-red-300 hover:bg-red-500/10 border border-red-500/20">
              <Trash2 className="w-4 h-4" />
              {clearingAll ? 'Tozalanmoqda...' : 'Hammasini tozalash'}
            </button>
          )}
          <button onClick={onOpenAddModal} className="btn-ghost gap-2 text-sm">
            <UserPlus className="w-4 h-4" /> Hodim qo'shish
          </button>
          <button onClick={onOpenImport} className="btn-primary gap-2">
            <FileJson className="w-4 h-4" /> JSON import
          </button>
        </div>
      </div>

      {/* ── Login talab xabari ── */}
      {!localStorage.getItem('role') && (
        <div className="flex items-center gap-3 p-4 bg-warning/10 border border-warning/30 rounded-xl text-warning text-sm">
          <AlertTriangle className="w-5 h-5 shrink-0" />
          <div>
            <p className="font-medium">Tizimga kiring</p>
            <p className="text-warning/70 mt-0.5">
              Hodimlarni ko'rish uchun login qiling.
            </p>
          </div>
        </div>
      )}

      {/* ── Reindex result message ── */}
      {reindexMsg && (
        <div className="flex items-center justify-between bg-accent/10 border border-accent/30 rounded-xl px-4 py-2.5 text-sm text-accent">
          <span>{reindexMsg}</span>
          <button onClick={onDismissReindexMsg}><X className="w-4 h-4" /></button>
        </div>
      )}

      {/* ── Search ── */}
      <div className="flex gap-3">
        <div className="flex-1 relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
          <input className="input pl-9" placeholder="Ism yoki ID bo'yicha qidirish..."
            value={searchInput}
            onChange={e => { onSetSearchInput(e.target.value); onSearch(e.target.value, 0) }}
          />
        </div>
        {searchInput && (
          <button onClick={() => { onSetSearchInput(''); onSearch('', 0) }} className="btn-ghost px-3">
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* ── Tabs ── */}
      <div className="flex flex-wrap gap-1 bg-surface-2 rounded-xl p-1 w-fit">
        <button onClick={() => { onSetActiveTab('all'); onSetPage(0); onSearch(search, 0, 'all') }}
          className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${activeTab === 'all' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}>
          <Users className="w-3.5 h-3.5" /> Barcha ({allTotal.toLocaleString()})
        </button>
        <button onClick={() => { onSetActiveTab('low'); onSetPage(0); onSearch(search, 0, 'low') }}
          className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${activeTab === 'low' ? 'bg-warning text-black' : 'text-muted hover:text-white'}`}>
          <AlertTriangle className="w-3.5 h-3.5" />
          Past sifat ({lowTotal.toLocaleString()})
        </button>
        <button onClick={() => { onSetActiveTab('no_photo'); onSetPage(0); onSearch(search, 0, 'no_photo') }}
          className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${activeTab === 'no_photo' ? 'bg-danger text-white' : 'text-muted hover:text-white'}`}>
          <UserX className="w-3.5 h-3.5" />
          Rasmi yo'q ({noPhotoTotal.toLocaleString()})
        </button>
        <button onClick={() => { onSetActiveTab('via_api'); onSetPage(0); onSearch(search, 0, 'via_api') }}
          className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${activeTab === 'via_api' ? 'bg-indigo-500 text-white' : 'text-muted hover:text-white'}`}>
          <Code2 className="w-3.5 h-3.5" />
          API orqali ({viaApiTotal.toLocaleString()})
        </button>
      </div>

      {/* ── Table ── */}
      <div className="card p-0 overflow-hidden">
        {loading ? (
          <div className="py-12 text-center text-muted">Yuklanmoqda...</div>
        ) : displayed.length === 0 ? (
          <div className="py-12 text-center text-muted">
            {activeTab === 'low' ? 'Past sifatli hodimlar yo\'q' : activeTab === 'no_photo' ? 'Rasmsiz hodimlar yo\'q' : activeTab === 'via_api' ? 'API orqali qo\'shilgan hodimlar yo\'q' : 'Hodimlar topilmadi'}
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead className="border-b border-border">
              <tr className="text-xs text-muted">
                <th className="text-left px-4 py-3 w-10">#</th>
                <th className="text-left px-4 py-3">Hodim</th>
                <th className="text-left px-4 py-3">Bo'lim / Lavozim</th>
                <th className="text-left px-4 py-3">Rasm sifati</th>
                <th className="text-left px-4 py-3">Qo'shilgan</th>
                <th className="text-left px-4 py-3">Yangilangan</th>
                <th className="px-4 py-3 w-8"></th>
              </tr>
            </thead>
            <tbody>
              {displayed.map((emp, idx) => (
                <tr key={emp.employee_id}
                  className="border-b border-border/50 hover:bg-surface-2/50 transition-colors group">
                  <td className="px-4 py-3 text-xs text-muted font-mono">{idx + 1}</td>
                  <td className="px-4 py-3">
                    <button onClick={() => onOpenDetail(emp)} className="flex items-center gap-3 text-left">
                      <div className={`w-9 h-9 rounded-xl flex items-center justify-center text-sm font-bold shrink-0 ${emp.no_photo ? 'bg-surface-3 text-muted' : emp.low_quality ? 'bg-warning/10 text-warning' : 'bg-accent/10 text-accent'}`}>
                        {emp.name?.[0]?.toUpperCase() ?? '?'}
                      </div>
                      <div>
                        <p className="font-medium text-white group-hover:text-accent transition-colors">{emp.name}</p>
                        <p className="text-xs text-muted font-mono">{emp.employee_id !== emp.name ? emp.employee_id : ''}</p>
                      </div>
                    </button>
                  </td>
                  <td className="px-4 py-3">
                    {emp.project
                      ? <span className="text-xs text-indigo-400 font-mono bg-indigo-500/10 px-2 py-0.5 rounded-md">{emp.project}</span>
                      : <><p className="text-white text-sm">{emp.department || '—'}</p><p className="text-xs text-muted">{emp.position || '—'}</p></>
                    }
                  </td>
                  <td className="px-4 py-3">
                    <QualityBadge q={emp.photo_quality} noPhoto={emp.no_photo} />
                  </td>
                  <td className="px-4 py-3 text-xs text-muted font-mono">{fmtDate(emp.created_at)}</td>
                  <td className="px-4 py-3 text-xs text-muted font-mono">
                    {emp.photo_updated_at ? fmtDate(emp.photo_updated_at) : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <button onClick={() => onDeleteEmp(emp)} disabled={deleting === emp.employee_id}
                      className="opacity-0 group-hover:opacity-100 transition-opacity text-muted hover:text-danger disabled:opacity-40">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {/* Pagination */}
        {total > PAGE_SIZE && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-border">
            <span className="text-xs text-muted">
              {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, total)} / {total.toLocaleString()} ta
            </span>
            <div className="flex gap-1">
              <button
                disabled={page === 0}
                onClick={() => { const p = page - 1; onSetPage(p); onSearch(search, p) }}
                className="btn-ghost text-xs px-3 py-1.5 disabled:opacity-40"
              >
                ← Oldingi
              </button>
              {Array.from({ length: Math.min(5, Math.ceil(total / PAGE_SIZE)) }, (_, i) => {
                const totalPages = Math.ceil(total / PAGE_SIZE)
                let start = Math.max(0, Math.min(page - 2, totalPages - 5))
                return start + i
              }).map(p => (
                <button
                  key={p}
                  onClick={() => { onSetPage(p); onSearch(search, p) }}
                  className={`w-8 h-8 rounded-lg text-xs font-medium transition-colors ${p === page ? 'bg-accent text-white' : 'text-muted hover:bg-surface-3 hover:text-white'}`}
                >
                  {p + 1}
                </button>
              ))}
              <button
                disabled={(page + 1) * PAGE_SIZE >= total}
                onClick={() => { const p = page + 1; onSetPage(p); onSearch(search, p) }}
                className="btn-ghost text-xs px-3 py-1.5 disabled:opacity-40"
              >
                Keyingi →
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  )
}
