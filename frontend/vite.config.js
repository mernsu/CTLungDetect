import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

// https://vite.dev/config/
export default defineConfig({
  base: './',
  plugins: [
    vue(),
    vueDevTools(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    },
  },
  server: {
    proxy: {
      '/login': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/register': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_user_info': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/update_user_info': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/change_password': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/predict': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        timeout: 120000,
      },
      '/predict_series': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        timeout: 120000,
      },
      '/upload_ct_preview': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        timeout: 120000,
      },
      '/detect_series': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        timeout: 120000,
      },
      '/get_history': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_patients': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_patient_by_id': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_patient_records': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/add_patient': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/update_patient': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/delete_patient': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/archive_record': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/verify_archive_key': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/delete_record': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/clear_history': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_series_preview': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_series_volume': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_series_mask': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_series_nodule_mask': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_volume_mesh': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/check_mesh_cache': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_series_slice_image': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/generate_dicom_preview': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/generate_npy_preview': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/generate_mhd_preview': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/submit_correction': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_dashboard_stats': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/generate_report': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/download_report': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_report': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/generate_report_stream': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/save_mask_correction': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_available_models': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_user_api_keys': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_user_api_keys_raw': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/save_api_key': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/delete_api_key': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_api_usage_stats': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/ai_chat': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/conversations': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/get_correction_history': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/load_correction_data': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
})
