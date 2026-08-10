import React from 'react'
import {
  X, RefreshCw, Upload, FileJson,
  AlertTriangle, CheckCircle2,
} from 'lucide-react'
import { ImportResult } from './types'

interface EmployeeImportModalProps {
  importOpen: boolean
  importTab: 'file' | 'text'
  importJson: string
  jsonFileName: string
  parsedEmployees: any[]
  parseError: string
  importProgress: { current: number; total: number } | null
  importResults: ImportResult[]
  importDone: boolean
  importGood: number
  importLow: number
  importErr: number
  importPct: number
  jsonFileRef: React.RefObject<HTMLInputElement>
  onSetImportOpen: (v: boolean) => void
  onSetImportTab: (v: 'file' | 'text') => void
  onSetImportJson: (v: string) => void
  onSetJsonFileName: (v: string) => void
  onSetParsedEmployees: (v: any[]) => void
  onSetParseError: (v: string) => void
  onHandleJsonFile: (file: File) => void
  onParseJsonContent: (text: string) => void
  onDoImport: () => void
  onOpenImport: () => void
}

export default function EmployeeImportModal({
  importOpen, importTab, importJson, jsonFileName,
  parsedEmployees, parseError,
  importProgress, importResults, importDone,
  importGood, importLow, importErr, importPct,
  jsonFileRef,
  onSetImportOpen, onSetImportTab, onSetImportJson, onSetJsonFileName,
  onSetParsedEmployees, onSetParseError,
  onHandleJsonFile, onParseJsonContent, onDoImport, onOpenImport,
}: EmployeeImportModalProps) {
  if (!importOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
      onClick={e => { if (e.target === e.currentTarget) onSetImportOpen(false) }}>
      <div className="w-full max-w-2xl bg-surface-1 border border-border rounded-2xl overflow-hidden max-h-[92vh] flex flex-col">

        {/* Modal header */}
        <div className="flex items-center justify-between p-5 border-b border-border shrink-0">
          <div>
            <h2 className="font-bold text-white">JSON import</h2>
            <p className="text-xs text-muted mt-0.5">
              Format: <code className="font-mono bg-surface-3 px-1 rounded">{"[{\"full_name\":\"...\",\"photo\":\"url yoki base64\"}]"}</code>
            </p>
          </div>
          <button onClick={() => onSetImportOpen(false)} className="text-muted hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4 min-h-0">

          {/* ── Progress / Results view ── */}
          {importProgress ? (
            <div className="space-y-4">
              {/* Progress bar */}
              <div>
                <div className="flex justify-between text-sm mb-2">
                  <span className="text-white font-medium">
                    {importDone ? 'Import yakunlandi' : 'Qayta ishlanmoqda...'}
                  </span>
                  <span className="text-accent font-bold font-mono">
                    {importProgress.current} / {importProgress.total} ({importPct}%)
                  </span>
                </div>
                <div className="w-full bg-surface-3 rounded-full h-3">
                  <div className="h-3 rounded-full bg-accent transition-all duration-300"
                    style={{ width: `${importPct}%` }} />
                </div>
              </div>

              {/* Summary cards */}
              {importDone && (
                <div className="grid grid-cols-3 gap-3">
                  <div className="bg-surface-2 rounded-xl p-3 text-center">
                    <p className="text-2xl font-bold text-white">{importResults.length}</p>
                    <p className="text-xs text-muted mt-1">Jami</p>
                  </div>
                  <div className="bg-success/10 rounded-xl p-3 text-center">
                    <p className="text-2xl font-bold text-success">{importGood}</p>
                    <p className="text-xs text-muted mt-1">Yuqori sifat</p>
                  </div>
                  <div className="bg-warning/10 rounded-xl p-3 text-center">
                    <p className="text-2xl font-bold text-warning">{importLow + importErr}</p>
                    <p className="text-xs text-muted mt-1">Past sifat / Xato</p>
                  </div>
                </div>
              )}

              {/* Results list */}
              <div className="space-y-1 max-h-52 overflow-y-auto">
                {importResults.map((r, i) => (
                  <div key={i} className="flex items-center gap-3 px-3 py-2 rounded-lg bg-surface-2 text-sm">
                    <div className="shrink-0">
                      {r.error
                        ? <AlertTriangle className="w-4 h-4 text-danger" />
                        : r.low_quality || r.no_photo
                        ? <AlertTriangle className="w-4 h-4 text-warning" />
                        : <CheckCircle2 className="w-4 h-4 text-success" />}
                    </div>
                    <span className="text-white flex-1 truncate">{r.name}</span>
                    {r.photo_quality != null && (
                      <span className={`text-xs font-mono shrink-0 ${r.low_quality ? 'text-warning' : 'text-success'}`}>
                        {(r.photo_quality * 100).toFixed(0)}%
                      </span>
                    )}
                    {r.no_photo && !r.error && <span className="text-xs text-muted shrink-0">rasmsiz</span>}
                    {r.error && <span className="text-xs text-danger truncate max-w-28 shrink-0">{r.error}</span>}
                  </div>
                ))}
                {!importDone && importProgress.current < importProgress.total && (
                  <div className="flex items-center gap-2 px-3 py-2 text-muted text-sm">
                    <RefreshCw className="w-4 h-4 animate-spin shrink-0" />
                    <span>Qayta ishlanmoqda...</span>
                  </div>
                )}
              </div>
            </div>

          ) : (
            <>
              {/* ── Input tabs ── */}
              <div className="flex gap-1 bg-surface-2 rounded-xl p-1 w-fit">
                <button onClick={() => { onSetImportTab('file'); onSetImportJson(''); onSetJsonFileName(''); onSetParsedEmployees([]); onSetParseError('') }}
                  className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all ${importTab === 'file' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}>
                  Fayl yuklash
                </button>
                <button onClick={() => { onSetImportTab('text'); onSetImportJson(''); onSetJsonFileName(''); onSetParsedEmployees([]); onSetParseError('') }}
                  className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-all ${importTab === 'text' ? 'bg-accent text-white' : 'text-muted hover:text-white'}`}>
                  Matn kiritish
                </button>
              </div>

              {importTab === 'file' ? (
                <>
                  <input ref={jsonFileRef} type="file" accept=".json,application/json" className="hidden"
                    onChange={e => { const f = e.target.files?.[0]; if (f) onHandleJsonFile(f) }} />
                  {!jsonFileName ? (
                    <button onClick={() => jsonFileRef.current?.click()}
                      className="w-full border-2 border-dashed border-border rounded-xl py-10 flex flex-col items-center gap-3 text-muted hover:border-accent hover:text-accent transition-colors">
                      <Upload className="w-10 h-10" />
                      <div className="text-center">
                        <p className="font-medium">JSON faylni tanlang</p>
                        <p className="text-xs mt-1">yoki shu yerga tashlang</p>
                      </div>
                    </button>
                  ) : (
                    <div className="flex items-center gap-3 p-4 bg-surface-2 rounded-xl border border-border">
                      <FileJson className="w-8 h-8 text-accent shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-white truncate">{jsonFileName}</p>
                        <p className="text-xs text-muted mt-0.5">{parsedEmployees.length} ta hodim topildi</p>
                      </div>
                      <button onClick={() => { onSetJsonFileName(''); onSetImportJson(''); onSetParsedEmployees([]); onSetParseError('') }}
                        className="text-muted hover:text-white shrink-0"><X className="w-4 h-4" /></button>
                    </div>
                  )}
                </>
              ) : (
                <div>
                  <textarea
                    className="input font-mono text-xs h-48 resize-none"
                    placeholder={'[\n  {\n    "full_name": "30016660640012",\n    "photo": "https://..."\n  }\n]'}
                    value={importJson}
                    onChange={e => { onSetImportJson(e.target.value); onParseJsonContent(e.target.value) }}
                  />
                </div>
              )}

              {/* Parse status */}
              {parseError && (
                <p className="text-danger text-xs bg-danger/10 px-3 py-2 rounded-lg">{parseError}</p>
              )}
              {parsedEmployees.length > 0 && !parseError && (
                <div className="flex items-center gap-2 text-success text-sm bg-success/10 px-3 py-2 rounded-lg">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  {parsedEmployees.length} ta hodim tayyor
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div className="p-5 border-t border-border shrink-0 flex gap-3">
          {importDone ? (
            <>
              <button onClick={onOpenImport} className="btn-ghost flex-1">Yana import</button>
              <button onClick={() => onSetImportOpen(false)} className="btn-primary flex-1">Yopish</button>
            </>
          ) : importProgress && !importDone ? (
            <div className="flex-1 text-center text-muted text-sm py-1">Iltimos kuting...</div>
          ) : (
            <>
              <button onClick={() => onSetImportOpen(false)} className="btn-ghost flex-1">Bekor</button>
              <button onClick={onDoImport} disabled={!parsedEmployees.length || !!parseError}
                className="btn-primary flex-1 gap-2">
                <Upload className="w-4 h-4" />
                Import ({parsedEmployees.length} ta)
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
