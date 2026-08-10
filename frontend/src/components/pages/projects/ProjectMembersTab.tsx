import React from 'react'
import {
  Users, Building2, UserPlus, Search, Loader2, X, Check,
} from 'lucide-react'
import type { Member } from './types'

interface Props {
  members: Member[]
  loadingMembers: boolean
  membersLoadMs: number | null
  memberSubTab: 'division' | 'direct'
  setMemberSubTab: (tab: 'division' | 'direct') => void
  openEmpPicker: () => void
  removeDirectMember: (personId: string) => void
  // Employee picker
  showEmpPicker: boolean
  setShowEmpPicker: (v: boolean) => void
  allEmployees: { employee_id: string; name: string | null; photo_b64: string | null }[]
  empSearch: string
  setEmpSearch: (v: string) => void
  selectedEmps: Set<string>
  addingMembers: boolean
  toggleEmp: (id: string) => void
  addDirectMembers: () => void
  pickerRef: React.RefObject<HTMLDivElement>
}

export default function ProjectMembersTab({
  members, loadingMembers, membersLoadMs, memberSubTab, setMemberSubTab,
  openEmpPicker, removeDirectMember,
  showEmpPicker, setShowEmpPicker, allEmployees, empSearch, setEmpSearch,
  selectedEmps, addingMembers, toggleEmp, addDirectMembers, pickerRef,
}: Props) {
  const divMembers    = members.filter(m => m.source === 'division')
  const directMembers = members.filter(m => m.source === 'direct')

  // Mavjud a'zolar IDlari (picker da filtr uchun)
  const existingIds = new Set(members.map(m => m.person_id))

  // Picker uchun filtrlangan hodimlar
  const filteredEmps = allEmployees.filter(e => {
    if (existingIds.has(e.employee_id)) return false
    if (!empSearch) return true
    const q = empSearch.toLowerCase()
    return e.employee_id.toLowerCase().includes(q) || (e.name ?? '').toLowerCase().includes(q)
  })

  const MemberTable = ({ rows, emptyMsg }: { rows: Member[], emptyMsg: string }) =>
    rows.length === 0 ? (
      <div className="py-10 text-center px-6">
        <Users className="w-8 h-8 text-muted/30 mx-auto mb-2" />
        <p className="text-muted text-sm">{emptyMsg}</p>
      </div>
    ) : (
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-surface-2/50">
            <th className="text-left py-3 px-4 text-xs text-muted font-medium w-10">#</th>
            <th className="text-left py-3 px-4 text-xs text-muted font-medium">Hodim</th>
            <th className="text-left py-3 px-4 text-xs text-muted font-medium">
              {memberSubTab === 'division' ? "Bo'lim" : "Manba"}
            </th>
            <th className="text-left py-3 px-4 text-xs text-muted font-medium">Qo'shilgan</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m, i) => {
            const meta = m.metadata || {}
            const displayName = meta.name || meta.full_name || m.person_id
            const subId = (meta.name || meta.full_name) ? m.person_id : null
            return (
              <tr key={m.person_id} className="border-b border-border/40 hover:bg-surface-2/30">
                <td className="py-3 px-4 text-xs text-muted font-mono">{i + 1}</td>
                <td className="py-3 px-4">
                  <div className="flex items-center gap-2">
                    <div className="w-7 h-7 rounded-lg bg-accent/10 flex items-center justify-center text-accent text-xs font-bold shrink-0">
                      {displayName[0]?.toUpperCase() ?? '?'}
                    </div>
                    <div>
                      <p className="text-white text-sm font-medium">{displayName}</p>
                      {subId && <p className="text-xs text-muted font-mono">{subId}</p>}
                    </div>
                  </div>
                </td>
                <td className="py-3 px-4">
                  {m.division_name
                    ? <span className="badge badge-indigo">{m.division_name}</span>
                    : <span className="text-xs text-muted italic">Swagger / to'g'ridan</span>
                  }
                </td>
                <td className="py-3 px-4 text-xs text-muted">
                  {new Date(m.created_at).toLocaleDateString('uz-UZ')}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    )

  return (
    <div className="card p-0 overflow-hidden">
      {/* Sub-tab bar */}
      <div className="flex items-center justify-between px-4 pt-3 pb-0 border-b border-border bg-surface-2/20">
        <div className="flex gap-1">
          <button
            onClick={() => setMemberSubTab('division')}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg border-b-2 -mb-px transition-all ${
              memberSubTab === 'division' ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-white'
            }`}
          >
            <Building2 className="w-3.5 h-3.5 inline mr-1.5" />
            Bo'lim orqali
            <span className="ml-1.5 text-xs bg-surface-3 px-1.5 py-0.5 rounded-full">{divMembers.length}</span>
          </button>
          <button
            onClick={() => setMemberSubTab('direct')}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg border-b-2 -mb-px transition-all ${
              memberSubTab === 'direct' ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-white'
            }`}
          >
            <Users className="w-3.5 h-3.5 inline mr-1.5" />
            To'g'ridan
            <span className="ml-1.5 text-xs bg-surface-3 px-1.5 py-0.5 rounded-full">{directMembers.length}</span>
          </button>
        </div>
        <div className="flex items-center gap-2 mb-1">
          {membersLoadMs !== null && (
            <span className={`text-xs font-mono px-2 py-0.5 rounded-full ${
              membersLoadMs < 100 ? 'bg-green-500/10 text-green-400' :
              membersLoadMs < 500 ? 'bg-yellow-500/10 text-yellow-400' :
                                   'bg-red-500/10 text-red-400'
            }`}>{'\u23F1'} {membersLoadMs} ms</span>
          )}
          {memberSubTab === 'direct' && (
            <button onClick={openEmpPicker} className="btn-primary gap-1.5 text-xs py-1.5 px-3">
              <UserPlus className="w-3.5 h-3.5" /> Hodim biriktirish
            </button>
          )}
        </div>
      </div>

      {loadingMembers ? (
        <div className="py-10 text-center text-muted text-sm flex flex-col items-center gap-2">
          <div className="w-5 h-5 border-2 border-accent border-t-transparent rounded-full animate-spin" />
          <span>Yuklanmoqda...</span>
        </div>
      ) : memberSubTab === 'division' ? (
        <MemberTable rows={divMembers} emptyMsg="Bo'lim orqali biriktirilgan a'zo yo'q" />
      ) : (
        /* To'g'ridan tab — remove tugmasi bilan */
        directMembers.length === 0 ? (
          <div className="py-10 text-center px-6">
            <Users className="w-8 h-8 text-muted/30 mx-auto mb-2" />
            <p className="text-muted text-sm">To'g'ridan biriktirilgan a'zo yo'q</p>
            <button onClick={openEmpPicker} className="btn-primary gap-1.5 text-xs py-1.5 px-4 mt-3 mx-auto">
              <UserPlus className="w-3.5 h-3.5" /> Hodim biriktirish
            </button>
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-surface-2/50">
                <th className="text-left py-3 px-4 text-xs text-muted font-medium w-10">#</th>
                <th className="text-left py-3 px-4 text-xs text-muted font-medium">Hodim</th>
                <th className="text-left py-3 px-4 text-xs text-muted font-medium">Qo'shilgan</th>
                <th className="w-10" />
              </tr>
            </thead>
            <tbody>
              {directMembers.map((m, i) => {
                const meta = m.metadata || {}
                const displayName = meta.name || meta.full_name || m.person_id
                const subId = (meta.name || meta.full_name) ? m.person_id : null
                return (
                  <tr key={m.person_id} className="border-b border-border/40 hover:bg-surface-2/30 group">
                    <td className="py-3 px-4 text-xs text-muted font-mono">{i + 1}</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <div className="w-7 h-7 rounded-lg bg-accent/10 flex items-center justify-center text-accent text-xs font-bold shrink-0">
                          {displayName[0]?.toUpperCase() ?? '?'}
                        </div>
                        <div>
                          <p className="text-white text-sm font-medium">{displayName}</p>
                          {subId && <p className="text-xs text-muted font-mono">{subId}</p>}
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-xs text-muted">
                      {new Date(m.created_at).toLocaleDateString('uz-UZ')}
                    </td>
                    <td className="py-3 px-4">
                      <button
                        onClick={() => removeDirectMember(m.person_id)}
                        className="opacity-0 group-hover:opacity-100 transition-opacity text-muted hover:text-danger p-1"
                        title="Loyihadan chiqarish"
                      >
                        <X className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )
      )}

      {/* ── Hodim tanlash modal ── */}
      {showEmpPicker && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/60" onClick={() => setShowEmpPicker(false)} />
          <div ref={pickerRef} className="relative bg-surface-1 border border-border rounded-2xl shadow-2xl w-full max-w-md flex flex-col max-h-[80vh]">
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-border shrink-0">
              <p className="text-white font-semibold text-sm">Hodim biriktirish</p>
              <button onClick={() => setShowEmpPicker(false)} className="text-muted hover:text-white">
                <X className="w-4 h-4" />
              </button>
            </div>
            {/* Search */}
            <div className="px-4 py-2 border-b border-border shrink-0">
              <div className="flex items-center gap-2 bg-surface-2 rounded-xl px-3 py-2 border border-border">
                <Search className="w-4 h-4 text-muted shrink-0" />
                <input
                  className="bg-transparent text-sm text-white placeholder-muted flex-1 outline-none"
                  placeholder="Ism yoki ID qidirish..."
                  value={empSearch}
                  onChange={e => setEmpSearch(e.target.value)}
                  autoFocus
                />
              </div>
            </div>
            {/* List */}
            <div className="overflow-y-auto flex-1 p-2">
              {allEmployees.length === 0 ? (
                <div className="py-8 text-center text-muted text-sm flex flex-col items-center gap-2">
                  <Loader2 className="w-5 h-5 animate-spin" /> Yuklanmoqda...
                </div>
              ) : filteredEmps.length === 0 ? (
                <div className="py-8 text-center text-muted text-sm">Hodim topilmadi</div>
              ) : (
                filteredEmps.map(emp => {
                  const checked = selectedEmps.has(emp.employee_id)
                  return (
                    <button
                      key={emp.employee_id}
                      onClick={() => toggleEmp(emp.employee_id)}
                      className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl transition-colors text-left ${
                        checked ? 'bg-accent/15 border border-accent/30' : 'hover:bg-surface-2 border border-transparent'
                      }`}
                    >
                      {emp.photo_b64 ? (
                        <img src={emp.photo_b64} className="w-8 h-8 rounded-lg object-cover shrink-0 border border-border" />
                      ) : (
                        <div className="w-8 h-8 rounded-lg bg-surface-3 flex items-center justify-center text-muted text-xs font-bold shrink-0">
                          {(emp.name ?? emp.employee_id)[0]?.toUpperCase()}
                        </div>
                      )}
                      <div className="flex-1 min-w-0">
                        <p className="text-white text-sm font-medium truncate">{emp.name ?? emp.employee_id}</p>
                        {emp.name && <p className="text-xs text-muted font-mono truncate">{emp.employee_id}</p>}
                      </div>
                      <div className={`w-5 h-5 rounded-md border-2 flex items-center justify-center shrink-0 ${
                        checked ? 'bg-accent border-accent' : 'border-border'
                      }`}>
                        {checked && <Check className="w-3 h-3 text-white" />}
                      </div>
                    </button>
                  )
                })
              )}
            </div>
            {/* Footer */}
            <div className="px-4 py-3 border-t border-border shrink-0 flex items-center justify-between gap-3">
              <span className="text-xs text-muted">{selectedEmps.size} ta tanlandi</span>
              <div className="flex gap-2">
                <button onClick={() => setShowEmpPicker(false)} className="btn-secondary text-xs py-1.5 px-4">
                  Bekor
                </button>
                <button
                  onClick={addDirectMembers}
                  disabled={selectedEmps.size === 0 || addingMembers}
                  className="btn-primary text-xs py-1.5 px-4 disabled:opacity-40"
                >
                  {addingMembers
                    ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Qo'shilmoqda...</>
                    : <><UserPlus className="w-3.5 h-3.5" /> Biriktirish</>
                  }
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
