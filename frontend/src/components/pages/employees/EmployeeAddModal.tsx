import React from 'react'
import { X, RefreshCw, Camera } from 'lucide-react'

interface EmployeeAddModalProps {
  addOpen: boolean
  addId: string
  addName: string
  addPhotoPreview: string | null
  adding: boolean
  addMsg: string
  addFileRef: React.RefObject<HTMLInputElement>
  onSetAddOpen: (v: boolean) => void
  onSetAddId: (v: string) => void
  onSetAddName: (v: string) => void
  onSetAddPhotoB64: (v: string | null) => void
  onSetAddPhotoPreview: (v: string | null) => void
  onHandleAddFile: (file: File) => void
  onDoAdd: () => void
  addPhotoB64: string | null
}

export default function EmployeeAddModal({
  addOpen, addId, addName, addPhotoPreview, adding, addMsg,
  addFileRef, onSetAddOpen, onSetAddId, onSetAddName,
  onSetAddPhotoB64, onSetAddPhotoPreview, onHandleAddFile, onDoAdd, addPhotoB64,
}: EmployeeAddModalProps) {
  if (!addOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
      onClick={e => { if (e.target === e.currentTarget) onSetAddOpen(false) }}>
      <div className="w-full max-w-sm bg-surface-1 border border-border rounded-2xl overflow-hidden">
        <div className="flex items-center justify-between p-5 border-b border-border">
          <h2 className="font-bold text-white">Hodim qo'shish</h2>
          <button onClick={() => onSetAddOpen(false)} className="text-muted hover:text-white"><X className="w-5 h-5" /></button>
        </div>
        <div className="p-5 space-y-4">
          <div>
            <label className="block text-xs text-muted mb-1.5">ID (majburiy)</label>
            <input className="input" placeholder="30016660640012 yoki EMP001"
              value={addId} onChange={e => onSetAddId(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-muted mb-1.5">Ism (ixtiyoriy)</label>
            <input className="input" placeholder="Bahrombek Toshmatov"
              value={addName} onChange={e => onSetAddName(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-muted mb-1.5">Rasm (majburiy)</label>
            <input ref={addFileRef} type="file" accept="image/*" className="hidden"
              onChange={e => { const f = e.target.files?.[0]; if (f) onHandleAddFile(f) }} />
            {addPhotoPreview ? (
              <div className="relative rounded-xl overflow-hidden aspect-square bg-surface-3">
                <img src={addPhotoPreview} alt="" className="w-full h-full object-cover" />
                <button onClick={() => { onSetAddPhotoB64(null); onSetAddPhotoPreview(null) }}
                  className="absolute top-2 right-2 w-6 h-6 rounded-full bg-black/50 flex items-center justify-center text-white hover:bg-black/70">
                  <X className="w-3 h-3" />
                </button>
              </div>
            ) : (
              <button onClick={() => addFileRef.current?.click()}
                className="w-full border-2 border-dashed border-border rounded-xl py-8 flex flex-col items-center gap-2 text-muted hover:border-accent hover:text-accent transition-colors">
                <Camera className="w-8 h-8" />
                <span className="text-sm">Rasm tanlash</span>
              </button>
            )}
          </div>
          {addMsg && (
            <p className={`text-xs text-center px-3 py-2 rounded-lg ${addMsg.includes('Qo\'shildi') ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'}`}>
              {addMsg}
            </p>
          )}
        </div>
        <div className="p-5 pt-0 flex gap-3">
          <button onClick={() => onSetAddOpen(false)} className="btn-ghost flex-1">Bekor</button>
          <button onClick={onDoAdd} disabled={adding || !addId.trim() || !addPhotoB64}
            className="btn-primary flex-1 gap-2">
            {adding ? <><RefreshCw className="w-4 h-4 animate-spin" />Qo'shilmoqda...</> : 'Qo\'shish'}
          </button>
        </div>
      </div>
    </div>
  )
}
