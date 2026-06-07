import os
import numpy as np
import pandas as pd
from tqdm import tqdm
import cv2
import SimpleITK as sitk
import torch
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image

try:
    from radiomics import featureextractor
    HAS_RADIOMICS = True
except ImportError:
    HAS_RADIOMICS = False
    print("Warning: pyradiomics not available, using simplified feature extraction")

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

resnet = models.resnet18(pretrained=True)
resnet = torch.nn.Sequential(*list(resnet.children())[:-1])
resnet.to(device)
resnet.eval()

resnet_transforms = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

if HAS_RADIOMICS:
    extractor = featureextractor.RadiomicsFeatureExtractor()
    extractor.enableFeatureClassByName('shape2D')
    extractor.enableFeatureClassByName('firstorder')
    extractor.enableFeatureClassByName('glcm')
    extractor.settings['force2D'] = True
    extractor.settings['label'] = 1


def extract_image_features(img_np, mask_np):
    feature_vector = []
    
    if HAS_RADIOMICS:
        try:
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
    
    if len(feature_vector) < 93:
        feature_vector.extend([0.0] * (93 - len(feature_vector)))
    
    try:
        img_windowed = np.clip(img_np, -1000, 400)
        img_normalized = ((img_windowed - img_windowed.min()) / 
                         (img_windowed.max() - img_windowed.min() + 1e-8) * 255).astype(np.uint8)
        
        roi_pil = Image.fromarray(img_normalized).convert("RGB")
        
        with torch.no_grad():
            deep_features = resnet(resnet_transforms(roi_pil).unsqueeze(0).to(device)).squeeze().cpu().numpy()
        
        feature_vector.extend(deep_features.tolist())
    except Exception as e:
        print(f"ResNet feature extraction failed: {e}")
        feature_vector.extend([0.0] * 512)
    
    expected_len = 614
    if len(feature_vector) < expected_len:
        feature_vector.extend([0.0] * (expected_len - len(feature_vector)))
    elif len(feature_vector) > expected_len:
        feature_vector = feature_vector[:expected_len]
        
    return feature_vector


def batch_extract_features(image_dir, mask_dir, output_file):
    image_files = [f for f in os.listdir(image_dir) if f.endswith('.npy')]
    
    features_list = []
    filenames = []
    
    for filename in tqdm(image_files):
        img_path = os.path.join(image_dir, filename)
        mask_path = os.path.join(mask_dir, filename)
        
        if not os.path.exists(mask_path):
            continue
            
        img_np = np.load(img_path)
        mask_np = np.load(mask_path)
        
        if img_np.ndim == 3:
            mid_slice = img_np.shape[0] // 2
            img_2d = img_np[mid_slice]
            mask_2d = mask_np[mid_slice]
        else:
            img_2d = img_np
            mask_2d = mask_np
        
        features = extract_image_features(img_2d, mask_2d)
        
        features_list.append(features)
        filenames.append(filename)
    
    feature_names = [f'feature_{i}' for i in range(len(features_list[0]))] if features_list else []
    df = pd.DataFrame(features_list, columns=feature_names)
    df['filename'] = filenames
    
    df.to_csv(output_file, index=False)
    print(f"Extracted features for {len(features_list)} samples. Saved to {output_file}")


if __name__ == "__main__":
    image_dir = "dataset/train_2d/images"
    mask_dir = "dataset/train_2d/masks"
    output_file = "model_cls/fusion_features.csv"
    batch_extract_features(image_dir, mask_dir, output_file)
