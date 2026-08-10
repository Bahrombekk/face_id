import {
  ArrowLeft, Users, Building2, BookOpen, Settings, Copy, Check, FlaskConical,
} from 'lucide-react'
import type { Project } from './types'
import type { TabId } from './useProjects'
import { DemoContent } from '../Demo'
import ProjectDivisionsTab from './ProjectDivisionsTab'
import ProjectMembersTab from './ProjectMembersTab'
import ProjectSwaggerTab from './ProjectSwaggerTab'
import ProjectSettingsTab from './ProjectSettingsTab'
import type { useProjects } from './useProjects'

type HookReturn = ReturnType<typeof useProjects>

interface Props {
  hook: HookReturn
}

export default function ProjectDetail({ hook }: Props) {
  const {
    selected, tab, setTab, goBack, copied, copyKey,
    // Divisions
    projDivisions, loadingDivs, showDivPicker, setShowDivPicker,
    availableDivisions, attachDivision, detachDivision,
    // Members
    members, loadingMembers, membersLoadMs, memberSubTab, setMemberSubTab,
    openEmpPicker, removeDirectMember,
    showEmpPicker, setShowEmpPicker, allEmployees, empSearch, setEmpSearch,
    selectedEmps, addingMembers, toggleEmp, addDirectMembers, pickerRef,
    // Settings
    settings, setSettings, savingSettings, settingsMsg, toggleApi, toggleGroup, saveSettings,
  } = hook

  if (!selected) return null

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center gap-4">
        <button onClick={goBack} className="btn-ghost gap-2 text-sm">
          <ArrowLeft className="w-4 h-4" /> Orqaga
        </button>
        <div className="flex-1">
          <h1 className="text-2xl font-bold text-white">{selected.name}</h1>
          <div className="flex items-center gap-3 mt-0.5">
            <span className="text-xs text-muted font-mono">{selected.key}</span>
            <button onClick={copyKey} className="text-muted hover:text-white transition-colors" title="Nusxalash">
              {copied ? <Check className="w-3 h-3 text-success" /> : <Copy className="w-3 h-3" />}
            </button>
            <span className="text-xs text-muted">{selected.division_count} bo'lim · {selected.member_count} a'zo</span>
          </div>
        </div>
      </div>

      {/* Tab bar */}
      <div className="flex border-b border-border">
        {([
          { id: 'divisions', label: "Bo'limlar",  icon: Building2    },
          { id: 'members',   label: "A'zolar",    icon: Users        },
          { id: 'swagger',   label: 'Swagger',    icon: BookOpen     },
          { id: 'demo',      label: 'Demo / Test', icon: FlaskConical },
          { id: 'settings',  label: 'Sozlamalar', icon: Settings     },
        ] as const).map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => { setTab(id); sessionStorage.setItem('proj_selected_tab', id) }}
            className={`flex items-center gap-1.5 px-5 py-3 text-sm font-medium border-b-2 transition-all -mb-px ${tab === id ? 'border-accent text-accent' : 'border-transparent text-muted hover:text-white'}`}>
            <Icon className="w-4 h-4" />{label}
          </button>
        ))}
      </div>

      {/* ── DIVISIONS TAB ── */}
      {tab === 'divisions' && (
        <ProjectDivisionsTab
          projDivisions={projDivisions}
          loadingDivs={loadingDivs}
          showDivPicker={showDivPicker}
          setShowDivPicker={setShowDivPicker}
          availableDivisions={availableDivisions}
          attachDivision={attachDivision}
          detachDivision={detachDivision}
        />
      )}

      {/* ── MEMBERS TAB ── */}
      {tab === 'members' && (
        <ProjectMembersTab
          members={members}
          loadingMembers={loadingMembers}
          membersLoadMs={membersLoadMs}
          memberSubTab={memberSubTab}
          setMemberSubTab={setMemberSubTab}
          openEmpPicker={openEmpPicker}
          removeDirectMember={removeDirectMember}
          showEmpPicker={showEmpPicker}
          setShowEmpPicker={setShowEmpPicker}
          allEmployees={allEmployees}
          empSearch={empSearch}
          setEmpSearch={setEmpSearch}
          selectedEmps={selectedEmps}
          addingMembers={addingMembers}
          toggleEmp={toggleEmp}
          addDirectMembers={addDirectMembers}
          pickerRef={pickerRef}
        />
      )}

      {/* ── SWAGGER TAB ── */}
      {tab === 'swagger' && (
        <ProjectSwaggerTab projectKey={selected.key} />
      )}

      {/* ── SETTINGS TAB ── */}
      {tab === 'settings' && (
        <ProjectSettingsTab
          projectKey={selected.key}
          settings={settings}
          setSettings={setSettings}
          savingSettings={savingSettings}
          settingsMsg={settingsMsg}
          toggleApi={toggleApi}
          toggleGroup={toggleGroup}
          saveSettings={saveSettings}
        />
      )}

      {/* ── DEMO TAB ── */}
      {tab === 'demo' && (
        <DemoContent apiKey={selected.key} />
      )}
    </div>
  )
}
