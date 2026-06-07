# CTLungDetect — 肺结节智能检测系统

**CTLungDetect** is an AI-assisted diagnostic system for detecting and classifying lung nodules in CT images. It supports 2D slices, 3D DICOM series, MHD volumes, and NPY arrays, providing automated nodule segmentation, malignancy classification, and AI-generated diagnostic reports.

## Features

- **Multi-modal Input**: 2D images (DICOM / JPG / PNG / NPY), 3D CT series (ZIP), MHD volumes, 3D NPY
- **Nodule Segmentation**: Attention U-Net with attention gates for precise nodule boundary detection
- **Malignancy Classification**: Radiomics + ResNet-18 deep features + SVM classifier → Lung-RADS grading
- **AI Report Generation**: LLM-powered diagnostic reports (Qwen / DeepSeek) with PDF export
- **3D Visualization**: Volume reconstruction and 3D mesh generation for detected nodules
- **Physician Review**: Correction workflow for mask refinement and report revision
- **Patient Management**: History tracking, patient records, and dashboard statistics

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python Flask, PyTorch ≥ 2.0 |
| Frontend | Vue 3, Vite, Element Plus, Chart.js |
| Database | MySQL (PyMySQL) |
| AI Models | Attention U-Net (segmentation), ResNet-18 (features), SVM (classification) |
| Medical Imaging | pydicom, SimpleITK, pyradiomics, nibabel |
| LLM APIs | Qwen (DashScope), DeepSeek |

## Project Structure

```
CtLungDetect/
├── app.py                      # Flask backend (40+ API routes)
├── pipeline.py                 # Core 2D AI detection pipeline (7-step)
├── dicom_series_processor.py   # 3D CT series processing
├── report_generator.py         # AI report generation + PDF export
├── train_seg.py                # Attention U-Net training script
├── requirements.txt            # Python dependencies
│
├── model_seg/                  # Nodule segmentation model
│   ├── attention_unet.py       # Attention U-Net architecture
│   └── weights/                # Pre-trained weights (download separately)
│
├── model_cls/                  # Nodule classification model
│   ├── svm_classifier.py       # SVM classifier (radiomics + deep features)
│   ├── simulate_biopsy.py      # Virtual needle biopsy simulator
│   └── *.pkl                   # Trained SVM / Scaler / PCA models
│
├── preprocessing/              # CT preprocessing utilities
│   └── ct_preprocess.py        # Windowing, resampling, lung mask
│
├── frontend/                   # Vue 3 SPA frontend
│   └── src/
│       ├── views/              # Page components (8 views)
│       └── components/         # Reusable components
│
└── static/                     # Runtime-generated files (previews, reports)
```

## Quick Start

### Prerequisites

- Python 3.8+
- Node.js 18+ (for frontend)
- MySQL 5.7+

### 1. Clone and install dependencies

```bash
git clone https://github.com/mernsu/CTLungDetect.git
cd CTLungDetect

# Backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Frontend
cd frontend
npm install
```

### 2. Download model weights

Download `best_unet_model.pth` (Attention U-Net pre-trained weights) and place it in `model_seg/weights/`.

> The model weight file (~133 MB) is not included in this repository due to size limits. Contact the project maintainer or train the model using `train_seg.py` with the LUNA16 dataset.

### 3. Configure environment

Set the following environment variables (or create a `.env` file):

```bash
# Database
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=lung_db

# LLM API keys (for report generation)
export DASHSCOPE_API_KEY=your_qwen_api_key
export DEEPSEEK_API_KEY=your_deepseek_api_key
```

### 4. Initialize the database

```sql
CREATE DATABASE IF NOT EXISTS lung_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Tables are auto-created when the Flask app starts.

### 5. Run

```bash
# Terminal 1 — Backend
python app.py                    # http://127.0.0.1:5000

# Terminal 2 — Frontend
cd frontend
npm run dev                      # http://127.0.0.1:5173
```

## AI Detection Pipeline

The core 7-step pipeline in `pipeline.py`:

1. **Image Loading & Normalization** — Auto-detects file type, applies lung window (HU [-1350, 150])
2. **U-Net Segmentation** — Attention U-Net predicts nodule mask, filters noise
3. **Radiomics Feature Extraction** — pyradiomics extracts 93-D shape + texture features
4. **Deep Feature Extraction** — ResNet-18 extracts 512-D CNN features from ROI
5. **SVM Classification** — StandardScaler → PCA → SVM → malignancy probability
6. **Probability Fusion** — Weighted fusion of SVM probability and clinical prior
7. **Lung-RADS Grading** — 5-tier risk assessment (Category 1–4B)

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/predict` | POST | 2D image nodule detection |
| `/predict_series` | POST | 3D CT series detection |
| `/generate_report` | POST | AI report generation |
| `/generate_report_stream` | POST | Streaming report generation |
| `/download_report` | POST | Download report as PDF |
| `/get_series_volume` | POST | Get reconstructed 3D volume |
| `/get_volume_mesh` | POST | Get 3D mesh for visualization |
| `/submit_correction` | POST | Submit mask correction |
| `/get_dashboard_stats` | POST | Dashboard statistics |
| `/ai_chat` | POST | AI assistant conversation |

Full API documentation is available in [SYSTEM_GUIDE.md](SYSTEM_GUIDE.md).

## Training Your Own Model

To train the Attention U-Net from scratch:

1. Prepare the LUNA16 dataset (see `preprocessing/prepare_luna16.py`)
2. Run `python train_seg.py`
3. Trained weights are saved to `model_seg/weights/best_unet_model.pth`

For the SVM classifier, use `model_cls/batch_extract_features.py` to extract features, then train with scikit-learn.

## License

This project is for educational and research purposes. Clinical use requires appropriate medical device certification.

---

**CTLungDetect** — 基于 Attention U-Net 和 SVM 的肺部 CT 影像肺结节智能检测系统，支持多模态输入、结节分割、良恶性分类及 AI 辅助诊断报告生成。
