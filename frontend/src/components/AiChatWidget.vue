<template>
  <div class="ai-chat-widget" :class="{ open: isOpen }">
    <div v-if="!isOpen" class="chat-fab" @click="openChat">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
        <path d="M8 9h8M8 13h6" stroke-width="1.5"/>
      </svg>
    </div>

    <div v-else class="chat-panel">
      <div class="chat-header">
        <div class="chat-header-left">
          <div class="chat-avatar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/>
              <path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/>
              <circle cx="9" cy="9" r="2"/>
              <circle cx="15" cy="9" r="2"/>
            </svg>
          </div>
          <div>
            <span class="chat-title">AI 助手</span>
            <span class="chat-subtitle">可查询数据库信息</span>
          </div>
        </div>
        <button class="chat-close" @click="isOpen = false">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>

      <div class="chat-messages" ref="msgContainer">
        <div v-if="messages.length === 0" class="chat-welcome">
          <div class="welcome-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
            </svg>
          </div>
          <p class="welcome-text">你好！我是AI助手，可以帮你查询数据库中的信息。</p>
          <div class="welcome-hints">
            <span class="hint-label">试试问我：</span>
            <button class="hint-btn" @click="sendHint('最近有哪些检测记录？')">最近有哪些检测记录？</button>
            <button class="hint-btn" @click="sendHint('系统整体统计情况如何？')">系统整体统计情况如何？</button>
            <button class="hint-btn" @click="sendHint('帮我搜索病人')">帮我搜索病人</button>
          </div>
        </div>

        <div v-for="(msg, idx) in messages" :key="idx" class="chat-msg" :class="msg.role">
          <div class="msg-avatar">
            <template v-if="msg.role === 'user'">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
            </template>
            <template v-else>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/><path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/><circle cx="9" cy="9" r="2"/><circle cx="15" cy="9" r="2"/></svg>
            </template>
          </div>
          <div class="msg-bubble">
            <div class="msg-content" v-html="renderMsg(msg.content)"></div>
            <div v-if="msg.status" class="msg-status">{{ msg.status }}</div>
          </div>
        </div>

        <div v-if="streaming" class="chat-msg assistant">
          <div class="msg-avatar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/><path d="M20 21v-1a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v1"/><circle cx="9" cy="9" r="2"/><circle cx="15" cy="9" r="2"/></svg>
          </div>
          <div class="msg-bubble">
            <div class="msg-content" v-html="renderMsg(streamContent)"></div>
            <span class="typing-dot"></span>
          </div>
        </div>
      </div>

      <div class="chat-input-area">
        <div class="chat-input-row">
          <input
            v-model="inputText"
            class="chat-input"
            placeholder="输入问题，如：最近有哪些检测记录？"
            @keydown.enter="sendMessage"
            :disabled="streaming"
          />
          <button
            class="chat-send"
            @click="sendMessage"
            :disabled="streaming || !inputText.trim()"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, watch } from 'vue'
import axios from 'axios'

const isOpen = ref(false)
const inputText = ref('')
const messages = ref([])
const streaming = ref(false)
const streamContent = ref('')
const msgContainer = ref(null)
const conversationId = ref(null)

const scrollToBottom = async () => {
  await nextTick()
  if (msgContainer.value) {
    msgContainer.value.scrollTop = msgContainer.value.scrollHeight
  }
}

const renderMsg = (text) => {
  if (!text) return ''
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
}

const openChat = async () => {
  isOpen.value = true
  messages.value = []
  streamContent.value = ''
  conversationId.value = null
  await scrollToBottom()
}

const ensureConversation = async () => {
  if (conversationId.value) return
  const userId = localStorage.getItem('user_id') || ''
  try {
    const resp = await axios.post('/conversations', {
      user_id: userId,
      title: '新对话',
      provider_key: 'qwen',
      model_key: 'qwen-max'
    })
    if (resp.data.success) {
      conversationId.value = resp.data.conversation_id
    }
  } catch (e) {
    // silent
  }
}

const saveMessages = async () => {
  if (!conversationId.value || messages.value.length === 0) return
  try {
    await axios.post(`/conversations/${conversationId.value}/messages`, {
      user_id: localStorage.getItem('user_id') || '',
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

  await ensureConversation()

  inputText.value = ''
  messages.value.push({ role: 'user', content: text })
  await saveMessages()
  await scrollToBottom()

  streaming.value = true
  streamContent.value = ''

  const chatMessages = messages.value.map(m => ({ role: m.role, content: m.content }))

  try {
    const baseUrl = window.location.origin
    const userId = localStorage.getItem('user_id') || ''

    const resp = await fetch(`${baseUrl}/ai_chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: chatMessages, user_id: userId, provider_key: 'qwen', model_key: 'qwen-max' })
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
            streamContent.value += '\n\n_' + data.content + '_\n\n'
            await scrollToBottom()
          } else if (data.type === 'error') {
            streamContent.value += '\n\n❌ ' + data.content
          }
        } catch (e) {
          // skip malformed JSON
        }
      }
    }

    messages.value.push({ role: 'assistant', content: streamContent.value })
    await saveMessages()
  } catch (e) {
    messages.value.push({ role: 'assistant', content: '抱歉，请求失败：' + e.message })
    await saveMessages()
  } finally {
    streaming.value = false
    streamContent.value = ''
    await scrollToBottom()
  }
}

watch(isOpen, async (val) => {
  if (val) await scrollToBottom()
})
</script>

<style scoped>
.ai-chat-widget {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 1000;
}

.chat-fab {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--accent, #4a9c6d) 0%, var(--accent-2, #3d8b5e) 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 4px 16px rgba(74, 156, 109, 0.35);
  transition: transform .2s, box-shadow .2s;
}

.chat-fab:hover {
  transform: scale(1.08);
  box-shadow: 0 6px 24px rgba(74, 156, 109, 0.45);
}

.chat-fab svg {
  width: 24px;
  height: 24px;
}

.chat-panel {
  width: 380px;
  height: 560px;
  background: var(--bg-card, #fff);
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.2));
  border-radius: 16px;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.12);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  background: linear-gradient(135deg, var(--accent, #4a9c6d) 0%, var(--accent-2, #3d8b5e) 100%);
  color: white;
}

.chat-header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.chat-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
}

.chat-avatar svg {
  width: 20px;
  height: 20px;
}

.chat-title {
  font-size: 15px;
  font-weight: 700;
  display: block;
}

.chat-subtitle {
  font-size: 11px;
  opacity: 0.8;
}

.chat-close {
  width: 32px;
  height: 32px;
  border: none;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 8px;
  color: white;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background .2s;
}

.chat-close:hover {
  background: rgba(255, 255, 255, 0.25);
}

.chat-close svg {
  width: 16px;
  height: 16px;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.chat-welcome {
  text-align: center;
  padding: 24px 8px;
}

.welcome-icon {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: rgba(74, 156, 109, 0.1);
  color: var(--accent, #4a9c6d);
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 12px;
}

.welcome-icon svg {
  width: 24px;
  height: 24px;
}

.welcome-text {
  font-size: 14px;
  color: var(--text-secondary, #666);
  margin: 0 0 16px;
}

.welcome-hints {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
}

.hint-label {
  font-size: 12px;
  color: var(--text-secondary, #999);
  margin-bottom: 4px;
}

.hint-btn {
  font-size: 13px;
  padding: 8px 16px;
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.3));
  border-radius: 20px;
  background: var(--bg, #f7f5f0);
  color: var(--text, #333);
  cursor: pointer;
  transition: all .2s;
  max-width: 280px;
  text-align: left;
}

.hint-btn:hover {
  border-color: var(--accent, #4a9c6d);
  color: var(--accent, #4a9c6d);
  background: rgba(74, 156, 109, 0.05);
}

.chat-msg {
  display: flex;
  gap: 8px;
  max-width: 100%;
}

.chat-msg.user {
  flex-direction: row-reverse;
}

.msg-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--bg, #f7f5f0);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.chat-msg.user .msg-avatar {
  background: var(--accent, #4a9c6d);
  color: white;
}

.chat-msg.assistant .msg-avatar {
  background: rgba(99, 102, 241, 0.1);
  color: #6366f1;
}

.msg-avatar svg {
  width: 16px;
  height: 16px;
}

.msg-bubble {
  max-width: calc(100% - 46px);
  padding: 10px 14px;
  border-radius: 14px;
  font-size: 13px;
  line-height: 1.6;
}

.chat-msg.user .msg-bubble {
  background: var(--accent, #4a9c6d);
  color: white;
  border-bottom-right-radius: 4px;
}

.chat-msg.assistant .msg-bubble {
  background: var(--bg, #f7f5f0);
  color: var(--text, #333);
  border-bottom-left-radius: 4px;
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.15));
}

.msg-content {
  word-break: break-word;
}

.msg-status {
  font-size: 11px;
  color: var(--text-secondary, #999);
  margin-top: 4px;
  font-style: italic;
}

.typing-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent, #4a9c6d);
  animation: typing-blink 1s infinite;
  margin-left: 2px;
  vertical-align: middle;
}

@keyframes typing-blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.chat-input-area {
  padding: 12px 16px;
  border-top: 1px solid var(--glass-border, rgba(163, 201, 168, 0.15));
}

.chat-input-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.chat-input {
  flex: 1;
  padding: 10px 14px;
  border: 1px solid var(--glass-border, rgba(163, 201, 168, 0.2));
  border-radius: 24px;
  font-size: 13px;
  outline: none;
  background: var(--bg, #f7f5f0);
  color: var(--text, #333);
  transition: border-color .2s;
}

.chat-input:focus {
  border-color: var(--accent, #4a9c6d);
}

.chat-input::placeholder {
  color: var(--text-secondary, #bbb);
}

.chat-send {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: none;
  background: var(--accent, #4a9c6d);
  color: white;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background .2s, opacity .2s;
}

.chat-send:hover:not(:disabled) {
  background: var(--accent-dark, #3d8b5e);
}

.chat-send:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.chat-send svg {
  width: 16px;
  height: 16px;
}
</style>