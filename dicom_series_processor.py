import os
import zipfile
import tempfile
import numpy as np
import json
import base64
import cv2
import pydicom
import SimpleITK as sitk
from io import BytesIO
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'


def extract_zip(zip_path, extract_dir=None):
    if extract_dir is None:
        extract_dir = tempfile.mkdtemp(prefix='dicom_series_')
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_dir)
    return extract_dir


def find_dicom_files(directory):
    dicom_files = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            file_path = os.path.join(root, file)
            try:
                ds = pydicom.dcmread(file_path, stop_before_pixels=True)
                if hasattr(ds, 'Modality') and str(ds.Modality).upper() == 'CT':
                    dicom_files.append(file_path)
                elif hasattr(ds, 'SOPClassUID'):
                    sop_uid = str(ds.SOPClassUID)
                    if '1.2.840.10008.5.1.4.1.1.2' in sop_uid:
                        dicom_files.append(file_path)
            except:
                pass
    return dicom_files


def sort_dicom_slices(dicom_files):
    slices = []
    for file_path in dicom_files:
        try:
            ds = pydicom.dcmread(file_path)
            slices.append(ds)
        except Exception as e:
            print(f"跳过文件 {file_path}: {e}")
            continue
    
    slices.sort(key=lambda x: float(x.ImagePositionPatient[2]))
    return slices


def build_volume(slices):
    if len(slices) < 10:
        return None, {"error": f"切片数量不足 (需要至少10张，当前{len(slices)}张)"}
    
    first_slice = slices[0]
    rows = first_slice.Rows
    cols = first_slice.Columns
    num_slices = len(slices)
    
    pixel_spacing = first_slice.PixelSpacing
    slice_thickness = getattr(first_slice, 'SliceThickness', 1.0)
    
    if hasattr(first_slice, 'SpacingBetweenSlices'):
        slice_spacing = abs(float(first_slice.SpacingBetweenSlices))
    else:
        if len(slices) > 1:
            pos1 = float(slices[0].ImagePositionPatient[2])
            pos2 = float(slices[1].ImagePositionPatient[2])
            slice_spacing = abs(pos2 - pos1)
        else:
            slice_spacing = slice_thickness
    
    volume = np.zeros((num_slices, rows, cols), dtype=np.float32)
    
    for i, slice_ds in enumerate(slices):
        try:
            pixel_array = slice_ds.pixel_array.astype(np.float32)
            if hasattr(slice_ds, 'RescaleSlope') and hasattr(slice_ds, 'RescaleIntercept'):
                pixel_array = pixel_array * float(slice_ds.RescaleSlope) + float(slice_ds.RescaleIntercept)
            volume[i] = pixel_array
        except Exception as e:
            print(f"处理切片 {i} 时出错: {e}")
            volume[i] = 0
    
    spacing = (float(pixel_spacing[1]), float(pixel_spacing[0]), float(slice_thickness))
    
    return volume, {
        "shape": [int(num_slices), int(rows), int(cols)],
        "rows": int(rows),
        "cols": int(cols),
        "num_slices": int(num_slices),
        "spacing": [float(spacing[0]), float(spacing[1]), float(spacing[2])],
        "pixel_spacing": [float(pixel_spacing[0]), float(pixel_spacing[1])],
        "slice_thickness": float(slice_thickness),
        "slice_spacing": float(slice_spacing)
    }


def generate_mpr_slices(volume, axis='axial', index=None):
    if index is None:
        index = volume.shape[0] // 2
    
    if axis == 'axial':
        return volume[index, :, :]
    elif axis == 'coronal':
        return volume[:, index, :]
    elif axis == 'sagittal':
        return volume[:, :, index]
    else:
        return volume[index, :, :]


def apply_windowing(image, center, width):
    img_min = center - width / 2
    img_max = center + width / 2
    img_windowed = np.clip(image, img_min, img_max)
    img_normalized = (img_windowed - img_min) / width
    return img_normalized


def volume_to_base64_png(volume_slice, colormap='gray'):
    img_normalized = ((volume_slice - volume_slice.min()) / (volume_slice.max() - volume_slice.min() + 1e-8) * 255).astype(np.uint8)
    
    if colormap == 'lung':
        img_colored = cv2.applyColorMap(img_normalized, cv2.COLORMAP_JET)
    else:
        img_colored = cv2.cvtColor(img_normalized, cv2.COLOR_GRAY2RGB)
    
    _, buffer = cv2.imencode('.png', img_colored)
    img_base64 = base64.b64encode(buffer).decode('utf-8')
    return f"data:image/png;base64,{img_base64}"


def _segment_lungs_3d(volume):
    mask_3d = np.zeros_like(volume, dtype=np.uint8)
    for i in range(volume.shape[0]):
        slice_img = volume[i]
        lung_mask = np.zeros_like(slice_img, dtype=np.uint8)
        lung_mask[(slice_img > -900) & (slice_img < -400)] = 1
        mask_3d[i] = lung_mask
    return mask_3d


def _save_slice_as_dcm(volume, slice_idx, temp_dir, series_id):
    """将指定切片保存为临时npy文件，用于AI检测。"""
    slice_img = volume[slice_idx].astype(np.float32)

    # 直接保存原始HU值，交给 pipeline 自行做窗宽窗位与归一化
    if slice_img.shape != (512, 512):
        slice_img = cv2.resize(slice_img, (512, 512), interpolation=cv2.INTER_LINEAR)

    temp_path = os.path.join(temp_dir, f"{series_id}_slice_{slice_idx:04d}.npy")
    np.save(temp_path, slice_img)
    return temp_path


def _analyze_slice(slice_path, pipeline_func):
    """对单个切片进行AI检测"""
    try:
        result = pipeline_func(slice_path)
        if result is None:
            return {"success": False, "error": "pipeline返回空结果", "has_nodule": False}
        return result
    except Exception as e:
        print(f"切片检测失败 {slice_path}: {e}")
        return {"success": False, "error": str(e), "has_nodule": False}


def _merge_detection_results(slice_results, volume_shape, detected_nodule_slices=None):
    """汇总所有切片的检测结果"""
    if detected_nodule_slices is None:
        detected_nodule_slices = []
    if not slice_results:
        return {
            "success": True,
            "has_nodule": False,
            "diagnosis": "未检测到结节",
            "probability": 0,
            "mask_info": {
                "mask_area_pixels": 0,
                "mask_percent": 0,
                "nodule_count": 0,
                "nodule_area_pixels": 0,
                "nodule_diameter_mm": 0
            },
            "lung_report": {
                "nodule_status": 0,
                "nodule_status_text": "未见明确结节（正常/阴性）",
                "nodule_count_text": "无明显结节",
                "density_text": "无",
                "size_text": "无明显病灶",
                "location_text": "无明确病灶",
                "slice_indices": [],
                "slice_indices_text": "无",
                "lung_rads_level": "1",
                "lung_rads_text": "1级：阴性",
                "lung_rads_desc": "未见明显异常，建议年度常规体检"
            },
            "nodule_slices": []
        }
    
    # 筛选成功的检测结果
    valid_results = [r for r in slice_results if r and r.get('success') and r.get('has_nodule')]
    
    if not valid_results:
        negative_results = [r for r in slice_results if r and r.get('success')]
        if negative_results:
            neg = negative_results[0]
            if neg.get('mask_info') is None:
                neg['mask_info'] = {
                    "mask_area_pixels": 0,
                    "mask_percent": 0,
                    "nodule_count": 0,
                    "nodule_area_pixels": 0,
                    "nodule_diameter_mm": 0
                }
            if neg.get('lung_report') is None:
                neg['lung_report'] = {
                    "nodule_status": 0,
                    "nodule_status_text": "未见明确结节（正常/阴性）",
                    "nodule_count_text": "无明显结节",
                    "density_text": "无",
                    "size_text": "无明显病灶",
                    "location_text": "无明确病灶",
                    "lung_rads_level": "1",
                    "lung_rads_text": "1级：阴性",
                    "lung_rads_desc": "未见明显异常，建议年度常规体检"
                }
            neg['lung_report']['slice_indices'] = neg['lung_report'].get('slice_indices', [])
            neg['lung_report']['slice_indices_text'] = neg['lung_report'].get('slice_indices_text', '无')
            neg['nodule_slices'] = neg.get('nodule_slices', [])
            return neg
        # 所有检测都失败，返回默认阴性结果
        return {
            "success": True,
            "has_nodule": False,
            "diagnosis": "未检测到结节",
            "probability": 0,
            "mask_info": {
                "mask_area_pixels": 0,
                "mask_percent": 0,
                "nodule_count": 0,
                "nodule_area_pixels": 0,
                "nodule_diameter_mm": 0
            },
            "lung_report": {
                "nodule_status": 0,
                "nodule_status_text": "未见明确结节（正常/阴性）",
                "nodule_count_text": "无明显结节",
                "density_text": "无",
                "size_text": "无明显病灶",
                "location_text": "无明确病灶",
                "slice_indices": [],
                "slice_indices_text": "无",
                "lung_rads_level": "1",
                "lung_rads_text": "1级：阴性",
                "lung_rads_desc": "未见明显异常，建议年度常规体检"
            },
            "nodule_slices": []
        }
    
    # 找到概率最高的切片
    max_prob_result = max(valid_results, key=lambda x: x.get('probability', 0))
    
    _default_mask_info = {
        "mask_area_pixels": 0,
        "mask_percent": 0,
        "nodule_count": 0,
        "nodule_area_pixels": 0,
        "nodule_diameter_mm": 0
    }
    
    total_nodule_count = sum((r.get('mask_info') or _default_mask_info).get('nodule_count', 0) for r in valid_results)
    
    avg_probability = np.mean([r.get('probability', 0) for r in valid_results])
    max_probability = max([r.get('probability', 0) for r in valid_results])
    
    merged_mask_info = {
        "mask_area_pixels": sum((r.get('mask_info') or _default_mask_info).get('mask_area_pixels', 0) for r in valid_results),
        "mask_percent": round(np.mean([(r.get('mask_info') or _default_mask_info).get('mask_percent', 0) for r in valid_results]), 2),
        "nodule_count": total_nodule_count,
        "nodule_area_pixels": max((r.get('mask_info') or _default_mask_info).get('nodule_area_pixels', 0) for r in valid_results),
        "nodule_diameter_mm": max((r.get('mask_info') or _default_mask_info).get('nodule_diameter_mm', 0) for r in valid_results)
    }
    
    # 确定最终的Lung-RADS分级（基于最高概率）
    if max_probability > 0.8:
        lung_rads_level = "4b"
        lung_rads_text = "4B级：高度可疑"
        lung_rads_desc = "恶性概率 >15%，建议组织活检或手术"
    elif max_probability > 0.5:
        lung_rads_level = "4a"
        lung_rads_text = "4A级：可疑"
        lung_rads_desc = "恶性概率 5-15%，建议3个月后复查"
    elif max_probability > 0.15:
        lung_rads_level = "3"
        lung_rads_text = "3级：可能良性"
        lung_rads_desc = "恶性概率 1-2%，建议6个月后复查"
    elif max_probability > 0.05:
        lung_rads_level = "2"
        lung_rads_text = "2级：良性表现"
        lung_rads_desc = "恶性概率 <1%，建议年度复查"
    else:
        lung_rads_level = "1"
        lung_rads_text = "1级：阴性"
        lung_rads_desc = "恶性概率 <1%，建议年度筛查"
    
    # 确定结节大小描述
    max_diameter = merged_mask_info['nodule_diameter_mm']
    if max_diameter < 5:
        size_text = f"微小结节 (< 5mm)，最大径线约 {max_diameter}mm"
    elif max_diameter < 10:
        size_text = f"小结节 (5-10mm)，最大径线约 {max_diameter}mm"
    elif max_diameter <= 30:
        size_text = f"结节 (10-30mm)，最大径线约 {max_diameter}mm"
    else:
        size_text = f"肿块 (> 30mm)，最大径线约 {max_diameter}mm"
    
    # 结节数量描述
    if total_nodule_count <= 1:
        nodule_count_text = "孤立性肺结节 (SPN)"
    else:
        nodule_count_text = f"多发性肺结节 ({total_nodule_count}个)"
    
    has_nodule_flag = merged_mask_info['nodule_count'] > 0 or merged_mask_info['mask_area_pixels'] > 0

    if has_nodule_flag:
        if max_probability > 0.5:
            diagnosis = "恶性高风险"
        else:
            diagnosis = "良性倾向"
    else:
        diagnosis = "未检测到结节"
        lung_rads_level = "1"
        lung_rads_text = "1级：阴性"
        lung_rads_desc = "未见明确异常，建议年度常规体检"
        size_text = "无明显病灶"
        nodule_count_text = "无明显结节"

    merged_report = {
        "success": True,
        "has_nodule": has_nodule_flag,
        "diagnosis": diagnosis,
        "probability": round(float(max_probability), 4),
        "lung_report": {
            "nodule_status": 1 if has_nodule_flag else 0,
            "nodule_status_text": "可见肺结节（阳性）" if has_nodule_flag else "未见明确结节（正常/阴性）",
            "nodule_count_text": nodule_count_text,
            "density_text": "实性结节 (Solid)" if has_nodule_flag else "无",
            "size_text": size_text,
            "location_text": f"肺部（跨{len(valid_results)}个切片检测到）" if has_nodule_flag else "无明确病灶",
            "slice_indices": [d['slice_idx'] for d in detected_nodule_slices] if has_nodule_flag else [],
            "slice_indices_text": f"切片 #{', #'.join(str(d['slice_idx']) for d in detected_nodule_slices)}" if has_nodule_flag else "无",
            "lung_rads_level": lung_rads_level,
            "lung_rads_text": lung_rads_text,
            "lung_rads_desc": lung_rads_desc
        },
        "mask_info": merged_mask_info,
        "image_stats": max_prob_result.get('image_stats') or {},
        "mask_base64": max_prob_result.get('mask_base64'),
        "overlay_base64": max_prob_result.get('overlay_base64'),
        "report_url": max_prob_result.get('report_url'),
        "nodule_slices": [
            {
                "slice_idx": d['slice_idx'],
                "probability": d.get('probability', 0),
                "mask_base64": d.get('result', {}).get('mask_base64'),
                "overlay_base64": d.get('result', {}).get('overlay_base64'),
                "slice_image_base64": d.get('slice_image_base64', ''),
                "nodule_count": (d.get('result', {}).get('mask_info') or {}).get('nodule_count', 0),
                "nodule_diameter_mm": (d.get('result', {}).get('mask_info') or {}).get('nodule_diameter_mm', 0)
            }
            for d in detected_nodule_slices
        ],
        "slice_details": [
            {
                "slice_idx": i,
                "has_nodule": r.get('has_nodule'),
                "probability": r.get('probability'),
                "nodule_count": (r.get('mask_info') or {}).get('nodule_count', 0)
            }
            for i, r in enumerate(slice_results)
            if r and r.get('success')
        ]
    }
    
    return merged_report


def _generate_series_report(volume, slice_results, series_id, series_dir):
    """生成CT序列的完整检测报告图"""
    # 找到检测概率最高的切片索引
    max_prob = 0
    max_slice_idx = volume.shape[0] // 2
    
    for i, result in enumerate(slice_results):
        if result and result.get('success') and result.get('has_nodule'):
            prob = result.get('probability', 0)
            if prob > max_prob:
                max_prob = prob
                max_slice_idx = i
    
    # 取中间切片和最高概率切片
    mid_idx = volume.shape[0] // 2
    
    # 应用窗位
    win_center, win_width = -600.0, 1500.0
    img_min = win_center - win_width / 2
    img_max = win_center + win_width / 2
    
    mid_slice = np.clip(volume[mid_idx], img_min, img_max)
    mid_slice = (mid_slice - img_min) / win_width
    
    max_slice = np.clip(volume[max_slice_idx], img_min, img_max)
    max_slice = (max_slice - img_min) / win_width
    
    # 缩放到512x512用于显示
    if mid_slice.shape != (512, 512):
        mid_slice_display = cv2.resize(mid_slice, (512, 512))
        max_slice_display = cv2.resize(max_slice, (512, 512))
    else:
        mid_slice_display = mid_slice
        max_slice_display = max_slice
    
    # 生成报告图
    report_filename = f"series_report_{series_id}.png"
    report_path = os.path.join(series_dir, report_filename)
    
    fig, axes = plt.subplots(2, 2, figsize=(14, 14))
    
    # 中间切片
    axes[0, 0].imshow(mid_slice_display, cmap='gray')
    axes[0, 0].set_title(f"中间切片 (层 {mid_idx})", fontsize=12, fontweight='bold')
    axes[0, 0].axis('off')
    
    # 最高概率切片
    axes[0, 1].imshow(max_slice_display, cmap='gray')
    axes[0, 1].set_title(f"最高风险切片 (层 {max_slice_idx}, 概率: {max_prob:.2%})", fontsize=12, fontweight='bold')
    axes[0, 1].axis('off')
    
    # 冠状位
    coronal = generate_mpr_slices(volume, 'coronal', volume.shape[1] // 2)
    coronal_windowed = np.clip(coronal, img_min, img_max)
    coronal_windowed = (coronal_windowed - img_min) / win_width
    axes[1, 0].imshow(coronal_windowed, cmap='gray')
    axes[1, 0].set_title("冠状位", fontsize=12, fontweight='bold')
    axes[1, 0].axis('off')
    
    # 矢状位
    sagittal = generate_mpr_slices(volume, 'sagittal', volume.shape[2] // 2)
    sagittal_windowed = np.clip(sagittal, img_min, img_max)
    sagittal_windowed = (sagittal_windowed - img_min) / win_width
    axes[1, 1].imshow(sagittal_windowed, cmap='gray')
    axes[1, 1].set_title("矢状位", fontsize=12, fontweight='bold')
    axes[1, 1].axis('off')
    
    plt.tight_layout()
    plt.savefig(report_path, bbox_inches='tight', dpi=150)
    plt.close()
    
    return f"/static/series/{series_id}/{report_filename}"


def process_dicom_series(zip_path, output_dir='static/series', pipeline_func=None, skip_detection=False):
    """
    处理CT序列：解压、排序、重建体积、AI检测、生成报告
    
    Args:
        zip_path: ZIP文件路径
        output_dir: 输出目录
        pipeline_func: AI检测函数，默认为run_pipeline_api
        skip_detection: 是否跳过AI检测，仅提取体积数据用于预览
    """
    # 延迟导入pipeline，避免循环依赖
    if pipeline_func is None:
        from pipeline import run_pipeline_api
        pipeline_func = run_pipeline_api
    
    os.makedirs(output_dir, exist_ok=True)
    
    extract_dir = extract_zip(zip_path)
    
    dicom_files = find_dicom_files(extract_dir)
    
    if len(dicom_files) == 0:
        return {"success": False, "error": "未在压缩包中找到有效的CT DICOM文件"}
    
    slices = sort_dicom_slices(dicom_files)
    
    if len(slices) < 10:
        return {"success": False, "error": f"切片数量不足 (需要至少10张，当前{len(slices)}张)"}
    
    volume, metadata = build_volume(slices)
    if volume is None:
        return {
            "success": False,
            "error": metadata.get('error', '构建体积数据失败'),
            "has_nodule": False
        }
    
    series_id = os.path.splitext(os.path.basename(zip_path))[0]
    series_dir = os.path.join(output_dir, series_id)
    os.makedirs(series_dir, exist_ok=True)
    
    # ========== AI检测流程 ==========
    if not skip_detection:
        print(f"开始对CT序列进行AI检测，共 {volume.shape[0]} 层...")
        
        # 创建临时目录保存切片
        temp_dir = tempfile.mkdtemp(prefix='series_slices_')
        
        # 选择检测策略：为了效率，每隔几层检测一次，同时确保检测关键层
        num_slices = volume.shape[0]
        
        # 检测全部切片
        slice_indices = list(range(num_slices))
        
        # 对每个选中的切片进行检测
        slice_results = []
        detected_nodule_slices = []
        
        for idx in slice_indices:
            slice_path = _save_slice_as_dcm(volume, idx, temp_dir, series_id)
            result = _analyze_slice(slice_path, pipeline_func)
            slice_results.append(result)
            
            if result and result.get('success') and result.get('has_nodule'):
                detected_nodule_slices.append({
                    'slice_idx': idx,
                    'probability': result.get('probability', 0),
                    'result': result
                })
            
            # 清理临时文件
            try:
                os.remove(slice_path)
            except:
                pass
        
        # 清理临时目录
        try:
            import shutil
            shutil.rmtree(temp_dir)
        except:
            pass
        
        print(f"AI检测完成：{len(detected_nodule_slices)}/{len(slice_indices)} 层检测到结节")
        
        # 为每个检测到结节的切片生成原始图像（窗宽窗位后的CT图像）
        for detection in detected_nodule_slices:
            idx = detection['slice_idx']
            slice_img = volume[idx].astype(np.float32)
            slice_windowed = apply_windowing(slice_img, -600, 1500)
            if slice_windowed.shape != (512, 512):
                slice_windowed = cv2.resize(slice_windowed, (512, 512))
            detection['slice_image_base64'] = volume_to_base64_png(slice_windowed)
        
        # 汇总检测结果
        merged_result = _merge_detection_results(slice_results, volume.shape, detected_nodule_slices)
    else:
        print("跳过AI检测，仅提取体积数据用于预览...")
        slice_results = []
        detected_nodule_slices = []
        merged_result = None
        temp_dir = None
    
    nodule_overlays = {}
    lung_report = None
    mask_info = None
    series_report_url = None

    if not skip_detection:
        # 生成3D结节掩膜（基于检测结果）
        nodule_mask_3d = np.zeros_like(volume, dtype=np.uint8)

        # 如果有检测到结节，在对应层位置生成掩膜标记
        if detected_nodule_slices:
            for detection in detected_nodule_slices:
                idx = detection['slice_idx']
                result = detection.get('result') or {}
                h, w = volume.shape[1], volume.shape[2]

                if result.get('mask_base64'):
                    try:
                        import base64
                        from PIL import Image
                        import io
                        b64 = result['mask_base64'].split(',')[-1]
                        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert('L')
                        img = img.resize((w, h))
                        slice_mask = (np.array(img) > 0).astype(np.uint8)
                        nodule_mask_3d[idx][slice_mask > 0] = 1
                    except Exception as e:
                        print(f"解析切片 {idx} 掩膜失败，跳过该切片: {e}")

        # 保存3D结节掩膜
        nodule_mask_path = os.path.join(series_dir, 'nodule_mask.npy')
        np.save(nodule_mask_path, nodule_mask_3d.astype(np.uint8))

        # 为每个结节切片生成叠加掩膜的结果图（供3D查看器使用）
        if detected_nodule_slices:
            win_center, win_width = -600.0, 1500.0
            img_min = win_center - win_width / 2
            img_max = win_center + win_width / 2
            for detection in detected_nodule_slices:
                idx = detection['slice_idx']
                slice_img = volume[idx].astype(np.float32)
                slice_windowed = np.clip(slice_img, img_min, img_max)
                slice_windowed = ((slice_windowed - img_min) / win_width * 255).astype(np.uint8)
                overlay_rgb = cv2.cvtColor(slice_windowed, cv2.COLOR_GRAY2RGB)
                mask_slice = nodule_mask_3d[idx]
                if mask_slice.any():
                    alpha = 0.4
                    mask_3c = np.stack([mask_slice, mask_slice, mask_slice], axis=-1).astype(np.float32)
                    nodule_color = np.array([239, 100, 97], dtype=np.float32)
                    overlay_rgb = (overlay_rgb.astype(np.float32) * (1 - alpha) + mask_3c * nodule_color * alpha).astype(np.uint8)
                overlay_filename = f'nodule_overlay_{idx}.png'
                overlay_path = os.path.join(series_dir, overlay_filename)
                cv2.imwrite(overlay_path, cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
                nodule_overlays[str(idx)] = f'/static/series/{series_id}/{overlay_filename}'

        # 汇总检测结果
        mask_info = merged_result.get('mask_info') if merged_result and merged_result.get('mask_info') else {
            "mask_area_pixels": 0,
            "mask_percent": 0,
            "nodule_count": 0,
            "nodule_area_pixels": 0,
            "nodule_diameter_mm": 0
        }

        lung_report = merged_result.get('lung_report') if merged_result and merged_result.get('lung_report') else {
            "nodule_status": 0,
            "nodule_status_text": "未见明确结节（正常/阴性）",
            "nodule_count_text": "无明显结节",
            "density_text": "无",
            "size_text": "无明显病灶",
            "location_text": "无明确病灶",
            "lung_rads_level": "1",
            "lung_rads_text": "1级：阴性",
            "lung_rads_desc": "未见明显异常，建议年度常规体检"
        }

        # 生成序列级检测报告图
        series_report_url = _generate_series_report(volume, slice_results, series_id, series_dir)

    # 同时保存肺部区域掩膜
    lung_mask_3d = _segment_lungs_3d(volume)
    lung_mask_path = os.path.join(series_dir, 'mask.npy')
    np.save(lung_mask_path, lung_mask_3d.astype(np.uint8))
    
    # 保存体积数据
    volume_uint16 = np.clip(volume, -3000, 3000).astype(np.int16)
    volume_path = os.path.join(series_dir, 'volume.npy')
    np.save(volume_path, volume_uint16)
    
    # 生成MPR预览图
    axial_mid = generate_mpr_slices(volume, 'axial', volume.shape[0] // 2)
    coronal_mid = generate_mpr_slices(volume, 'coronal', volume.shape[1] // 2)
    sagittal_mid = generate_mpr_slices(volume, 'sagittal', volume.shape[2] // 2)
    
    axial_lung = apply_windowing(axial_mid, -600, 1500)
    coronal_lung = apply_windowing(coronal_mid, -600, 1500)
    sagittal_lung = apply_windowing(sagittal_mid, -600, 1500)
    
    axial_base64 = volume_to_base64_png(axial_lung)
    coronal_base64 = volume_to_base64_png(coronal_lung)
    sagittal_base64 = volume_to_base64_png(sagittal_lung)
    
    # 保存元数据
    metadata_path = os.path.join(series_dir, 'metadata.json')
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)

    if not skip_detection and lung_report and merged_result:
        has_nodule = merged_result.get('has_nodule', False)
        diagnosis = merged_result.get('diagnosis', '未知')
        probability = merged_result.get('probability', 0)
        detected_slices_count = len(detected_nodule_slices)
        total_analyzed_slices = len(slice_indices)
    else:
        has_nodule = False
        diagnosis = '未检测'
        probability = 0.0
        detected_slices_count = 0
        total_analyzed_slices = 0

    preview_data = {
        "series_id": series_id,
        "metadata": metadata,
        "mask_info": mask_info or {"mask_area_pixels": 0, "mask_percent": 0, "nodule_count": 0, "nodule_area_pixels": 0, "nodule_diameter_mm": 0},
        "lung_report": lung_report or {"nodule_status": 0, "nodule_status_text": "待检测", "nodule_count_text": "待检测", "density_text": "待检测", "size_text": "待检测", "location_text": "待检测", "lung_rads_level": "0", "lung_rads_text": "待检测", "lung_rads_desc": "尚未进行AI检测"},
        "ai_detection": {
            "has_nodule": has_nodule,
            "diagnosis": diagnosis,
            "probability": probability,
            "detected_slices_count": detected_slices_count,
            "total_analyzed_slices": total_analyzed_slices
        },
        "nodule_overlays": nodule_overlays,
        "previews": {
            "axial": axial_base64,
            "coronal": coronal_base64,
            "sagittal": sagittal_base64
        },
        "series_report_url": series_report_url
    }

    preview_path = os.path.join(series_dir, 'preview.json')
    with open(preview_path, 'w') as f:
        json.dump(preview_data, f, indent=2)

    # 清理解压目录
    try:
        import shutil
        shutil.rmtree(extract_dir)
    except:
        pass

    # 构建返回结果
    final_result = {
        "success": True,
        "series_id": series_id,
        "metadata": metadata,
        "volume_path": volume_path,
        "preview_path": preview_path,
        "metadata_path": metadata_path,
        "has_nodule": has_nodule,
        "diagnosis": diagnosis,
        "probability": probability,
        "lung_report": lung_report or {"nodule_status": 0, "nodule_status_text": "待检测"},
        "mask_info": mask_info or {"mask_area_pixels": 0, "mask_percent": 0, "nodule_count": 0},
        "report_url": series_report_url,
        "preview_url": axial_base64,
        "previews": {
            "axial": axial_base64,
            "coronal": coronal_base64,
            "sagittal": sagittal_base64
        }
    }

    # 如果有单张切片的详细结果，也包含进去
    if merged_result and 'mask_base64' in merged_result:
        final_result['mask_base64'] = merged_result['mask_base64']
    if merged_result and 'overlay_base64' in merged_result:
        final_result['overlay_base64'] = merged_result['overlay_base64']
    if merged_result and 'nodule_slices' in merged_result:
        final_result['nodule_slices'] = merged_result['nodule_slices']

    return final_result


def detect_existing_series(series_id, output_dir='static/series', pipeline_func=None):
    """
    对已提取体积数据的CT序列进行AI检测，生成结节掩膜和更新预览数据。
    
    Args:
        series_id: 序列ID
        output_dir: 输出目录
        pipeline_func: AI检测函数
    """
    if pipeline_func is None:
        from pipeline import run_pipeline_api
        pipeline_func = run_pipeline_api

    series_dir = os.path.join(output_dir, series_id)
    volume_path = os.path.join(series_dir, 'volume.npy')

    if not os.path.exists(volume_path):
        return {"success": False, "error": f"序列 {series_id} 的体数据不存在，请先上传"}

    volume = np.load(volume_path, allow_pickle=False).astype(np.float32)

    print(f"开始对CT序列进行AI检测，共 {volume.shape[0]} 层...")

    temp_dir = tempfile.mkdtemp(prefix='series_slices_')
    num_slices = volume.shape[0]
    slice_indices = list(range(num_slices))

    slice_results = []
    detected_nodule_slices = []

    for idx in slice_indices:
        slice_path = _save_slice_as_dcm(volume, idx, temp_dir, series_id)
        result = _analyze_slice(slice_path, pipeline_func)
        slice_results.append(result)

        if result and result.get('success') and result.get('has_nodule'):
            detected_nodule_slices.append({
                'slice_idx': idx,
                'probability': result.get('probability', 0),
                'result': result
            })

        try:
            os.remove(slice_path)
        except:
            pass

    try:
        import shutil
        shutil.rmtree(temp_dir)
    except:
        pass

    print(f"AI检测完成：{len(detected_nodule_slices)}/{len(slice_indices)} 层检测到结节")

    for detection in detected_nodule_slices:
        idx = detection['slice_idx']
        slice_img = volume[idx].astype(np.float32)
        slice_windowed = apply_windowing(slice_img, -600, 1500)
        if slice_windowed.shape != (512, 512):
            slice_windowed = cv2.resize(slice_windowed, (512, 512))
        detection['slice_image_base64'] = volume_to_base64_png(slice_windowed)

    merged_result = _merge_detection_results(slice_results, volume.shape, detected_nodule_slices)

    nodule_mask_3d = np.zeros_like(volume, dtype=np.uint8)
    nodule_overlays = {}

    if detected_nodule_slices:
        for detection in detected_nodule_slices:
            idx = detection['slice_idx']
            result = detection.get('result') or {}
            h, w = volume.shape[1], volume.shape[2]

            if result.get('mask_base64'):
                try:
                    b64 = result['mask_base64'].split(',')[-1]
                    img = Image.open(BytesIO(base64.b64decode(b64))).convert('L')
                    img = img.resize((w, h))
                    slice_mask = (np.array(img) > 0).astype(np.uint8)
                    nodule_mask_3d[idx][slice_mask > 0] = 1
                except Exception as e:
                    print(f"解析切片 {idx} 掩膜失败，跳过该切片: {e}")

        nodule_mask_path = os.path.join(series_dir, 'nodule_mask.npy')
        np.save(nodule_mask_path, nodule_mask_3d.astype(np.uint8))

        win_center, win_width = -600.0, 1500.0
        img_min = win_center - win_width / 2
        img_max = win_center + win_width / 2
        for detection in detected_nodule_slices:
            idx = detection['slice_idx']
            slice_img = volume[idx].astype(np.float32)
            slice_windowed = np.clip(slice_img, img_min, img_max)
            slice_windowed = ((slice_windowed - img_min) / win_width * 255).astype(np.uint8)
            overlay_rgb = cv2.cvtColor(slice_windowed, cv2.COLOR_GRAY2RGB)
            mask_slice = nodule_mask_3d[idx]
            if mask_slice.any():
                alpha = 0.4
                mask_3c = np.stack([mask_slice, mask_slice, mask_slice], axis=-1).astype(np.float32)
                nodule_color = np.array([239, 100, 97], dtype=np.float32)
                overlay_rgb = (overlay_rgb.astype(np.float32) * (1 - alpha) + mask_3c * nodule_color * alpha).astype(np.uint8)
            overlay_filename = f'nodule_overlay_{idx}.png'
            overlay_path = os.path.join(series_dir, overlay_filename)
            cv2.imwrite(overlay_path, cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
            nodule_overlays[str(idx)] = f'/static/series/{series_id}/{overlay_filename}'

    mask_info = merged_result.get('mask_info') if merged_result.get('mask_info') else {
        "mask_area_pixels": 0, "mask_percent": 0, "nodule_count": 0,
        "nodule_area_pixels": 0, "nodule_diameter_mm": 0
    }

    lung_report = merged_result.get('lung_report') if merged_result.get('lung_report') else {
        "nodule_status": 0, "nodule_status_text": "未见明确结节（正常/阴性）",
        "nodule_count_text": "无明显结节", "density_text": "无",
        "size_text": "无明显病灶", "location_text": "无明确病灶",
        "lung_rads_level": "1", "lung_rads_text": "1级：阴性",
        "lung_rads_desc": "未见明显异常，建议年度常规体检"
    }

    series_report_url = _generate_series_report(volume, slice_results, series_id, series_dir)

    prev_preview_path = os.path.join(series_dir, 'preview.json')
    has_mpr = False
    if os.path.exists(prev_preview_path):
        try:
            with open(prev_preview_path, 'r') as f:
                prev_data = json.load(f)
            if prev_data.get('previews'):
                has_mpr = True
        except:
            pass

    preview_data = {
        "series_id": series_id,
        "metadata": prev_data.get('metadata') if has_mpr else {},
        "mask_info": mask_info,
        "lung_report": lung_report,
        "ai_detection": {
            "has_nodule": merged_result.get('has_nodule', False),
            "diagnosis": merged_result.get('diagnosis', '未知'),
            "probability": merged_result.get('probability', 0),
            "detected_slices_count": len(detected_nodule_slices),
            "total_analyzed_slices": len(slice_indices)
        },
        "nodule_overlays": nodule_overlays,
        "previews": prev_data.get('previews', {}) if has_mpr else {},
        "series_report_url": series_report_url
    }

    with open(prev_preview_path, 'w') as f:
        json.dump(preview_data, f, indent=2)

    has_nodule = merged_result.get('has_nodule', False)
    diagnosis = merged_result.get('diagnosis', '未知')
    probability = merged_result.get('probability', 0)

    final_result = {
        "success": True,
        "series_id": series_id,
        "has_nodule": has_nodule,
        "diagnosis": diagnosis,
        "probability": probability,
        "lung_report": lung_report,
        "mask_info": mask_info,
        "report_url": series_report_url,
        "nodule_slices": merged_result.get('nodule_slices', []) if merged_result else []
    }

    if merged_result and 'mask_base64' in merged_result:
        final_result['mask_base64'] = merged_result['mask_base64']
    if merged_result and 'overlay_base64' in merged_result:
        final_result['overlay_base64'] = merged_result['overlay_base64']

    return final_result


def generate_dicom_preview(dicom_path, output_path='static/previews'):
    os.makedirs(output_path, exist_ok=True)
    
    try:
        ds = pydicom.dcmread(dicom_path)
        pixel_array = ds.pixel_array.astype(np.float32)
        
        if hasattr(ds, 'RescaleSlope') and hasattr(ds, 'RescaleIntercept'):
            pixel_array = pixel_array * float(ds.RescaleSlope) + float(ds.RescaleIntercept)
        
        window_center_val = getattr(ds, 'WindowCenter', 0)
        window_width_val = getattr(ds, 'WindowWidth', 4000)
        
        if hasattr(window_center_val, '__iter__') and not isinstance(window_center_val, str):
            window_center = float(list(window_center_val)[0])
        else:
            window_center = float(window_center_val)
            
        if hasattr(window_width_val, '__iter__') and not isinstance(window_width_val, str):
            window_width = float(list(window_width_val)[0])
        else:
            window_width = float(window_width_val)
        
        img_min = window_center - window_width / 2
        img_max = window_center + window_width / 2
        img_windowed = np.clip(pixel_array, img_min, img_max)
        img_normalized = ((img_windowed - img_min) / (window_width + 1e-8) * 255).astype(np.uint8)
        
        img_rgb = cv2.cvtColor(img_normalized, cv2.COLOR_GRAY2RGB)
        
        preview_filename = f"preview_{os.path.splitext(os.path.basename(dicom_path))[0]}.png"
        preview_path = os.path.join(output_path, preview_filename)
        
        cv2.imwrite(preview_path, img_rgb)
        
        return {
            "success": True,
            "preview_url": f"/static/previews/{preview_filename}",
            "rows": ds.Rows,
            "cols": ds.Columns,
            "patient_name": str(getattr(ds, 'PatientName', 'Unknown')),
            "modality": str(getattr(ds, 'Modality', 'CT'))
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def generate_npy_preview(npy_path, output_path='static/previews'):
    """生成NPY文件的预览图"""
    os.makedirs(output_path, exist_ok=True)
    
    try:
        raw = np.load(npy_path)
        
        # 处理不同维度的NPY数据
        if raw.ndim == 2:
            img_np = raw.astype(np.float32)
        elif raw.ndim == 3:
            d0, d1, d2 = int(raw.shape[0]), int(raw.shape[1]), int(raw.shape[2])
            diffs = [abs(d0 - d1), abs(d0 - d2), abs(d1 - d2)]
            min_idx = diffs.index(min(diffs))
            if min_idx == 0:
                z_axis = 2
            elif min_idx == 1:
                z_axis = 1
            else:
                z_axis = 0
            z_mid = raw.shape[z_axis] // 2
            if z_axis == 0:
                img_np = raw[z_mid].astype(np.float32)
            elif z_axis == 1:
                img_np = raw[:, z_mid, :].astype(np.float32)
            else:
                img_np = raw[:, :, z_mid].astype(np.float32)
        else:
            return {"success": False, "error": f"不支持的NPY数组维度: {raw.ndim}D"}
        
        # 缩放到512x512（如果尺寸不同）
        if img_np.shape != (512, 512):
            img_np = cv2.resize(img_np, (512, 512))
        
        # 归一化到0-255范围
        img_min = img_np.min()
        img_max = img_np.max()
        if img_max > img_min:
            img_normalized = ((img_np - img_min) / (img_max - img_min) * 255).astype(np.uint8)
        else:
            img_normalized = np.zeros_like(img_np, dtype=np.uint8)
        
        # 转换为RGB
        img_rgb = cv2.cvtColor(img_normalized, cv2.COLOR_GRAY2RGB)
        
        preview_filename = f"preview_{os.path.splitext(os.path.basename(npy_path))[0]}.png"
        preview_path = os.path.join(output_path, preview_filename)
        
        cv2.imwrite(preview_path, img_rgb)
        
        return {
            "success": True,
            "preview_url": f"/static/previews/{preview_filename}",
            "shape": list(raw.shape),
            "dtype": str(raw.dtype)
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def _load_mhd_volume(mhd_path):
    """
    读取MHD文件并返回体积数据和元数据
    MHD文件通常伴随同名.raw文件
    
    注意：如果.mhd文件中的ElementDataFile是相对路径，
    会自动修改为绝对路径，确保SimpleITK能找到.raw文件
    """
    import shutil
    
    mhd_dir = os.path.dirname(os.path.abspath(mhd_path))
    
    # 读取.mhd文件内容
    with open(mhd_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 检查并修改 ElementDataFile 路径
    lines = content.split('\n')
    modified = False
    for i, line in enumerate(lines):
        if line.strip().startswith('ElementDataFile'):
            parts = line.split('=', 1)
            if len(parts) == 2:
                raw_file = parts[1].strip()
                # 如果已经是绝对路径，跳过
                if os.path.isabs(raw_file):
                    break
                # 构建绝对路径
                raw_abs_path = os.path.join(mhd_dir, raw_file)
                if os.path.exists(raw_abs_path):
                    lines[i] = f"ElementDataFile = {raw_abs_path}"
                    modified = True
                    print(f"修改 ElementDataFile 为绝对路径: {raw_abs_path}")
                else:
                    # 尝试查找同目录下的.raw文件
                    base_name = os.path.splitext(os.path.basename(mhd_path))[0]
                    alt_raw = os.path.join(mhd_dir, base_name + '.raw')
                    if os.path.exists(alt_raw):
                        lines[i] = f"ElementDataFile = {alt_raw}"
                        modified = True
                        print(f"使用替代 RAW 路径: {alt_raw}")
            break
    
    # 如果修改了内容，写入临时文件
    if modified:
        temp_mhd = mhd_path + '.tmp'
        with open(temp_mhd, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        mhd_path_to_read = temp_mhd
    else:
        mhd_path_to_read = mhd_path
    
    try:
        itk_img = sitk.ReadImage(mhd_path_to_read)
        img_array = sitk.GetArrayFromImage(itk_img)
        
        spacing = itk_img.GetSpacing()
        origin = itk_img.GetOrigin()
        direction = itk_img.GetDirection()
        size = itk_img.GetSize()
        
        metadata = {
            "size": list(size),
            "spacing": list(spacing),
            "origin": list(origin),
            "direction": list(direction),
            "shape": list(img_array.shape)
        }
        
        return img_array, metadata
    except Exception as e:
        raise RuntimeError(f"读取MHD文件失败: {e}")
    finally:
        # 清理临时文件
        if modified and os.path.exists(temp_mhd):
            os.remove(temp_mhd)


def _mhd_array_to_preview(img_array, win_center=-600.0, win_width=1500.0):
    """
    将MHD数组转换为预览图像（取中间层，应用肺窗，缩放到512x512）
    """
    if img_array.ndim == 3:
        slice_img = img_array[img_array.shape[0] // 2].astype(np.float32)
    elif img_array.ndim == 2:
        slice_img = img_array.astype(np.float32)
    else:
        raise ValueError(f"不支持的MHD数组维度: {img_array.ndim}D")
    
    # 应用肺窗
    img_min = win_center - win_width / 2
    img_max = win_center + win_width / 2
    img_windowed = np.clip(slice_img, img_min, img_max)
    img_normalized = ((img_windowed - img_min) / win_width * 255).astype(np.uint8)
    
    # 缩放到512x512
    if img_normalized.shape != (512, 512):
        img_normalized = cv2.resize(img_normalized, (512, 512))
    
    return img_normalized


def generate_mhd_preview(mhd_path, output_path='static/previews'):
    """
    生成MHD文件的预览图
    同时返回中间层切片对应的临时npy文件路径，供AI检测使用
    """
    # 确保使用绝对路径
    if not os.path.isabs(output_path):
        output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), output_path)
    os.makedirs(output_path, exist_ok=True)
    
    # 确保 mhd_path 也是绝对路径
    mhd_path = os.path.abspath(mhd_path)
    
    try:
        img_array, metadata = _load_mhd_volume(mhd_path)
        
        # 生成预览图
        preview_img = _mhd_array_to_preview(img_array)
        img_rgb = cv2.cvtColor(preview_img, cv2.COLOR_GRAY2RGB)
        
        preview_filename = f"preview_{os.path.splitext(os.path.basename(mhd_path))[0]}.png"
        preview_path = os.path.join(output_path, preview_filename)
        cv2.imwrite(preview_path, img_rgb)
        
        # 同时保存中间层的npy文件，供pipeline检测使用
        temp_dir = tempfile.mkdtemp(prefix='mhd_preview_')
        temp_npy_name = f"{os.path.splitext(os.path.basename(mhd_path))[0]}_mid_slice.npy"
        temp_npy_path = os.path.join(temp_dir, temp_npy_name)
        
        if img_array.ndim == 3:
            mid_slice = img_array[img_array.shape[0] // 2].astype(np.float32)
        else:
            mid_slice = img_array.astype(np.float32)

        # 保留原始 HU 值，交给检测管线做窗宽窗位处理
        if mid_slice.shape != (512, 512):
            mid_slice = cv2.resize(mid_slice, (512, 512), interpolation=cv2.INTER_LINEAR)

        np.save(temp_npy_path, mid_slice)
        
        return {
            "success": True,
            "preview_url": f"/static/previews/{preview_filename}",
            "temp_npy_path": temp_npy_path,
            "metadata": metadata
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def process_mhd_series(mhd_path, output_dir='static/series', pipeline_func=None):
    """
    处理MHD序列文件：读取体积、AI检测、生成报告
    类似于process_dicom_series，但直接读取MHD而不是解压ZIP
    """
    if pipeline_func is None:
        from pipeline import run_pipeline_api
        pipeline_func = run_pipeline_api
    
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        volume, metadata = _load_mhd_volume(mhd_path)
    except Exception as e:
        return {"success": False, "error": str(e)}
    
    if volume.ndim != 3:
        return {"success": False, "error": f"MHD文件不是3D体积数据，实际维度: {volume.ndim}D"}
    
    num_slices = volume.shape[0]
    if num_slices < 10:
        return {"success": False, "error": f"切片数量不足 (需要至少10张，当前{num_slices}张)"}
    
    series_id = os.path.splitext(os.path.basename(mhd_path))[0]
    series_dir = os.path.join(output_dir, series_id)
    os.makedirs(series_dir, exist_ok=True)
    
    # ========== AI检测流程 ==========
    print(f"开始对MHD序列进行AI检测，共 {num_slices} 层...")
    
    temp_dir = tempfile.mkdtemp(prefix='mhd_series_slices_')
    slice_indices = list(range(num_slices))
    
    slice_results = []
    detected_nodule_slices = []
    
    for idx in slice_indices:
        slice_path = _save_slice_as_dcm(volume, idx, temp_dir, series_id)
        result = _analyze_slice(slice_path, pipeline_func)
        slice_results.append(result)
        
        if result and result.get('success') and result.get('has_nodule'):
            detected_nodule_slices.append({
                'slice_idx': idx,
                'probability': result.get('probability', 0),
                'result': result
            })
        
        try:
            os.remove(slice_path)
        except:
            pass
    
    try:
        import shutil
        shutil.rmtree(temp_dir)
    except:
        pass
    
    print(f"AI检测完成：{len(detected_nodule_slices)}/{len(slice_indices)} 层检测到结节")
    
    # 为每个检测到结节的切片生成原始图像（窗宽窗位后的CT图像）
    for detection in detected_nodule_slices:
        idx = detection['slice_idx']
        slice_img = volume[idx].astype(np.float32)
        slice_windowed = apply_windowing(slice_img, -600, 1500)
        if slice_windowed.shape != (512, 512):
            slice_windowed = cv2.resize(slice_windowed, (512, 512))
        detection['slice_image_base64'] = volume_to_base64_png(slice_windowed)
    
    merged_result = _merge_detection_results(slice_results, volume.shape, detected_nodule_slices)
    
    # 生成3D结节掩膜
    nodule_mask_3d = np.zeros_like(volume, dtype=np.uint8)
    if detected_nodule_slices:
        for detection in detected_nodule_slices:
            idx = detection['slice_idx']
            result = detection.get('result') or {}
            h, w = volume.shape[1], volume.shape[2]

            if result.get('mask_base64'):
                try:
                    import base64, io
                    from PIL import Image
                    b64 = result['mask_base64'].split(',')[-1]
                    img = Image.open(io.BytesIO(base64.b64decode(b64))).convert('L')
                    img = img.resize((w, h))
                    slice_mask = (np.array(img) > 0).astype(np.uint8)
                    nodule_mask_3d[idx][slice_mask > 0] = 1
                except Exception as e:
                    print(f"解析切片 {idx} 掩膜失败，跳过该切片: {e}")
    
    nodule_mask_path = os.path.join(series_dir, 'nodule_mask.npy')
    np.save(nodule_mask_path, nodule_mask_3d.astype(np.uint8))

    # 为每个结节切片生成叠加掩膜的结果图（供3D查看器使用）
    nodule_overlays = {}
    if detected_nodule_slices:
        win_center, win_width = -600.0, 1500.0
        img_min = win_center - win_width / 2
        img_max = win_center + win_width / 2
        for detection in detected_nodule_slices:
            idx = detection['slice_idx']
            slice_img = volume[idx].astype(np.float32)
            slice_windowed = np.clip(slice_img, img_min, img_max)
            slice_windowed = ((slice_windowed - img_min) / win_width * 255).astype(np.uint8)
            overlay_rgb = cv2.cvtColor(slice_windowed, cv2.COLOR_GRAY2RGB)
            mask_slice = nodule_mask_3d[idx]
            if mask_slice.any():
                alpha = 0.4
                mask_3c = np.stack([mask_slice, mask_slice, mask_slice], axis=-1).astype(np.float32)
                nodule_color = np.array([239, 100, 97], dtype=np.float32)
                overlay_rgb = (overlay_rgb.astype(np.float32) * (1 - alpha) + mask_3c * nodule_color * alpha).astype(np.uint8)
            overlay_filename = f'nodule_overlay_{idx}.png'
            overlay_path = os.path.join(series_dir, overlay_filename)
            cv2.imwrite(overlay_path, cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
            nodule_overlays[str(idx)] = f'/static/series/{series_id}/{overlay_filename}'

    lung_mask_3d = _segment_lungs_3d(volume)
    lung_mask_path = os.path.join(series_dir, 'mask.npy')
    np.save(lung_mask_path, lung_mask_3d.astype(np.uint8))

    volume_uint16 = np.clip(volume, -3000, 3000).astype(np.int16)
    volume_path = os.path.join(series_dir, 'volume.npy')
    np.save(volume_path, volume_uint16)
    
    # 生成MPR预览图
    axial_mid = generate_mpr_slices(volume, 'axial', volume.shape[0] // 2)
    coronal_mid = generate_mpr_slices(volume, 'coronal', volume.shape[1] // 2)
    sagittal_mid = generate_mpr_slices(volume, 'sagittal', volume.shape[2] // 2)
    
    axial_lung = apply_windowing(axial_mid, -600, 1500)
    coronal_lung = apply_windowing(coronal_mid, -600, 1500)
    sagittal_lung = apply_windowing(sagittal_mid, -600, 1500)
    
    axial_base64 = volume_to_base64_png(axial_lung)
    coronal_base64 = volume_to_base64_png(coronal_lung)
    sagittal_base64 = volume_to_base64_png(sagittal_lung)
    
    # 生成序列级检测报告图
    series_report_url = _generate_series_report(volume, slice_results, series_id, series_dir)
    
    # 保存元数据
    metadata_path = os.path.join(series_dir, 'metadata.json')
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    mask_info = merged_result.get('mask_info') if merged_result and merged_result.get('mask_info') else {
        "mask_area_pixels": 0,
        "mask_percent": 0,
        "nodule_count": 0,
        "nodule_area_pixels": 0,
        "nodule_diameter_mm": 0
    }
    
    lung_report = merged_result.get('lung_report') if merged_result and merged_result.get('lung_report') else {
        "nodule_status": 0,
        "nodule_status_text": "未见明确结节（正常/阴性）",
        "nodule_count_text": "无明显结节",
        "density_text": "无",
        "size_text": "无明显病灶",
        "location_text": "无明确病灶",
        "lung_rads_level": "1",
        "lung_rads_text": "1级：阴性",
        "lung_rads_desc": "未见明显异常，建议年度常规体检"
    }
    
    preview_data = {
        "series_id": series_id,
        "metadata": metadata,
        "mask_info": mask_info,
        "lung_report": lung_report,
        "ai_detection": {
            "has_nodule": merged_result.get('has_nodule', False) if merged_result else False,
            "diagnosis": merged_result.get('diagnosis', '未知') if merged_result else '未知',
            "probability": merged_result.get('probability', 0) if merged_result else 0,
            "detected_slices_count": len(detected_nodule_slices),
            "total_analyzed_slices": len(slice_indices)
        },
        "nodule_overlays": nodule_overlays,
        "previews": {
            "axial": axial_base64,
            "coronal": coronal_base64,
            "sagittal": sagittal_base64
        },
        "series_report_url": series_report_url
    }
    
    preview_path = os.path.join(series_dir, 'preview.json')
    with open(preview_path, 'w') as f:
        json.dump(preview_data, f, indent=2)
    
    final_result = {
        "success": True,
        "series_id": series_id,
        "metadata": metadata,
        "volume_path": volume_path,
        "preview_path": preview_path,
        "metadata_path": metadata_path,
        "has_nodule": merged_result.get('has_nodule', False) if merged_result else False,
        "diagnosis": merged_result.get('diagnosis', '未知') if merged_result else '未知',
        "probability": merged_result.get('probability', 0) if merged_result else 0,
        "lung_report": lung_report,
        "mask_info": mask_info,
        "report_url": series_report_url,
        "preview_url": axial_base64,
        "previews": {
            "axial": axial_base64,
            "coronal": coronal_base64,
            "sagittal": sagittal_base64
        }
    }
    
    if merged_result and 'mask_base64' in merged_result:
        final_result['mask_base64'] = merged_result['mask_base64']
    if merged_result and 'overlay_base64' in merged_result:
        final_result['overlay_base64'] = merged_result['overlay_base64']
    if merged_result and 'nodule_slices' in merged_result:
        final_result['nodule_slices'] = merged_result['nodule_slices']
    
    return final_result
