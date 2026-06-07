<template>
  <div class="apikeys-page">
    <div class="page-header">
      <div class="page-header-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4"/>
        </svg>
      </div>
      <div>
        <h1 class="page-title">API Key 管理</h1>
        <p class="page-subtitle">管理模型提供商的 API Key 与查看用量统计</p>
      </div>
    </div>

    <div v-if="loading" class="loading-state">
      <el-icon class="is-loading"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg></el-icon>
      <span>加载中...</span>
    </div>

    <div v-else class="providers-grid">
      <div v-for="provider in providers" :key="provider.provider_key" class="provider-card">
        <div class="provider-card-header">
          <div class="provider-info">
            <div class="provider-name-row">
              <span class="provider-name">{{ provider.provider_name }}</span>
              <span class="provider-env-tag">{{ provider.env_key }}</span>
              <span v-if="provider.hasKey" class="provider-status configured">已配置</span>
              <span v-else class="provider-status unconfigured">未配置</span>
            </div>
            <p class="provider-desc">{{ provider.description }}</p>
          </div>
        </div>

        <div class="provider-card-body">
          <div class="apikey-section">
            <label class="apikey-label">API Key</label>
            <div class="apikey-input-row">
              <el-input
                v-model="provider.inputKey"
                type="password"
                show-password
                :placeholder="'输入 ' + provider.env_key"
                :disabled="provider.saving"
                class="apikey-input"
              />
            </div>

            <div v-if="provider.hasKey && !provider.editing" class="apikey-masked-row">
              <code class="apikey-masked-value">{{ provider.masked }}</code>
              <el-button type="primary" plain size="small" @click="copyApiKey(provider)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="btn-icon"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
                复制
              </el-button>
              <el-button type="warning" plain size="small" @click="provider.editing = true; provider.inputKey = ''">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="btn-icon"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
                修改
              </el-button>
              <el-button type="danger" plain size="small" @click="deleteApiKey(provider)" :loading="provider.deleting">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="btn-icon"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
                删除
              </el-button>
            </div>

            <div v-if="!provider.hasKey || provider.editing" class="apikey-save-row">
              <el-button type="primary" size="small" @click="saveApiKey(provider)" :loading="provider.saving">
                {{ provider.editing ? '更新' : '保存' }}
              </el-button>
              <el-button v-if="provider.editing" size="small" @click="provider.editing = false; provider.inputKey = ''">取消</el-button>
            </div>
          </div>

          <div class="models-section">
            <label class="models-label">可用模型</label>
            <div class="models-list">
              <div v-for="model in provider.models" :key="model.model_key" class="model-item">
                <div class="model-item-left">
                  <span class="model-item-name">{{ model.model_name }}</span>
                  <span class="model-item-key">{{ model.model_key }}</span>
                </div>
                <div class="model-item-right">
                  <span class="model-item-desc">{{ model.description }}</span>
                </div>
              </div>
            </div>
          </div>

          <div v-if="provider.usage && provider.usage.models.length > 0" class="usage-section">
            <label class="usage-label">用量统计</label>
            <div class="usage-chart">
              <div class="usage-chart-header">
                <span class="uch-col-model">模型</span>
                <span class="uch-col-bar">请求次数</span>
                <span class="uch-col-bar">Token 用量</span>
                <span class="uch-col-time">最近使用</span>
              </div>
              <div v-for="stat in provider.usage.models" :key="stat.model_key" class="usage-chart-row">
                <span class="uch-col-model">{{ getModelName(provider, stat.model_key) }}</span>
                <div class="uch-col-bar">
                  <div class="bar-track">
                    <div
                      class="bar-fill bar-requests"
                      :style="{ width: getBarPercent(provider.usage.models, stat, 'request_count') + '%' }"
                    ></div>
                  </div>
                  <span class="bar-value">{{ stat.request_count }}</span>
                </div>
                <div class="uch-col-bar">
                  <div class="bar-track">
                    <div
                      class="bar-fill bar-tokens"
                      :style="{ width: getBarPercent(provider.usage.models, stat, 'total_tokens') + '%' }"
                    ></div>
                  </div>
                  <span class="bar-value">{{ formatTokens(stat.total_tokens) }}</span>
                </div>
                <span class="uch-col-time">{{ stat.last_used_at || '-' }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'

const loading = ref(true)
const providers = reactive([])

const userId = () => {
  const uid = localStorage.getItem('user_id')
  return uid ? parseInt(uid) : null
}

const getModelName = (provider, modelKey) => {
  const model = provider.models.find(m => m.model_key === modelKey)
  return model ? model.model_name : modelKey
}

const formatTokens = (tokens) => {
  if (tokens >= 1000000) return (tokens / 1000000).toFixed(1) + 'M'
  if (tokens >= 1000) return (tokens / 1000).toFixed(1) + 'K'
  return String(tokens)
}

const getBarPercent = (models, current, field) => {
  const max = Math.max(...models.map(m => m[field] || 0), 1)
  return Math.round((current[field] || 0) / max * 100)
}

const loadData = async () => {
  loading.value = true
  try {
    const uid = userId()
    const [modelsRes, keysRes, statsRes] = await Promise.all([
      axios.get('/get_available_models'),
      axios.post('/get_user_api_keys', { user_id: uid }),
      axios.post('/get_api_usage_stats', { user_id: uid })
    ])

    const providersData = modelsRes.data.providers || []
    const keysData = keysRes.data.keys || {}
    const statsData = statsRes.data.stats || {}

    providers.length = 0
    for (const p of providersData) {
      const keyInfo = keysData[p.provider_key] || { has_key: false, masked: '' }
      providers.push({
        provider_key: p.provider_key,
        provider_name: p.provider_name,
        env_key: p.env_key,
        description: p.models.map(m => m.model_name).join(' / '),
        models: p.models,
        hasKey: keyInfo.has_key,
        masked: keyInfo.masked,
        inputKey: '',
        editing: false,
        saving: false,
        deleting: false,
        usage: statsData[p.provider_key] || null
      })
    }
  } catch (e) {
    ElMessage.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

const saveApiKey = async (provider) => {
  if (!provider.inputKey.trim()) {
    ElMessage.warning('请输入 API Key')
    return
  }
  provider.saving = true
  try {
    const res = await axios.post('/save_api_key', {
      user_id: userId(),
      provider_name: provider.provider_key,
      api_key: provider.inputKey.trim()
    })
    if (res.data.success) {
      ElMessage.success(provider.editing ? 'API Key 已更新' : 'API Key 已保存')
      provider.editing = false
      provider.inputKey = ''
      await loadData()
    } else {
      ElMessage.error(res.data.error || '保存失败')
    }
  } catch (e) {
    ElMessage.error('保存失败')
  } finally {
    provider.saving = false
  }
}

const copyApiKey = async (provider) => {
  try {
    const res = await axios.post('/get_user_api_keys_raw', {
      user_id: userId(),
      provider_name: provider.provider_key
    })
    if (res.data.success && res.data.api_key) {
      await navigator.clipboard.writeText(res.data.api_key)
      ElMessage.success('API Key 已复制到剪贴板')
    } else {
      ElMessage.error('获取 API Key 失败')
    }
  } catch (e) {
    ElMessage.error('复制失败')
  }
}

const deleteApiKey = async (provider) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除 ${provider.provider_name} 的 API Key 吗？删除后使用该提供商的模型将回退到环境变量。`,
      '确认删除',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
    provider.deleting = true
    const res = await axios.post('/delete_api_key', {
      user_id: userId(),
      provider_name: provider.provider_key
    })
    if (res.data.success) {
      ElMessage.success('API Key 已删除')
      await loadData()
    } else {
      ElMessage.error(res.data.error || '删除失败')
    }
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error('删除失败')
    }
  } finally {
    provider.deleting = false
  }
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.apikeys-page {
  max-width: 960px;
  margin: 0 auto;
  padding: 32px 24px 64px;
}

.page-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 36px;
}

.page-header-icon {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  color: white;
  flex-shrink: 0;
}

.page-header-icon svg {
  width: 24px;
  height: 24px;
}

.page-title {
  font-size: 24px;
  font-weight: 700;
  color: var(--text);
  margin: 0 0 4px;
}

.page-subtitle {
  font-size: 14px;
  color: var(--text-secondary);
  margin: 0;
}

.loading-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 80px 0;
  color: var(--text-secondary);
  font-size: 15px;
}

.loading-state svg {
  width: 20px;
  height: 20px;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.providers-grid {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.provider-card {
  background: var(--bg-card);
  border: 1px solid var(--glass-border);
  border-radius: 16px;
  overflow: hidden;
  box-shadow: var(--glass-shadow);
}

.provider-card-header {
  padding: 20px 24px 16px;
  border-bottom: 1px solid var(--glass-border);
}

.provider-info {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.provider-name-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.provider-name {
  font-size: 17px;
  font-weight: 700;
  color: var(--text);
}

.provider-env-tag {
  font-size: 11px;
  font-family: monospace;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(74,156,109,.12);
  color: var(--accent-dark);
  font-weight: 600;
}

.provider-status {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 10px;
  font-weight: 600;
}

.provider-status.configured {
  background: rgba(74,156,109,.15);
  color: var(--accent-dark);
}

.provider-status.unconfigured {
  background: rgba(245,158,11,.15);
  color: #d97706;
}

.provider-desc {
  font-size: 13px;
  color: var(--text-secondary);
  margin: 0;
}

.provider-card-body {
  padding: 20px 24px 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.apikey-section,
.models-section,
.usage-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.apikey-label,
.models-label,
.usage-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.apikey-input-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.apikey-input {
  max-width: 480px;
}

.apikey-masked-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.apikey-masked-value {
  font-family: monospace;
  font-size: 13px;
  padding: 6px 12px;
  background: var(--bg);
  border: 1px solid var(--glass-border);
  border-radius: 8px;
  color: var(--text-secondary);
  letter-spacing: 0.5px;
}

.apikey-save-row {
  display: flex;
  gap: 10px;
}

.btn-icon {
  width: 14px;
  height: 14px;
  margin-right: 4px;
  vertical-align: -2px;
}

.models-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.model-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  background: var(--bg);
  border: 1px solid var(--glass-border);
  border-radius: 10px;
  gap: 12px;
}

.model-item-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.model-item-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
}

.model-item-key {
  font-size: 11px;
  font-family: monospace;
  padding: 2px 6px;
  border-radius: 4px;
  background: rgba(74,156,109,.1);
  color: var(--accent-dark);
}

.model-item-right {
  flex-shrink: 0;
}

.model-item-desc {
  font-size: 12px;
  color: var(--text-secondary);
}

.usage-chart {
  border: 1px solid var(--glass-border);
  border-radius: 10px;
  overflow: hidden;
}

.usage-chart-header {
  display: grid;
  grid-template-columns: 1.2fr 1.2fr 1.2fr 1fr;
  padding: 8px 14px;
  background: var(--bg);
  font-size: 11px;
  font-weight: 600;
  color: var(--text-secondary);
  border-bottom: 1px solid var(--glass-border);
  text-transform: uppercase;
  letter-spacing: 0.3px;
}

.usage-chart-row {
  display: grid;
  grid-template-columns: 1.2fr 1.2fr 1.2fr 1fr;
  padding: 10px 14px;
  align-items: center;
  border-bottom: 1px solid var(--glass-border);
}

.usage-chart-row:last-child {
  border-bottom: none;
}

.uch-col-model {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.uch-col-bar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bar-track {
  flex: 1;
  height: 8px;
  background: var(--bg);
  border-radius: 4px;
  overflow: hidden;
  min-width: 40px;
}

.bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width .4s ease;
}

.bar-requests {
  background: linear-gradient(90deg, var(--accent), var(--accent-dark));
}

.bar-tokens {
  background: linear-gradient(90deg, #6366f1, #8b5cf6);
}

.bar-value {
  font-size: 12px;
  font-family: monospace;
  font-weight: 600;
  color: var(--text-secondary);
  min-width: 36px;
  text-align: right;
  flex-shrink: 0;
}

.uch-col-time {
  font-size: 11px;
  color: var(--text-secondary);
  text-align: right;
}
</style>