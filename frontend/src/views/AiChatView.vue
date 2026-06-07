<template>
  <div class="aichat-page">
    <div class="aichat-layout">
      <div class="aichat-sidebar-left">
        <button class="new-conv-btn" @click="newConversation">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          <span>新对话</span>
        </button>

        <div class="conv-list">
          <div v-if="convLoading" class="conv-loading">加载中...</div>
          <div v-else-if="conversations.length === 0" class="conv-empty">暂无对话记录</div>
          <div
            v-for="conv in conversations"
            :key="conv.id"
            class="conv-item"
            :class="{ active: currentConvId === conv.id }"
            @click="switchConversation(conv)"
          >
            <div class="conv-item-main">
              <div class="conv-item-title">{{ conv.title }}</div>
              <div class="conv-item-time">{{ conv.updated_at }}</div>
            </div>
            <button class="conv-delete" @click.stop="deleteConversation(conv.id)" title="删除对话">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
            </button>
          </div>
        </div>
      </div>

      <div class="aichat-main">
        <div class="aichat-topbar">
          <div class="topbar-left">
            <div class="topbar-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/>
                <path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/>
                <circle cx="9" cy="9" r="2"/><circle cx="15" cy="9" r="2"/>
              </svg>
            </div>
            <div>
              <h1 class="topbar-title">AI 智能助手</h1>
              <p class="topbar-subtitle">基于医学知识库，可查询数据库中的病人与检测信息</p>
            </div>
          </div>
          <div class="topbar-right">
            <div class="model-selector">
              <span class="model-label">模型</span>
              <div class="model-dropdown" @click="showModelMenu = !showModelMenu" v-click-outside="() => showModelMenu = false">
                <span class="model-current">{{ currentModelName }}</span>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="model-chevron" :class="{ open: showModelMenu }"><polyline points="6 9 12 15 18 9"/></svg>
              </div>
              <div v-if="showModelMenu" class="model-menu">
                <div v-for="provider in availableProviders" :key="provider.provider_key" class="model-menu-group">
                  <div class="model-menu-group-label">{{ provider.provider_name }}</div>
                  <div
                    v-for="model in provider.models"
                    :key="model.model_key"
                    class="model-menu-item"
                    :class="{ active: selectedProvider === provider.provider_key && selectedModel === model.model_key }"
                    @click="selectModel(provider.provider_key, model.model_key); showModelMenu = false"
                  >
                    <div class="model-menu-item-name">{{ model.model_name }}</div>
                    <div class="model-menu-item-desc">{{ model.description }}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="aichat-body" ref="msgContainer">
          <div v-if="messages.length === 0 && !streaming" class="welcome-screen">
            <div class="welcome-glow"></div>
            <div class="welcome-avatar">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/>
                <path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/>
                <circle cx="9" cy="9" r="2"/><circle cx="15" cy="9" r="2"/>
              </svg>
            </div>
            <h2 class="welcome-heading">你好，我是 AI 智能助手</h2>
            <p class="welcome-desc">我可以帮你查询数据库中的病人信息、检测记录和统计数据。请选择一个问题开始，或直接输入你的需求。</p>
            <div class="welcome-cards">
              <div class="welcome-card" @click="sendHint('最近有哪些检测记录？')">
                <div class="welcome-card-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
                </div>
                <span>最近检测记录</span>
              </div>
              <div class="welcome-card" @click="sendHint('系统整体统计情况如何？')">
                <div class="welcome-card-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
                </div>
                <span>系统统计概览</span>
              </div>
              <div class="welcome-card" @click="sendHint('帮我搜索病人')">
                <div class="welcome-card-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                </div>
                <span>搜索病人信息</span>
              </div>
              <div class="welcome-card" @click="sendHint('有哪些病人肺部有结节？')">
                <div class="welcome-card-icon">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
                </div>
                <span>结节病人筛查</span>
              </div>
            </div>
          </div>

          <div v-for="(msg, idx) in messages" :key="idx" class="msg-wrapper" :class="msg.role">
            <div v-if="msg.role === 'assistant'" class="msg-avatar-bot">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/><path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/><circle cx="9" cy="9" r="2"/><circle cx="15" cy="9" r="2"/></svg>
            </div>
            <div class="msg-body">
              <div class="msg-bubble" :class="msg.role">
                <div class="msg-text" v-html="renderMarkdown(msg.content)"></div>
              </div>
            </div>
            <div v-if="msg.role === 'user'" class="msg-avatar-user">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
            </div>
          </div>

          <div v-if="streaming" class="msg-wrapper assistant">
            <div class="msg-avatar-bot">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/><path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/><circle cx="9" cy="9" r="2"/><circle cx="15" cy="9" r="2"/></svg>
            </div>
            <div class="msg-body">
              <div class="msg-bubble assistant">
                <div class="msg-text" v-html="renderMarkdown(streamContent)"></div>
                <span class="cursor-blink">|</span>
              </div>
            </div>
          </div>
        </div>

        <div class="aichat-footer">
          <div class="input-wrapper">
            <textarea
              v-model="inputText"
              class="chat-textarea"
              placeholder="输入你的问题，如：最近有哪些检测记录？"
              rows="1"
              @keydown.enter.exact.prevent="sendMessage"
              @input="autoResize"
              :disabled="streaming"
              ref="inputEl"
            ></textarea>
            <button
              class="send-btn"
              @click="sendMessage"
              :disabled="streaming || !inputText.trim()"
              :class="{ active: inputText.trim() && !streaming }"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
            </button>
          </div>
          <p class="input-hint">按 Enter 发送，Shift + Enter 换行</p>
        </div>
      </div>

      <div class="aichat-sidebar-right">
        <div class="sidebar-section">
          <h3 class="sidebar-title">用量统计</h3>
          <div v-if="usageLoading" class="sidebar-loading">加载中...</div>
          <div v-else-if="usageStats.length === 0" class="sidebar-empty">暂无使用记录</div>
          <div v-else class="usage-list">
            <div v-for="stat in usageStats" :key="stat.model_key" class="usage-item">
              <div class="usage-item-header">
                <span class="usage-model-name">{{ stat.model_name }}</span>
                <span class="usage-provider-tag">{{ stat.provider_name }}</span>
              </div>
              <div class="usage-item-stats">
                <div class="usage-stat">
                  <span class="usage-stat-value">{{ stat.request_count }}</span>
                  <span class="usage-stat-label">请求</span>
                </div>
                <div class="usage-stat">
                  <span class="usage-stat-value">{{ formatTokens(stat.total_tokens) }}</span>
                  <span class="usage-stat-label">Tokens</span>
                </div>
              </div>
              <div class="usage-bar-track">
                <div class="usage-bar-fill" :style="{ width: getUsagePercent(stat.request_count) + '%' }"></div>
              </div>
              <div v-if="stat.last_used_at" class="usage-last">最近：{{ stat.last_used_at }}</div>
            </div>
          </div>
        </div>

        <div class="sidebar-section">
          <h3 class="sidebar-title">对话提示</h3>
          <div class="tips-list">
            <div class="tip-item" @click="sendHint('最近有哪些检测记录？')">
              <span class="tip-icon">📋</span>
              <span>查看最近检测记录</span>
            </div>
            <div class="tip-item" @click="sendHint('系统整体统计情况如何？')">
              <span class="tip-icon">📊</span>
              <span>系统统计概览</span>
            </div>
            <div class="tip-item" @click="sendHint('帮我搜索病人')">
              <span class="tip-icon">🔍</span>
              <span>搜索病人信息</span>
            </div>
            <div class="tip-item" @click="sendHint('有哪些病人肺部有结节？')">
              <span class="tip-icon">🫁</span>
              <span>结节病人筛查</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, computed } from 'vue'
import axios from 'axios'

const inputText = ref('')
const messages = ref([])
const streaming = ref(false)
const streamContent = ref('')
const msgContainer = ref(null)
const inputEl = ref(null)
const showModelMenu = ref(false)
const usageLoading = ref(true)
const usageStats = ref([])

const selectedProvider = ref('qwen')
const selectedModel = ref('qwen-max')
const availableProviders = ref([])

const conversations = ref([])
const convLoading = ref(true)
const currentConvId = ref(null)

const userId = computed(() => localStorage.getItem('user_id') || '')

const currentModelName = computed(() => {
  for (const p of availableProviders.value) {
    const m = p.models.find(m => m.model_key === selectedModel.value)
    if (m) return m.model_name
  }
  return 'Qwen-Max'
})

const scrollToBottom = async () => {
  await nextTick()
  if (msgContainer.value) {
    msgContainer.value.scrollTop = msgContainer.value.scrollHeight
  }
}

const autoResize = () => {
  if (inputEl.value) {
    inputEl.value.style.height = 'auto'
    inputEl.value.style.height = Math.min(inputEl.value.scrollHeight, 120) + 'px'
  }
}

const renderMarkdown = (text) => {
  if (!text) return ''
  let html = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

  html = html.replace(/```(\w*)\n?([\s\S]*?)```/g, '<pre class="code-block"><code>$2</code></pre>')
  html = html.replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
  html = html.replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  html = html.replace(/\*(.+?)\*/g, '<em>$1</em>')
  html = html.replace(/^### (.+)$/gm, '<h4 class="md-h4">$1</h4>')
  html = html.replace(/^## (.+)$/gm, '<h3 class="md-h3">$1</h3>')
  html = html.replace(/^# (.+)$/gm, '<h2 class="md-h2">$1</h2>')
  html = html.replace(/^- (.+)$/gm, '<li class="md-li">$1</li>')
  html = html.replace(/^(\d+)\. (.+)$/gm, '<li class="md-li md-li-num">$2</li>')
  html = html.replace(/\n/g, '<br>')

  return html
}

const formatTokens = (tokens) => {
  if (tokens >= 1000000) return (tokens / 1000000).toFixed(1) + 'M'
  if (tokens >= 1000) return (tokens / 1000).toFixed(1) + 'K'
  return String(tokens)
}

const getUsagePercent = (count) => {
  const max = Math.max(...usageStats.value.map(s => s.request_count), 1)
  return Math.round((count / max) * 100)
}

const selectModel = (providerKey, modelKey) => {
  selectedProvider.value = providerKey
  selectedModel.value = modelKey
}

const loadUsageStats = async () => {
  usageLoading.value = true
  try {
    const uid = localStorage.getItem('user_id')
    const [modelsRes, statsRes] = await Promise.all([
      axios.get('/get_available_models'),
      axios.post('/get_api_usage_stats', { user_id: uid ? parseInt(uid) : null })
    ])

    if (modelsRes.data.success) {
      availableProviders.value = modelsRes.data.providers || []
    }

    if (statsRes.data.success) {
      const stats = statsRes.data.stats || {}
      const flat = []
      for (const [providerKey, providerStats] of Object.entries(stats)) {
        const provider = availableProviders.value.find(p => p.provider_key === providerKey)
        for (const modelStat of (providerStats.models || [])) {
          const model = provider ? provider.models.find(m => m.model_key === modelStat.model_key) : null
          flat.push({
            provider_key: providerKey,
            provider_name: provider ? provider.provider_name : providerKey,
            model_key: modelStat.model_key,
            model_name: model ? model.model_name : modelStat.model_key,
            request_count: modelStat.request_count,
            total_tokens: modelStat.total_tokens,
            last_used_at: modelStat.last_used_at
          })
        }
      }
      flat.sort((a, b) => b.request_count - a.request_count)
      usageStats.value = flat
    }
  } catch (e) {
    // silent
  } finally {
    usageLoading.value = false
  }
}

const loadConversations = async () => {
  convLoading.value = true
  try {
    const resp = await axios.get('/conversations', { params: { user_id: userId.value } })
    if (resp.data.success) {
      conversations.value = resp.data.conversations || []
    }
  } catch (e) {
    // silent
  } finally {
    convLoading.value = false
  }
}

const newConversation = async () => {
  try {
    const resp = await axios.post('/conversations', {
      user_id: userId.value,
      title: '新对话',
      provider_key: selectedProvider.value,
      model_key: selectedModel.value
    })
    if (resp.data.success) {
      currentConvId.value = resp.data.conversation_id
      messages.value = []
      streamContent.value = ''
      await loadConversations()
    }
  } catch (e) {
    // silent
  }
}

const switchConversation = async (conv) => {
  if (currentConvId.value === conv.id) return

  try {
    const resp = await axios.get(`/conversations/${conv.id}`, { params: { user_id: userId.value } })
    if (resp.data.success) {
      const detail = resp.data.conversation
      currentConvId.value = detail.id
      messages.value = detail.messages || []
      selectedProvider.value = detail.provider_key || 'qwen'
      selectedModel.value = detail.model_key || 'qwen-max'
      streamContent.value = ''
      await scrollToBottom()
    }
  } catch (e) {
    // silent
  }
}

const deleteConversation = async (convId) => {
  try {
    await axios.delete(`/conversations/${convId}`, { params: { user_id: userId.value } })
    if (currentConvId.value === convId) {
      currentConvId.value = null
      messages.value = []
      streamContent.value = ''
    }
    await loadConversations()
  } catch (e) {
    // silent
  }
}

const saveCurrentMessages = async () => {
  if (!currentConvId.value || messages.value.length === 0) return
  try {
    await axios.post(`/conversations/${currentConvId.value}/messages`, {
      user_id: userId.value,
      messages: messages.value.map(m => ({ role: m.role, content: m.content }))
    })
  } catch (e) {
    // silent
  }
}

const sendHint = (text) => {
  inputText.value = text
  sendMessage()
}

const sendMessage = async () => {
  const text = inputText.value.trim()
  if (!text || streaming.value) return

  inputText.value = ''
  if (inputEl.value) {
    inputEl.value.style.height = 'auto'
  }

  if (!currentConvId.value) {
    await newConversation()
  }

  messages.value.push({ role: 'user', content: text })
  await scrollToBottom()

  streaming.value = true
  streamContent.value = ''

  const chatMessages = messages.value.map(m => ({ role: m.role, content: m.content }))

  try {
    const baseUrl = window.location.origin

    const resp = await fetch(`${baseUrl}/ai_chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: chatMessages,
        user_id: userId.value,
        provider_key: selectedProvider.value,
        model_key: selectedModel.value
      })
    })

    if (!resp.ok) {
      const errData = await resp.json().catch(() => ({}))
      throw new Error(errData.error || `HTTP ${resp.status}`)
    }

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const dataStr = line.slice(6)
        if (dataStr === '[DONE]') continue

        try {
          const data = JSON.parse(dataStr)
          if (data.type === 'chunk') {
            streamContent.value += data.content
            await scrollToBottom()
          } else if (data.type === 'status') {
            streamContent.value += '\n\n> ' + data.content + '\n\n'
            await scrollToBottom()
          } else if (data.type === 'error') {
            streamContent.value += '\n\n❌ ' + data.content
          }
        } catch (e) {
          // skip
        }
      }
    }

    messages.value.push({ role: 'assistant', content: streamContent.value })
    await saveCurrentMessages()
    await loadConversations()
    loadUsageStats()
  } catch (e) {
    messages.value.push({ role: 'assistant', content: '抱歉，请求失败：' + e.message })
  } finally {
    streaming.value = false
    streamContent.value = ''
    await scrollToBottom()
  }
}

const vClickOutside = {
  mounted(el, binding) {
    el._clickOutside = (event) => {
      if (!(el === event.target || el.contains(event.target))) {
        binding.value()
      }
    }
    document.addEventListener('click', el._clickOutside)
  },
  unmounted(el) {
    document.removeEventListener('click', el._clickOutside)
  }
}

onMounted(async () => {
  await Promise.all([loadUsageStats(), loadConversations()])
  if (availableProviders.value.length > 0) {
    const first = availableProviders.value[0]
    selectedProvider.value = first.provider_key
    selectedModel.value = first.models[0]?.model_key || 'qwen-max'
  }
})
</script>

<style scoped>
.aichat-page {
  height: calc(100vh - 140px);
  display: flex;
  flex-direction: column;
}

.aichat-layout {
  flex: 1;
  display: flex;
  gap: 0;
  background: var(--bg-card, #fff);
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.15));
  border-radius: 16px;
  overflow: hidden;
  box-shadow: var(--glass-shadow, 0 2px 12px rgba(0,0,0,0.04));
}

.aichat-sidebar-left {
  width: 260px;
  border-right: 1px solid var(--glass-border, rgba(163, 201, 168, 0.12));
  background: var(--bg, #f7f5f0);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}

.new-conv-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin: 16px;
  padding: 10px 16px;
  border: 1px dashed var(--accent, #4a9c6d);
  border-radius: 10px;
  background: rgba(74, 156, 109, 0.04);
  color: var(--accent, #4a9c6d);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all .2s;
}

.new-conv-btn:hover {
  background: rgba(74, 156, 109, 0.1);
  border-style: solid;
}

.new-conv-btn svg {
  width: 16px;
  height: 16px;
}

.conv-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 12px 12px;
}

.conv-loading,
.conv-empty {
  text-align: center;
  font-size: 13px;
  color: var(--text-secondary, #999);
  padding: 24px 0;
}

.conv-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: background .15s;
  margin-bottom: 4px;
}

.conv-item:hover {
  background: var(--bg-card, #fff);
}

.conv-item.active {
  background: rgba(74, 156, 109, 0.08);
}

.conv-item.active .conv-item-title {
  color: var(--accent, #4a9c6d);
  font-weight: 700;
}

.conv-item-main {
  flex: 1;
  min-width: 0;
}

.conv-item-title {
  font-size: 13px;
  font-weight: 500;
  color: var(--text, #333);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-item-time {
  font-size: 11px;
  color: var(--text-secondary, #bbb);
  margin-top: 2px;
}

.conv-delete {
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary, #ccc);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  opacity: 0;
  transition: all .15s;
}

.conv-item:hover .conv-delete {
  opacity: 1;
}

.conv-delete:hover {
  background: rgba(229, 62, 62, 0.1);
  color: #e53e3e;
}

.conv-delete svg {
  width: 14px;
  height: 14px;
}

.aichat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.aichat-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 24px;
  border-bottom: 1px solid var(--glass-border, rgba(163, 201, 168, 0.12));
  background: var(--bg, #f7f5f0);
  flex-shrink: 0;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 14px;
}

.topbar-icon {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: linear-gradient(135deg, var(--accent, #4a9c6d) 0%, var(--accent-2, #3d8b5e) 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.topbar-icon svg {
  width: 22px;
  height: 22px;
}

.topbar-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text, #333);
  margin: 0;
}

.topbar-subtitle {
  font-size: 12px;
  color: var(--text-secondary, #999);
  margin: 2px 0 0;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.model-selector {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
}

.model-label {
  font-size: 12px;
  color: var(--text-secondary, #999);
  font-weight: 600;
}

.model-dropdown {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 14px;
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.2));
  border-radius: 10px;
  background: var(--bg-card, #fff);
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  color: var(--text, #333);
  transition: border-color .2s;
  user-select: none;
}

.model-dropdown:hover {
  border-color: var(--accent, #4a9c6d);
}

.model-chevron {
  width: 14px;
  height: 14px;
  transition: transform .2s;
  color: var(--text-secondary, #999);
}

.model-chevron.open {
  transform: rotate(180deg);
}

.model-menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  width: 300px;
  background: var(--bg-card, #fff);
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.15));
  border-radius: 12px;
  box-shadow: 0 12px 40px rgba(0,0,0,0.12);
  z-index: 100;
  overflow: hidden;
  max-height: 400px;
  overflow-y: auto;
}

.model-menu-group {
  padding: 8px 0;
}

.model-menu-group + .model-menu-group {
  border-top: 1px solid var(--glass-border, rgba(163, 201, 168, 0.1));
}

.model-menu-group-label {
  padding: 6px 16px;
  font-size: 11px;
  font-weight: 700;
  color: var(--text-secondary, #999);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.model-menu-item {
  padding: 10px 16px;
  cursor: pointer;
  transition: background .15s;
}

.model-menu-item:hover {
  background: var(--bg, #f7f5f0);
}

.model-menu-item.active {
  background: rgba(74, 156, 109, 0.08);
}

.model-menu-item.active .model-menu-item-name {
  color: var(--accent, #4a9c6d);
}

.model-menu-item-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text, #333);
}

.model-menu-item-desc {
  font-size: 11px;
  color: var(--text-secondary, #999);
  margin-top: 2px;
}

.aichat-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.welcome-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 40px 20px;
  position: relative;
}

.welcome-glow {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 300px;
  height: 300px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(74, 156, 109, 0.06) 0%, transparent 70%);
  pointer-events: none;
}

.welcome-avatar {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(74, 156, 109, 0.12) 0%, rgba(99, 102, 241, 0.12) 100%);
  color: var(--accent, #4a9c6d);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 20px;
  position: relative;
  z-index: 1;
}

.welcome-avatar svg {
  width: 36px;
  height: 36px;
}

.welcome-heading {
  font-size: 22px;
  font-weight: 700;
  color: var(--text, #333);
  margin: 0 0 8px;
  position: relative;
  z-index: 1;
}

.welcome-desc {
  font-size: 14px;
  color: var(--text-secondary, #999);
  max-width: 480px;
  line-height: 1.6;
  margin: 0 0 32px;
  position: relative;
  z-index: 1;
}

.welcome-cards {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  max-width: 480px;
  width: 100%;
  position: relative;
  z-index: 1;
}

.welcome-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 18px;
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.15));
  border-radius: 12px;
  background: var(--bg, #f7f5f0);
  cursor: pointer;
  transition: all .2s;
  font-size: 13px;
  color: var(--text, #333);
  font-weight: 500;
}

.welcome-card:hover {
  border-color: var(--accent, #4a9c6d);
  background: rgba(74, 156, 109, 0.04);
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.06);
}

.welcome-card-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: rgba(74, 156, 109, 0.1);
  color: var(--accent, #4a9c6d);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.welcome-card-icon svg {
  width: 18px;
  height: 18px;
}

.msg-wrapper {
  display: flex;
  gap: 12px;
  max-width: 85%;
}

.msg-wrapper.user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.msg-wrapper.assistant {
  align-self: flex-start;
}

.msg-avatar-bot,
.msg-avatar-user {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.msg-avatar-bot {
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.12) 0%, rgba(139, 92, 246, 0.12) 100%);
  color: #6366f1;
}

.msg-avatar-user {
  background: linear-gradient(135deg, var(--accent, #4a9c6d) 0%, var(--accent-2, #3d8b5e) 100%);
  color: white;
}

.msg-avatar-bot svg,
.msg-avatar-user svg {
  width: 18px;
  height: 18px;
}

.msg-body {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.msg-bubble {
  padding: 12px 18px;
  border-radius: 16px;
  font-size: 14px;
  line-height: 1.7;
}

.msg-bubble.user {
  background: linear-gradient(135deg, var(--accent, #4a9c6d) 0%, var(--accent-2, #3d8b5e) 100%);
  color: white;
  border-bottom-right-radius: 6px;
}

.msg-bubble.assistant {
  background: var(--bg, #f7f5f0);
  color: var(--text, #333);
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.12));
  border-bottom-left-radius: 6px;
}

.msg-text {
  word-break: break-word;
}

.msg-text :deep(.code-block) {
  display: block;
  padding: 12px 16px;
  margin: 8px 0;
  background: rgba(0,0,0,0.04);
  border-radius: 8px;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
  line-height: 1.5;
  overflow-x: auto;
  white-space: pre-wrap;
}

.msg-text :deep(.inline-code) {
  padding: 1px 6px;
  background: rgba(0,0,0,0.06);
  border-radius: 4px;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
}

.msg-text :deep(strong) {
  font-weight: 700;
}

.msg-text :deep(em) {
  font-style: italic;
}

.msg-text :deep(.md-h2),
.msg-text :deep(.md-h3),
.msg-text :deep(.md-h4) {
  margin: 8px 0 4px;
  font-weight: 700;
  color: var(--text, #333);
}

.msg-text :deep(.md-h2) { font-size: 16px; }
.msg-text :deep(.md-h3) { font-size: 15px; }
.msg-text :deep(.md-h4) { font-size: 14px; }

.msg-text :deep(.md-li) {
  margin: 2px 0;
  padding-left: 8px;
}

.cursor-blink {
  animation: blink 1s step-end infinite;
  color: var(--accent, #4a9c6d);
  font-weight: 700;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

.aichat-footer {
  padding: 16px 24px;
  border-top: 1px solid var(--glass-border, rgba(163, 201, 168, 0.12));
  background: var(--bg, #f7f5f0);
  flex-shrink: 0;
}

.input-wrapper {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}

.chat-textarea {
  flex: 1;
  padding: 12px 18px;
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.2));
  border-radius: 14px;
  font-size: 14px;
  line-height: 1.5;
  outline: none;
  background: var(--bg-card, #fff);
  color: var(--text, #333);
  resize: none;
  font-family: inherit;
  transition: border-color .2s, box-shadow .2s;
  max-height: 120px;
}

.chat-textarea:focus {
  border-color: var(--accent, #4a9c6d);
  box-shadow: 0 0 0 3px rgba(74, 156, 109, 0.1);
}

.chat-textarea::placeholder {
  color: var(--text-secondary, #bbb);
}

.send-btn {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  border: none;
  background: var(--glass-border, rgba(163, 201, 168, 0.2));
  color: var(--text-secondary, #bbb);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: all .2s;
}

.send-btn.active {
  background: linear-gradient(135deg, var(--accent, #4a9c6d) 0%, var(--accent-2, #3d8b5e) 100%);
  color: white;
  box-shadow: 0 4px 12px rgba(74, 156, 109, 0.3);
}

.send-btn.active:hover {
  transform: scale(1.05);
}

.send-btn:disabled {
  cursor: not-allowed;
}

.send-btn svg {
  width: 18px;
  height: 18px;
}

.input-hint {
  font-size: 11px;
  color: var(--text-secondary, #bbb);
  margin: 8px 0 0 4px;
}

.aichat-sidebar-right {
  width: 280px;
  border-left: 1px solid var(--glass-border, rgba(163, 201, 168, 0.12));
  background: var(--bg, #f7f5f0);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  overflow-y: auto;
}

.sidebar-section {
  padding: 20px;
}

.sidebar-section + .sidebar-section {
  border-top: 1px solid var(--glass-border, rgba(163, 201, 168, 0.1));
}

.sidebar-title {
  font-size: 12px;
  font-weight: 700;
  color: var(--text-secondary, #999);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin: 0 0 14px;
}

.sidebar-loading,
.sidebar-empty {
  font-size: 13px;
  color: var(--text-secondary, #999);
  text-align: center;
  padding: 20px 0;
}

.usage-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.usage-item {
  padding: 12px;
  background: var(--bg-card, #fff);
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.1));
  border-radius: 10px;
}

.usage-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.usage-model-name {
  font-size: 12px;
  font-weight: 700;
  color: var(--text, #333);
}

.usage-provider-tag {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(74, 156, 109, 0.1);
  color: var(--accent, #4a9c6d);
  font-weight: 600;
}

.usage-item-stats {
  display: flex;
  gap: 16px;
  margin-bottom: 8px;
}

.usage-stat {
  display: flex;
  flex-direction: column;
}

.usage-stat-value {
  font-size: 16px;
  font-weight: 700;
  color: var(--text, #333);
  font-family: monospace;
}

.usage-stat-label {
  font-size: 10px;
  color: var(--text-secondary, #999);
}

.usage-bar-track {
  height: 4px;
  background: var(--bg, #f7f5f0);
  border-radius: 2px;
  overflow: hidden;
  margin-bottom: 6px;
}

.usage-bar-fill {
  height: 100%;
  border-radius: 2px;
  background: linear-gradient(90deg, var(--accent, #4a9c6d), var(--accent-2, #3d8b5e));
  transition: width .4s ease;
}

.usage-last {
  font-size: 10px;
  color: var(--text-secondary, #bbb);
}

.tips-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tip-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
  color: var(--text, #333);
  transition: background .15s;
}

.tip-item:hover {
  background: var(--bg-card, #fff);
}

.tip-icon {
  font-size: 16px;
  flex-shrink: 0;
}
</style>