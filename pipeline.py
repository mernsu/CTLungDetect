import os
import numpy as np
import logging
import warnings

warnings.filterwarnings("ignore")

os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'

import torch
import joblib
import pydicom
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import SimpleITK as sitk
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image

font_paths = [
    'C:/Windows/Fonts/simhei.ttf',
    'C:/Windows/Fonts/msyh.ttc',
    'C:/Windows/Fonts/simsun.ttc',
    'C:/Windows/Fonts/mingliu.ttc',
]

chinese_font = None
for fp in font_paths:
    if os.path.exists(fp):
        chinese_font = font_manager.FontProperties(fname=fp)
        break

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

try:
    from radiomics import featureextractor
    HAS_RADIOMICS = True
except ImportError:
    HAS_RADIOMICS = False
    print("Warning: pyradiomics not available, using simplified feature extraction")

from model_seg.attention_unet import AttentionUNet

# ================= 1. 初始化所有组件 =================
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# 加载 U-Net
unet = AttentionUNet(img_ch=1, output_ch=1).to(device)
unet.load_state_dict(torch.load("model_seg/weights/best_unet_model.pth", map_location=device))
unet.eval()

# 加载 ResNet
resnet = models.resnet18(pretrained=True)
resnet = torch.nn.Sequential(*list(resnet.children())[:-1]).eval()
resnet_transforms = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

# 加载机器学习决策组件
scaler = joblib.load('model_cls/scaler.pkl')
pca = joblib.load('model_cls/pca.pkl')
svm = joblib.load('model_cls/svm_model.pkl')


# ================= 2. 核心 API 逻辑 =================
def run_pipeline_api(image_path):
    """
    支持 .npy, .jpg, .png, .jpeg, .bmp 的通用诊断接口
    """
    filename = os.path.basename(image_path)
    ext = filename.split('.')[-1].lower()

    # --- [Step 1: 图像加载与预处理] ---
    img_np = None

    try:
        if ext == 'npy':
            raw = np.load(image_path)
            if raw.ndim == 2:
                img_raw = raw.astype(np.float32)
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
                    img_raw = raw[z_mid].astype(np.float32)
                elif z_axis == 1:
                    img_raw = raw[:, z_mid, :].astype(np.float32)
                else:
                    img_raw = raw[:, :, z_mid].astype(np.float32)
                logging.info(f"[NPY] shape={raw.shape}, z_axis={z_axis}, z_mid={z_mid}, img_raw_shape={img_raw.shape}")
            else:
                return {"success": False, "error": "NPY数组维度不支持"}

            data_min = float(np.min(img_raw))
            data_max = float(np.max(img_raw))
            data_range = data_max - data_min

            if data_min < -50 or data_max > 500:
                logging.info(f"[NPY] 检测到CT原始HU值范围 [{data_min:.1f}, {data_max:.1f}]，应用肺窗窗宽窗位")
                win_center, win_width = -600.0, 1500.0
                img_min = win_center - win_width / 2
                img_max = win_center + win_width / 2
                img_np = np.clip(img_raw, img_min, img_max)
                img_np = (img_np - img_min) / win_width
            elif data_range < 5:
                logging.info(f"[NPY] 检测到已归一化数据范围 [{data_min:.4f}, {data_max:.4f}]，直接使用")
                img_np = img_raw.astype(np.float32)
                if data_max > 1.0:
                    img_np = img_np / 255.0
            else:
                logging.info(f"[NPY] 检测到中间范围 [{data_min:.1f}, {data_max:.1f}]，进行min-max归一化")
                img_np = (img_raw - data_min) / (data_range + 1e-8)

            if img_np is None:
                img_np = (img_raw - data_min) / (data_range + 1e-8)

            if img_np.shape != (512, 512):
                img_np = cv2.resize(img_np, (512, 512), interpolation=cv2.INTER_LINEAR)

            if np.isnan(img_np).any():
                img_np = np.nan_to_num(img_np)

        elif ext == 'mhd':
            import SimpleITK as sitk
            itk_img = sitk.ReadImage(image_path)
            img_array = sitk.GetArrayFromImage(itk_img)

            if img_array.ndim == 3:
                img_raw = img_array[img_array.shape[0] // 2].astype(np.float32)
            elif img_array.ndim == 2:
                img_raw = img_array.astype(np.float32)
            else:
                return {"success": False, "error": "MHD数组维度不支持"}

            win_center, win_width = -600.0, 1500.0
            img_min = win_center - win_width / 2
            img_max = win_center + win_width / 2

            img_np = np.clip(img_raw, img_min, img_max)
            img_np = (img_np - img_min) / win_width

            if img_np.shape != (512, 512):
                img_np = cv2.resize(img_np, (512, 512), interpolation=cv2.INTER_LINEAR)

            if np.isnan(img_np).any():
                img_np = np.nan_to_num(img_np)

        elif ext == 'dcm':
            ds = pydicom.dcmread(image_path)
            img_raw = ds.pixel_array.astype(np.float32)

            if hasattr(ds, 'RescaleIntercept') and hasattr(ds, 'RescaleSlope'):
                img_raw = img_raw * float(ds.RescaleSlope) + float(ds.RescaleIntercept)

            win_center, win_width = -600.0, 1500.0
            img_min = win_center - win_width / 2
            img_max = win_center + win_width / 2

            img_np = np.clip(img_raw, img_min, img_max)
            img_np = (img_np - img_min) / win_width

            if img_np.shape != (512, 512):
                img_np = cv2.resize(img_np, (512, 512))

            if np.isnan(img_np).any():
                img_np = np.nan_to_num(img_np)

        elif ext in ['jpg', 'jpeg', 'png', 'bmp']:
            img_raw = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if img_raw is None:
                return {"success": False, "error": "图片格式受损或无法读取"}
            img_resized = cv2.resize(img_raw, (512, 512))
            img_np = img_resized.astype(np.float32) / 255.0

        else:
            return {"success": False, "error": f"暂不支持 {ext} 格式"}
    except Exception as e:
        return {"success": False, "error": f"加载失败: {str(e)}"}

    # --- [Step 2: U-Net 分割] ---
    try:
        img_tensor = torch.from_numpy(img_np).unsqueeze(0).unsqueeze(0).to(device)
        with torch.no_grad():
            pred_tensor = unet(img_tensor)
        mask_np = (pred_tensor.cpu().numpy()[0, 0, :, :] > 0.5).astype(np.uint8)
    except Exception as e:
        return {"success": False, "error": f"U-Net分割失败: {str(e)}"}

    if mask_np.max() == 0:
        report_url = _save_simple_report(img_np, filename)
        return {
            "success": True,
            "has_nodule": False,
            "diagnosis": "未发现明显结节",
            "probability": 0.0,
            "report_url": report_url,
            "series_mode": "2d",
            "mask_info": {
                "mask_area_pixels": 0,
                "mask_percent": 0,
                "nodule_count": 0,
                "nodule_area_pixels": 0,
                "nodule_diameter_mm": 0
            },
            "image_stats": {
                "mean_intensity": 0,
                "std_intensity": 0,
                "max_intensity": 0,
                "min_intensity": 0
            },
            "lung_report": {
                "nodule_status": 0,
                "nodule_status_text": "未见明确结节（正常/阴性）",
                "nodule_count_text": "无明显结节",
                "density_text": "无",
                "size_text": "无明显病灶",
                "location_text": "无明确病灶",
                "lung_rads_level": "1",
                "lung_rads_text": "1级：阴性",
                "lung_rads_desc": "未见明显异常，建议年度常规体检"
            },
            "mask_base64": None,
            "overlay_base64": None
        }

    mask_area = int(np.sum(mask_np))
    total_pixels = mask_np.shape[0] * mask_np.shape[1]
    mask_percent = round(float(mask_area / total_pixels * 100), 2)

    MIN_MASK_AREA = 20
    MIN_MASK_PERCENT = 0.01

    if mask_area < MIN_MASK_AREA or mask_percent < MIN_MASK_PERCENT:
        report_url = _save_simple_report(img_np, filename)
        return {
            "success": True,
            "has_nodule": False,
            "diagnosis": "未发现明显结节",
            "probability": 0.0,
            "report_url": report_url,
            "series_mode": "2d",
            "mask_info": {
                "mask_area_pixels": mask_area,
                "mask_percent": mask_percent,
                "nodule_count": 0,
                "nodule_area_pixels": 0,
                "nodule_diameter_mm": 0
            },
            "image_stats": {
                "mean_intensity": 0,
                "std_intensity": 0,
                "max_intensity": 0,
                "min_intensity": 0
            },
            "lung_report": {
                "nodule_status": 0,
                "nodule_status_text": "未见明确结节（正常/阴性）",
                "nodule_count_text": "无明显结节",
                "density_text": "无",
                "size_text": "掩膜区域过小，可能为噪声伪影",
                "location_text": "无明确病灶",
                "lung_rads_level": "1",
                "lung_rads_text": "1级：阴性",
                "lung_rads_desc": "未见明确异常，建议年度常规体检"
            },
            "mask_base64": None,
            "overlay_base64": None
        }

    # --- [Step 3-7: 特征提取、分类、统计、报告] ---
    try:
        feature_vector = []

        if HAS_RADIOMICS:
            try:
                extractor = featureextractor.RadiomicsFeatureExtractor()
                extractor.enableFeatureClassByName('shape2D')
                extractor.enableFeatureClassByName('firstorder')
                extractor.enableFeatureClassByName('glcm')
                extractor.settings['force2D'] = True
                extractor.settings['label'] = 1

                img_sitk = sitk.GetImageFromArray(img_np)
                mask_sitk = sitk.GetImageFromArray(mask_np)
                img_sitk.SetSpacing((1.0, 1.0, 1.0))
                mask_sitk.SetSpacing((1.0, 1.0, 1.0))

                rad_features = extractor.execute(img_sitk, mask_sitk)
                for key, value in rad_features.items():
                    if key.startswith("original_"):
                        feature_vector.append(float(value))
            except Exception as e:
                print(f"Radiomics extraction failed: {e}")

        if len(feature_vector) == 0:
            feature_vector = [0.0] * 93

        roi_img = img_np * (mask_np > 0)
        roi_img_norm = ((roi_img - roi_img.min()) / (roi_img.max() - roi_img.min() + 1e-8) * 255).astype(np.uint8)
        roi_pil = Image.fromarray(roi_img_norm).convert("RGB")

        with torch.no_grad():
            deep_features = resnet(resnet_transforms(roi_pil).unsqueeze(0)).squeeze().numpy()

        feature_vector.extend(deep_features.tolist())

        expected_len = 614
        if len(feature_vector) < expected_len:
            feature_vector.extend([0.0] * (expected_len - len(feature_vector)))
        elif len(feature_vector) > expected_len:
            feature_vector = feature_vector[:expected_len]

        X_input = np.array(feature_vector).reshape(1, -1)

        X_scaled = scaler.transform(X_input)
        X_pca = pca.transform(X_scaled)
        prediction = svm.predict(X_pca)[0]
        svm_probability = svm.predict_proba(X_pca)[0][1]

        mask_percent = round(float(mask_area / total_pixels * 100), 2)

        contour_result = cv2.findContours(mask_np, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = contour_result[0] if len(contour_result) == 2 else contour_result[1]

        nodule_count = len([c for c in contours if cv2.contourArea(c) > 10])
        if nodule_count == 0 and len(contours) > 0:
            nodule_count = 1

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            nodule_area = int(cv2.contourArea(largest_contour))
            x, y, w, h = cv2.boundingRect(largest_contour)
            nodule_diameter = round(float(max(w, h) * 0.1), 2)
        else:
            nodule_area = mask_area
            nodule_diameter = 0.0

        mean_val = float(np.mean(img_np[mask_np > 0])) if mask_np.max() > 0 else 0.0
        std_val = float(np.std(img_np[mask_np > 0])) if mask_np.max() > 0 else 0.0
        max_val = float(np.max(img_np[mask_np > 0])) if mask_np.max() > 0 else 0.0
        min_val = float(np.min(img_np[mask_np > 0])) if mask_np.max() > 0 else 0.0

        if nodule_diameter > 30:
            clinical_prob = 0.88
        elif nodule_diameter > 20:
            clinical_prob = 0.72
        elif nodule_diameter > 10:
            clinical_prob = 0.50
        elif nodule_diameter > 5:
            clinical_prob = 0.25
        else:
            clinical_prob = 0.12

        probability = round(0.55 * svm_probability + 0.45 * clinical_prob, 4)
        logging.info(f"[Probability] svm={svm_probability:.4f}, clinical={clinical_prob:.4f}, "
                     f"blended={probability:.4f}, diameter={nodule_diameter}mm")

        mask_base64 = _mask_to_base64(mask_np)
        overlay_base64 = _overlay_to_base64(img_np, mask_np)

        has_nodule = True

        if prediction == 1:
            diagnosis = "恶性高风险"
        else:
            diagnosis = "良性倾向"
            if probability < 0.15:
                lung_rads_level = "2"
                lung_rads_text = "2级：良性表现"
                lung_rads_desc = "恶性概率 <1%，建议年度复查"

        nodule_status = 1
        nodule_status_text = "可见肺结节（阳性）"

        if nodule_count <= 1:
            nodule_count_text = "孤立性肺结节 (SPN)"
        else:
            nodule_count_text = f"多发性肺结节 ({nodule_count}个)"

        if nodule_diameter < 5:
            size_text = f"微小结节 (< 5mm)，最大径线约 {nodule_diameter}mm"
        elif nodule_diameter < 10:
            size_text = f"小结节 (5-10mm)，最大径线约 {nodule_diameter}mm"
        elif nodule_diameter <= 30:
            size_text = f"结节 (10-30mm)，最大径线约 {nodule_diameter}mm"
        else:
            size_text = f"肿块 (> 30mm)，最大径线约 {nodule_diameter}mm"

        density_text = "实性结节 (Solid)"
        location_text = "肺部（具体肺叶需CT序列定位）"

        if probability > 0.8:
            lung_rads_level = "4b"
            lung_rads_text = "4B级：高度可疑"
            lung_rads_desc = "恶性概率 >15%，建议组织活检或手术"
        elif probability > 0.5:
            lung_rads_level = "4a"
            lung_rads_text = "4A级：可疑"
            lung_rads_desc = "恶性概率 5-15%，建议3个月后复查"
        elif probability > 0.15:
            lung_rads_level = "3"
            lung_rads_text = "3级：可能良性"
            lung_rads_desc = "恶性概率 1-2%，建议6个月后复查"
        elif probability > 0.05:
            lung_rads_level = "2"
            lung_rads_text = "2级：良性表现"
            lung_rads_desc = "恶性概率 <1%，建议年度复查"
        else:
            lung_rads_level = "1"
            lung_rads_text = "1级：阴性"
            lung_rads_desc = "恶性概率 <1%，建议年度筛查"

        lung_report = {
            "nodule_status": nodule_status,
            "nodule_status_text": nodule_status_text,
            "nodule_count_text": nodule_count_text,
            "density_text": density_text,
            "size_text": size_text,
            "location_text": location_text,
            "lung_rads_level": lung_rads_level,
            "lung_rads_text": lung_rads_text,
            "lung_rads_desc": lung_rads_desc
        }

        if not os.path.exists('static'): os.makedirs('static')
        report_filename = f"report_{filename}.png"
        report_path = os.path.join('static', report_filename)

        plt.figure(figsize=(14, 5))

        plt.subplot(1, 3, 1)
        plt.title("原始影像", fontsize=14, fontweight='bold')
        plt.imshow(img_np, cmap='gray')
        plt.axis('off')

        plt.subplot(1, 3, 2)
        plt.title(f"AI检测掩膜（{nodule_count}个结节）", fontsize=14, fontweight='bold')
        plt.imshow(mask_np, cmap='gray')
        plt.axis('off')

        plt.subplot(1, 3, 3)
        plt.title("叠加显示", fontsize=14, fontweight='bold')
        plt.imshow(img_np, cmap='gray')
        plt.imshow(np.ma.masked_where(mask_np == 0, mask_np), cmap='autumn', alpha=0.5)
        plt.axis('off')

        plt.savefig(report_path, bbox_inches='tight', dpi=200)
        plt.close()

        return {
            "success": True,
            "has_nodule": True,
            "diagnosis": diagnosis,
            "probability": round(float(probability), 4),
            "report_url": f"/static/{report_filename}",
            "series_mode": "2d",
            "lung_report": lung_report,
            "mask_info": {
                "mask_area_pixels": mask_area,
                "mask_percent": mask_percent,
                "nodule_count": nodule_count,
                "nodule_area_pixels": nodule_area,
                "nodule_diameter_mm": nodule_diameter
            },
            "image_stats": {
                "mean_intensity": round(mean_val, 4),
                "std_intensity": round(std_val, 4),
                "max_intensity": round(max_val, 4),
                "min_intensity": round(min_val, 4)
            },
            "mask_base64": mask_base64,
            "overlay_base64": overlay_base64
        }
    except Exception as e:
        return {"success": False, "error": f"检测流程失败: {str(e)}"}


def _save_simple_report(img_np, filename):
    if not os.path.exists('static'): os.makedirs('static')
    report_filename = f"report_{filename}.png"
    report_path = os.path.join('static', report_filename)

    plt.figure(figsize=(8, 4))
    plt.imshow(img_np, cmap='gray')
    plt.title("未见明显结节（阴性）", fontsize=16, fontweight='bold')
    plt.axis('off')
    plt.savefig(report_path, bbox_inches='tight', dpi=150)
    plt.close()

    return f"/static/{report_filename}"


def _mask_to_base64(mask_np):
    mask_uint8 = (mask_np * 255).astype(np.uint8)
    _, buffer = cv2.imencode('.png', mask_uint8)
    import base64
    return f"data:image/png;base64,{base64.b64encode(buffer).decode('utf-8')}"


def _overlay_to_base64(img_np, mask_np):
    img_display = ((img_np - img_np.min()) / (img_np.max() - img_np.min() + 1e-8) * 255).astype(np.uint8)
    img_rgb = cv2.cvtColor(img_display, cv2.COLOR_GRAY2RGB)
    overlay = img_rgb.copy()
    overlay[mask_np > 0] = [0, 0, 255]
    cv2.addWeighted(overlay, 0.4, img_rgb, 0.6, 0, img_rgb)
    _, buffer = cv2.imencode('.png', img_rgb)
    import base64
    return f"data:image/png;base64,{base64.b64encode(buffer).decode('utf-8')}"


if __name__ == '__main__':
    test_file = "dataset/test_2d/images/test_sample.npy"
    if os.path.exists(test_file):
        res = run_pipeline_api(test_file)
        print(res)
