<template>
  <div class="app-layout" v-cloak>
    <NavBar v-if="!$route.meta.hideNavbar" />

    <main class="page-content">
      <router-view></router-view>
    </main>

    <footer class="app-footer">
      <p>© {{ new Date().getFullYear() }} 肺结节智能检测系统 | 技术支持：医学影像智能诊断团队</p>
    </footer>

    <AiChatWidget v-if="$route.name !== 'Login'" />
  </div>
</template>

<script setup>
import NavBar from './components/NavBar.vue'
import AiChatWidget from './components/AiChatWidget.vue'
</script>

<style>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--bg, #f7f5f0);
}

.page-content {
  flex: 1;
  width: 100%;
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
  position: relative;
}

.page-content > * {
  width: 100%;
}

.app-footer {
  padding: 16px 24px;
  text-align: center;
  background: var(--card-bg, #fff);
  border-top: 1px solid var(--border, rgba(163, 201, 168, 0.15));
}

.app-footer p {
  margin: 0;
  color: var(--muted, #8b958c);
  font-size: 13px;
}

html {
  scroll-behavior: smooth;
}

body {
  overflow-x: hidden;
}
</style>
