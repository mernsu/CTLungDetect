/**
 * DICOM 解析工具 - 前端DICOM预览
 * 支持基本的 DICOM 标签解析和像素数据提取
 */

class DicomParser {
  constructor() {
    this.tags = {};
    this.pixelData = null;
    this.buffer = null;
  }

  async parseFile(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = (e) => {
        try {
          this.buffer = e.target.result;
          const view = new DataView(this.buffer);
          const byteLength = view.byteLength;
          
          // 查找 DICM 标记
          let offset = 0;
          if (byteLength > 132) {
            const dicm = String.fromCharCode(
              view.getUint8(128),
              view.getUint8(129),
              view.getUint8(130),
              view.getUint8(131)
            );
            if (dicm === 'DICM') {
              offset = 132;
            }
          }
          
          this._parseTags(view, offset, byteLength);
          resolve(this);
        } catch (error) {
          console.error('DICOM解析错误:', error);
          reject(error);
        }
      };
      reader.onerror = reject;
      reader.readAsArrayBuffer(file);
    });
  }

  _getString(view, offset, length) {
    let str = '';
    for (let i = 0; i < length; i++) {
      const charCode = view.getUint8(offset + i);
      if (charCode > 0) {
        str += String.fromCharCode(charCode);
      }
    }
    return str.trim();
  }

  _parseTags(view, startOffset, byteLength) {
    let offset = startOffset;

    while (offset < byteLength - 8) {
      try {
        const group = view.getUint16(offset, true);
        const element = view.getUint16(offset + 2, true);
        
        // 无效tag或结束
        if (group === 0xFFFF || group === 0x0000) break;
        
        // 读取 VR (2字节)
        const vr = this._getString(view, offset + 4, 2);
        
        let valueLength;
        let valueOffset;
        
        // 判断 VR 类型
        if (vr === 'OB' || vr === 'OW' || vr === 'SQ' || vr === 'UN' || vr === 'UT') {
          // 6-7字节保留
          valueLength = view.getUint32(offset + 8, true);
          valueOffset = offset + 12;
        } else {
          valueLength = view.getUint16(offset + 6, true);
          valueOffset = offset + 8;
        }
        
        // 处理像素数据
        if (group === 0x7FE0 && element === 0x0010) {
          this._extractPixelData(view, valueOffset, valueLength);
        } else {
          // 读取并存储标签
          this._readAndStoreTag(view, valueOffset, valueLength, vr, group, element);
        }
        
        // 移动到下一个tag
        offset = valueOffset + valueLength;
        if (offset % 2 !== 0) offset++;
        
        // 安全检查
        if (valueLength > 10000000) break;
      } catch (e) {
        break;
      }
    }
  }

  _readAndStoreTag(view, offset, length, vr, group, element) {
    if (length === 0 || length > 1000) return;
    
    let value;
    switch (vr) {
      case 'US':
        value = view.getUint16(offset, true);
        break;
      case 'SS':
        value = view.getInt16(offset, true);
        break;
      case 'UL':
        value = view.getUint32(offset, true);
        break;
      case 'SL':
        value = view.getInt32(offset, true);
        break;
      case 'FL':
        value = view.getFloat32(offset, true);
        break;
      case 'FD':
        value = view.getFloat64(offset, true);
        break;
      default:
        value = this._getString(view, offset, length);
    }
    
    this._storeTag(group, element, value);
  }

  _storeTag(group, element, value) {
    if (group === 0x0028) {
      switch (element) {
        case 0x0010: this.tags.Rows = value; break;
        case 0x0011: this.tags.Columns = value; break;
        case 0x0030: this.tags.PixelSpacing = value; break;
        case 0x0100: this.tags.BitsAllocated = value; break;
        case 0x1050: this.tags.WindowCenter = value; break;
        case 0x1051: this.tags.WindowWidth = value; break;
        case 0x1052: this.tags.RescaleIntercept = value; break;
        case 0x1053: this.tags.RescaleSlope = value; break;
      }
    } else if (group === 0x0010) {
      switch (element) {
        case 0x0010: this.tags.PatientName = value; break;
        case 0x0020: this.tags.PatientID = value; break;
        case 0x0040: this.tags.PatientSex = value; break;
      }
    } else if (group === 0x0008) {
      switch (element) {
        case 0x0060: this.tags.Modality = value; break;
        case 0x0020: this.tags.StudyDate = value; break;
        case 0x1030: this.tags.StudyDescription = value; break;
      }
    } else if (group === 0x0020) {
      switch (element) {
        case 0x0013: this.tags.InstanceNumber = value; break;
      }
    }
  }

  _extractPixelData(view, offset, length) {
    const rows = this.tags.Rows;
    const cols = this.tags.Columns;
    
    if (!rows || !cols || rows > 4096 || cols > 4096) {
      console.warn('无效的 DICOM 图像尺寸');
      return;
    }
    
    const bitsAllocated = this.tags.BitsAllocated || 16;
    const pixelCount = rows * cols;
    const pixels = new Int16Array(pixelCount);
    
    try {
      const slope = parseFloat(this.tags.RescaleSlope) || 1;
      const intercept = parseFloat(this.tags.RescaleIntercept) || 0;
      let minVal = Infinity, maxVal = -Infinity;
      
      for (let i = 0; i < pixelCount; i++) {
        let val;
        if (bitsAllocated === 16) {
          val = view.getInt16(offset + i * 2, true);
        } else if (bitsAllocated === 8) {
          val = view.getUint8(offset + i);
        } else {
          val = 0;
        }
        val = val * slope + intercept;
        pixels[i] = val;
        if (val < minVal) minVal = val;
        if (val > maxVal) maxVal = val;
      }
      
      this.pixelData = {
        pixels: pixels,
        rows: rows,
        cols: cols,
        min: minVal,
        max: maxVal
      };
    } catch (e) {
      console.error('提取像素数据失败:', e);
    }
  }

  getPixelInfo() {
    return this.pixelData;
  }

  getTags() {
    return this.tags;
  }
}

// Canvas 渲染工具
function renderDicomToCanvas(dicom, canvas, windowSettings = null) {
  const pixelInfo = dicom.getPixelInfo();
  if (!pixelInfo) {
    console.error('没有像素数据');
    return;
  }
  
  const ctx = canvas.getContext('2d');
  canvas.width = pixelInfo.cols;
  canvas.height = pixelInfo.rows;
  
  const imageData = ctx.createImageData(pixelInfo.cols, pixelInfo.rows);
  const pixels = pixelInfo.pixels;
  
  // 计算窗宽窗位
  let windowCenter = 0;
  let windowWidth = 4000;
  
  if (windowSettings) {
    windowCenter = windowSettings.center;
    windowWidth = windowSettings.width;
  } else {
    const wc = dicom.tags.WindowCenter;
    const ww = dicom.tags.WindowWidth;
    if (wc && typeof wc === 'number') windowCenter = wc;
    if (ww && typeof ww === 'number') windowWidth = ww;
  }
  
  const min = windowCenter - windowWidth / 2;
  const max = windowCenter + windowWidth / 2;
  const range = max - min;
  
  for (let i = 0; i < pixels.length; i++) {
    let value = pixels[i];
    
    let normalized = 0;
    if (value <= min) {
      normalized = 0;
    } else if (value >= max) {
      normalized = 255;
    } else {
      normalized = ((value - min) / range) * 255;
    }
    
    const pixelIndex = i * 4;
    imageData.data[pixelIndex] = normalized;
    imageData.data[pixelIndex + 1] = normalized;
    imageData.data[pixelIndex + 2] = normalized;
    imageData.data[pixelIndex + 3] = 255;
  }
  
  ctx.putImageData(imageData, 0, 0);
}

// 生成缩略图
async function generateDicomThumbnail(file, maxWidth = 200, maxHeight = 150) {
  const dicom = new DicomParser();
  await dicom.parseFile(file);
  
  const pixelInfo = dicom.getPixelInfo();
  if (!pixelInfo) {
    throw new Error('无法解析 DICOM 像素数据');
  }
  
  // 创建临时 Canvas
  const canvas = document.createElement('canvas');
  renderDicomToCanvas(dicom, canvas);
  
  // 缩放到目标尺寸
  const thumbnailCanvas = document.createElement('canvas');
  const scale = Math.min(maxWidth / pixelInfo.cols, maxHeight / pixelInfo.rows, 1);
  thumbnailCanvas.width = Math.round(pixelInfo.cols * scale);
  thumbnailCanvas.height = Math.round(pixelInfo.rows * scale);
  
  const ctx = thumbnailCanvas.getContext('2d');
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(canvas, 0, 0, thumbnailCanvas.width, thumbnailCanvas.height);
  
  return {
    thumbnailUrl: thumbnailCanvas.toDataURL('image/png'),
    dicom: dicom,
    pixelInfo: pixelInfo,
    tags: dicom.getTags()
  };
}

export { DicomParser, renderDicomToCanvas, generateDicomThumbnail };
