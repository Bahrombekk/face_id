import React from 'react'
import {
  X, RefreshCw, Trash2, Camera, Clock,
  ChevronLeft, ChevronRight, UserX,
} from 'lucide-react'
import { EmployeeDetail, Employee, fmtTime } from './types'
import { QualityBadge } from './EmployeeTable'

interface EmployeeDetailPanelProps {
  selected: EmployeeDetail | null
  loadingDetail: boolean
  photoIdx: number
  updatingPhoto: boolean
  updateMsg: string
  photoFileRef: React.RefObject<HTMLInputElement>
  onSetPhotoIdx: (fn: (i: number) => number) => void
  onSetSelected: (v: EmployeeDetail | null) => void
  onHandleUpdatePhotoFile: (file: File) => void
  onDeleteEmp: (emp: Employee) => void
}

export default function EmployeeDetailPanel({
  selected, loadingDetail, photoIdx, updatingPhoto, updateMsg,
  photoFileRef, onSetPhotoIdx, onSetSelected, onHandleUpdatePhotoFile, onDeleteEmp,
}: EmployeeDetailPanelProps) {
  if (!selected && !loadingDetail) return null

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-end bg-black/60 backdrop-blur-sm"
      onClick={e => { if (e.target === e.currentTarget) onSetSelected(null) }}>
      <div className="w-full max-w-lg h-full bg-surface-1 border-l border-border overflow-y-auto">
        {loadingDetail ? (
          <div className="flex items-center justify-center h-full text-muted">Yuklanmoqda...</div>
        ) : selected ? (
          <div className="p-6 space-y-6">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-xl font-bold text-white">{selected.name}</h2>
                <p className="text-muted text-sm font-mono mt-0.5">{selected.employee_id}</p>
              </div>
              <button onClick={() => onSetSelected(null)} className="text-muted hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Info grid */}
            <div className="grid grid-cols-2 gap-2">
              {[
                { label: "Bo'lim", value: selected.department },
                { label: "Lavozim", value: selected.position },
                { label: "Telefon", value: selected.phone },
                { label: "Qo'shilgan", value: fmtTime(selected.created_at) },
                { label: "Yangilangan", value: selected.updated_at ? fmtTime(selected.updated_at) : null },
              ].filter(f => f.value).map(f => (
                <div key={f.label} className="bg-surface-2 rounded-xl px-3 py-2.5">
                  <p className="text-xs text-muted mb-0.5">{f.label}</p>
                  <p className="text-sm text-white">{f.value}</p>
                </div>
              ))}
            </div>

            {/* Photos */}
            {selected.photos.length > 0 ? (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-sm font-semibold text-white">
                    Rasmlar <span className="text-muted font-normal">({selected.photos.length} ta)</span>
                  </h3>
                  {selected.photos[photoIdx] && (
                    <QualityBadge q={selected.photos[photoIdx].quality} noPhoto={false} />
                  )}
                </div>

                {/* Main photo */}
                <div className="relative rounded-xl overflow-hidden bg-surface-3 aspect-square mb-3">
                  <img src={selected.photos[photoIdx]?.photo_b64} alt={selected.name}
                    className="w-full h-full object-cover" />
                  {selected.photos[photoIdx]?.is_current && (
                    <span className="absolute top-2 left-2 text-xs bg-success/90 text-white px-2 py-0.5 rounded-full">
                      Joriy
                    </span>
                  )}
                  <div className="absolute bottom-2 right-2 flex items-center gap-1 text-xs text-white/70 bg-black/50 px-2 py-1 rounded-lg">
                    <Clock className="w-3 h-3" />
                    {fmtTime(selected.photos[photoIdx]?.created_at ?? '')}
                  </div>
                  {selected.photos.length > 1 && (
                    <>
                      <button disabled={photoIdx === 0} onClick={() => onSetPhotoIdx(i => i - 1)}
                        className="absolute left-2 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-black/50 flex items-center justify-center text-white hover:bg-black/70 disabled:opacity-30 transition-all">
                        <ChevronLeft className="w-4 h-4" />
                      </button>
                      <button disabled={photoIdx === selected.photos.length - 1} onClick={() => onSetPhotoIdx(i => i + 1)}
                        className="absolute right-2 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-black/50 flex items-center justify-center text-white hover:bg-black/70 disabled:opacity-30 transition-all">
                        <ChevronRight className="w-4 h-4" />
                      </button>
                    </>
                  )}
                </div>

                {/* Thumbnails */}
                {selected.photos.length > 1 && (
                  <div className="flex gap-2 overflow-x-auto pb-1">
                    {selected.photos.map((p, i) => (
                      <button key={p.id} onClick={() => onSetPhotoIdx(() => i)}
                        className={`shrink-0 w-14 h-14 rounded-lg overflow-hidden border-2 transition-all ${i === photoIdx ? 'border-accent' : 'border-transparent opacity-50 hover:opacity-100'}`}>
                        <img src={p.photo_b64} alt="" className="w-full h-full object-cover" />
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="rounded-xl bg-surface-3 py-10 flex flex-col items-center text-muted gap-2">
                <UserX className="w-8 h-8" />
                <p className="text-sm">Hali rasm yuklanmagan</p>
              </div>
            )}

            {/* Update photo */}
            <div className="border-t border-border pt-4">
              <p className="text-sm font-semibold text-white mb-3">Rasmni yangilash</p>
              <input ref={photoFileRef} type="file" accept="image/*" className="hidden"
                onChange={e => { const f = e.target.files?.[0]; if (f) onHandleUpdatePhotoFile(f) }} />
              <button onClick={() => photoFileRef.current?.click()} disabled={updatingPhoto}
                className="btn-primary gap-2 w-full justify-center">
                {updatingPhoto
                  ? <><RefreshCw className="w-4 h-4 animate-spin" /> Yuklanmoqda...</>
                  : <><Camera className="w-4 h-4" /> Yangi rasm yuklash</>}
              </button>
              {updateMsg && (
                <p className={`text-xs mt-2 text-center ${updateMsg.includes('Yangilandi') ? 'text-success' : 'text-danger'}`}>
                  {updateMsg}
                </p>
              )}
            </div>

            <button onClick={() => onDeleteEmp(selected as any)} className="w-full btn-danger gap-2 justify-center">
              <Trash2 className="w-4 h-4" /> Hodimni o'chirish
            </button>
          </div>
        ) : null}
      </div>
    </div>
  )
}
