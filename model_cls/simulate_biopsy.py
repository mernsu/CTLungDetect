import os
import numpy as np
import cv2
import pandas as pd


def simulate_needle_biopsy(ct_slice, nodule_mask, needle_diameter=3):
    contours, _ = cv2.findContours(nodule_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None, None
        
    largest_contour = max(contours, key=cv2.contourArea)
    M = cv2.moments(largest_contour)
    if M["m00"] == 0:
        return None, None
        
    cX = int(M["m10"] / M["m00"])
    cY = int(M["m01"] / M["m00"])
    
    biopsy_mask = np.zeros_like(nodule_mask)
    
    start_y = 0
    end_y = ct_slice.shape[0]
    
    cv2.line(biopsy_mask, (cX, start_y), (cX, end_y), 1, needle_diameter)
    
    biopsy_sample_mask = np.logical_and(nodule_mask, biopsy_mask).astype(np.uint8)
    biopsy_sample = ct_slice * biopsy_sample_mask
    
    visualization = cv2.cvtColor(ct_slice, cv2.COLOR_GRAY2RGB)
    
    cv2.drawContours(visualization, [largest_contour], -1, (0, 255, 0), 2)
    
    cv2.line(visualization, (cX, start_y), (cX, end_y), (255, 0, 0), needle_diameter)
    
    visualization[biopsy_sample_mask > 0] = [255, 255, 0]
    
    cv2.circle(visualization, (cX, cY), 5, (0, 0, 255), -1)
    
    return biopsy_sample, visualization


def analyze_biopsy_sample(biopsy_sample, nodule_mask, ct_values_range=(-1000, 400)):
    nodule_values = biopsy_sample[biopsy_sample > 0]
    
    if len(nodule_values) == 0:
        return {
            "sample_quality": "poor",
            "tissue_density": "unknown",
            "calcification": "unknown",
            "malignancy_probability": 0.0,
            "confidence": "low"
        }
    
    mean_value = np.mean(nodule_values)
    std_value = np.std(nodule_values)
    min_value = np.min(nodule_values)
    max_value = np.max(nodule_values)
    
    sample_size = np.sum(biopsy_sample > 0)
    nodule_size = np.sum(nodule_mask > 0)
    sample_ratio = sample_size / nodule_size if nodule_size > 0 else 0
    
    if sample_ratio < 0.1:
        sample_quality = "poor"
        confidence = "low"
    elif sample_ratio < 0.3:
        sample_quality = "fair"
        confidence = "medium"
    else:
        sample_quality = "good"
        confidence = "high"
    
    if mean_value > -300:
        tissue_density = "solid"
    elif mean_value > -600:
        tissue_density = "part-solid"
    else:
        tissue_density = "ground glass"
    
    if np.any(nodule_values > 100):
        calcification = "present"
    else:
        calcification = "absent"
    
    if tissue_density == "solid":
        if calcification == "present":
            malignancy_prob = np.random.uniform(0.05, 0.2)
        else:
            malignancy_prob = np.random.uniform(0.3, 0.7)
    elif tissue_density == "part-solid":
        malignancy_prob = np.random.uniform(0.6, 0.85)
    else:
        malignancy_prob = np.random.uniform(0.2, 0.5)
    
    return {
        "sample_quality": sample_quality,
        "sample_size": sample_size,
        "sample_ratio": sample_ratio,
        "tissue_density": tissue_density,
        "calcification": calcification,
        "mean_ct_value": mean_value,
        "std_ct_value": std_value,
        "min_ct_value": min_value,
        "max_ct_value": max_value,
        "malignancy_probability": round(malignancy_prob, 4),
        "confidence": confidence
    }


def generate_biopsy_report(biopsy_results, patient_id, nodule_id):
    report = f"""# 肺结节活检模拟报告

## 患者信息
- 患者ID: {patient_id}
- 结节ID: {nodule_id}
- 活检日期: {pd.Timestamp.now().strftime('%Y-%m-%d')}

## 活检样本分析
- 样本质量: {biopsy_results['sample_quality'].upper()}
- 样本大小: {biopsy_results['sample_size']} pixels
- 样本占比: {biopsy_results['sample_ratio']:.2%}
- 组织密度: {biopsy_results['tissue_density']}
- 钙化情况: {biopsy_results['calcification']}

## CT值分析
- 平均CT值: {biopsy_results['mean_ct_value']:.2f} HU
- 标准差: {biopsy_results['std_ct_value']:.2f} HU
- 最小值: {biopsy_results['min_ct_value']:.2f} HU
- 最大值: {biopsy_results['max_ct_value']:.2f} HU

## 恶性风险评估
- 恶性概率: {biopsy_results['malignancy_probability']:.2%}
- 评估置信度: {biopsy_results['confidence'].upper()}

## 建议
"""
    
    if biopsy_results['malignancy_probability'] > 0.7:
        report += """- 建议: 高度怀疑恶性，建议手术切除
- 紧急程度: 高"""
    elif biopsy_results['malignancy_probability'] > 0.3:
        report += """- 建议: 中度怀疑恶性，建议3个月内复查或进一步检查
- 紧急程度: 中"""
    else:
        report += """- 建议: 低度怀疑恶性，建议6-12个月复查
- 紧急程度: 低"""
        
    if biopsy_results['sample_quality'] == 'poor':
        report += """

## 注意事项
- 本次活检样本质量较差，可能影响结果准确性
- 建议考虑重新活检或其他诊断方法"""
        
    return report


def simulate_biopsy_pipeline(ct_slice, nodule_mask, patient_id, nodule_id, output_dir=None):
    biopsy_sample, visualization = simulate_needle_biopsy(ct_slice, nodule_mask)
    
    if biopsy_sample is None:
        return None, "无法识别结节，活检失败"
        
    results = analyze_biopsy_sample(biopsy_sample, nodule_mask)
    
    report = generate_biopsy_report(results, patient_id, nodule_id)
    
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        import matplotlib.pyplot as plt
        plt.figure(figsize=(10, 10))
        plt.imshow(visualization)
        plt.title(f"Biopsy Simulation - Patient {patient_id}, Nodule {nodule_id}")
        plt.axis('off')
        plt.savefig(os.path.join(output_dir, f"biopsy_{patient_id}_nodule{nodule_id}.png"), bbox_inches='tight')
        plt.close()
        
        with open(os.path.join(output_dir, f"biopsy_report_{patient_id}_nodule{nodule_id}.txt"), 'w') as f:
            f.write(report)
    
    return results, report


if __name__ == "__main__":
    ct_slice = np.load("example_ct_slice.npy")
    nodule_mask = np.load("example_nodule_mask.npy")
    results, report = simulate_biopsy_pipeline(ct_slice, nodule_mask, "P12345", 1, "biopsy_results")
    print(report)
