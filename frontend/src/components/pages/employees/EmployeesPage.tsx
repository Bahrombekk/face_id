import { useEmployees } from './useEmployees'
import EmployeeTable from './EmployeeTable'
import EmployeeDetailPanel from './EmployeeDetailPanel'
import EmployeeAddModal from './EmployeeAddModal'
import EmployeeImportModal from './EmployeeImportModal'

export default function EmployeesPage() {
  const e = useEmployees()

  return (
    <div className="space-y-6 animate-fade-in">
      <EmployeeTable
        employees={e.employees}
        total={e.total}
        allTotal={e.allTotal}
        lowTotal={e.lowTotal}
        noPhotoTotal={e.noPhotoTotal}
        viaApiTotal={e.viaApiTotal}
        page={e.page}
        loading={e.loading}
        activeTab={e.activeTab}
        searchInput={e.searchInput}
        search={e.search}
        deleting={e.deleting}
        reindexing={e.reindexing}
        reindexMsg={e.reindexMsg}
        clearingAll={e.clearingAll}
        onSetPage={e.setPage}
        onSetActiveTab={e.setActiveTab}
        onSetSearchInput={(v) => { e.setSearchInput(v); e.setSearch(v) }}
        onSearch={(q, pg, tab) => { e.setSearch(q); e.setPage(pg); e.load(q, pg, tab) }}
        onOpenDetail={e.openDetail}
        onDeleteEmp={e.deleteEmp}
        onReindexQuality={e.reindexQuality}
        onClearAll={e.clearAll}
        onOpenAddModal={e.openAddModal}
        onOpenImport={e.openImport}
        onDismissReindexMsg={() => e.setReindexMsg('')}
      />

      <EmployeeDetailPanel
        selected={e.selected}
        loadingDetail={e.loadingDetail}
        photoIdx={e.photoIdx}
        updatingPhoto={e.updatingPhoto}
        updateMsg={e.updateMsg}
        photoFileRef={e.photoFileRef}
        onSetPhotoIdx={e.setPhotoIdx}
        onSetSelected={e.setSelected}
        onHandleUpdatePhotoFile={e.handleUpdatePhotoFile}
        onDeleteEmp={e.deleteEmp}
      />

      <EmployeeAddModal
        addOpen={e.addOpen}
        addId={e.addId}
        addName={e.addName}
        addPhotoB64={e.addPhotoB64}
        addPhotoPreview={e.addPhotoPreview}
        adding={e.adding}
        addMsg={e.addMsg}
        addFileRef={e.addFileRef}
        onSetAddOpen={e.setAddOpen}
        onSetAddId={e.setAddId}
        onSetAddName={e.setAddName}
        onSetAddPhotoB64={e.setAddPhotoB64}
        onSetAddPhotoPreview={e.setAddPhotoPreview}
        onHandleAddFile={e.handleAddFile}
        onDoAdd={e.doAdd}
      />

      <EmployeeImportModal
        importOpen={e.importOpen}
        importTab={e.importTab}
        importJson={e.importJson}
        jsonFileName={e.jsonFileName}
        parsedEmployees={e.parsedEmployees}
        parseError={e.parseError}
        importProgress={e.importProgress}
        importResults={e.importResults}
        importDone={e.importDone}
        importGood={e.importGood}
        importLow={e.importLow}
        importErr={e.importErr}
        importPct={e.importPct}
        jsonFileRef={e.jsonFileRef}
        onSetImportOpen={e.setImportOpen}
        onSetImportTab={e.setImportTab}
        onSetImportJson={e.setImportJson}
        onSetJsonFileName={e.setJsonFileName}
        onSetParsedEmployees={e.setParsedEmployees}
        onSetParseError={e.setParseError}
        onHandleJsonFile={e.handleJsonFile}
        onParseJsonContent={e.parseJsonContent}
        onDoImport={e.doImport}
        onOpenImport={e.openImport}
      />
    </div>
  )
}
