<template>
  <div v-cloak>
    <!-- 页面标题 -->
    <div class="page-title">
      <h1>个人中心</h1>
      <p>管理您的个人信息和账户设置</p>
    </div>

    <!-- 基本信息卡片 -->
    <el-card class="mb-4">
      <template #header>
        <div class="card-header">
          <div class="card-header-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
              <circle cx="12" cy="7" r="4"/>
            </svg>
          </div>
          <span class="card-header-title">基本信息</span>
        </div>
      </template>

      <el-form :model="userForm" label-width="100px" class="max-w-md">
        <el-form-item label="工号">
          <el-input v-model="userForm.employee_id" disabled />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="userForm.username" disabled />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="userForm.email" />
        </el-form-item>
        <el-form-item label="电话号码">
          <el-input v-model="userForm.phone" />
        </el-form-item>
        <el-form-item label="注册时间">
          <el-input v-model="userForm.created_at" disabled />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="updateUserInfo" :loading="updateLoading">
            更新信息
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 修改密码卡片 -->
    <el-card class="mb-4">
      <template #header>
        <div class="card-header">
          <div class="card-header-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
              <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
            </svg>
          </div>
          <span class="card-header-title">修改密码</span>
        </div>
      </template>

      <el-form :model="passwordForm" label-width="100px" class="max-w-md">
        <el-form-item label="旧密码">
          <el-input v-model="passwordForm.old_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="passwordForm.new_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="passwordForm.confirm_password" type="password" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="changePassword" :loading="passwordLoading">
            修改密码
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { handleApiError } from '../utils/api'

const updateLoading = ref(false)
const passwordLoading = ref(false)

const userForm = reactive({
  employee_id: '',
  username: '',
  email: '',
  phone: '',
  created_at: ''
})

const passwordForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const getUserInfo = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    return
  }

  try {
    const res = await axios.post('/get_user_info', { user_id: userId })
    if (res.data.success) {
      Object.assign(userForm, res.data.user)
    } else {
      ElMessage.error(res.data.error || '获取用户信息失败')
    }
  } catch (error) {
    handleApiError(error, '获取用户信息失败')
  }
}

const updateUserInfo = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    return
  }

  if (!userForm.email || !userForm.phone) {
    ElMessage.warning('邮箱和电话号码不能为空')
    return
  }

  updateLoading.value = true
  try {
    const res = await axios.post('/update_user_info', {
      user_id: userId,
      email: userForm.email,
      phone: userForm.phone
    })
    if (res.data.success) {
      ElMessage.success('用户信息更新成功')
      localStorage.setItem('email', userForm.email)
      localStorage.setItem('phone', userForm.phone)
    } else {
      ElMessage.error(res.data.error || '更新用户信息失败')
    }
  } catch (error) {
    handleApiError(error, '更新用户信息失败')
  } finally {
    updateLoading.value = false
  }
}

const changePassword = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) {
    ElMessage.warning('请先登录')
    return
  }

  if (!passwordForm.old_password || !passwordForm.new_password) {
    ElMessage.warning('旧密码和新密码不能为空')
    return
  }

  if (passwordForm.new_password !== passwordForm.confirm_password) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }

  if (passwordForm.new_password.length < 6) {
    ElMessage.warning('新密码长度不能少于6位')
    return
  }

  passwordLoading.value = true
  try {
    const res = await axios.post('/change_password', {
      user_id: userId,
      old_password: passwordForm.old_password,
      new_password: passwordForm.new_password
    })
    if (res.data.success) {
      ElMessage.success('密码修改成功')
      passwordForm.old_password = ''
      passwordForm.new_password = ''
      passwordForm.confirm_password = ''
    } else {
      ElMessage.error(res.data.error || '修改密码失败')
    }
  } catch (error) {
    handleApiError(error, '修改密码失败')
  } finally {
    passwordLoading.value = false
  }
}

onMounted(() => {
  getUserInfo()
})
</script>

<style scoped>
/* 页面级样式 - 只保留必要的 */
.mb-4 {
  margin-bottom: 24px;
}

.max-w-md {
  max-width: 480px;
}
</style>
