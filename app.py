from flask_cors import CORS
import os
import random
import string
import struct
import json
from datetime import datetime
import numpy as np
from pipeline import run_pipeline_api
from dicom_series_processor import (
    process_dicom_series, detect_existing_series, generate_dicom_preview,
    generate_npy_preview, generate_mhd_preview, process_mhd_series
)
from report_generator import generate_ai_report, save_report_to_file, save_report_to_pdf, get_report_download_url, generate_ai_report_stream
from flask import Flask, request, jsonify, send_from_directory, send_file, Response
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql
import traceback
import logging
import shutil
import requests

from model_cls.svm_classifier import SVMClassifier

_svm_clf = None

def _get_svm_classifier():
    global _svm_clf
    if _svm_clf is None:
        _svm_clf = SVMClassifier()
    return _svm_clf

def _clinical_prob_from_diameter(diameter_mm):
    if diameter_mm > 30:
        return 0.88
    elif diameter_mm > 20:
        return 0.72
    elif diameter_mm > 10:
        return 0.50
    elif diameter_mm > 5:
        return 0.25
    else:
        return 0.12

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'lung_db'),
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024
CORS(app)

import gzip
from io import BytesIO

@app.after_request
def gzip_response(response):
    if (response.content_type and 'application/json' in response.content_type
            and response.content_length is not None and response.content_length > 1024):
        try:
            content = response.get_data()
            gzipped = BytesIO()
            with gzip.GzipFile(fileobj=gzipped, mode='wb', compresslevel=4) as f:
                f.write(content)
            compressed = gzipped.getvalue()
            response.set_data(compressed)
            response.headers['Content-Encoding'] = 'gzip'
            response.headers['Content-Length'] = str(len(compressed))
        except Exception:
            logging.warning("gzip_response: 压缩响应失败，使用原始响应", exc_info=True)
    return response

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
STATIC_FOLDER = os.path.join(os.path.dirname(__file__), 'static')
SERIES_FOLDER = os.path.join(STATIC_FOLDER, 'series')
ARCHIVE_FOLDER = os.path.join(STATIC_FOLDER, 'archives')

for d in [UPLOAD_FOLDER, STATIC_FOLDER, SERIES_FOLDER, ARCHIVE_FOLDER]:
    os.makedirs(d, exist_ok=True)
    logging.info(f"确保目录存在: {d}")

AI_PROVIDERS = {
    "qwen": {
        "name": "Qwen (通义千问)",
        "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "env_key": "DASHSCOPE_API_KEY",
        "models": [
            {"key": "qwen-max", "name": "Qwen-Max", "description": "通义千问Max，适用于复杂医学报告生成"},
            {"key": "qwen3-32b", "name": "Qwen3-32B", "description": "320亿参数，平衡性能与效率"},
            {"key": "qwen3.6-flash", "name": "Qwen3.6-Flash", "description": "极速响应，适合日常快速报告"},
            {"key": "qwen3.6-plus", "name": "Qwen3.6-Plus", "description": "增强版，综合能力更强"},
            {"key": "qwen3-vl-flash", "name": "Qwen3-VL-Flash", "description": "多模态视觉语言，支持影像理解"}
        ]
    },
    "deepseek": {
        "name": "DeepSeek",
        "api_base": "https://api.deepseek.com/v1",
        "env_key": "DEEPSEEK_API_KEY",
        "models": [
            {"key": "deepseek-v4-flash", "name": "DeepSeek V4 Flash", "description": "快速响应，适合日常报告生成"},
            {"key": "deepseek-v4-pro", "name": "DeepSeek V4 Pro", "description": "深度推理，适合复杂病例分析"}
        ]
    }
}


def _get_all_models_flat():
    models = []
    for provider_key, provider in AI_PROVIDERS.items():
        for model in provider["models"]:
            models.append({
                "provider_key": provider_key,
                "provider_name": provider["name"],
                "model_key": model["key"],
                "model_name": model["name"],
                "description": model.get("description", ""),
                "api_base": provider["api_base"],
                "env_key": provider["env_key"]
            })
    return models


def _get_model_config(provider_key, model_key):
    provider = AI_PROVIDERS.get(provider_key)
    if not provider:
        return None
    model = next((m for m in provider["models"] if m["key"] == model_key), None)
    if not model:
        return None
    return {
        "provider_key": provider_key,
        "provider_name": provider["name"],
        "model_key": model["key"],
        "model_name": model["name"],
        "api_base": provider["api_base"],
        "env_key": provider["env_key"]
    }


def _ensure_db_tables():
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_api_keys (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    provider_name VARCHAR(50) NOT NULL,
                    api_key VARCHAR(512) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    UNIQUE KEY uk_user_provider (user_id, provider_name)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cursor.execute("SHOW COLUMNS FROM user_api_keys LIKE 'model_name'")
            if cursor.fetchone():
                logging.info("检测到旧表结构，正在迁移 model_name → provider_name...")
                cursor.execute("ALTER TABLE user_api_keys DROP INDEX uk_user_model")
                cursor.execute("ALTER TABLE user_api_keys CHANGE COLUMN model_name provider_name VARCHAR(50) NOT NULL")
                cursor.execute("ALTER TABLE user_api_keys ADD UNIQUE KEY uk_user_provider (user_id, provider_name)")
                logging.info("user_api_keys 表结构迁移完成")

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS api_usage_stats (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    provider_name VARCHAR(50) NOT NULL,
                    model_key VARCHAR(50) NOT NULL,
                    request_count INT DEFAULT 0,
                    total_tokens INT DEFAULT 0,
                    last_used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uk_user_provider_model (user_id, provider_name, model_key)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_conversations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    title VARCHAR(200) DEFAULT '新对话',
                    provider_key VARCHAR(50) DEFAULT 'qwen',
                    model_key VARCHAR(50) DEFAULT 'qwen-max',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_user_id (user_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    conversation_id INT NOT NULL,
                    role VARCHAR(20) NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_conversation_id (conversation_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
        conn.commit()
        conn.close()
        logging.info("数据库表 user_api_keys, api_usage_stats 已就绪")
    except Exception as e:
        logging.error(f"初始化数据库表失败: {e}")


def _migrate_default_api_keys():
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, username FROM users WHERE username = %s", ('勤劳的放射科助手',))
            user = cursor.fetchone()
            if not user:
                conn.close()
                logging.info("未找到'勤劳的放射科助手'用户，跳过API Key迁移")
                return

            user_id = user['id']
            cursor.execute(
                """INSERT INTO user_api_keys (user_id, provider_name, api_key)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE api_key = VALUES(api_key)""",
                (user_id, 'qwen', os.environ.get('DASHSCOPE_API_KEY', ''))
            )
        conn.commit()
        conn.close()
        logging.info(f"已为'勤劳的放射科助手'(id={user_id})迁移Qwen API Key")
    except Exception as e:
        logging.error(f"迁移API Key失败: {e}")


_ensure_db_tables()
_migrate_default_api_keys()

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')


@app.route('/register', methods=['POST'])
def register():
    data = request.json
    employee_id = data.get('employee_id', '').strip()
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    phone = data.get('phone', '').strip()
    password = data.get('password', '')
    confirm_password = data.get('confirm_password', '')

    if not all([employee_id, username, email, phone, password]):
        return jsonify({"success": False, "message": "所有字段均为必填"}), 400

    if password != confirm_password:
        return jsonify({"success": False, "message": "两次输入的密码不一致"}), 400

    if len(password) < 6:
        return jsonify({"success": False, "message": "密码长度不能少于6位"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            checks = [
                ("SELECT id FROM users WHERE employee_id = %s", (employee_id,), "该工号已被注册"),
                ("SELECT id FROM users WHERE username = %s", (username,), "该用户名已被注册"),
                ("SELECT id FROM users WHERE email = %s", (email,), "该邮箱已被注册"),
                ("SELECT id FROM users WHERE phone = %s", (phone,), "该电话号码已被注册"),
            ]
            for sql, params, msg in checks:
                cursor.execute(sql, params)
                if cursor.fetchone():
                    conn.close()
                    return jsonify({"success": False, "message": msg}), 400

            hashed_password = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO users (employee_id, username, email, phone, password) VALUES (%s, %s, %s, %s, %s)",
                (employee_id, username, email, phone, hashed_password)
            )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "注册成功"})
    except Exception as e:
        logging.error(f"注册失败: {e}")
        return jsonify({"success": False, "message": "注册失败，请稍后重试"}), 500


@app.route('/login', methods=['POST'])
def login():
    data = request.json
    employee_id = data.get('employee_id', '').strip()
    password = data.get('password', '')

    if not employee_id or not password:
        return jsonify({"success": False, "message": "工号和密码不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, employee_id, username, email, phone, password FROM users WHERE employee_id = %s",
                (employee_id,)
            )
            user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            return jsonify({
                "success": True,
                "user_id": user['id'],
                "employee_id": user['employee_id'],
                "username": user['username'],
                "email": user['email'],
                "phone": user['phone']
            })
        else:
            return jsonify({"success": False, "message": "工号或密码错误"}), 401
    except Exception as e:
        logging.error(f"登录失败: {e}")
        return jsonify({"success": False, "message": "登录失败，请稍后重试"}), 500


@app.route('/get_user_info', methods=['POST'])
def get_user_info():
    data = request.json
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({"success": False, "error": "用户ID不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, employee_id, username, email, phone, created_at FROM users WHERE id = %s", (user_id,))
            user = cursor.fetchone()
        conn.close()

        if user:
            if user['created_at']:
                user['created_at'] = user['created_at'].strftime('%Y-%m-%d %H:%M:%S')
            return jsonify({"success": True, "user": user})
        else:
            return jsonify({"success": False, "error": "用户不存在"}), 404
    except Exception as e:
        logging.error(f"获取用户信息失败: {e}")
        return jsonify({"success": False, "error": "服务器内部错误"}), 500


@app.route('/update_user_info', methods=['POST'])
def update_user_info():
    data = request.json
    user_id = data.get('user_id')
    email = data.get('email', '').strip()
    phone = data.get('phone', '').strip()

    if not user_id or not email or not phone:
        return jsonify({"success": False, "error": "所有字段均为必填"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM users WHERE email = %s AND id != %s", (email, user_id))
            if cursor.fetchone():
                conn.close()
                return jsonify({"success": False, "error": "该邮箱已被其他用户使用"}), 400

            cursor.execute("SELECT id FROM users WHERE phone = %s AND id != %s", (phone, user_id))
            if cursor.fetchone():
                conn.close()
                return jsonify({"success": False, "error": "该电话号码已被其他用户使用"}), 400

            cursor.execute("UPDATE users SET email = %s, phone = %s WHERE id = %s", (email, phone, user_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "用户信息更新成功"})
    except Exception as e:
        logging.error(f"更新用户信息失败: {e}")
        return jsonify({"success": False, "error": "服务器内部错误"}), 500


@app.route('/change_password', methods=['POST'])
def change_password():
    data = request.json
    user_id = data.get('user_id')
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')

    if not user_id or not old_password or not new_password:
        return jsonify({"success": False, "message": "所有字段均为必填"}), 400

    if len(new_password) < 6:
        return jsonify({"success": False, "message": "新密码长度不能少于6位"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT password FROM users WHERE id = %s", (user_id,))
            user = cursor.fetchone()

            if not user or not check_password_hash(user['password'], old_password):
                conn.close()
                return jsonify({"success": False, "message": "原密码错误"}), 400

            cursor.execute("UPDATE users SET password = %s WHERE id = %s",
                          (generate_password_hash(new_password), user_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "密码修改成功"})
    except Exception as e:
        logging.error(f"修改密码失败: {e}")
        return jsonify({"success": False, "message": "修改失败，请稍后重试"}), 500


def generate_patient_id():
    return 'P' + ''.join(random.choices(string.digits, k=8))


def _save_to_db(user_id, filename, diagnosis, probability, report_url, patient_name='空', patient_id=None, gender='空', age=0, series_id=None, detection_result=None):
    """Save detection result to database, return history_id"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        history_id = None
        with conn.cursor() as cursor:
            valid_user_id = user_id if user_id and user_id != 'None' else None

            final_patient_id = patient_id
            
            if final_patient_id and valid_user_id:
                cursor.execute("SELECT id, patient_id FROM patients WHERE user_id = %s AND patient_id = %s",
                             (valid_user_id, final_patient_id))
                existing = cursor.fetchone()
                if existing:
                    final_patient_id = existing['patient_id']
                else:
                    final_patient_id = None
            
            if not final_patient_id and valid_user_id and patient_name and patient_name != '空':
                cursor.execute("SELECT id, patient_id FROM patients WHERE user_id = %s AND name = %s",
                             (valid_user_id, patient_name))
                existing = cursor.fetchone()
                if existing:
                    final_patient_id = existing['patient_id']

            if not final_patient_id and valid_user_id:
                if not patient_name or patient_name == '空':
                    patient_name = '未命名患者'
                final_patient_id = generate_patient_id()
                cursor.execute(
                    "INSERT INTO patients (user_id, patient_id, name, gender, age) VALUES (%s, %s, %s, %s, %s)",
                    (valid_user_id, final_patient_id, patient_name, gender, int(age) if age else 0)
                )

            import json as _json
            detection_json = None
            if detection_result:
                save_keys = ['has_nodule', 'diagnosis', 'probability', 'lung_report', 'mask_info', 'image_stats', 'series_mode', 'series_id']
                filtered = {k: detection_result[k] for k in save_keys if k in detection_result}
                detection_json = _json.dumps(filtered, ensure_ascii=False, default=str)

            cursor.execute(
                """INSERT INTO history 
                   (user_id, patient_id, patient_name, filename, diagnosis, probability, report_url, series_id, detection_result) 
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (valid_user_id, final_patient_id, patient_name, filename, diagnosis,
                 float(probability), report_url, series_id, detection_json)
            )
            history_id = cursor.lastrowid
        conn.commit()
        conn.close()
        if history_id and series_id:
            _archive_nodule_mask(history_id, series_id)
        return history_id
    except Exception as e:
        logging.error(f"数据库保存失败: {e}")
        return None


def _archive_nodule_mask(history_id, series_id):
    if not history_id or not series_id:
        return
    try:
        mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
        if not os.path.exists(mask_path):
            return
        archive_dir = os.path.join(ARCHIVE_FOLDER, str(history_id))
        os.makedirs(archive_dir, exist_ok=True)
        shutil.copy2(mask_path, os.path.join(archive_dir, 'nodule_mask.npy'))
        logging.info(f"[archive] mask saved for history_id={history_id}, series_id={series_id}")
    except Exception as e:
        logging.error(f"[archive] failed to save mask: {e}")


def _update_patient_status(user_id, patient_name, patient_id, lung_status, last_history_id=None, last_series_id=None):
    """Update patient lung status after detection - new status overwrites old"""
    try:
        if not user_id or user_id == 'None':
            return
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            if patient_id:
                cursor.execute(
                    "UPDATE patients SET lung_status = %s WHERE user_id = %s AND patient_id = %s",
                    (lung_status, user_id, patient_id)
                )
            elif patient_name and patient_name != '空':
                cursor.execute(
                    "UPDATE patients SET lung_status = %s WHERE user_id = %s AND name = %s",
                    (lung_status, user_id, patient_name)
                )
        conn.commit()
        conn.close()
    except Exception as e:
        logging.error(f"更新患者肺部状态失败: {e}")


@app.route('/predict', methods=['POST'])
def predict():
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "没有文件上传"}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({"success": False, "error": "文件名为空"}), 400

    patient_name = request.form.get('patient_name', '空')
    patient_id = request.form.get('patient_id', None)
    gender = request.form.get('gender', '空')
    age = request.form.get('age', 0)
    user_id = request.form.get('user_id', None)

    allowed_ext = ('.npy', '.dcm', '.dicom', '.ima', '.jpg', '.jpeg', '.png', '.bmp', '.mhd')
    if not file.filename.lower().endswith(allowed_ext):
        return jsonify({"success": False, "error": "不支持的文件格式"}), 400

    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(file_path)

    # 保存对应的 .raw 文件（如果上传了）
    if 'raw_file' in request.files:
        raw_file = request.files['raw_file']
        if raw_file.filename and raw_file.filename.lower().endswith('.raw'):
            raw_path = os.path.join(UPLOAD_FOLDER, raw_file.filename)
            raw_file.save(raw_path)
            logging.info(f"预测时保存RAW文件: {raw_path}")
            if file.filename.lower().endswith('.mhd'):
                try:
                    mhd_path = os.path.join(UPLOAD_FOLDER, file.filename)
                    with open(mhd_path, 'r', encoding='utf-8', errors='ignore') as f:
                        mhd_text = f.read()
                    lines = mhd_text.splitlines()
                    for idx, line in enumerate(lines):
                        if line.strip().startswith('ElementDataFile'):
                            lines[idx] = f'ElementDataFile = {raw_file.filename}'
                            break
                    with open(mhd_path, 'w', encoding='utf-8') as f:
                        f.write('\n'.join(lines))
                    logging.info(f"已重写MHD中的ElementDataFile为: {raw_file.filename}")
                except Exception as raw_fix_err:
                    logging.warning(f"重写MHD RAW路径失败: {raw_fix_err}")
        else:
            return jsonify({"success": False, "error": "MHD文件缺少有效的RAW配套文件"}), 400
    elif file.filename.lower().endswith('.mhd'):
        return jsonify({"success": False, "error": "MHD文件必须同时上传对应的RAW文件"}), 400

    try:
        if file.filename.lower().endswith('.mhd'):
            # MHD 具备完整 3D 体数据时，优先走序列级检测，生成体积、3D掩膜与多视图预览
            result = process_mhd_series(file_path)
            if result is None:
                return jsonify({
                    "success": False,
                    "error": "MHD序列检测失败：返回结果为空",
                    "has_nodule": False,
                    "diagnosis": "检测失败",
                    "probability": 0.0
                }), 500
            if result.get('success'):
                result['mhd_metadata'] = result.get('metadata', {})
                result['series_mode'] = '3d'
            else:
                # 兜底：至少输出单张预览，避免完全不可用
                mhd_result = generate_mhd_preview(file_path)
                if mhd_result and mhd_result.get('success'):
                    temp_npy_path = mhd_result.get('temp_npy_path')
                    if temp_npy_path and os.path.exists(temp_npy_path):
                        fallback = run_pipeline_api(temp_npy_path)
                        if fallback:
                            fallback['mhd_metadata'] = mhd_result.get('metadata', {})
                            fallback['series_mode'] = '2d-fallback'
                            result = fallback
                if not result.get('success'):
                    return jsonify(result), 500
        else:
            result = run_pipeline_api(file_path)

        if result is None:
            return jsonify({
                "success": False,
                "error": "检测失败：返回结果为空",
                "has_nodule": False,
                "diagnosis": "检测失败",
                "probability": 0.0
            }), 500

        history_id = None
        if result.get('success'):
            history_id = _save_to_db(
                user_id=user_id,
                filename=file.filename,
                diagnosis=result['diagnosis'],
                probability=result['probability'],
                report_url=result['report_url'],
                patient_name=patient_name,
                patient_id=patient_id,
                gender=gender,
                age=age,
                detection_result=result
            )
            lung_report = result.get('lung_report') or {}
            nodule_status = lung_report.get('nodule_status_text', '未知')
            lung_rads = lung_report.get('lung_rads_text', '未知')
            new_lung_status = f"{nodule_status}，{lung_rads}"
            _update_patient_status(user_id, patient_name, patient_id, new_lung_status, history_id, result.get('series_id'))

        result['history_id'] = history_id
        return jsonify(result)
    except Exception as e:
        logging.error(f"检测失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": f"检测失败: {str(e)}",
            "has_nodule": False,
            "diagnosis": "检测失败",
            "probability": 0.0
        }), 500


@app.route('/upload_ct_preview', methods=['POST'])
def upload_ct_preview():
    """上传CT序列zip并提取体积数据用于预览（不进行AI检测）"""
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "没有文件上传"}), 400

    file = request.files['file']
    user_id = request.form.get('user_id', None)

    if not file.filename or not file.filename.lower().endswith('.zip'):
        return jsonify({"success": False, "error": "请上传ZIP压缩包"}), 400

    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(file_path)

    try:
        result = process_dicom_series(file_path, skip_detection=True)

        if result is None:
            return jsonify({
                "success": False,
                "error": "CT序列数据提取失败",
            }), 500

        if result.get('success'):
            result['preview_url_v3d'] = f'/static/viewer3d.html?series_id={result["series_id"]}'
            result['preview_url_mesh'] = f'/static/viewer3d_mesh.html?series_id={result["series_id"]}'

        return jsonify(result)
    except Exception as e:
        logging.error(f"CT序列预览提取失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": f"CT序列预览提取失败: {str(e)}",
        }), 500


@app.route('/detect_series/<series_id>', methods=['POST'])
def detect_series(series_id):
    """对已上传的CT序列运行AI检测"""
    series_dir = os.path.join(SERIES_FOLDER, series_id)
    if not os.path.exists(series_dir):
        return jsonify({"success": False, "error": "序列不存在，请先上传"}), 404

    # 检查mesh缓存是否需要刷新
    cache_path = os.path.join(series_dir, 'mesh_cache.pkl')
    if os.path.exists(cache_path):
        try:
            os.remove(cache_path)
        except:
            pass

    user_id = request.form.get('user_id', None)
    patient_name = request.form.get('patient_name', '空')
    patient_id = request.form.get('patient_id', None)
    gender = request.form.get('gender', '空')
    age = request.form.get('age', 0)

    try:
        result = detect_existing_series(series_id)

        if result is None:
            return jsonify({
                "success": False,
                "error": "CT序列检测失败：返回结果为空",
                "has_nodule": False
            }), 500

        if result.get('success'):
            diagnosis = result.get('diagnosis', 'CT序列检测完成')
            probability = result.get('probability', 0.0)
            report_url = result.get('report_url', f"/static/series/{series_id}/preview.json")

            history_id = _save_to_db(
                user_id=user_id,
                filename=f"{series_id}.zip",
                diagnosis=diagnosis,
                probability=probability,
                report_url=report_url,
                patient_name=patient_name,
                patient_id=patient_id,
                gender=gender,
                age=age,
                series_id=series_id,
                detection_result=result
            )

            lung_report = result.get('lung_report') or {}
            if lung_report:
                nodule_status = lung_report.get('nodule_status_text', '未知')
                lung_rads = lung_report.get('lung_rads_text', '未知')
                new_lung_status = f"{nodule_status}，{lung_rads}"
                _update_patient_status(user_id, patient_name, patient_id, new_lung_status, history_id, series_id)

            result['history_id'] = history_id

        return jsonify(result)
    except Exception as e:
        logging.error(f"CT序列检测失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": f"CT序列检测失败: {str(e)}",
            "has_nodule": False
        }), 500


@app.route('/predict_series', methods=['POST'])
def predict_series():
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "没有文件上传"}), 400

    file = request.files['file']
    patient_name = request.form.get('patient_name', '空')
    patient_id = request.form.get('patient_id', None)
    gender = request.form.get('gender', '空')
    age = request.form.get('age', 0)
    user_id = request.form.get('user_id', None)

    if not file.filename or not file.filename.lower().endswith('.zip'):
        return jsonify({"success": False, "error": "请上传ZIP压缩包"}), 400

    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(file_path)

    try:
        result = process_dicom_series(file_path)
        
        if result is None:
            return jsonify({
                "success": False,
                "error": "CT序列处理失败：返回结果为空",
                "has_nodule": False
            }), 500

        if result.get('success'):
            series_id = result['series_id']
            # 使用AI检测的诊断结果
            diagnosis = result.get('diagnosis', 'CT序列检测完成')
            probability = result.get('probability', 0.0)
            report_url = result.get('report_url', f"/static/series/{series_id}/preview.json")
            
            history_id = _save_to_db(
                user_id=user_id,
                filename=file.filename,
                diagnosis=diagnosis,
                probability=probability,
                report_url=report_url,
                patient_name=patient_name,
                patient_id=patient_id,
                gender=gender,
                age=age,
                series_id=series_id,
                detection_result=result
            )
            
            # 更新患者肺部状态
            lung_report = result.get('lung_report') or {}
            if lung_report:
                nodule_status = lung_report.get('nodule_status_text', '未知')
                lung_rads = lung_report.get('lung_rads_text', '未知')
                new_lung_status = f"{nodule_status}，{lung_rads}"
                _update_patient_status(user_id, patient_name, patient_id, new_lung_status, history_id, series_id)
            
            result['history_id'] = history_id

        return jsonify(result)
    except Exception as e:
        logging.error(f"CT序列检测失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": f"CT序列检测失败: {str(e)}",
            "has_nodule": False
        }), 500


@app.route('/get_series_preview/<series_id>', methods=['GET'])
def get_series_preview(series_id):
    preview_path = os.path.join(SERIES_FOLDER, series_id, 'preview.json')
    if os.path.exists(preview_path):
        try:
            with open(preview_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return jsonify(data)
        except json.JSONDecodeError as e:
            logging.error(f"[get_series_preview] JSON解析失败 {preview_path}: {e}")
            return jsonify({"success": False, "error": f"预览数据格式错误: {str(e)}"}), 500
        except UnicodeDecodeError as e:
            logging.error(f"[get_series_preview] 编码错误 {preview_path}: {e}")
            return jsonify({"success": False, "error": f"预览文件编码异常: {str(e)}"}), 500
        except OSError as e:
            logging.error(f"[get_series_preview] 文件读取错误 {preview_path}: {e}")
            return jsonify({"success": False, "error": f"无法读取预览文件: {str(e)}"}), 500
        except Exception as e:
            logging.error(f"[get_series_preview] 未知错误 {preview_path}: {e}", exc_info=True)
            return jsonify({"success": False, "error": f"加载预览数据失败: {str(e)}"}), 500

    volume_path = os.path.join(SERIES_FOLDER, series_id, 'volume.npy')
    if not os.path.exists(volume_path):
        return jsonify({"success": False, "error": "体数据不存在，请先上传CT序列"}), 404

    try:
        volume = np.load(volume_path, allow_pickle=False)
        metadata_path = os.path.join(SERIES_FOLDER, series_id, 'metadata.json')
        metadata = {}
        if os.path.exists(metadata_path):
            try:
                with open(metadata_path, 'r') as f:
                    metadata = json.load(f)
            except:
                pass

        preview_data = {
            "series_id": series_id,
            "metadata": metadata or {"shape": list(volume.shape), "rows": volume.shape[1], "cols": volume.shape[2], "num_slices": volume.shape[0]},
            "lung_report": {"nodule_status": 0, "nodule_status_text": "待检测", "lung_rads_text": "待检测"},
            "ai_detection": {"has_nodule": False, "diagnosis": "待检测", "probability": 0},
            "nodule_overlays": {},
            "previews": {}
        }
        with open(preview_path, 'w') as f:
            json.dump(preview_data, f, indent=2)

        return jsonify(preview_data)
    except Exception as e:
        return jsonify({"success": False, "error": f"无法读取体数据: {str(e)}"}), 500


def _read_npy_raw(filepath, dtype_out=None):
    """Read .npy file and return plain raw array bytes.

    This avoids exposing the .npy header and guarantees an even byte length
    for int16 volumes in the browser.
    """
    arr = np.load(filepath, allow_pickle=False)
    if dtype_out == 'int16':
        arr = arr.astype(np.int16, copy=False)
    elif dtype_out == 'uint8':
        arr = arr.astype(np.uint8, copy=False)
    return np.ascontiguousarray(arr).tobytes()


@app.route('/get_series_volume/<series_id>', methods=['GET'])
def get_series_volume(series_id):
    volume_path = os.path.join(SERIES_FOLDER, series_id, 'volume.npy')
    if os.path.exists(volume_path):
        raw = _read_npy_raw(volume_path, dtype_out='int16')
        return Response(raw, mimetype='application/octet-stream', direct_passthrough=True)
    return jsonify({"success": False, "error": "体积数据不存在"}), 404


@app.route('/get_series_mask/<series_id>', methods=['GET'])
def get_series_mask(series_id):
    mask_path = os.path.join(SERIES_FOLDER, series_id, 'mask.npy')
    if os.path.exists(mask_path):
        raw = _read_npy_raw(mask_path, dtype_out='uint8')
        return Response(raw, mimetype='application/octet-stream', direct_passthrough=True)
    return jsonify({"success": False, "error": "掩膜数据不存在"}), 404


@app.route('/get_series_nodule_mask/<series_id>', methods=['GET'])
def get_series_nodule_mask(series_id):
    history_id = request.args.get('history_id')
    nodule_mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
    if not os.path.exists(nodule_mask_path) and history_id:
        archive_path = os.path.join(ARCHIVE_FOLDER, str(history_id), 'nodule_mask.npy')
        if os.path.exists(archive_path):
            nodule_mask_path = archive_path
    if os.path.exists(nodule_mask_path):
        try:
            arr = np.load(nodule_mask_path, allow_pickle=False)
            unique_vals = np.unique(arr)
            if len(unique_vals) > 2:
                arr = (arr > 0).astype(np.uint8) * 255
            else:
                arr = arr.astype(np.uint8)
            return Response(np.ascontiguousarray(arr).tobytes(),
                          mimetype='application/octet-stream', direct_passthrough=True)
        except Exception as e:
            print(f"读取结节掩膜失败 {nodule_mask_path}: {e}")
            return jsonify({"success": False, "error": f"读取结节掩膜失败: {str(e)}"}), 500
    return jsonify({"success": False, "error": "结节掩膜数据不存在"}), 404


@app.route('/debug_nodule_mask/<series_id>', methods=['GET'])
def debug_nodule_mask(series_id):
    nodule_mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
    if not os.path.exists(nodule_mask_path):
        return jsonify({"success": False, "error": "结节掩膜文件不存在", "path": nodule_mask_path})
    try:
        arr = np.load(nodule_mask_path, allow_pickle=False)
        non_zero = int(np.count_nonzero(arr))
        return jsonify({
            "success": True,
            "path": nodule_mask_path,
            "shape": list(arr.shape),
            "dtype": str(arr.dtype),
            "non_zero": non_zero,
            "total": int(arr.size),
            "file_size_bytes": os.path.getsize(nodule_mask_path)
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e), "path": nodule_mask_path})


@app.route('/debug_preview_overlays/<series_id>', methods=['GET'])
def debug_preview_overlays(series_id):
    preview_path = os.path.join(SERIES_FOLDER, series_id, 'preview.json')
    if not os.path.exists(preview_path):
        return jsonify({"success": False, "error": "preview.json 不存在", "path": preview_path})
    try:
        with open(preview_path, 'r') as f:
            data = json.load(f)
        nodule_overlays = data.get('nodule_overlays', None)
        overlay_files_exist = {}
        if nodule_overlays:
            for slice_idx, url in nodule_overlays.items():
                filename = os.path.basename(url)
                filepath = os.path.join(SERIES_FOLDER, series_id, filename)
                overlay_files_exist[slice_idx] = {
                    "url": url,
                    "exists": os.path.exists(filepath),
                    "size_bytes": os.path.getsize(filepath) if os.path.exists(filepath) else 0
                }
        return jsonify({
            "success": True,
            "has_nodule_overlays_key": nodule_overlays is not None,
            "nodule_overlays_count": len(nodule_overlays) if nodule_overlays else 0,
            "nodule_overlays": nodule_overlays,
            "overlay_files_exist": overlay_files_exist,
            "ai_detection": data.get('ai_detection', {})
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e), "path": preview_path})


@app.route('/get_series_slice_image/<series_id>/<int:slice_idx>', methods=['GET'])
def get_series_slice_image(series_id, slice_idx):
    import cv2
    volume_path = os.path.join(SERIES_FOLDER, series_id, 'volume.npy')
    if not os.path.exists(volume_path):
        return jsonify({"success": False, "error": "体数据不存在"}), 404

    try:
        volume = np.load(volume_path, allow_pickle=False)
    except Exception as e:
        return jsonify({"success": False, "error": f"读取体数据失败: {str(e)}"}), 500

    if slice_idx < 0 or slice_idx >= volume.shape[0]:
        return jsonify({"success": False, "error": f"切片索引越界: {slice_idx}, 范围 0-{volume.shape[0]-1}"}), 400

    center = request.args.get('center', -600, type=float)
    width = request.args.get('width', 1500, type=float)
    overlay_mode = request.args.get('overlay', 'mask', type=str)
    history_id = request.args.get('history_id')

    slice_img = volume[slice_idx].astype(np.float32)
    img_min = center - width / 2
    img_max = center + width / 2
    slice_windowed = np.clip(slice_img, img_min, img_max)
    slice_windowed = ((slice_windowed - img_min) / width * 255).astype(np.uint8)

    overlay_rgb = cv2.cvtColor(slice_windowed, cv2.COLOR_GRAY2RGB)

    if overlay_mode != 'none':
        nodule_mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
        if not os.path.exists(nodule_mask_path) and history_id:
            archive_mask_path = os.path.join(ARCHIVE_FOLDER, str(history_id), 'nodule_mask.npy')
            if os.path.exists(archive_mask_path):
                nodule_mask_path = archive_mask_path
                logging.info(f"[get_series_slice_image] using archive mask for history_id={history_id}")
        if os.path.exists(nodule_mask_path):
            try:
                nodule_mask = np.load(nodule_mask_path, allow_pickle=False)
                if slice_idx < nodule_mask.shape[0]:
                    mask_slice = nodule_mask[slice_idx]
                    if mask_slice.any():
                        alpha = 0.4
                        mask_3c = np.stack([mask_slice, mask_slice, mask_slice], axis=-1).astype(np.float32)
                        nodule_color = np.array([239, 100, 97], dtype=np.float32)
                        overlay_rgb = (overlay_rgb.astype(np.float32) * (1 - alpha) + mask_3c * nodule_color * alpha).astype(np.uint8)
            except Exception as e:
                print(f"读取结节掩膜失败: {e}")

    _, buf = cv2.imencode('.png', cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
    return Response(buf.tobytes(), mimetype='image/png')


@app.route('/check_mesh_cache/<series_id>', methods=['GET'])
def check_mesh_cache(series_id):
    cache_path = os.path.join(SERIES_FOLDER, series_id, 'mesh_cache.pkl')
    volume_path = os.path.join(SERIES_FOLDER, series_id, 'volume.npy')
    mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')

    cached = False
    fresh = False
    if os.path.exists(cache_path):
        try:
            mtime_vol = os.path.getmtime(volume_path)
            mtime_cache = os.path.getmtime(cache_path)
            mtime_mask = os.path.getmtime(mask_path) if os.path.exists(mask_path) else 0
            cached = True
            fresh = (mtime_cache >= mtime_vol and mtime_cache >= mtime_mask)
        except Exception:
            pass

    has_volume = os.path.exists(volume_path)
    return jsonify({
        "success": True,
        "sid": series_id,
        "cached": cached,
        "fresh": fresh,
        "has_volume": has_volume
    })


@app.route('/get_nodule_slice_overlay/<series_id>/<int:nodule_id>/<int:slice_idx>', methods=['GET'])
def get_nodule_slice_overlay(series_id, nodule_id, slice_idx):
    import cv2
    volume_path = os.path.join(SERIES_FOLDER, series_id, 'volume.npy')
    nodule_mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
    history_id = request.args.get('history_id')
    if not os.path.exists(nodule_mask_path) and history_id:
        archive_path = os.path.join(ARCHIVE_FOLDER, str(history_id), 'nodule_mask.npy')
        if os.path.exists(archive_path):
            nodule_mask_path = archive_path
    if not os.path.exists(volume_path):
        return jsonify({"success": False, "error": "体数据不存在"}), 404
    if not os.path.exists(nodule_mask_path):
        return jsonify({"success": False, "error": "结节掩膜不存在"}), 404

    try:
        volume = np.load(volume_path, allow_pickle=False)
        nodule_mask = np.load(nodule_mask_path, allow_pickle=False)
    except Exception as e:
        return jsonify({"success": False, "error": f"读取数据失败: {str(e)}"}), 500

    if slice_idx < 0 or slice_idx >= volume.shape[0]:
        return jsonify({"success": False, "error": f"切片索引越界: {slice_idx}, 范围 0-{volume.shape[0]-1}"}), 400

    center = request.args.get('center', -600, type=float)
    width = request.args.get('width', 1500, type=float)

    slice_img = volume[slice_idx].astype(np.float32)
    img_min = center - width / 2
    img_max = center + width / 2
    slice_windowed = np.clip(slice_img, img_min, img_max)
    slice_windowed = ((slice_windowed - img_min) / width * 255).astype(np.uint8)
    overlay_rgb = cv2.cvtColor(slice_windowed, cv2.COLOR_GRAY2RGB)

    if slice_idx < nodule_mask.shape[0]:
        mask_slice = nodule_mask[slice_idx]
        nodule_binary = (mask_slice == nodule_id).astype(np.uint8) * 255
        if nodule_binary.any():
            alpha = 0.5
            mask_3c = np.stack([nodule_binary, nodule_binary, nodule_binary], axis=-1).astype(np.float32)
            nodule_color = np.array(np.array([239, 100, 97], dtype=np.float32))
            overlay_rgb = (overlay_rgb.astype(np.float32) * (1 - alpha * mask_3c / 255.0) + mask_3c * nodule_color * (alpha / 255.0)).astype(np.uint8)
            contour = cv2.Canny(nodule_binary, 100, 200)
            if contour.any():
                overlay_rgb[contour > 0] = [255, 255, 0]

    _, buf = cv2.imencode('.png', cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
    return Response(buf.tobytes(), mimetype='image/png')


@app.route('/get_nodule_slice_list/<series_id>/<int:nodule_id>', methods=['GET'])
def get_nodule_slice_list(series_id, nodule_id):
    history_id = request.args.get('history_id')
    nodule_mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
    if not os.path.exists(nodule_mask_path) and history_id:
        archive_path = os.path.join(ARCHIVE_FOLDER, str(history_id), 'nodule_mask.npy')
        if os.path.exists(archive_path):
            nodule_mask_path = archive_path
    if not os.path.exists(nodule_mask_path):
        return jsonify({"success": False, "error": "结节掩膜不存在"}), 404

    try:
        nodule_mask = np.load(nodule_mask_path, allow_pickle=False)
    except Exception as e:
        return jsonify({"success": False, "error": f"读取掩膜失败: {str(e)}"}), 500

    slices_with_nodule = []
    for s in range(nodule_mask.shape[0]):
        if np.any(nodule_mask[s] == nodule_id):
            slices_with_nodule.append(s)

    max_slice = int(nodule_mask.shape[0]) - 1
    return jsonify({
        "success": True,
        "nodule_id": nodule_id,
        "total_slices": int(nodule_mask.shape[0]),
        "max_slice": max_slice,
        "slices_with_nodule": slices_with_nodule,
        "first_slice": slices_with_nodule[0] if slices_with_nodule else 0,
        "last_slice": slices_with_nodule[-1] if slices_with_nodule else max_slice
    })


@app.route('/get_volume_mesh/<series_id>', methods=['GET'])
def get_volume_mesh(series_id):
    from skimage.measure import marching_cubes
    from scipy import ndimage

    history_id = request.args.get('history_id')

    volume_path = os.path.join(SERIES_FOLDER, series_id, 'volume.npy')
    if not os.path.exists(volume_path):
        return jsonify({"success": False, "error": "体数据不存在"}), 404

    mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
    archive_mask_path = None
    if not os.path.exists(mask_path) and history_id:
        archive_mask_path = os.path.join(ARCHIVE_FOLDER, str(history_id), 'nodule_mask.npy')
        if os.path.exists(archive_mask_path):
            mask_path = archive_mask_path
            logging.info(f"[get_volume_mesh] using archive mask for history_id={history_id}")
    metadata_path = os.path.join(SERIES_FOLDER, series_id, 'metadata.json')
    cache_path = os.path.join(SERIES_FOLDER, series_id, 'mesh_cache.pkl')

    if os.path.exists(cache_path):
        try:
            import pickle
            mtime_vol = os.path.getmtime(volume_path)
            mtime_cache = os.path.getmtime(cache_path)
            mtime_mask = os.path.getmtime(mask_path) if os.path.exists(mask_path) else 0
            mtime_app = os.path.getmtime(__file__)
            if mtime_cache >= mtime_vol and mtime_cache >= mtime_mask and mtime_cache >= mtime_app:
                with open(cache_path, 'rb') as f:
                    cached = pickle.load(f)
                logging.info(f"[get_volume_mesh] cache hit, returning directly")
                resp_data = json.dumps(cached, allow_nan=False)
                return Response(resp_data, mimetype='application/json')
            else:
                logging.info(f"[get_volume_mesh] cache stale, regenerating")
        except Exception:
            pass

    try:
        volume = np.load(volume_path, allow_pickle=False)
    except Exception as e:
        return jsonify({"success": False, "error": f"读取体数据失败: {str(e)}"}), 500

    vol_z, vol_y, vol_x = volume.shape
    logging.info(f"[get_volume_mesh] raw volume shape = ({vol_z}, {vol_y}, {vol_x})")

    spz, spy, spx = 1.0, 1.0, 1.0
    if os.path.exists(metadata_path):
        try:
            with open(metadata_path, 'r') as f:
                meta = json.load(f)
            raw_sp = meta.get('spacing', [1.0, 1.0, 1.0])
            if len(raw_sp) >= 3:
                spz = float(raw_sp[0])
                spy = float(raw_sp[1])
                spx = float(raw_sp[2])
        except Exception:
            pass
    logging.info(f"[get_volume_mesh] spacing = (z={spz}, y={spy}, x={spx})")

    import math

    max_faces_target = 400000
    ds = 1
    while ds < 3:
        test_z = math.ceil(vol_z / ds)
        test_y = math.ceil(vol_y / ds)
        test_x = math.ceil(vol_x / ds)
        temp = np.zeros((test_z, test_y, test_x), dtype=bool)
        temp[:] = (volume[::ds, ::ds, ::ds] > -920) & (volume[::ds, ::ds, ::ds] < -200)
        vox = int(np.sum(temp))
        est_faces = int(vox * 2.5 / (ds ** 1.2))
        if est_faces <= max_faces_target or ds >= 2:
            break
        ds += 1

    factor = ds
    logging.info(f"[get_volume_mesh] chosen factor={factor}, estimated_faces~{est_faces if 'est_faces' in dir() else 'N/A'}")

    volume_ds = volume[::factor, ::factor, ::factor].astype(np.float32)
    dz, dy, dx = volume_ds.shape
    logging.info(f"[get_volume_mesh] downsampled shape = ({dz}, {dy}, {dx})")

    lung_mask = (volume_ds > -950) & (volume_ds < -150)
    logging.info(f"[get_volume_mesh] lung_mask initial voxels = {int(np.sum(lung_mask))}")

    lung_mask = ndimage.binary_fill_holes(lung_mask)
    lung_mask = ndimage.binary_erosion(lung_mask, structure=np.ones((3, 3, 3)), iterations=1)
    lung_mask = ndimage.binary_dilation(lung_mask, structure=np.ones((3, 3, 3)), iterations=2)
    labeled, num_labels = ndimage.label(lung_mask)
    logging.info(f"[get_volume_mesh] labeled components = {num_labels}")

    if num_labels > 0:
        sizes = [(i, np.sum(labeled == i)) for i in range(1, num_labels + 1)]
        sizes.sort(key=lambda x: x[1], reverse=True)
        if sizes:
            threshold = sizes[0][1] * 0.02
            keep = {lab for lab, sz in sizes if sz >= threshold}
            lung_mask = np.isin(labeled, list(keep))
    logging.info(f"[get_volume_mesh] lung_mask after cleanup = {int(np.sum(lung_mask))} voxels")

    if not np.any(lung_mask):
        return jsonify({"success": False, "error": "无法提取肺部区域，请检查体数据"}), 400

    mesh_step = 1
    total_mask = int(np.sum(lung_mask))
    if total_mask > 400000:
        mesh_step = max(1, int(np.ceil((total_mask / 400000) ** (1.0 / 3.0))))
    logging.info(f"[get_volume_mesh] mesh_step = {mesh_step}")

    lung_mask_float = ndimage.gaussian_filter(lung_mask.astype(np.float32), sigma=0.7)

    try:
        verts, faces, normals, values = marching_cubes(
            lung_mask_float, level=0.5,
            allow_degenerate=False, step_size=mesh_step
        )
    except Exception as e:
        logging.error(f"[get_volume_mesh] marching_cubes failed: {e}")
        return jsonify({"success": False, "error": f"网格生成失败: {str(e)}"}), 500
    logging.info(f"[get_volume_mesh] raw mesh: verts={len(verts)}, faces={len(faces)}")

    if len(faces) > max_faces_target:
        np.random.seed(42)
        keep_faces = np.sort(np.random.choice(len(faces), max_faces_target, replace=False))
        faces = faces[keep_faces]
        used_verts = np.unique(faces.ravel())
        vert_mask = np.zeros(len(verts), dtype=bool)
        vert_mask[used_verts] = True
        old_to_new = np.full(len(verts), -1, dtype=np.int32)
        old_to_new[vert_mask] = np.arange(vert_mask.sum())
        verts = verts[vert_mask]
        faces = old_to_new[faces]
        logging.info(f"[get_volume_mesh] after subsampling: verts={len(verts)}, faces={len(faces)}")

    if len(verts) < 4 or len(faces) < 4:
        return jsonify({"success": False, "error": "网格顶点不足，肺部区域可能太小"}), 400

    scale_slice = factor * spx
    scale_row = factor * spz
    scale_col = factor * spy

    phys_col = verts[:, 2] * scale_col
    phys_row = verts[:, 1] * scale_row
    phys_slice = verts[:, 0] * scale_slice

    base_scale = min(scale_col, scale_row, scale_slice)
    phys_col /= base_scale
    phys_row /= base_scale
    phys_slice /= base_scale

    cx = phys_col.mean()
    cy = phys_row.mean()
    cz = phys_slice.mean()
    phys_col -= cx
    phys_row -= cy
    phys_slice -= cz

    verts_world = np.column_stack([phys_col, phys_slice, -phys_row])
    logging.info(f"[get_volume_mesh] world bounds x=[{phys_col.min():.1f},{phys_col.max():.1f}] "
                 f"y=[{phys_slice.min():.1f},{phys_slice.max():.1f}] "
                 f"z=[{(-phys_row).min():.1f},{(-phys_row).max():.1f}] "
                 f"base_scale={base_scale:.3f}")

    vertex_colors_flat = None
    try:
        from scipy.ndimage import map_coordinates
        volume_smooth = ndimage.gaussian_filter(volume_ds, sigma=0.8)
        idx_z = (verts[:, 0]).astype(np.float64)
        idx_y = (verts[:, 1]).astype(np.float64)
        idx_x = (verts[:, 2]).astype(np.float64)
        vhu = map_coordinates(volume_smooth, [idx_z, idx_y, idx_x], order=1, mode='nearest')
        lung_window = np.clip(vhu, -1000, 200)
        norm = (lung_window + 1000) / 1200.0
        norm = np.clip(norm, 0, 1)
        r = (0.22 + 0.63 * norm).astype(np.float32)
        g = (0.20 + 0.55 * norm).astype(np.float32)
        b = (0.30 + 0.48 * (1 - norm)).astype(np.float32)
        vertex_colors_flat = np.column_stack([r, g, b]).ravel().tolist()
    except Exception as e:
        logging.warning(f"[get_volume_mesh] vertex color failed: {e}")

    verts_flat = verts_world.astype(np.float32).ravel().tolist()
    faces_flat = faces.astype(np.int32).ravel().tolist()

    nodule_markers = []
    nodule_surfaces = []
    if os.path.exists(mask_path):
        try:
            nodule_mask_full = np.load(mask_path, allow_pickle=False)
            logging.info(f"[get_volume_mesh] nodule mask shape = {nodule_mask_full.shape}, any = {np.any(nodule_mask_full)}")
            if np.any(nodule_mask_full):
                nodule_mask_ds = nodule_mask_full[::factor, ::factor, ::factor].astype(np.uint8)
                labeled_nod, num_nod = ndimage.label(nodule_mask_ds)
                logging.info(f"[get_volume_mesh] nodule regions after ds = {num_nod}")

                for rid in range(1, num_nod + 1):
                    region = (labeled_nod == rid)
                    voxel_count = int(np.sum(region))
                    if voxel_count < 4:
                        continue

                    coords = np.array(np.nonzero(region)).T
                    cz_n = coords[:, 0].mean()
                    cy_n = coords[:, 1].mean()
                    cx_n = coords[:, 2].mean()

                    voxel_mm3 = voxel_count * spx * spy * spz * (factor ** 3)
                    dia = round(2 * (voxel_mm3 * 3 / (4 * np.pi)) ** (1 / 3), 1)

                    px = (cx_n * scale_col - cx * base_scale) / base_scale
                    py = (cz_n * scale_slice - cz * base_scale) / base_scale
                    pz = -(cy_n * scale_row - cy * base_scale) / base_scale

                    nodule_markers.append({
                        "pos": [round(float(px), 2), round(float(py), 2), round(float(pz), 2)],
                        "vc": voxel_count,
                        "dia": dia,
                        "rid": rid,
                        "num": 0,
                        "z_range": [int(coords[:, 0].min()), int(coords[:, 0].max())],
                    })

                    try:
                        pad = 2
                        z0 = max(0, int(coords[:, 0].min()) - pad)
                        z1 = min(dz, int(coords[:, 0].max()) + pad + 1)
                        y0 = max(0, int(coords[:, 1].min()) - pad)
                        y1 = min(dy, int(coords[:, 1].max()) + pad + 1)
                        x0 = max(0, int(coords[:, 2].min()) - pad)
                        x1 = min(dx, int(coords[:, 2].max()) + pad + 1)

                        sub = region[z0:z1, y0:y1, x0:x1].astype(np.float32)
                        if sub.size < 8:
                            continue

                        sub = ndimage.binary_dilation(
                            sub, structure=np.ones((3, 3, 3)), iterations=1
                        ).astype(np.float32)

                        nv, nf, _, _ = marching_cubes(sub, level=0.5, allow_degenerate=False, step_size=1)
                        if len(nf) < 4:
                            continue

                        if len(nf) > 40000:
                            np.random.seed(42 + rid)
                            fi = np.sort(np.random.choice(len(nf), 40000, replace=False))
                            nf = nf[fi]
                            uv = np.unique(nf.ravel())
                            vm = np.zeros(len(nv), dtype=bool)
                            vm[uv] = True
                            o2n = np.full(len(nv), -1, dtype=np.int32)
                            o2n[vm] = np.arange(vm.sum())
                            nv = nv[vm]
                            nf = o2n[nf]

                        gnx = (nv[:, 2] + x0) * scale_col
                        gny = (nv[:, 1] + y0) * scale_row
                        gnz = (nv[:, 0] + z0) * scale_slice
                        wnx = (gnx - cx * base_scale) / base_scale
                        wny = (gnz - cz * base_scale) / base_scale
                        wnz = -(gny - cy * base_scale) / base_scale
                        nv_world = np.column_stack([wnx, wny, wnz])

                        nodule_surfaces.append({
                            "rid": rid,
                            "num": 0,
                            "v": nv_world.astype(np.float32).ravel().tolist(),
                            "f": nf.astype(np.int32).ravel().tolist(),
                            "dia": dia,
                        })
                    except Exception as e:
                        logging.warning(f"[get_volume_mesh] nodule surface {rid} failed: {e}")
                        continue

                nodule_markers.sort(key=lambda m: m["pos"][1])
                for i, m in enumerate(nodule_markers):
                    m["num"] = i + 1
                for s in nodule_surfaces:
                    for m in nodule_markers:
                        if m["rid"] == s["rid"]:
                            s["num"] = m["num"]
                            break
        except Exception as e:
            logging.warning(f"[get_volume_mesh] nodule processing failed: {e}")

    logging.info(f"[get_volume_mesh] final: verts={len(verts_world)}, faces={len(faces)}, markers={len(nodule_markers)}, surfaces={len(nodule_surfaces)}")

    result = {
        "success": True,
        "sid": series_id,
        "v": verts_flat,
        "f": faces_flat,
        "c": vertex_colors_flat,
        "nm": nodule_markers,
        "ns": nodule_surfaces,
        "sp": [spx, spy, spz],
        "stats": {
            "vc": len(verts_world),
            "fc": len(faces),
            "nc": len(nodule_markers),
            "df": factor
        }
    }

    try:
        import pickle
        cache_out = dict(result)
        with open(cache_path, 'wb') as f:
            pickle.dump(cache_out, f, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        pass

    resp_data = json.dumps(result, allow_nan=False)
    return Response(resp_data, mimetype='application/json')


@app.route('/get_nodule_info/<series_id>', methods=['GET'])
def get_nodule_info(series_id):
    from scipy import ndimage

    history_id = request.args.get('history_id')
    mask_path = os.path.join(SERIES_FOLDER, series_id, 'nodule_mask.npy')
    if not os.path.exists(mask_path) and history_id:
        archive_path = os.path.join(ARCHIVE_FOLDER, str(history_id), 'nodule_mask.npy')
        if os.path.exists(archive_path):
            mask_path = archive_path
    if not os.path.exists(mask_path):
        return jsonify({"success": True, "nodules": [], "max_slice_index": 0})

    try:
        nodule_mask = np.load(mask_path, allow_pickle=False)
        max_slice_index = int(nodule_mask.shape[0]) - 1
        if not np.any(nodule_mask):
            return jsonify({"success": True, "nodules": [], "max_slice_index": max_slice_index})

        spacing_z, spacing_y, spacing_x = 1.0, 1.0, 1.0
        metadata_path = os.path.join(SERIES_FOLDER, series_id, 'metadata.json')
        if os.path.exists(metadata_path):
            try:
                with open(metadata_path, 'r') as f:
                    meta = json.load(f)
                raw = meta.get('spacing', [1.0, 1.0, 1.0])
                if len(raw) >= 3:
                    spacing_z, spacing_y, spacing_x = float(raw[0]), float(raw[1]), float(raw[2])
            except Exception:
                pass

        labeled, num_features = ndimage.label(nodule_mask)
        nodules = []
        for rid in range(1, num_features + 1):
            coords = np.array(np.nonzero(labeled == rid)).T
            voxel_count = len(coords)
            if voxel_count < 5:
                continue

            c_z = float(coords[:, 0].mean())
            c_y = float(coords[:, 1].mean())
            c_x = float(coords[:, 2].mean())
            z_min = int(coords[:, 0].min())
            z_max = int(coords[:, 0].max())

            voxel_volume_mm3 = voxel_count * spacing_z * spacing_y * spacing_x
            diameter_mm = round((voxel_volume_mm3 * 6 / np.pi) ** (1 / 3), 1) if voxel_volume_mm3 > 0 else 0

            nodules.append({
                "id": rid,
                "rid": rid,
                "voxel_count": voxel_count,
                "centroid": [round(c_z, 1), round(c_y, 1), round(c_x, 1)],
                "center_z": int(round(c_z)),
                "z_min": z_min,
                "z_max": z_max,
                "diameter_mm": diameter_mm,
            })

        nodules.sort(key=lambda n: n["centroid"][0])

        for display_num, nd in enumerate(nodules, start=1):
            nd["num"] = display_num

        return jsonify({"success": True, "nodules": nodules, "max_slice_index": max_slice_index})
    except Exception as e:
        logging.error(f"[get_nodule_info] error: {e}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/save_mask_correction', methods=['POST'])
def save_mask_correction():
    """保存医生手动修正的结节掩膜，并重新计算检测结果（支持2D和3D）"""
    import json as _json
    import base64
    import cv2

    data = request.json
    series_id = data.get('series_id') or None
    history_id = data.get('history_id')
    mask_data_base64 = data.get('mask_data')
    mask_shape = data.get('mask_shape')
    slice_idx = data.get('slice_idx', 0)
    correction_type = data.get('correction_type', 'refine')
    correction_note = data.get('note', '')
    nodule_id = data.get('nodule_id')
    if nodule_id is not None:
        nodule_id = int(nodule_id)

    logging.info(f"[save_mask_correction] series_id={series_id}, history_id={history_id}, "
                 f"mask_shape={mask_shape}, slice_idx={slice_idx}, nodule_id={nodule_id}, "
                 f"mask_data_len={len(mask_data_base64) if mask_data_base64 else 0}")

    if not mask_data_base64:
        return jsonify({"success": False, "error": "缺少必要参数：mask_data 为空"}), 400

    if mask_data_base64.startswith('data:'):
        parts = mask_data_base64.split(',', 1)
        if len(parts) == 2:
            mask_data_base64 = parts[1]

    try:
        mask_bytes = base64.b64decode(mask_data_base64)
        nparr = np.frombuffer(mask_bytes, dtype=np.uint8)
        mask_array = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if mask_array is None:
            return jsonify({"success": False, "error": "无法解码掩膜图像"}), 400
        mask_array = cv2.cvtColor(mask_array, cv2.COLOR_BGR2RGB)

        if len(mask_array.shape) == 3 and mask_array.shape[2] >= 3:
            r_channel = mask_array[:, :, 0].astype(np.float32)
            g_channel = mask_array[:, :, 1].astype(np.float32)
            b_channel = mask_array[:, :, 2].astype(np.float32)
            binary_mask = (r_channel > 100) & (r_channel > g_channel * 1.3) & (r_channel > b_channel * 1.3)
            binary_mask = binary_mask.astype(np.uint8) * 255
        else:
            binary_mask = (mask_array > 128).astype(np.uint8) * 255

        total_pixels = int(np.count_nonzero(binary_mask))
        pixel_spacing = 0.7
        nodule_area_mm2 = total_pixels * pixel_spacing * pixel_spacing
        nodule_diameter_mm = round(2 * np.sqrt(nodule_area_mm2 / np.pi), 1) if nodule_area_mm2 > 0 else 0

        is_3d = False
        total_voxels = total_pixels
        nodule_volume_mm3 = 0
        slice_indices = []

        if series_id:
            series_dir = os.path.join(SERIES_FOLDER, series_id)
            os.makedirs(series_dir, exist_ok=True)
            volume_path = os.path.join(series_dir, 'volume.npy')
            nodule_mask_path = os.path.join(series_dir, 'nodule_mask.npy')

            if os.path.exists(volume_path):
                is_3d = True
                volume = np.load(volume_path, allow_pickle=False)
                slice_h, slice_w = volume.shape[1], volume.shape[2]

                if binary_mask.shape[0] != slice_h or binary_mask.shape[1] != slice_w:
                    binary_mask = cv2.resize(binary_mask, (slice_w, slice_h), interpolation=cv2.INTER_NEAREST)

                if os.path.exists(nodule_mask_path):
                    nodule_mask_3d = np.load(nodule_mask_path, allow_pickle=False)
                    if nodule_id is not None:
                        unique_vals = np.unique(nodule_mask_3d)
                        if len(unique_vals) <= 2:
                            logging.info("[save_mask_correction] converting binary mask to labeled mask")
                            from scipy import ndimage as _ndi
                            labeled, _ = _ndi.label(nodule_mask_3d)
                            nodule_mask_3d = labeled.astype(np.uint32)
                    from scipy import ndimage as _ndi
                    orig_labeled, orig_num = _ndi.label(nodule_mask_3d)
                    original_nodule_count = orig_num
                    logging.info(f"[save_mask_correction] original nodule count: {original_nodule_count}")
                else:
                    nodule_mask_3d = np.zeros(volume.shape, dtype=np.uint32)
                    original_nodule_count = 0

                if 0 <= slice_idx < nodule_mask_3d.shape[0]:
                    if nodule_id is not None:
                        existing = nodule_mask_3d[slice_idx]
                        existing[existing == nodule_id] = 0
                        binary_mask_01 = (binary_mask > 0).astype(np.uint32)
                        existing[binary_mask_01 > 0] = nodule_id
                    else:
                        nodule_mask_3d[slice_idx] = binary_mask
                else:
                    logging.warning(f"slice_idx {slice_idx} 越界，mask shape: {nodule_mask_3d.shape}")

                np.save(nodule_mask_path, nodule_mask_3d)

                cache_path = os.path.join(series_dir, 'mesh_cache.pkl')
                if os.path.exists(cache_path):
                    os.remove(cache_path)
                    logging.info(f"[save_mask_correction] removed mesh_cache for {series_id}")

                total_voxels = int(np.count_nonzero(nodule_mask_3d))
                spacing_z, spacing_y, spacing_x = 1.0, 1.0, 1.0
                preview_path = os.path.join(series_dir, 'preview.json')
                if os.path.exists(preview_path):
                    with open(preview_path, 'r') as f:
                        preview_data = _json.load(f)
                    spacing = preview_data.get('spacing', [1.0, 1.0, 1.0])
                    if len(spacing) >= 3:
                        spacing_z, spacing_y, spacing_x = float(spacing[0]), float(spacing[1]), float(spacing[2])

                voxel_volume_mm3 = spacing_z * spacing_y * spacing_x
                nodule_volume_mm3 = total_voxels * voxel_volume_mm3
                nodule_diameter_mm = round((nodule_volume_mm3 * 6 / np.pi) ** (1 / 3), 1) if nodule_volume_mm3 > 0 else 0

                for s in range(nodule_mask_3d.shape[0]):
                    if np.count_nonzero(nodule_mask_3d[s]) > 0:
                        slice_indices.append(s)

                overlay_filename = f'nodule_overlay_{slice_idx}.png'
                overlay_path = os.path.join(series_dir, overlay_filename)
                static_previews_dir = os.path.join(os.path.dirname(__file__), 'static', 'previews')
                os.makedirs(static_previews_dir, exist_ok=True)
                static_overlay_path = os.path.join(static_previews_dir, f'mask_correction_{history_id}.png')
                static_mask_only_path = os.path.join(static_previews_dir, f'mask_only_{history_id}.png')
                overlay_base64_new = None
                mask_base64_new = None
                try:
                    slice_img = volume[slice_idx].astype(np.float32)
                    slice_min = np.min(slice_img)
                    slice_max = np.max(slice_img)
                    if slice_max > slice_min:
                        slice_norm = ((slice_img - slice_min) / (slice_max - slice_min) * 255).astype(np.uint8)
                    else:
                        slice_norm = np.zeros_like(slice_img, dtype=np.uint8)
                    overlay_rgb = cv2.cvtColor(slice_norm, cv2.COLOR_GRAY2RGB)
                    mask_only_rgb = np.zeros((slice_norm.shape[0], slice_norm.shape[1], 3), dtype=np.uint8)
                    mask_slice = nodule_mask_3d[slice_idx]
                    if nodule_id is not None:
                        mask_slice = (mask_slice == nodule_id).astype(np.uint8) * 255
                    if mask_slice.any():
                        alpha = 0.4
                        mask_3c = np.stack([mask_slice, mask_slice, mask_slice], axis=-1).astype(np.float32)
                        nodule_color = np.array([239, 100, 97], dtype=np.float32)
                        overlay_rgb = (overlay_rgb.astype(np.float32) * (1 - alpha) + mask_3c * nodule_color * alpha).astype(np.uint8)
                        mask_3c_uint8 = np.stack([mask_slice, mask_slice, mask_slice], axis=-1).astype(np.uint8)
                        mask_only_rgb[mask_3c_uint8[:, :, 0] > 0] = [239, 100, 97]
                    cv2.imwrite(overlay_path, cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
                    cv2.imwrite(static_overlay_path, cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
                    cv2.imwrite(static_mask_only_path, cv2.cvtColor(mask_only_rgb, cv2.COLOR_RGB2BGR))
                    _, overlay_buf = cv2.imencode('.png', cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR))
                    overlay_base64_new = f"data:image/png;base64,{base64.b64encode(overlay_buf).decode('utf-8')}"
                    _, mask_buf = cv2.imencode('.png', cv2.cvtColor(mask_only_rgb, cv2.COLOR_RGB2BGR))
                    mask_base64_new = f"data:image/png;base64,{base64.b64encode(mask_buf).decode('utf-8')}"
                except Exception as e:
                    logging.warning(f"重新生成叠加图失败: {e}")
            else:
                np.save(os.path.join(series_dir, 'nodule_mask_2d.npy'), binary_mask)
                overlay_base64_new = f"data:image/png;base64,{mask_data_base64}"
                static_previews_dir = os.path.join(os.path.dirname(__file__), 'static', 'previews')
                os.makedirs(static_previews_dir, exist_ok=True)
                static_overlay_path = os.path.join(static_previews_dir, f'mask_correction_{history_id}.png')
                static_mask_only_path = os.path.join(static_previews_dir, f'mask_only_{history_id}.png')
                overlay_bytes = base64.b64decode(mask_data_base64)
                overlay_arr = np.frombuffer(overlay_bytes, dtype=np.uint8)
                overlay_img = cv2.imdecode(overlay_arr, cv2.IMREAD_COLOR)
                if overlay_img is not None:
                    cv2.imwrite(static_overlay_path, overlay_img)
                mask_only_rgb = np.zeros_like(mask_array)
                mask_only_rgb[binary_mask > 0] = [239, 100, 97]
                cv2.imwrite(static_mask_only_path, cv2.cvtColor(mask_only_rgb, cv2.COLOR_RGB2BGR))
                _, mask_buf = cv2.imencode('.png', cv2.cvtColor(mask_only_rgb, cv2.COLOR_RGB2BGR))
                mask_base64_new = f"data:image/png;base64,{base64.b64encode(mask_buf).decode('utf-8')}"
        else:
            original_nodule_count = 0
            corrections_dir = os.path.join(UPLOAD_FOLDER, 'mask_corrections')
            os.makedirs(corrections_dir, exist_ok=True)
            mask_filename = f'mask_{history_id or "unknown"}.npy'
            np.save(os.path.join(corrections_dir, mask_filename), binary_mask)
            overlay_base64_new = f"data:image/png;base64,{mask_data_base64}"
            static_previews_dir = os.path.join(os.path.dirname(__file__), 'static', 'previews')
            os.makedirs(static_previews_dir, exist_ok=True)
            static_overlay_path = os.path.join(static_previews_dir, f'mask_correction_{history_id}.png')
            static_mask_only_path = os.path.join(static_previews_dir, f'mask_only_{history_id}.png')
            overlay_bytes = base64.b64decode(mask_data_base64)
            overlay_arr = np.frombuffer(overlay_bytes, dtype=np.uint8)
            overlay_img = cv2.imdecode(overlay_arr, cv2.IMREAD_COLOR)
            if overlay_img is not None:
                cv2.imwrite(static_overlay_path, overlay_img)
            mask_only_rgb = np.zeros_like(mask_array)
            mask_only_rgb[binary_mask > 0] = [239, 100, 97]
            cv2.imwrite(static_mask_only_path, cv2.cvtColor(mask_only_rgb, cv2.COLOR_RGB2BGR))
            _, mask_buf = cv2.imencode('.png', cv2.cvtColor(mask_only_rgb, cv2.COLOR_RGB2BGR))
            mask_base64_new = f"data:image/png;base64,{base64.b64encode(mask_buf).decode('utf-8')}"

        if is_3d and np.any(nodule_mask_3d):
            from scipy import ndimage as _ndi2
            _, nodule_count = _ndi2.label(nodule_mask_3d)
        else:
            nodule_count = 1 if total_voxels > 0 else 0
        if nodule_diameter_mm < 5:
            size_text = f"微小结节 (< 5mm)，最大径线约 {nodule_diameter_mm}mm"
        elif nodule_diameter_mm < 10:
            size_text = f"小结节 (5-10mm)，最大径线约 {nodule_diameter_mm}mm"
        elif nodule_diameter_mm < 30:
            size_text = f"中等结节 (10-30mm)，最大径线约 {nodule_diameter_mm}mm"
        else:
            size_text = f"大结节 (> 30mm)，最大径线约 {nodule_diameter_mm}mm"

        if nodule_diameter_mm < 5:
            density_text = "微小结节，密度待评估"
        elif nodule_diameter_mm < 10:
            density_text = "小结节，建议随访观察"
        else:
            density_text = "实性/部分实性结节，建议进一步检查"

        nodule_count_increased = (nodule_count > original_nodule_count)
        is_new_nodule = (correction_type == 'add') or nodule_count_increased

        svm_probability = 0.0
        if is_3d and nodule_count > 0:
            try:
                clf = _get_svm_classifier()
                slice_img = volume[slice_idx].astype(np.float32)
                img_min = np.min(slice_img)
                img_max = np.max(slice_img)
                if img_max > img_min:
                    slice_norm = (slice_img - img_min) / (img_max - img_min)
                else:
                    slice_norm = slice_img
                if slice_norm.shape != (512, 512):
                    bin_mask = cv2.resize(binary_mask.astype(np.uint8), (512, 512), interpolation=cv2.INTER_NEAREST)
                    sn = cv2.resize(slice_norm, (512, 512), interpolation=cv2.INTER_LINEAR)
                else:
                    bin_mask = binary_mask.astype(np.uint8)
                    sn = slice_norm
                features = clf.extract_features(sn, bin_mask)
                _, svm_probability = clf.predict(features)
                svm_probability = float(svm_probability)
                logging.info(f"[save_mask_correction] SVM probability: {svm_probability:.4f}, diameter: {nodule_diameter_mm}mm")
            except Exception as e:
                logging.warning(f"[save_mask_correction] SVM classification failed: {e}, using clinical-only")

        if is_new_nodule:
            if correction_note and any(kw in correction_note for kw in ['恶性', '可疑', '毛刺', '分叶', '胸膜凹陷', '血管集束', '实性成分']):
                svm_probability = max(svm_probability, 0.65)
                logging.info(f"[save_mask_correction] new nodule with suspicious features, boosted SVM to {svm_probability:.4f}")

        if nodule_count == 0:
            nodule_status_text = "无明显结节"
            nodule_count_text = "无明显结节"
            lung_rads_text = "1级：阴性"
            lung_rads_level = "1"
            lung_rads_desc = "恶性概率 <1%，建议年度筛查"
            probability = 0.0
        else:
            clinical_prob = _clinical_prob_from_diameter(nodule_diameter_mm)
            if svm_probability > 0:
                probability = round(0.55 * svm_probability + 0.45 * clinical_prob, 4)
            else:
                probability = round(clinical_prob, 4)

            if is_new_nodule:
                probability = max(probability, 0.25)
                logging.info(f"[save_mask_correction] new nodule detected, probability floor applied: {probability:.4f}")

            if correction_type == 'refine' and original_nodule_count > 0:
                probability = max(probability, 0.12)
                logging.info(f"[save_mask_correction] refine correction, probability: {probability:.4f}")

            logging.info(f"[save_mask_correction] svm={svm_probability:.4f}, clinical={clinical_prob:.4f}, blended={probability:.4f}, nodules_before={original_nodule_count}, nodules_after={nodule_count}")

            if probability >= 0.8:
                lung_rads_level = "4b"
                lung_rads_text = "4B级：高度可疑"
                lung_rads_desc = "恶性概率 >15%，建议组织活检或手术"
                nodule_status_text = "高度可疑结节"
            elif probability >= 0.5:
                lung_rads_level = "4a"
                lung_rads_text = "4A级：可疑"
                lung_rads_desc = "恶性概率 5-15%，建议3个月后复查"
                nodule_status_text = "可疑结节"
            elif probability >= 0.15:
                lung_rads_level = "3"
                lung_rads_text = "3级：可能良性"
                lung_rads_desc = "恶性概率 1-2%，建议6个月后复查"
                nodule_status_text = "小结节"
            elif probability >= 0.05:
                lung_rads_level = "2"
                lung_rads_text = "2级：良性表现"
                lung_rads_desc = "恶性概率 <1%，建议年度复查"
                nodule_status_text = "微小结节"
            else:
                lung_rads_level = "1"
                lung_rads_text = "1级：阴性"
                lung_rads_desc = "恶性概率 <1%，建议年度筛查"
                nodule_status_text = "微小结节"
            nodule_count_text = "孤立性肺结节 (SPN)" if nodule_count == 1 else f"多发性肺结节 ({nodule_count}个)"

        new_lung_report = {
            "nodule_status": nodule_count > 0,
            "nodule_status_text": nodule_status_text,
            "nodule_count": nodule_count,
            "nodule_count_text": nodule_count_text,
            "density_text": density_text,
            "size_text": size_text,
            "nodule_diameter_mm": nodule_diameter_mm,
            "nodule_volume_mm3": round(nodule_volume_mm3, 2),
            "lung_rads_level": lung_rads_level,
            "lung_rads_text": lung_rads_text,
            "lung_rads_desc": lung_rads_desc,
            "slice_indices": slice_indices,
            "slice_indices_text": ", ".join(str(s) for s in slice_indices) if slice_indices else "无",
            "corrected": True,
            "is_2d": not is_3d
        }

        new_mask_info = {
            "mask_area_pixels": total_voxels,
            "mask_percent": round(total_voxels / binary_mask.size * 100, 4) if binary_mask.size > 0 else 0,
            "nodule_count": nodule_count,
            "nodule_area_pixels": total_voxels,
            "nodule_diameter_mm": nodule_diameter_mm
        }

        correction_history = []

        if history_id:
            conn = pymysql.connect(**DB_CONFIG)
            with conn.cursor() as cursor:
                cursor.execute("SELECT detection_result FROM history WHERE id = %s", (history_id,))
                record = cursor.fetchone()
                existing = {}
                if record and record.get('detection_result'):
                    dr = record['detection_result']
                    if isinstance(dr, str):
                        try:
                            existing = _json.loads(dr)
                        except Exception:
                            existing = {}
                    elif isinstance(dr, dict):
                        existing = dr

                correction_history = existing.get('correction_history', [])
                if not correction_history:
                    correction_history.append({
                        'timestamp': record.get('created_at', '').strftime('%Y-%m-%d %H:%M:%S') if hasattr(record.get('created_at', ''), 'strftime') else str(record.get('created_at', '')),
                        'index': 0,
                        'type': 'original',
                        'overlay_base64': existing.get('overlay_base64', ''),
                        'overlay_preview_url': existing.get('overlay_preview_url', ''),
                        'mask_base64': existing.get('mask_base64', ''),
                        'mask_preview_url': existing.get('mask_preview_url', ''),
                        'probability': existing.get('probability', 0),
                        'diagnosis': existing.get('diagnosis', ''),
                        'lung_report': existing.get('lung_report', {}),
                        'note': ''
                    })

                correction_index = len(correction_history)

                overlay_preview_url = f"/static/previews/mask_correction_{history_id}_{correction_index}.png"
                mask_preview_url = f"/static/previews/mask_only_{history_id}_{correction_index}.png"

                static_overlay_path_unique = os.path.join(static_previews_dir, f'mask_correction_{history_id}_{correction_index}.png')
                static_mask_only_path_unique = os.path.join(static_previews_dir, f'mask_only_{history_id}_{correction_index}.png')

                if os.path.exists(static_overlay_path):
                    shutil.copy2(static_overlay_path, static_overlay_path_unique)
                if os.path.exists(static_mask_only_path):
                    shutil.copy2(static_mask_only_path, static_mask_only_path_unique)

                correction_history.append({
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'index': correction_index,
                    'type': correction_type,
                    'overlay_base64': overlay_base64_new or '',
                    'overlay_preview_url': overlay_preview_url,
                    'mask_base64': mask_base64_new or '',
                    'mask_preview_url': mask_preview_url,
                    'probability': probability,
                    'diagnosis': nodule_status_text,
                    'lung_report': new_lung_report,
                    'note': correction_note
                })
                existing['correction_history'] = correction_history

                existing['lung_report'] = new_lung_report
                existing['mask_info'] = new_mask_info
                existing['has_nodule'] = nodule_count > 0
                existing['diagnosis'] = nodule_status_text
                existing['probability'] = probability
                existing['corrected_mask'] = True
                if overlay_base64_new:
                    existing['overlay_base64'] = overlay_base64_new
                if mask_base64_new:
                    existing['mask_base64'] = mask_base64_new
                overlay_preview_url = f"/static/previews/mask_correction_{history_id}.png"
                mask_preview_url = f"/static/previews/mask_only_{history_id}.png"
                existing['overlay_preview_url'] = overlay_preview_url
                existing['mask_preview_url'] = mask_preview_url

                detection_json = _json.dumps(existing, ensure_ascii=False, default=str)
                cursor.execute(
                    "UPDATE history SET detection_result = %s, corrected_mask = 1, diagnosis = %s, probability = %s WHERE id = %s",
                    (detection_json, nodule_status_text, probability, history_id)
                )

                new_lung_status = f"{nodule_status_text}，{lung_rads_text}"
                cursor.execute(
                    "SELECT patient_id FROM history WHERE id = %s", (history_id,)
                )
                h_record = cursor.fetchone()
                if h_record and h_record.get('patient_id'):
                    cursor.execute(
                        "UPDATE patients SET lung_status = %s WHERE patient_id = %s",
                        (new_lung_status, h_record['patient_id'])
                    )

            conn.commit()
            conn.close()

        return jsonify({
            "success": True,
            "message": "掩膜修正已保存，检测结果已更新",
            "lung_report": new_lung_report,
            "mask_info": new_mask_info,
            "probability": probability,
            "diagnosis": nodule_status_text,
            "overlay_base64": overlay_base64_new,
            "mask_base64": mask_base64_new,
            "overlay_preview_url": f"/static/previews/mask_correction_{history_id}.png",
            "mask_preview_url": f"/static/previews/mask_only_{history_id}.png",
            "correction_history": correction_history if history_id else []
        })

    except Exception as e:
        logging.error(f"保存掩膜修正失败: {e}")
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_correction_history', methods=['POST'])
def get_correction_history():
    """获取某个检测记录的修正历史（包括原始检测和每次掩膜修正）"""
    import json as _json
    data = request.json
    history_id = data.get('history_id')

    if not history_id:
        return jsonify({"success": False, "error": "缺少 history_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT detection_result, created_at, report_url, series_id, filename FROM history WHERE id = %s", (history_id,))
            record = cursor.fetchone()

        conn.close()

        if not record:
            return jsonify({"success": False, "error": "记录不存在"}), 404

        created_at = record.get('created_at', '')
        if hasattr(created_at, 'strftime'):
            created_at = created_at.strftime('%Y-%m-%d %H:%M:%S')
        else:
            created_at = str(created_at)

        report_url = record.get('report_url', '') or ''
        series_id = record.get('series_id', '') or ''
        filename = record.get('filename', '') or ''

        dr = record.get('detection_result')
        existing = {}
        if dr:
            if isinstance(dr, str):
                try:
                    existing = _json.loads(dr)
                except Exception:
                    existing = {}
            elif isinstance(dr, dict):
                existing = dr

        correction_history = existing.get('correction_history', [])

        if not correction_history:
            correction_history = [{
                'timestamp': created_at,
                'index': 0,
                'type': 'original',
                'overlay_base64': existing.get('overlay_base64', ''),
                'overlay_preview_url': existing.get('overlay_preview_url', ''),
                'mask_base64': existing.get('mask_base64', ''),
                'mask_preview_url': existing.get('mask_preview_url', ''),
                'probability': existing.get('probability', 0),
                'diagnosis': existing.get('diagnosis', ''),
                'lung_report': existing.get('lung_report', {}),
                'note': ''
            }]

        return jsonify({
            "success": True,
            "history_id": history_id,
            "series_id": series_id,
            "report_url": report_url,
            "filename": filename,
            "created_at": created_at,
            "correction_history": correction_history
        })

    except Exception as e:
        logging.error(f"获取修正历史失败: {e}")
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/load_correction_data', methods=['POST'])
def load_correction_data():
    """加载掩膜修正所需的影像数据（背景CT图 + 现有掩膜）"""
    import json as _json
    data = request.json
    history_id = data.get('history_id')

    if not history_id:
        return jsonify({"success": False, "error": "缺少 history_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT detection_result, report_url, series_id, filename FROM history WHERE id = %s", (history_id,))
            record = cursor.fetchone()
        conn.close()

        if not record:
            return jsonify({"success": False, "error": "记录不存在"}), 404

        series_id = record.get('series_id', '') or ''
        report_url = record.get('report_url', '') or ''

        dr = record.get('detection_result')
        existing = {}
        if dr:
            if isinstance(dr, str):
                try:
                    existing = _json.loads(dr)
                except Exception:
                    existing = {}
            elif isinstance(dr, dict):
                existing = dr

        bg_image_url = report_url
        mask_image_url = existing.get('mask_preview_url', '') or existing.get('mask_base64', '') or ''
        overlay_image_url = existing.get('overlay_preview_url', '') or existing.get('overlay_base64', '') or ''
        slice_idx = 0

        if series_id:
            series_dir = os.path.join(SERIES_FOLDER, series_id)
            overlay_match = overlay_image_url
            if 'nodule_overlay_' in overlay_match:
                try:
                    sliced_part = overlay_match.split('nodule_overlay_')[1].split('.')[0]
                    slice_idx = int(sliced_part)
                except (ValueError, IndexError):
                    slice_idx = 0
            elif existing.get('lung_report') and existing['lung_report'].get('slice_indices'):
                indices = existing['lung_report'].get('slice_indices', [])
                if indices:
                    slice_idx = indices[0]

        return jsonify({
            "success": True,
            "history_id": history_id,
            "series_id": series_id,
            "bg_image_url": bg_image_url,
            "mask_image_url": mask_image_url,
            "overlay_image_url": overlay_image_url,
            "slice_idx": slice_idx,
            "lung_report": existing.get('lung_report', {}),
            "probability": existing.get('probability', 0),
            "diagnosis": existing.get('diagnosis', '')
        })

    except Exception as e:
        logging.error(f"加载修正数据失败: {e}")
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/generate_dicom_preview', methods=['POST'])
def generate_dicom_preview_api():
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "没有文件上传"}), 400

    file = request.files['file']
    allowed_ext = ('.dcm', '.dicom', '.ima')
    if not file.filename or not file.filename.lower().endswith(allowed_ext):
        return jsonify({"success": False, "error": "请上传DICOM文件(.dcm/.dicom/.ima)"}), 400

    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(file_path)

    try:
        result = generate_dicom_preview(file_path)
        return jsonify(result)
    except Exception as e:
        logging.error(f"DICOM预览生成失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/generate_npy_preview', methods=['POST'])
def generate_npy_preview_api():
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "没有文件上传"}), 400

    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.npy'):
        return jsonify({"success": False, "error": "请上传NPY文件(.npy)"}), 400

    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(file_path)

    try:
        result = generate_npy_preview(file_path)
        return jsonify(result)
    except Exception as e:
        logging.error(f"NPY预览生成失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/generate_mhd_preview', methods=['POST'])
def generate_mhd_preview_api():
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "没有文件上传"}), 400

    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.mhd'):
        return jsonify({"success": False, "error": "请上传MHD文件(.mhd)"}), 400

    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(file_path)
    logging.info(f"保存MHD文件: {file_path}, 大小: {os.path.getsize(file_path)} bytes")

    # 调试：打印所有上传的文件
    logging.info(f"请求中的所有文件: {list(request.files.keys())}")
    
    # 保存对应的 .raw 文件（如果上传了）
    if 'raw_file' in request.files:
        raw_file = request.files['raw_file']
        logging.info(f"收到RAW文件字段: {getattr(raw_file, 'filename', 'None')}")
        if raw_file.filename and raw_file.filename.lower().endswith('.raw'):
            raw_path = os.path.join(UPLOAD_FOLDER, raw_file.filename)
            raw_file.save(raw_path)
            logging.info(f"保存RAW文件: {raw_path}, 大小: {os.path.getsize(raw_path)} bytes")
        else:
            logging.warning(f"RAW文件字段存在但文件名无效: {getattr(raw_file, 'filename', 'None')}")
    else:
        logging.warning("请求中没有raw_file字段")

    # 检查文件是否实际存在
    if not os.path.exists(file_path):
        return jsonify({"success": False, "error": f"MHD文件保存失败: {file_path}"}), 500

    try:
        result = generate_mhd_preview(file_path)
        return jsonify(result)
    except Exception as e:
        logging.error(f"MHD预览生成失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/submit_correction', methods=['POST'])
def submit_correction():
    data = request.json
    record_id = data.get('record_id')
    mask_size = data.get('mask_size')
    notes = data.get('notes', '')
    user_id = data.get('user_id')

    if not record_id:
        return jsonify({"success": False, "error": "缺少记录ID"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM history WHERE id = %s", (record_id,))
            if not cursor.fetchone():
                conn.close()
                return jsonify({"success": False, "error": "记录不存在"}), 404

            cursor.execute(
                "INSERT INTO corrections (record_id, mask_size, notes, user_id, created_at) VALUES (%s, %s, %s, %s, NOW())",
                (record_id, mask_size, notes, user_id)
            )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "修正已提交"})
    except Exception as e:
        logging.error(f"修正提交失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_history', methods=['POST'])
def get_history():
    data = request.json
    user_id = data.get('user_id')
    page = data.get('page', 1)
    per_page = data.get('per_page', 1000)

    if not user_id:
        return jsonify({"success": False, "error": "用户ID不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            offset = (page - 1) * per_page
            cursor.execute("""
                SELECT h.id, h.patient_id, h.patient_name, h.filename, h.diagnosis, 
                       h.probability, h.report_url, h.report_file_url, h.report_pdf_url,
                       h.series_id, h.is_archived, h.created_at
                FROM history h
                WHERE h.user_id = %s
                ORDER BY h.created_at DESC
                LIMIT %s OFFSET %s
            """, (user_id, per_page, offset))
            records = cursor.fetchall()

            cursor.execute("SELECT COUNT(*) as total FROM history WHERE user_id = %s", (user_id,))
            total = cursor.fetchone()['total']

        conn.close()

        for record in records:
            if record['created_at']:
                record['created_at'] = record['created_at'].strftime('%Y-%m-%d %H:%M:%S')

        return jsonify({
            "success": True,
            "records": records,
            "total": total,
            "page": page,
            "per_page": per_page
        })
    except Exception as e:
        logging.error(f"获取历史记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/verify_archive_key', methods=['POST'])
def verify_archive_key():
    data = request.json
    key = data.get('key', '')
    user_id = data.get('user_id')

    if not key:
        return jsonify({"success": False, "error": "请输入归档密钥"}), 400

    if user_id:
        try:
            user_id = int(user_id)
            conn = pymysql.connect(**DB_CONFIG)
            with conn.cursor() as cursor:
                cursor.execute("SELECT password FROM users WHERE id = %s", (user_id,))
                user = cursor.fetchone()
            conn.close()

            if user:
                if check_password_hash(user['password'], key):
                    return jsonify({"success": True})
                else:
                    logging.warning(f"归档密钥验证失败: user_id={user_id}, 密码不匹配")
                    return jsonify({"success": False, "error": "归档密钥错误"}), 403
            else:
                logging.warning(f"归档密钥验证失败: user_id={user_id}, 用户不存在")
        except Exception as e:
            logging.error(f"验证归档密钥异常: {e}")

    return jsonify({"success": False, "error": "归档密钥错误"}), 403

@app.route('/archive_record', methods=['POST'])
def archive_record():
    data = request.json
    record_id = data.get('record_id')
    user_id = data.get('user_id')
    is_archived = data.get('is_archived', True)

    if not record_id:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            if user_id:
                cursor.execute(
                    "UPDATE history SET is_archived = %s WHERE id = %s AND user_id = %s",
                    (is_archived, record_id, user_id)
                )
            else:
                cursor.execute(
                    "UPDATE history SET is_archived = %s WHERE id = %s",
                    (is_archived, record_id)
                )

            if is_archived:
                cursor.execute("SELECT series_id FROM history WHERE id = %s", (record_id,))
                row = cursor.fetchone()
                if row and row.get('series_id'):
                    _archive_nodule_mask(record_id, row['series_id'])

        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "操作成功"})
    except Exception as e:
        logging.error(f"归档操作失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/clear_history', methods=['POST'])
def clear_history():
    data = request.json
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({"success": False, "error": "用户ID不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM history WHERE user_id = %s", (user_id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "所有记录已清空"})
    except Exception as e:
        logging.error(f"清空历史记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/add_patient', methods=['POST'])
def add_patient():
    data = request.json
    user_id = data.get('user_id')
    name = data.get('name', '').strip()
    gender = data.get('gender', '')
    age = data.get('age', 0)
    phone = data.get('phone', '')
    address = data.get('address', '')
    lung_status = data.get('lung_status', '')
    notes = data.get('notes', '')

    if not user_id or not name:
        return jsonify({"success": False, "error": "用户ID和姓名不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            patient_id = generate_patient_id()
            while True:
                cursor.execute("SELECT id FROM patients WHERE patient_id = %s", (patient_id,))
                if not cursor.fetchone():
                    break
                patient_id = generate_patient_id()

            cursor.execute(
                "INSERT INTO patients (user_id, patient_id, name, gender, age, phone, address, lung_status, notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (user_id, patient_id, name, gender, int(age) if age else 0, phone, address, lung_status, notes)
            )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "病人添加成功", "patient_id": patient_id})
    except Exception as e:
        logging.error(f"添加病人失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/update_patient', methods=['POST'])
def update_patient():
    data = request.json
    patient_id = data.get('patient_id')
    name = data.get('name', '').strip()
    gender = data.get('gender', '')
    age = data.get('age', 0)
    phone = data.get('phone', '')
    address = data.get('address', '')
    lung_status = data.get('lung_status', '')
    notes = data.get('notes', '')

    if not patient_id or not name:
        return jsonify({"success": False, "error": "建档号和姓名不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE patients SET name = %s, gender = %s, age = %s, phone = %s, address = %s, lung_status = %s, notes = %s WHERE patient_id = %s",
                (name, gender, int(age) if age else 0, phone, address, lung_status, notes, patient_id)
            )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "病人信息更新成功"})
    except Exception as e:
        logging.error(f"更新病人信息失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/delete_patient', methods=['POST'])
def delete_patient():
    data = request.json
    patient_id = data.get('patient_id')

    if not patient_id:
        return jsonify({"success": False, "error": "建档号不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM patients WHERE patient_id = %s", (patient_id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "病人已删除"})
    except Exception as e:
        logging.error(f"删除病人失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_patient_by_id', methods=['POST'])
def get_patient_by_id():
    data = request.json
    patient_id = data.get('patient_id')

    if not patient_id:
        return jsonify({"success": False, "error": "建档号不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM patients WHERE patient_id = %s", (patient_id,))
            patient = cursor.fetchone()

        conn.close()

        if patient:
            if patient.get('created_at'):
                patient['created_at'] = patient['created_at'].strftime('%Y-%m-%d %H:%M:%S')
            return jsonify({"success": True, "patient": patient})
        else:
            return jsonify({"success": False, "error": "病人不存在"}), 404
    except Exception as e:
        logging.error(f"获取病人信息失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/delete_record', methods=['POST'])
def delete_record():
    data = request.json
    record_id = data.get('record_id')
    user_id = data.get('user_id')

    if not record_id or not user_id:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM history WHERE id = %s AND user_id = %s", (record_id, user_id))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "记录已删除"})
    except Exception as e:
        logging.error(f"删除记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_patient_records', methods=['POST'])
def get_patient_records():
    data = request.json
    user_id = data.get('user_id')
    patient_id = data.get('patient_id')

    if not user_id or not patient_id:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, patient_id, patient_name, filename, diagnosis, probability, 
                       report_url, report_file_url, report_pdf_url, series_id, 
                       is_archived, created_at
                FROM history
                WHERE user_id = %s AND patient_id = %s
                ORDER BY created_at DESC
            """, (user_id, patient_id))
            records = cursor.fetchall()

            cursor.execute("""
                SELECT p.*, COUNT(h.id) as record_count
                FROM patients p
                LEFT JOIN history h ON p.patient_id = h.patient_id
                WHERE p.user_id = %s AND p.patient_id = %s
                GROUP BY p.id
            """, (user_id, patient_id))
            patient = cursor.fetchone()

        conn.close()

        for record in records:
            if record['created_at']:
                record['created_at'] = record['created_at'].strftime('%Y-%m-%d %H:%M:%S')

        return jsonify({
            "success": True,
            "patient": patient,
            "records": records
        })
    except Exception as e:
        logging.error(f"获取病人记录失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_patients', methods=['POST'])
def get_patients():
    data = request.json
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({"success": False, "error": "用户ID不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT p.*, COUNT(h.id) as record_count
                FROM patients p
                LEFT JOIN history h ON p.patient_id = h.patient_id
                WHERE p.user_id = %s
                GROUP BY p.id
                ORDER BY p.created_at DESC
            """, (user_id,))
            patients = cursor.fetchall()

        conn.close()

        for patient in patients:
            if patient['created_at']:
                patient['created_at'] = patient['created_at'].strftime('%Y-%m-%d %H:%M:%S')

        return jsonify({"success": True, "patients": patients})
    except Exception as e:
        logging.error(f"获取病人列表失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_dashboard_stats', methods=['POST'])
def get_dashboard_stats():
    data = request.json
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({"success": False, "error": "用户ID不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) as cnt FROM patients WHERE user_id = %s", (user_id,))
            total_patients = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM history WHERE user_id = %s", (user_id,))
            total_records = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM history WHERE user_id = %s AND is_archived = TRUE", (user_id,))
            archived_count = cursor.fetchone()['cnt']

            cursor.execute("SELECT COUNT(*) as cnt FROM history WHERE user_id = %s AND is_archived = FALSE", (user_id,))
            pending_count = cursor.fetchone()['cnt']

            cursor.execute("""
                SELECT lung_status, COUNT(*) as count
                FROM patients
                WHERE user_id = %s AND lung_status IS NOT NULL AND lung_status != ''
                GROUP BY lung_status
            """, (user_id,))
            lung_status_raw = cursor.fetchall()
            
            lungStatusData = []
            merged = {}
            for item in lung_status_raw:
                status = item['lung_status']
                count = item['count']
                
                label = None
                type_str = 'info'
                
                if '4B' in status or '4b' in status or '高度可疑' in status or '恶性' in status:
                    label = '4B级/高度可疑'
                    type_str = 'danger'
                elif '4A' in status or '4a' in status or '可疑' in status:
                    label = '4A级/可疑'
                    type_str = 'warning'
                elif '3级' in status or '可能良性' in status:
                    label = '3级/可能良性'
                    type_str = 'info'
                elif '1级' in status or '2级' in status or '良性' in status or '正常' in status or '阴性' in status or '未见' in status or '炎症' in status or '陈旧' in status:
                    label = '1-2级/良性/正常'
                    type_str = 'success'
                else:
                    label = '1-2级/良性/正常'
                    type_str = 'success'
                
                if label in merged:
                    merged[label]['count'] += count
                else:
                    merged[label] = {'label': label, 'count': count, 'type': type_str}
            
            lungStatusData = list(merged.values())

            cursor.execute("""
                SELECT 
                    CASE 
                        WHEN age < 25 THEN '18-24岁'
                        WHEN age < 30 THEN '25-29岁'
                        WHEN age < 35 THEN '30-34岁'
                        WHEN age < 40 THEN '35-39岁'
                        WHEN age < 45 THEN '40-44岁'
                        WHEN age < 50 THEN '45-49岁'
                        WHEN age < 55 THEN '50-54岁'
                        WHEN age < 60 THEN '55-59岁'
                        WHEN age < 65 THEN '60-64岁'
                        WHEN age < 70 THEN '65-69岁'
                        WHEN age < 75 THEN '70-74岁'
                        ELSE '75+岁'
                    END as age_range,
                    COUNT(*) as count
                FROM patients
                WHERE user_id = %s AND age IS NOT NULL
                GROUP BY age_range
                ORDER BY MIN(age)
            """, (user_id,))
            age_distribution = cursor.fetchall()

            cursor.execute("""
                SELECT gender, COUNT(*) as count
                FROM patients
                WHERE user_id = %s AND gender IS NOT NULL
                GROUP BY gender
            """, (user_id,))
            gender_stats = cursor.fetchall()

            cursor.execute("""
                SELECT id, patient_name, filename, diagnosis, created_at
                FROM history
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 5
            """, (user_id,))
            recent_records = cursor.fetchall()

            for record in recent_records:
                if record['created_at']:
                    record['created_at'] = record['created_at'].strftime('%Y-%m-%d %H:%M:%S')

            cursor.execute("""
                SELECT 
                    DATE_FORMAT(created_at, '%%Y-%%m') as month,
                    COUNT(*) as total,
                    SUM(CASE WHEN diagnosis LIKE '%%恶性%%' OR diagnosis LIKE '%%高风险%%' THEN 1 ELSE 0 END) as malignant,
                    SUM(CASE WHEN diagnosis NOT LIKE '%%恶性%%' AND diagnosis NOT LIKE '%%高风险%%' AND diagnosis NOT LIKE '%%上传%%' THEN 1 ELSE 0 END) as benign
                FROM history
                WHERE user_id = %s AND created_at IS NOT NULL
                GROUP BY DATE_FORMAT(created_at, '%%Y-%%m')
                ORDER BY month ASC
            """, (user_id,))
            diagnostic_trend = cursor.fetchall()

            cursor.execute("""
                SELECT 
                    CASE 
                        WHEN probability < 0.2 THEN '0-20%%'
                        WHEN probability < 0.4 THEN '20-40%%'
                        WHEN probability < 0.6 THEN '40-60%%'
                        WHEN probability < 0.8 THEN '60-80%%'
                        ELSE '80-100%%'
                    END as prob_range,
                    COUNT(*) as count
                FROM history
                WHERE user_id = %s AND probability IS NOT NULL
                GROUP BY prob_range
                ORDER BY 
                    CASE prob_range
                        WHEN '0-20%%' THEN 1
                        WHEN '20-40%%' THEN 2
                        WHEN '40-60%%' THEN 3
                        WHEN '60-80%%' THEN 4
                        WHEN '80-100%%' THEN 5
                    END
            """, (user_id,))
            prob_distribution = cursor.fetchall()

            cursor.execute("""
                SELECT 
                    COUNT(*) as total_detected,
                    AVG(probability) as avg_probability
                FROM history
                WHERE user_id = %s AND (diagnosis LIKE '%%恶性%%' OR diagnosis LIKE '%%高风险%%')
            """, (user_id,))
            detection_stats = cursor.fetchone()

        conn.close()

        return jsonify({
            "success": True,
            "stats": {
                "totalPatients": total_patients,
                "totalRecords": total_records
            },
            "archiveStats": {
                "archived": archived_count,
                "pending": pending_count
            },
            "lungStatusData": lungStatusData,
            "ageDistribution": age_distribution,
            "genderStats": {
                "male": next((g['count'] for g in gender_stats if g['gender'] == '男'), 0),
                "female": next((g['count'] for g in gender_stats if g['gender'] == '女'), 0)
            },
            "recentRecords": recent_records,
            "diagnosticTrend": diagnostic_trend,
            "probabilityDistribution": prob_distribution,
            "detectionStats": {
                "totalDetected": detection_stats.get('total_detected', 0) if detection_stats else 0,
                "avgProbability": round(float(detection_stats.get('avg_probability', 0)) * 100, 1) if detection_stats and detection_stats.get('avg_probability') else 0
            }
        })
    except Exception as e:
        logging.error(f"获取统计数据失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


def _get_model_config_for_user(user_id, provider_key='qwen', model_key='qwen-max'):
    provider = AI_PROVIDERS.get(provider_key)
    if not provider:
        provider_key = 'qwen'
        provider = AI_PROVIDERS['qwen']

    model = next((m for m in provider["models"] if m["key"] == model_key), None)
    if not model:
        model_key = provider["models"][0]["key"]
        model = provider["models"][0]

    api_key = None
    if user_id:
        try:
            conn = pymysql.connect(**DB_CONFIG)
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT api_key FROM user_api_keys WHERE user_id = %s AND provider_name = %s",
                    (user_id, provider_key)
                )
                row = cursor.fetchone()
                if row:
                    api_key = row['api_key']
            conn.close()
        except Exception as e:
            logging.error(f"获取用户API Key失败: {e}")

    if not api_key:
        api_key = os.environ.get(provider.get('env_key', ''), '')

    return {
        "api_key": api_key,
        "api_base": provider["api_base"],
        "model": model_key,
        "provider_key": provider_key,
        "provider_name": provider["name"],
        "model_name": model["name"],
        "temperature": 0.7,
        "max_tokens": 4096
    }


def _record_api_usage(user_id, provider_name, model_key, tokens_used=0):
    if not user_id:
        return
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO api_usage_stats (user_id, provider_name, model_key, request_count, total_tokens)
                   VALUES (%s, %s, %s, 1, %s)
                   ON DUPLICATE KEY UPDATE
                   request_count = request_count + 1,
                   total_tokens = total_tokens + VALUES(total_tokens)""",
                (user_id, provider_name, model_key, tokens_used)
            )
        conn.commit()
        conn.close()
    except Exception as e:
        logging.error(f"记录API用量失败: {e}")


@app.route('/generate_report', methods=['POST'])
def generate_report():
    """生成AI智能体检测报告（同时生成MD和PDF）"""
    data = request.json
    history_id = data.get('history_id')
    patient_id = data.get('patient_id')
    provider_key = data.get('provider_key', 'qwen')
    model_key = data.get('model_key', 'qwen-max')
    user_id = data.get('user_id')

    if not history_id:
        return jsonify({"success": False, "error": "缺少历史记录ID"}), 400

    model_config = _get_model_config_for_user(user_id, provider_key, model_key)

    try:
        import json as _json
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT h.*, p.name, p.gender, p.age, p.patient_id as p_id
                FROM history h
                LEFT JOIN patients p ON h.patient_id = p.patient_id
                WHERE h.id = %s
            """, (history_id,))
            record = cursor.fetchone()
            
            if not record:
                conn.close()
                return jsonify({"success": False, "error": "记录不存在"}), 404
            
            patient_info = {
                "name": record.get('patient_name', '未知'),
                "gender": record.get('gender', '未知') or '未知',
                "age": record.get('age', '未知') or '未知',
                "patient_id": record.get('p_id', record.get('patient_id', '未知'))
            }
            
            steps = [
                {"id": 1, "label": "读取病人档案", "status": "done"},
                {"id": 2, "label": "整理检测结果", "status": "done"}
            ]
            
            detection_result = None
            saved_detection = record.get('detection_result')
            if saved_detection:
                if isinstance(saved_detection, str):
                    try:
                        detection_result = _json.loads(saved_detection)
                    except Exception:
                        detection_result = None
                elif isinstance(saved_detection, dict):
                    detection_result = saved_detection

            if not detection_result:
                series_id = record.get('series_id')
                if series_id:
                    preview_path = os.path.join(SERIES_FOLDER, series_id, 'preview.json')
                    if os.path.exists(preview_path):
                        try:
                            with open(preview_path, 'r', encoding='utf-8') as f:
                                preview_data = _json.load(f)
                            detection_result = {
                                "has_nodule": preview_data.get('has_nodule', False),
                                "diagnosis": preview_data.get('diagnosis', record.get('diagnosis', '未知')),
                                "probability": preview_data.get('probability', record.get('probability', 0)),
                                "lung_report": preview_data.get('lung_report', {}),
                                "mask_info": preview_data.get('mask_info', {}),
                                "image_stats": preview_data.get('image_stats', {}),
                                "series_id": series_id
                            }
                        except Exception as e:
                            logging.error(f"读取preview.json失败: {e}")

            if not detection_result:
                prob = record.get('probability', 0) or 0
                detection_result = {
                    "has_nodule": record.get('diagnosis') == '恶性高风险',
                    "diagnosis": record.get('diagnosis', '未知'),
                    "probability": prob,
                    "lung_report": {
                        "nodule_status_text": "可见肺结节（阳性）" if record.get('diagnosis') == '恶性高风险' else "未见明确结节（正常/阴性）",
                        "nodule_count_text": "孤立性肺结节 (SPN)",
                        "density_text": "实性结节 (Solid)",
                        "size_text": "详见影像分析",
                        "location_text": "肺部",
                        "lung_rads_text": "4A级：可疑" if prob > 0.5 else "2级：良性表现",
                        "lung_rads_desc": "建议复查" if prob > 0.5 else "建议年度体检"
                    },
                    "mask_info": {
                        "mask_area_pixels": "N/A",
                        "nodule_area_pixels": "N/A",
                        "mask_percent": "N/A",
                        "nodule_diameter_mm": "N/A"
                    },
                    "series_id": record.get('series_id')
                }
            
            steps.append({"id": 3, "label": "生成专业报告", "status": "running"})
            report_text = generate_ai_report(patient_info, detection_result, model_config=model_config)
            steps[-1]["status"] = "done"

            _record_api_usage(user_id, model_config['provider_key'], model_config['model'], tokens_used=len(report_text))

            steps.append({"id": 4, "label": "导出Markdown/PDF", "status": "running"})
            
            md_path = save_report_to_file(report_text, patient_info['patient_id'], history_id)
            pdf_path = save_report_to_pdf(
                patient_info, detection_result,
                patient_info['patient_id'], history_id
            )
            steps[-1]["status"] = "done"
            steps.append({"id": 5, "label": "回写历史与档案", "status": "running"})
            
            md_url = get_report_download_url(md_path)
            pdf_url = get_report_download_url(pdf_path)
            
            cursor.execute(
                "UPDATE history SET report_text = %s, report_file_url = %s, report_pdf_url = %s WHERE id = %s",
                (report_text, md_url, pdf_url, history_id)
            )
            
            if patient_id:
                cursor.execute("UPDATE patients SET notes = CONCAT(IFNULL(notes,''), %s) WHERE patient_id = %s",
                               (f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 已生成报告并回写。", patient_id))
            steps[-1]["status"] = "done"
            
        conn.commit()
        conn.close()
        
        return jsonify({
            "success": True,
            "message": "报告生成成功",
            "report_url": md_url,
            "report_pdf_url": pdf_url,
            "report_text": report_text[:500] + "..." if len(report_text) > 500 else report_text,
            "workflow_steps": steps
        })
        
    except Exception as e:
        logging.error(f"生成报告失败: {e}")
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/generate_report_stream', methods=['GET'])
def generate_report_stream():
    """流式生成AI检测报告（SSE），实时展示报告生成过程"""
    history_id = request.args.get('history_id', type=int)
    provider_key = request.args.get('provider_key', 'qwen')
    model_key = request.args.get('model_key', 'qwen-max')
    user_id = request.args.get('user_id', type=int)
    if not history_id:
        def err_gen():
            yield f"data: {json.dumps({'type': 'error', 'message': '缺少历史记录ID'})}\n\n"
        return Response(err_gen(), mimetype='text/event-stream')

    model_config = _get_model_config_for_user(user_id, provider_key, model_key)

    def event_stream():
        import json as _json
        conn = None
        try:
            conn = pymysql.connect(**DB_CONFIG)
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT h.*, p.name, p.gender, p.age, p.patient_id as p_id
                    FROM history h
                    LEFT JOIN patients p ON h.patient_id = p.patient_id
                    WHERE h.id = %s
                """, (history_id,))
                record = cursor.fetchone()

            if not record:
                yield f"data: {_json.dumps({'type': 'error', 'message': '记录不存在'})}\n\n"
                return

            patient_info = {
                "name": record.get('patient_name', '未知'),
                "gender": record.get('gender', '未知') or '未知',
                "age": record.get('age', '未知') or '未知',
                "patient_id": record.get('p_id', record.get('patient_id', '未知'))
            }

            yield f"data: {_json.dumps({'type': 'step', 'step': 1, 'label': '读取病人档案', 'status': 'done'})}\n\n"
            yield f"data: {_json.dumps({'type': 'step', 'step': 2, 'label': '整理检测结果', 'status': 'done'})}\n\n"

            detection_result = None
            saved_detection = record.get('detection_result')
            if saved_detection:
                if isinstance(saved_detection, str):
                    try:
                        detection_result = _json.loads(saved_detection)
                    except Exception:
                        detection_result = None
                elif isinstance(saved_detection, dict):
                    detection_result = saved_detection

            if not detection_result:
                series_id = record.get('series_id')
                if series_id:
                    preview_path = os.path.join(SERIES_FOLDER, series_id, 'preview.json')
                    if os.path.exists(preview_path):
                        try:
                            with open(preview_path, 'r', encoding='utf-8') as f:
                                preview_data = _json.load(f)
                            detection_result = {
                                "has_nodule": preview_data.get('has_nodule', False),
                                "diagnosis": preview_data.get('diagnosis', record.get('diagnosis', '未知')),
                                "probability": preview_data.get('probability', record.get('probability', 0)),
                                "lung_report": preview_data.get('lung_report', {}),
                                "mask_info": preview_data.get('mask_info', {}),
                                "image_stats": preview_data.get('image_stats', {}),
                                "series_id": series_id
                            }
                        except Exception as e:
                            logging.error(f"读取preview.json失败: {e}")

            if not detection_result:
                prob = record.get('probability', 0) or 0
                detection_result = {
                    "has_nodule": record.get('diagnosis') == '恶性高风险',
                    "diagnosis": record.get('diagnosis', '未知'),
                    "probability": prob,
                    "lung_report": {
                        "nodule_status_text": "可见肺结节（阳性）" if record.get('diagnosis') == '恶性高风险' else "未见明确结节（正常/阴性）",
                        "nodule_count_text": "孤立性肺结节 (SPN)",
                        "density_text": "实性结节 (Solid)",
                        "size_text": "详见影像分析",
                        "location_text": "肺部",
                        "lung_rads_text": "4A级：可疑" if prob > 0.5 else "2级：良性表现",
                        "lung_rads_desc": "建议复查" if prob > 0.5 else "建议年度体检"
                    },
                    "mask_info": {
                        "mask_area_pixels": "N/A",
                        "nodule_area_pixels": "N/A",
                        "mask_percent": "N/A",
                        "nodule_diameter_mm": "N/A"
                    },
                    "series_id": record.get('series_id')
                }

            yield f"data: {_json.dumps({'type': 'step', 'step': 3, 'label': 'AI生成报告', 'status': 'running'})}\n\n"

            full_report_text = ""
            for event in generate_ai_report_stream(patient_info, detection_result, model_config=model_config):
                if event["type"] == "chunk":
                    full_report_text += event["content"]
                    yield f"data: {_json.dumps({'type': 'chunk', 'content': event['content']})}\n\n"
                elif event["type"] == "full_text":
                    full_report_text = event["content"]
                yield ": keepalive\n\n"

            yield f"data: {_json.dumps({'type': 'step', 'step': 3, 'label': 'AI生成报告', 'status': 'done'})}\n\n"
            yield f"data: {_json.dumps({'type': 'step', 'step': 4, 'label': '生成PDF', 'status': 'running'})}\n\n"

            md_path = save_report_to_file(full_report_text, patient_info['patient_id'], history_id)
            pdf_path = save_report_to_pdf(
                patient_info, detection_result,
                patient_info['patient_id'], history_id
            )

            yield f"data: {_json.dumps({'type': 'step', 'step': 4, 'label': '生成PDF', 'status': 'done'})}\n\n"
            yield f"data: {_json.dumps({'type': 'step', 'step': 5, 'label': '回写历史与档案', 'status': 'running'})}\n\n"

            md_url = get_report_download_url(md_path)
            pdf_url = get_report_download_url(pdf_path)

            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE history SET report_text = %s, report_file_url = %s, report_pdf_url = %s WHERE id = %s",
                    (full_report_text, md_url, pdf_url, history_id)
                )
                patient_id = record.get('patient_id')
                if patient_id:
                    cursor.execute("UPDATE patients SET notes = CONCAT(IFNULL(notes,''), %s) WHERE patient_id = %s",
                                   (f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 已生成报告并回写。", patient_id))

            conn.commit()
            conn.close()

            _record_api_usage(user_id, model_config['provider_key'], model_config['model'], tokens_used=len(full_report_text))

            yield f"data: {_json.dumps({'type': 'step', 'step': 5, 'label': '回写历史与档案', 'status': 'done'})}\n\n"
            yield f"data: {_json.dumps({'type': 'done', 'pdf_url': pdf_url, 'report_url': md_url, 'history_id': history_id})}\n\n"

        except Exception as e:
            logging.error(f"流式生成报告失败: {e}")
            traceback.print_exc()
            yield f"data: {_json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    return Response(event_stream(), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@app.route('/download_report/<int:history_id>', methods=['GET'])
def download_report(history_id):
    """下载检测报告，支持format参数：pdf（默认）或md"""
    fmt = request.args.get('format', 'pdf').lower()
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT report_file_url, report_pdf_url, patient_name, filename FROM history WHERE id = %s",
                (history_id,)
            )
            record = cursor.fetchone()
        conn.close()
        
        if not record:
            return jsonify({"success": False, "error": "记录不存在"}), 404
        
        if fmt == 'pdf':
            url_field = 'report_pdf_url'
            mimetype = 'application/pdf'
            ext = 'pdf'
        else:
            url_field = 'report_file_url'
            mimetype = 'text/markdown'
            ext = 'md'
        
        report_url = record.get(url_field) or record.get('report_file_url')
        if not report_url:
            return jsonify({"success": False, "error": "报告不存在"}), 404
        
        report_filename = os.path.basename(report_url)
        report_path = os.path.join('static', 'reports', report_filename)
        
        if not os.path.exists(report_path):
            return jsonify({"success": False, "error": "报告文件不存在"}), 404
        
        download_name = f"肺结节检测报告_{record.get('patient_name', '未知')}_{history_id}.{ext}"
        
        return send_file(
            report_path,
            as_attachment=True,
            download_name=download_name,
            mimetype=mimetype
        )
        
    except Exception as e:
        logging.error(f"下载报告失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_report/<int:history_id>', methods=['GET'])
def get_report(history_id):
    """获取报告内容（用于预览）"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT report_text, report_file_url, report_pdf_url FROM history WHERE id = %s",
                (history_id,)
            )
            record = cursor.fetchone()
        conn.close()
        
        if not record:
            return jsonify({"success": False, "error": "记录不存在"}), 404
        
        if record.get('report_text'):
            return jsonify({
                "success": True,
                "report_text": record['report_text'],
                "report_url": record.get('report_file_url'),
                "report_pdf_url": record.get('report_pdf_url')
            })
        
        if record.get('report_file_url'):
            report_path = os.path.join('static', 'reports', os.path.basename(record['report_file_url']))
            if os.path.exists(report_path):
                with open(report_path, 'r', encoding='utf-8') as f:
                    report_text = f.read()
                return jsonify({
                    "success": True,
                    "report_text": report_text,
                    "report_url": record['report_file_url'],
                    "report_pdf_url": record.get('report_pdf_url')
                })
        
        return jsonify({"success": False, "error": "报告尚未生成"}), 404
        
    except Exception as e:
        logging.error(f"获取报告失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"success": True, "status": "ok", "message": "backend healthy"}), 200


@app.route('/get_available_models', methods=['GET'])
def get_available_models():
    providers = []
    for provider_key, provider in AI_PROVIDERS.items():
        models = []
        for model in provider["models"]:
            models.append({
                "model_key": model["key"],
                "model_name": model["name"],
                "description": model.get("description", "")
            })
        providers.append({
            "provider_key": provider_key,
            "provider_name": provider["name"],
            "env_key": provider["env_key"],
            "models": models
        })
    return jsonify({"success": True, "providers": providers})


@app.route('/get_user_api_keys', methods=['POST'])
def get_user_api_keys():
    data = request.json
    user_id = data.get('user_id')
    if not user_id:
        return jsonify({"success": False, "error": "缺少用户ID"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT provider_name, api_key FROM user_api_keys WHERE user_id = %s",
                (user_id,)
            )
            rows = cursor.fetchall()
        conn.close()

        keys = {}
        for row in rows:
            raw_key = row['api_key']
            masked = raw_key[:4] + '*' * (len(raw_key) - 8) + raw_key[-4:] if len(raw_key) > 8 else '****'
            keys[row['provider_name']] = {
                "has_key": True,
                "masked": masked
            }

        for provider_key in AI_PROVIDERS:
            if provider_key not in keys:
                keys[provider_key] = {"has_key": False, "masked": ""}

        return jsonify({"success": True, "keys": keys})
    except Exception as e:
        logging.error(f"获取API Keys失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/save_api_key', methods=['POST'])
def save_api_key():
    data = request.json
    user_id = data.get('user_id')
    provider_name = data.get('provider_name')
    api_key = data.get('api_key', '').strip()

    if not user_id or not provider_name:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    if provider_name not in AI_PROVIDERS:
        return jsonify({"success": False, "error": "不支持的模型提供商"}), 400

    if not api_key:
        return jsonify({"success": False, "error": "API Key不能为空"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO user_api_keys (user_id, provider_name, api_key)
                   VALUES (%s, %s, %s)
                   ON DUPLICATE KEY UPDATE api_key = VALUES(api_key)""",
                (user_id, provider_name, api_key)
            )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "API Key保存成功"})
    except Exception as e:
        logging.error(f"保存API Key失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/delete_api_key', methods=['POST'])
def delete_api_key():
    data = request.json
    user_id = data.get('user_id')
    provider_name = data.get('provider_name')

    if not user_id or not provider_name:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM user_api_keys WHERE user_id = %s AND provider_name = %s",
                (user_id, provider_name)
            )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "API Key已删除"})
    except Exception as e:
        logging.error(f"删除API Key失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_user_api_keys_raw', methods=['POST'])
def get_user_api_keys_raw():
    data = request.json
    user_id = data.get('user_id')
    provider_name = data.get('provider_name')

    if not user_id or not provider_name:
        return jsonify({"success": False, "error": "缺少必要参数"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT api_key FROM user_api_keys WHERE user_id = %s AND provider_name = %s",
                (user_id, provider_name)
            )
            row = cursor.fetchone()
        conn.close()

        if row:
            return jsonify({"success": True, "api_key": row['api_key']})
        else:
            return jsonify({"success": False, "error": "未找到该提供商的API Key"}), 404
    except Exception as e:
        logging.error(f"获取原始API Key失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/get_api_usage_stats', methods=['POST'])
def get_api_usage_stats():
    data = request.json
    user_id = data.get('user_id')
    if not user_id:
        return jsonify({"success": False, "error": "缺少用户ID"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                """SELECT provider_name, model_key, request_count, total_tokens, last_used_at
                   FROM api_usage_stats WHERE user_id = %s ORDER BY provider_name, model_key""",
                (user_id,)
            )
            rows = cursor.fetchall()
        conn.close()

        stats = {}
        for row in rows:
            provider = row['provider_name']
            if provider not in stats:
                stats[provider] = {
                    "provider_name": AI_PROVIDERS.get(provider, {}).get("name", provider),
                    "models": []
                }
            stats[provider]["models"].append({
                "model_key": row['model_key'],
                "request_count": row['request_count'],
                "total_tokens": row['total_tokens'],
                "last_used_at": row['last_used_at'].strftime('%Y-%m-%d %H:%M:%S') if row['last_used_at'] else ''
            })

        return jsonify({"success": True, "stats": stats})
    except Exception as e:
        logging.error(f"获取用量统计失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


DB_QUERY_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_patients",
            "description": "按姓名或病历号搜索病人，返回匹配的病人列表",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "搜索关键词，可以是病人姓名或病历号"}
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_patient_detail",
            "description": "获取指定病人的详细信息，包括基本信息、肺部状态、检测历史记录",
            "parameters": {
                "type": "object",
                "properties": {
                    "patient_id": {"type": "string", "description": "病人病历号"}
                },
                "required": ["patient_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_detection_detail",
            "description": "获取某次检测的详细结果，包括诊断结论、概率、报告内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "history_id": {"type": "integer", "description": "检测记录ID"}
                },
                "required": ["history_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_recent_detections",
            "description": "获取最近的检测记录列表",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "返回记录数量，默认10"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_statistics",
            "description": "获取系统整体统计数据，包括病人总数、检测总数、结节分布等",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_patient_list",
            "description": "获取病人列表，支持分页",
            "parameters": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer", "description": "页码，默认1"},
                    "per_page": {"type": "integer", "description": "每页数量，默认10"}
                }
            }
        }
    }
]

AI_CHAT_SYSTEM_PROMPT = """你是一位肺部影像诊断AI助手，服务于医生用户。你可以通过调用函数来查询数据库中的病人信息、检测记录和统计数据。

你的能力：
1. 搜索病人（按姓名或病历号）
2. 查看病人详细信息和检测历史
3. 查看具体检测结果和报告
4. 查看最近的检测记录
5. 查看系统统计数据
6. 浏览病人列表

回答规则：
- 当医生询问病人信息、检测结果、统计数据时，务必先调用对应函数获取真实数据，再基于数据回答
- 回答要专业、简洁，使用中文
- 如果查询无结果，如实告知医生
- 不要编造数据，所有信息必须来自数据库查询结果
- 对于医学建议，应注明"仅供参考，请结合临床判断"
- 如果医生的问题与数据库查询无关，可以直接回答"""


def _execute_db_function(func_name, args, user_id):
    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            if func_name == "search_patients":
                keyword = args.get("keyword", "")
                cursor.execute(
                    """SELECT patient_id, name, gender, age, lung_status, phone, created_at
                       FROM patients WHERE user_id = %s AND (name LIKE %s OR patient_id LIKE %s)
                       ORDER BY created_at DESC LIMIT 20""",
                    (user_id, f"%{keyword}%", f"%{keyword}%")
                )
                rows = cursor.fetchall()
                conn.close()
                return {"patients": rows, "count": len(rows)}

            elif func_name == "get_patient_detail":
                patient_id = args.get("patient_id", "")
                cursor.execute(
                    "SELECT * FROM patients WHERE user_id = %s AND patient_id = %s",
                    (user_id, patient_id)
                )
                patient = cursor.fetchone()
                if patient:
                    cursor.execute(
                        """SELECT id, filename, diagnosis, probability, is_archived, created_at
                           FROM history WHERE user_id = %s AND patient_id = %s
                           ORDER BY created_at DESC LIMIT 20""",
                        (user_id, patient_id)
                    )
                    records = cursor.fetchall()
                    patient['detection_records'] = records
                    patient['record_count'] = len(records)
                conn.close()
                return {"patient": patient}

            elif func_name == "get_detection_detail":
                history_id = args.get("history_id", 0)
                cursor.execute(
                    """SELECT h.*, p.name, p.gender, p.age
                       FROM history h LEFT JOIN patients p ON h.patient_id = p.patient_id
                       WHERE h.id = %s AND h.user_id = %s""",
                    (history_id, user_id)
                )
                record = cursor.fetchone()
                conn.close()
                return {"record": record}

            elif func_name == "get_recent_detections":
                limit = args.get("limit", 10)
                cursor.execute(
                    """SELECT h.id, h.patient_id, h.patient_name, h.filename, h.diagnosis,
                              h.probability, h.is_archived, h.created_at
                       FROM history h WHERE h.user_id = %s
                       ORDER BY h.created_at DESC LIMIT %s""",
                    (user_id, limit)
                )
                rows = cursor.fetchall()
                conn.close()
                return {"detections": rows, "count": len(rows)}

            elif func_name == "get_statistics":
                cursor.execute("SELECT COUNT(*) as cnt FROM patients WHERE user_id = %s", (user_id,))
                total_patients = cursor.fetchone()['cnt']
                cursor.execute("SELECT COUNT(*) as cnt FROM history WHERE user_id = %s", (user_id,))
                total_detections = cursor.fetchone()['cnt']
                cursor.execute(
                    """SELECT diagnosis, COUNT(*) as cnt FROM history
                       WHERE user_id = %s AND diagnosis IS NOT NULL AND diagnosis != ''
                       GROUP BY diagnosis ORDER BY cnt DESC""",
                    (user_id,)
                )
                diagnosis_stats = cursor.fetchall()
                cursor.execute(
                    """SELECT COUNT(*) as cnt FROM history
                       WHERE user_id = %s AND is_archived = TRUE""",
                    (user_id,)
                )
                archived = cursor.fetchone()['cnt']
                conn.close()
                return {
                    "total_patients": total_patients,
                    "total_detections": total_detections,
                    "archived": archived,
                    "diagnosis_distribution": diagnosis_stats
                }

            elif func_name == "get_patient_list":
                page = args.get("page", 1)
                per_page = args.get("per_page", 10)
                offset = (page - 1) * per_page
                cursor.execute("SELECT COUNT(*) as cnt FROM patients WHERE user_id = %s", (user_id,))
                total = cursor.fetchone()['cnt']
                cursor.execute(
                    """SELECT patient_id, name, gender, age, lung_status, created_at
                       FROM patients WHERE user_id = %s
                       ORDER BY created_at DESC LIMIT %s OFFSET %s""",
                    (user_id, per_page, offset)
                )
                rows = cursor.fetchall()
                conn.close()
                return {"patients": rows, "total": total, "page": page, "per_page": per_page}

            conn.close()
            return {"error": f"未知函数: {func_name}"}
    except Exception as e:
        logging.error(f"执行数据库函数 {func_name} 失败: {e}")
        return {"error": str(e)}


def _get_chat_model_config(user_id, provider_key=None, model_key=None):
    if not provider_key:
        provider_key = "qwen"
    if not model_key:
        model_key = "qwen-max"

    provider = AI_PROVIDERS.get(provider_key)
    if not provider:
        provider = AI_PROVIDERS.get("qwen", {})
        provider_key = "qwen"
        model_key = "qwen-max"

    api_base = provider.get("api_base", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    env_key = provider.get("env_key", "DASHSCOPE_API_KEY")

    model_exists = any(m["key"] == model_key for m in provider.get("models", []))
    if not model_exists:
        model_key = provider["models"][0]["key"] if provider.get("models") else "qwen-max"

    api_key = None
    if user_id:
        try:
            conn = pymysql.connect(**DB_CONFIG)
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT api_key FROM user_api_keys WHERE user_id = %s AND provider_name = %s",
                    (user_id, provider_key)
                )
                row = cursor.fetchone()
                if row:
                    api_key = row['api_key']
            conn.close()
        except Exception:
            pass

    if not api_key:
        api_key = os.environ.get(env_key, "")

    return {"api_key": api_key, "api_base": api_base, "model": model_key, "provider_key": provider_key}


@app.route('/ai_chat', methods=['POST'])
def ai_chat():
    data = request.json
    messages = data.get('messages', [])
    user_id = data.get('user_id')
    provider_key = data.get('provider_key', 'qwen')
    model_key = data.get('model_key', 'qwen-max')

    if not messages:
        return jsonify({"success": False, "error": "缺少消息"}), 400

    model_config = _get_chat_model_config(user_id, provider_key, model_key)
    api_key = model_config.get('api_key', '')
    if not api_key:
        return jsonify({"success": False, "error": "未配置API Key，请在API Key管理页面配置对应提供商的Key"}), 400

    system_msg = {"role": "system", "content": AI_CHAT_SYSTEM_PROMPT}
    full_messages = [system_msg] + messages

    def generate():
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": model_config["model"],
                "messages": full_messages,
                "temperature": 0.7,
                "max_tokens": 2048,
                "tools": DB_QUERY_TOOLS,
                "tool_choice": "auto",
                "stream": True,
                "stream_options": {"include_usage": True}
            }

            api_base = model_config["api_base"]
            resp = requests.post(
                f"{api_base}/chat/completions",
                headers=headers,
                json=payload,
                stream=True,
                timeout=120
            )

            if resp.status_code != 200:
                yield f"data: {json.dumps({'type': 'error', 'content': f'AI API错误: HTTP {resp.status_code}'})}\n\n"
                return

            tool_calls_buffer = {}
            content_buffer = ""
            reasoning_buffer = ""
            total_tokens = 0

            for line in resp.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)

                    if "usage" in chunk and chunk["usage"]:
                        total_tokens += chunk["usage"].get("total_tokens", 0)

                    choices = chunk.get("choices", [])
                    if not choices:
                        continue

                    delta = choices[0].get("delta", {})

                    if "tool_calls" in delta:
                        for tc in delta["tool_calls"]:
                            idx = tc.get("index", 0)
                            if idx not in tool_calls_buffer:
                                tool_calls_buffer[idx] = {
                                    "id": tc.get("id", ""),
                                    "function": {"name": "", "arguments": ""}
                                }
                            if "id" in tc:
                                tool_calls_buffer[idx]["id"] = tc["id"]
                            if "function" in tc:
                                if "name" in tc["function"] and tc["function"]["name"]:
                                    tool_calls_buffer[idx]["function"]["name"] = tc["function"]["name"]
                                if "arguments" in tc["function"] and tc["function"]["arguments"] is not None:
                                    tool_calls_buffer[idx]["function"]["arguments"] += tc["function"]["arguments"]

                    if "content" in delta and delta["content"]:
                        content_buffer += delta["content"]
                        yield f"data: {json.dumps({'type': 'chunk', 'content': delta['content']})}\n\n"

                    if "reasoning_content" in delta and delta["reasoning_content"]:
                        reasoning_buffer += delta["reasoning_content"]

                except json.JSONDecodeError:
                    continue

            if tool_calls_buffer:
                yield f"data: {json.dumps({'type': 'status', 'content': '正在查询数据库...'})}\n\n"

                assistant_msg = {"role": "assistant", "tool_calls": []}
                if reasoning_buffer:
                    assistant_msg["reasoning_content"] = reasoning_buffer
                if content_buffer:
                    assistant_msg["content"] = content_buffer
                for idx in sorted(tool_calls_buffer.keys()):
                    tc = tool_calls_buffer[idx]
                    assistant_msg["tool_calls"].append({
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["function"]["name"],
                            "arguments": tc["function"]["arguments"]
                        }
                    })

                full_messages.append(assistant_msg)

                for idx in sorted(tool_calls_buffer.keys()):
                    tc = tool_calls_buffer[idx]
                    func_name = tc["function"]["name"]
                    try:
                        func_args = json.loads(tc["function"]["arguments"])
                    except json.JSONDecodeError:
                        func_args = {}

                    result = _execute_db_function(func_name, func_args, user_id)
                    result_str = json.dumps(result, ensure_ascii=False, default=str)

                    full_messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": result_str
                    })

                payload2 = {
                    "model": model_config["model"],
                    "messages": full_messages,
                    "temperature": 0.7,
                    "max_tokens": 2048,
                    "stream": True,
                    "stream_options": {"include_usage": True}
                }

                resp2 = requests.post(
                    f"{api_base}/chat/completions",
                    headers=headers,
                    json=payload2,
                    stream=True,
                    timeout=120
                )

                if resp2.status_code == 200:
                    for line in resp2.iter_lines(decode_unicode=True):
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)

                            if "usage" in chunk and chunk["usage"]:
                                total_tokens += chunk["usage"].get("total_tokens", 0)

                            choices = chunk.get("choices", [])
                            if not choices:
                                continue

                            delta = choices[0].get("delta", {})
                            if "content" in delta and delta["content"]:
                                yield f"data: {json.dumps({'type': 'chunk', 'content': delta['content']})}\n\n"
                        except json.JSONDecodeError:
                            continue
                else:
                    err_body = resp2.text[:500] if resp2.text else ''
                    logging.error(f"AI二次调用失败: HTTP {resp2.status_code}, body={err_body}")
                    yield f"data: {json.dumps({'type': 'error', 'content': f'AI二次调用失败: HTTP {resp2.status_code}'})}\n\n"

            yield "data: [DONE]\n\n"

            _record_api_usage(user_id, model_config.get('provider_key', 'qwen'), model_config.get('model', 'qwen-max'), total_tokens)

        except Exception as e:
            logging.error(f"AI Chat流式异常: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': f'服务异常: {str(e)}'})}\n\n"

    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no'
        }
    )


@app.route('/conversations', methods=['GET'])
def list_conversations():
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"success": False, "error": "缺少user_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, title, provider_key, model_key, created_at, updated_at FROM chat_conversations WHERE user_id = %s ORDER BY updated_at DESC",
                (user_id,)
            )
            conversations = cursor.fetchall()
        conn.close()

        result = []
        for c in conversations:
            result.append({
                "id": c['id'],
                "title": c['title'],
                "provider_key": c['provider_key'],
                "model_key": c['model_key'],
                "created_at": c['created_at'].strftime('%Y-%m-%d %H:%M:%S') if c['created_at'] else '',
                "updated_at": c['updated_at'].strftime('%Y-%m-%d %H:%M:%S') if c['updated_at'] else ''
            })

        return jsonify({"success": True, "conversations": result})
    except Exception as e:
        logging.error(f"获取对话列表失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/conversations', methods=['POST'])
def create_conversation():
    data = request.json
    user_id = data.get('user_id')
    title = data.get('title', '新对话')
    provider_key = data.get('provider_key', 'qwen')
    model_key = data.get('model_key', 'qwen-max')

    if not user_id:
        return jsonify({"success": False, "error": "缺少user_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO chat_conversations (user_id, title, provider_key, model_key) VALUES (%s, %s, %s, %s)",
                (user_id, title, provider_key, model_key)
            )
            conv_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return jsonify({"success": True, "conversation_id": conv_id})
    except Exception as e:
        logging.error(f"创建对话失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/conversations/<int:conv_id>', methods=['GET'])
def get_conversation(conv_id):
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"success": False, "error": "缺少user_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, title, provider_key, model_key, created_at, updated_at FROM chat_conversations WHERE id = %s AND user_id = %s",
                (conv_id, user_id)
            )
            conv = cursor.fetchone()
            if not conv:
                conn.close()
                return jsonify({"success": False, "error": "对话不存在"}), 404

            cursor.execute(
                "SELECT id, role, content, created_at FROM chat_messages WHERE conversation_id = %s ORDER BY id ASC",
                (conv_id,)
            )
            messages = cursor.fetchall()
        conn.close()

        result = {
            "id": conv['id'],
            "title": conv['title'],
            "provider_key": conv['provider_key'],
            "model_key": conv['model_key'],
            "created_at": conv['created_at'].strftime('%Y-%m-%d %H:%M:%S') if conv['created_at'] else '',
            "updated_at": conv['updated_at'].strftime('%Y-%m-%d %H:%M:%S') if conv['updated_at'] else '',
            "messages": [{"role": m['role'], "content": m['content']} for m in messages]
        }

        return jsonify({"success": True, "conversation": result})
    except Exception as e:
        logging.error(f"获取对话详情失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/conversations/<int:conv_id>', methods=['DELETE'])
def delete_conversation(conv_id):
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"success": False, "error": "缺少user_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM chat_messages WHERE conversation_id = %s", (conv_id,))
            cursor.execute("DELETE FROM chat_conversations WHERE id = %s AND user_id = %s", (conv_id, user_id))
        conn.commit()
        conn.close()

        return jsonify({"success": True})
    except Exception as e:
        logging.error(f"删除对话失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/conversations/<int:conv_id>/messages', methods=['POST'])
def save_messages(conv_id):
    data = request.json
    user_id = data.get('user_id')
    messages = data.get('messages', [])

    if not user_id:
        return jsonify({"success": False, "error": "缺少user_id"}), 400

    try:
        conn = pymysql.connect(**DB_CONFIG)
        with conn.cursor() as cursor:
            cursor.execute("SELECT id FROM chat_conversations WHERE id = %s AND user_id = %s", (conv_id, user_id))
            if not cursor.fetchone():
                conn.close()
                return jsonify({"success": False, "error": "对话不存在"}), 404

            cursor.execute("DELETE FROM chat_messages WHERE conversation_id = %s", (conv_id,))

            for msg in messages:
                cursor.execute(
                    "INSERT INTO chat_messages (conversation_id, role, content) VALUES (%s, %s, %s)",
                    (conv_id, msg.get('role', 'user'), msg.get('content', ''))
                )

            first_user_msg = next((m['content'] for m in messages if m.get('role') == 'user'), None)
            if first_user_msg:
                title = first_user_msg[:50] + ('...' if len(first_user_msg) > 50 else '')
                cursor.execute("UPDATE chat_conversations SET title = %s WHERE id = %s", (title, conv_id))

        conn.commit()
        conn.close()

        return jsonify({"success": True})
    except Exception as e:
        logging.error(f"保存消息失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.errorhandler(Exception)
def handle_exception(e):
    if isinstance(e, HTTPException):
        return jsonify({"success": False, "error": e.description}), e.code
    logging.error(f"Unhandled exception: {e}")
    return jsonify({"success": False, "error": "服务器内部错误"}), 500


if __name__ == '__main__':
    print("=" * 60)
    print("肺结节智能检测系统 v2.0")
    print(f"数据库: {DB_CONFIG['host']}:{DB_CONFIG['database']}")
    print("=" * 60)
    app.run(host='0.0.0.0', port=5000, debug=False)
