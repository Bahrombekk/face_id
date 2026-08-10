import { useEffect, useState, useRef } from 'react'
import api from '../../../api/client'
import type { Project, ProjectSettings, Division, Member } from './types'
import { ALL_APIS } from './types'

export type TabId = 'divisions' | 'members' | 'swagger' | 'settings' | 'demo'

export function useProjects() {
  // ── List view ─────────────────────────────────────────────
  const [projects, setProjects] = useState<Project[]>([])
  const [loadingList, setLoadingList] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [creating, setCreating] = useState(false)

  // ── Detail view ───────────────────────────────────────────
  const [selected, setSelected] = useState<Project | null>(null)
  const [tab, setTab] = useState<TabId>('divisions')

  // ── Divisions tab ─────────────────────────────────────────
  const [projDivisions, setProjDivisions] = useState<Division[]>([])
  const [allDivisions, setAllDivisions] = useState<Division[]>([])
  const [showDivPicker, setShowDivPicker] = useState(false)
  const [loadingDivs, setLoadingDivs] = useState(false)

  // ── Members tab ───────────────────────────────────────────
  const [members, setMembers] = useState<Member[]>([])
  const [loadingMembers, setLoadingMembers] = useState(false)
  const [membersLoadMs, setMembersLoadMs] = useState<number | null>(null)
  const [memberSubTab, setMemberSubTab] = useState<'division' | 'direct'>('division')

  // ── Direct member add picker ──────────────────────────────
  const [showEmpPicker, setShowEmpPicker] = useState(false)
  const [allEmployees, setAllEmployees] = useState<{ employee_id: string; name: string | null; photo_b64: string | null }[]>([])
  const [empSearch, setEmpSearch] = useState('')
  const [selectedEmps, setSelectedEmps] = useState<Set<string>>(new Set())
  const [addingMembers, setAddingMembers] = useState(false)
  const pickerRef = useRef<HTMLDivElement>(null!)

  // ── Settings tab ─────────────────────────────────────────
  const [settings, setSettings] = useState<ProjectSettings>({ enabled_apis: ALL_APIS, threshold: 0.45, anti_spoofing: false, spoof_threshold: 0.5, spoof_engine: 'ensemble', motion_challenge: false })
  const [savingSettings, setSavingSettings] = useState(false)
  const [settingsMsg, setSettingsMsg] = useState('')

  // ── Copy key ──────────────────────────────────────────────
  const [copied, setCopied] = useState(false)

  // ── Load projects ─────────────────────────────────────────
  const loadProjects = async () => {
    try {
      const { data } = await api.get('/projects')
      setProjects(data)
      // Refresh bo'lganda selected loyihani tiklash
      const savedKey = sessionStorage.getItem('proj_selected_key')
      const savedTab = sessionStorage.getItem('proj_selected_tab') as TabId | null
      if (savedKey) {
        const found = data.find((p: Project) => p.key === savedKey)
        if (found) openDetail(found, savedTab ?? 'divisions')
      }
    } catch {}
    setLoadingList(false)
  }

  useEffect(() => { loadProjects() }, [])

  // ── Create project ────────────────────────────────────────
  const createProject = async () => {
    if (!newName.trim()) return
    setCreating(true)
    try {
      await api.post('/projects', { name: newName.trim() })
      setNewName(''); setShowCreate(false)
      await loadProjects()
    } catch (e: any) { alert(e.response?.data?.detail ?? 'Xato') }
    setCreating(false)
  }

  const deleteProject = async (key: string) => {
    if (!confirm("Loyihani o'chirasizmi?")) return
    try {
      await api.delete(`/projects/${key}`)
      await loadProjects()
    } catch {}
  }

  // ── Open detail ───────────────────────────────────────────
  const openDetail = (proj: Project, savedTab?: TabId) => {
    setSelected(proj)
    const t = savedTab ?? 'divisions'
    setTab(t)
    setSettings({
      enabled_apis:    proj.settings?.enabled_apis    ?? ALL_APIS,
      threshold:       proj.settings?.threshold       ?? 0.45,
      anti_spoofing:   proj.settings?.anti_spoofing   ?? false,
      spoof_threshold: proj.settings?.spoof_threshold ?? 0.5,
      spoof_engine:    proj.settings?.spoof_engine     ?? 'ensemble',
      motion_challenge: proj.settings?.motion_challenge ?? false,
    })
    setSettingsMsg('')
    setCopied(false)
    sessionStorage.setItem('proj_selected_key', proj.key)
    sessionStorage.setItem('proj_selected_tab', t)
  }

  const goBack = () => {
    sessionStorage.removeItem('proj_selected_key')
    sessionStorage.removeItem('proj_selected_tab')
    setSelected(null)
    loadProjects()
  }

  // ── Divisions tab logic ───────────────────────────────────
  const loadProjDivisions = async (key: string) => {
    setLoadingDivs(true)
    try {
      const { data } = await api.get(`/projects/${key}/divisions`)
      setProjDivisions(data)
    } catch {}
    setLoadingDivs(false)
  }

  const loadAllDivisions = async () => {
    try {
      const { data } = await api.get('/divisions')
      setAllDivisions(data)
    } catch {}
  }

  useEffect(() => {
    if (selected && tab === 'divisions') {
      loadProjDivisions(selected.key)
      loadAllDivisions()
    }
  }, [selected, tab])

  const attachDivision = async (divSlug: string) => {
    if (!selected) return
    try {
      await api.post(`/projects/${selected.key}/divisions/${divSlug}`)
      setShowDivPicker(false)
      await loadProjDivisions(selected.key)
      setSelected(prev => prev ? { ...prev, division_count: prev.division_count + 1 } : prev)
    } catch (e: any) { alert(e.response?.data?.detail ?? 'Xato') }
  }

  const detachDivision = async (divSlug: string) => {
    if (!selected) return
    try {
      await api.delete(`/projects/${selected.key}/divisions/${divSlug}`)
      setProjDivisions(d => d.filter(x => x.slug !== divSlug))
      setSelected(prev => prev ? { ...prev, division_count: prev.division_count - 1 } : prev)
    } catch {}
  }

  // ── Members tab logic ─────────────────────────────────────
  const membersLoadingRef = useRef(false)
  const loadMembers = (key: string) => {
    if (membersLoadingRef.current) return
    membersLoadingRef.current = true
    setLoadingMembers(true)
    setMembersLoadMs(null)
    const t0 = performance.now()
    api.get(`/projects/${key}/members`)
      .then(({ data }) => {
        setMembers(data)
        // Header member_count ni haqiqiy son bilan sinxronlash
        setSelected(prev => prev ? { ...prev, member_count: data.length } : prev)
      })
      .catch(() => {})
      .finally(() => {
        setMembersLoadMs(Math.round(performance.now() - t0))
        setLoadingMembers(false)
        membersLoadingRef.current = false
      })
  }

  useEffect(() => {
    if (selected && tab === 'members') loadMembers(selected.key)
  }, [selected?.key, tab])

  // Hodim qo'shish picker
  const openEmpPicker = async () => {
    setEmpSearch('')
    setSelectedEmps(new Set())
    setShowEmpPicker(true)
    try {
      const { data } = await api.get('/employees', {
        params: { limit: 200 },
      })
      setAllEmployees(data.items ?? data)
    } catch {}
  }

  const toggleEmp = (id: string) =>
    setSelectedEmps(prev => {
      const s = new Set(prev)
      s.has(id) ? s.delete(id) : s.add(id)
      return s
    })

  const addDirectMembers = async () => {
    if (!selected || selectedEmps.size === 0) return
    setAddingMembers(true)
    try {
      await api.post(`/projects/${selected.key}/members`, {
        person_ids: Array.from(selectedEmps)
      })
      setShowEmpPicker(false)
      loadMembers(selected.key)
    } catch (e: any) { alert(e.response?.data?.detail ?? 'Xato') }
    setAddingMembers(false)
  }

  const removeDirectMember = async (personId: string) => {
    if (!selected) return
    if (!confirm(`"${personId}" loyihadan chiqarilsinmi?`)) return
    try {
      await api.delete(`/projects/${selected.key}/members/${encodeURIComponent(personId)}`)
      setMembers(prev => prev.filter(m => !(m.person_id === personId && m.source === 'direct')))
    } catch {}
  }

  // ── Settings logic ────────────────────────────────────────
  const toggleApi = (api_name: string) => {
    setSettings(s => ({
      ...s,
      enabled_apis: s.enabled_apis.includes(api_name)
        ? s.enabled_apis.filter(x => x !== api_name)
        : [...s.enabled_apis, api_name]
    }))
  }

  const toggleGroup = (groupKeys: string[]) => {
    setSettings(s => {
      const allOn = groupKeys.every(k => s.enabled_apis.includes(k))
      return {
        ...s,
        enabled_apis: allOn
          ? s.enabled_apis.filter(k => !groupKeys.includes(k))
          : [...new Set([...s.enabled_apis, ...groupKeys])],
      }
    })
  }

  const saveSettings = async () => {
    if (!selected) return
    setSavingSettings(true)
    setSettingsMsg('')
    try {
      await api.patch(`/projects/${selected.key}/settings`, settings)
      setSettingsMsg('\u2713 Saqlandi')
      setSelected(prev => prev ? { ...prev, settings } : prev)
      setTimeout(() => setSettingsMsg(''), 2000)
    } catch { setSettingsMsg('Xato yuz berdi') }
    setSavingSettings(false)
  }

  const copyKey = () => {
    if (!selected) return
    navigator.clipboard.writeText(selected.key)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  // unattached divisions for picker
  const attachedSlugs = new Set(projDivisions.map(d => d.slug))
  const availableDivisions = allDivisions.filter(d => !attachedSlugs.has(d.slug))

  return {
    // List view
    projects, loadingList, showCreate, setShowCreate, newName, setNewName, creating,
    createProject, deleteProject, openDetail,

    // Detail view
    selected, tab, setTab, goBack, copied, copyKey,

    // Divisions tab
    projDivisions, loadingDivs, showDivPicker, setShowDivPicker,
    availableDivisions, attachDivision, detachDivision,

    // Members tab
    members, loadingMembers, membersLoadMs, memberSubTab, setMemberSubTab,
    openEmpPicker, removeDirectMember,

    // Employee picker
    showEmpPicker, setShowEmpPicker, allEmployees, empSearch, setEmpSearch,
    selectedEmps, addingMembers, toggleEmp, addDirectMembers, pickerRef,

    // Settings tab
    settings, setSettings, savingSettings, settingsMsg, toggleApi, toggleGroup, saveSettings,
  }
}
