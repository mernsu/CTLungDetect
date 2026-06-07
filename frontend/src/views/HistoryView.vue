<template>
  <div v-cloak class="history-page">
    <el-card class="history-card">
      <template #header>
        <div class="card-header">
          <div class="header-left">
            <span class="header-title">诊断历史档案</span>
          </div>
          <div class="header-right">
            <el-popconfirm
              title="确定要清空所有记录吗？此操作不可恢复！"
              confirm-button-text="确定清空"
              cancel-button-text="取消"
              @confirm="clearAllHistory"
            >
              <template #reference>
                <el-button type="danger" plain :disabled="tableData.length === 0" size="small">清空记录</el-button>
              </template>
            </el-popconfirm>
            <el-button type="primary" link @click="fetchHistory">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16">
                <path d="M23 4v6h-6"/>
                <path d="M1 20v-6h6"/>
                <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>
              </svg>
            </el-button>
          </div>
        </div>
        <div class="filter-bar">
          <div class="filter-row">
            <div class="filter-item">
              <label>患者姓名</label>
              <el-input v-model="filters.patientName" placeholder="输入姓名" clearable size="small" style="width: 120px" />
            </div>
            <div class="filter-item">
              <label>建档号</label>
              <el-input v-model="filters.patientId" placeholder="输入建档号" clearable size="small" style="width: 110px" />
            </div>
            <div class="filter-item">
              <label>AI 诊断</label>
              <el-select v-model="filters.diagnosis" placeholder="全部" clearable size="small" style="width: 120px">
                <el-option label="恶性高风险" value="恶性高风险" />
                <el-option label="良性/未见结节" value="良性/未见结节" />
              </el-select>
            </div>
            <div class="filter-item">
              <label>归档状态</label>
              <el-select v-model="filters.archiveStatus" placeholder="全部" clearable size="small" style="width: 100px">
                <el-option label="已归档" value="已归档" />
                <el-option label="未归档" value="未归档" />
              </el-select>
            </div>
            <div class="filter-item">
              <label>日期范围</label>
              <el-date-picker v-model="filters.dateRange" type="daterange" size="small" range-separator="至" start-placeholder="开始" end-placeholder="结束" style="width: 190px" value-format="YYYY-MM-DD" />
            </div>
            <div class="filter-actions">
              <el-button type="primary" size="small" @click="applyFilters">搜索</el-button>
              <el-button size="small" @click="resetFilters">重置</el-button>
            </div>
          </div>
          <div class="filter-stats">
            共 <strong>{{ allHistoryData.length }}</strong> 条记录，筛选后显示 <strong>{{ filteredData.length }}</strong> 条
          </div>
        </div>
      </template>
      <div class="batch-actions" v-if="selectedRecords.length > 0">
        <span class="batch-count">已选择 <strong>{{ selectedRecords.length }}</strong> 项</span>
        <el-button type="primary" size="small" @click="batchGenerateReports">批量生成报告</el-button>
        <el-button type="warning" size="small" @click="batchArchiveRecords">批量归档</el-button>
        <el-button type="danger" size="small" @click="batchDeleteRecords">批量删除</el-button>
        <el-button size="small" @click="batchExportRecords">批量导出</el-button>
      </div>
      <el-table :data="pagedData" style="width: 100%" stripe v-loading="loading" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="40" />
        <el-table-column prop="created_at" label="诊断时间" width="160" />
        <el-table-column prop="patient_name" label="病人姓名" width="90">
          <template #default="scope">
            <span>{{ scope.row.patient_name || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="patient_id" label="建档号" width="110">
          <template #default="scope">
            <span>{{ scope.row.patient_id || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="filename" label="文件名" min-width="160" show-overflow-tooltip />
        <el-table-column prop="diagnosis" label="AI 诊断" width="110">
          <template #default="scope">
            <el-tag :type="scope.row.diagnosis === '恶性高风险' ? 'danger' : 'success'" size="small">
              {{ scope.row.diagnosis }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="archive_status" label="归档状态" width="90">
          <template #default="scope">
            <el-tag :type="scope.row.archive_status === '已归档' ? 'info' : 'warning'" size="small">
              {{ scope.row.archive_status || '未归档' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="scope">
            <div class="table-actions">
              <el-button v-if="scope.row.series_id" type="primary" size="small" link @click="view3D(scope.row.series_id, scope.row.id)">查看3D</el-button>
              <el-button v-if="scope.row.series_id" type="danger" size="small" link @click="view3DMesh(scope.row.series_id, scope.row.id)">3D重建</el-button>
              <el-button v-else type="primary" size="small" link @click="openImageHistory(scope.row.id)">查看影像</el-button>
              <el-button v-if="scope.row.patient_id" type="success" size="small" link @click="viewPatientArchive(scope.row.patient_id)">档案</el-button>
              <el-button type="info" size="small" link @click="generateReport(scope.row)" :loading="generatingReportId === scope.row.id">
                {{ scope.row.report_file_url ? '重新生成' : '生成报告' }}
              </el-button>
              <el-button v-if="scope.row.report_file_url" type="primary" size="small" link @click="downloadReport(scope.row.id)">下载</el-button>
              <el-button v-if="scope.row.archive_status !== '已归档'" type="warning" size="small" link @click="showArchiveConfirm(scope.row.id)">归档</el-button>
              <el-button v-else type="info" size="small" link @click="archiveRecord(scope.row.id)">取消归档</el-button>
              <el-popconfirm title="确定删除这条记录吗？" @confirm="deleteRecord(scope.row.id)">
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
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredData.length"
          layout="total, prev, pager, next"
          background
          small
        />
      </div>
    </el-card>

  <ImageHistoryDialog v-model="historyDialogVisible" :history-id="viewingHistoryId" @saved="onHistorySaved" />

  <el-dialog v-model="patientDialogVisible" title="病人档案详情" width="700px">
    <div v-if="patientLoading" style="text-align: center; padding: 40px;">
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

      <el-divider content-position="left">诊断记录</el-divider>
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
        <el-table-column label="操作" width="220">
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
              3D重建
            </el-button>
            <el-button 
              v-else
              type="primary" size="small" link @click="openImageHistory(scope.row.id)"
            >
              查看影像
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
    <div v-else style="text-align: center; padding: 40px; color: #8b958c;">
      未找到病人信息
    </div>
  </el-dialog>

  <el-dialog v-model="archiveConfirmVisible" title="归档确认" width="400px">
    <p style="text-align: center; font-size: 15px;">确定要将此记录归档吗？</p>
    <template #footer>
      <el-button @click="archiveConfirmVisible = false">取消</el-button>
      <el-button type="primary" @click="showKeyInput">确定归档</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="keyInputVisible" title="输入归档密钥" width="400px">
    <el-input
      v-model="archiveKey"
      type="password"
      placeholder="请输入归档密钥"
      show-password
      style="width: 100%;"
    />
    <template #footer>
      <el-button @click="keyInputVisible = false">取消</el-button>
      <el-button type="primary" @click="confirmArchive">确认</el-button>
    </template>
  </el-dialog>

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
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import { handleApiError } from '../utils/api'
import ImageHistoryDialog from '../components/ImageHistoryDialog.vue'

const tableData = ref([])
const allHistoryData = ref([])
const selectedRecords = ref([])
const handleSelectionChange = (selection) => { selectedRecords.value = selection }
const loading = ref(false)
const historyDialogVisible = ref(false)
const viewingHistoryId = ref('')

const batchGenerateReports = async () => {
  if (!selectedRecords.value.length) return
  const recordsWithoutReport = selectedRecords.value.filter(r => !r.report_file_url)
  if (!recordsWithoutReport.length) {
    ElMessage.info('所选记录均已已有报告')
    return
  }
  for (const record of recordsWithoutReport) {
    try {
      await axios.post('/generate_report', { history_id: record.id })
    } catch (error) { console.error('生成报告失败', record.id) }
  }
  ElMessage.success(`已为 ${recordsWithoutReport.length} 条记录生成报告`)
  fetchHistory()
}

const batchArchiveRecords = async () => {
  if (!selectedRecords.value.length) return
  for (const record of selectedRecords.value) {
    try {
      await axios.post('/archive_record', { record_id: record.id })
    } catch (error) { console.error('归档失败', record.id) }
  }
  ElMessage.success(`已归档 ${selectedRecords.value.length} 条记录`)
  fetchHistory()
}

const batchDeleteRecords = async () => {
  if (!selectedRecords.value.length) return
  const userId = localStorage.getItem('user_id')
  for (const record of selectedRecords.value) {
    try {
      await axios.post('/delete_record', { record_id: record.id, user_id: userId })
    } catch (error) { console.error('删除失败', record.id) }
  }
  ElMessage.success(`已删除 ${selectedRecords.value.length} 条记录`)
  fetchHistory()
}

const batchExportRecords = () => {
  const data = selectedRecords.value.map(r => ({
    诊断时间: r.created_at, 患者姓名: r.patient_name, 建档号: r.patient_id, 文件名: r.filename, 诊断结论: r.diagnosis, 归档状态: r.archive_status
  }))
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = 'history_export.json'; a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}

const filters = ref({
  patientName: '',
  patientId: '',
  diagnosis: '',
  archiveStatus: '',
  dateRange: null
})

const filteredData = computed(() => {
  let data = [...allHistoryData.value]
  if (filters.value.patientName) {
    data = data.filter(r => r.patient_name && r.patient_name.includes(filters.value.patientName))
  }
  if (filters.value.patientId) {
    data = data.filter(r => r.patient_id && r.patient_id.includes(filters.value.patientId))
  }
  if (filters.value.diagnosis) {
    data = data.filter(r => r.diagnosis === filters.value.diagnosis)
  }
  if (filters.value.archiveStatus) {
    data = data.filter(r => r.archive_status === filters.value.archiveStatus)
  }
  if (filters.value.dateRange && filters.value.dateRange.length === 2) {
    const [start, end] = filters.value.dateRange
    data = data.filter(r => {
      const d = r.created_at?.split(' ')[0]
      return d >= start && d <= end
    })
  }
  return data
})

const currentPage = ref(1)
const pageSize = 20

const pagedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredData.value.slice(start, start + pageSize)
})

const applyFilters = () => { currentPage.value = 1 }
const resetFilters = () => {
  filters.value = { patientName: '', patientId: '', diagnosis: '', archiveStatus: '', dateRange: null }
  currentPage.value = 1
}

const patientDialogVisible = ref(false)
const patientLoading = ref(false)
const recordsLoading = ref(false)
const currentPatient = ref(null)
const patientRecords = ref([])

const archiveConfirmVisible = ref(false)
const keyInputVisible = ref(false)
const archiveKey = ref('')
const pendingArchiveId = ref(null)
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

const fetchHistory = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    allHistoryData.value = []
    return
  }
  loading.value = true
  try {
    const res = await axios.post('/get_history', { user_id: userId })
    if (res.data.success) {
      allHistoryData.value = res.data.records.map(r => ({
        ...r,
        archive_status: r.is_archived ? '已归档' : '未归档'
      }))
    } else {
      ElMessage.error({
        message: res.data.error || '获取历史记录失败',
        duration: 3000
      })
    }
  } catch (error) {
    handleApiError(error, '获取历史记录失败')
  } finally {
    loading.value = false
  }
}

const deleteRecord = async (id) => {
  const userId = localStorage.getItem('user_id')
  try {
    const res = await axios.post('/delete_record', { record_id: id, user_id: userId })
    if (res.data.success) {
      ElMessage.success('记录已删除')
      fetchHistory()
    } else {
      ElMessage.error({
        message: res.data.error || '删除失败',
        duration: 3000
      })
    }
  } catch (error) {
    handleApiError(error, '删除失败')
  }
}

const clearAllHistory = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    return
  }
  try {
    const res = await axios.post('/clear_history', { user_id: userId })
    if (res.data.success) {
      ElMessage.success('所有记录已清空')
      tableData.value = []
    } else {
      ElMessage.error({
        message: res.data.error || '清空失败',
        duration: 3000
      })
    }
  } catch (error) {
    handleApiError(error, '清空失败')
  }
}

const archiveRecord = async (recordId) => {
  const record = tableData.value.find(r => r.id === recordId);
  const isArchived = record?.archive_status === '已归档';
  try {
    const res = await axios.post('/archive_record', {
      record_id: recordId,
      user_id: localStorage.getItem('user_id'),
      is_archived: !isArchived
    })
    if (res.data.success) {
      ElMessage.success(isArchived ? '已取消归档' : '已归档')
      fetchHistory()
    } else {
      ElMessage.error(res.data.error || '操作失败')
    }
  } catch (error) {
    ElMessage.error('操作请求失败')
  }
}

const showArchiveConfirm = (recordId) => {
  pendingArchiveId.value = recordId
  archiveConfirmVisible.value = true
}

const showKeyInput = () => {
  archiveConfirmVisible.value = false
  archiveKey.value = ''
  keyInputVisible.value = true
}

const confirmArchive = async () => {
  if (!archiveKey.value) {
    ElMessage.error('请输入归档密钥')
    return
  }
  try {
    const res = await axios.post('/verify_archive_key', { key: archiveKey.value, user_id: localStorage.getItem('user_id') })
    if (res.data.success) {
      keyInputVisible.value = false
      await archiveRecord(pendingArchiveId.value)
      pendingArchiveId.value = null
    } else {
      ElMessage.error('归档密钥错误')
    }
  } catch (e) {
    ElMessage.error('归档密钥验证失败')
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
  fetchHistory()
}

const viewPatientArchive = async (patientId) => {
  patientDialogVisible.value = true
  patientLoading.value = true
  recordsLoading.value = true
  currentPatient.value = null
  patientRecords.value = []

  try {
    const [patientRes, recordsRes] = await Promise.all([
      axios.post('/get_patient_by_id', { patient_id: patientId }),
      axios.post('/get_patient_records', { user_id: localStorage.getItem('user_id'), patient_id: patientId })
    ])
    if (patientRes.data.success) {
      currentPatient.value = patientRes.data.patient
    }
    if (recordsRes.data.success) {
      patientRecords.value = recordsRes.data.records
    }
  } catch (error) {
    handleApiError(error, '获取患者信息失败')
  } finally {
    patientLoading.value = false
    recordsLoading.value = false
  }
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
        const index = tableData.value.findIndex(r => r.id === row.id)
        if (index !== -1) {
          tableData.value[index].report_file_url = data.report_url
          tableData.value[index].report_pdf_url = data.pdf_url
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

const viewReportDetail = async (historyId) => {
  try {
    const res = await axios.get(`/get_report/${historyId}`)
    if (res.data.success) {
      currentReportPdfUrl.value = res.data.report_pdf_url || ''
      currentReportHistoryId.value = historyId
      streamingReportText.value = ''
      reportSteps.value = []
      reportStreaming.value = false
      reportDialogVisible.value = true
    } else {
      ElMessage.error(res.data.error || '获取报告失败')
    }
  } catch (error) {
    handleApiError(error, '获取报告失败')
  }
}

onMounted(() => {
  fetchHistory()
})
</script>

<style scoped>
.history-page {
  min-height: calc(100vh - 56px);
  padding: 12px 20px 24px;
  background: var(--bg);
}

.history-card {
  border-radius: 14px;
  border: 1px solid rgba(163,201,168,.15);
  box-shadow: 0 12px 32px rgba(163,201,168,.12);
  background: #fff;
}

.history-card :deep(.el-card__body) {
  padding: 8px 16px 10px;
}

.history-card :deep(.el-card__header) {
  padding: 10px 16px 6px;
  border-bottom: 1px solid rgba(36,48,66,.06);
}

.history-card :deep(.el-table) { font-size: 13px; }
.history-card :deep(.el-table th) { font-size: 13px; font-weight: 600; padding: 6px 0; }
.history-card :deep(.el-table td) { padding: 4px 0; }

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
  flex-shrink: 0;
}

.filter-bar {
  margin-top: 4px;
  padding-top: 4px;
  border-top: 1px solid rgba(36,48,66,0.05);
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  align-items: flex-end;
}

.filter-item { display: grid; gap: 1px; }
.filter-item label { font-size: 11px; color: #6b7280; font-weight: 500; }
.filter-actions { display: flex; gap: 4px; padding-bottom: 0; }
.filter-stats { margin-top: 4px; font-size: 11px; color: #6b7280; }
.filter-stats strong { color: #243042; }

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
  flex-wrap: wrap;
}

.file-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.report-preview {
  max-height: 70vh;
  overflow-y: auto;
  padding: 24px;
  background: #fff;
  border-radius: 8px;
  border: 1px solid #e8ecf0;
}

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
