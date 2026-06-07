# 肺结节智能检测系统指南

## 目录

1. [系统总览](#1-系统总览)
2. [项目目录结构](#2-项目目录结构)
3. [环境搭建](#3-环境搭建)
4. [AI 检测管线详解](#4-ai-检测管线详解)
5. [模型训练](#5-模型训练)
6. [后端架构 (Flask)](#6-后端架构)
7. [前端架构 (Vue 3)](#7-前端架构)
8. [数据库设计](#8-数据库设计)
9. [部署指南](#9-部署指南)
10. [功能走查](#10-功能走查)

---

## 1. 系统总览

这是一套 **肺部 CT 影像 AI 辅助诊断系统**，核心能力：

```
用户上传 CT 影像 → AI 自动检测结节 → 生成诊断报告 → 医生复核修正
```

**四条检测路径：**

| 输入 | 说明 | 入口 |
|------|------|------|
| 2D 影像 | DICOM 单张 / JPG / PNG / NPY | `/predict` |
| 3D CT 序列 | ZIP 含 DICOM 切片 | `/predict_series` |
| MHD 体数据 | .mhd + .raw 文件 | `/predict` (自动走 3D) |
| 3D NPY | 直接上传 .npy 体积 | `/predict` |

**技术栈：**
- 后端：Python Flask + PyTorch + SimpleITK
- 前端：Vue 3 + Vite + Element Plus + Chart.js
- 数据库：MySQL (PyMySQL)
- AI 模型：Attention U-Net (分割) + ResNet-18 (特征提取) + SVM (分类)

---

## 2. 项目目录结构

```
CtLungDetect/
├── app.py                          # Flask 主应用 (~2800行，所有路由)
├── pipeline.py                     # 2D 影像 AI 检测管线核心
├── dicom_series_processor.py       # 3D CT 序列处理 (解压→重建→检测→3D网格)
├── report_generator.py             # AI 报告生成 + PDF 导出
├── requirements.txt                # Python 依赖
├── CLAUDE.md                       # AI 助手指南
│
├── model_seg/                      # 结节分割模型
│   ├── attention_unet.py           # Attention U-Net 网络定义
│   └── weights/
│       └── best_unet_model.pth     # 训练好的权重 (PyTorch)
│
├── model_cls/                      # 结节分类模型
│   ├── svm_classifier.py           # SVM 分类器封装 (提取特征+预测)
│   ├── batch_extract_features.py   # 批量特征提取工具
│   ├── simulate_biopsy.py          # 虚拟活检模拟
│   ├── svm_model.pkl               # 训练好的 SVM 模型
│   ├── scaler.pkl                  # StandardScaler 参数
│   ├── pca.pkl                     # PCA 降维参数
│   ├── fusion_features.csv         # 特征数据集 (训练分类器用)
│   └── fusion_features_clinical.csv
│
├── preprocessing/                  # 数据预处理
│   ├── ct_preprocess.py            # CT 窗宽窗位/归一化函数库
│   ├── prepare_luna16.py           # LUNA16 数据集制备脚本
│   └── luna16/ct_scans/            # 原始 CT 扫描（.mhd+.raw）
│
├── dataset/                        # 训练数据集
│   ├── annotations.csv             # LUNA16 结节标注
│   └── train_2d/
│       ├── images/                 # 结节区域图像 (.npy)
│       └── masks/                  # 结节分割掩膜 (.npy)
│
├── frontend/                       # Vue 3 前端
│   ├── package.json                # 前端依赖
│   ├── vite.config.js              # Vite 配置 (含40+ API代理)
│   ├── index.html
│   └── src/
│       ├── main.js                 # 入口 (挂载 Vue/ElementPlus/Axios)
│       ├── App.vue                 # 根组件 (导航栏+路由+页脚)
│       ├── router/index.js         # 路由表 + 登录守卫
│       ├── utils/
│       │   ├── api.js              # API 调用封装
│       │   └── dicomParser.js      # 前端 DICOM 解析器
│       ├── styles/global.css
│       ├── components/
│       │   ├── NavBar.vue          # 导航栏
│       │   ├── PageLayout.vue
│       │   ├── AiChatWidget.vue    # 右下角 AI 对话浮窗
│       │   ├── CorrectionDialog.vue # 医生掩膜修正弹窗
│       │   └── ImageHistoryDialog.vue
│       └── views/
│           ├── LoginView.vue       # 登录/注册
│           ├── DashboardView.vue   # 数据看板 (图表)
│           ├── HomeView.vue        # 诊断中心 (上传+检测)
│           ├── HistoryView.vue     # 检测历史
│           ├── PatientsView.vue    # 病人管理
│           ├── ProfileView.vue     # 个人信息
│           ├── ApiKeysView.vue     # API Key 管理
│           ├── AiChatView.vue      # AI 助手对话
│           └── ContactView.vue     # 联系支持
│
├── static/                         # 静态文件 (运行中生成)
│   ├── previews/                   # 预览图
│   ├── reports/                    # 生成的 PDF/MD 报告
│   └── series/{series_id}/        # 每个 CT 序列数据
│       ├── volume.npy              # int16 体积数据
│       ├── mask.npy                # 肺部分割掩膜
│       ├── nodule_mask.npy         # 结节掩膜
│       ├── preview.json            # 预览元数据
│       └── mesh_cache.pkl          # 3D 网格缓存
│
└── uploads/                        # 上传文件临时目录
```

---

## 3. 环境搭建

### 3.1 硬件要求

- **GPU：** 建议 NVIDIA GPU (>= 6GB VRAM)，CPU 也能跑但慢
- **内存：** >= 16GB (处理 CT 序列时需加载整个体积)
- **存储：** >= 10GB (模型权重 ~200MB，CT 数据较大)

### 3.2 Python 环境

```bash
# 1. 创建虚拟环境 (Python 3.9+)
python -m venv venv
source venv/bin/activate   # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 2. 安装依赖
pip install -r requirements.txt

# requirements.txt 内容：
# pydicom>=3.0        # DICOM 读写
# numpy               # 数值计算
# torch>=2.0          # PyTorch 深度学习
# torchvision         # ResNet 预训练模型
# opencv-python       # 图像处理
# matplotlib          # 可视化
# scikit-learn        # SVM/PCA/Scaler
# SimpleITK           # 医学图像 I/O
# nibabel             # 神经影像格式
# pyradiomics         # 放射组学特征提取
# pymysql             # MySQL 连接
# flask / flask-cors  # Web 框架
# joblib              # 模型序列化
# gunicorn            # 生产 WSGI
```

### 3.3 MySQL 数据库

```sql
-- 1. 安装 MySQL 并创建数据库
CREATE DATABASE lung_db DEFAULT CHARSET utf8mb4;

-- 2. 配置在 app.py DB_CONFIG:
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'your_password',
    'database': 'lung_db',
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

-- 3. 启动 Flask 后自动建表 (_ensure_db_tables)
-- 会创建: users, patients, history, corrections,
--         user_api_keys, api_usage_stats,
--         chat_conversations, chat_messages
```

### 3.4 模型权重文件

确保以下文件存在（启动时加载）：

```
model_seg/weights/best_unet_model.pth   # Attention U-Net (~150MB)
model_cls/svm_model.pkl                 # SVM 分类器
model_cls/scaler.pkl                    # 特征标准化器
model_cls/pca.pkl                       # PCA 降维矩阵
```

### 3.5 前端环境

```bash
cd frontend
npm install          # 安装所有依赖
npm run dev          # 启动开发服务器 → http://localhost:5173
```

### 3.6 启动完整系统

```bash
# 终端1：启动后端
python app.py                          # → http://localhost:5000

# 终端2：启动前端
cd frontend && npm run dev             # → http://localhost:5173
```

前端所有 `/api` 请求通过 Vite proxy 转发到 `http://127.0.0.1:5000`。

---

## 4. AI 检测管线详解

这是系统的核心。`pipeline.py` 中 `run_pipeline_api(image_path)` 函数实现完整的 7 步流程。

### 4.1 模型加载 (启动时执行一次)

```python
# pipeline.py 在 import 时即加载所有模型到内存

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# 1. Attention U-Net — 结节分割
unet = AttentionUNet(img_ch=1, output_ch=1).to(device)
unet.load_state_dict(torch.load("model_seg/weights/best_unet_model.pth"))
unet.eval()

# 2. ResNet-18 — 深度学习特征提取 (去掉最后的分类层)
resnet = models.resnet18(pretrained=True)
resnet = torch.nn.Sequential(*list(resnet.children())[:-1]).eval()
# 输出 512 维特征向量

# 3. sklearn 管道 — 特征标准化 + 降维 + 分类
scaler = joblib.load('model_cls/scaler.pkl')
pca = joblib.load('model_cls/pca.pkl')
svm = joblib.load('model_cls/svm_model.pkl')
```

### 4.2 七步检测流程

```
Step 1: 图像加载与归一化
  ├── NPY: 自动检测HU范围 → 肺窗(window=1500,center=-600) 或 min-max
  ├── DCM: 读取pixel_array + RescaleSlope/Intercept → 肺窗归一化
  ├── MHD: SimpleITK读取 → 取中间层 → 肺窗归一化
  ├── JPG/PNG/BMP: 灰度读取 → resize 512×512 → /255归一化
  └── 所有格式最终统一: 512×512, float32, [0,1] 范围

Step 2: Attention U-Net 分割
  └── 输入 (1,1,512,512) → 输出 binary mask (512,512)
      阈值=0.5, 面积<20px或占比<0.01% → 判定为无结节

Step 3: pyradiomics 放射组学特征提取
  ├── shape2D: 延伸度、扁平度、主轴长度、周长、面积
  ├── firstorder: 均值、标准差、偏度、峰度、熵、能量等
  └── GLCM: 自相关、对比度、相关性、同质性等
  → 93维特征向量

Step 4: ResNet-18 深度学习特征
  └── 结节ROI → RGB → resize 224×224 → ResNet → 512维特征
  → 特征合并: [93 rad + 512 dl] = 605 → 补齐到614维

Step 5: StandardScaler → PCA → SVM 分类
  └── 输出: SVM预测类别 (0=良性/1=恶性) + 恶性概率

Step 6: 概率融合 (关键设计)
  probability = 0.55 × SVM_prob + 0.45 × clinical_prob

  clinical_prob (基于结节直径的经验概率):
    直径 > 30mm → 0.88
    直径 > 20mm → 0.72
    直径 > 10mm → 0.50
    直径 >  5mm → 0.25
    否则       → 0.12

Step 7: Lung-RADS 分级
  概率 > 0.80  → 4B级 (高度可疑, 建议活检)
  概率 > 0.50  → 4A级 (可疑, 建议3个月复查)
  概率 > 0.15  → 3级  (可能良性, 6个月复查)
  概率 > 0.05  → 2级  (良性, 年度复查)
  否则        → 1级  (阴性, 年度筛查)
```

### 4.3 为什么用混合概率？

单独依赖 SVM 或单独依赖临床规则都不够可靠：
- **SVM** 在特征空间边缘容易过拟合
- **临床规则** (结节大小) 是最可靠的独立信号

`0.55 × ML + 0.45 × Clinical` 是经验权重，平衡了数据驱动和医学先验。

---

## 5. 模型训练

### 5.1 数据集：LUNA16

LUNA16 (LUng Nodule Analysis 2016) 是肺部结节检测的标准数据集，包含 888 个 CT 扫描的结节标注。

**数据制备流程** (`preprocessing/prepare_luna16.py`):

```bash
# 1. 下载 LUNA16 数据(约120GB)
#    - CT 扫描 (.mhd + .raw)
#    - annotations.csv (结节坐标+直径)

# 2. 运行制备脚本
python preprocessing/prepare_luna16.py
```

脚本做了什么：
1. 读取 `annotations.csv`，按 `seriesuid` 分组
2. 对每个结节：
   - `world_to_voxel_coordinates()` → 将世界坐标转为体素坐标
   - `extract_nodule_candidate()` → 裁剪结节区域 (带 margin)
   - 居中裁剪/填充到 32×32×32 统一大小
   - `create_nodule_mask()` → 生成球形掩膜
   - 保存为 `{uid}_nodule{idx}.npy` (image) 和对应 mask

```
输出:
dataset/train_2d/images/  ← 结节CT图像
dataset/train_2d/masks/   ← 结节分割掩膜
```

### 5.2 训练 Attention U-Net

```python
# model_seg/attention_unet.py — 网络结构

输入: [B, 1, 512, 512] 灰度CT切片
输出: [B, 1, 512, 512] 结节概率图

架构:
  Encoder: Conv1(64) → Conv2(128) → Conv3(256) → Conv4(512) → Conv5(1024)
           每个 conv_block = Conv→BN→ReLU→Conv→BN→ReLU
           下采样用 MaxPool2d(2×2)

  Decoder: Up5→Att5→Up_conv5 → Up4→Att4→Up_conv4 → ...
           上采样用 Upsample(scale=2) + Conv
           跳跃连接经过 Attention Gate 加权

  Output: Conv1x1 → Sigmoid → [B, 1, H, W]

Attention Gate 机制:
  输入: g(解码器特征) + x(编码器跳跃连接)
  → 1×1 Conv 投影 → 相加 → ReLU → 1×1 Conv → Sigmoid
  → 输出 attention map 与 x 逐元素相乘
  效果: 让网络学会"关注"结节区域，抑制背景噪声
```

**训练要点：**
- Loss: Dice Loss + BCE (二元交叉熵)
- Optimizer: Adam, lr=1e-4
- 数据增强: 旋转、翻转、弹性变形
- 输入归一化: 肺窗 HU[-1350, 150] → [0,1]
- 最佳模型保存为 `model_seg/weights/best_unet_model.pth`

### 5.3 训练 SVM 分类器

```bash
# 1. 批量提取特征 (对所有训练样本)
python model_cls/batch_extract_features.py

# 对每个 (image, mask) 对:
#   → pyradiomics: 93 维放射组学特征
#   → ResNet-18: 512 维深度学习特征
#   → 合并 605 维 → 补齐 614 维
#   → 保存到 fusion_features.csv

# 2. 在外部用 sklearn 训练 (不在本仓库中)
#   StandardScaler → PCA(保留95%方差) → SVM(RBF kernel, C=1.0)
#   → 保存 scaler.pkl, pca.pkl, svm_model.pkl

# 3. 评估指标:
#   - Accuracy, AUC-ROC
#   - Sensitivity (召回率, 不能漏诊)
#   - Specificity (特异性, 减少假阳性)
```

### 5.4 活检模拟器 (辅助工具)

`model_cls/simulate_biopsy.py` — 这是一个教学/演示工具：

1. `simulate_needle_biopsy()` — 模拟穿刺针路径 (从CT顶部垂直穿过结节质心)
2. `analyze_biopsy_sample()` — 基于HU值分析组织密度:
   - 均值 > -300 HU → 实性结节
   - 均值 -600~-300 → 部分实性
   - 均值 < -600 → 磨玻璃
3. `generate_biopsy_report()` — 生成格式化的活检报告

---

## 6. 后端架构

### 6.1 应用启动流程

```python
# app.py 启动顺序
1. 加载 pipeline 模块 → 触发模型加载 (U-Net + ResNet + SVM)
2. 加载 dicom_series_processor 模块
3. 创建 Flask app
4. 注册 gzip 压缩中间件 (JSON > 1KB 自动压缩)
5. 创建 uploads/ static/ static/series/ 目录
6. 调用 _ensure_db_tables() → 自动建表
7. 调用 _migrate_default_api_keys() → 迁移预设 API Key
8. 启动监听 :5000
```

**关键设计决策：** 模型在模块导入时加载，而非懒加载。好处是第一个请求无需等待；缺点是启动慢 (~10-30秒)，且内存占用高。适合单机部署场景。

### 6.2 所有 API 路由一览

**认证模块：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/register` | POST | 注册 (工号/用户名/邮箱/电话/密码) |
| `/login` | POST | 登录 → 返回 user_id |
| `/get_user_info` | POST | 获取用户信息 |
| `/update_user_info` | POST | 更新邮箱/电话 |
| `/change_password` | POST | 修改密码 |

**检测模块：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/predict` | POST | 单文件检测 (支持 npy/dcm/jpg/png/bmp/mhd) |
| `/predict_series` | POST | ZIP CT序列检测 |
| `/generate_dicom_preview` | POST | DICOM 预览图 |
| `/generate_npy_preview` | POST | NPY 预览图 |
| `/generate_mhd_preview` | POST | MHD 预览图 |

**序列数据 (供前端3D查看器)：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/get_series_preview/<id>` | GET | 序列预览元数据 JSON |
| `/get_series_volume/<id>` | GET | 体积数据 (int16 raw bytes) |
| `/get_series_mask/<id>` | GET | 肺部掩膜 (uint8 raw) |
| `/get_series_nodule_mask/<id>` | GET | 结节掩膜 (uint8 raw) |
| `/get_volume_mesh/<id>` | GET | Marching Cubes 网格 (含肺部+结节表面) |
| `/get_series_slice_image/<id>/<idx>` | GET | 指定切片PNG (含结节叠加) |

**掩膜修正 (医生复核)：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/save_mask_correction` | POST | 保存医生修正的掩膜 + 重新计算 |
| `/get_correction_history` | POST | 获取修正历史 (原始→各次修正) |
| `/load_correction_data` | POST | 加载修正所需的影像数据 |

**报告生成：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/generate_report` | POST | 生成 AI 报告 (MD+PDF) |
| `/generate_report_stream` | GET | SSE 流式生成报告 |
| `/download_report/<id>` | GET | 下载报告 (?format=pdf/md) |
| `/get_report/<id>` | GET | 获取报告文本预览 |

**病人管理：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/get_patients` | POST | 病人列表 (按创建时间倒序) |
| `/get_patient_by_id` | POST | 查看单个病人详情 |
| `/add_patient` | POST | 添加病人 (自动生成 P+8位数字 ID) |
| `/update_patient` | POST | 更新病人信息 |
| `/delete_patient` | POST | 删除病人 |
| `/get_patient_records` | POST | 某病人的所有检测记录 |

**检测历史：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/get_history` | POST | 分页历史记录 |
| `/archive_record` | POST | 归档/取消归档 |
| `/verify_archive_key` | POST | 验证归档密钥 (用户密码) |
| `/delete_record` | POST | 删除单条记录 |
| `/clear_history` | POST | 清空所有历史 |

**AI 对话：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/ai_chat` | POST | 发送消息 (支持 Qwen/DeepSeek) |
| `/conversations` | GET/POST/DELETE | 对话管理 |

**API Key 管理：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/get_user_api_keys` | POST | 获取已保存的 Key (脱敏显示) |
| `/save_api_key` | POST | 保存 API Key |
| `/delete_api_key` | POST | 删除 API Key |
| `/get_api_usage_stats` | POST | 各模型调用次数统计 |

**其他：**
| 路由 | 方法 | 说明 |
|------|------|------|
| `/get_dashboard_stats` | POST | 看板数据 (含趋势/分布) |
| `/health` | GET | 健康检查 |
| `/get_available_models` | GET | 可用 AI 模型列表 |

### 6.3 3D CT 序列处理详解

`dicom_series_processor.py` 的 `process_dicom_series()` 和 `process_mhd_series()` 是处理 3D 数据的核心：

```
1. 解压 ZIP (临时目录) / 读取 MHD
2. 查找 DICOM 文件 (过滤 Modality=CT)
3. 按 ImagePositionPatient[2] (Z轴) 排序切片
4. 构建 3D 体积 (num_slices × rows × cols) float32
5. 采样策略: if num_slices ≤ 20 → 全部检测
              else → step = num_slices // 16, 均匀采样 + 确保包含中间层
6. 每层: 另存为临时 .npy → run_pipeline_api() → 收集结果
7. 汇总: _merge_detection_results()
   - 取概率最高的切片作为 main result
   - 合成总结节数、最大直径
   - 生成跨切片位置描述
8. 构建 3D 结节掩膜 (基于各层mask解析)
9. 生成 MPR 三视图 (axial/coronal/sagittal)
10. 保存 volume.npy(int16) + mask.npy + nodule_mask.npy
11. 生成 preview.json (前端加载用)
12. 清理临时文件
```

### 6.4 3D 网格生成 (WebGL 查看器)

`/get_volume_mesh/<series_id>` — 最复杂的端点：

```
1. 检查 mesh_cache.pkl → 有且新鲜则直接返回
2. 下采样 (factor = max(1, min(z//80, y//200, 4))) → 保证网格顶点数可控
3. 提取肺部 mask: HU(-1000, -400) → binary_fill_holes
4. 清理伪影: 去掉顶部/底部薄层 (气管残留)
5. marching_cubes → 顶点+面片+法线
6. 坐标转换: voxel → 世界坐标 (考虑spacing)
7. 顶点着色: 基于原始 HU 值 (致密组织偏红，含气偏蓝)
8. 结节表面: 对每个连通区域单独 marching_cubes → 标红
9. 结节标记点: 质心位置 + 估算直径
10. 结果缓存到 mesh_cache.pkl
```

### 6.5 报告生成

`report_generator.py` 两条生成路径：

**路径 A：AI 模型生成** (有 API Key 时)
```
构建 Prompt (患者信息+检测结果) → 调用 Qwen/DeepSeek API
→ 流式或非流式返回结构化报告
```

**路径 B：规则模板** (无 API Key 时)
```
_get_risk_info(prob) → 预设的风险等级/建议
_generate_default_report() → 用模板填充生成 Markdown
```

**PDF 输出：** `ReportPDF(FPDF)` 子类
- 封面 (蓝色头 + 报告编号)
- 患者信息表格
- 结节特征分析 (表格)
- Lung-RADS 解读 + 概率条 (红/黄/绿)
- 风险热力条 (HTML5-like 进度条)
- 临床建议 (项目符号)
- 随访计划表
- 免责声明框

需要 Windows 字体 `msyh.ttc` / `msyhbd.ttc` (微软雅黑) 支持中文。

---

## 7. 前端架构

### 7.1 技术栈

```
Vue 3 (Composition API, <script setup>)
├── Vue Router 4        # SPA 路由
├── Element Plus        # UI 组件库
├── Chart.js + vue-chartjs  # 看板图表
├── Axios               # HTTP 请求
└── Vite 7              # 构建工具
```

### 7.2 路由结构

```
/login          → LoginView       (meta: hideNavbar)
/               → DashboardView   (数据看板)
/detect         → HomeView        (诊断中心 - 上传+检测)
/history        → HistoryView     (检测历史)
/patients       → PatientsView    (病人管理)
/profile        → ProfileView     (个人信息)
/api-keys       → ApiKeysView     (API Key管理)
/ai-chat        → AiChatView      (AI助手对话)
/contact        → ContactView     (联系支持)
/*              → 重定向到 /
```

**路由守卫：** 未登录 (`!localStorage.user_id`) → 强制跳转 `/login`

### 7.3 组件树

```
App.vue
├── NavBar.vue              # 顶部导航 (品牌+链接+用户+退出)
├── <router-view>
│   ├── LoginView.vue       # 登录/注册表单
│   ├── DashboardView.vue   # 看板 (statsGrid + 图表)
│   ├── HomeView.vue        # 诊断中心 (上传+检测+结果显示)
│   ├── HistoryView.vue     # 历史记录表格
│   ├── PatientsView.vue    # 病人 CRUD
│   ├── ProfileView.vue     # 个人信息编辑
│   ├── ApiKeysView.vue     # API Key 管理
│   └── AiChatView.vue      # AI 对话界面
├── AiChatWidget.vue        # 右下角浮窗 (所有页面可用)
└── PageLayout / CorrectionDialog / ImageHistoryDialog
```

### 7.4 检测结果展示流程 (HomeView)

```
1. 拖拽/选择文件 → filesList 更新
2. 自动调用生成预览:
   ├── .dcm → 前端 DicomParser 解析 + Canvas 渲染
   ├── .zip → 等待点击"开始检测"
   ├── .mhd + .raw → 调用 /generate_mhd_preview
   └── .jpg/.png/.npy → 直接显示
3. 点击"开始检测" → 分发:
   .dcm/.jpg/.png/.npy → /predict (multipart)
   .zip               → /predict_series (multipart)
   .mhd               → /predict (含 raw_file 字段)
4. 显示结果:
   - 原始影像 + AI掩膜叠加图
   - 恶性概率 (概率条)
   - Lung-RADS 等级卡片
   - 结节特征表 (数量/大小/密度/位置)
   - "AI修正"按钮 → CorrectionDialog
   - "生成报告"按钮 → 流式 SSE 生成
```

### 7.5 3D CT 查看器

前端通过以下数据渲染 3D 肺部模型：
1. `/get_series_volume/<id>` → int16 raw bytes → 构建 3D 纹理
2. `/get_volume_mesh/<id>` → 肺部表面 + 结节表面的顶点/面片
3. WebGL (Three.js 或自定义) 渲染半透明肺表面 + 红色结节标记

### 7.6 Axios 配置

```javascript
// main.js
axios.defaults.timeout = 120000  // 2分钟超时 (检测+报告生成较慢)

// 网络错误拦截
axios.interceptors.response.use(
  response => response,
  error => {
    if (!error.response) {
      // 无响应 = 后端不可达
      ElMessage.error('网络不可达：无法连接后端服务')
    }
    return Promise.reject(error)
  }
)
```

### 7.7 前端的 DICOM 解析

`utils/dicomParser.js` 用纯 JavaScript 在浏览器端解析 DICOM 文件：

1. 跳过 128 字节 preamble → 读 'DICM' 标记
2. 逐 Tag 解析 (group,element) → 提取 VR + 长度 + 值
3. 关键 Tag:
   - (0028,0010) Rows / (0028,0011) Columns → 图像尺寸
   - (0028,0030) PixelSpacing → 像素间距
   - (0028,1050/1051) WindowCenter/Width → 窗宽窗位
   - (7FE0,0010) PixelData → 原始像素
4. `renderDicomToCanvas()` → 窗宽窗位映射 → Canvas → 缩略图 DataURL

好处：用户上传 DICOM 后立刻看到预览，无需等待后端。

---

## 8. 数据库设计

### 8.1 表结构

**users** (用户表)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
employee_id     VARCHAR(50)   -- 工号 (登录用)
username        VARCHAR(100)  -- 用户名
email           VARCHAR(200)
phone           VARCHAR(20)
password        VARCHAR(255)  -- werkzeug hash
created_at      TIMESTAMP
```

**patients** (病人表)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
user_id         INT           -- FK → users
patient_id      VARCHAR(20)   -- P + 8位数字, UNIQUE
name            VARCHAR(100)  -- 姓名
gender          VARCHAR(10)   -- 男/女
age             INT
phone           VARCHAR(20)
address         VARCHAR(500)
lung_status     VARCHAR(500)  -- AI检测后的肺部状态 (如"可见结节，4A级可疑")
notes           TEXT
created_at      TIMESTAMP
```

**history** (检测记录表)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
user_id         INT           -- FK → users
patient_id      VARCHAR(20)   -- FK → patients
patient_name    VARCHAR(100)
filename        VARCHAR(500)  -- 上传文件名
diagnosis       VARCHAR(200)  -- 诊断结论
probability     FLOAT         -- 恶性概率 0-1
report_url      VARCHAR(500)  -- 报告图URL
report_text     TEXT          -- 完整报告 Markdown
report_file_url VARCHAR(500)  -- MD报告下载URL
report_pdf_url  VARCHAR(500)  -- PDF报告下载URL
series_id       VARCHAR(200)  -- 序列ID (3D检测)
detection_result JSON         -- 完整检测结果 (含 lung_report, mask_info等)
corrected_mask  BOOLEAN       -- 是否经过医生修正
is_archived     BOOLEAN       -- 是否归档
created_at      TIMESTAMP
```

**corrections** (掩膜修正记录)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
record_id       INT           -- FK → history
mask_size       INT           -- 修正后掩膜像素数
notes           TEXT          -- 医生备注
user_id         INT
created_at      TIMESTAMP
```

**user_api_keys** (用户API密钥)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
user_id         INT
provider_name   VARCHAR(50)   -- 'qwen' | 'deepseek'
api_key         VARCHAR(512)  -- 加密存储的API Key
UNIQUE(user_id, provider_name)
```

**api_usage_stats** (API使用统计)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
user_id         INT
provider_name   VARCHAR(50)
model_key       VARCHAR(50)
request_count   INT           -- 累计调用次数
total_tokens    INT           -- 累计消耗 token
UNIQUE(user_id, provider_name, model_key)
```

**chat_conversations** (AI对话)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
user_id         INT
title           VARCHAR(200)  -- 对话标题
provider_key    VARCHAR(50)   -- 使用的模型提供商
model_key       VARCHAR(50)   -- 使用的模型
created_at / updated_at TIMESTAMP
```

**chat_messages** (对话消息)
```sql
id              INT PRIMARY KEY AUTO_INCREMENT
conversation_id INT           -- FK → chat_conversations
role            VARCHAR(20)   -- 'user' | 'assistant'
content         TEXT
created_at      TIMESTAMP
```

### 8.2 关键数据流

```
检测完成 →
  1. INSERT INTO patients (若无匹配则自动创建)
  2. INSERT INTO history (含完整 detection_result JSON)
  3. UPDATE patients SET lung_status = "可见结节，4A级"

医生修正掩膜 →
  1. 更新 static/series/{id}/nodule_mask.npy
  2. 重新计算 SVM 概率
  3. UPDATE history SET detection_result (含 correction_history JSON数组)
  4. UPDATE patients SET lung_status

生成报告 →
  1. 读取 history + patients
  2. 调用 LLM API
  3. UPDATE history SET report_text, report_file_url, report_pdf_url
```

---

## 9. 部署指南

### 9.1 生产环境配置

```bash
# 1. 用 gunicorn 替代 Flask 开发服务器
gunicorn -w 4 -b 0.0.0.0:5000 app:app

# -w 4: 4个 worker 进程
# 注意: 每个 worker 都会加载一份模型 (4×~2GB = 8GB VRAM/内存)
# 如果内存不够，可用 --preload 让模型只加载一次后 fork
gunicorn -w 2 --preload -b 0.0.0.0:5000 app:app
```

### 9.2 前端生产构建

```bash
cd frontend
npm run build          # 输出到 frontend/dist/

# 方式A: Nginx 直接服务静态文件, API 反向代理
# 方式B: Flask 也 serve 静态文件 (适合小规模部署)
```

### 9.3 Nginx 配置示例

```nginx
server {
    listen 80;
    server_name your-domain.com;

    # 前端静态文件
    location / {
        root /path/to/frontend/dist;
        try_files $uri $uri/ /index.html;
    }

    # API 反向代理
    location /predict { proxy_pass http://127.0.0.1:5000; }
    location /login   { proxy_pass http://127.0.0.1:5000; }
    location /static  { proxy_pass http://127.0.0.1:5000; }
    # ... 其他路由
}
```

### 9.4 注意事项

- **上传大小限制：** CT ZIP 可达数百MB，已设置 `MAX_CONTENT_LENGTH = 500MB`
- **文件清理：** `uploads/` 和 `static/series/` 会持续增长，需定期清理
- **GPU 内存：** 每个 worker 一份模型，4 workers ≈ 8-12GB GPU RAM
- **报告字体：** PDF 中文需要 `C:\Windows\Fonts\msyh.ttc` (Windows) 或安装中文字体 (Linux)
- **API Key 安全：** 生产环境应从环境变量读取，不要硬编码在代码中 (当前 `report_generator.py` 有硬编码 Key)

---

## 10. 功能走查

### 10.1 登录注册

- 注册需填: 工号、用户名、邮箱、电话、密码 (>=6位)
- 登录用 工号 + 密码
- 敏感操作用 密码 二次验证 (归档密钥验证)
- 所有敏感信息通过 werkzeug `generate_password_hash` 加密

### 10.2 诊断中心

支持文件类型:
- **2D 影像：** .dcm, .jpg, .png, .bmp, .npy (2D)
- **3D 序列：** .zip (含DICOM切片), .mhd+.raw
- **3D 体积：** .npy (3D) → 取中间层

拖拽上传 → 自动预览 → 点击检测 → 返回结果卡片

### 10.3 3D CT 查看器

对序列检测结果:
- 肺部 3D 半透明渲染 (marching cubes)
- 结节标记红球 + 表面红色高亮
- MPR 三视图 (轴位/冠状/矢状)
- 逐层切片浏览 (含结节叠加)

### 10.4 AI 修正 (医生复核)

核心工作流:
1. 医生查看 AI 检测结果
2. 不满意 → 点击修正
3. 在 Canvas 上重新绘制掩膜 (画笔/橡皮擦)
4. 提交 → 系统重新计算 SVM 概率 + Lung-RADS
5. 修正历史完整保留 (原始→每次修正)

### 10.5 报告生成

- 点击生成 → SSE 流式展示 (实时看到 AI 写报告)
- 自动生成 MD + PDF 双格式
- PDF 包含: 封面、信息表、特征分析、概率条、建议清单
- 支持下载

### 10.6 AI 助手

- 右下角浮窗 (所有页面可用)
- 支持 Qwen (通义千问) 和 DeepSeek
- 多个模型可选 (Max/Pro/Flash)
- 对话历史保存
- API Key 由用户自己配置 (非共享)

### 10.7 数据看板

- 病人总数、诊断记录数
- Lung-RADS 分布 (饼图/柱状图)
- 年龄分布、性别统计
- 诊断趋势 (按月统计)
- 恶性概率分布
- 最近记录

---

## 附录 A: 关键技术细节

### A.1 窗宽窗位 (Windowing)

CT 值范围通常是 [-1000, 3000] HU (Hounsfield Unit)，但人眼只能区分 ~256 级灰度。窗宽窗位将感兴趣范围映射到 [0,255]：

```python
# 肺窗 (常用)
center = -600   # 窗位
width  = 1500   # 窗宽
img = np.clip(img, center - width/2, center + width/2)
img = (img - (center - width/2)) / width  # → [0,1]

# 纵隔窗 (看软组织)
center = 40, width = 350

# 骨窗 (看骨骼)
center = 400, width = 1800
```

本系统主要使用 **肺窗** 检测结节。

### A.2 MHD/RAW 文件处理

MHD 是元数据头文件，RAW 是原始二进制数据。`dicom_series_processor.py` 中的 `_load_mhd_volume()` 有特殊逻辑：

```python
# 问题: MHD 文件中的 ElementDataFile 可能是相对路径
# 解决: 读取 .mhd 内容 → 把相对路径改为绝对路径 → SimpleITK读取
```

### A.3 混合概率公式

```
P_final = 0.55 × P_svm + 0.45 × P_clinical(diameter)
```

权重来源：经验调优。可以按以下思路调整：
- 如果 SVM 训练数据量大且质量高 → 提高 SVM 权重
- 如果更关注安全性 (宁可假阳性不假阴性) → 提高 clinical 权重 (更保守)

### A.4 Gzip 压缩中间件

`app.py` 中的 `gzip_response` 自动压缩 > 1KB 的 JSON 响应：

```python
@app.after_request
def gzip_response(response):
    if response.content_type contains 'application/json'
       and response.content_length > 1024:
        # gzip compress
```

这对 `/get_volume_mesh` 等返回大量顶点数据的端点特别有用。

---

## 附录 B: 常见问题

**Q: 启动时卡住不动？**
A: 模型加载需要时间。检查 `model_seg/weights/` 和 `model_cls/*.pkl` 文件是否存在。

**Q: 检测返回 "U-Net分割失败"？**
A: 检查 PyTorch 是否正常安装，GPU/CUDA 是否可用 (CPU也能跑)。

**Q: MHD 上传报错 "缺少有效的RAW配套文件"？**
A: MHD 检测必须同时上传 .mhd 和 .raw 两个文件。raw_file 字段名区分大小写。

**Q: 中文在 PDF 中显示为方块？**
A: 需要安装中文字体。Windows 上确认 `C:\Windows\Fonts\msyh.ttc` 存在。Linux 上安装 `fonts-wqy-microhei`。

**Q: 3D 查看器加载很慢？**
A: `/get_volume_mesh` 首次调用需要 marching cubes 计算，耗时 5-30 秒。后续从 `mesh_cache.pkl` 读取，很快。

**Q: 如何更换 AI 模型？**
A: `/api-keys` 页面配置 Qwen 或 DeepSeek 的 API Key，报告生成和 AI 助手都会使用。
