let seriesData = null;
let currentSlice = 0;
let currentView = 'axial';
let windowCenter = -600;
let windowWidth = 1500;
let measureMode = false;
let measurePoints = [];
let canvas, ctx;
let canvasWidth = 0;
let canvasHeight = 0;
let zoom = 1;
let panX = 0;
let panY = 0;
let isDragging = false;
let lastMouseX = 0;
let lastMouseY = 0;
let noduleMask = null;
let noduleMaskVisible = true;
let editMode = false;
let editBrushSize = 5;
let editHistoryId = null;
let editNoduleId = null;
let editNoduleNum = null;
let cachedSliceKey = null;
let cachedSliceCanvas = null;

const windowPresets = {
    lung: { width: 1500, center: -600 },
    mediastinum: { width: 350, center: 50 },
    bone: { width: 2000, center: 500 },
    soft: { width: 400, center: 40 }
};

document.addEventListener('DOMContentLoaded', function() {
    canvas = document.getElementById('main-canvas');
    ctx = canvas.getContext('2d');

    const params = new URLSearchParams(window.location.search);
    const seriesId = params.get('series_id');
    editHistoryId = params.get('history_id');
    editNoduleId = params.get('nodule_id');
    editNoduleNum = params.get('nodule_num');

    if (!seriesId) {
        alert('未指定序列ID');
        return;
    }

    setupEventListeners();
    loadSeriesData(seriesId);
});

async function loadSeriesData(seriesId) {
    showLoading('正在加载CT序列...');

    try {
        const previewRes = await fetch(`/get_series_preview/${seriesId}`);
        if (!previewRes.ok) throw new Error('预览数据不存在');
        const previewData = await previewRes.json();

        const meta = previewData.metadata;
        let num_slices, rows, cols;
        if (meta.shape) {
            [num_slices, rows, cols] = meta.shape;
        } else if (meta.num_slices !== undefined && meta.rows !== undefined && meta.cols !== undefined) {
            num_slices = meta.num_slices;
            rows = meta.rows;
            cols = meta.cols;
        } else if (meta.size) {
            [cols, rows, num_slices] = meta.size;
        } else {
            throw new Error('无法解析体积数据维度');
        }

        seriesData = {
            id: seriesId,
            metadata: {
                ...meta,
                num_slices,
                rows,
                cols,
                slice_thickness: meta.spacing ? meta.spacing[2] : 1.0,
                spacing: meta.spacing || [1.0, 1.0, 1.0]
            },
            volume: null,
            shape: [num_slices, rows, cols]
        };

        currentSlice = Math.floor(num_slices / 2);
        resizeCanvas();
        updateUI();
        updateSliceSliderMax();

        const volumePromise = fetch(`/get_series_volume/${seriesId}`)
            .then(res => { if (!res.ok) throw new Error('体积数据不存在'); return res.arrayBuffer(); })
            .then(buffer => {
                seriesData.volume = new Int16Array(buffer);
                renderImage();
            });

        const noduleMaskPromise = fetch(`/get_series_nodule_mask/${seriesId}` + (editHistoryId ? `?history_id=${encodeURIComponent(editHistoryId)}` : ''))
            .then(res => {
                if (!res.ok) return null;
                return res.arrayBuffer();
            })
            .then(buffer => {
                if (!buffer) return;
                noduleMask = {
                    data: new Uint8Array(buffer),
                    shape: [num_slices, rows, cols],
                    info: previewData.mask_info || null
                };
                document.getElementById('nodule-status').textContent = '已加载';
                document.getElementById('nodule-status').style.color = '#67C23A';
                updateNoduleInfo();
                renderImage();
            })
            .catch(e => { console.log('结节掩膜加载跳过:', e); });

        await volumePromise;
        noduleMaskPromise.catch(() => {});

        hideLoading();

    } catch (error) {
        console.error('加载失败:', error);
        alert('加载失败: ' + error.message);
        hideLoading();
    }
}

function resizeCanvas() {
    const container = document.getElementById('viewport-container');
    if (!container) return;
    const rect = container.getBoundingClientRect();
    canvasWidth = rect.width;
    canvasHeight = rect.height;
    canvas.width = canvasWidth * window.devicePixelRatio;
    canvas.height = canvasHeight * window.devicePixelRatio;
    canvas.style.width = canvasWidth + 'px';
    canvas.style.height = canvasHeight + 'px';
    ctx.setTransform(window.devicePixelRatio, 0, 0, window.devicePixelRatio, 0, 0);
    renderImage();
}

function renderImage() {
    if (!seriesData || !ctx || !seriesData.volume) return;

    const [numSlices, rows, cols] = seriesData.shape;
    const volume = seriesData.volume;

    let slicePixels;
    let sliceRows, sliceCols;

    if (currentView === 'axial') {
        sliceRows = rows;
        sliceCols = cols;
        const offset = currentSlice * rows * cols;
        if (offset + rows * cols > volume.length) return;
        slicePixels = volume.slice(offset, offset + rows * cols);
    } else if (currentView === 'coronal') {
        sliceRows = numSlices;
        sliceCols = cols;
        slicePixels = new Int16Array(sliceRows * sliceCols);
        for (let z = 0; z < numSlices; z++) {
            for (let x = 0; x < cols; x++) {
                const idx = z * rows * cols + currentSlice * cols + x;
                if (idx < volume.length) slicePixels[z * cols + x] = volume[idx];
            }
        }
    } else {
        sliceRows = numSlices;
        sliceCols = rows;
        slicePixels = new Int16Array(sliceRows * sliceCols);
        for (let z = 0; z < numSlices; z++) {
            for (let y = 0; y < rows; y++) {
                const idx = z * rows * cols + y * cols + currentSlice;
                if (idx < volume.length) slicePixels[z * rows + y] = volume[idx];
            }
        }
    }

    const min = windowCenter - windowWidth / 2;
    const max = windowCenter + windowWidth / 2;
    const range = max - min;

    const sliceKey = `${currentView}_${currentSlice}_${windowWidth}_${windowCenter}`;
    let tempCanvas;

    if (cachedSliceKey === sliceKey && cachedSliceCanvas) {
        tempCanvas = cachedSliceCanvas;
    } else {
        tempCanvas = document.createElement('canvas');
        tempCanvas.width = sliceCols;
        tempCanvas.height = sliceRows;
        const tempCtx = tempCanvas.getContext('2d');
        const imgData = tempCtx.createImageData(sliceCols, sliceRows);

        for (let i = 0; i < slicePixels.length; i++) {
            let val = slicePixels[i];
            let normalized = 0;
            if (val <= min) normalized = 0;
            else if (val >= max) normalized = 255;
            else normalized = ((val - min) / range) * 255;

            const idx = i * 4;
            imgData.data[idx] = normalized;
            imgData.data[idx + 1] = normalized;
            imgData.data[idx + 2] = normalized;
            imgData.data[idx + 3] = 255;
        }

        tempCtx.putImageData(imgData, 0, 0);
        cachedSliceKey = sliceKey;
        cachedSliceCanvas = tempCanvas;
    }

    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, canvasWidth, canvasHeight);

    const scale = Math.min(canvasWidth / sliceCols, canvasHeight / sliceRows) * zoom;
    const drawWidth = sliceCols * scale;
    const drawHeight = sliceRows * scale;
    const offsetX = (canvasWidth - drawWidth) / 2 + panX;
    const offsetY = (canvasHeight - drawHeight) / 2 + panY;

    ctx.drawImage(tempCanvas, offsetX, offsetY, drawWidth, drawHeight);

    if (noduleMask && noduleMaskVisible) {
        drawMaskOverlay(offsetX, offsetY, drawWidth, drawHeight, sliceCols, sliceRows, noduleMask, 'rgba(255, 60, 60, 0.45)');
    }

    drawMeasurementLines(offsetX, offsetY, drawWidth, drawHeight, sliceCols, sliceRows);
}

function drawMaskOverlay(offsetX, offsetY, drawWidth, drawHeight, sliceCols, sliceRows, maskObj, color) {
    if (!maskObj || !maskObj.data) return;

    const [numSlices, rows, cols] = maskObj.shape;
    const maskData = maskObj.data;

    let maskSlice;
    let maskRows, maskCols;

    if (currentView === 'axial') {
        maskRows = rows;
        maskCols = cols;
        const offset = currentSlice * rows * cols;
        if (offset + rows * cols > maskData.length) return;
        maskSlice = maskData.slice(offset, offset + rows * cols);
    } else if (currentView === 'coronal') {
        maskRows = numSlices;
        maskCols = cols;
        maskSlice = new Uint8Array(maskRows * maskCols);
        for (let z = 0; z < numSlices; z++) {
            for (let x = 0; x < cols; x++) {
                const idx = z * rows * cols + currentSlice * cols + x;
                if (idx < maskData.length) maskSlice[z * cols + x] = maskData[idx];
            }
        }
    } else {
        maskRows = numSlices;
        maskCols = rows;
        maskSlice = new Uint8Array(maskRows * maskCols);
        for (let z = 0; z < numSlices; z++) {
            for (let y = 0; y < rows; y++) {
                const idx = z * rows * cols + y * cols + currentSlice;
                if (idx < maskData.length) maskSlice[z * rows + y] = maskData[idx];
            }
        }
    }

    const maskCanvas = document.createElement('canvas');
    maskCanvas.width = maskCols;
    maskCanvas.height = maskRows;
    const maskCtx = maskCanvas.getContext('2d');
    const imgData = maskCtx.createImageData(maskCols, maskRows);

    const r = parseInt(color.slice(5, 8), 10);
    const g = parseInt(color.slice(10, 13), 10);
    const b = parseInt(color.slice(15, 18), 10);
    const a = Math.round(parseFloat(color.slice(20, 24)) * 255);

    for (let i = 0; i < maskSlice.length; i++) {
        if (maskSlice[i] > 0) {
            const idx = i * 4;
            imgData.data[idx] = r;
            imgData.data[idx + 1] = g;
            imgData.data[idx + 2] = b;
            imgData.data[idx + 3] = a;
        }
    }

    maskCtx.putImageData(imgData, 0, 0);

    ctx.save();
    ctx.drawImage(maskCanvas, offsetX, offsetY, drawWidth, drawHeight);
    ctx.restore();
}

function updateNoduleInfo() {
    if (noduleMask && noduleMask.info) {
        const info = noduleMask.info;
        document.getElementById('nodule-count').textContent = info.nodule_count || '0';
        document.getElementById('nodule-diameter').textContent = info.nodule_diameter_mm ? info.nodule_diameter_mm + ' mm' : '-';
        document.getElementById('nodule-area').textContent = info.nodule_area_pixels ? info.nodule_area_pixels.toLocaleString() + ' px' : '-';
    }
}

function setupEventListeners() {
    window.addEventListener('resize', () => { if (seriesData) resizeCanvas(); });
    document.getElementById('btn-back').addEventListener('click', goBack);

    document.querySelectorAll('[data-view]').forEach(btn => {
        btn.addEventListener('click', () => setView(btn.dataset.view));
    });

    document.getElementById('window-preset').addEventListener('change', applyWindowPreset);
    document.getElementById('window-width').addEventListener('input', updateWindowing);
    document.getElementById('window-center').addEventListener('input', updateWindowing);

    document.getElementById('btn-nodule-mask').addEventListener('click', toggleNoduleMask);

    document.getElementById('slice-slider').addEventListener('input', function() {
        currentSlice = parseInt(this.value);
        renderImage();
        updateUI();
    });
    document.getElementById('btn-prev-slice').addEventListener('click', () => navigateSlice(-1));
    document.getElementById('btn-next-slice').addEventListener('click', () => navigateSlice(1));

    document.getElementById('measure-distance').addEventListener('click', toggleMeasure);
    document.getElementById('btn-screenshot').addEventListener('click', takeScreenshot);

    document.getElementById('btn-edit-mask').addEventListener('click', toggleEditMode);
    document.getElementById('brush-size').addEventListener('input', function() {
        editBrushSize = parseInt(this.value);
        document.getElementById('brush-size-value').textContent = this.value;
    });
    document.getElementById('btn-save-correction').addEventListener('click', saveMaskCorrection);

    canvas.addEventListener('mousedown', onMouseDown);
    canvas.addEventListener('mousemove', onMouseMove);
    canvas.addEventListener('mouseup', onMouseUp);
    canvas.addEventListener('mouseleave', onMouseUp);
    canvas.addEventListener('wheel', onWheel, { passive: false });
    canvas.addEventListener('contextmenu', e => e.preventDefault());
}

function goBack() { window.history.back(); }

function toggleNoduleMask() {
    if (!noduleMask) {
        alert('当前序列没有结节掩膜数据');
        return;
    }
    noduleMaskVisible = !noduleMaskVisible;
    document.getElementById('btn-nodule-mask').classList.toggle('active', noduleMaskVisible);
    document.getElementById('nodule-details').style.display = noduleMaskVisible ? 'block' : 'none';
    renderImage();
}

function toggleEditMode() {
    editMode = !editMode;
    const btn = document.getElementById('btn-edit-mask');
    btn.classList.toggle('active', editMode);
    document.getElementById('edit-controls').style.display = editMode ? 'block' : 'none';
    canvas.style.cursor = editMode ? 'crosshair' : 'default';
    if (editMode && !noduleMask && seriesData) {
        const [numSlices, rows, cols] = seriesData.shape;
        noduleMask = {
            data: new Uint8Array(numSlices * rows * cols),
            shape: [numSlices, rows, cols],
            info: null
        };
        noduleMaskVisible = true;
        document.getElementById('nodule-status').textContent = '编辑中';
        document.getElementById('nodule-status').style.color = '#E6A23C';
        document.getElementById('btn-nodule-mask').classList.add('active');
    }
    renderImage();
}

function paintOnMask(e) {
    if (!editMode || !noduleMask || !seriesData) return;
    if (currentView !== 'axial') {
        alert('请在轴状位视图下编辑掩膜');
        return;
    }

    const rect = canvas.getBoundingClientRect();
    const mouseX = e.clientX - rect.left;
    const mouseY = e.clientY - rect.top;

    const [numSlices, rows, cols] = seriesData.shape;
    const scale = Math.min(canvasWidth / cols, canvasHeight / rows) * zoom;
    const drawWidth = cols * scale;
    const drawHeight = rows * scale;
    const offsetX = (canvasWidth - drawWidth) / 2 + panX;
    const offsetY = (canvasHeight - drawHeight) / 2 + panY;

    const imgX = Math.floor((mouseX - offsetX) / drawWidth * cols);
    const imgY = Math.floor((mouseY - offsetY) / drawHeight * rows);

    if (imgX < 0 || imgX >= cols || imgY < 0 || imgY >= rows) return;

    const isRightClick = e.buttons === 2;
    const value = isRightClick ? 0 : 1;
    const brush = editBrushSize;

    for (let dy = -brush; dy <= brush; dy++) {
        for (let dx = -brush; dx <= brush; dx++) {
            if (dx * dx + dy * dy > brush * brush) continue;
            const px = imgX + dx;
            const py = imgY + dy;
            if (px >= 0 && px < cols && py >= 0 && py < rows) {
                const idx = currentSlice * rows * cols + py * cols + px;
                if (idx >= 0 && idx < noduleMask.data.length) {
                    noduleMask.data[idx] = value;
                }
            }
        }
    }
    renderImage();
}

async function saveMaskCorrection() {
    if (!noduleMask || !seriesData) { alert('没有可保存的掩膜数据'); return; }

    const [numSlices, rows, cols] = noduleMask.shape;
    let noduleCount = 0;
    let totalNodulePixels = 0;
    let maxNodulePixels = 0;

    const visited = new Uint8Array(numSlices * rows * cols);
    for (let z = 0; z < numSlices; z++) {
        for (let y = 0; y < rows; y++) {
            for (let x = 0; x < cols; x++) {
                const idx = z * rows * cols + y * cols + x;
                if (noduleMask.data[idx] > 0 && !visited[idx]) {
                    noduleCount++;
                    let regionSize = 0;
                    const stack = [idx];
                    while (stack.length > 0) {
                        const ci = stack.pop();
                        if (ci < 0 || ci >= visited.length || visited[ci] || noduleMask.data[ci] === 0) continue;
                        visited[ci] = 1;
                        regionSize++;
                        const cy = Math.floor((ci % (rows * cols)) / cols);
                        const cx = ci % cols;
                        if (cx > 0) stack.push(ci - 1);
                        if (cx < cols - 1) stack.push(ci + 1);
                        if (cy > 0) stack.push(ci - cols);
                        if (cy < rows - 1) stack.push(ci + cols);
                    }
                    totalNodulePixels += regionSize;
                    if (regionSize > maxNodulePixels) maxNodulePixels = regionSize;
                }
            }
        }
    }

    const spacing = seriesData.metadata.spacing || [1, 1, 1];
    const pixelAreaMm2 = spacing[0] * spacing[1];
    const noduleAreaMm2 = maxNodulePixels * pixelAreaMm2;
    const noduleDiameterMm = Math.round(2 * Math.sqrt(noduleAreaMm2 / Math.PI) * 10) / 10;

    let sizeText = '未见明确结节', radsText = '1级：阴性', radsDesc = '建议年度常规体检', diagnosis = '良性倾向';

    if (noduleCount > 0) {
        if (noduleDiameterMm < 5) {
            sizeText = `微小结节 (<5mm)，最大径线约${noduleDiameterMm}mm`; radsText = '2级：良性表现'; radsDesc = '建议年度体检随访';
        } else if (noduleDiameterMm < 10) {
            sizeText = `小结节 (5-10mm)，最大径线约${noduleDiameterMm}mm`; radsText = '3级：可能良性'; radsDesc = '建议6个月CT随访';
        } else if (noduleDiameterMm < 20) {
            sizeText = `中等结节 (10-20mm)，最大径线约${noduleDiameterMm}mm`; radsText = '4A级：可疑'; radsDesc = '建议3-6个月CT随访或进一步检查'; diagnosis = '恶性高风险';
        } else {
            sizeText = `大结节 (>20mm)，最大径线约${noduleDiameterMm}mm`; radsText = '4B级：高度可疑'; radsDesc = '建议尽快进一步检查或活检'; diagnosis = '恶性高风险';
        }
    }

    const maskInfo = {
        mask_area_pixels: totalNodulePixels,
        nodule_count: noduleCount,
        nodule_area_pixels: maxNodulePixels,
        nodule_diameter_mm: noduleDiameterMm,
        mask_percent: Math.round(totalNodulePixels / (numSlices * rows * cols) * 10000) / 100
    };

    const lungReport = {
        nodule_status_text: noduleCount > 0 ? '可见肺结节（阳性）' : '未见明确结节（正常/阴性）',
        nodule_count_text: noduleCount <= 1 ? '孤立性肺结节 (SPN)' : `多发性肺结节 (${noduleCount}个)`,
        density_text: noduleCount > 0 ? '实性结节 (Solid)' : '无',
        size_text: sizeText,
        location_text: '肺部（医生修正）',
        lung_rads_text: radsText,
        lung_rads_desc: radsDesc
    };

    const detectionResultUpdate = {
        has_nodule: noduleCount > 0,
        diagnosis: diagnosis,
        probability: noduleDiameterMm > 10 ? 0.6 : 0.2,
        lung_report: lungReport,
        mask_info: maskInfo
    };

    try {
        const maskBuffer = noduleMask.data.buffer;
        const base64 = arrayBufferToBase64(maskBuffer);

        const res = await fetch('/save_mask_correction', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                series_id: seriesData.id,
                history_id: editHistoryId,
                mask_data: base64,
                mask_shape: [numSlices, rows, cols],
                nodule_id: editNoduleId ? parseInt(editNoduleId) : null,
                detection_result: detectionResultUpdate
            })
        });

        const result = await res.json();
        if (result.success) {
            alert('掩膜修正已保存，病人档案已同步更新');
            noduleMask.info = maskInfo;
            updateNoduleInfo();
            document.getElementById('nodule-status').textContent = '已修正';
            document.getElementById('nodule-status').style.color = '#67C23A';
        } else {
            alert('保存失败: ' + (result.error || '未知错误'));
        }
    } catch (e) {
        alert('保存请求失败: ' + e.message);
    }
}

function arrayBufferToBase64(buffer) {
    let binary = '';
    const bytes = new Uint8Array(buffer);
    for (let i = 0; i < bytes.byteLength; i++) {
        binary += String.fromCharCode(bytes[i]);
    }
    return btoa(binary);
}

function applyWindowPreset() {
    const preset = document.getElementById('window-preset').value;
    if (windowPresets[preset]) {
        windowWidth = windowPresets[preset].width;
        windowCenter = windowPresets[preset].center;
        document.getElementById('window-width').value = windowWidth;
        document.getElementById('window-center').value = windowCenter;
        updateWindowing();
    }
}

function updateWindowing() {
    windowWidth = parseInt(document.getElementById('window-width').value);
    windowCenter = parseInt(document.getElementById('window-center').value);
    document.getElementById('ww-value').textContent = windowWidth;
    document.getElementById('wc-value').textContent = windowCenter;
    renderImage();
}

function setView(view) {
    currentView = view;
    document.querySelectorAll('[data-view]').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.view === view);
    });

    const [numSlices, rows, cols] = seriesData.shape;
    if (view === 'axial') currentSlice = Math.floor(numSlices / 2);
    else if (view === 'coronal') currentSlice = Math.floor(rows / 2);
    else currentSlice = Math.floor(cols / 2);

    updateSliceSliderMax();
    renderImage();
    updateUI();
}

function navigateSlice(delta) {
    currentSlice = Math.max(0, Math.min(getMaxSlice(), currentSlice + delta));
    document.getElementById('slice-slider').value = currentSlice;
    renderImage();
    updateUI();
}

function getMaxSlice() {
    const [numSlices, rows, cols] = seriesData.shape;
    if (currentView === 'axial') return numSlices - 1;
    if (currentView === 'coronal') return rows - 1;
    return cols - 1;
}

function updateSliceSliderMax() {
    const maxSlice = getMaxSlice();
    const slider = document.getElementById('slice-slider');
    slider.max = maxSlice;
    slider.value = Math.min(currentSlice, maxSlice);
}

function updateUI() {
    if (!seriesData) return;
    const [numSlices, rows, cols] = seriesData.shape;
    const maxSlice = getMaxSlice();

    document.getElementById('series-info').textContent = `序列: ${seriesData.id}`;
    document.getElementById('slice-info').textContent = `${currentSlice + 1} / ${maxSlice + 1}`;
    document.getElementById('meta-slices').textContent = numSlices;
    document.getElementById('meta-resolution').textContent = `${cols} x ${rows}`;
    document.getElementById('meta-thickness').textContent = seriesData.metadata.slice_thickness;
    document.getElementById('slice-start').textContent = 1;
    document.getElementById('slice-current').textContent = currentSlice + 1;
    document.getElementById('slice-end').textContent = maxSlice + 1;

    const viewLabels = { axial: 'Axial', coronal: 'Coronal', sagittal: 'Sagittal' };
    document.getElementById('viewport-label').textContent = viewLabels[currentView];
}

function toggleMeasure() {
    measureMode = !measureMode;
    measurePoints = [];
    const btn = document.getElementById('measure-distance');
    btn.classList.toggle('active', measureMode);
    canvas.style.cursor = measureMode ? 'crosshair' : 'default';
    if (!measureMode) document.getElementById('measurement-result').style.display = 'none';
    renderImage();
}

function drawMeasurementLines(offsetX, offsetY, drawWidth, drawHeight, srcWidth, srcHeight) {
    if (measurePoints.length === 0) return;

    ctx.strokeStyle = '#67C23A';
    ctx.lineWidth = 2;
    ctx.setLineDash([5, 3]);

    for (let i = 0; i < measurePoints.length; i++) {
        const px = offsetX + measurePoints[i].x * drawWidth;
        const py = offsetY + measurePoints[i].y * drawHeight;
        ctx.beginPath();
        ctx.arc(px, py, 5, 0, Math.PI * 2);
        ctx.fillStyle = '#67C23A';
        ctx.fill();
        ctx.stroke();
    }

    if (measurePoints.length >= 2) {
        ctx.beginPath();
        ctx.moveTo(offsetX + measurePoints[0].x * drawWidth, offsetY + measurePoints[0].y * drawHeight);
        ctx.lineTo(offsetX + measurePoints[1].x * drawWidth, offsetY + measurePoints[1].y * drawHeight);
        ctx.stroke();
    }
    ctx.setLineDash([]);
}

function onMouseDown(e) {
    if (editMode && (e.buttons === 1 || e.buttons === 2)) {
        e.preventDefault();
        paintOnMask(e);
        return;
    }
    if (measureMode) {
        const rect = canvas.getBoundingClientRect();
        const x = (e.clientX - rect.left) / rect.width;
        const y = (e.clientY - rect.top) / rect.height;
        measurePoints.push({ x, y });
        if (measurePoints.length === 2) calculateDistance();
        renderImage();
    } else {
        isDragging = true;
        lastMouseX = e.clientX;
        lastMouseY = e.clientY;
    }
}

function onMouseMove(e) {
    if (editMode && (e.buttons === 1 || e.buttons === 2)) {
        paintOnMask(e);
        return;
    }
    if (!isDragging) return;
    panX += e.clientX - lastMouseX;
    panY += e.clientY - lastMouseY;
    lastMouseX = e.clientX;
    lastMouseY = e.clientY;
    renderImage();
}

function onMouseUp() { isDragging = false; }

function onWheel(e) {
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) {
        const delta = e.deltaY > 0 ? -0.1 : 0.1;
        zoom = Math.max(0.1, Math.min(5, zoom + delta));
    } else {
        const delta = e.deltaY > 0 ? -1 : 1;
        currentSlice = Math.max(0, Math.min(getMaxSlice(), currentSlice + delta));
        document.getElementById('slice-slider').value = currentSlice;
        updateUI();
    }
    renderImage();
}

function calculateDistance() {
    const p1 = measurePoints[0], p2 = measurePoints[1];
    const [numSlices, rows, cols] = seriesData.shape;
    const spacing = seriesData.metadata.spacing;
    let dx = 0, dy = 0;

    if (currentView === 'axial') {
        dx = Math.abs(p1.x - p2.x) * cols * spacing[0];
        dy = Math.abs(p1.y - p2.y) * rows * spacing[1];
    } else if (currentView === 'coronal') {
        dx = Math.abs(p1.x - p2.x) * cols * spacing[0];
        dy = Math.abs(p1.y - p2.y) * numSlices * spacing[2];
    } else {
        dx = Math.abs(p1.x - p2.x) * rows * spacing[1];
        dy = Math.abs(p1.y - p2.y) * numSlices * spacing[2];
    }

    const distance = Math.sqrt(dx * dx + dy * dy);
    document.getElementById('measurement-text').textContent = `距离: ${distance.toFixed(2)} mm`;
    document.getElementById('measurement-result').style.display = 'block';
    measureMode = false;
    document.getElementById('measure-distance').classList.remove('active');
    canvas.style.cursor = 'default';
}

function takeScreenshot() {
    const link = document.createElement('a');
    link.download = `ct_slice_${seriesData.id}_${currentSlice}_${Date.now()}.png`;
    link.href = canvas.toDataURL('image/png');
    link.click();
}

function showLoading(text) {
    document.getElementById('loading-overlay').style.display = 'flex';
    document.querySelector('.loading-text').textContent = text;
}

function hideLoading() {
    document.getElementById('loading-overlay').style.display = 'none';
}
