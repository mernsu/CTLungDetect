<template>
  <div class="home-container">
    <section class="detect-shell">
      <header class="detect-hero">
        <div class="hero-copy">
          <div class="hero-badge"><span class="pulse-dot"></span>诊断中心</div>
          <h1>影像检测与复核</h1>
          <p>上传后自动预览并生成真实检测结果。</p>
          <div class="hero-actions">
            <button class="primary-action" @click="triggerFileInput">选择影像文件</button>
            <button class="secondary-action" v-if="filesList.length" @click="clearFiles">清空当前文件</button>
          </div>
        </div>

        <div class="hero-metrics">
          <div class="metric-card"><span class="metric-label">格式</span><strong>DICOM / ZIP / MHD / NPY</strong></div>
          <div class="metric-card"><span class="metric-label">文件</span><strong>{{ filesList.length }}</strong></div>
          <div class="metric-card"><span class="metric-label">状态</span><strong>{{ loading ? '分析中' : filesList.length ? '已上传' : '待上传' }}</strong></div>
        </div>
      </header>

      <div class="detect-grid">
        <section class="panel upload-panel">
          <div class="panel-head">
            <div>
              <h2>上传</h2>
              <p>拖拽或选择文件后，系统会自动调用后端预览与检测接口。</p>
            </div>
          </div>

          <div class="workflow-strip" v-if="workflowSteps.length">
            <div v-for="step in workflowSteps" :key="step.id" class="workflow-step" :class="step.status">
              <span class="workflow-dot"></span>
              <span class="workflow-text">{{ step.label }}</span>
            </div>
          </div>

          <div class="upload-area" :class="{ 'is-dragover': isDragOver, 'has-files': filesList.length > 0 }" @dragover.prevent="isDragOver = true" @dragleave.prevent="isDragOver = false" @drop.prevent="onDrop">
            <input ref="fileInputRef" type="file" multiple style="display:none" accept=".npy,.jpg,.jpeg,.png,.bmp,.dcm,.dicom,.zip,.ima,.mhd,.raw" @change="onFileChange" />

            <div v-if="filesList.length === 0" class="upload-placeholder" @click="triggerFileInput">
              <div class="upload-icon-wrapper">
                <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
              </div>
              <h3 class="upload-title">拖拽影像到此处，或点击上传</h3>
              <p class="upload-hint">支持 DICOM、CT 压缩包、JPG / PNG、NPY、MHD(.mhd+.raw)</p>
              <div class="supported-formats">
                <span class="format-tag">DICOM</span>
                <span class="format-tag format-zip">CT序列</span>
                <span class="format-tag format-img">图像</span>
                <span class="format-tag format-npy">NPY</span>
                <span class="format-tag format-mhd">MHD</span>
              </div>
            </div>

            <div v-else class="file-preview-list">
              <div v-for="(file, index) in filePreviews" :key="index" class="file-preview-card">
                <div class="preview-file-info">
                  <div v-if="file.previewUrl" class="preview-image-container" @click="previewImage(file.previewUrl)">
                    <img :src="file.previewUrl" :alt="file.name" class="preview-image-thumb" />
                  </div>
                  <div v-else class="preview-image-placeholder" @click="triggerFileInput">
                    <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                      <polyline points="14 2 14 8 20 8" />
                    </svg>
                  </div>
                  <div class="preview-file-meta">
                    <span class="preview-file-name" :title="file.name">{{ file.name }}</span>
                    <span class="preview-file-badge" :class="file.typeClass">{{ file.typeLabel }}</span>
                  </div>
                </div>
                <div class="preview-actions">
                  <button v-if="file.isZip" class="preview-ct-btn" @click.stop="previewCtSeries(file, index)" :disabled="loading || previewingCt">
                    {{ previewingCtSeriesId === file.name ? '提取中...' : '预览CT序列' }}
                  </button>
                  <button class="preview-remove-btn" @click.stop="removeFile(index)" :disabled="loading">×</button>
                </div>
              </div>
            </div>
          </div>

          <div v-if="filesList.length > 0" class="upload-actions compact-actions">
            <div class="patient-info-trigger">
              <el-button text @click="showPatientForm = !showPatientForm">患者信息（可选）</el-button>
            </div>
            <div class="action-buttons">
              <el-button :disabled="loading" @click="clearFiles">清空</el-button>
              <el-button type="success" size="large" :loading="loading" @click="confirmAndStart" class="analyze-btn">{{ loading ? `分析中 ${processedCount}/${validFileCount}` : '开始智能分析' }}</el-button>
            </div>
            <div v-if="loading" class="detect-progress-bar">
              <el-progress :percentage="detectPercentage" :stroke-width="14" :text-inside="true">
                <span class="progress-text">{{ processedCount }} / {{ validFileCount }}</span>
              </el-progress>
            </div>
          </div>
        </section>

        <transition name="slide-fade">
          <section v-if="showPatientForm" class="panel patient-form-section">
            <div class="panel-head"><div><h2>患者</h2><p>选填信息。</p></div></div>
            <el-tabs v-model="patientFormMode" class="patient-tabs">
              <el-tab-pane label="从档案选择" name="select">
                <el-form label-width="96px" class="patient-form">
                  <el-form-item label="患者档案">
                    <el-select v-model="selectedPatient" placeholder="选择已有患者" style="width: 100%" filterable clearable @change="onPatientSelected">
                      <el-option v-for="p in patientsList" :key="p.patient_id" :label="`${p.name} (${p.patient_id})`" :value="p.patient_id" />
                    </el-select>
                  </el-form-item>
                  <div class="patient-archive-summary">{{ patientArchiveSummary }}</div>
                </el-form>
              </el-tab-pane>
              <el-tab-pane label="快速录入" name="quick">
                <el-form :model="patientForm" label-width="96px" class="patient-form">
                  <el-row :gutter="16">
                    <el-col :span="24"><el-form-item label="姓名"><el-input v-model="patientForm.patient_name" placeholder="请输入姓名" /></el-form-item></el-col>
                    <el-col :span="12"><el-form-item label="性别"><el-select v-model="patientForm.gender" placeholder="请选择" style="width: 100%"><el-option label="男" value="男" /><el-option label="女" value="女" /></el-select></el-form-item></el-col>
                    <el-col :span="12"><el-form-item label="年龄"><el-input-number v-model="patientForm.age" :min="0" :max="150" style="width: 100%" /></el-form-item></el-col>
                  </el-row>
                </el-form>
              </el-tab-pane>
            </el-tabs>
          </section>
        </transition>

        <transition name="slide-fade">
          <section v-if="!loading && results.length > 0" class="panel results-section">
            <div class="results-toolbar">
              <div class="panel-head"><div><h2>结果工作台</h2><p>检测结束后生成关键指标、数据库对比与结果预览。</p></div></div>
              <el-tag type="success" effect="plain" round>已生成</el-tag>
            </div>

            <div class="workbench-summary">
              <div class="summary-card highlight">
                <span class="summary-label">本次检测</span>
                <strong>{{ results.length }}</strong>
                <small>份影像</small>
              </div>
              <div class="summary-card">
                <span class="summary-label">高风险病例</span>
                <strong>{{ dashboardStats?.stats?.totalPatients || 0 }}</strong>
                <small>患者总数</small>
              </div>
              <div class="summary-card">
                <span class="summary-label">历史记录</span>
                <strong>{{ dashboardStats?.stats?.totalRecords || 0 }}</strong>
                <small>全部检测记录</small>
              </div>
              <div class="summary-card">
                <span class="summary-label">归档数量</span>
                <strong>{{ dashboardStats?.archiveStats?.archived || 0 }}</strong>
                <small>已归档</small>
              </div>
              <div class="summary-card">
                <span class="summary-label">未归档</span>
                <strong>{{ dashboardStats?.archiveStats?.pending || 0 }}</strong>
                <small>待处理</small>
              </div>
              <div class="summary-card db-compare">
                <span class="summary-label">高风险病例</span>
                <strong>{{ dashboardStats?.detectionStats?.totalDetected || 0 }}</strong>
                <small>平均概率 {{ dashboardStats?.detectionStats?.avgProbability || 0 }}%</small>
              </div>
            </div>

            <div class="comparison-panel">
              <div class="comparison-head">
                <h3>检测数据概览</h3>
              </div>
              <div class="comparison-grid">
                <div class="comparison-item">
                  <label>性别分布</label>
                  <strong>男 {{ dashboardStats?.genderStats?.male || 0 }} / 女 {{ dashboardStats?.genderStats?.female || 0 }}</strong>
                  <small>患者统计</small>
                </div>
                <div class="comparison-item">
                  <label>检测趋势</label>
                  <strong>{{ dashboardStats?.diagnosticTrend?.length || 0 }}</strong>
                  <small>月度记录</small>
                </div>
                <div class="comparison-item">
                  <label>概率分布</label>
                  <strong>{{ dashboardStats?.probabilityDistribution?.length || 0 }}</strong>
                  <small>风险区间</small>
                </div>
                <div class="comparison-item">
                  <label>肺部分级</label>
                  <strong>{{ dashboardStats?.lungStatusData?.length || 0 }}</strong>
                  <small>Lung-RADS分类</small>
                </div>
              </div>
            </div>

            <div class="trend-panel">
              <div class="comparison-head">
                <h3>月度检测趋势</h3>
              </div>
              <div class="trend-legend">
                <span><i class="legend-dot total"></i>总记录</span>
                <span><i class="legend-dot malignant"></i>恶性/高风险</span>
                <span><i class="legend-dot benign"></i>良性/低风险</span>
              </div>
              <div class="trend-chart-shell">
                <div class="trend-chart-axis y-axis">
                  <span>{{ trendChart.maxTotal }}</span>
                  <span>{{ Math.ceil(trendChart.maxTotal / 2) }}</span>
                  <span>0</span>
                </div>
                <div class="trend-chart-wrap">
                  <svg viewBox="0 0 1000 300" class="trend-chart-svg" preserveAspectRatio="none">
                    <defs>
                      <linearGradient id="trendLineTotal" x1="0" x2="1" y1="0" y2="0">
                        <stop offset="0%" stop-color="#4a9c6d" />
                        <stop offset="100%" stop-color="#2f6f4d" />
                      </linearGradient>
                      <linearGradient id="trendLineMalignant" x1="0" x2="1" y1="0" y2="0">
                        <stop offset="0%" stop-color="#ef4444" />
                        <stop offset="100%" stop-color="#b91c1c" />
                      </linearGradient>
                      <linearGradient id="trendLineBenign" x1="0" x2="1" y1="0" y2="0">
                        <stop offset="0%" stop-color="#3b82f6" />
                        <stop offset="100%" stop-color="#1d4ed8" />
                      </linearGradient>
                    </defs>
                    <g v-if="trendChart.points.length">
                      <polyline :points="trendChart.points.map(p => `${p.x},${p.yTotal}`).join(' ')" fill="none" stroke="url(#trendLineTotal)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" />
                      <polyline :points="trendChart.points.map(p => `${p.x},${p.yMalignant}`).join(' ')" fill="none" stroke="url(#trendLineMalignant)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="8 6" />
                      <polyline :points="trendChart.points.map(p => `${p.x},${p.yBenign}`).join(' ')" fill="none" stroke="url(#trendLineBenign)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="4 5" />
                      <circle v-for="point in trendChart.points" :key="point.month" :cx="point.x" :cy="point.yTotal" r="6" fill="#fff" stroke="#4a9c6d" stroke-width="3" />
                      <circle v-for="point in trendChart.points" :key="`${point.month}-m`" :cx="point.x" :cy="point.yMalignant" r="4" fill="#fff" stroke="#ef4444" stroke-width="2" />
                      <circle v-for="point in trendChart.points" :key="`${point.month}-b`" :cx="point.x" :cy="point.yBenign" r="4" fill="#fff" stroke="#3b82f6" stroke-width="2" />
                      <g v-for="point in trendChart.points" :key="`${point.month}-label`">
                        <text :x="point.x" y="280" text-anchor="middle" class="trend-month-label">{{ point.month }}</text>
                        <text :x="point.x" :y="point.yTotal - 14" text-anchor="middle" class="trend-value-label">{{ point.total }}</text>
                      </g>
                    </g>
                    <g v-else>
                      <text x="500" y="150" text-anchor="middle" class="trend-empty-label">暂无趋势数据</text>
                    </g>
                  </svg>
                </div>
              </div>
            </div>

            <div class="distribution-row">
              <div class="distribution-panel">
                <div class="comparison-head">
                  <h3>恶性概率分布</h3>
                </div>
                <div class="bar-chart-wrap">
                  <div v-if="probabilityChart.bars.length" class="bar-chart compact">
                    <div v-for="bar in probabilityChart.bars" :key="bar.label" class="bar-item">
                      <div class="bar-column"><span class="bar-fill" :style="{ height: `${bar.height}%`, background: bar.gradient }"></span></div>
                      <strong>{{ bar.count }}</strong>
                      <small>{{ bar.label }}</small>
                    </div>
                  </div>
                  <div v-else class="trend-empty-label">暂无概率分布数据</div>
                </div>
              </div>

              <div class="status-panel">
                <div class="comparison-head">
                  <h3>Lung-RADS分级分布</h3>
                </div>
                <div class="status-list" v-if="statusChart.items.length">
                  <div v-for="item in statusChart.items" :key="item.label" class="status-row">
                    <div class="status-meta"><strong>{{ item.label }}</strong><small>{{ item.count }} 例</small></div>
                    <div class="status-track"><span class="status-fill" :style="{ width: `${item.percent}%`, background: item.gradient }"></span></div>
                    <span class="status-percent">{{ item.percent }}%</span>
                  </div>
                </div>
                <div v-else class="trend-empty-label">暂无分级数据</div>
              </div>
            </div>

            <div v-for="(result, index) in results" :key="index" class="result-card">
              <div class="result-highlight-section">
                <div class="result-diagnosis-badge">
                  <el-tag :type="result.has_nodule ? 'danger' : 'success'" effect="dark" size="large">{{ result.lung_report ? result.lung_report.lung_rads_text : result.diagnosis }}</el-tag>
                  <h3 class="result-diagnosis-title">{{ result.diagnosis }}</h3>
                  <div class="result-probability-display">
                    <span class="probability-value">{{ (result.probability * 100).toFixed(1) }}%</span>
                    <span class="probability-label">恶性概率</span>
                  </div>
                </div>
              </div>

              <div class="result-overlay-section">
                <!-- 3D序列：展示所有结节切片 -->
                <div v-if="result.series_mode === '3d' && result.nodule_slices && result.nodule_slices.length > 0" class="nodule-slices-container">
                  <div class="nodule-slices-title">检测到 {{ result.nodule_slices.length }} 个结节切片</div>
                  <div v-for="(ns, nsIdx) in result.nodule_slices" :key="nsIdx" class="nodule-slice-row">
                    <div class="nodule-slice-header">
                      <el-tag type="warning" effect="dark" size="small">切片 #{{ ns.slice_idx }}</el-tag>
                      <span class="nodule-slice-prob">恶性概率: {{ (ns.probability * 100).toFixed(1) }}%</span>
                      <span v-if="ns.nodule_diameter_mm" class="nodule-slice-size">直径: {{ ns.nodule_diameter_mm }}mm</span>
                    </div>
                    <div class="result-images-grid">
                      <div v-if="ns.slice_image_base64" class="result-image-item">
                        <div class="result-image-label">原始影像 (切片 #{{ ns.slice_idx }})</div>
                        <div class="result-image-wrap">
                          <img :src="ns.slice_image_base64" alt="原始影像" class="result-overlay-image" @click="previewImage(ns.slice_image_base64)" />
                        </div>
                      </div>
                      <div v-if="ns.mask_base64" class="result-image-item">
                        <div class="result-image-label">掩膜 (切片 #{{ ns.slice_idx }})</div>
                        <div class="result-image-wrap">
                          <img :src="ns.mask_base64" alt="掩膜" class="result-overlay-image" @click="previewImage(ns.mask_base64)" />
                        </div>
                      </div>
                      <div v-if="ns.overlay_base64" class="result-image-item">
                        <div class="result-image-label">掩膜叠加 (切片 #{{ ns.slice_idx }})</div>
                        <div class="result-image-wrap">
                          <img :src="ns.overlay_base64" alt="掩膜叠加" class="result-overlay-image" @click="previewImage(ns.overlay_base64)" />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <!-- 2D/单张 或 3D无结节：展示逻辑 -->
                <div v-else>
                  <div v-if="!result.has_nodule && result.previewUrl" class="result-image-single">
                    <div class="result-image-label">原始影像</div>
                    <div class="result-image-wrap result-image-wrap-center">
                      <img :src="result.previewUrl" alt="原始影像" class="result-overlay-image" @click="previewImage(result.previewUrl)" />
                    </div>
                  </div>
                  <div v-else class="result-images-grid">
                    <div v-if="result.previewUrl" class="result-image-item">
                      <div class="result-image-label">原始影像</div>
                      <div class="result-image-wrap">
                        <img :src="result.previewUrl" alt="原始影像" class="result-overlay-image" @click="previewImage(result.previewUrl)" />
                      </div>
                    </div>
                    <div v-if="result.mask_preview_url || result.mask_base64 || result.mask_url" class="result-image-item">
                      <div class="result-image-label">掩膜</div>
                      <div class="result-image-wrap">
                        <img :src="result.mask_preview_url || result.mask_base64 || result.mask_url" alt="掩膜" class="result-overlay-image" @click="previewImage(result.mask_preview_url || result.mask_base64 || result.mask_url)" />
                      </div>
                    </div>
                    <div v-if="result.overlay_preview_url || result.overlay_base64" class="result-image-item">
                      <div class="result-image-label">掩膜叠加</div>
                      <div class="result-image-wrap">
                        <img :src="result.overlay_preview_url || result.overlay_base64" alt="掩膜叠加" class="result-overlay-image" @click="previewImage(result.overlay_preview_url || result.overlay_base64)" />
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="result-body">
                <div class="lung-report-section">
                  <h4 class="report-title">检测结果</h4>
                  <div class="report-grid">
                    <div class="report-item"><div class="report-label">结节状态</div><div class="report-value">{{ result.lung_report?.nodule_status_text || '-' }}</div></div>
                    <div class="report-item"><div class="report-label">结节数量</div><div class="report-value">{{ result.lung_report?.nodule_count_text || '-' }}</div></div>
                    <div class="report-item"><div class="report-label">密度/性质</div><div class="report-value">{{ result.lung_report?.density_text || '-' }}</div></div>
                    <div class="report-item"><div class="report-label">大小</div><div class="report-value">{{ result.lung_report?.size_text || '-' }}</div></div>
                    <div class="report-item"><div class="report-label">位置</div><div class="report-value">{{ result.lung_report?.location_text || '-' }}</div></div>
                    <div class="report-item"><div class="report-label">Lung-RADS</div><div class="report-value">{{ result.lung_report?.lung_rads_text || '-' }}</div></div>
                    <div v-if="result.lung_report?.slice_indices_text && result.lung_report?.slice_indices_text !== '无'" class="report-item report-item-full">
                      <div class="report-label">结节所在切片</div>
                      <div class="report-value">{{ result.lung_report?.slice_indices_text }}</div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="result-actions">
                <el-button type="primary" size="large" @click="handleGenerateReport(result)" :loading="result.generatingReport" class="report-btn">生成报告</el-button>
                <el-button type="success" size="large" @click="openReport(result)" :disabled="!result.reportGenerated" class="report-btn" :class="{ 'is-disabled': !result.reportGenerated }">查看报告</el-button>
                <el-button :type="result.series_id ? 'primary' : 'info'" size="large" @click="open3DViewer(result)" :disabled="!result.series_id" class="report-btn">查看 3D 序列</el-button>
                <el-button :type="result.series_id ? 'danger' : 'info'" size="large" @click="open3DMeshViewer(result)" :disabled="!result.series_id" class="report-btn">3D肺部重建</el-button>
                <el-button type="danger" size="large" plain @click="openCorrection(result)" class="report-btn">掩膜修正</el-button>
              </div>

              <div class="metric-bar">
                <div class="metric-pill">
                  <span>检测概率</span>
                  <strong>{{ (result.probability * 100).toFixed(1) }}%</strong>
                </div>
                <div class="metric-pill" :class="result.has_nodule ? 'risk' : 'safe'">
                  <span>风险判断</span>
                  <strong>{{ result.has_nodule ? '高风险' : '低风险' }}</strong>
                </div>
                <div class="metric-pill">
                  <span>历史记录</span>
                  <strong>{{ result.history_id ? '已入库' : '未入库' }}</strong>
                </div>
                <div class="metric-pill">
                  <span>序列模式</span>
                  <strong>{{ result.series_mode === '3d' ? '3D 序列' : '单张/二维' }}</strong>
                </div>
              </div>
            </div>
          </section>
        </transition>
      </div>
    </section>

    <el-dialog v-model="previewVisible" width="70%" top="2vh" class="image-preview-dialog" :close-on-click-modal="true" destroy-on-close>
      <div class="preview-container">
        <img :src="previewUrl" alt="预览" />
      </div>
    </el-dialog>

    <el-dialog v-model="modelSelectVisible" width="560px" top="10vh" class="model-select-dialog" :close-on-click-modal="false" destroy-on-close>
      <template #header>
        <div>
          <h3 class="model-select-title">选择AI模型</h3>
          <p class="model-select-subtitle">请选择用于生成报告的AI模型提供商及模型</p>
        </div>
      </template>

      <div class="model-list">
        <div v-for="provider in availableProviders" :key="provider.provider_key" class="provider-group">
          <div class="provider-group-header">
            <span class="provider-group-name">{{ provider.provider_name }}</span>
            <span class="provider-group-env">{{ provider.env_key }}</span>
          </div>
          <div class="provider-models">
            <div
              v-for="model in provider.models"
              :key="model.model_key"
              class="model-card"
              :class="{ selected: selectedProvider === provider.provider_key && selectedModel === model.model_key }"
              @click="selectedProvider = provider.provider_key; selectedModel = model.model_key"
            >
              <div class="model-card-header">
                <span class="model-card-name">{{ model.model_name }}</span>
                <span v-if="selectedProvider === provider.provider_key && selectedModel === model.model_key" class="model-check">✓</span>
              </div>
              <p class="model-card-desc">{{ model.description }}</p>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <el-button @click="modelSelectVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmModelAndGenerate">确认生成</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="reportDialogVisible" width="88%" top="5vh" class="report-dialog" destroy-on-close @closed="closeReportDialog">
      <template #header>
        <div>
          <h3 class="report-dialog-title">AI 检测报告</h3>
          <p class="report-dialog-subtitle">实时生成报告，请稍候...</p>
        </div>
      </template>

      <div class="report-preview-shell">
        <div v-if="reportSteps.length" class="report-steps-bar">
          <div v-for="step in reportSteps" :key="step.id" class="report-step-tag" :class="step.status">
            <span class="step-dot" :class="step.status"></span>
            <span>{{ step.label }}</span>
          </div>
        </div>

        <div v-if="streamingReportText" class="streaming-report-box">
          <div class="streaming-report-content" v-html="renderedStreamingReport"></div>
          <div v-if="reportStreaming" class="streaming-cursor">|</div>
        </div>

        <div v-if="currentReportPdfUrl" class="pdf-viewer-container">
          <iframe :src="currentReportPdfUrl" class="pdf-iframe" frameborder="0"></iframe>
        </div>

        <div v-if="!streamingReportText && !currentReportPdfUrl && !reportStreaming" class="empty-preview-box">
          <p>报告生成中，请稍候...</p>
        </div>
      </div>

      <template #footer>
        <el-button @click="reportDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="downloadReport(currentReportHistoryId)" :disabled="!currentReportPdfUrl" style="margin-left: 12px;">下载 PDF 报告</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="viewerDialogVisible" width="92%" top="4vh" class="ct-viewer-dialog" destroy-on-close>
      <template #header>
        <div>
          <h3 class="viewer-dialog-title">3D CT 序列预览</h3>
          <p class="viewer-dialog-subtitle">支持切片浏览、窗宽窗位调整、掩膜叠加与体数据信息查看。</p>
        </div>
      </template>

      <div v-if="activeViewerResult" class="viewer-shell">
        <aside class="viewer-sidebar">
          <div class="viewer-info-card">
            <div class="viewer-badge">{{ activeViewerResult.series_mode === '3d' ? '3D 序列' : '2D / 体数据' }}</div>
            <h4>{{ activeViewerResult.fileName }}</h4>
            <p>{{ activeViewerResult.diagnosis }}</p>
          </div>

          <div class="viewer-control-group">
            <div class="viewer-control-title">切片浏览</div>
            <el-slider v-model="viewerState.sliceIndex" :min="0" :max="viewerState.maxSlice" :show-tooltip="false" :disabled="!viewerLoaded" @input="drawViewerSlice" />
            <div class="viewer-control-meta">{{ viewerState.sliceIndex + 1 }} / {{ viewerState.maxSlice + 1 }}</div>
          </div>

          <div class="viewer-control-group">
            <div class="viewer-control-title">窗宽窗位</div>
            <div class="viewer-control-row">
              <span>窗位</span>
              <el-slider v-model="viewerState.windowCenter" :min="-1200" :max="400" :show-tooltip="false" :disabled="!viewerLoaded" @input="drawViewerSlice" />
            </div>
            <div class="viewer-control-row">
              <span>窗宽</span>
              <el-slider v-model="viewerState.windowWidth" :min="300" :max="3000" :show-tooltip="false" :disabled="!viewerLoaded" @input="drawViewerSlice" />
            </div>
          </div>

          <div class="viewer-control-group">
            <div class="viewer-control-title">显示模式</div>
            <el-radio-group v-model="viewerState.overlayMode" size="small" @change="drawViewerSlice">
              <el-radio-button label="none">原图</el-radio-button>
              <el-radio-button label="lung">肺掩膜</el-radio-button>
              <el-radio-button label="nodule">结节掩膜</el-radio-button>
              <el-radio-button label="both">双层叠加</el-radio-button>
            </el-radio-group>
          </div>

          <div class="viewer-control-group">
            <div class="viewer-control-title">叠加样式</div>
            <el-radio-group v-model="viewerState.blendMode" size="small" @change="drawViewerSlice">
              <el-radio-button label="alpha">透明叠加</el-radio-button>
              <el-radio-button label="contour">轮廓高亮</el-radio-button>
            </el-radio-group>
          </div>

          <div class="viewer-control-group">
            <div class="viewer-control-title">掩膜强度</div>
            <el-radio-group v-model="viewerState.maskStrength" size="small" @change="drawViewerSlice">
              <el-radio-button label="light">轻度</el-radio-button>
              <el-radio-button label="medium">中度</el-radio-button>
              <el-radio-button label="strong">强烈</el-radio-button>
            </el-radio-group>
          </div>

          <div class="viewer-stats-grid">
            <div class="viewer-stat"><span>体积尺寸</span><strong>{{ viewerState.shapeText }}</strong></div>
            <div class="viewer-stat"><span>肺掩膜</span><strong>{{ viewerState.lungMaskCount }}</strong></div>
            <div class="viewer-stat"><span>结节掩膜</span><strong>{{ viewerState.noduleMaskCount }}</strong></div>
            <div class="viewer-stat"><span>序列ID</span><strong>{{ activeViewerResult.series_id || '-' }}</strong></div>
          </div>

          <div class="viewer-action-row">
            <el-button type="primary" :disabled="!activeViewerResult.series_id" @click="open3DViewer(activeViewerResult)">打开独立查看器</el-button>
            <el-button type="danger" :disabled="!activeViewerResult.series_id" @click="open3DMeshViewer(activeViewerResult)">3D肺部重建</el-button>
            <el-button @click="resetViewerState" :disabled="!viewerLoaded">重置参数</el-button>
          </div>
        </aside>

        <main class="viewer-main">
          <div class="viewer-canvas-header">
            <div>
              <strong>{{ viewerState.statusText }}</strong>
              <p>{{ viewerState.metaText }}</p>
            </div>
            <div class="viewer-chip">Slice {{ viewerState.sliceIndex + 1 }}</div>
          </div>
          <div class="viewer-canvas-wrap">
            <canvas ref="viewerCanvasRef" class="viewer-canvas" width="1024" height="1024"></canvas>
            <div v-if="viewerLoading" class="viewer-loading-mask">{{ viewerState.loadingText }}</div>
          </div>
        </main>
      </div>

      <template #footer>
        <el-button @click="viewerDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="correctionDialogVisible" width="960px" top="3vh" class="correction-dialog" destroy-on-close @closed="onCorrectionDialogClosed">
      <template #header>
        <div>
          <h3 class="correction-title">掩膜手动修正</h3>
          <p class="correction-subtitle">在影像上绘制或擦除结节掩膜区域，修正完成后点击保存将重新计算检测结果</p>
        </div>
      </template>

      <div v-if="activeCorrectionResult" class="correction-panel">
        <div v-if="correctionNoduleList.length > 0" class="correction-nodule-bar">
          <div class="nodule-bar-left">
            <span class="nodule-bar-label">结节：</span>
            <el-select v-model="selectedCorrectionNoduleId" size="small" style="width: 180px" @change="onCorrectionNoduleChanged" placeholder="选择结节">
              <el-option v-for="n in correctionNoduleList" :key="n.id" :label="`结节 #${n.num} - ID:${n.id} - Ø${n.diameter_mm}mm`" :value="n.id" />
            </el-select>
          </div>
          <div class="nodule-bar-right">
            <el-button size="small" :disabled="correctionSliceIdx <= correctionSliceMin" @click="correctionSliceIdx = Math.max(correctionSliceMin, correctionSliceIdx - 1); loadCorrectionSlice()">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15 18 9 12 15 6"/></svg>
            </el-button>
            <el-slider v-model="correctionSliceIdx" :min="correctionSliceMin" :max="correctionSliceMax" size="small" style="width: 140px" @change="loadCorrectionSlice" />
            <span class="slice-idx-label">{{ correctionSliceIdx }} / {{ correctionSliceMax }}</span>
            <el-button size="small" :disabled="correctionSliceIdx >= correctionSliceMax" @click="correctionSliceIdx = Math.min(correctionSliceMax, correctionSliceIdx + 1); loadCorrectionSlice()">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9 18 15 12 9 6"/></svg>
            </el-button>
          </div>
        </div>
        <div class="correction-canvas-wrap">
          <div class="correction-canvas-inner">
            <canvas ref="correctionBgCanvas" class="correction-canvas correction-bg-canvas"></canvas>
            <canvas ref="correctionFgCanvas" class="correction-canvas correction-fg-canvas" @mousedown="onMaskMouseDown" @mousemove="onMaskMouseMove" @mouseup="onMaskMouseUp" @mouseleave="onMaskMouseUp"></canvas>
          </div>
          <div v-if="correctionLoading" class="correction-loading-overlay">
            <el-icon class="is-loading"><svg viewBox="0 0 24 24" width="32" height="32"><circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" stroke-width="3" stroke-dasharray="31.4 31.4" stroke-linecap="round"/></svg></el-icon>
            <span>加载影像数据...</span>
          </div>
          <div class="correction-tools">
            <div class="correction-tools-left">
              <el-button-group>
                <el-button :type="drawTool === 'brush' ? 'primary' : 'default'" size="small" @click="drawTool = 'brush'" title="在影像上绘制结节掩膜区域">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="M2 2l7.586 7.586"/><circle cx="11" cy="11" r="2"/></svg>
                  <span>画笔</span>
                </el-button>
                <el-button :type="drawTool === 'eraser' ? 'primary' : 'default'" size="small" @click="drawTool = 'eraser'" title="擦除掩膜区域">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 20H7L3 16c-.8-.8-.8-2 0-2.8L14.6 1.6c.8-.8 2-.8 2.8 0L21 5.2c.8.8.8 2 0 2.8L12 17"/><path d="M6 11l4 4"/></svg>
                  <span>橡皮擦</span>
                </el-button>
              </el-button-group>
              <el-button size="small" @click="undoMaskStroke" :disabled="maskStrokeHistory.length === 0" title="撤销上一步">
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><polyline points="1 4 1 10 7 10"/><path d="M3.5 17.5A9 9 0 1 0 2.8 10"/></svg>
                <span>撤销</span>
              </el-button>
              <el-button size="small" @click="resetMaskCanvas" title="恢复到原始掩膜">
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><polyline points="1 4 1 10 7 10"/><polyline points="23 20 23 14 17 14"/><path d="M20.5 6.5A9 9 0 0 0 3.5 17.5"/><path d="M3.5 6.5A9 9 0 0 1 20.5 17.5"/></svg>
                <span>重置</span>
              </el-button>
            </div>
            <div class="correction-tools-right">
              <span class="brush-size-label">笔刷大小</span>
              <el-slider v-model="brushSize" :min="2" :max="60" size="small" style="width: 100px" />
              <span class="brush-size-val">{{ brushSize }}px</span>
            </div>
          </div>
        </div>
        <el-form label-width="90px" class="correction-form" size="small">
          <el-form-item label="修正类型">
            <el-radio-group v-model="correctionType">
              <el-radio-button label="add">新增结节区域</el-radio-button>
              <el-radio-button label="remove">删除结节区域</el-radio-button>
              <el-radio-button label="refine">修正结节边界</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="修正说明">
            <el-input v-model="correctionNote" type="textarea" :rows="2" placeholder="可选：填写本次修正的原因或备注" />
          </el-form-item>
        </el-form>
      </div>

      <template #footer>
        <el-button @click="correctionDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingCorrection" @click="submitCorrection" :disabled="correctionLoading">保存修正并重新计算</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, nextTick, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  fetchPatients,
  fetchPatientArchive,
  fetchDashboardStats,
  predictSingleFile,
  predictSeries,
  uploadCtPreview,
  detectSeries,
  handleApiError,
  saveMaskCorrection,
  getNoduleInfo,
  getNoduleSliceList,
  getNoduleSliceOverlay
} from '../utils/api'

const fileInputRef = ref(null)
const filesList = ref([])
const filePreviews = ref([])
const isDragOver = ref(false)
const loading = ref(false)
const previewingCt = ref(false)
const previewingCtSeriesId = ref('')
const previewedSeries = ref([])
const results = ref([])
const processedCount = ref(0)
const validFileCount = computed(() => filesList.value.filter(f => f.name.split('.').pop().toLowerCase() !== 'raw').length)
const detectPercentage = computed(() => validFileCount.value === 0 ? 0 : Math.round((processedCount.value / validFileCount.value) * 100))
const showPatientForm = ref(false)
const previewVisible = ref(false)
const previewUrl = ref('')
const reportDialogVisible = ref(false)
const currentReportPdfUrl = ref('')
const currentReportHistoryId = ref('')
const reportStreaming = ref(false)
const streamingReportText = ref('')
const reportSteps = ref([])
const renderedStreamingReport = computed(() => {
  if (!streamingReportText.value) return ''
  return streamingReportText.value
    .replace(/^### (.+)$/gm, '<h4 class="rpt-h4">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 class="rpt-h3">$1</h3>')
    .replace(/^# (.+)$/gm, '<h2 class="rpt-h2">$1</h2>')
    .replace(/^---$/gm, '<hr class="rpt-hr">')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
})
const correctionDialogVisible = ref(false)
const activeCorrectionResult = ref(null)
const correctionNote = ref('')
const correctionType = ref('refine')
const savingCorrection = ref(false)
const correctionLoading = ref(false)
const correctionBgCanvas = ref(null)
const correctionFgCanvas = ref(null)
const drawTool = ref('brush')
const brushSize = ref(12)
const isDrawing = ref(false)
const maskStrokeHistory = ref([])
const originalMaskImageData = ref(null)
const ctBaseImage = ref(null)
const correctionNoduleList = ref([])
const selectedCorrectionNoduleId = ref(null)
const correctionSliceIdx = ref(0)
const correctionSliceMin = ref(0)
const correctionSliceMax = ref(0)
const correctionSeriesId = ref('')
const correctionAllSlices = ref([])
const workflowIndex = ref(0)
const workflowSteps = computed(() => [
  { id: 'upload', label: '上传', status: workflowIndex.value >= 0 ? 'active' : 'pending' },
  { id: 'parse', label: '解析', status: workflowIndex.value >= 1 ? 'active' : 'pending' },
  { id: 'detect', label: '检测', status: workflowIndex.value >= 2 ? 'active' : 'pending' },
  { id: 'report', label: '报告', status: workflowIndex.value >= 3 ? 'active' : 'pending' }
])
const patientFormMode = ref('select')
const patientsList = ref([])
const selectedPatient = ref('')
const patientArchiveSummary = ref('未选择患者')
const dashboardStats = ref(null)
const patientForm = ref({ patient_name: '', gender: '', age: null })
const viewerDialogVisible = ref(false)
const modelSelectVisible = ref(false)
const availableProviders = ref([])
const selectedProvider = ref('qwen')
const selectedModel = ref('qwen-max')
const pendingReportResult = ref(null)
const viewerCanvasRef = ref(null)
const viewerLoaded = ref(false)
const viewerLoading = ref(false)
const activeViewerResult = ref(null)
const viewerState = reactive({
  sliceIndex: 0,
  maxSlice: 0,
  windowCenter: -600,
  windowWidth: 1500,
  overlayMode: 'nodule',
  blendMode: 'alpha',
  maskStrength: 'medium',
  shapeText: '-',
  lungMaskCount: '-',
  noduleMaskCount: '-',
  statusText: '等待加载数据',
  metaText: 'axial / mask overlay',
  loadingText: '正在加载 3D CT 序列...'
})
const volumeData = ref(null)
const lungMaskData = ref(null)
const noduleMaskData = ref(null)

const getCurrentUserId = () => localStorage.getItem('user_id') || null

const getFileType = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  const map = {
    dcm: { label: 'DICOM', class: 'type-dcm' },
    dicom: { label: 'DICOM', class: 'type-dcm' },
    ima: { label: 'DICOM', class: 'type-dcm' },
    zip: { label: 'CT序列', class: 'type-zip' },
    jpg: { label: 'JPG', class: 'type-img' },
    jpeg: { label: 'JPEG', class: 'type-img' },
    png: { label: 'PNG', class: 'type-img' },
    bmp: { label: 'BMP', class: 'type-img' },
    npy: { label: 'NPY', class: 'type-npy' },
    mhd: { label: 'MHD', class: 'type-mhd' },
    raw: { label: 'RAW', class: 'type-default' }
  }
  return map[ext] || { label: ext.toUpperCase(), class: 'type-default' }
}

const triggerFileInput = () => {
  fileInputRef.value?.click()
}

const clearFiles = () => {
  filesList.value = []
  filePreviews.value = []
  previewedSeries.value = []
  results.value = []
  processedCount.value = 0
  workflowIndex.value = 0
}

const onDrop = async (event) => {
  isDragOver.value = false
  const incoming = event.dataTransfer?.files
  if (incoming?.length) await handleFiles(incoming)
}

const onFileChange = async (event) => {
  const incoming = event.target.files
  if (incoming?.length) await handleFiles(incoming)
  event.target.value = ''
}

const handleFiles = async (incoming) => {
  const allowed = new Set(['npy', 'jpg', 'jpeg', 'png', 'bmp', 'dcm', 'dicom', 'ima', 'zip', 'mhd', 'raw'])
  const nextFiles = Array.from(incoming).filter(file => allowed.has(file.name.split('.').pop().toLowerCase()))
  if (nextFiles.length !== incoming.length) ElMessage.warning('部分不支持的文件已被过滤')
  if (!nextFiles.length) return
  workflowIndex.value = Math.max(workflowIndex.value, 1)
  const previews = []
  for (const file of nextFiles) previews.push(await makePreview(file))
  filesList.value = [...filesList.value, ...nextFiles]
  filePreviews.value = [...filePreviews.value, ...previews]
}

const onPatientSelected = async (patientId) => {
  if (!patientId) {
    patientArchiveSummary.value = '未选择患者'
    return
  }
  try {
    const { info, records } = await fetchPatientArchive(patientId)
    patientForm.value.patient_name = info.name || patientForm.value.patient_name
    patientForm.value.gender = info.gender || patientForm.value.gender
    patientForm.value.age = info.age ?? patientForm.value.age
    patientArchiveSummary.value = `${info.name || '未知患者'} · ${records.length} 条历史记录`
    ElMessage.success(`已加载患者档案，共 ${records.length} 条历史记录`)
  } catch (error) {
    handleApiError(error, '加载患者档案失败')
  }
}

const previewImage = (url) => { previewUrl.value = url; previewVisible.value = true }

const loadDashboardStats = async () => {
  try {
    dashboardStats.value = await fetchDashboardStats()
    const counts = dashboardStats.value?.stats || {}
    const archive = dashboardStats.value?.archiveStats || {}
    patientArchiveSummary.value = `患者 ${counts.totalPatients || 0}，历史 ${counts.totalRecords || 0}，归档 ${archive.archived || 0}`
  } catch (error) {
    handleApiError(error, '加载统计数据失败')
  }
}

const trendChart = computed(() => {
  const trend = dashboardStats.value?.diagnosticTrend || []
  if (!trend.length) return { points: [], maxTotal: 0 }
  const maxTotal = Math.max(...trend.map(item => Number(item.total || 0)), 1)
  const maxMalignant = Math.max(...trend.map(item => Number(item.malignant || 0)), 1)
  const maxBenign = Math.max(...trend.map(item => Number(item.benign || 0)), 1)
  const width = 940
  const height = 220
  const padX = 30
  const padY = 20
  const usableWidth = width - padX * 2
  const usableHeight = height - padY * 2
  const step = trend.length > 1 ? usableWidth / (trend.length - 1) : 0
  const points = trend.map((item, index) => {
    const total = Number(item.total || 0)
    const malignant = Number(item.malignant || 0)
    const benign = Number(item.benign || 0)
    const x = padX + step * index
    const yTotal = padY + (usableHeight - (total / maxTotal) * usableHeight)
    const yMalignant = padY + (usableHeight - (malignant / maxMalignant) * usableHeight)
    const yBenign = padY + (usableHeight - (benign / maxBenign) * usableHeight)
    return { month: item.month || '-', total, malignant, benign, x: Number(x.toFixed(1)), yTotal: Number(yTotal.toFixed(1)), yMalignant: Number(yMalignant.toFixed(1)), yBenign: Number(yBenign.toFixed(1)) }
  })
  return { points, maxTotal }
})

const probabilityChart = computed(() => {
  const dist = dashboardStats.value?.probabilityDistribution || []
  if (!dist.length) return { bars: [] }
  const maxCount = Math.max(...dist.map(item => Number(item.count || 0)), 1)
  const gradients = [
    'linear-gradient(180deg, #22c55e 0%, #16a34a 100%)',
    'linear-gradient(180deg, #84cc16 0%, #65a30d 100%)',
    'linear-gradient(180deg, #eab308 0%, #ca8a04 100%)',
    'linear-gradient(180deg, #f97316 0%, #ea580c 100%)',
    'linear-gradient(180deg, #ef4444 0%, #dc2626 100%)'
  ]
  return {
    bars: dist.map((item, idx) => ({
      label: item.prob_range || '-',
      count: Number(item.count || 0),
      height: Math.max(6, Math.round((Number(item.count || 0) / maxCount) * 100)),
      gradient: gradients[idx % gradients.length]
    }))
  }
})

const statusChart = computed(() => {
  const items = dashboardStats.value?.lungStatusData || []
  const total = items.reduce((sum, item) => sum + Number(item.count || 0), 0)
  const gradients = {
    '1-2级/良性/正常': 'linear-gradient(90deg, #22c55e 0%, #16a34a 100%)',
    '3级/可能良性': 'linear-gradient(90deg, #84cc16 0%, #65a30d 100%)',
    '4A级/可疑': 'linear-gradient(90deg, #f97316 0%, #ea580c 100%)',
    '4B级/高度可疑': 'linear-gradient(90deg, #ef4444 0%, #dc2626 100%)'
  }
  return {
    items: items.map(item => ({
      label: item.label || '-',
      count: Number(item.count || 0),
      percent: total ? Number(((Number(item.count || 0) / total) * 100).toFixed(1)) : 0,
      gradient: gradients[item.label] || 'linear-gradient(90deg, #22c55e 0%, #16a34a 100%)'
    }))
  }
})

const normalizeResult = (file, response, previewUrl = '') => {
  const data = response?.data || response || {}
  const lungReport = data.lung_report || data.report || null
  return {
    fileName: file.name,
    diagnosis: data.diagnosis || data.message || '待数据库生成',
    has_nodule: Boolean(data.has_nodule),
    probability: data.probability ?? null,
    lung_report: lungReport,
    activeTab: 'report',
    report_url: data.report_url || '',
    overlay_base64: data.overlay_base64 || data.overlay || previewUrl,
    overlay_preview_url: data.overlay_preview_url || data.mask_overlay_url || data.overlay_url || '',
    mask_base64: data.mask_base64 || data.mask || '',
    series_mode: data.series_mode || (file.name.toLowerCase().endsWith('.zip') ? '3d' : '2d'),
    series_id: data.series_id || (data.detection_result && data.detection_result.series_id) || '',
    history_id: data.history_id || '',
    previewUrl: previewUrl || data.preview_url || '',
    nodule_slices: data.nodule_slices || [],
    generatingReport: false,
    correctionVisible: false,
    reportGenerated: false
  }
}

const confirmAndStart = async () => {
  if (!filesList.value.length) { ElMessage.warning('请先上传影像文件'); return }
  loading.value = true; processedCount.value = 0; workflowIndex.value = 2
  const nextResults = []
  try {
    for (let i = 0; i < filesList.value.length; i += 1) {
      const file = filesList.value[i]
      const preview = filePreviews.value[i]?.previewUrl || ''
      const ext = file.name.split('.').pop().toLowerCase()
      if (ext === 'raw') continue
      let response
      if (ext === 'zip') {
        const existingSeries = previewedSeries.value.find(s => s.fileName === file.name)
        if (existingSeries) {
          const fd = buildFormData(file)
          response = await detectSeries(existingSeries.seriesId, fd)
        } else {
          response = await predictSeries(buildFormData(file))
        }
      }
      else {
        const fd = buildFormData(file)
        if (ext === 'mhd') {
          const rawFile = filesList.value.find(f => f.name.toLowerCase().endsWith('.raw'))
          if (rawFile) fd.append('raw_file', rawFile)
        }
        response = await predictSingleFile(fd)
      }
      nextResults.push(normalizeResult(file, response, preview))
      processedCount.value = i + 1
    }
    results.value = nextResults
    workflowIndex.value = 3
    ElMessage.success('分析流程已完成，结果已展示')
  } catch (error) { handleApiError(error, '检测失败') } finally { loading.value = false }
}

const openReport = async (result) => {
  if (!result.reportGenerated || !result.history_id) { ElMessage.warning('请先生成报告后再查看'); return }
  const historyId = result.history_id
  currentReportHistoryId.value = historyId
  currentReportPdfUrl.value = result.report_url || ''
  streamingReportText.value = ''
  reportSteps.value = []
  reportStreaming.value = false
  reportDialogVisible.value = true
}

const closeReportDialog = () => {
  reportStreaming.value = false
  streamingReportText.value = ''
  reportSteps.value = []
}

const downloadReport = (historyId) => {
  if (!historyId) return
  window.open(`/download_report/${historyId}?format=pdf`, '_blank')
}

const handleGenerateReport = async (result) => {
  if (!result.history_id) { ElMessage.warning('当前结果没有历史记录ID，无法生成报告'); return }

  try {
    const res = await axios.get('/get_available_models')
    if (res.data.success && res.data.providers.length > 0) {
      availableProviders.value = res.data.providers
      const firstProvider = res.data.providers[0]
      selectedProvider.value = firstProvider.provider_key
      selectedModel.value = firstProvider.models[0]?.model_key || ''
    } else {
      throw new Error('无可用模型')
    }
  } catch (e) {
    availableProviders.value = [{
      provider_key: 'qwen', provider_name: 'Qwen (通义千问)', env_key: 'DASHSCOPE_API_KEY',
      models: [
        { model_key: 'qwen-max', model_name: 'Qwen-Max', description: '通义千问Max' },
        { model_key: 'qwen3-32b', model_name: 'Qwen3-32B', description: '320亿参数' },
        { model_key: 'qwen3.6-flash', model_name: 'Qwen3.6-Flash', description: '极速响应' },
        { model_key: 'qwen3.6-plus', model_name: 'Qwen3.6-Plus', description: '增强版' },
        { model_key: 'qwen3-vl-flash', model_name: 'Qwen3-VL-Flash', description: '多模态视觉' }
      ]
    }, {
      provider_key: 'deepseek', provider_name: 'DeepSeek', env_key: 'DEEPSEEK_API_KEY',
      models: [
        { model_key: 'deepseek-v4-flash', model_name: 'DeepSeek V4 Flash', description: '快速响应' },
        { model_key: 'deepseek-v4-pro', model_name: 'DeepSeek V4 Pro', description: '深度推理' }
      ]
    }]
    selectedProvider.value = 'qwen'
    selectedModel.value = 'qwen-max'
  }

  pendingReportResult.value = result
  modelSelectVisible.value = true
}

const confirmModelAndGenerate = async () => {
  modelSelectVisible.value = false
  const result = pendingReportResult.value
  if (!result) return

  result.generatingReport = true
  reportStreaming.value = true
  streamingReportText.value = ''
  reportSteps.value = []
  currentReportPdfUrl.value = ''
  currentReportHistoryId.value = result.history_id
  reportDialogVisible.value = true

  const userId = localStorage.getItem('user_id') || ''
  const baseUrl = window.location.origin
  const eventSource = new EventSource(
    `${baseUrl}/generate_report_stream?history_id=${result.history_id}&provider_key=${selectedProvider.value}&model_key=${selectedModel.value}&user_id=${userId}`
  )

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.type === 'step') {
        const existing = reportSteps.value.find(s => s.id === data.step)
        if (existing) {
          existing.status = data.status
        } else {
          reportSteps.value.push({ id: data.step, label: data.label, status: data.status })
        }
      } else if (data.type === 'chunk') {
        streamingReportText.value += data.content
      } else if (data.type === 'done') {
        reportStreaming.value = false
        currentReportPdfUrl.value = data.pdf_url || ''
        result.report_url = data.pdf_url || data.report_url || ''
        result.reportGenerated = true
        eventSource.close()
        ElMessage.success('PDF 报告已生成')
      } else if (data.type === 'error') {
        reportStreaming.value = false
        eventSource.close()
        ElMessage.error(data.message || '报告生成失败')
      }
    } catch (e) {
      console.error('SSE parse error:', e)
    }
  }

  eventSource.onerror = () => {
    reportStreaming.value = false
    eventSource.close()
    if (!currentReportPdfUrl.value) {
      ElMessage.error('报告生成连接中断，请重试')
    }
  }

  const checkDone = setInterval(() => {
    if (!reportStreaming.value) {
      clearInterval(checkDone)
      result.generatingReport = false
    }
  }, 500)
}

const openCorrection = async (result) => {
  if (result.series_id) {
    const noduleId = result.nodule_id || ''
    const noduleNum = result.nodule_num || ''
    const historyId = result.history_id || ''
    const params = new URLSearchParams({
      series_id: result.series_id,
      mode: 'correction',
      history_id: historyId,
      nodule_id: String(noduleId),
      nodule_num: String(noduleNum)
    })
    const correctionWindow = window.open(
      `/static/viewer3d.html?${params.toString()}`,
      '_blank'
    )
    if (correctionWindow) {
      const handler = (event) => {
        if (event.data && event.data.type === 'mask_correction_saved') {
          ElMessage.success('3D序列掩膜修正已保存，结果已更新至档案')
          correctionNote.value = ''
          correctionType.value = 'refine'
          window.removeEventListener('message', handler)
        }
      }
      window.addEventListener('message', handler)
    }
    return
  }

  activeCorrectionResult.value = result
  correctionNote.value = ''
  correctionType.value = 'refine'
  drawTool.value = 'brush'
  brushSize.value = 12
  maskStrokeHistory.value = []
  originalMaskImageData.value = null
  ctBaseImage.value = null
  correctionLoading.value = true
  correctionNoduleList.value = []
  selectedCorrectionNoduleId.value = null
  correctionSliceIdx.value = 0
  correctionSliceMin.value = 0
  correctionSliceMax.value = 0
  correctionAllSlices.value = []
  correctionSeriesId.value = result.series_id || ''
  correctionDialogVisible.value = true

  await nextTick()

  if (result.series_id) {
    try {
      const infoRes = await getNoduleInfo(result.series_id)
      const infoData = infoRes?.data || infoRes || {}
      const nodules = infoData.nodules || []
      correctionNoduleList.value = nodules
      if (nodules.length > 0) {
        selectedCorrectionNoduleId.value = nodules[0].id
        correctionSliceMin.value = 0
        correctionSliceMax.value = (infoData.max_slice_index !== undefined ? infoData.max_slice_index : 0)
        const firstNodule = nodules[0]
        correctionSliceIdx.value = firstNodule.center_z ?? Math.floor(correctionSliceMax.value / 2)
        await loadCorrectionSlice()
      } else {
        const overlayUrl = result.overlay_preview_url || result.overlay_base64 || ''
        if (overlayUrl) {
          loadStaticOverlay(overlayUrl)
        } else {
          correctionLoading.value = false
          ElMessage.warning('没有可用的结节数据')
        }
      }
    } catch (e) {
      console.error('获取结节列表失败:', e)
      const overlayUrl = result.overlay_preview_url || result.overlay_base64 || ''
      if (overlayUrl) {
        loadStaticOverlay(overlayUrl)
      } else {
        correctionLoading.value = false
        ElMessage.warning('无法加载结节数据')
      }
    }
  } else {
    const overlayUrl = result.overlay_preview_url || result.overlay_base64 || ''
    if (!overlayUrl) {
      correctionLoading.value = false
      ElMessage.warning('没有可用的影像数据')
      return
    }
    loadStaticOverlay(overlayUrl)
  }
}

const loadStaticOverlay = (overlayUrl) => {
  const bgCanvas = correctionBgCanvas.value
  const fgCanvas = correctionFgCanvas.value
  if (!bgCanvas || !fgCanvas) {
    correctionLoading.value = false
    return
  }

  const img = new Image()
  img.crossOrigin = 'anonymous'
  img.onload = () => {
    setupCorrectionCanvases(img)
    processOverlayToMask(bgCanvas, fgCanvas, img)
    correctionLoading.value = false
  }
  img.onerror = () => {
    correctionLoading.value = false
    ElMessage.error('加载影像失败')
  }
  img.src = overlayUrl
}

const loadCorrectionSlice = async () => {
  const bgCanvas = correctionBgCanvas.value
  const fgCanvas = correctionFgCanvas.value
  if (!bgCanvas || !fgCanvas) return

  const seriesId = correctionSeriesId.value
  const noduleId = selectedCorrectionNoduleId.value
  if (!seriesId || !noduleId) return

  correctionLoading.value = true
  maskStrokeHistory.value = []
  originalMaskImageData.value = null
  ctBaseImage.value = null

  try {
    const res = await getNoduleSliceOverlay(seriesId, noduleId, correctionSliceIdx.value)
    const blob = res.data
    const url = URL.createObjectURL(blob)
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.onload = () => {
      URL.revokeObjectURL(url)
      setupCorrectionCanvases(img)
      processOverlayToMask(bgCanvas, fgCanvas, img)
      correctionLoading.value = false
    }
    img.onerror = () => {
      URL.revokeObjectURL(url)
      correctionLoading.value = false
      ElMessage.error('加载结节影像失败')
    }
    img.src = url
  } catch (e) {
    correctionLoading.value = false
    ElMessage.error('加载结节影像失败')
    console.error(e)
  }
}

const onCorrectionNoduleChanged = async () => {
  if (!selectedCorrectionNoduleId.value) return
  try {
    const seriesId = correctionSeriesId.value
    const noduleId = selectedCorrectionNoduleId.value
    const listRes = await getNoduleSliceList(seriesId, noduleId)
    const listData = listRes?.data || listRes || {}
    const firstSlice = listData.first_slice ?? 0
    const lastSlice = listData.last_slice ?? listData.max_slice ?? 0
    correctionAllSlices.value = listData.slices_with_nodule || []
    correctionSliceIdx.value = firstSlice
    correctionSliceMin.value = 0
    correctionSliceMax.value = listData.max_slice ?? 0
    await loadCorrectionSlice()
  } catch (e) {
    console.error('获取结节切片列表失败:', e)
  }
}

const setupCorrectionCanvases = (img) => {
  const bgCanvas = correctionBgCanvas.value
  const fgCanvas = correctionFgCanvas.value
  if (!bgCanvas || !fgCanvas) return

  const w = img.naturalWidth
  const h = img.naturalHeight

  const maxW = 880
  const maxH = 520
  let displayW = w
  let displayH = h
  if (displayW > maxW) {
    displayH = Math.round(displayH * (maxW / displayW))
    displayW = maxW
  }
  if (displayH > maxH) {
    displayW = Math.round(displayW * (maxH / displayH))
    displayH = maxH
  }

  bgCanvas.width = w
  bgCanvas.height = h
  bgCanvas.style.width = displayW + 'px'
  bgCanvas.style.height = displayH + 'px'

  fgCanvas.width = w
  fgCanvas.height = h
  fgCanvas.style.width = displayW + 'px'
  fgCanvas.style.height = displayH + 'px'
}

const processOverlayToMask = (bgCanvas, fgCanvas, img) => {
  const bgCtx = bgCanvas.getContext('2d')
  const fgCtx = fgCanvas.getContext('2d')
  if (!bgCtx || !fgCtx) return

  bgCtx.drawImage(img, 0, 0)
  const w = img.naturalWidth
  const h = img.naturalHeight
  const fullImageData = bgCtx.getImageData(0, 0, w, h)
  const pixels = fullImageData.data

  const ctData = new Uint8ClampedArray(pixels.length)
  const maskData = new Uint8ClampedArray(pixels.length)

  for (let i = 0; i < pixels.length; i += 4) {
    const r = pixels[i]
    const g = pixels[i + 1]
    const b = pixels[i + 2]

    const gray = Math.round(0.299 * r + 0.587 * g + 0.114 * b)
    ctData[i] = gray
    ctData[i + 1] = gray
    ctData[i + 2] = gray
    ctData[i + 3] = 255

    if (r > 100 && r > g * 1.25 && r > b * 1.25) {
      maskData[i] = 239
      maskData[i + 1] = 100
      maskData[i + 2] = 97
      maskData[i + 3] = Math.min(255, Math.round((r - gray) * 1.5))
    } else {
      maskData[i] = 0
      maskData[i + 1] = 0
      maskData[i + 2] = 0
      maskData[i + 3] = 0
    }
  }

  const ctImageData = new ImageData(ctData, w, h)
  bgCtx.putImageData(ctImageData, 0, 0)
  ctBaseImage.value = ctImageData

  const maskImageData = new ImageData(maskData, w, h)
  fgCtx.putImageData(maskImageData, 0, 0)
  originalMaskImageData.value = fgCtx.getImageData(0, 0, w, h)
}

const saveMaskSnapshot = () => {
  const fgCanvas = correctionFgCanvas.value
  if (!fgCanvas) return
  const fgCtx = fgCanvas.getContext('2d')
  maskStrokeHistory.value.push(fgCtx.getImageData(0, 0, fgCanvas.width, fgCanvas.height))
  if (maskStrokeHistory.value.length > 30) {
    maskStrokeHistory.value.shift()
  }
}

const undoMaskStroke = () => {
  if (maskStrokeHistory.value.length === 0) return
  const fgCanvas = correctionFgCanvas.value
  if (!fgCanvas) return
  const fgCtx = fgCanvas.getContext('2d')
  const prevData = maskStrokeHistory.value.pop()
  fgCtx.putImageData(prevData, 0, 0)
}

const resetMaskCanvas = () => {
  const fgCanvas = correctionFgCanvas.value
  if (!fgCanvas || !originalMaskImageData.value) return
  const fgCtx = fgCanvas.getContext('2d')
  fgCtx.putImageData(originalMaskImageData.value, 0, 0)
  maskStrokeHistory.value = []
  ElMessage.success('已恢复到原始掩膜')
}

const onCorrectionDialogClosed = () => {
  maskStrokeHistory.value = []
  originalMaskImageData.value = null
  ctBaseImage.value = null
  activeCorrectionResult.value = null
  correctionNoduleList.value = []
  selectedCorrectionNoduleId.value = null
  correctionSliceIdx.value = 0
  correctionSeriesId.value = ''
}

const getCanvasCoords = (e, canvas) => {
  const rect = canvas.getBoundingClientRect()
  return {
    x: (e.clientX - rect.left) * (canvas.width / rect.width),
    y: (e.clientY - rect.top) * (canvas.height / rect.height)
  }
}

const onMaskMouseDown = (e) => {
  const fgCanvas = correctionFgCanvas.value
  if (!fgCanvas) return
  saveMaskSnapshot()
  isDrawing.value = true
  const ctx = fgCanvas.getContext('2d')
  const { x, y } = getCanvasCoords(e, fgCanvas)
  ctx.beginPath()
  ctx.moveTo(x, y)
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.lineWidth = brushSize.value

  if (drawTool.value === 'eraser') {
    ctx.globalCompositeOperation = 'destination-out'
    ctx.strokeStyle = 'rgba(255,255,255,1)'
  } else {
    ctx.globalCompositeOperation = 'source-over'
    ctx.strokeStyle = 'rgba(239, 100, 97, 0.75)'
  }
}

const onMaskMouseMove = (e) => {
  if (!isDrawing.value) return
  const fgCanvas = correctionFgCanvas.value
  if (!fgCanvas) return
  const ctx = fgCanvas.getContext('2d')
  const { x, y } = getCanvasCoords(e, fgCanvas)
  ctx.lineTo(x, y)
  ctx.stroke()
}

const onMaskMouseUp = () => {
  if (!isDrawing.value) return
  isDrawing.value = false
  const fgCanvas = correctionFgCanvas.value
  if (!fgCanvas) return
  const ctx = fgCanvas.getContext('2d')
  ctx.beginPath()
  ctx.globalCompositeOperation = 'source-over'
}

const submitCorrection = async () => {
  const result = activeCorrectionResult.value
  if (!result) return

  const bgCanvas = correctionBgCanvas.value
  const fgCanvas = correctionFgCanvas.value
  if (!bgCanvas || !fgCanvas) return

  const seriesId = correctionSeriesId.value || result.series_id || ''
  const historyId = result.history_id
  const noduleId = selectedCorrectionNoduleId.value
  const sliceIdx = correctionSliceIdx.value

  if (bgCanvas.width === 0 || bgCanvas.height === 0) {
    ElMessage.error('画布未初始化，请关闭对话框后重新打开')
    return
  }

  const mergeCanvas = document.createElement('canvas')
  mergeCanvas.width = bgCanvas.width
  mergeCanvas.height = bgCanvas.height
  const mergeCtx = mergeCanvas.getContext('2d')
  if (!mergeCtx) {
    ElMessage.error('无法创建画布上下文')
    return
  }
  mergeCtx.drawImage(bgCanvas, 0, 0)
  mergeCtx.drawImage(fgCanvas, 0, 0)

  const dataUrl = mergeCanvas.toDataURL('image/png')
  const maskData = dataUrl.split(',')[1] || dataUrl

  if (!maskData || maskData.length < 10) {
    ElMessage.error('掩膜数据无效，请重新绘制')
    return
  }

  savingCorrection.value = true
  try {
    const res = await saveMaskCorrection({
      history_id: historyId,
      series_id: seriesId,
      mask_data: maskData,
      mask_shape: [mergeCanvas.height, mergeCanvas.width],
      slice_idx: sliceIdx,
      nodule_id: noduleId,
      correction_type: correctionType.value,
      note: correctionNote.value
    })
    const resData = res?.data || res || {}
    if (resData.success) {
      if (resData.lung_report) {
        result.lung_report = resData.lung_report
      }
      if (resData.mask_info) {
        result.mask_info = resData.mask_info
      }
      if (resData.probability !== undefined) {
        result.probability = resData.probability
      }
      if (resData.diagnosis) {
        result.diagnosis = resData.diagnosis
      }
      result.overlay_base64 = resData.overlay_base64 || dataUrl
      result.mask_base64 = resData.mask_base64 || dataUrl
      result.overlay_preview_url = resData.overlay_preview_url || result.overlay_preview_url || ''
      result.mask_preview_url = resData.mask_preview_url || ''
      ElMessage.success('掩膜修正已保存，检测结果已重新计算')
      correctionDialogVisible.value = false
    } else {
      ElMessage.error(resData.error || '保存失败')
    }
  } catch (error) {
    handleApiError(error, '保存修正失败')
  } finally {
    savingCorrection.value = false
  }
}

const open3DViewer = async (result) => {
  if (!result.series_id) { ElMessage.warning('当前结果没有 3D 序列'); return }
  try {
    const res = await fetch(`/check_mesh_cache/${result.series_id}`)
    const data = await res.json()
    if (!data.success || !data.has_volume) {
      ElMessage.warning('3D序列体数据尚未生成，请确保检测已完成')
      return
    }
  } catch (_) {}
  const historyPart = result.history_id ? `&history_id=${encodeURIComponent(result.history_id)}` : ''
  window.open(`/static/viewer3d.html?series_id=${encodeURIComponent(result.series_id)}${historyPart}`, '_blank')
}

const open3DMeshViewer = (result) => {
  if (!result.series_id) { ElMessage.warning('当前结果没有 3D 序列'); return }
  window.open(`/static/viewer3d_mesh.html?series_id=${encodeURIComponent(result.series_id)}`, '_blank')
}

const resetViewerState = () => {
  viewerState.sliceIndex = 0
  viewerState.windowCenter = -600
  viewerState.windowWidth = 1500
  viewerState.overlayMode = 'nodule'
  viewerState.blendMode = 'alpha'
  viewerState.maskStrength = 'medium'
  drawViewerSlice()
}

onMounted(async () => {
  try {
    patientsList.value = await fetchPatients()
    await loadDashboardStats()
  } catch (error) {
    handleApiError(error, '加载患者列表失败')
  }
})

const removeFile = (index) => {
  filesList.value.splice(index, 1)
  filePreviews.value.splice(index, 1)
}

const previewCtSeries = async (filePreview, index) => {
  if (loading.value || previewingCt.value) return
  const file = filesList.value[index]
  if (!file) { ElMessage.error('文件不存在'); return }

  previewingCt.value = true
  previewingCtSeriesId.value = file.name

  try {
    const fd = new FormData()
    fd.append('file', file)
    const userId = getCurrentUserId()
    if (userId) fd.append('user_id', userId)

    const res = await uploadCtPreview(fd)
    const data = res.data

    if (data.success && data.series_id) {
      previewedSeries.value.push({
        fileName: file.name,
        seriesId: data.series_id
      })
      ElMessage.success('CT序列已提取，正在打开3D查看器...')
      window.open(`/static/viewer3d.html?series_id=${encodeURIComponent(data.series_id)}`, '_blank')
    } else {
      ElMessage.error(data.error || 'CT序列预览提取失败')
    }
  } catch (error) {
    handleApiError(error, 'CT序列预览失败')
  } finally {
    previewingCt.value = false
    previewingCtSeriesId.value = ''
  }
}

const buildFormData = (file, extra = {}) => {
  const fd = new FormData()
  fd.append('file', file)
  const userId = getCurrentUserId()
  if (userId) fd.append('user_id', userId)
  if (patientForm.value.patient_name) fd.append('patient_name', patientForm.value.patient_name)
  if (patientForm.value.gender) fd.append('gender', patientForm.value.gender)
  if (patientForm.value.age !== null && patientForm.value.age !== undefined) fd.append('age', String(patientForm.value.age))
  if (selectedPatient.value) fd.append('patient_id', selectedPatient.value)
  Object.entries(extra).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') fd.append(k, v)
  })
  return fd
}

const formatSize = (bytes) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const makePreview = async (file) => {
  const ext = file.name.split('.').pop().toLowerCase()
  const type = getFileType(file.name)
  let previewUrl = ''
  try {
    if (['jpg', 'jpeg', 'png', 'bmp'].includes(ext)) {
      previewUrl = URL.createObjectURL(file)
    } else if (ext === 'dcm' || ext === 'dicom' || ext === 'ima') {
      const fd = new FormData()
      fd.append('file', file)
      const res = await fetch('/generate_dicom_preview', { method: 'POST', body: fd })
      const data = await res.json()
      previewUrl = data?.preview_url || ''
    } else if (ext === 'npy') {
      const fd = new FormData()
      fd.append('file', file)
      const res = await fetch('/generate_npy_preview', { method: 'POST', body: fd })
      const data = await res.json()
      previewUrl = data?.preview_url || ''
    } else if (ext === 'mhd' || ext === 'raw') {
      const fd = new FormData()
      fd.append('file', file)
      const res = await fetch('/generate_mhd_preview', { method: 'POST', body: fd })
      const data = await res.json()
      previewUrl = data?.preview_url || ''
    }
  } catch (_) {}
  return {
    name: file.name,
    size: formatSize(file.size),
    typeLabel: type.label,
    typeClass: type.class,
    previewUrl,
    isZip: ext === 'zip',
    imageSrc: previewUrl || ''
  }
}

</script>

<style scoped>
.home-container { min-height: 100vh; background: var(--bg); color: var(--text); }
.detect-shell { max-width: 1320px; margin: 0 auto; padding: 24px 20px 36px; }
.detect-hero { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(280px, .9fr); gap: 16px; margin-bottom: 18px; align-items: stretch; }
.hero-copy, .hero-metrics, .panel { background: rgba(255,255,255,.92); border: 1px solid var(--border); border-radius: var(--radius-lg); box-shadow: var(--shadow); }
.hero-copy { padding: 24px; }
.hero-actions { display: flex; gap: 12px; margin-top: 18px; flex-wrap: wrap; }
.primary-action, .secondary-action { border: 0; border-radius: 14px; padding: 12px 18px; font-weight: 700; cursor: pointer; transition: transform .2s ease, box-shadow .2s ease; }
.primary-action { background: linear-gradient(135deg, var(--accent) 0%, var(--accent-2) 100%); color: #fff; box-shadow: 0 10px 24px rgba(74,156,109,.18); }
.secondary-action { background: rgba(163,201,168,.12); color: var(--accent-dark); }
.primary-action:hover, .secondary-action:hover { transform: translateY(-1px); }
.hero-metrics { padding: 18px; display: grid; gap: 12px; }
.metric-card { padding: 16px 18px; border-radius: 18px; background: linear-gradient(180deg, rgba(255,255,255,.98), rgba(255,255,255,.85)); }
.detect-grid { display: grid; gap: 16px; }
.panel { padding: 20px; }
.panel-head { margin-bottom: 10px; }
.hero-badge { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; color: var(--accent-dark); background: rgba(163,201,168,.12); padding: 8px 12px; border-radius: 999px; }
.hero-copy h1 { margin: 12px 0 10px; font-size: clamp(28px, 3vw, 40px); line-height: 1.1; color: var(--text); }
.hero-copy p { margin: 0; color: var(--muted); line-height: 1.7; max-width: 56ch; }
.metric-label { display: block; margin-bottom: 8px; font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }
.metric-card strong { color: var(--text); font-size: 22px; }
.panel-head h2 { margin: 0; color: var(--text); font-size: 18px; }
.panel-head p { margin: 6px 0 0; color: var(--muted); }
.workflow-strip { display: flex; gap: 10px; flex-wrap: wrap; margin: 14px 0 16px; }
.workflow-step { display: inline-flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 999px; background: rgba(163,201,168,.12); color: var(--accent-dark); font-size: 12px; font-weight: 700; }
.workflow-step.pending { background: rgba(148,163,184,.10); color: #64748b; }
.workflow-step.active { background: rgba(163,201,168,.18); }
.workflow-step.active .workflow-dot { box-shadow: 0 0 0 4px rgba(74,156,109,.12); }
.workflow-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); }
.upload-area { border: 1px dashed var(--border); border-radius: 20px; padding: 18px; background: linear-gradient(180deg, rgba(255,255,255,.96), rgba(255,255,255,.85)); cursor: pointer; }
.upload-area.is-dragover { border-color: var(--accent); box-shadow: 0 0 0 4px rgba(74,156,109,.12); }
.upload-placeholder { text-align: center; padding: 22px 12px; }
.upload-icon-wrapper { width: 84px; height: 84px; margin: 0 auto; display: grid; place-items: center; border-radius: 24px; background: rgba(163,201,168,.12); color: var(--accent-dark); }
.upload-title { margin: 14px 0 6px; color: var(--text); font-size: 17px; }
.upload-hint { margin: 0; color: var(--muted); }
.supported-formats { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; margin-top: 14px; }
.format-tag { padding: 6px 10px; border-radius: 999px; background: rgba(163,201,168,.12); color: var(--accent-dark); font-size: 12px; }
.file-preview-list { display: grid; gap: 10px; }
.file-preview-card { display: flex; justify-content: space-between; align-items: center; padding: 10px; border-radius: 16px; background: rgba(255,255,255,.98); border: 1px solid var(--border); }
.preview-file-info { display: flex; align-items: center; gap: 14px; cursor: pointer; flex: 1; }
.preview-image-container { width: 80px; height: 80px; border-radius: 12px; overflow: hidden; background: #0c1117; flex-shrink: 0; display: grid; place-items: center; }
.preview-image-thumb { width: 100%; height: 100%; object-fit: contain; }
.preview-image-placeholder { width: 80px; height: 80px; border-radius: 12px; background: rgba(163,201,168,.12); color: var(--accent-dark); flex-shrink: 0; display: grid; place-items: center; }
.preview-file-meta { display: flex; flex-direction: column; gap: 6px; }
.preview-file-name { font-weight: 600; color: var(--text); font-size: 14px; }
.preview-file-badge { padding: 4px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }
.preview-remove-btn { border: 0; background: rgba(239,68,68,.08); color: #dc2626; width: 30px; height: 30px; border-radius: 50%; cursor: pointer; font-size: 18px; flex-shrink: 0; }
.preview-actions { display: flex; gap: 6px; align-items: center; flex-shrink: 0; }
.preview-ct-btn {
  border: 1px solid var(--accent); background: var(--panel); color: var(--accent-dark);
  padding: 6px 12px; border-radius: 8px; cursor: pointer; font-size: 12px; font-weight: 600;
  white-space: nowrap; transition: all .2s ease;
}
.preview-ct-btn:hover { background: rgba(143,185,154,.14); border-color: var(--accent-2); }
.preview-ct-btn:disabled { opacity: .5; cursor: not-allowed; }
.upload-actions, .results-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 16px; flex-wrap: wrap; }
.detect-progress-bar { margin-top: 14px; padding: 0 4px; }
.detect-progress-bar .progress-text { font-size: 11px; font-weight: 600; color: #fff; }
.detect-progress-bar :deep(.el-progress-bar__inner) { background: linear-gradient(90deg, #4caf50, #66bb6a, #81c784); }
.detect-progress-bar :deep(.el-progress-bar__outer) { background: rgba(255,255,255,.15); }
.result-actions { display: flex; gap: 12px; margin-top: 18px; justify-content: center; flex-wrap: wrap; }
.result-actions .report-btn { min-width: 140px; font-weight: 600; box-shadow: 0 2px 8px rgba(0,0,0,.12); }
.result-actions .report-btn:disabled, .result-actions .report-btn.is-disabled { opacity: .5; cursor: not-allowed; background: #e5e7eb !important; border-color: #d1d5db !important; color: #9ca3af !important; }
.result-actions .report-btn.is-disabled:hover { background: #e5e7eb !important; border-color: #d1d5db !important; color: #9ca3af !important; }
.workbench-summary { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin-top: 18px; }
.summary-card { padding: 20px 16px; border-radius: 18px; background: linear-gradient(180deg, rgba(255,255,255,.98) 0%, rgba(255,255,255,.9) 100%); border: 1px solid var(--border); display: grid; gap: 6px; box-shadow: 0 4px 20px rgba(93,115,97,.06); transition: transform .2s ease, box-shadow .2s ease; position: relative; overflow: hidden; }
.summary-card::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px; background: linear-gradient(90deg, var(--accent), var(--accent-2)); border-radius: 18px 18px 0 0; opacity: 0; transition: opacity .3s; }
.summary-card:hover { transform: translateY(-2px); box-shadow: 0 8px 28px rgba(93,115,97,.12); }
.summary-card:hover::before { opacity: 1; }
.summary-card.highlight { background: linear-gradient(180deg, rgba(255,255,255,.99), rgba(243,248,244,.95)); border-color: rgba(163,201,168,.25); }
.summary-card strong { font-size: 28px; color: var(--text); font-weight: 800; letter-spacing: -.02em; }
.summary-card small { color: var(--muted); font-weight: 500; }
.summary-label { font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }
.comparison-panel { margin-top: 16px; padding: 20px; border-radius: var(--radius-lg); background: linear-gradient(180deg, rgba(255,255,255,.95) 0%, rgba(243,248,244,.92) 100%); border: 1px solid var(--border); box-shadow: 0 4px 20px rgba(93,115,97,.06); }
.comparison-head { display: flex; justify-content: space-between; gap: 12px; align-items: center; margin-bottom: 14px; }
.comparison-head h3 { margin: 0; font-size: 16px; font-weight: 700; color: var(--text); }
.comparison-head span { color: var(--muted); font-size: 12px; font-weight: 500; }
.trend-panel, .distribution-panel, .status-panel { margin-top: 0; padding: 20px; border-radius: var(--radius-lg); background: linear-gradient(180deg, rgba(255,255,255,.95) 0%, rgba(243,248,244,.92) 100%); border: 1px solid var(--border); box-shadow: 0 4px 20px rgba(93,115,97,.06); }
.distribution-row { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 18px; }
.trend-legend { display: flex; flex-wrap: wrap; gap: 16px; margin: 10px 0 12px; color: var(--muted); font-size: 12px; font-weight: 600; }
.trend-legend span { display: inline-flex; align-items: center; gap: 8px; }
.legend-dot { width: 12px; height: 12px; border-radius: 4px; display: inline-block; box-shadow: 0 2px 6px rgba(0,0,0,.15); }
.legend-dot.total { background: linear-gradient(135deg, var(--accent), var(--accent-dark)); }
.legend-dot.malignant { background: linear-gradient(135deg, #ef4444, #b91c1c); }
.legend-dot.benign { background: linear-gradient(135deg, #10b981, #059669); }
.trend-chart-shell { display: grid; grid-template-columns: 38px minmax(0, 1fr); gap: 10px; align-items: stretch; }
.trend-chart-axis { display: flex; flex-direction: column; justify-content: space-between; color: var(--muted); font-size: 12px; padding: 18px 0 28px; font-weight: 600; }
.trend-chart-wrap { min-width: 0; }
.trend-chart-svg { width: 100%; height: 320px; display: block; background: rgba(255,255,255,.92); border-radius: 16px; border: 1px solid var(--border); box-shadow: inset 0 2px 8px rgba(0,0,0,.04); }
.trend-month-label, .trend-value-label, .trend-empty-label { fill: var(--muted); font-size: 11px; font-weight: 600; }
.trend-value-label { fill: var(--text); font-weight: 800; font-size: 12px; }
.bar-chart { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 16px; align-items: end; }
.bar-chart.compact { grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.bar-item { display: grid; gap: 10px; justify-items: center; }
.bar-column { width: 100%; height: 180px; display: flex; align-items: end; background: rgba(255,255,255,.9); border: 1px solid var(--border); border-radius: 18px; padding: 12px; box-shadow: 0 2px 12px rgba(93,115,97,.04); transition: box-shadow .2s; }
.bar-column:hover { box-shadow: 0 6px 24px rgba(93,115,97,.1); }
.bar-fill { display: block; width: 100%; border-radius: 12px; background: linear-gradient(180deg, var(--accent) 0%, var(--accent-dark) 100%); min-height: 8px; transition: opacity .3s; }
.bar-item strong { color: var(--text); font-weight: 800; font-size: 15px; }
.bar-item small { color: var(--muted); text-align: center; font-weight: 600; font-size: 11px; }
.status-list { display: grid; gap: 14px; }
.status-row { display: grid; grid-template-columns: 180px 1fr 56px; gap: 14px; align-items: center; }
.status-meta { display: grid; gap: 4px; }
.status-meta small { color: var(--muted); font-weight: 500; }
.status-track { height: 14px; border-radius: 999px; background: rgba(255,255,255,.92); overflow: hidden; border: 1px solid var(--border); box-shadow: inset 0 1px 4px rgba(0,0,0,.06); }
.status-fill { display: block; height: 100%; background: linear-gradient(90deg, var(--accent) 0%, var(--accent-dark) 100%); border-radius: 999px; box-shadow: 0 1px 4px rgba(74,156,109,.3); transition: width .6s cubic-bezier(.4,0,.2,1); }
.status-percent { color: var(--text); font-size: 13px; text-align: right; font-weight: 700; }
.comparison-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.comparison-item { padding: 16px 14px; border-radius: 16px; background: linear-gradient(180deg, rgba(255,255,255,.98) 0%, rgba(255,255,255,.9) 100%); border: 1px solid var(--border); display: grid; gap: 6px; box-shadow: 0 2px 12px rgba(93,115,97,.04); transition: transform .2s ease, box-shadow .2s ease; }
.comparison-item:hover { transform: translateY(-1px); box-shadow: 0 6px 20px rgba(93,115,97,.1); }
.comparison-item label { font-size: 11px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }
.comparison-item strong { font-size: 22px; color: var(--text); font-weight: 800; letter-spacing: -.02em; }
.comparison-item small { color: var(--muted); font-weight: 500; }
.result-card { margin-top: 18px; padding: 24px; border-radius: var(--radius-lg); background: linear-gradient(180deg, rgba(255,255,255,.99) 0%, rgba(255,255,255,.98) 100%); border: 1px solid var(--border); box-shadow: var(--shadow-lg); transition: transform .2s ease, box-shadow .2s ease; }
.result-card:hover { transform: translateY(-2px); box-shadow: 0 16px 40px rgba(0,0,0,.1); }
.result-highlight-section { text-align: center; padding: 32px 24px; margin-bottom: 24px; background: linear-gradient(135deg, rgba(74,156,109,.06) 0%, rgba(143,185,154,.1) 50%, rgba(74,156,109,.06) 100%); border-radius: var(--radius-lg); border: 1px solid rgba(163,201,168,.18); }
.result-diagnosis-badge { display: flex; flex-direction: column; align-items: center; gap: 16px; }
.result-diagnosis-title { margin: 0; color: var(--text); font-size: 26px; font-weight: 800; letter-spacing: -.02em; }
.result-probability-display { display: flex; flex-direction: column; align-items: center; padding: 20px 32px; border-radius: 18px; background: linear-gradient(135deg, rgba(255,255,255,.95), rgba(243,248,244,.92)); border: 1px solid rgba(163,201,168,.18); min-width: 140px; box-shadow: 0 4px 16px rgba(93,115,97,.08); position: relative; overflow: hidden; }
.result-probability-display::before { content: ''; position: absolute; top: -50%; left: -50%; width: 200%; height: 200%; background: radial-gradient(circle at 30% 20%, rgba(74,156,109,.06) 0%, transparent 50%); pointer-events: none; }
.probability-value { font-size: 48px; font-weight: 900; color: var(--accent-dark); line-height: 1; background: linear-gradient(135deg, var(--accent-dark), var(--accent)); -webkit-background-clip: text; -webkit-text-fill-color: transparent; position: relative; z-index: 1; }
.probability-label { font-size: 13px; font-weight: 600; color: var(--muted); margin-top: 8px; text-transform: uppercase; letter-spacing: .08em; position: relative; z-index: 1; }
.result-overlay-section { margin: 20px 0; }
.result-images-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
.result-image-item { display: grid; gap: 8px; }
.result-image-label { text-align: center; font-size: 12px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
.result-image-wrap { border-radius: 16px; overflow: hidden; background: #0c1117; border: 2px solid var(--border); box-shadow: var(--shadow); }
.result-image-single { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.result-image-wrap-center { max-width: 520px; width: 100%; }
.result-overlay-image { width: 100%; max-height: 520px; display: block; object-fit: contain; cursor: zoom-in; }
.nodule-slices-container { display: flex; flex-direction: column; gap: 22px; }
.nodule-slices-title { font-size: 15px; font-weight: 700; color: var(--accent-dark); padding: 12px 18px; background: linear-gradient(135deg, rgba(163,201,168,.12), rgba(143,185,154,.1)); border-radius: 14px; border: 1px solid rgba(163,201,168,.18); box-shadow: 0 2px 10px rgba(93,115,97,.04); }
.nodule-slice-row { border: 1px solid var(--border); border-radius: var(--radius-lg); padding: 18px; background: rgba(255,255,255,.7); box-shadow: 0 2px 12px rgba(93,115,97,.04); transition: box-shadow .2s; }
.nodule-slice-row:hover { box-shadow: 0 6px 24px rgba(93,115,97,.08); }
.nodule-slice-header { display: flex; align-items: center; gap: 14px; margin-bottom: 16px; flex-wrap: wrap; }
.nodule-slice-prob { font-size: 13px; font-weight: 700; color: var(--danger); background: var(--danger-light); padding: 5px 12px; border-radius: 8px; box-shadow: 0 1px 3px rgba(239,68,68,.12); }
.nodule-slice-size { font-size: 13px; color: var(--text); font-weight: 600; background: rgba(163,201,168,.12); padding: 5px 12px; border-radius: 8px; }
.result-body { display: block; margin-top: 16px; }
.empty-preview-box { min-height: 240px; display: grid; place-items: center; border-radius: 16px; border: 2px dashed var(--border); color: var(--muted); background: rgba(255,255,255,.5); }
.lung-report-section { padding: 24px; border-radius: var(--radius-lg); background: linear-gradient(135deg, rgba(255,255,255,.95), rgba(243,248,244,.9)); border: 1px solid var(--border); box-shadow: 0 4px 20px rgba(93,115,97,.06); }
.report-title { font-size: 18px; font-weight: 800; color: var(--text); margin-bottom: 16px; padding-bottom: 12px; border-bottom: 2px solid var(--border); display: flex; align-items: center; gap: 10px; }
.metric-bar { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-top: 18px; }
.metric-pill { padding: 16px 18px; border-radius: 16px; background: linear-gradient(135deg, rgba(255,255,255,.95), rgba(243,248,244,.92)); display: flex; justify-content: space-between; gap: 10px; align-items: center; border: 1px solid var(--border); box-shadow: 0 2px 12px rgba(93,115,97,.04); transition: transform .15s ease, box-shadow .15s ease; }
.metric-pill:hover { transform: translateY(-1px); box-shadow: 0 4px 16px rgba(93,115,97,.08); }
.metric-pill span { font-size: 12px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }
.metric-pill strong { color: var(--text); font-size: 16px; font-weight: 700; }
.metric-pill.risk { background: linear-gradient(135deg, var(--danger-light), rgba(254,226,226,.85)); border-color: rgba(239,68,68,.15); }
.metric-pill.risk strong { color: var(--danger); }
.metric-pill.safe { background: linear-gradient(135deg, var(--success-light), rgba(209,250,229,.85)); border-color: rgba(16,185,129,.15); }
.metric-pill.safe strong { color: var(--success); }
.report-grid { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 14px; margin-top: 16px; }
.report-item { padding: 16px 18px; border-radius: 16px; background: linear-gradient(135deg, rgba(255,255,255,.98), rgba(243,248,244,.94)); border: 1px solid var(--border); transition: box-shadow .15s; }
.report-item:hover { box-shadow: 0 2px 12px rgba(93,115,97,.06); }
.report-item-full { grid-column: 1 / -1; }
.report-label { font-size: 11px; color: var(--muted); margin-bottom: 6px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; }
.report-value { color: var(--text); font-weight: 700; font-size: 14px; }
.result-actions { display: flex; gap: 10px; margin-top: 18px; flex-wrap: wrap; }
.result-actions .el-button { border-radius: 12px; font-weight: 700; }
@media (max-width: 1200px) { .workbench-summary, .comparison-grid, .metric-bar { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 960px) { .detect-hero { grid-template-columns: 1fr; } .result-body, .result-preview-grid { grid-template-columns: 1fr; } .report-grid { grid-template-columns: 1fr; } .workbench-summary, .comparison-grid, .metric-bar { grid-template-columns: 1fr; } }

.report-preview-shell { display: grid; gap: 14px; }
.pdf-viewer-container { min-height: 70vh; background: #fff; border-radius: 16px; overflow: hidden; border: 1px solid var(--border); }
.pdf-iframe { width: 100%; height: 70vh; border: 0; }

.report-steps-bar { display: flex; gap: 10px; flex-wrap: wrap; padding: 10px 14px; background: rgba(243,248,244,.82); border-radius: 12px; }
.report-step-tag { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--muted); padding: 4px 10px; border-radius: 20px; background: rgba(255,255,255,.7); border: 1px solid var(--border); }
.report-step-tag.done { color: #059669; border-color: rgba(5,150,105,.3); background: rgba(236,253,245,.8); }
.report-step-tag.running { color: #2563eb; border-color: rgba(37,99,235,.3); background: rgba(239,246,255,.8); }
.step-dot { width: 8px; height: 8px; border-radius: 50%; background: #ccc; }
.step-dot.done { background: #4caf50; }
.step-dot.running { background: #2196f3; animation: pulse-dot 1s infinite; }

.streaming-report-box { max-height: 55vh; overflow-y: auto; padding: 20px 24px; background: #fff; border-radius: 16px; border: 1px solid var(--border); font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif; line-height: 1.8; color: #333; font-size: 14px; }
.streaming-report-content { white-space: pre-wrap; word-break: break-word; }
.streaming-cursor { display: inline; color: #2196f3; font-weight: 700; animation: blink 1s step-end infinite; }

@keyframes pulse-dot { 0%, 100% { opacity: 1; } 50% { opacity: .4; } }
@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }

.streaming-report-content :deep(.rpt-h2) { font-size: 20px; font-weight: 700; color: #1e5078; margin: 20px 0 12px; padding-bottom: 6px; border-bottom: 2px solid #1e5078; }
.streaming-report-content :deep(.rpt-h3) { font-size: 16px; font-weight: 600; color: #2a6496; margin: 16px 0 8px; }
.streaming-report-content :deep(.rpt-h4) { font-size: 14px; font-weight: 600; color: #3a7ab5; margin: 12px 0 6px; }
.streaming-report-content :deep(.rpt-hr) { border: none; border-top: 1px solid #e0e0e0; margin: 16px 0; }

.image-preview-dialog :deep(.el-dialog__body) { padding: 0; display: flex; justify-content: center; align-items: center; }
.image-preview-dialog :deep(.el-dialog__header) { display: none; }
.preview-container { display: flex; justify-content: center; align-items: center; width: 100%; min-height: 50vh; border-radius: 12px; overflow: hidden; }
.preview-container img { max-width: 100%; max-height: 88vh; object-fit: contain; display: block; }

.ct-viewer-dialog :deep(.el-dialog__body) { padding-top: 6px; }
.viewer-shell { display: grid; grid-template-columns: 330px minmax(0, 1fr); gap: 16px; min-height: 74vh; }
.viewer-sidebar { display: grid; gap: 14px; align-content: start; }
.viewer-info-card, .viewer-control-group, .viewer-stats-grid, .viewer-action-row { background: rgba(243,248,244,.78); border: 1px solid var(--border); border-radius: 18px; padding: 16px; }
.viewer-info-card h4 { margin: 10px 0 6px; color: var(--text); font-size: 17px; }
.viewer-info-card p { margin: 0; color: var(--muted); line-height: 1.6; }
.viewer-badge { display: inline-flex; padding: 6px 10px; border-radius: 999px; background: rgba(163,201,168,.12); color: var(--accent-dark); font-size: 12px; font-weight: 700; }
.viewer-control-title { font-size: 13px; font-weight: 700; color: var(--text); margin-bottom: 10px; }
.viewer-control-meta { margin-top: 8px; color: var(--muted); font-size: 12px; }
.viewer-control-row { display: grid; grid-template-columns: 42px 1fr; gap: 10px; align-items: center; margin-top: 10px; }
.viewer-control-row span { font-size: 12px; color: var(--muted); }
.viewer-stats-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.viewer-stat { display: grid; gap: 6px; }
.viewer-stat span { font-size: 12px; color: var(--muted); }
.viewer-stat strong { color: var(--text); font-size: 14px; }
.viewer-action-row { display: flex; gap: 10px; flex-wrap: wrap; }
.viewer-main { display: grid; grid-template-rows: auto 1fr; min-width: 0; }
.viewer-canvas-header { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; padding: 16px 18px; border: 1px solid var(--border); border-radius: 18px 18px 0 0; background: rgba(255,255,255,.9); }
.viewer-canvas-header strong { display: block; font-size: 15px; color: var(--text); }
.viewer-canvas-header p { margin: 4px 0 0; color: var(--muted); font-size: 12px; }
.viewer-chip { padding: 8px 12px; border-radius: 999px; background: rgba(163,201,168,.12); color: var(--accent-dark); font-size: 12px; font-weight: 700; white-space: nowrap; }
.viewer-canvas-wrap { position: relative; border: 1px solid var(--border); border-top: 0; border-radius: 0 0 18px 18px; overflow: hidden; background: #0b1117; min-height: 70vh; }
.viewer-canvas { width: 100%; height: 100%; object-fit: contain; display: block; }
.viewer-loading-mask { position: absolute; inset: 0; display: grid; place-items: center; background: rgba(255,255,255,.72); color: var(--muted); font-weight: 600; }
.correction-panel { display: grid; gap: 16px; }
.correction-nodule-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 8px 14px; background: rgba(74,156,109,.06); border-radius: 12px; border: 1px solid var(--border); flex-wrap: wrap; }
.nodule-bar-left { display: flex; align-items: center; gap: 8px; }
.nodule-bar-label { font-size: 13px; color: var(--muted); white-space: nowrap; }
.nodule-bar-right { display: flex; align-items: center; gap: 6px; }
.slice-idx-label { font-size: 12px; color: var(--muted); min-width: 56px; text-align: center; font-variant-numeric: tabular-nums; }
.correction-canvas-wrap { position: relative; border-radius: 16px; overflow: hidden; background: #0c1117; border: 1px solid var(--border); min-height: 300px; display: flex; align-items: center; justify-content: center; }
.correction-canvas-inner { position: relative; display: inline-block; line-height: 0; }
.correction-canvas { display: block; max-width: 100%; max-height: 520px; }
.correction-bg-canvas { position: relative; z-index: 1; }
.correction-fg-canvas { position: absolute; top: 0; left: 0; z-index: 2; cursor: crosshair; }
.correction-loading-overlay { position: absolute; inset: 0; z-index: 10; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; background: rgba(12,17,23,.85); color: #fff; font-size: 14px; }
.correction-loading-overlay .is-loading { animation: spin 1s linear infinite; color: var(--accent-dark); }
@keyframes spin { to { transform: rotate(360deg); } }
.correction-tools { position: absolute; bottom: 12px; left: 12px; right: 12px; z-index: 5; display: flex; justify-content: space-between; align-items: center; background: rgba(0,0,0,.65); padding: 8px 14px; border-radius: 12px; backdrop-filter: blur(10px); gap: 12px; }
.correction-tools-left { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.correction-tools-right { display: flex; align-items: center; gap: 8px; color: #fff; font-size: 12px; flex-shrink: 0; }
.brush-size-label { white-space: nowrap; }
.brush-size-val { min-width: 32px; text-align: right; font-variant-numeric: tabular-nums; }
.correction-title { margin: 0; }
.correction-subtitle { margin: 6px 0 0; color: var(--muted); font-size: 13px; }
@media (max-width: 1100px) { .viewer-shell { grid-template-columns: 1fr; } }
@media (max-width: 960px) { .detect-hero { grid-template-columns: 1fr; } .result-body { grid-template-columns: 1fr; } .report-grid { grid-template-columns: 1fr; } .result-header { flex-direction: column; } }

.model-select-title { margin: 0; font-size: 18px; font-weight: 700; color: var(--text); }
.model-select-subtitle { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
.model-list { display: flex; flex-direction: column; gap: 20px; }
.provider-group { display: flex; flex-direction: column; gap: 8px; }
.provider-group-header { display: flex; align-items: center; gap: 10px; padding: 0 4px; }
.provider-group-name { font-size: 14px; font-weight: 700; color: var(--text); }
.provider-group-env { font-size: 10px; font-family: monospace; padding: 2px 6px; border-radius: 4px; background: rgba(163,201,168,.12); color: var(--accent-dark); }
.provider-models { display: flex; flex-direction: column; gap: 8px; padding-left: 8px; }
.model-card { padding: 14px 16px; border-radius: 12px; border: 2px solid var(--border); background: rgba(255,255,255,.7); cursor: pointer; transition: all .2s; }
.model-card:hover { border-color: rgba(74,156,109,.4); background: rgba(243,248,244,.92); }
.model-card.selected { border-color: var(--accent-dark); background: rgba(74,156,109,.08); }
.model-card-header { display: flex; justify-content: space-between; align-items: center; }
.model-card-name { font-size: 14px; font-weight: 700; color: var(--text); }
.model-check { color: var(--accent-dark); font-size: 18px; font-weight: 700; }
.model-card-desc { margin: 4px 0 0; font-size: 12px; color: var(--muted); }
</style>
