import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import {
  Employee, EmployeeDetail, ImportResult,
  PAGE_SIZE, headers, fileToBase64,
} from './types'

export function useEmployees() {
  const [employees, setEmployees] = useState<Employee[]>([])
  const [total, setTotal] = useState(0)
  const [allTotal, setAllTotal] = useState(0)
  const [lowTotal, setLowTotal] = useState(0)
  const [noPhotoTotal, setNoPhotoTotal] = useState(0)
  const [viaApiTotal, setViaApiTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(false)
  const [activeTab, setActiveTab] = useState<'all' | 'low' | 'no_photo' | 'via_api'>('all')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')

  // Detail panel
  const [selected, setSelected] = useState<EmployeeDetail | null>(null)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [photoIdx, setPhotoIdx] = useState(0)
  const [updatingPhoto, setUpdatingPhoto] = useState(false)
  const [updateMsg, setUpdateMsg] = useState('')
  const photoFileRef = useRef<HTMLInputElement>(null!)

  // Import modal
  const [importOpen, setImportOpen] = useState(false)
  const [importTab, setImportTab] = useState<'file' | 'text'>('file')
  const [importJson, setImportJson] = useState('')
  const [jsonFileName, setJsonFileName] = useState('')
  const [parsedEmployees, setParsedEmployees] = useState<any[]>([])
  const [parseError, setParseError] = useState('')
  const [importProgress, setImportProgress] = useState<{ current: number; total: number } | null>(null)
  const [importResults, setImportResults] = useState<ImportResult[]>([])
  const [importDone, setImportDone] = useState(false)
  const jsonFileRef = useRef<HTMLInputElement>(null!)

  // Single add modal
  const [addOpen, setAddOpen] = useState(false)
  const [addId, setAddId] = useState('')
  const [addName, setAddName] = useState('')
  const [addPhotoB64, setAddPhotoB64] = useState<string | null>(null)
  const [addPhotoPreview, setAddPhotoPreview] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [addMsg, setAddMsg] = useState('')
  const addFileRef = useRef<HTMLInputElement>(null!)

  // Deleting
  const [deleting, setDeleting] = useState<string | null>(null)
  const [clearingAll, setClearingAll] = useState(false)

  // Reindex
  const [reindexing, setReindexing] = useState(false)
  const [reindexMsg, setReindexMsg] = useState('')

  // ── Load list ──
  const load = async (q = search, pg = page, tab = activeTab) => {
    if (!localStorage.getItem('role')) {
      setEmployees([])
      setTotal(0)
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const params: any = { limit: PAGE_SIZE, offset: pg * PAGE_SIZE }
      if (q) params.search = q
      if (tab === 'low')      params.low_quality = true
      if (tab === 'no_photo') params.no_photo = true
      if (tab === 'via_api')  params.via_api = true
      const { data } = await axios.get('/api/employees', { params, headers: headers(), withCredentials: true })
      setEmployees(data.items ?? [])
      setTotal(data.total ?? 0)
      setAllTotal(data.all_total ?? 0)
      setLowTotal(data.low_total ?? 0)
      setNoPhotoTotal(data.no_photo_total ?? 0)
      setViaApiTotal(data.via_api_total ?? 0)
    } catch {
      setEmployees([])
      setTotal(0)
    }
    setLoading(false)
  }

  useEffect(() => { load() }, [])

  // ── Detail ──
  const openDetail = async (emp: Employee) => {
    setLoadingDetail(true)
    setPhotoIdx(0)
    setUpdateMsg('')
    try {
      const { data } = await axios.get(`/api/employees/${encodeURIComponent(emp.employee_id)}`, { headers: headers(), withCredentials: true })
      setSelected(data)
    } catch (e: unknown) {
      console.error('[openDetail] xato:', e)
    }
    setLoadingDetail(false)
  }

  const handleUpdatePhotoFile = async (file: File) => {
    if (!selected) return
    setUpdatingPhoto(true)
    setUpdateMsg('')
    try {
      const b64 = await fileToBase64(file)
      const { data } = await axios.put(
        `/api/employees/${encodeURIComponent(selected.employee_id)}/photo`,
        { photo: b64 }, { headers: headers(), withCredentials: true }
      )
      setUpdateMsg(`Yangilandi! Sifat: ${(data.photo_quality * 100).toFixed(0)}%`)
      const { data: fresh } = await axios.get(`/api/employees/${encodeURIComponent(selected.employee_id)}`, { headers: headers(), withCredentials: true })
      setSelected(fresh)
      setPhotoIdx(0)
      load()
    } catch (e: any) {
      setUpdateMsg(e.response?.data?.detail || 'Xato yuz berdi')
    }
    setUpdatingPhoto(false)
  }

  // ── Reindex quality ──
  const reindexQuality = async () => {
    if (!confirm('Barcha hodimlarning rasm sifatini qayta baholash. Bu biroz vaqt oladi. Davom etasizmi?')) return
    setReindexing(true)
    setReindexMsg('')
    try {
      const { data } = await axios.post('/api/employees/reindex-quality', {}, { headers: headers(), withCredentials: true, timeout: 300000 })
      setReindexMsg(`Yangilandi: ${data.updated} ta, xato: ${data.failed} ta`)
      load()
    } catch {
      setReindexMsg('Xato yuz berdi')
    }
    setReindexing(false)
  }

  // ── Delete ALL ──
  const clearAll = async () => {
    const grandTotal = allTotal + viaApiTotal
    if (!confirm(`Barcha hodimlarni (org + loyiha sxemalari) o'chirishni tasdiqlaysizmi?\n\nJami: ${grandTotal} ta\n\nBu amalni ortga qaytarib bo'lmaydi!`)) return
    setClearingAll(true)
    try {
      await axios.delete('/api/employees', { headers: headers(), withCredentials: true })
      setEmployees([])
      setTotal(0)
      setAllTotal(0)
      setLowTotal(0)
      setNoPhotoTotal(0)
      setViaApiTotal(0)
      setSelected(null)
    } catch (e: unknown) {
      console.error('[clearAll] xato:', e)
    }
    setClearingAll(false)
  }

  // ── Delete ──
  const deleteEmp = async (emp: Employee) => {
    if (!confirm(`"${emp.name}" ni o'chirishni tasdiqlaysizmi?`)) return
    setDeleting(emp.employee_id)
    try {
      await axios.delete(`/api/employees/${encodeURIComponent(emp.employee_id)}`, { headers: headers(), withCredentials: true })
      setEmployees(prev => prev.filter(e => e.employee_id !== emp.employee_id))
      if (selected?.employee_id === emp.employee_id) setSelected(null)
    } catch (e: unknown) {
      console.error('[deleteEmp] xato:', e)
    }
    setDeleting(null)
  }

  // ── Parse JSON (file or text) ──
  const parseJsonContent = (text: string) => {
    setParseError('')
    setParsedEmployees([])
    try {
      const parsed = JSON.parse(text)
      const arr = Array.isArray(parsed) ? parsed : parsed.employees ?? []
      if (!arr.length) { setParseError('Ro\'yxat bo\'sh'); return }
      setParsedEmployees(arr)
    } catch {
      setParseError('JSON format noto\'g\'ri')
    }
  }

  const handleJsonFile = (file: File) => {
    setJsonFileName(file.name)
    const reader = new FileReader()
    reader.onload = e => {
      const text = e.target?.result as string
      setImportJson(text)
      parseJsonContent(text)
    }
    reader.readAsText(file)
  }

  // ── Run import with chunk progress ──
  const doImport = async () => {
    if (!parsedEmployees.length) return
    const CHUNK = 5
    const all = parsedEmployees
    setImportResults([])
    setImportDone(false)
    setImportProgress({ current: 0, total: all.length })

    const allResults: ImportResult[] = []
    for (let i = 0; i < all.length; i += CHUNK) {
      const chunk = all.slice(i, i + CHUNK)
      try {
        const { data } = await axios.post('/api/employees/import',
          { employees: chunk },
          { headers: headers(), withCredentials: true, timeout: 120000 }
        )
        allResults.push(...data.results)
      } catch {
        chunk.forEach((e: any) => allResults.push({
          employee_id: e.full_name || e.employee_id || '?',
          name: e.full_name || e.name || '?',
          photo_quality: null, low_quality: false,
          no_photo: true, error: 'Server xatosi', status: 'error'
        }))
      }
      setImportProgress({ current: Math.min(i + CHUNK, all.length), total: all.length })
      setImportResults([...allResults])
    }

    setImportDone(true)
    load()
  }

  const openImport = () => {
    setImportOpen(true)
    setImportTab('file')
    setImportJson('')
    setJsonFileName('')
    setParsedEmployees([])
    setParseError('')
    setImportProgress(null)
    setImportResults([])
    setImportDone(false)
  }

  // ── Single add ──
  const handleAddFile = async (file: File) => {
    const b64 = await fileToBase64(file)
    setAddPhotoB64(b64)
    setAddPhotoPreview(b64)
  }

  const doAdd = async () => {
    if (!addId.trim()) { setAddMsg('ID kiritilishi shart'); return }
    if (!addPhotoB64) { setAddMsg('Rasm yuklash shart'); return }
    setAdding(true)
    setAddMsg('')
    try {
      const emp: any = { full_name: addId.trim() }
      if (addName.trim()) emp.name = addName.trim()
      emp.photo = addPhotoB64
      const { data } = await axios.post('/api/employees/import', { employees: [emp] }, { headers: headers(), withCredentials: true, timeout: 60000 })
      const r = data.results[0]
      if (r.error) {
        setAddMsg(`Xato: ${r.error}`)
      } else {
        setAddMsg(`Qo'shildi! Sifat: ${r.photo_quality ? (r.photo_quality * 100).toFixed(0) + '%' : 'rasmsiz'}`)
        load()
        setTimeout(() => {
          setAddOpen(false)
          setAddId(''); setAddName(''); setAddPhotoB64(null); setAddPhotoPreview(null); setAddMsg('')
        }, 1500)
      }
    } catch (e: any) {
      setAddMsg(e.response?.data?.detail || 'Xato yuz berdi')
    }
    setAdding(false)
  }

  const openAddModal = () => {
    setAddOpen(true)
    setAddMsg('')
    setAddId('')
    setAddName('')
    setAddPhotoB64(null)
    setAddPhotoPreview(null)
  }

  // ── Import summary ──
  const importGood = importResults.filter(r => !r.low_quality && !r.no_photo && !r.error).length
  const importLow  = importResults.filter(r => r.low_quality || r.no_photo).length
  const importErr  = importResults.filter(r => r.error).length
  const importPct  = importProgress ? Math.round((importProgress.current / importProgress.total) * 100) : 0

  return {
    // List state
    employees, total, allTotal, lowTotal, noPhotoTotal, viaApiTotal,
    page, setPage, loading, activeTab, setActiveTab,
    searchInput, setSearchInput, search, setSearch,
    load,

    // Detail panel
    selected, setSelected, loadingDetail, photoIdx, setPhotoIdx,
    updatingPhoto, updateMsg, photoFileRef, openDetail, handleUpdatePhotoFile,

    // Import modal
    importOpen, setImportOpen, importTab, setImportTab,
    importJson, setImportJson, jsonFileName, setJsonFileName,
    parsedEmployees, setParsedEmployees, parseError, setParseError,
    importProgress, importResults, importDone,
    jsonFileRef, openImport, handleJsonFile, parseJsonContent, doImport,
    importGood, importLow, importErr, importPct,

    // Single add modal
    addOpen, setAddOpen, addId, setAddId, addName, setAddName,
    addPhotoB64, setAddPhotoB64, addPhotoPreview, setAddPhotoPreview,
    adding, addMsg, setAddMsg, addFileRef, handleAddFile, doAdd, openAddModal,

    // Delete
    deleting, deleteEmp, clearingAll, clearAll,

    // Reindex
    reindexing, reindexMsg, setReindexMsg, reindexQuality,
  }
}
