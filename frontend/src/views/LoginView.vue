<template>
  <div class="login-wrapper">
    <div class="login-card">
      <div class="brand-section">
        <h1 class="brand-title">肺结节智能检测</h1>
      </div>

      <div class="form-section">
        <h2 class="form-title">{{ isRegister ? '创建账号' : '欢迎回来' }}</h2>
        <p class="form-subtitle">{{ isRegister ? '注册以开始使用AI诊断服务' : '登录以访问诊断工作台' }}</p>

        <el-form :model="form" class="login-form">
          <el-form-item v-if="isRegister">
            <el-input v-model="form.employee_id" placeholder="工号" size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                  <circle cx="12" cy="7" r="4"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item v-if="!isRegister">
            <el-input v-model="form.employee_id" placeholder="工号" size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                  <circle cx="12" cy="7" r="4"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item v-if="isRegister">
            <el-input v-model="form.username" placeholder="用户名" size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                  <circle cx="12" cy="7" r="4"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item v-if="isRegister">
            <el-input v-model="form.email" placeholder="邮箱" size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
                  <polyline points="22,6 12,13 2,6"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item v-if="isRegister">
            <el-input v-model="form.phone" placeholder="电话号码" size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item>
            <el-input v-model="form.password" type="password" placeholder="密码" show-password size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item v-if="isRegister">
            <el-input v-model="form.confirm_password" type="password" placeholder="确认密码" show-password size="large" class="custom-input">
              <template #prefix>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="18" height="18">
                  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                </svg>
              </template>
            </el-input>
          </el-form-item>

          <el-button type="primary" class="submit-button" size="large" @click="handleSubmit" :loading="loading">
            {{ isRegister ? '立即注册' : '登录系统' }}
          </el-button>
        </el-form>

        <div class="switch-link">
          <span @click="toggleMode">
            {{ isRegister ? '已有账号？去登录' : '没有账号？去注册' }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import axios from 'axios'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

const router = useRouter()
const isRegister = ref(false)
const loading = ref(false)
const form = reactive({ employee_id: '', username: '', email: '', phone: '', password: '', confirm_password: '' })

const toggleMode = () => {
  isRegister.value = !isRegister.value
  form.employee_id = ''
  form.username = ''
  form.email = ''
  form.phone = ''
  form.password = ''
  form.confirm_password = ''
}

const handleSubmit = async () => {
  if (!form.employee_id || !form.password) {
    ElMessage.warning('请输入工号和密码')
    return
  }

  if (isRegister.value && (!form.username || !form.email || !form.phone)) {
    ElMessage.warning('请输入用户名、邮箱和电话号码')
    return
  }

  if (isRegister.value && form.password !== form.confirm_password) {
    ElMessage.warning('两次输入的密码不一致')
    return
  }

  loading.value = true
  const url = isRegister.value ? '/register' : '/login'
  try {
    const res = await axios.post(url, form)
    if (res.data.success) {
      if (isRegister.value) {
        ElMessage.success('注册成功！请登录')
        isRegister.value = false
      } else {
        ElMessage.success('登录成功')
        localStorage.setItem('user_id', res.data.user_id)
        localStorage.setItem('employee_id', res.data.employee_id)
        localStorage.setItem('username', res.data.username)
        localStorage.setItem('email', res.data.email)
        localStorage.setItem('phone', res.data.phone)
        router.push('/')
      }
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.message || '操作失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrapper {
  min-height: calc(100vh - 60px);
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(180deg, #f7f3e9 0%, #f5f0e6 100%);
  padding: 20px;
  box-sizing: border-box;
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 100;
}

.login-card {
  width: 100%;
  max-width: 420px;
  background: rgba(255, 253, 248, 0.95);
  border-radius: 16px;
  box-shadow: 0 8px 32px rgba(163, 150, 130, 0.15);
  overflow: hidden;
  padding: 40px 38px;
  border: 1px solid rgba(210, 195, 175, 0.2);
  backdrop-filter: blur(10px);
}

.brand-section {
  text-align: center;
  margin-bottom: 32px;
}

.brand-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--text);
  margin: 0;
  letter-spacing: -0.5px;
}

.form-section {
  margin-top: 0;
}

.form-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--text);
  margin: 0 0 6px 0;
  text-align: center;
}

.form-subtitle {
  font-size: 13px;
  color: var(--muted);
  margin: 0 0 24px 0;
  text-align: center;
}

.login-form {
  margin-bottom: 20px;
}

.custom-input :deep(.el-input__wrapper) {
  border-radius: 10px;
  border: 1px solid var(--border);
  background: transparent;
  box-shadow: none;
  padding: 12px 14px;
  transition: all 0.3s ease;
}

.custom-input :deep(.el-input__wrapper:hover) {
  border-color: var(--accent-2);
}

.custom-input :deep(.el-input__wrapper.is-focus) {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(163, 201, 168, 0.1);
}

.custom-input :deep(.el-input__inner) {
  font-size: 14px;
  color: var(--text);
  font-weight: 500;
  background: transparent;
}

.custom-input :deep(.el-input__inner::placeholder) {
  color: var(--muted);
}

.submit-button {
  width: 100%;
  height: 46px;
  font-size: 15px;
  font-weight: 600;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  border: none;
  box-shadow: var(--shadow);
  transition: all 0.3s ease;
  margin-top: 16px;
}

.submit-button:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(163, 201, 168, 0.25);
}

.submit-button:active {
  transform: translateY(0);
  box-shadow: var(--shadow);
}

.switch-link {
  text-align: center;
  margin-top: 20px;
}

.switch-link span {
  color: var(--accent);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
  text-decoration: none;
}

.switch-link span:hover {
  color: var(--accent-2);
  text-decoration: underline;
}
</style>
