<template>
  <nav class="navbar">
    <div class="brand">
      <div class="logo-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
        </svg>
      </div>
      <div class="title">肺结节智能检测</div>
    </div>

    <div class="nav-links">
      <router-link to="/" class="nav-link">首页</router-link>
      <router-link to="/detect" class="nav-link">诊断中心</router-link>
      <router-link to="/history" class="nav-link">历史档案</router-link>
      <router-link to="/patients" class="nav-link">病人管理</router-link>
      <router-link to="/ai-chat" class="nav-link">AI 助手</router-link>
      <router-link to="/api-keys" class="nav-link">API Key</router-link>
      <router-link to="/contact" class="nav-link">联系支持</router-link>
    </div>

    <div class="right-actions">
      <router-link to="/profile" class="profile-link">
        <div class="user-info">
          <div class="user-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
              <circle cx="12" cy="7" r="4"/>
            </svg>
          </div>
          <span class="username">{{ displayName }}</span>
        </div>
      </router-link>
      <button class="btn-logout" @click="logout">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
          <polyline points="16 17 21 12 16 7"/>
          <line x1="21" y1="12" x2="9" y2="12"/>
        </svg>
      </button>
    </div>
  </nav>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getDisplayName } from '../utils/api'

const router = useRouter()
const displayName = ref('用户')

onMounted(() => {
  displayName.value = getDisplayName()
})

const logout = () => {
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i)
  }
  localStorage.removeItem('user_id')
  localStorage.removeItem('username')
  localStorage.removeItem('employee_id')
  localStorage.removeItem('email')
  localStorage.removeItem('phone')
  router.push('/login')
}
</script>

<style scoped>
.navbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 32px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(20px);
  border-bottom: 1px solid var(--glass-border);
  box-shadow: var(--glass-shadow);
  position: sticky;
  top: 0;
  z-index: 1000;
}

.brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.logo-icon {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  color: white;
  box-shadow: var(--shadow);
}

.logo-icon svg {
  width: 24px;
  height: 24px;
}

.brand .title {
  font-weight: 700;
  font-size: 20px;
  color: var(--text);
  letter-spacing: -0.5px;
}

.nav-links {
  display: flex;
  gap: 8px;
  align-items: center;
}

.nav-link {
  color: var(--muted);
  font-weight: 600;
  font-size: 14px;
  padding: 10px 20px;
  border-radius: 8px;
  transition: all 0.3s ease;
  text-decoration: none;
  cursor: pointer;
  pointer-events: auto;
  position: relative;
  z-index: 1001;
}

.nav-link:hover {
  color: var(--accent);
  background: rgba(163, 201, 168, 0.06);
}

.nav-link.router-link-active {
  color: var(--accent);
  background: rgba(163, 201, 168, 0.08);
  font-weight: 700;
}

.right-actions {
  display: flex;
  gap: 16px;
  align-items: center;
}

.profile-link {
  text-decoration: none;
  transition: all 0.3s ease;
}

.profile-link:hover {
  transform: translateY(-1px);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 16px;
  background: rgba(163, 201, 168, 0.04);
  border-radius: 8px;
}

.user-icon {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  border-radius: 50%;
  color: white;
  flex-shrink: 0;
}

.user-icon svg {
  width: 14px;
  height: 14px;
}

.username {
  font-weight: 600;
  font-size: 14px;
  color: var(--text);
}

.btn-logout {
  width: 40px;
  height: 40px;
  border: none;
  background: rgba(220, 38, 38, 0.08);
  border-radius: 8px;
  color: #dc2626;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s ease;
}

.btn-logout:hover {
  background: rgba(220, 38, 38, 0.12);
  transform: translateY(-1px);
}

.btn-logout svg {
  width: 20px;
  height: 20px;
}
</style>
