<template>
  <el-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="查看影像"
    width="880px"
    top="2vh"
    destroy-on-close
    @opened="fetchHistory"
  >
    <div v-if="loading" class="history-loading">
      <el-icon class="is-loading" :size="32"><Loading /></el-icon>
      <span>加载影像数据...</span>
    </div>

    <div v-else-if="entries.length === 0" class="history-empty">
      <span v-if="reportUrl">仅有原始检测影像，暂无修正记录</span>
      <img v-if="reportUrl" :src="reportUrl" alt="原始影像" class="history-fallback-img" @click="previewImage(reportUrl)" />
      <span v-else>暂无影像数据</span>
    </div>

    <div v-else class="history-panel">
      <div class="history-info-bar">
        <span class="history-info-label">影像序列</span>
        <span class="history-info-value">{{ filename || seriesId || '-' }}</span>
        <span class="history-info-label">检测时间</span>
        <span class="history-info-value">{{ createdAt || '-' }}</span>
        <el-tag size="small" type="info" class="history-info-count">共 {{ entries.length }} 个版本</el-tag>
      </div>

      <div class="history-images-collection">
        <div
          v-for="(entry, idx) in entries"
          :key="entry.index"
          class="history-card"
          :class="{ 'is-latest': idx === entries.length - 1 }"
        >
          <div class="history-card-header">
            <span class="history-card-badge" :class="entry.type === 'original' ? 'card-badge-original' : 'card-badge-corrected'">
              {{ entry.type === 'original' ? '原始检测' : `修正 ${entry.index}` }}
            </span>
            <span class="history-card-time">{{ entry.timestamp }}</span>
            <el-tag v-if="entry.type !== 'original'" size="small" class="history-card-type-tag" :type="entry.type === 'add' ? 'success' : entry.type === 'remove' ? 'danger' : 'warning'">
              {{ entry.type === 'add' ? '新增区域' : entry.type === 'remove' ? '删除区域' : '边界修正' }}
            </el-tag>
          </div>

          <div v-if="entry.note" class="history-card-note">{{ entry.note }}</div>

          <div class="history-card-body">
            <div class="history-card-images">
              <div
                class="history-card-img-item"
                v-if="entry.overlay_preview_url || entry.overlay_base64"
              >
                <div class="history-card-img-label">
                  {{ entry.type === 'original' ? '检测影像' : '掩膜结果' }}
                </div>
                <div class="history-card-img-wrap">
                  <img
                    :src="entry.overlay_preview_url || entry.overlay_base64"
                    :alt="entry.type === 'original' ? '原始影像' : '修正结果'"
                    @click="previewImage(entry.overlay_preview_url || entry.overlay_base64)"
                  />
                </div>
              </div>
              <div
                class="history-card-img-item"
                v-if="entry.mask_preview_url || entry.mask_base64"
              >
                <div class="history-card-img-label">掩膜</div>
                <div class="history-card-img-wrap">
                  <img
                    :src="entry.mask_preview_url || entry.mask_base64"
                    alt="掩膜"
                    @click="previewImage(entry.mask_preview_url || entry.mask_base64)"
                  />
                </div>
              </div>
              <div
                class="history-card-img-item history-card-img-single"
                v-if="entry.type === 'original' && !entry.overlay_preview_url && !entry.overlay_base64 && reportUrl"
              >
                <div class="history-card-img-label">检测影像</div>
                <div class="history-card-img-wrap">
                  <img :src="reportUrl" alt="原始影像" @click="previewImage(reportUrl)" />
                </div>
              </div>
            </div>

            <div class="history-card-footer">
              <div class="history-card-stats">
                <span>恶性概率：<strong>{{ (entry.probability * 100).toFixed(1) }}%</strong></span>
                <span>诊断：<strong>{{ entry.diagnosis || (entry.lung_report && entry.lung_report.nodule_status_text) || '-' }}</strong></span>
              </div>
              <el-button type="primary" size="small" @click="openCorrection">
                手动修订
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">关闭</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="previewVisible" title="影像预览" width="60%" top="5vh">
    <div style="text-align: center; background: #000; padding: 10px; border-radius: 4px;">
      <img :src="previewSrc" alt="预览" style="max-width: 100%; max-height: 70vh;" />
    </div>
  </el-dialog>

  <CorrectionDialog
    v-model="correctionDialogVisible"
    :history-id="correctionHistoryId"
    :series-id="correctionSeriesId"
    :overlay-url="correctionOverlayUrl"
    @saved="onCorrectionSaved"
  />
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import { handleApiError } from '../utils/api'
import CorrectionDialog from './CorrectionDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  historyId: { type: [String, Number], default: '' }
})

const emit = defineEmits(['update:modelValue', 'saved'])

const loading = ref(false)
const entries = ref([])
const reportUrl = ref('')
const seriesId = ref('')
const filename = ref('')
const createdAt = ref('')

const previewVisible = ref(false)
const previewSrc = ref('')

const correctionDialogVisible = ref(false)
const correctionHistoryId = ref('')
const correctionSeriesId = ref('')
const correctionOverlayUrl = ref('')

const previewImage = (url) => {
  if (!url) return
  previewSrc.value = url
  previewVisible.value = true
}

const fetchHistory = async () => {
  if (!props.historyId) return
  loading.value = true
  entries.value = []
  try {
    const res = await axios.post('/get_correction_history', { history_id: props.historyId })
    const data = res?.data || res
    if (!data.success) {
      ElMessage.error(data.error || '获取历史失败')
      return
    }
    entries.value = data.correction_history || []
    reportUrl.value = data.report_url || ''
    seriesId.value = data.series_id || ''
    filename.value = data.filename || ''
    createdAt.value = data.created_at || ''
  } catch (error) {
    handleApiError(error, '获取修正历史失败')
  } finally {
    loading.value = false
  }
}

const openCorrection = () => {
  correctionHistoryId.value = props.historyId
  correctionSeriesId.value = seriesId.value
  const latest = entries.value[entries.value.length - 1]
  correctionOverlayUrl.value = (latest && (latest.overlay_preview_url || latest.overlay_base64)) || reportUrl.value || ''
  correctionDialogVisible.value = true
}

const onCorrectionSaved = (resData) => {
  emit('saved', resData)
  fetchHistory()
}
</script>

<style scoped>
.history-loading,
.history-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
  color: #8b958c;
  gap: 12px;
}

.history-fallback-img {
  max-width: 400px;
  max-height: 400px;
  border-radius: 8px;
  cursor: pointer;
  margin-top: 12px;
}

.history-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.history-info-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  background: #f0f5f1;
  border-radius: 8px;
  font-size: 13px;
  flex-wrap: wrap;
}

.history-info-label {
  color: #8b958c;
}

.history-info-value {
  color: #3b4a3f;
  font-weight: 500;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-info-count {
  margin-left: auto;
}

.history-images-collection {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: 16px;
}

.history-card {
  border: 1px solid rgba(163,201,168,.25);
  border-radius: 12px;
  background: #fff;
  overflow: hidden;
  transition: border-color .2s;
}

.history-card.is-latest {
  border-color: rgba(100, 160, 130, .45);
  box-shadow: 0 0 0 1px rgba(100, 160, 130, .15);
}

.history-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: #f8faf8;
  border-bottom: 1px solid rgba(163,201,168,.15);
  flex-wrap: wrap;
}

.history-card-badge {
  padding: 2px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
}

.card-badge-original {
  background: rgba(100, 160, 130, 0.15);
  color: #3b7a55;
}

.card-badge-corrected {
  background: rgba(239, 100, 97, 0.1);
  color: #d45a55;
}

.history-card-time {
  font-size: 11px;
  color: #8b958c;
}

.history-card-type-tag {
  margin-left: auto;
}

.history-card-note {
  font-size: 12px;
  color: #5a6a5e;
  padding: 6px 14px;
  background: rgba(163,201,168,.08);
  border-bottom: 1px solid rgba(163,201,168,.08);
}

.history-card-body {
  padding: 12px 14px;
}

.history-card-images {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.history-card-img-single {
  grid-column: 1 / -1;
}

.history-card-img-item {
  display: flex;
  flex-direction: column;
}

.history-card-img-label {
  font-size: 11px;
  color: #8b958c;
  margin-bottom: 4px;
}

.history-card-img-wrap {
  background: #000;
  border-radius: 6px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 1;
}

.history-card-img-wrap img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  cursor: pointer;
}

.history-card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid rgba(163,201,168,.1);
}

.history-card-stats {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12px;
  color: #5a6a5e;
}

.history-card-stats strong {
  color: #3b4a3f;
}
</style>