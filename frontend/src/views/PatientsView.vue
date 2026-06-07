<template>
  <div v-cloak class="patients-page">
    <el-card class="patients-card">
      <template #header>
        <div class="card-header">
          <div class="header-left">
            <span class="header-title">病人管理</span>
          </div>
          <div class="header-right">
            <el-input
              v-model="searchQuery"
              placeholder="搜索姓名或建档号"
              prefix-icon="Search"
              class="search-input"
              clearable
              @keyup.enter="handleSearch"
              @clear="handleSearch"
            />
            <el-button type="primary" @click="showAddDialog">添加病人</el-button>
          </div>
        </div>
        <div class="filter-section">
          <el-form :inline="true" :model="filterForm" class="filter-form">
            <el-form-item label="年龄">
              <el-input-number v-model="filterForm.ageMin" :min="0" :max="150" size="small" placeholder="最小" style="width: 80px" />
              <span class="age-sep">-</span>
              <el-input-number v-model="filterForm.ageMax" :min="0" :max="150" size="small" placeholder="最大" style="width: 80px" />
            </el-form-item>
            <el-form-item label="肺部状态">
              <el-select v-model="filterForm.lungStatus" placeholder="全部" clearable size="small" style="width: 140px">
                <el-option label="恶性高风险" value="恶性高风险" />
                <el-option label="良性肺结节" value="良性肺结节" />
                <el-option label="正常" value="正常" />
              </el-select>
            </el-form-item>
            <el-form-item label="建档时间">
              <el-date-picker
                v-model="filterForm.dateRange"
                type="daterange"
                size="small"
                range-separator="至"
                start-placeholder="开始"
                end-placeholder="结束"
                style="width: 200px"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" size="small" @click="handleFilter">筛选</el-button>
              <el-button size="small" @click="resetFilters">重置</el-button>
            </el-form-item>
          </el-form>
        </div>
      </template>

      <div class="batch-actions" v-if="selectedPatients.length > 0">
        <span class="batch-count">已选择 <strong>{{ selectedPatients.length }}</strong> 项</span>
        <el-button type="danger" size="small" @click="batchDeletePatients">批量删除</el-button>
        <el-button size="small" @click="batchExportPatients">批量导出</el-button>
      </div>

      <el-table :data="pagedPatients" style="width: 100%" stripe v-loading="loading" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="40" />
        <el-table-column prop="patient_id" label="建档号" width="120" />
        <el-table-column prop="name" label="姓名" width="90" />
        <el-table-column prop="gender" label="性别" width="60" />
        <el-table-column prop="age" label="年龄" width="60">
          <template #default="scope">
            <span>{{ scope.row.age || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="phone" label="电话" width="120" />
        <el-table-column prop="lung_status" label="肺部状态" min-width="120" show-overflow-tooltip />
        <el-table-column prop="created_at" label="建档时间" width="160" />
        <el-table-column label="操作" width="210" fixed="right">
          <template #default="scope">
            <div class="table-actions">
              <el-button type="primary" size="small" link @click="showEditDialog(scope.row)">编辑</el-button>
              <el-button type="success" size="small" link @click="viewPatientArchive(scope.row.patient_id)">查看档案</el-button>
              <el-popconfirm title="确定删除这条病人记录吗？" @confirm="deletePatient(scope.row.patient_id)">
                <template #reference>
                  <el-button type="danger" size="small" link>删除</el-button>
                </template>
              </el-popconfirm>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="patientCurrentPage"
          :page-size="patientPageSize"
          :total="filteredPatients.length"
          layout="total, prev, pager, next"
          background
          small
        />
      </div>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="600px">
      <el-form :model="patientForm" label-width="100px">
        <el-form-item label="姓名">
          <el-input v-model="patientForm.name" placeholder="请输入姓名" />
        </el-form-item>
        <el-form-item label="性别">
          <el-select v-model="patientForm.gender" placeholder="请选择性别" style="width: 100%">
            <el-option label="男" value="男" />
            <el-option label="女" value="女" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="年龄">
          <el-input-number v-model="patientForm.age" :min="0" :max="150" style="width: 100%" />
        </el-form-item>
        <el-form-item label="电话号码">
          <el-input v-model="patientForm.phone" placeholder="请输入电话号码" />
        </el-form-item>
        <el-form-item label="家庭住址">
          <el-input v-model="patientForm.address" type="textarea" :rows="2" placeholder="请输入家庭住址" />
        </el-form-item>
        <el-form-item label="肺部状态">
          <el-input v-model="patientForm.lung_status" placeholder="请输入肺部状态" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="patientForm.notes" type="textarea" :rows="3" placeholder="请输入备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="savePatient" :loading="saveLoading">
          保存
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="archiveDialogVisible" title="病人档案详情" width="800px">
      <div v-if="archiveLoading" style="text-align: center; padding: 40px;">
        <el-icon class="is-loading" :size="32"><Loading /></el-icon>
        <p style="margin-top: 12px; color: #8b958c;">加载中...</p>
      </div>
      <div v-else-if="currentPatient">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="建档号">{{ currentPatient.patient_id }}</el-descriptions-item>
          <el-descriptions-item label="姓名">{{ currentPatient.name }}</el-descriptions-item>
          <el-descriptions-item label="性别">{{ currentPatient.gender }}</el-descriptions-item>
          <el-descriptions-item label="年龄">{{ currentPatient.age || '-' }}</el-descriptions-item>
          <el-descriptions-item label="电话">{{ currentPatient.phone }}</el-descriptions-item>
          <el-descriptions-item label="地址">{{ currentPatient.address || '-' }}</el-descriptions-item>
          <el-descriptions-item label="肺部状况" :span="2">{{ currentPatient.lung_status || '-' }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ currentPatient.notes || '-' }}</el-descriptions-item>
          <el-descriptions-item label="建档时间">{{ currentPatient.created_at }}</el-descriptions-item>
        </el-descriptions>

        <el-divider content-position="left">诊断记录与影像</el-divider>
        <el-table :data="patientRecords" style="width: 100%" max-height="300" v-loading="recordsLoading">
          <el-table-column prop="created_at" label="诊断时间" width="160" />
          <el-table-column prop="filename" label="文件名" min-width="150" />
          <el-table-column prop="diagnosis" label="诊断结论" width="120">
            <template #default="scope">
              <el-tag :type="scope.row.diagnosis === '恶性高风险' ? 'danger' : 'success'" size="small">
                {{ scope.row.diagnosis }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="archive_status" label="归档状态" width="100">
            <template #default="scope">
              <el-tag :type="scope.row.archive_status === '已归档' ? 'info' : 'warning'" size="small">
                {{ scope.row.archive_status || '未归档' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" min-width="250">
            <template #default="scope">
              <el-button 
                v-if="scope.row.series_id"
                type="primary" 
                size="small" 
                link 
                @click="view3D(scope.row.series_id, scope.row.id)"
              >
                查看3D影像
              </el-button>
              <el-button 
                v-if="scope.row.series_id"
                type="danger" 
                size="small" 
                link 
                @click="view3DMesh(scope.row.series_id, scope.row.id)"
              >
                3D肺部重建
              </el-button>
              <el-button 
                v-else
                type="primary" 
                size="small" 
                link 
                @click="openImageHistory(scope.row.id)"
                :disabled="!scope.row.id"
              >
                查看影像
              </el-button>
              <el-button 
                type="info" 
                size="small" 
                link 
                @click="generateReport(scope.row)"
                :loading="generatingReportId === scope.row.id"
              >
                {{ scope.row.report_file_url ? '重新生成报告' : '生成报告' }}
              </el-button>
              <el-button
                v-if="scope.row.report_file_url"
                type="primary"
                size="small"
                link
                @click="downloadReport(scope.row.id)"
              >
                下载报告
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div v-else style="text-align: center; padding: 40px; color: #8b958c;">
        未找到病人信息
      </div>
    </el-dialog>

    <ImageHistoryDialog v-model="historyDialogVisible" :history-id="viewingHistoryId" @saved="onHistorySaved" />

    <el-dialog v-model="reportDialogVisible" title="AI检测报告" width="70%" top="5vh" destroy-on-close @closed="closeReportDialog">
      <div class="report-preview">
        <div v-if="reportSteps.length" class="report-steps-bar">
          <div v-for="step in reportSteps" :key="step.id" class="report-step-tag" :class="step.status">
            <span class="step-dot" :class="step.status"></span>
            <span>{{ step.label }}</span>
          </div>
        </div>

        <div v-if="streamingReportText" class="streaming-report-box">
          <div class="streaming-report-content" v-html="renderedStreamingReport"></div>
          <div v-if="reportStreaming" class="streaming-cursor">|</div>
        </div>

        <div v-if="currentReportPdfUrl" class="pdf-viewer-container">
          <iframe :src="currentReportPdfUrl" class="pdf-iframe" frameborder="0"></iframe>
        </div>

        <div v-if="!streamingReportText && !currentReportPdfUrl && !reportStreaming" class="empty-preview-box">
          <p>报告生成中，请稍候...</p>
        </div>
      </div>
      <template #footer>
        <el-button @click="reportDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="downloadReport(currentReportHistoryId)" :disabled="!currentReportPdfUrl" style="margin-left: 12px;">下载 PDF 报告</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import { handleApiError } from '../utils/api'
import ImageHistoryDialog from '../components/ImageHistoryDialog.vue'

const loading = ref(false)
const dialogVisible = ref(false)
const dialogTitle = ref('添加病人')
const saveLoading = ref(false)
const originalPatients = ref([])

const archiveDialogVisible = ref(false)
const archiveLoading = ref(false)
const recordsLoading = ref(false)
const currentPatient = ref(null)
const patientRecords = ref([])

const historyDialogVisible = ref(false)
const viewingHistoryId = ref('')
const generatingReportId = ref(null)
const reportDialogVisible = ref(false)
const currentReportPdfUrl = ref('')
const currentReportHistoryId = ref(null)
const reportStreaming = ref(false)
const streamingReportText = ref('')
const reportSteps = ref([])
const renderedStreamingReport = computed(() => {
  if (!streamingReportText.value) return ''
  return streamingReportText.value
    .replace(/^### (.+)$/gm, '<h4 class="rpt-h4">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 class="rpt-h3">$1</h3>')
    .replace(/^# (.+)$/gm, '<h2 class="rpt-h2">$1</h2>')
    .replace(/^---$/gm, '<hr class="rpt-hr">')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
})

const searchQuery = ref('')
const selectedPatients = ref([])
const patientCurrentPage = ref(1)
const patientPageSize = 20
const filterForm = reactive({
  ageMin: null,
  ageMax: null,
  lungStatus: '',
  dateRange: null
})
const filteredPatients = computed(() => {
  let data = [...originalPatients.value]
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    data = data.filter(p => (p.name && p.name.toLowerCase().includes(q)) || (p.patient_id && p.patient_id.toLowerCase().includes(q)))
  }
  if (filterForm.ageMin !== null) data = data.filter(p => p.age && p.age >= filterForm.ageMin)
  if (filterForm.ageMax !== null) data = data.filter(p => p.age && p.age <= filterForm.ageMax)
  if (filterForm.lungStatus) data = data.filter(p => p.lung_status === filterForm.lungStatus)
  if (filterForm.dateRange && filterForm.dateRange.length === 2) {
    const [start, end] = filterForm.dateRange
    data = data.filter(p => { const d = p.created_at?.split(' ')[0]; return d >= start && d <= end })
  }
  return data
})
const pagedPatients = computed(() => {
  const start = (patientCurrentPage.value - 1) * patientPageSize
  return filteredPatients.value.slice(start, start + patientPageSize)
})
const handleSelectionChange = (selection) => { selectedPatients.value = selection }
const batchDeletePatients = async () => {
  if (!selectedPatients.value.length) return
  try {
    for (const p of selectedPatients.value) {
      await axios.post('/delete_patient', { patient_id: p.patient_id })
    }
    ElMessage.success(`已删除 ${selectedPatients.value.length} 位病人`)
    selectedPatients.value = []
    getPatients()
  } catch (error) { handleApiError(error, '批量删除失败') }
}
const batchArchivePatients = async () => {
  ElMessage.info('批量归档功能开发中')
}
const batchExportPatients = () => {
  const data = selectedPatients.value.map(p => ({
    建档号: p.patient_id, 姓名: p.name, 性别: p.gender, 年龄: p.age, 电话: p.phone, 肺部状态: p.lung_status, 建档时间: p.created_at
  }))
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = 'patients_export.json'; a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}

const patientForm = reactive({
  patient_id: '',
  name: '',
  gender: '',
  age: null,
  phone: '',
  address: '',
  lung_status: '',
  notes: ''
})

const getPatients = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    return
  }

  loading.value = true
  try {
    const res = await axios.post('/get_patients', { user_id: userId })
    if (res.data.success) {
      const patients = res.data.patients || []
      originalPatients.value = patients
      if (patients.length === 0) {
        ElMessage.info('当前用户暂无病人记录')
      }
    } else {
      ElMessage.error(res.data.error || '获取病人列表失败')
    }
  } catch (error) {
    handleApiError(error, '获取病人列表失败')
  } finally {
    loading.value = false
  }
}

const showAddDialog = () => {
  dialogTitle.value = '添加病人'
  patientForm.patient_id = ''
  patientForm.name = ''
  patientForm.gender = ''
  patientForm.age = null
  patientForm.phone = ''
  patientForm.address = ''
  patientForm.lung_status = ''
  patientForm.notes = ''
  dialogVisible.value = true
}

const showEditDialog = (patient) => {
  dialogTitle.value = '编辑病人'
  patientForm.patient_id = patient.patient_id
  patientForm.name = patient.name
  patientForm.gender = patient.gender
  patientForm.age = patient.age
  patientForm.phone = patient.phone
  patientForm.address = patient.address
  patientForm.lung_status = patient.lung_status
  patientForm.notes = patient.notes
  dialogVisible.value = true
}

const savePatient = async () => {
  if (!patientForm.name) {
    ElMessage.warning('姓名不能为空')
    return
  }

  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    return
  }

  saveLoading.value = true
  try {
    let url, data
    if (patientForm.patient_id) {
      url = '/update_patient'
      data = {
        patient_id: patientForm.patient_id,
        name: patientForm.name,
        gender: patientForm.gender,
        age: patientForm.age,
        phone: patientForm.phone,
        address: patientForm.address,
        lung_status: patientForm.lung_status,
        notes: patientForm.notes
      }
    } else {
      url = '/add_patient'
      data = {
        user_id: userId,
        name: patientForm.name,
        gender: patientForm.gender,
        age: patientForm.age,
        phone: patientForm.phone,
        address: patientForm.address,
        lung_status: patientForm.lung_status,
        notes: patientForm.notes
      }
    }

    const res = await axios.post(url, data)
    if (res.data.success) {
      ElMessage.success(patientForm.patient_id ? '病人信息更新成功' : '病人信息添加成功')
      dialogVisible.value = false
      getPatients()
    } else {
      ElMessage.error(res.data.error || '保存病人信息失败')
    }
  } catch (error) {
    handleApiError(error, '保存病人信息失败')
  } finally {
    saveLoading.value = false
  }
}

const deletePatient = async (patientId) => {
  try {
    const res = await axios.post('/delete_patient', { patient_id: patientId })
    if (res.data.success) {
      ElMessage.success('病人信息删除成功')
      getPatients()
    } else {
      ElMessage.error(res.data.error || '删除病人信息失败')
    }
  } catch (error) {
    handleApiError(error, '删除病人信息失败')
  }
}

const viewPatientArchive = async (patientId) => {
  archiveDialogVisible.value = true
  archiveLoading.value = true
  recordsLoading.value = true
  currentPatient.value = null
  patientRecords.value = []

  const userId = localStorage.getItem('user_id')

  try {
    const [patientRes, recordsRes] = await Promise.all([
      axios.post('/get_patient_by_id', { patient_id: patientId }),
      axios.post('/get_patient_records', { user_id: userId, patient_id: patientId })
    ])
    if (patientRes.data.success) {
      currentPatient.value = patientRes.data.patient
    }
    if (recordsRes.data.success) {
      patientRecords.value = recordsRes.data.records.map(r => ({
        ...r,
        archive_status: r.is_archived ? '已归档' : '未归档'
      }))
    }
  } catch (error) {
    handleApiError(error, '获取患者信息失败')
  } finally {
    archiveLoading.value = false
    recordsLoading.value = false
  }
}

const view3D = (seriesId, historyId) => {
  window.open(`/static/viewer3d.html?series_id=${seriesId}&history_id=${historyId || ''}`, '_blank')
}

const view3DMesh = (seriesId, historyId) => {
  window.open(`/static/viewer3d_mesh.html?series_id=${seriesId}&history_id=${historyId || ''}`, '_blank')
}

const openImageHistory = (historyId) => {
  viewingHistoryId.value = historyId
  historyDialogVisible.value = true
}

const onHistorySaved = () => {
  getPatients()
}

const closeReportDialog = () => {
  reportStreaming.value = false
  streamingReportText.value = ''
  reportSteps.value = []
}

const generateReport = async (row) => {
  generatingReportId.value = row.id
  reportStreaming.value = true
  streamingReportText.value = ''
  reportSteps.value = []
  currentReportPdfUrl.value = ''
  currentReportHistoryId.value = row.id
  reportDialogVisible.value = true

  const baseUrl = window.location.origin
  const eventSource = new EventSource(`${baseUrl}/generate_report_stream?history_id=${row.id}`)

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.type === 'step') {
        const existing = reportSteps.value.find(s => s.id === data.step)
        if (existing) {
          existing.status = data.status
        } else {
          reportSteps.value.push({ id: data.step, label: data.label, status: data.status })
        }
      } else if (data.type === 'chunk') {
        streamingReportText.value += data.content
      } else if (data.type === 'done') {
        reportStreaming.value = false
        currentReportPdfUrl.value = data.pdf_url || ''
        const index = patientRecords.value.findIndex(r => r.id === row.id)
        if (index !== -1) {
          patientRecords.value[index].report_file_url = data.report_url
          patientRecords.value[index].report_pdf_url = data.pdf_url
        }
        eventSource.close()
        generatingReportId.value = null
        ElMessage.success('PDF 报告已生成')
      } else if (data.type === 'error') {
        reportStreaming.value = false
        eventSource.close()
        generatingReportId.value = null
        ElMessage.error(data.message || '报告生成失败')
      }
    } catch (e) {
      console.error('SSE parse error:', e)
    }
  }

  eventSource.onerror = () => {
    reportStreaming.value = false
    eventSource.close()
    generatingReportId.value = null
    if (!currentReportPdfUrl.value) {
      ElMessage.error('报告生成连接中断，请重试')
    }
  }
}

const downloadReport = (historyId) => {
  window.open(`/download_report/${historyId}?format=pdf`, '_blank')
}

const resetFilters = () => {
  searchQuery.value = ''
  filterForm.ageMin = null
  filterForm.ageMax = null
  filterForm.lungStatus = ''
  filterForm.dateRange = null
  patientCurrentPage.value = 1
}

const handleSearch = () => { patientCurrentPage.value = 1 }
const handleFilter = () => { patientCurrentPage.value = 1 }

onMounted(() => {
  getPatients()
})
</script>

<style scoped>
.patients-page {
  min-height: calc(100vh - 56px);
  padding: 12px 20px 24px;
  background: var(--bg);
}

.patients-card {
  border-radius: 14px;
  border: 1px solid rgba(36,48,66,0.08);
  box-shadow: 0 12px 32px rgba(36,48,66,0.06);
  background: #fff;
}

.patients-card :deep(.el-card__body) {
  padding: 8px 16px 10px;
}

.patients-card :deep(.el-card__header) {
  padding: 10px 16px 6px;
  border-bottom: 1px solid rgba(36,48,66,0.06);
}

.patients-card :deep(.el-table) { font-size: 13px; }
.patients-card :deep(.el-table th) { font-size: 13px; font-weight: 600; padding: 6px 0; }
.patients-card :deep(.el-table td) { padding: 4px 0; }

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.header-title {
  font-size: 16px;
  font-weight: 700;
  color: #243042;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  justify-content: flex-end;
}

.search-input {
  width: 200px;
}

.filter-section {
  margin-top: 4px;
  padding-top: 4px;
  border-top: 1px solid rgba(36,48,66,0.05);
}

.filter-form {
  display: flex;
  align-items: center;
  gap: 2px 8px;
  flex-wrap: wrap;
}

.filter-form :deep(.el-form-item) {
  margin-bottom: 2px;
}

.filter-form :deep(.el-form-item__label) {
  font-size: 12px;
}

.age-sep {
  margin: 0 3px;
  color: #9ca3af;
}

.batch-actions {
  margin: 4px 0;
  padding: 6px 12px;
  border-radius: 8px;
  background: rgba(243,248,244,.82);
  border: 1px solid rgba(163,201,168,.16);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.batch-count { font-size: 12px; color: #6b7280; }
.batch-count strong { color: #243042; }

.pagination-wrap {
  display: flex;
  justify-content: center;
  padding: 6px 0 2px;
  flex-shrink: 0;
}

.table-actions {
  display: flex;
  gap: 2px;
  align-items: center;
}

@media (max-width: 1200px) {
  .card-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .header-right {
    width: 100%;
    justify-content: flex-start;
  }
}

.report-preview { max-height: 70vh; overflow-y: auto; padding: 24px; background: #fff; border-radius: 8px; border: 1px solid #e8ecf0; }
.pdf-viewer-container { width: 100%; min-height: 600px; }
.pdf-iframe { width: 100%; height: 65vh; border: none; border-radius: 4px; }
.empty-preview-box { min-height: 400px; display: flex; align-items: center; justify-content: center; color: #8b958c; font-size: 15px; }

.report-steps-bar { display: flex; gap: 10px; flex-wrap: wrap; padding: 10px 14px; background: rgba(243,248,244,.7); border-radius: 12px; margin-bottom: 12px; }
.report-step-tag { display: flex; align-items: center; gap: 6px; font-size: 13px; color: #8b958c; padding: 4px 10px; border-radius: 20px; background: rgba(255,255,255,.7); border: 1px solid rgba(163,201,168,.2); }
.report-step-tag.done { color: #2e7d32; border-color: rgba(46,125,50,.3); background: rgba(232,245,233,.8); }
.report-step-tag.running { color: #1565c0; border-color: rgba(21,101,192,.3); background: rgba(227,242,253,.8); }
.step-dot { width: 8px; height: 8px; border-radius: 50%; background: #ccc; }
.step-dot.done { background: #4caf50; }
.step-dot.running { background: #2196f3; animation: pulse-dot 1s infinite; }

.streaming-report-box { max-height: 50vh; overflow-y: auto; padding: 20px 24px; background: #fff; border-radius: 12px; border: 1px solid rgba(163,201,168,.16); font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif; line-height: 1.8; color: #333; font-size: 14px; margin-bottom: 12px; }
.streaming-report-content { white-space: pre-wrap; word-break: break-word; }
.streaming-cursor { display: inline; color: #2196f3; font-weight: 700; animation: blink 1s step-end infinite; }

@keyframes pulse-dot { 0%, 100% { opacity: 1; } 50% { opacity: .4; } }
@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }

.streaming-report-content :deep(.rpt-h2) { font-size: 20px; font-weight: 700; color: #1e5078; margin: 20px 0 12px; padding-bottom: 6px; border-bottom: 2px solid #1e5078; }
.streaming-report-content :deep(.rpt-h3) { font-size: 16px; font-weight: 600; color: #2a6496; margin: 16px 0 8px; }
.streaming-report-content :deep(.rpt-h4) { font-size: 14px; font-weight: 600; color: #3a7ab5; margin: 12px 0 6px; }
.streaming-report-content :deep(.rpt-hr) { border: none; border-top: 1px solid #e0e0e0; margin: 16px 0; }
</style>