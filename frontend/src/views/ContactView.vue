<template>
  <div class="contact-container" v-cloak>
    <div class="content-wrapper">
      <div class="page-header">
        <div class="header-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>
          </svg>
        </div>
      <h1>联系支持</h1>
      <p>如有问题或建议，欢迎与我们联系</p>
    </div>

    <div class="contact-grid">
      <div class="contact-card">
        <div class="card-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
            <polyline points="22,6 12,13 2,6"/>
          </svg>
        </div>
        <h3>技术支持</h3>
        <div class="contact-info">
          <div class="info-item">
            <span class="info-label">电子邮件</span>
            <span class="info-value">114514@qq.com</span>
          </div>
          <div class="info-item">
            <span class="info-label">工作时间</span>
            <span class="info-value">周一至周五 9:00 - 18:00</span>
          </div>
        </div>
      </div>

      <div class="contact-card">
        <div class="card-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="10"/>
            <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>
            <line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
        </div>
        <h3>常见问题</h3>
        <div class="contact-info">
          <div class="info-item">
            <span class="info-label">系统使用</span>
            <span class="info-value">查看在线帮助文档</span>
          </div>
          <div class="info-item">
            <span class="info-label">问题反馈</span>
            <span class="info-value">提供错误日志和复现步骤</span>
          </div>
        </div>
      </div>
    </div>

    <div class="info-alert">
      <div class="alert-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="12" cy="12" r="10"/>
          <line x1="12" y1="8" x2="12" y2="12"/>
          <line x1="12" y1="16" x2="12.01" y2="16"/>
        </svg>
      </div>
      <div class="alert-content">
        <h4>系统信息</h4>
        <p>肺结节智能检测系统 v1.0</p>
        <p>基于深度学习的医学影像AI辅助诊断平台，为医疗专业人士提供准确的肺结节检测与诊断支持。</p>
      </div>
    </div>
    </div>
  </div>
</template>

<style scoped>
.contact-container {
  padding: 50px 20px 60px;
  background: #f7f5f0;
  min-height: calc(100vh - 200px);
  box-sizing: border-box;
}

.content-wrapper {
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  text-align: center;
  margin-bottom: 50px;
}

.header-icon {
  width: 64px;
  height: 64px;
  margin: 0 auto 20px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #4a9c6d 0%, #6bb5a0 100%);
  color: white;
  box-shadow: 0 6px 20px rgba(163, 201, 168, 0.25);
}

.header-icon svg {
  width: 32px;
  height: 32px;
}

.page-header h1 {
  font-size: 32px;
  font-weight: 800;
  color: var(--text);
  margin: 0 0 12px 0;
  letter-spacing: -0.5px;
}

.page-header p {
  font-size: 16px;
  color: var(--muted);
  margin: 0;
}

.contact-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
  gap: 24px;
  margin-bottom: 40px;
}

.contact-card {
  background: var(--glass-bg);
  border-radius: var(--radius);
  padding: 32px;
  box-shadow: var(--shadow);
  border: 1px solid var(--border);
  transition: all 0.3s ease;
}

.contact-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 30px rgba(163, 201, 168, 0.12);
}

.card-icon {
  width: 48px;
  height: 48px;
  margin-bottom: 20px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  color: white;
}

.card-icon svg {
  width: 24px;
  height: 24px;
}

.contact-card h3 {
  font-size: 20px;
  font-weight: 700;
  color: var(--text);
  margin: 0 0 24px 0;
}

.contact-info {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.info-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.info-value {
  font-size: 15px;
  color: var(--text);
  font-weight: 500;
}

.info-alert {
  background: var(--glass-bg);
  border-radius: var(--radius);
  padding: 28px;
  box-shadow: var(--shadow);
  border: 1px solid var(--border);
  display: flex;
  gap: 20px;
  align-items: flex-start;
}

.alert-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%);
  color: white;
  flex-shrink: 0;
}

.alert-icon svg {
  width: 24px;
  height: 24px;
}

.alert-content h4 {
  font-size: 18px;
  font-weight: 700;
  color: var(--text);
  margin: 0 0 12px 0;
}

.alert-content p {
  font-size: 14px;
  color: var(--muted);
  margin: 0 0 8px 0;
  line-height: 1.6;
}

.alert-content p:last-child {
  margin-bottom: 0;
}
</style>
