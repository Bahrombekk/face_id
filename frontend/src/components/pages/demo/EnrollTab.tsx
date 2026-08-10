import { useState, useRef } from 'react'
import {
  Upload, CheckCircle, XCircle, Loader2,
  UserPlus, AlertCircle,
} from 'lucide-react'
import { makeApi } from './api'

// ── Tab 1: Enroll ─────────────────────────────────────────────
type EnrollState = 'idle' | 'checking' | 'confirm_name' | 'warn_face' | 'loading' | 'ok' | 'err'

export function EnrollTab({ apiKey, onEnrolled }: { apiKey: string; onEnrolled?: () => void }) {
  const { apiFetch, apiPost } = makeApi(apiKey)
  const fileRef = useRef<HTMLInputElement>(null!)
  const [name, setName] = useState('')
  const [preview, setPreview] = useState<string | null>(null)
  const [state, setState] = useState<EnrollState>('idle')
  const [msg, setMsg] = useState('')
  const [warnName, setWarnName] = useState('')

  const pick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return
    const r = new FileReader()
    r.onload = ev => setPreview(ev.target?.result as string)
    r.readAsDataURL(f)
  }

  const doEnroll = async () => {
    if (!preview || !name.trim()) return
    setState('loading'); setMsg('')
    try {
      const d = await apiPost('enroll', { person_id: name.trim(), image: preview })
      if (d.person_id) {
        setState('ok')
        setMsg(`"${d.person_id}" muvaffaqiyatli saqlandi! Sifat: ${(d.quality * 100).toFixed(0)}%`)
        onEnrolled?.()
      } else {
        setState('err')
        setMsg(d.detail || 'Xato yuz berdi')
      }
    } catch (e: any) { setState('err'); setMsg(e?.detail || 'Server xatosi') }
  }

  const enroll = async () => {
    if (!preview || !name.trim()) return
    const trimmed = name.trim()
    setState('checking'); setMsg('')
    try {
      const persons: { external_id: string }[] = await apiFetch('persons').then(r => r.ok ? r.json() : [])
      const nameExists = persons.some(p => p.external_id.toLowerCase() === trimmed.toLowerCase())
      if (nameExists) { setState('confirm_name'); return }

      const identified = await apiPost('identify', { image: preview })
      if (identified.found && identified.matches?.length > 0) {
        const existingName: string = identified.matches[0].person_id
        if (existingName.toLowerCase() !== trimmed.toLowerCase()) {
          setWarnName(existingName); setState('warn_face'); return
        }
      }
    } catch {}
    await doEnroll()
  }

  const reset = () => {
    setState('idle'); setPreview(null); setName(''); setMsg(''); setWarnName('')
    if (fileRef.current) fileRef.current.value = ''
  }

  const busy = state === 'checking' || state === 'loading'

  return (
    <div className="space-y-4">
      <p className="text-muted text-sm text-center">Rasm va ism kiriting — yuzni bazaga saqlang</p>

      <input
        className="input w-full"
        placeholder="Ism (masalan: Alisher, John)"
        value={name}
        onChange={e => setName(e.target.value)}
        disabled={busy}
      />

      {!preview ? (
        <div
          className="border-2 border-dashed border-border rounded-xl p-8 text-center cursor-pointer hover:border-accent/50 hover:bg-surface-3/30 transition-colors"
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="w-8 h-8 text-muted mx-auto mb-2" />
          <p className="text-sm text-white font-medium">Rasm tanlang</p>
          <p className="text-xs text-muted mt-1">JPG, PNG</p>
          <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={pick} />
        </div>
      ) : (
        <div className="relative">
          <img src={preview} className="w-full h-48 object-cover rounded-xl border border-border" />
          {state === 'idle' && (
            <button onClick={reset}
              className="absolute top-2 right-2 bg-surface/80 hover:bg-surface text-white rounded-lg p-1.5 transition-colors">
              <XCircle className="w-4 h-4" />
            </button>
          )}
        </div>
      )}

      {state === 'confirm_name' && (
        <div className="bg-warning/10 border border-warning/25 rounded-xl px-4 py-3 space-y-3">
          <div className="flex items-start gap-2 text-warning text-sm">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span><span className="font-semibold">"{name.trim()}"</span> bazada mavjud. Rasmini yangilamoqchimisiz?</span>
          </div>
          <div className="flex gap-2">
            <button onClick={doEnroll} className="btn-primary py-1.5 px-4 text-xs flex-1 justify-center">Ha, yangilash</button>
            <button onClick={() => setState('idle')} className="btn-secondary py-1.5 px-4 text-xs flex-1 justify-center">Bekor qilish</button>
          </div>
        </div>
      )}

      {state === 'warn_face' && (
        <div className="bg-danger/10 border border-danger/25 rounded-xl px-4 py-3 space-y-3">
          <div className="flex items-start gap-2 text-danger text-sm">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>Bu yuz allaqachon <span className="font-semibold">"{warnName}"</span> nomi bilan saqlangan.</span>
          </div>
          <button onClick={() => setState('idle')} className="btn-secondary py-1.5 px-4 text-xs w-full justify-center">Tushundim</button>
        </div>
      )}

      {msg && (
        <div className={`flex items-start gap-2 px-4 py-3 rounded-xl text-sm ${
          state === 'ok'
            ? 'bg-success/10 border border-success/20 text-success'
            : 'bg-danger/10 border border-danger/20 text-danger'
        }`}>
          {state === 'ok' ? <CheckCircle className="w-4 h-4 shrink-0 mt-0.5" /> : <XCircle className="w-4 h-4 shrink-0 mt-0.5" />}
          {msg}
        </div>
      )}

      {state === 'ok' ? (
        <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">Yana bitta saqlash</button>
      ) : !['confirm_name', 'warn_face'].includes(state) && (
        <button
          onClick={enroll}
          disabled={!preview || !name.trim() || busy}
          className="btn-primary w-full justify-center py-2.5 text-sm disabled:opacity-40"
        >
          {busy
            ? <><Loader2 className="w-4 h-4 animate-spin" /> {state === 'checking' ? 'Tekshirilmoqda...' : 'Saqlanmoqda...'}</>
            : <><UserPlus className="w-4 h-4" /> Yuzni saqlash</>
          }
        </button>
      )}
    </div>
  )
}
