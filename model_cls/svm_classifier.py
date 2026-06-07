import numpy as np
import joblib
import cv2
import SimpleITK as sitk

try:
    from radiomics import featureextractor
    HAS_RADIOMICS = True
except ImportError:
    HAS_RADIOMICS = False


class SVMClassifier:
    def __init__(self, model_path='model_cls/svm_model.pkl', 
                 scaler_path='model_cls/scaler.pkl',
                 pca_path='model_cls/pca.pkl'):
        self.model = joblib.load(model_path)
        self.scaler = joblib.load(scaler_path)
        self.pca = joblib.load(pca_path)
        self.feature_names = self._get_feature_names()
        
    def _get_feature_names(self):
        radiomics_features = [
            'original_shape2D_Elongation', 'original_shape2D_Flatness',
            'original_shape2D_MajorAxisLength', 'original_shape2D_MinorAxisLength',
            'original_shape2D_Perimeter', 'original_shape2D_Area',
            'original_firstorder_Mean', 'original_firstorder_StandardDeviation',
            'original_firstorder_Skewness', 'original_firstorder_Kurtosis',
            'original_firstorder_Entropy', 'original_firstorder_Energy',
            'original_firstorder_Minimum', 'original_firstorder_Maximum',
            'original_firstorder_Range', 'original_firstorder_InterquartileRange',
            'original_glcm_Autocorrelation', 'original_glcm_Contrast',
            'original_glcm_Correlation', 'original_glcm_Energy',
            'original_glcm_Entropy', 'original_glcm_Homogeneity',
            'original_glcm_MaximumProbability', 'original_glcm_SumAverage',
            'original_glcm_SumEntropy', 'original_glcm_SumVariance'
        ]
        
        resnet_features = [f'resnet_feature_{i}' for i in range(512)]
        
        return radiomics_features + resnet_features
        
    def preprocess(self, feature_vector):
        expected_len = 614
        if len(feature_vector) < expected_len:
            feature_vector = np.pad(feature_vector, (0, expected_len - len(feature_vector)), mode='constant')
        elif len(feature_vector) > expected_len:
            feature_vector = feature_vector[:expected_len]
        
        X_scaled = self.scaler.transform([feature_vector])
        X_pca = self.pca.transform(X_scaled)
        return X_pca
        
    def predict(self, feature_vector):
        X_processed = self.preprocess(feature_vector)
        prediction = self.model.predict(X_processed)[0]
        probability = self.model.predict_proba(X_processed)[0][1]
        return prediction, probability
        
    def extract_features(self, img_np, mask_np):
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
                img_sitk.SetSpacing((1.0, 1.0))
                mask_sitk.SetSpacing((1.0, 1.0))
                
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
        
        contours, _ = cv2.findContours(mask_np, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)
            perimeter = cv2.arcLength(largest_contour, True)
            x, y, w, h = cv2.boundingRect(largest_contour)
            aspect_ratio = float(w) / h if h != 0 else 0
        else:
            area = 0
            perimeter = 0
            aspect_ratio = 0
        
        feature_vector.extend([area, perimeter, aspect_ratio])
        
        if len(feature_vector) < 93:
            feature_vector.extend([0.0] * (93 - len(feature_vector)))
        
        return feature_vector
