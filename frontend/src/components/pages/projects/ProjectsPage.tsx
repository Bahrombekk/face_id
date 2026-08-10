import { useProjects } from './useProjects'
import ProjectList from './ProjectList'
import ProjectDetail from './ProjectDetail'

export default function ProjectsPage() {
  const hook = useProjects()

  if (hook.selected) {
    return <ProjectDetail hook={hook} />
  }

  return (
    <ProjectList
      projects={hook.projects}
      loadingList={hook.loadingList}
      showCreate={hook.showCreate}
      setShowCreate={hook.setShowCreate}
      newName={hook.newName}
      setNewName={hook.setNewName}
      creating={hook.creating}
      createProject={hook.createProject}
      deleteProject={hook.deleteProject}
      openDetail={hook.openDetail}
    />
  )
}
