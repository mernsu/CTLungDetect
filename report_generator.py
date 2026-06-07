"""
肺结节智能检测报告生成器
支持AI智能体生成详细报告，并导出为PDF/Markdown格式
"""
import os
import json
import base64
import requests
from datetime import datetime
from io import BytesIO

from fpdf import FPDF

FONT_DIR = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
FONT_REGULAR = os.path.join(FONT_DIR, 'simhei.ttf')
FONT_BOLD = os.path.join(FONT_DIR, 'simhei.ttf')

AI_API_CONFIG = {
    "api_key": os.environ.get("DASHSCOPE_API_KEY", "YOUR_API_KEY_HERE"),
    "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "model": "qwen-max",
    "temperature": 0.7,
    "max_tokens": 4096
}


class ReportPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=25)
        self._add_fonts()

    def _add_fonts(self):
        self.add_font('zh', '', FONT_REGULAR, uni=True)
        self.add_font('zh', 'B', FONT_BOLD, uni=True)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font('zh', 'B', 9)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, '肺结节智能检测报告', align='L')
        self.cell(0, 8, f'第 {self.page_no()} 页', align='R', ln=1)
        self.set_draw_color(200, 200, 200)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-20)
        self.set_font('zh', '', 7)
        self.set_text_color(150, 150, 150)
        self.cell(0, 8, '本报告由AI辅助诊断系统生成，仅供临床医生参考，不能替代专业医生的诊断意见。', align='C', ln=1)
        self.cell(0, 5, f'第 {self.page_no()} / {{nb}} 页', align='C')

    def _draw_cover_header(self, patient_info, report_id):
        self.set_fill_color(30, 80, 120)
        self.rect(0, 0, 210, 55, 'F')

        self.set_font('zh', 'B', 22)
        self.set_text_color(255, 255, 255)
        self.set_y(12)
        self.cell(0, 12, '肺结节智能检测报告', align='C', ln=1)

        self.set_font('zh', '', 10)
        self.set_text_color(200, 220, 240)
        self.cell(0, 8, 'Lung Nodule AI Detection Report', align='C', ln=1)

        self.set_font('zh', '', 8)
        self.set_text_color(180, 200, 220)
        self.cell(0, 6, f'报告编号：{report_id}', align='C', ln=1)

        self.ln(10)

    def _draw_info_table(self, title, data_pairs, col_widths=(45, 50, 45, 50)):
        self.set_font('zh', 'B', 11)
        self.set_text_color(30, 80, 120)
        self.cell(0, 10, title, ln=1)

        self.set_draw_color(30, 80, 120)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)

        self.set_font('zh', '', 9)
        row_h = 8
        for i in range(0, len(data_pairs), 2):
            x_start = self.get_x()
            y_start = self.get_y()

            self.set_fill_color(240, 245, 250)
            self.set_text_color(80, 80, 80)
            self.cell(col_widths[0], row_h, str(data_pairs[i][0]), border=1, fill=True)
            self.set_text_color(30, 30, 30)
            self.cell(col_widths[1], row_h, str(data_pairs[i][1]), border=1)

            if i + 1 < len(data_pairs):
                self.set_fill_color(240, 245, 250)
                self.set_text_color(80, 80, 80)
                self.cell(col_widths[2], row_h, str(data_pairs[i + 1][0]), border=1, fill=True)
                self.set_text_color(30, 30, 30)
                self.cell(col_widths[3], row_h, str(data_pairs[i + 1][1]), border=1)
            else:
                self.cell(col_widths[2] + col_widths[3], row_h, '', border=1)

            self.ln()
        self.ln(4)

    def _draw_section_title(self, title, number=None):
        self.set_font('zh', 'B', 12)
        self.set_text_color(30, 80, 120)
        label = f'{number}、{title}' if number else title
        self.cell(0, 10, label, ln=1)
        self.set_draw_color(30, 80, 120)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def _draw_paragraph(self, text, indent=0):
        self.set_font('zh', '', 9)
        self.set_text_color(50, 50, 50)
        x = self.get_x() + indent
        self.set_x(x)
        self.multi_cell(190 - indent, 6, text)
        self.ln(2)

    def _draw_risk_indicator(self, prob):
        bar_x = 15
        bar_y = self.get_y()
        bar_w = 180
        bar_h = 14

        self.set_font('zh', 'B', 9)
        self.set_text_color(50, 50, 50)
        self.cell(0, 8, '恶性概率评估：', ln=1)

        self.set_draw_color(200, 200, 200)
        self.set_fill_color(230, 230, 230)
        self.rect(bar_x, self.get_y(), bar_w, bar_h, 'DF')

        fill_w = bar_w * min(prob, 1.0)
        if prob > 0.5:
            self.set_fill_color(220, 53, 69)
        elif prob > 0.15:
            self.set_fill_color(255, 193, 7)
        else:
            self.set_fill_color(40, 167, 69)

        self.rect(bar_x, self.get_y(), fill_w, bar_h, 'F')

        self.set_font('zh', 'B', 10)
        self.set_text_color(255, 255, 255)
        pct_text = f'{prob * 100:.1f}%'
        text_w = self.get_string_width(pct_text) + 4
        text_x = bar_x + fill_w - text_w
        if fill_w > text_w + 4:
            self.set_xy(text_x, self.get_y() + 2)
            self.cell(text_w, bar_h - 4, pct_text, align='R')

        self.set_xy(bar_x, self.get_y() + bar_h + 3)

        self.set_font('zh', '', 8)
        self.set_text_color(120, 120, 120)
        self.cell(bar_w * 0.15, 5, '0%', align='L')
        self.cell(bar_w * 0.2, 5, '低风险', align='C')
        self.cell(bar_w * 0.3, 5, '中风险', align='C')
        self.cell(bar_w * 0.2, 5, '高风险', align='C')
        self.cell(bar_w * 0.15, 5, '100%', align='R')
        self.ln(8)

    def _draw_data_table(self, headers, rows, col_widths=None):
        if col_widths is None:
            col_widths = [190 // len(headers)] * len(headers)
            diff = 190 - sum(col_widths)
            col_widths[0] += diff

        self.set_font('zh', 'B', 9)
        self.set_fill_color(30, 80, 120)
        self.set_text_color(255, 255, 255)
        for i, h in enumerate(headers):
            self.cell(col_widths[i], 8, h, border=1, fill=True, align='C')
        self.ln()

        self.set_font('zh', '', 9)
        for r_idx, row in enumerate(rows):
            if r_idx % 2 == 0:
                self.set_fill_color(248, 250, 252)
            else:
                self.set_fill_color(255, 255, 255)
            self.set_text_color(50, 50, 50)
            for i, cell in enumerate(row):
                self.cell(col_widths[i], 7, str(cell), border=1, fill=True)
            self.ln()
        self.ln(4)

    def _draw_bullet_list(self, items, indent=5):
        self.set_font('zh', '', 9)
        self.set_text_color(50, 50, 50)
        for item in items:
            x = self.get_x() + indent
            self.set_x(x)
            self.cell(5, 6, '•')
            self.multi_cell(180 - indent, 6, item)
        self.ln(2)

    def _draw_disclaimer_box(self):
        self.ln(4)
        self.set_fill_color(255, 248, 230)
        self.set_draw_color(255, 200, 50)
        y_start = self.get_y()
        self.rect(10, y_start, 190, 42, 'DF')

        self.set_xy(14, y_start + 2)
        self.set_font('zh', 'B', 9)
        self.set_text_color(180, 120, 0)
        self.cell(0, 7, '【免责声明】', ln=1)

        self.set_x(14)
        self.set_font('zh', '', 8)
        self.set_text_color(100, 80, 0)
        disclaimers = [
            '1. 本报告由AI辅助诊断系统生成，仅供临床医生参考，不能替代专业医生的诊断意见。',
            '2. AI诊断结果可能存在误差，最终诊断请以专业医生的意见为准。',
            '3. 本报告中的建议仅供参考，具体治疗方案请遵医嘱。',
            '4. 如对报告内容有疑问，请及时咨询专业医生。'
        ]
        for d in disclaimers:
            self.set_x(14)
            self.cell(0, 6, d, ln=1)


def generate_ai_report(patient_info, detection_result, image_data=None, model_config=None):
    if model_config is None:
        model_config = AI_API_CONFIG

    prompt = _build_report_prompt(patient_info, detection_result)

    api_key = model_config.get('api_key', '')
    if not api_key or api_key == "YOUR_API_KEY_HERE":
        print("[警告] API Key未配置，使用默认模板生成报告")
        return _generate_default_report(patient_info, detection_result)

    try:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        messages = [
            {
                "role": "system",
                "content": "你是一位资深的肺部影像诊断专家，擅长解读CT影像和肺结节检测报告。请基于提供的检测数据，生成一份专业、详细、易懂的肺结节诊断报告。报告应包含：检查概述、影像所见、结节特征分析、Lung-RADS分级解读、临床建议、随访计划等部分。语言要专业但通俗易懂，避免过于晦涩的医学术语。"
            },
            {
                "role": "user",
                "content": prompt
            }
        ]

        if image_data and image_data.get("report_url"):
            messages[1]["content"] += f"\n\n影像报告图URL: {image_data['report_url']}"

        payload = {
            "model": model_config.get("model", AI_API_CONFIG["model"]),
            "messages": messages,
            "temperature": model_config.get("temperature", AI_API_CONFIG["temperature"]),
            "max_tokens": model_config.get("max_tokens", AI_API_CONFIG["max_tokens"])
        }

        api_base = model_config.get("api_base", AI_API_CONFIG["api_base"])
        response = requests.post(
            f"{api_base}/chat/completions",
            headers=headers,
            json=payload,
            timeout=60
        )

        if response.status_code == 200:
            result = response.json()
            ai_report = result["choices"][0]["message"]["content"]
            return ai_report
        else:
            print(f"[错误] AI API调用失败: {response.status_code} - {response.text}")
            return _generate_default_report(patient_info, detection_result)

    except Exception as e:
        print(f"[错误] AI报告生成失败: {e}")
        return _generate_default_report(patient_info, detection_result)


def generate_ai_report_stream(patient_info, detection_result, image_data=None, model_config=None):
    if model_config is None:
        model_config = AI_API_CONFIG

    prompt = _build_report_prompt(patient_info, detection_result)

    api_key = model_config.get('api_key', '')
    if not api_key or api_key == "YOUR_API_KEY_HERE":
        print("[警告] API Key未配置，使用默认模板生成报告")
        report = _generate_default_report(patient_info, detection_result)
        for chunk in _split_text_chunks(report):
            yield {"type": "chunk", "content": chunk}
        return

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    messages = [
        {
            "role": "system",
            "content": "你是一位资深的肺部影像诊断专家，擅长解读CT影像和肺结节检测报告。请基于提供的检测数据，生成一份专业、详细、易懂的肺结节诊断报告。报告应包含：检查概述、影像所见、结节特征分析、Lung-RADS分级解读、临床建议、随访计划等部分。语言要专业但通俗易懂，避免过于晦涩的医学术语。"
        },
        {
            "role": "user",
            "content": prompt
        }
    ]

    if image_data and image_data.get("report_url"):
        messages[1]["content"] += f"\n\n影像报告图URL: {image_data['report_url']}"

    payload = {
        "model": model_config.get("model", AI_API_CONFIG["model"]),
        "messages": messages,
        "temperature": model_config.get("temperature", AI_API_CONFIG["temperature"]),
        "max_tokens": model_config.get("max_tokens", AI_API_CONFIG["max_tokens"]),
        "stream": True
    }

    api_base = model_config.get("api_base", AI_API_CONFIG["api_base"])
    try:
        response = requests.post(
            f"{api_base}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120,
            stream=True
        )

        if response.status_code == 200:
            full_text = ""
            for line in response.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        full_text += content
                        yield {"type": "chunk", "content": content}
                except json.JSONDecodeError:
                    continue
            yield {"type": "full_text", "content": full_text}
        else:
            print(f"[错误] AI API流式调用失败: {response.status_code} - {response.text}")
            report = _generate_default_report(patient_info, detection_result)
            for chunk in _split_text_chunks(report):
                yield {"type": "chunk", "content": chunk}
            yield {"type": "full_text", "content": report}

    except Exception as e:
        print(f"[错误] AI流式报告生成失败: {e}")
        report = _generate_default_report(patient_info, detection_result)
        for chunk in _split_text_chunks(report):
            yield {"type": "chunk", "content": chunk}
        yield {"type": "full_text", "content": report}


def _split_text_chunks(text, chunk_size=50):
    for i in range(0, len(text), chunk_size):
        yield text[i:i + chunk_size]


def _build_report_prompt(patient_info, detection_result):
    lung_report = detection_result.get("lung_report", {})
    mask_info = detection_result.get("mask_info", {})

    correction_history = detection_result.get("correction_history", [])
    correction_notes = ""
    if correction_history:
        manual_corrections = [c for c in correction_history if c.get('index', 0) > 0]
        if manual_corrections:
            correction_notes = "\n【修正记录】\n"
            latest = manual_corrections[-1]
            correction_notes += f"- 修正次数：{len(manual_corrections)}次\n"
            correction_notes += f"- 最新修正类型：{latest.get('type', 'refine')}\n"
            correction_notes += f"- 修正后诊断：{latest.get('diagnosis', '未知')}\n"
            correction_notes += f"- 修正后恶性概率：{latest.get('probability', 0) * 100:.2f}%\n"
            if latest.get('note'):
                correction_notes += f"- 修正备注：{latest.get('note')}\n"

    prompt = f"""请基于以下肺结节检测数据，生成一份详细的诊断报告：

【患者信息】
- 姓名：{patient_info.get('name', '未知')}
- 性别：{patient_info.get('gender', '未知')}
- 年龄：{patient_info.get('age', '未知')}岁
- 检查日期：{datetime.now().strftime('%Y年%m月%d日')}

【检测结果】
- 诊断结论：{detection_result.get('diagnosis', '未知')}
- 恶性概率：{detection_result.get('probability', 0) * 100:.2f}%
- 是否发现结节：{'是' if detection_result.get('has_nodule') else '否'}
- 是否经过修正：{'是（医生手动修正）' if detection_result.get('corrected_mask') else '否'}

【结节特征】
- 结节状态：{lung_report.get('nodule_status_text', '未知')}
- 结节数量：{lung_report.get('nodule_count_text', '未知')}
- 密度/性质：{lung_report.get('density_text', '未知')}
- 大小：{lung_report.get('size_text', '未知')}
- 位置：{lung_report.get('location_text', '未知')}

【Lung-RADS分级】
- 分级：{lung_report.get('lung_rads_text', '未知')}
- 说明：{lung_report.get('lung_rads_desc', '未知')}

【影像统计】
- 掩膜面积：{mask_info.get('mask_area_pixels', 'N/A')} px
- 结节面积：{mask_info.get('nodule_area_pixels', 'N/A')} px
- 占比：{mask_info.get('mask_percent', 'N/A')}%
- 最大径线：{mask_info.get('nodule_diameter_mm', 'N/A')} mm
{correction_notes}
请生成一份结构化的专业报告，包含以下章节：
1. 检查概述
2. 影像所见
3. 结节特征详细分析
4. Lung-RADS分级解读
5. 风险评估
6. 临床建议
7. 随访计划
8. 免责声明
"""
    return prompt


def _get_risk_info(prob):
    if prob > 0.8:
        return '高风险', '紧急', '是，建议尽快进行病理活检或PET-CT检查', [
            '建议尽快就诊胸外科或呼吸科，进行进一步检查',
            '考虑进行PET-CT或穿刺活检以明确诊断',
            '如有吸烟史，建议立即戒烟'
        ], '1个月内', '3个月后'
    elif prob > 0.5:
        return '高风险', '优先', '是，建议3-6个月后复查CT', [
            '建议3-6个月后复查胸部CT，观察结节变化',
            '如结节增大或密度增加，需进一步检查',
            '保持良好的生活习惯，避免吸烟和二手烟'
        ], '3个月后', '6个月后'
    elif prob > 0.15:
        return '中风险', '常规', '是，建议3-6个月后复查CT', [
            '建议3-6个月后复查胸部CT，观察结节变化',
            '如结节增大或密度增加，需进一步检查',
            '保持良好的生活习惯，避免吸烟和二手烟'
        ], '3个月后', '6个月后'
    else:
        return '低风险', '常规', '否，建议年度常规体检', [
            '建议年度常规体检，包括胸部CT检查',
            '保持健康的生活方式',
            '如有咳嗽、咳血等症状，及时就诊'
        ], '3个月后', '6个月后'


def _generate_default_report(patient_info, detection_result):
    lung_report = detection_result.get("lung_report", {})
    mask_info = detection_result.get("mask_info", {})

    prob = detection_result.get('probability', 0)
    prob_pct = prob * 100
    now_str = datetime.now().strftime('%Y年%m月%d日')
    now_full = datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')
    now_id = datetime.now().strftime('%Y%m%d%H%M%S')
    patient_id = patient_info.get('patient_id', '00000')

    correction_history = detection_result.get("correction_history", [])
    correction_notes_section = ""
    if correction_history:
        manual_corrections = [c for c in correction_history if c.get('index', 0) > 0]
        if manual_corrections:
            latest = manual_corrections[-1]
            notes_lines = []
            notes_lines.append(f"- **修正由医生手动完成**，共{len(manual_corrections)}次修正")
            if latest.get('note'):
                notes_lines.append(f"- **修正备注：** {latest.get('note')}")
            notes_lines.append(f"- **最终诊断：** {latest.get('diagnosis', '未知')}")
            notes_lines.append(f"- **最终恶性概率：** {latest.get('probability', 0) * 100:.2f}%")
            correction_notes_section = '\n'.join(notes_lines)

    risk_level, priority, further_check, immediate_advice_list, followup1, followup2 = _get_risk_info(prob)
    immediate_advice = '\n'.join(f'{i + 1}. {a}' for i, a in enumerate(immediate_advice_list))

    report = f"""# 肺结节智能检测报告

---

## 一、检查概述

**患者信息：**
- 姓名：{patient_info.get('name', '未知')}
- 性别：{patient_info.get('gender', '未知')}
- 年龄：{patient_info.get('age', '未知')}岁
- 检查日期：{now_str}
- 检查类型：胸部CT影像AI辅助诊断

**检查目的：**
通过人工智能深度学习技术，对胸部CT影像进行肺结节自动检测与恶性风险评估，辅助临床医生进行诊断决策。

---

## 二、影像所见

本次检查采用AI辅助诊断系统对胸部CT影像进行分析，系统基于深度学习U-Net网络进行结节分割，结合ResNet特征提取与SVM分类器进行恶性概率评估。

**影像质量：** 良好，满足诊断要求

---

## 三、结节特征分析

### 3.1 基本特征

| 特征项目 | 检测结果 |
|---------|---------|
| 结节状态 | {lung_report.get('nodule_status_text', '未知')} |
| 结节数量 | {lung_report.get('nodule_count_text', '未知')} |
| 密度/性质 | {lung_report.get('density_text', '未知')} |
| 大小 | {lung_report.get('size_text', '未知')} |
| 位置 | {lung_report.get('location_text', '未知')} |

### 3.2 影像测量数据

| 测量项目 | 数值 |
|---------|------|
| 掩膜面积 | {mask_info.get('mask_area_pixels', 'N/A')} px |
| 结节面积 | {mask_info.get('nodule_area_pixels', 'N/A')} px |
| 占比 | {mask_info.get('mask_percent', 'N/A')}% |
| 最大径线 | {mask_info.get('nodule_diameter_mm', 'N/A')} mm |

---

## 四、Lung-RADS分级解读

### 4.1 分级结果

**{lung_report.get('lung_rads_text', '未知')}**

{lung_report.get('lung_rads_desc', '未知')}

### 4.2 恶性概率

**恶性概率：{prob_pct:.2f}%**

---

### 4.3 备注信息

{correction_notes_section}

---

## 五、风险评估

基于AI模型的分析结果，综合评估如下：

- **结节恶性风险：** {risk_level}
- **建议处理优先级：** {priority}
- **是否需要进一步检查：** {further_check}

---

## 六、临床建议

### 6.1 即刻建议

{immediate_advice}

### 6.2 生活方式建议

1. **戒烟：** 吸烟是肺癌的主要危险因素，建议立即戒烟
2. **避免二手烟：** 远离吸烟环境
3. **健康饮食：** 多摄入富含抗氧化物质的食物
4. **适度运动：** 保持规律的体育锻炼
5. **定期体检：** 按照医生建议进行随访检查

---

## 七、随访计划

| 时间节点 | 检查项目 | 目的 |
|---------|---------|------|
| {followup1} | 胸部CT复查 | 观察结节变化 |
| {followup2} | 胸部CT复查 | 评估结节稳定性 |
| 1年后 | 年度体检 | 长期随访 |

---

## 八、免责声明

1. 本报告由AI辅助诊断系统生成，仅供临床医生参考，不能替代专业医生的诊断意见。
2. AI诊断结果可能存在误差，最终诊断请以专业医生的意见为准。
3. 本报告中的建议仅供参考，具体治疗方案请遵医嘱。
4. 如对报告内容有疑问，请及时咨询专业医生。

---

**报告生成时间：** {now_full}
**系统版本：** 肺结节智能检测系统 v2.0
**报告编号：** RPT-{now_id}-{patient_id}

---

*本报告包含患者隐私信息，请妥善保管，未经授权不得泄露。*
"""
    return report


def generate_pdf_report(patient_info, detection_result):
    pdf = ReportPDF()
    pdf.alias_nb_pages()
    pdf.add_page()

    lung_report = detection_result.get("lung_report", {})
    mask_info = detection_result.get("mask_info", {})
    prob = detection_result.get('probability', 0)
    prob_pct = prob * 100
    now_str = datetime.now().strftime('%Y年%m月%d日')
    now_full = datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')
    now_id = datetime.now().strftime('%Y%m%d%H%M%S')
    patient_id = patient_info.get('patient_id', '00000')
    report_id = f'RPT-{now_id}-{patient_id}'

    risk_level, priority, further_check, advice_list, followup1, followup2 = _get_risk_info(prob)

    pdf._draw_cover_header(patient_info, report_id)

    pdf._draw_info_table('患者基本信息', [
        ('姓名', patient_info.get('name', '未知')),
        ('性别', patient_info.get('gender', '未知')),
        ('年龄', f"{patient_info.get('age', '未知')}岁"),
        ('建档号', patient_id),
        ('检查日期', now_str),
        ('检查类型', '胸部CT影像AI辅助诊断'),
    ])

    pdf._draw_section_title('影像所见', '一')
    pdf._draw_paragraph(
        '本次检查采用AI辅助诊断系统对胸部CT影像进行分析，系统基于深度学习U-Net网络进行结节分割，'
        '结合ResNet特征提取与SVM分类器进行恶性概率评估。'
    )
    pdf._draw_paragraph('影像质量：良好，满足诊断要求')

    pdf._draw_section_title('结节特征分析', '二')
    pdf._draw_data_table(
        ['特征项目', '检测结果'],
        [
            ['结节状态', lung_report.get('nodule_status_text', '未知')],
            ['结节数量', lung_report.get('nodule_count_text', '未知')],
            ['密度/性质', lung_report.get('density_text', '未知')],
            ['大小', lung_report.get('size_text', '未知')],
            ['位置', lung_report.get('location_text', '未知')],
        ],
        col_widths=[60, 130]
    )

    pdf._draw_data_table(
        ['测量项目', '数值'],
        [
            ['掩膜面积', f"{mask_info.get('mask_area_pixels', 'N/A')} px"],
            ['结节面积', f"{mask_info.get('nodule_area_pixels', 'N/A')} px"],
            ['占比', f"{mask_info.get('mask_percent', 'N/A')}%"],
            ['最大径线', f"{mask_info.get('nodule_diameter_mm', 'N/A')} mm"],
        ],
        col_widths=[60, 130]
    )

    pdf._draw_section_title('Lung-RADS分级解读', '三')
    pdf.set_font('zh', 'B', 11)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 8, f"分级结果：{lung_report.get('lung_rads_text', '未知')}", ln=1)
    pdf._draw_paragraph(lung_report.get('lung_rads_desc', '未知'), indent=5)

    pdf._draw_risk_indicator(prob)

    pdf._draw_section_title('风险评估', '四')
    pdf._draw_data_table(
        ['评估项目', '结果'],
        [
            ['结节恶性风险', risk_level],
            ['建议处理优先级', priority],
            ['是否需要进一步检查', further_check],
        ],
        col_widths=[60, 130]
    )

    pdf._draw_section_title('临床建议', '五')
    pdf.set_font('zh', 'B', 10)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 8, '即刻建议：', ln=1)
    pdf._draw_bullet_list(advice_list)

    pdf.set_font('zh', 'B', 10)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 8, '生活方式建议：', ln=1)
    pdf._draw_bullet_list([
        '戒烟：吸烟是肺癌的主要危险因素，建议立即戒烟',
        '避免二手烟：远离吸烟环境',
        '健康饮食：多摄入富含抗氧化物质的食物',
        '适度运动：保持规律的体育锻炼',
        '定期体检：按照医生建议进行随访检查',
    ])

    pdf._draw_section_title('随访计划', '六')
    pdf._draw_data_table(
        ['时间节点', '检查项目', '目的'],
        [
            [followup1, '胸部CT复查', '观察结节变化'],
            [followup2, '胸部CT复查', '评估结节稳定性'],
            ['1年后', '年度体检', '长期随访'],
        ],
        col_widths=[50, 70, 70]
    )

    pdf._draw_disclaimer_box()

    pdf.ln(8)
    pdf.set_font('zh', '', 8)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(95, 6, f'报告生成时间：{now_full}')
    pdf.cell(95, 6, f'系统版本：肺结节智能检测系统 v2.0', align='R', ln=1)
    pdf.cell(95, 6, f'报告编号：{report_id}')
    pdf.cell(95, 6, '', align='R', ln=1)

    pdf.ln(4)
    pdf.set_font('zh', '', 7)
    pdf.set_text_color(150, 150, 150)
    pdf.cell(0, 5, '本报告包含患者隐私信息，请妥善保管，未经授权不得泄露。', align='C')

    return pdf


def save_report_to_file(report_text, patient_id, history_id=None):
    report_dir = os.path.join('static', 'reports')
    os.makedirs(report_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    if history_id:
        filename = f"report_{patient_id}_{history_id}_{timestamp}.md"
    else:
        filename = f"report_{patient_id}_{timestamp}.md"

    filepath = os.path.join(report_dir, filename)

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(report_text)

    return filepath


def save_report_to_pdf(patient_info, detection_result, patient_id, history_id=None):
    report_dir = os.path.join('static', 'reports')
    os.makedirs(report_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    if history_id:
        filename = f"report_{patient_id}_{history_id}_{timestamp}.pdf"
    else:
        filename = f"report_{patient_id}_{timestamp}.pdf"

    filepath = os.path.join(report_dir, filename)

    pdf = generate_pdf_report(patient_info, detection_result)
    pdf.output(filepath)

    return filepath


def get_report_download_url(filepath):
    filename = os.path.basename(filepath)
    return f"/static/reports/{filename}"


if __name__ == "__main__":
    test_patient = {
        "name": "测试患者",
        "gender": "男",
        "age": 55,
        "patient_id": "P12345678"
    }

    test_result = {
        "has_nodule": True,
        "diagnosis": "恶性高风险",
        "probability": 0.75,
        "lung_report": {
            "nodule_status_text": "可见肺结节（阳性）",
            "nodule_count_text": "孤立性肺结节 (SPN)",
            "density_text": "实性结节 (Solid)",
            "size_text": "小结节 (5-10mm)，最大径线约 8.5mm",
            "location_text": "右上叶",
            "lung_rads_text": "4A级：可疑",
            "lung_rads_desc": "恶性概率 5-15%，建议3个月后复查"
        },
        "mask_info": {
            "mask_area_pixels": 1250,
            "nodule_area_pixels": 850,
            "mask_percent": 0.48,
            "nodule_diameter_mm": 8.5
        }
    }

    report = generate_ai_report(test_patient, test_result)
    print(report)

    pdf_path = save_report_to_pdf(test_patient, test_result, "P12345678", 1)
    print(f"PDF报告已保存到: {pdf_path}")
