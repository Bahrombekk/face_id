import React from 'react'
import { Plus, ChevronDown, Building2, Users, X } from 'lucide-react'
import type { Division } from './types'

interface Props {
  projDivisions: Division[]
  loadingDivs: boolean
  showDivPicker: boolean
  setShowDivPicker: React.Dispatch<React.SetStateAction<boolean>>
  availableDivisions: Division[]
  attachDivision: (slug: string) => void
  detachDivision: (slug: string) => void
}

export default function ProjectDivisionsTab({
  projDivisions, loadingDivs, showDivPicker, setShowDivPicker,
  availableDivisions, attachDivision, detachDivision,
}: Props) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted">{projDivisions.length} ta bo'lim biriktirilgan</p>
        <div className="relative">
          <button onClick={() => setShowDivPicker(p => !p)} disabled={availableDivisions.length === 0}
            className="btn-primary gap-2 text-sm disabled:opacity-50">
            <Plus className="w-4 h-4" /> Bo'lim biriktirish
            <ChevronDown className="w-3 h-3" />
          </button>
          {showDivPicker && availableDivisions.length > 0 && (
            <div className="absolute right-0 top-full mt-1 bg-surface-1 border border-border rounded-xl shadow-xl z-20 w-64 overflow-hidden">
              {availableDivisions.map(d => (
                <button key={d.slug} onClick={() => attachDivision(d.slug)}
                  className="w-full flex items-center gap-3 px-4 py-3 hover:bg-surface-2 transition-colors text-left border-b border-border/40 last:border-0">
                  <Building2 className="w-4 h-4 text-accent shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-white text-sm font-medium truncate">{d.name}</p>
                    <p className="text-xs text-muted">{d.member_count} ta a'zo</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {loadingDivs ? (
        <div className="py-10 text-center text-muted text-sm">Yuklanmoqda...</div>
      ) : projDivisions.length === 0 ? (
        <div className="card py-12 text-center">
          <Building2 className="w-10 h-10 text-muted mx-auto mb-3" />
          <p className="text-white font-medium">Bo'lim biriktirilmagan</p>
          <p className="text-muted text-sm mt-1">Yuqoridagi tugma orqali bo'lim biriktiring</p>
        </div>
      ) : (
        <div className="space-y-2">
          {projDivisions.map(div => (
            <div key={div.slug} className="card flex items-center gap-4">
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
              <button onClick={() => detachDivision(div.slug)}
                className="text-muted hover:text-danger transition-colors p-1 shrink-0" title="Ajratish">
                <X className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
