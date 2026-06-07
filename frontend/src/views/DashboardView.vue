<template>
  <div class="dashboard">
    <header class="dashboard-header">
      <div class="welcome-text">
        <h1>欢迎回来，{{ displayName }}</h1>
        <p>肺结节智能检测系统 · 数据概览</p>
      </div>
      <div class="quick-actions">
        <router-link to="/detect" class="quick-btn primary">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
          开始诊断
        </router-link>
        <router-link to="/patients" class="quick-btn">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
          病人管理
        </router-link>
      </div>
    </header>

    <div class="stats-grid">
      <div class="stat-card patients">
        <div class="stat-card-bg"></div>
        <div class="stat-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
        </div>
        <div class="stat-info">
          <span class="stat-label">病人总数</span>
          <span class="stat-value">{{ stats.totalPatients }}</span>
        </div>
        <div class="stat-decoration"></div>
      </div>
      <div class="stat-card records">
        <div class="stat-card-bg"></div>
        <div class="stat-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
        </div>
        <div class="stat-info">
          <span class="stat-label">诊断记录</span>
          <span class="stat-value">{{ stats.totalRecords }}</span>
        </div>
        <div class="stat-decoration"></div>
      </div>
      <div class="stat-card detected">
        <div class="stat-card-bg"></div>
        <div class="stat-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
        </div>
        <div class="stat-info">
          <span class="stat-label">检出阳性</span>
          <span class="stat-value">{{ detectionStats.totalDetected }}</span>
        </div>
        <div class="stat-decoration"></div>
      </div>
      <div class="stat-card avg-prob">
        <div class="stat-card-bg"></div>
        <div class="stat-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
        </div>
        <div class="stat-info">
          <span class="stat-label">平均概率</span>
          <span class="stat-value">{{ detectionStats.avgProbability }}%</span>
        </div>
        <div class="stat-decoration"></div>
      </div>
      <div class="stat-card archived">
        <div class="stat-card-bg"></div>
        <div class="stat-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
        </div>
        <div class="stat-info">
          <span class="stat-label">已归档</span>
          <span class="stat-value">{{ archiveStats.archived }}</span>
        </div>
        <div class="stat-decoration"></div>
      </div>
      <div class="stat-card pending">
        <div class="stat-card-bg"></div>
        <div class="stat-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
        </div>
        <div class="stat-info">
          <span class="stat-label">待归档</span>
          <span class="stat-value">{{ archiveStats.pending }}</span>
        </div>
        <div class="stat-decoration"></div>
      </div>
    </div>

    <div class="charts-row">
      <div class="chart-card wide glow-card">
        <div class="chart-header">
          <h3>
            <div class="header-icon trend-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg></div>
            月度诊断趋势
          </h3>
        </div>
        <div class="chart-body"><LineChart v-if="trendDataLoaded" :data="diagnosticTrendData" :options="lineChartOptions" class="chart-canvas" /></div>
      </div>
    </div>

    <div class="charts-row three-col">
      <div class="chart-card glow-card">
        <div class="chart-header">
          <h3>
            <div class="header-icon lung-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/></svg></div>
            肺部状态分布
          </h3>
        </div>
        <div class="chart-body">
          <DoughnutChart v-if="lungDataLoaded && lungStatusDoughnutData.datasets[0].data.length > 0" :data="lungStatusDoughnutData" :options="doughnutOptions" class="chart-canvas" />
          <div v-else class="chart-empty"><p>暂无肺部状态数据</p></div>
        </div>
      </div>
      <div class="chart-card glow-card">
        <div class="chart-header">
          <h3>
            <div class="header-icon gender-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/></svg></div>
            性别分布
          </h3>
        </div>
        <div class="chart-body">
          <DoughnutChart v-if="genderDataLoaded && (genderStats.male + genderStats.female) > 0" :data="genderDoughnutData" :options="genderDoughnutOptions" class="chart-canvas" />
          <div v-else class="chart-empty"><p>暂无性别分布数据</p></div>
        </div>
      </div>
      <div class="chart-card glow-card">
        <div class="chart-header">
          <h3>
            <div class="header-icon prob-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg></div>
            恶性概率分布
          </h3>
        </div>
        <div class="chart-body">
          <BarChart v-if="probDataLoaded && probDistributionData.labels.length > 0" :data="probDistributionData" :options="barChartOptions" class="chart-canvas" />
          <div v-else class="chart-empty"><p>暂无概率分布数据</p></div>
        </div>
      </div>
    </div>

    <div class="charts-row">
      <div class="chart-card wide glow-card">
        <div class="chart-header">
          <h3>
            <div class="header-icon age-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg></div>
            年龄分布
          </h3>
        </div>
        <div class="chart-body age-chart-body">
          <BarChart v-if="ageDataLoaded && ageBarData.labels.length > 0" :data="ageBarData" :options="ageChartOptions" class="chart-canvas" />
          <div v-else class="chart-empty"><p>暂无年龄分布数据</p></div>
        </div>
      </div>
    </div>

    <div class="recent-section">
      <div class="section-header">
        <h3>
          <div class="header-icon recent-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg></div>
          最近诊断记录
        </h3>
        <router-link to="/history" class="view-all">查看全部 →</router-link>
      </div>
      <div class="recent-list">
        <div v-if="recentRecords.length === 0" class="empty-state">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
          <p>暂无诊断记录</p>
        </div>
        <div v-for="record in recentRecords" :key="record.id" class="record-item">
          <div class="record-icon" :class="record.diagnosis === '恶性高风险' ? 'danger' : 'success'">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
          </div>
          <div class="record-info">
            <div class="record-name">{{ record.patient_name || '未知病人' }}</div>
            <div class="record-file">{{ record.filename }}</div>
          </div>
          <div class="record-status">
            <el-tag :type="record.diagnosis === '恶性高风险' ? 'danger' : 'success'" size="small" effect="dark">{{ record.diagnosis }}</el-tag>
          </div>
          <div class="record-time">{{ formatTime(record.created_at) }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import { getDisplayName } from '../utils/api'
import { Line as LineChart, Bar as BarChart, Doughnut as DoughnutChart } from 'vue-chartjs'
import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement,
  BarElement, ArcElement, Title, Tooltip, Legend, Filler
} from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, ArcElement, Title, Tooltip, Legend, Filler)

const centerTextPlugin = {
  id: 'centerText',
  afterDraw(chart) {
    if (chart.config.type !== 'doughnut') return
    const opts = chart.options.plugins.centerText
    if (!opts) return
    const { ctx, chartArea } = chart
    const cx = (chartArea.left + chartArea.right) / 2
    const cy = (chartArea.top + chartArea.bottom) / 2
    ctx.save()
    ctx.font = `700 ${opts.fontSize || 22}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`
    ctx.fillStyle = opts.color || '#1f2937'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(opts.text || '', cx, cy - 8)
    if (opts.subtext) {
      ctx.font = `500 ${opts.subFontSize || 12}px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`
      ctx.fillStyle = opts.subColor || '#6b7280'
      ctx.fillText(opts.subtext, cx, cy + 14)
    }
    ctx.restore()
  }
}
ChartJS.register(centerTextPlugin)

const displayName = ref('用户')
const stats = ref({ totalPatients: 0, totalRecords: 0 })
const archiveStats = ref({ archived: 0, pending: 0 })
const lungStatusData = ref([])
const ageDistribution = ref([])
const genderStats = ref({ male: 0, female: 0 })
const recentRecords = ref([])
const diagnosticTrend = ref([])
const probabilityDistribution = ref([])
const detectionStats = ref({ totalDetected: 0, avgProbability: 0 })

const trendDataLoaded = ref(false)
const lungDataLoaded = ref(false)
const probDataLoaded = ref(false)
const genderDataLoaded = ref(false)
const ageDataLoaded = ref(false)

const formatTime = (time) => {
  if (!time) return ''
  const date = new Date(time)
  const diff = Date.now() - date.getTime()
  const minutes = Math.floor(diff / 60000)
  const hours = Math.floor(diff / 3600000)
  const days = Math.floor(diff / 86400000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes}分钟前`
  if (hours < 24) return `${hours}小时前`
  if (days < 7) return `${days}天前`
  return time.split(' ')[0]
}

const C = {
  textPrimary: '#243042',
  textMuted: '#617283',
  gridColor: 'rgba(36,48,66,0.08)',
  line1: '#5f7ea6',
  line2: '#d28b8b',
  line3: '#86a79a',
  line4: '#c3a58a',
  ring1: '#5f7ea6',
  ring2: '#86a79a',
  ring3: '#d28b8b',
  ring4: '#c3a58a',
  male: '#5f7ea6',
  female: '#d28b8b',
  bar1: '#5f7ea6',
  bar2: '#86a79a',
  bar3: '#d28b8b',
  bar4: '#c3a58a',
  bar5: '#a79ac7',
}

const tooltipStyle = {
  backgroundColor: 'rgba(255,255,255,0.98)',
  titleColor: '#243042',
  bodyColor: '#5f7387',
  borderColor: 'rgba(95,126,166,0.14)',
  borderWidth: 1,
  padding: 16,
  cornerRadius: 8,
  displayColors: true,
  boxPadding: 6,
  titleFont: { size: 13, weight: '600' },
  bodyFont: { size: 12, weight: '400' },
  boxWidth: 8,
  boxHeight: 8,
  usePointStyle: true,
}

const legendStyle = {
  position: 'bottom',
  labels: { usePointStyle: true, pointStyle: 'circle', padding: 18, boxWidth: 8, font: { size: 12, weight: '500' }, color: C.textPrimary }
}

const DEMO_TREND = [
  { month: '2025-01', total: '12', malignant: '2', benign: '10' },
  { month: '2025-02', total: '18', malignant: '3', benign: '15' },
  { month: '2025-03', total: '25', malignant: '5', benign: '20' },
  { month: '2025-04', total: '22', malignant: '4', benign: '18' },
  { month: '2025-05', total: '30', malignant: '6', benign: '24' },
  { month: '2025-06', total: '28', malignant: '5', benign: '23' },
  { month: '2025-07', total: '35', malignant: '7', benign: '28' },
  { month: '2025-08', total: '32', malignant: '6', benign: '26' },
  { month: '2025-09', total: '40', malignant: '8', benign: '32' },
  { month: '2025-10', total: '38', malignant: '7', benign: '31' },
  { month: '2025-11', total: '45', malignant: '9', benign: '36' },
  { month: '2025-12', total: '42', malignant: '8', benign: '34' }
]
const DEMO_GENDER = { male: 156, female: 98 }
const DEMO_AGE = [
  { age_range: '18-24岁', count: 8 }, { age_range: '25-29岁', count: 11 },
  { age_range: '30-34岁', count: 9 }, { age_range: '35-39岁', count: 7 },
  { age_range: '40-44岁', count: 14 }, { age_range: '45-49岁', count: 12 },
  { age_range: '50-54岁', count: 10 }, { age_range: '55-59岁', count: 8 },
  { age_range: '60-64岁', count: 6 }, { age_range: '65-69岁', count: 5 },
  { age_range: '70-74岁', count: 7 }, { age_range: '75+岁', count: 3 }
]
const DEMO_LUNG = [
  { label: '1-2级/良性/正常', count: 48, type: 'success' },
  { label: '3级/可能良性', count: 14, type: 'info' },
  { label: '4A级/可疑', count: 13, type: 'warning' },
  { label: '4B级/高度可疑', count: 9, type: 'danger' }
]
const DEMO_PROB = [
  { prob_range: '0-20%', count: 120 }, { prob_range: '20-40%', count: 68 },
  { prob_range: '40-60%', count: 35 }, { prob_range: '60-80%', count: 18 },
  { prob_range: '80-100%', count: 13 }
]

function createGradient(ctx, colorTop, colorBottom) {
  const gradient = ctx.createLinearGradient(0, 0, 0, 400)
  gradient.addColorStop(0, colorTop)
  gradient.addColorStop(1, colorBottom)
  return gradient
}

function mergeLungData(raw) {
  const map = { '4B级/高度可疑': 'danger', '4A级/可疑': 'warning', '3级/可能良性': 'info', '1-2级/良性/正常': 'success' }
  const merged = {}
  for (const item of raw) {
    let label = item.label
    if (map[label]) {
      if (merged[label]) merged[label].count += item.count
      else merged[label] = { label, count: item.count, type: map[label] }
    } else {
      let mappedLabel = '1-2级/良性/正常'
      if (/4B|高度可疑|恶性/.test(label)) mappedLabel = '4B级/高度可疑'
      else if (/4A|可疑/.test(label)) mappedLabel = '4A级/可疑'
      else if (/3级|可能良性/.test(label)) mappedLabel = '3级/可能良性'
      if (merged[mappedLabel]) merged[mappedLabel].count += item.count
      else merged[mappedLabel] = { label: mappedLabel, count: item.count, type: map[mappedLabel] }
    }
  }
  return Object.values(merged)
}

const diagnosticTrendData = computed(() => {
  const raw = diagnosticTrend.value.length > 0 ? diagnosticTrend.value : DEMO_TREND
  return {
    labels: raw.map(d => d.month),
    datasets: [
      {
        label: '总诊断数',
        data: raw.map(d => parseInt(d.total) || 0),
        borderColor: C.line1,
        backgroundColor: (ctx) => {
          const ch = ctx.chart; const { ctx: c, chartArea } = ch
          if (!chartArea) return `${C.line1}14`
          return createGradient(c, `${C.line1}20`, `${C.line1}02`)
        },
        fill: true, tension: 0.4, pointRadius: 3, pointHoverRadius: 6,
        pointBackgroundColor: C.line1, pointBorderColor: '#fff', pointBorderWidth: 2,
        borderWidth: 2.2
      },
      {
        label: '异常风险',
        data: raw.map(d => parseInt(d.malignant) || 0),
        borderColor: C.line2,
        backgroundColor: (ctx) => {
          const ch = ctx.chart; const { ctx: c, chartArea } = ch
          if (!chartArea) return `${C.line2}14`
          return createGradient(c, `${C.line2}1c`, `${C.line2}02`)
        },
        fill: true, tension: 0.4, pointRadius: 3, pointHoverRadius: 6,
        pointBackgroundColor: C.line2, pointBorderColor: '#fff', pointBorderWidth: 2,
        borderWidth: 2.2
      },
      {
        label: '相对稳定',
        data: raw.map(d => parseInt(d.benign) || 0),
        borderColor: C.line3,
        backgroundColor: (ctx) => {
          const ch = ctx.chart; const { ctx: c, chartArea } = ch
          if (!chartArea) return `${C.line3}14`
          return createGradient(c, `${C.line3}18`, `${C.line3}02`)
        },
        fill: true, tension: 0.4, pointRadius: 3, pointHoverRadius: 6,
        pointBackgroundColor: C.line3, pointBorderColor: '#fff', pointBorderWidth: 2,
        borderWidth: 2.2
      }
    ]
  }
})

const lineChartOptions = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: legendStyle, tooltip: tooltipStyle },
  scales: {
    y: {
      beginAtZero: true,
      grid: { color: C.gridColor, drawBorder: false },
      ticks: { color: C.textMuted, font: { size: 11, weight: '400' }, padding: 8 },
      border: { display: false }
    },
    x: {
      grid: { display: false },
      ticks: { color: C.textMuted, font: { size: 11, weight: '400' }, padding: 8 },
      border: { display: false }
    }
  },
  interaction: { intersect: false, mode: 'index' },
  elements: { line: { capBezierPoints: true } }
}

const lungStatusDoughnutData = computed(() => {
  const raw = mergeLungData(lungStatusData.value.length > 0 ? lungStatusData.value : DEMO_LUNG)
  const colorMap = { success: C.ring1, info: C.ring2, warning: C.ring3, danger: C.ring4 }
  return {
    labels: raw.map(d => d.label),
    datasets: [{
      data: raw.map(d => d.count),
      backgroundColor: raw.map(d => colorMap[d.type] || C.ring2),
      borderColor: '#ffffff',
      borderWidth: 2,
      hoverOffset: 6,
      hoverBorderColor: '#fff',
      hoverBorderWidth: 2.5
    }]
  }
})

const doughnutOptions = {
  responsive: true, maintainAspectRatio: false, cutout: '72%',
  plugins: {
    centerText: { text: '分级', fontSize: 14, color: '#243042', subtext: '分布', subFontSize: 11, subColor: '#617283' },
    legend: {
      position: 'bottom',
      labels: { usePointStyle: true, pointStyle: 'circle', padding: 16, boxWidth: 8, font: { size: 11, weight: '500' }, color: C.textPrimary }
    },
    tooltip: {
      ...tooltipStyle,
      callbacks: { label: (ctx) => { const total = ctx.dataset.data.reduce((a, b) => a + b, 0); return `${ctx.label}: ${ctx.parsed}人 (${((ctx.parsed / total) * 100).toFixed(1)}%)` } }
    }
  }
}

const genderDoughnutData = computed(() => {
  const m = genderStats.value.male || 0; const f = genderStats.value.female || 0
  const male = m > 0 || f > 0 ? m : DEMO_GENDER.male; const female = m > 0 || f > 0 ? f : DEMO_GENDER.female
  return {
    labels: ['男性', '女性'],
    datasets: [{
      data: [male, female],
      backgroundColor: [C.male, C.female],
      borderColor: '#ffffff',
      borderWidth: 2.5,
      hoverOffset: 8,
      hoverBorderColor: '#fff',
      hoverBorderWidth: 3
    }]
  }
})

const genderDoughnutOptions = {
  responsive: true, maintainAspectRatio: false, cutout: '72%',
  plugins: {
    centerText: {
      text: `${(genderStats.value.male || DEMO_GENDER.male) + (genderStats.value.female || DEMO_GENDER.female)}`,
      fontSize: 20, color: '#243042', subtext: '总人数', subFontSize: 11, subColor: '#617283'
    },
    legend: {
      position: 'bottom',
      labels: { usePointStyle: true, pointStyle: 'circle', padding: 16, boxWidth: 8, font: { size: 11, weight: '500' }, color: C.textPrimary }
    },
    tooltip: {
      ...tooltipStyle,
      callbacks: { label: (ctx) => { const total = ctx.dataset.data.reduce((a, b) => a + b, 0); return `${ctx.label}: ${ctx.parsed}人 (${total > 0 ? ((ctx.parsed / total) * 100).toFixed(1) : 0}%)` } }
    }
  }
}

const probDistributionData = computed(() => {
  const raw = probabilityDistribution.value.length > 0 ? probabilityDistribution.value : DEMO_PROB
  const barColors = [C.bar1, C.bar2, C.bar3, C.bar4, C.bar5]
  return {
    labels: raw.map(d => d.prob_range),
    datasets: [{
      label: '病例数',
      data: raw.map(d => d.count),
      backgroundColor: barColors.map(c => c + 'd0'),
      borderColor: barColors,
      borderWidth: 1.2,
      borderRadius: 10,
      borderSkipped: false,
      maxBarThickness: 44
    }]
  }
})

const barChartOptions = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: { display: false }, tooltip: tooltipStyle },
  scales: {
    y: { beginAtZero: true, grid: { color: C.gridColor }, ticks: { color: C.textMuted, font: { size: 12 } }, border: { color: C.gridColor } },
    x: { grid: { display: false }, ticks: { color: C.textMuted, font: { size: 12 } }, border: { color: C.gridColor } }
  }
}

const ageBarData = computed(() => {
  const raw = ageDistribution.value.length > 0 ? ageDistribution.value : DEMO_AGE
  const barColors = ['#7aa8c7', '#a7c7d9', '#d7b1b1', '#c7d6a3', '#b9b0d7', '#d4b89f', '#8ec1b5', '#f0c9a4', '#9db7d9', '#cda7c7', '#b7c7a3', '#d8c7a7']
  return { labels: raw.map(d => d.age_range || d.range), datasets: [{ label: '人数', data: raw.map(d => d.count), backgroundColor: barColors.slice(0, raw.length), borderColor: barColors.slice(0, raw.length), borderWidth: 0, borderRadius: 8, borderSkipped: false }] }
})

const ageChartOptions = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: { display: false }, tooltip: tooltipStyle },
  scales: {
    y: { beginAtZero: true, grid: { color: C.gridColor }, ticks: { color: C.textMuted, font: { size: 12 }, stepSize: 2 }, border: { color: C.gridColor } },
    x: { grid: { display: false }, ticks: { color: C.textMuted, font: { size: 11 }, maxRotation: 45, minRotation: 30 }, border: { color: C.gridColor } }
  }
}

const fetchDashboardData = async () => {
  const userId = localStorage.getItem('user_id')
  if (!userId) return
  try {
    const res = await axios.post('/get_dashboard_stats', { user_id: userId })
    if (res.data.success) {
      stats.value = res.data.stats
      lungStatusData.value = res.data.lungStatusData || []
      ageDistribution.value = res.data.ageDistribution || []
      genderStats.value = res.data.genderStats || { male: 0, female: 0 }
      recentRecords.value = res.data.recentRecords || []
      diagnosticTrend.value = res.data.diagnosticTrend || []
      probabilityDistribution.value = res.data.probabilityDistribution || []
      detectionStats.value = res.data.detectionStats || { totalDetected: 0, avgProbability: 0 }
      archiveStats.value = res.data.archiveStats || { archived: 0, pending: 0 }
    }
  } catch (_e) { /* ignore */ }
  trendDataLoaded.value = true; lungDataLoaded.value = true; probDataLoaded.value = true; genderDataLoaded.value = true; ageDataLoaded.value = true
}

onMounted(() => { displayName.value = getDisplayName(); fetchDashboardData() })
</script>

<style scoped>
@keyframes float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-12px); } }
@keyframes slide-up { from { opacity: 0; transform: translateY(30px); } to { opacity: 1; transform: translateY(0); } }
@keyframes pulse-glow { 0%, 100% { opacity: 0.06; } 50% { opacity: 0.12; } }
@keyframes shimmer { 0% { background-position: -200% 0; } 100% { background-position: 200% 0; } }

.dashboard { padding: 28px 20px 40px; max-width: 1440px; margin: 0 auto; background: var(--bg); min-height: 100vh; }

.dashboard-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 40px; animation: slide-up 0.6s cubic-bezier(0.16, 1, 0.3, 1); }
.welcome-text h1 { font-size: 32px; font-weight: 700; color: var(--text); margin: 0 0 8px; letter-spacing: -0.02em; }
.welcome-text p { font-size: 15px; color: #6c7280; margin: 0; font-weight: 400; }
.quick-actions { display: flex; gap: 12px; }
.quick-btn { display: flex; align-items: center; gap: 8px; padding: 12px 24px; border-radius: 12px; font-size: 14px; font-weight: 600; text-decoration: none; background: rgba(255,255,255,0.85); color: var(--text); border: 1px solid rgba(36,48,66,0.08); transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1); }
.quick-btn:hover { background: rgba(255,255,255,0.96); color: var(--text); transform: translateY(-2px); box-shadow: 0 10px 28px rgba(36,48,66,0.08); border-color: rgba(123,110,168,0.22); }
.quick-btn.primary { background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%); color: white; border: none; box-shadow: 0 10px 24px rgba(74,156,109,0.18); }
.quick-btn.primary:hover { background: linear-gradient(135deg, #5aa97f, #7bc0a7); box-shadow: 0 12px 28px rgba(74,156,109,0.22); transform: translateY(-2px); }
.quick-btn svg { width: 18px; height: 18px; }

.stats-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 18px; margin-bottom: 30px; }

.stat-card { 
  position: relative; 
  border-radius: 20px; 
  padding: 22px 20px; 
  display: flex; 
  flex-direction: column; 
  align-items: flex-start; 
  gap: 14px; 
  overflow: hidden; 
  cursor: default; 
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1); 
  animation: slide-up 0.6s cubic-bezier(0.16, 1, 0.3, 1); 
  animation-fill-mode: backwards; 
  box-shadow: 0 10px 26px rgba(36,48,66,0.06); 
  text-align: left;
  background: rgba(255,255,255,0.9);
  border: 1px solid rgba(36,48,66,0.08);
}

.stat-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: currentColor;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.stat-card:hover::before {
  opacity: 0.2;
}

.stat-card:nth-child(1) { animation-delay: 0.05s; color: #5f7ea6; } 
.stat-card:nth-child(2) { animation-delay: 0.1s; color: #86a79a; } 
.stat-card:nth-child(3) { animation-delay: 0.15s; color: #d28b8b; } 
.stat-card:nth-child(4) { animation-delay: 0.2s; color: #c3a58a; } 
.stat-card:nth-child(5) { animation-delay: 0.25s; color: #7b98c0; } 
.stat-card:nth-child(6) { animation-delay: 0.3s; color: #a79ac7; }

.stat-card-bg { 
  position: absolute; 
  inset: 0; 
  opacity: 0.03; 
  z-index: 0;
  background: currentColor;
  transition: opacity 0.3s ease;
}

.stat-card:hover .stat-card-bg {
  opacity: 0.06;
}

.stat-card:hover { 
  transform: translateY(-4px); 
  box-shadow: 0 14px 34px rgba(36,48,66,0.08);
  border-color: currentColor;
}

.stat-card:hover .stat-decoration { opacity: 0.08; transform: scale(1.3); }
.stat-card:hover .stat-icon { transform: scale(1.05); }
.stat-card:hover .stat-value { letter-spacing: 0.02em; }

.stat-icon { 
  width: 48px; 
  height: 48px; 
  border-radius: 14px; 
  display: flex; 
  align-items: center; 
  justify-content: center; 
  position: relative; 
  z-index: 1; 
  flex-shrink: 0; 
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  background: linear-gradient(135deg, #eef4f8 0%, #dfe9f1 100%);
  color: #4a9c6d;
  opacity: 0.95;
}

.stat-icon svg { 
  width: 24px; 
  height: 24px; 
}

.stat-info { 
  display: flex; 
  flex-direction: column; 
  position: relative; 
  z-index: 1; 
}

.stat-label { 
  font-size: 12px; 
  color: #667085; 
  font-weight: 600; 
  letter-spacing: 0.06em; 
  text-transform: uppercase; 
}

.stat-value { 
  font-size: 30px; 
  font-weight: 700; 
  color: currentColor; 
  line-height: 1; 
  letter-spacing: -0.03em; 
  transition: all 0.3s ease; 
}

.stat-decoration { 
  position: absolute; 
  right: -20px; 
  bottom: -20px; 
  width: 100px; 
  height: 100px; 
  border-radius: 50%; 
  opacity: 0.04; 
  transition: all 0.6s cubic-bezier(0.16, 1, 0.3, 1); 
  z-index: 0; 
  background: radial-gradient(circle, currentColor, transparent);
}
.stat-card.pending .stat-icon { background: linear-gradient(135deg, #eef4f8 0%, #e6efe8 100%); color: #86a79a; box-shadow: 0 4px 14px rgba(134,167,154,0.16); }

.stat-info { display: flex; flex-direction: column; position: relative; z-index: 1; }
.stat-label { font-size: 12px; color: #667085; margin-bottom: 4px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; }
.stat-value { font-size: 30px; font-weight: 800; color: #243042; line-height: 1; letter-spacing: -0.5px; transition: all 0.4s ease; }
.stat-card.patients .stat-value { color: #5f7ea6; }
.stat-card.records .stat-value { color: #86a79a; }
.stat-card.detected .stat-value { color: #d28b8b; }
.stat-card.avg-prob .stat-value { color: #c3a58a; }
.stat-card.archived .stat-value { color: #7b98c0; }
.stat-card.pending .stat-value { color: #a79ac7; }

.stat-decoration { position: absolute; right: -18px; bottom: -18px; width: 100px; height: 100px; border-radius: 50%; opacity: 0.06; transition: all 0.6s cubic-bezier(0.16, 1, 0.3, 1); z-index: 0; }
.stat-card.patients .stat-decoration { background: radial-gradient(circle, #5f7ea6, transparent); }
.stat-card.records .stat-decoration { background: radial-gradient(circle, #86a79a, transparent); }
.stat-card.detected .stat-decoration { background: radial-gradient(circle, #d28b8b, transparent); }
.stat-card.avg-prob .stat-decoration { background: radial-gradient(circle, #c3a58a, transparent); }
.stat-card.archived .stat-decoration { background: radial-gradient(circle, #7b98c0, transparent); }
.stat-card.pending .stat-decoration { background: radial-gradient(circle, #a79ac7, transparent); }

.charts-row { display: grid; grid-template-columns: repeat(2, 1fr); gap: 22px; margin-bottom: 28px; animation: slide-up 0.7s cubic-bezier(0.16, 1, 0.3, 1); animation-fill-mode: backwards; animation-delay: 0.2s; }
.charts-row.three-col { grid-template-columns: repeat(3, 1fr); }

.chart-card { 
  background: rgba(255,255,255,0.9); 
  border-radius: 20px; 
  border: 1px solid rgba(36,48,66,0.08); 
  overflow: hidden; 
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1); 
  box-shadow: 0 10px 26px rgba(36,48,66,0.06); 
}

.chart-card:hover { 
  transform: translateY(-2px); 
  border-color: rgba(123,110,168,0.22); 
  box-shadow: 0 14px 32px rgba(36,48,66,0.08); 
}

.chart-card.wide { grid-column: 1 / -1; }

.chart-header { 
  padding: 24px 28px; 
  border-bottom: 1px solid rgba(36,48,66,0.08); 
  display: flex; 
  align-items: center; 
  gap: 12px; 
}

.header-icon { 
  width: 36px; 
  height: 36px; 
  border-radius: 10px; 
  display: flex; 
  align-items: center; 
  justify-content: center; 
  transition: all 0.3s ease; 
  background: rgba(123,110,168,0.08);
  border: 1px solid rgba(123,110,168,0.12);
}

.header-icon svg { 
  width: 18px; 
  height: 18px; 
}

.chart-card:hover .header-icon { 
  transform: scale(1.05); 
  background: var(--card-bg);
}

.header-icon.trend-icon { color: #5f7ea6; }
.header-icon.lung-icon { color: #86a79a; }
.header-icon.gender-icon { color: #d28b8b; }
.header-icon.prob-icon { color: #c3a58a; }
.header-icon.age-icon { color: #7b98c0; }
.header-icon.recent-icon { color: #a79ac7; }

.chart-header h3 { 
  font-size: 16px; 
  font-weight: 600; 
  color: #273244; 
  margin: 0; 
  display: flex; 
  align-items: center; 
  gap: 10px; 
}

.chart-body { 
  padding: 22px 24px 24px; 
  height: 320px; 
  position: relative; 
}

.age-chart-body { 
  height: 320px; 
}

.chart-canvas { 
  width: 100% !important; 
  height: 100% !important; 
}

.chart-empty { 
  display: flex; 
  flex-direction: column; 
  align-items: center; 
  justify-content: center; 
  height: 100%; 
  color: var(--muted); 
  gap: 12px; 
}

.recent-section { 
  background: var(--card-bg); 
  border-radius: var(--radius-lg); 
  border: 1px solid var(--border); 
  overflow: hidden; 
  animation: slide-up 0.8s cubic-bezier(0.16, 1, 0.3, 1); 
  animation-fill-mode: backwards; 
  animation-delay: 0.3s; 
  box-shadow: var(--shadow); 
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1); 
}

.recent-section:hover { 
  box-shadow: var(--shadow-md); 
  transform: translateY(-2px); 
}

.section-header { 
  display: flex; 
  justify-content: space-between; 
  align-items: center; 
  padding: 24px 28px; 
  border-bottom: 1px solid rgba(36,48,66,0.08); 
  gap: 10px; 
}

.section-header h3 { 
  font-size: 16px; 
  font-weight: 600; 
  color: #273244; 
  margin: 0; 
  display: flex; 
  align-items: center; 
  gap: 10px; 
}

.view-all { 
  font-size: 14px; 
  color: #7b6ea8; 
  text-decoration: none; 
  font-weight: 500; 
  transition: all 0.3s ease; 
}

.view-all:hover { 
  color: #9b87c9; 
  transform: translateX(2px); 
  display: inline-block; 
}
.recent-list { padding: 10px; }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 60px 20px; color: #7b8794; }
.empty-state svg { width: 64px; height: 64px; margin-bottom: 16px; opacity: 0.4; }
.empty-state p { margin: 0; font-size: 15px; }
.record-item { display: flex; align-items: center; gap: 16px; padding: 14px 16px; border-radius: 14px; transition: all 0.35s cubic-bezier(0.16, 1, 0.3, 1); }
.record-item:hover { background: rgba(123,110,168,0.06); transform: translateX(8px); box-shadow: 0 4px 16px rgba(123,110,168,0.06); }
.record-icon { width: 46px; height: 46px; border-radius: 14px; display: flex; align-items: center; justify-content: center; transition: all 0.3s ease; }
.record-item:hover .record-icon { transform: scale(1.08); }
.record-icon svg { width: 22px; height: 22px; }
.record-icon.danger { background: rgba(191,92,121,0.1); color: #b75678; }
.record-icon.success { background: rgba(123,110,168,0.1); color: #7b6ea8; }
.record-info { flex: 1; }
.record-name { font-size: 15px; font-weight: 600; color: #273244; }
.record-file { font-size: 13px; color: #7b8794; margin-top: 2px; }
.record-status { flex-shrink: 0; }
.record-time { font-size: 13px; color: #7b8794; flex-shrink: 0; }

@media (max-width: 1200px) {
  .stats-grid { grid-template-columns: repeat(3, 1fr); }
  .charts-row { grid-template-columns: 1fr; }
  .charts-row.three-col { grid-template-columns: 1fr; }
  .chart-card.wide { grid-column: 1; }
}
@media (max-width: 768px) {
  .dashboard-header { flex-direction: column; align-items: flex-start; gap: 20px; }
  .stats-grid { grid-template-columns: repeat(2, 1fr); }
  .quick-actions { width: 100%; }
  .quick-btn { flex: 1; justify-content: center; }
}
</style>
