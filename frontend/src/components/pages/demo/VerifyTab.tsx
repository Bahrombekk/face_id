import { useState, useRef } from 'react'
import {
  Upload, CheckCircle, XCircle, Loader2,
  UserCheck, ChevronRight, AlertCircle,
} from 'lucide-react'
import { makeApi } from './api'

// ── Tab 2: 1:1 Verify ─────────────────────────────────────────
export function VerifyTab({ apiKey }: { apiKey: string }) {
  const { apiFetch, apiPost } = makeApi(apiKey)
  const fileRef = useRef<HTMLInputElement>(null!)
  const [name, setName] = useState('')
  const [preview, setPreview] = useState<string | null>(null)
  const [state, setState] = useState<'idle' | 'loading' | 'done'>('idle')
  const [result, setResult] = useState<any>(null)

  // suppress unused warning
  void apiFetch

  const pick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return
    const r = new FileReader()
    r.onload = ev => setPreview(ev.target?.result as string)
    r.readAsDataURL(f)
  }

  const verify = async () => {
    if (!preview || !name.trim()) return
    setState('loading')
    try {
      const d = await apiPost('verify', { person_id: name.trim(), image: preview })
      setResult(d)
    } catch { setResult({ detail: 'Server xatosi' }) }
    setState('done')
  }

  const reset = () => { setState('idle'); setPreview(null); setName(''); setResult(null); if (fileRef.current) fileRef.current.value = '' }

  const matched = result && result.match === true
  const noFace  = result && result.detail?.includes('yuz')

  return (
    <div className="space-y-4">
      <p className="text-muted text-sm text-center">Avval "Yuz saqlash" tabida yuz saqlang, keyin shu yerda tekshiring</p>

      <input
        className="input w-full"
        placeholder="Tekshiriladigan ism (avval saqlangan)"
        value={name}
        onChange={e => setName(e.target.value)}
        disabled={state === 'loading'}
      />

      {!preview ? (
        <div
          className="border-2 border-dashed border-border rounded-xl p-8 text-center cursor-pointer hover:border-accent/50 hover:bg-surface-3/30 transition-colors"
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="w-8 h-8 text-muted mx-auto mb-2" />
          <p className="text-sm text-white font-medium">Taqqoslanadigan rasm</p>
          <p className="text-xs text-muted mt-1">JPG, PNG</p>
          <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={pick} />
        </div>
      ) : (
        <div className="relative">
          <img src={preview} className="w-full h-48 object-cover rounded-xl border border-border" />
          {state === 'idle' && (
            <button onClick={() => { setPreview(null); if (fileRef.current) fileRef.current.value = '' }}
              className="absolute top-2 right-2 bg-surface/80 hover:bg-surface text-white rounded-lg p-1.5 transition-colors">
              <XCircle className="w-4 h-4" />
            </button>
          )}
        </div>
      )}

      {state === 'done' && result && (
        <div>
          {noFace ? (
            <div className="flex items-center gap-2 px-4 py-3 rounded-xl text-sm bg-warning/10 border border-warning/20 text-warning">
              <AlertCircle className="w-4 h-4 shrink-0" /> Rasmda yuz topilmadi
            </div>
          ) : (
            <div className={`px-4 py-3 rounded-xl border text-sm space-y-2 ${matched ? 'bg-success/10 border-success/20' : 'bg-danger/10 border-danger/20'}`}>
              <div className={`flex items-center gap-2 font-semibold ${matched ? 'text-success' : 'text-danger'}`}>
                {matched ? <CheckCircle className="w-5 h-5" /> : <XCircle className="w-5 h-5" />}
                {matched ? `"${name}" ekanligini tasdiqladik!` : `"${name}" emas yoki bazada yo'q`}
              </div>
              {result.confidence != null && (
                <div className="text-muted text-xs">
                  O'xshashlik: <span className="text-white font-mono">{(result.confidence * 100).toFixed(1)}%</span>
                  {result.threshold != null && ` · Minimal: ${(result.threshold * 100).toFixed(0)}%`}
                </div>
              )}
            </div>
          )}

          <details className="group mt-3">
            <summary className="cursor-pointer text-muted text-xs hover:text-white flex items-center gap-1 select-none">
              <ChevronRight className="w-3 h-3 group-open:rotate-90 transition-transform" /> JSON javob
            </summary>
            <pre className="mt-2 bg-surface-3 rounded-xl p-3 text-xs text-green-400 overflow-auto max-h-32 font-mono">
              {JSON.stringify(result, null, 2)}
            </pre>
          </details>
        </div>
      )}

      {state === 'done' ? (
        <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">Qayta tekshirish</button>
      ) : (
        <button
          onClick={verify}
          disabled={!preview || !name.trim() || state === 'loading'}
          className="btn-primary w-full justify-center py-2.5 text-sm disabled:opacity-40"
        >
          {state === 'loading' ? <><Loader2 className="w-4 h-4 animate-spin" /> Tekshirilmoqda...</> : <><UserCheck className="w-4 h-4" /> 1:1 Tekshirish</>}
        </button>
      )}
    </div>
  )
}
