import { ElMessage } from 'element-plus'
import axios from 'axios'

export function handleApiError(error, prefix = '操作失败') {
  let msg = prefix
  if (error?.response) {
    msg = error.response.data?.error || `${prefix}: 服务器错误 (${error.response.status})`
  } else if (error?.request) {
    msg = `${prefix}: 网络请求失败，请检查网络连接`
  } else {
    msg = `${prefix}: ${error?.message || '未知错误'}`
  }
  ElMessage.error(msg)
  return msg
}

export function getDisplayName() {
  return localStorage.getItem('username') || localStorage.getItem('employee_id') || '用户'
}

export function getCurrentUserId() {
  return localStorage.getItem('user_id') || null
}

export async function fetchPatientArchive(patientId) {
  const userId = getCurrentUserId()
  const [infoRes, recordsRes] = await Promise.all([
    axios.post('/get_patient_by_id', { patient_id: patientId }),
    axios.post('/get_patient_records', { user_id: userId, patient_id: patientId })
  ])
  return {
    info: infoRes.data.patient || {},
    records: recordsRes.data.records || []
  }
}

export async function fetchPatients() {
  const userId = getCurrentUserId()
  const res = await axios.post('/get_patients', { user_id: userId })
  return res.data.patients || []
}

export async function fetchDashboardStats() {
  const userId = getCurrentUserId()
  const res = await axios.post('/get_dashboard_stats', { user_id: userId })
  return res.data || {}
}

export async function predictSingleFile(formData) {
  return axios.post('/predict', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
}

export async function predictSeries(formData) {
  return axios.post('/predict_series', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
}

export async function uploadCtPreview(formData) {
  return axios.post('/upload_ct_preview', formData, { headers: { 'Content-Type': 'multipart/form-data' } })
}

export async function detectSeries(seriesId, formData) {
  return axios.post(`/detect_series/${seriesId}`, formData, { headers: { 'Content-Type': 'multipart/form-data' } })
}

export async function generateReport(historyId, patientId) {
  return axios.post('/generate_report', { history_id: historyId, patient_id: patientId })
}

export async function saveMaskCorrection(payload) {
  return axios.post('/save_mask_correction', payload)
}

export async function getNoduleSliceList(seriesId, noduleId) {
  return axios.get(`/get_nodule_slice_list/${seriesId}/${noduleId}`)
}

export async function getNoduleSliceOverlay(seriesId, noduleId, sliceIdx) {
  return axios.get(`/get_nodule_slice_overlay/${seriesId}/${noduleId}/${sliceIdx}`, { responseType: 'blob' })
}

export async function getNoduleInfo(seriesId) {
  return axios.get(`/get_nodule_info/${seriesId}`)
}
