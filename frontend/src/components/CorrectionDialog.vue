<template>
  <el-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="手动掩膜修正"
    width="920px"
    top="2vh"
    destroy-on-close
    @opened="onDialogOpened"
    @closed="onDialogClosed"
  >
    <div class="correction-container">
      <div v-if="dataLoading" class="correction-loading-overlay">
        <el-icon class="is-loading" :size="32"><Loading /></el-icon>
        <span>加载影像数据...</span>
      </div>

      <div class="correction-canvas-area" v-show="!dataLoading">
        <div class="correction-canvas-stack">
          <canvas ref="bgCanvas" class="correction-bg-canvas"></canvas>
          <canvas
            ref="fgCanvas"
            class="correction-fg-canvas"
            @mousedown="onMouseDown"
            @mousemove="onMouseMove"
            @mouseup="onMouseUp"
            @mouseleave="onMouseUp"
          ></canvas>
        </div>
        <div class="correction-tools">
          <div class="correction-tools-left">
            <el-button-group>
              <el-button :type="drawTool === 'brush' ? 'primary' : 'default'" size="small" @click="drawTool = 'brush'">
                <el-icon><Edit /></el-icon> 画笔
              </el-button>
              <el-button :type="drawTool === 'eraser' ? 'primary' : 'default'" size="small" @click="drawTool = 'eraser'">
                <el-icon><Delete /></el-icon> 橡皮擦
              </el-button>
            </el-button-group>
            <el-button size="small" @click="undoStroke" :disabled="strokeHistory.length === 0">
              <el-icon><RefreshLeft /></el-icon> 撤销
            </el-button>
            <el-button size="small" @click="resetCanvas">
              重置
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
          <el-input v-model="correctionNote" type="textarea" :rows="2" placeholder="可选：填写本次修正确原因或备注" />
        </el-form-item>
      </el-form>
    </div>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submitCorrection" :disabled="dataLoading">
        保存修正并重新计算
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, Edit, Delete, RefreshLeft } from '@element-plus/icons-vue'
import { saveMaskCorrection, handleApiError } from '../utils/api'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  historyId: { type: [String, Number], default: '' },
  seriesId: { type: String, default: '' },
  overlayUrl: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue', 'saved'])

const dataLoading = ref(false)
const saving = ref(false)
const bgCanvas = ref(null)
const fgCanvas = ref(null)
const drawTool = ref('brush')
const brushSize = ref(12)
const isDrawing = ref(false)
const strokeHistory = ref([])
const correctionType = ref('refine')
const correctionNote = ref('')

let ctBaseImageData = null
let originalMaskImageData = null

const onDialogOpened = async () => {
  if (!props.historyId) {
    ElMessage.warning('缺少记录ID')
    emit('update:modelValue', false)
    return
  }

  const overlaySrc = props.overlayUrl
  if (!overlaySrc) {
    ElMessage.warning('没有可用的影像数据')
    emit('update:modelValue', false)
    return
  }

  dataLoading.value = true
  await nextTick()
  initCanvases(overlaySrc)
}

const initCanvases = (overlaySrc) => {
  const bg = bgCanvas.value
  const fg = fgCanvas.value
  if (!bg || !fg) {
    dataLoading.value = false
    return
  }

  const img = new Image()
  img.crossOrigin = 'anonymous'
  img.onload = () => {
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

    bg.width = w
    bg.height = h
    bg.style.width = displayW + 'px'
    bg.style.height = displayH + 'px'

    fg.width = w
    fg.height = h
    fg.style.width = displayW + 'px'
    fg.style.height = displayH + 'px'

    const bgCtx = bg.getContext('2d')
    bgCtx.drawImage(img, 0, 0)
    const fullData = bgCtx.getImageData(0, 0, w, h)
    const pixels = fullData.data

    const ctBuf = new Uint8ClampedArray(pixels.length)
    const maskBuf = new Uint8ClampedArray(pixels.length)

    for (let i = 0; i < pixels.length; i += 4) {
      const r = pixels[i]
      const g = pixels[i + 1]
      const b = pixels[i + 2]

      const gray = Math.round(0.299 * r + 0.587 * g + 0.114 * b)
      ctBuf[i] = gray
      ctBuf[i + 1] = gray
      ctBuf[i + 2] = gray
      ctBuf[i + 3] = 255

      if (r > 100 && r > g * 1.25 && r > b * 1.25) {
        maskBuf[i] = 239
        maskBuf[i + 1] = 100
        maskBuf[i + 2] = 97
        maskBuf[i + 3] = Math.min(255, Math.round((r - gray) * 1.5))
      } else {
        maskBuf[i] = 0
        maskBuf[i + 1] = 0
        maskBuf[i + 2] = 0
        maskBuf[i + 3] = 0
      }
    }

    const ctImgData = new ImageData(ctBuf, w, h)
    bgCtx.putImageData(ctImgData, 0, 0)
    ctBaseImageData = ctImgData

    const fgCtx = fg.getContext('2d')
    const maskImgData = new ImageData(maskBuf, w, h)
    fgCtx.putImageData(maskImgData, 0, 0)
    originalMaskImageData = fgCtx.getImageData(0, 0, w, h)

    dataLoading.value = false
  }
  img.onerror = () => {
    dataLoading.value = false
    ElMessage.error('加载影像失败')
  }
  img.src = overlaySrc
}

const onMouseDown = (e) => {
  isDrawing.value = true
  const ctx = fgCanvas.value?.getContext('2d')
  if (!ctx) return
  ctx.globalCompositeOperation = drawTool.value === 'eraser' ? 'destination-out' : 'source-over'
  ctx.strokeStyle = drawTool.value === 'eraser' ? 'rgba(0,0,0,1)' : 'rgba(239,100,97,0.6)'
  ctx.lineWidth = brushSize.value
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.beginPath()
  const rect = fgCanvas.value.getBoundingClientRect()
  const scaleX = fgCanvas.value.width / rect.width
  const scaleY = fgCanvas.value.height / rect.height
  ctx.moveTo((e.clientX - rect.left) * scaleX, (e.clientY - rect.top) * scaleY)
}

const onMouseMove = (e) => {
  if (!isDrawing.value) return
  const ctx = fgCanvas.value?.getContext('2d')
  if (!ctx) return
  const rect = fgCanvas.value.getBoundingClientRect()
  const scaleX = fgCanvas.value.width / rect.width
  const scaleY = fgCanvas.value.height / rect.height
  ctx.lineTo((e.clientX - rect.left) * scaleX, (e.clientY - rect.top) * scaleY)
  ctx.stroke()
}

const onMouseUp = () => {
  if (!isDrawing.value) return
  isDrawing.value = false
  const ctx = fgCanvas.value?.getContext('2d')
  if (!ctx) return
  ctx.closePath()
  strokeHistory.value.push(ctx.getImageData(0, 0, fgCanvas.value.width, fgCanvas.value.height))
  if (strokeHistory.value.length > 30) {
    strokeHistory.value.shift()
  }
}

const undoStroke = () => {
  if (strokeHistory.value.length === 0) return
  strokeHistory.value.pop()
  const ctx = fgCanvas.value?.getContext('2d')
  if (!ctx) return
  if (strokeHistory.value.length > 0) {
    ctx.putImageData(strokeHistory.value[strokeHistory.value.length - 1], 0, 0)
  } else if (originalMaskImageData) {
    ctx.putImageData(originalMaskImageData, 0, 0)
  } else {
    ctx.clearRect(0, 0, fgCanvas.value.width, fgCanvas.value.height)
  }
}

const resetCanvas = () => {
  const ctx = fgCanvas.value?.getContext('2d')
  if (!ctx) return
  if (originalMaskImageData) {
    ctx.putImageData(originalMaskImageData, 0, 0)
  } else {
    ctx.clearRect(0, 0, fgCanvas.value.width, fgCanvas.value.height)
  }
  strokeHistory.value = []
}

const onDialogClosed = () => {
  ctBaseImageData = null
  originalMaskImageData = null
  strokeHistory.value = []
  correctionNote.value = ''
  correctionType.value = 'refine'
  drawTool.value = 'brush'
}

const submitCorrection = async () => {
  const bg = bgCanvas.value
  const fg = fgCanvas.value
  if (!bg || !fg) return

  const mergeCanvas = document.createElement('canvas')
  mergeCanvas.width = bg.width
  mergeCanvas.height = bg.height
  const mergeCtx = mergeCanvas.getContext('2d')
  mergeCtx.drawImage(bg, 0, 0)
  mergeCtx.drawImage(fg, 0, 0)

  const dataUrl = mergeCanvas.toDataURL('image/png')
  const maskData = dataUrl.split(',')[1] || dataUrl

  if (!maskData || maskData.length < 10) {
    ElMessage.error('掩膜数据无效，请重新绘制')
    return
  }

  saving.value = true
  try {
    const res = await saveMaskCorrection({
      history_id: props.historyId,
      series_id: props.seriesId,
      mask_data: maskData,
      mask_shape: [mergeCanvas.height, mergeCanvas.width],
      slice_idx: 0,
      correction_type: correctionType.value,
      note: correctionNote.value
    })
    const resData = res?.data || res || {}
    if (resData.success) {
      ElMessage.success('掩膜修正已保存，检测结果已重新计算')
      emit('update:modelValue', false)
      try {
        emit('saved', resData)
      } catch (e) {
        console.error('修正保存后刷新列表失败:', e)
      }
    } else {
      ElMessage.error(resData.error || '保存失败')
    }
  } catch (error) {
    handleApiError(error, '保存修正失败')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.correction-container {
  position: relative;
}

.correction-loading-overlay {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
  color: #8b958c;
  gap: 12px;
}

.correction-canvas-area {
  margin-bottom: 12px;
}

.correction-canvas-stack {
  position: relative;
  display: flex;
  justify-content: center;
  background: #000;
  border-radius: 8px;
  overflow: hidden;
}

.correction-bg-canvas {
  display: block;
  position: relative;
  z-index: 1;
}

.correction-fg-canvas {
  display: block;
  position: absolute;
  top: 0;
  left: 50%;
  transform: translateX(-50%);
  z-index: 2;
  cursor: crosshair;
}

.correction-tools {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #f8faf8;
  border: 1px solid rgba(163,201,168,.2);
  border-radius: 8px;
  margin-top: 8px;
  gap: 12px;
  flex-wrap: wrap;
}

.correction-tools-left {
  display: flex;
  align-items: center;
  gap: 6px;
}

.correction-tools-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.brush-size-label {
  font-size: 12px;
  color: #5a6a5e;
  white-space: nowrap;
}

.brush-size-val {
  font-size: 12px;
  color: #3b4a3f;
  font-weight: 600;
  min-width: 34px;
}

.correction-form {
  margin-top: 8px;
}
</style>