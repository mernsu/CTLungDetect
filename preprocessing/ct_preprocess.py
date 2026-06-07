import numpy as np
import SimpleITK as sitk
import cv2


def apply_windowing(image, window_center, window_width):
    img_min = window_center - window_width / 2
    img_max = window_center + window_width / 2
    windowed_image = np.clip(image, img_min, img_max)
    return windowed_image


def normalize_image(image, min_val, max_val):
    if max_val - min_val == 0:
        return np.zeros_like(image, dtype=np.uint8)
    return ((image - min_val) / (max_val - min_val) * 255).astype(np.uint8)


def lung_window(image):
    return apply_windowing(image, -600, 1500)


def mediastinum_window(image):
    return apply_windowing(image, 40, 350)


def bone_window(image):
    return apply_windowing(image, 400, 1800)


def load_dicom_series(dicom_path):
    reader = sitk.ImageSeriesReader()
    series_ids = reader.GetGDCMSeriesIDs(dicom_path)
    if not series_ids:
        raise ValueError(f"No DICOM series found in {dicom_path}")
        
    series_file_names = reader.GetGDCMSeriesFileNames(dicom_path, series_ids[0])
    reader.SetFileNames(series_file_names)
    image = reader.Execute()
    
    return image


def resample_image(image, new_spacing=[1, 1, 1]):
    original_spacing = np.array(image.GetSpacing())
    original_size = np.array(image.GetSize())
    
    new_size = np.round(original_size * (original_spacing / new_spacing)).astype(int)
    new_size = [int(s) for s in new_size]
    
    resampler = sitk.ResampleImageFilter()
    resampler.SetOutputSpacing(new_spacing)
    resampler.SetSize(new_size)
    resampler.SetOutputDirection(image.GetDirection())
    resampler.SetOutputOrigin(image.GetOrigin())
    resampler.SetTransform(sitk.Transform())
    resampler.SetDefaultPixelValue(image.GetPixelIDValue())
    
    resampler.SetInterpolator(sitk.sitkLinear)
    
    return resampler.Execute(image)


def get_lung_mask(image):
    image_array = sitk.GetArrayFromImage(image)
    image_array = image_array.astype(np.int16)
    
    lung_window_array = lung_window(image_array)
    
    lung_window_normalized = normalize_image(lung_window_array, 
                                            lung_window_array.min(), 
                                            lung_window_array.max())
    
    _, binary_mask = cv2.threshold(lung_window_normalized, 60, 255, cv2.THRESH_BINARY)
    
    kernel = np.ones((5, 5), np.uint8)
    binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_CLOSE, kernel)
    binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_OPEN, kernel)
    
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary_mask, connectivity=8)
    
    if num_labels < 3:
        return binary_mask
    
    stats = stats[1:]
    areas = stats[:, cv2.CC_STAT_AREA]
    
    sorted_indices = np.argsort(areas)[::-1]
    if len(sorted_indices) >= 2:
        lung_indices = sorted_indices[:2] + 1
    else:
        lung_indices = sorted_indices[:1] + 1
        
    lung_mask = np.zeros_like(labels)
    for idx in lung_indices:
        lung_mask[labels == idx] = 255
        
    return lung_mask


def preprocess_ct_image(image_path, output_path=None):
    image = load_dicom_series(image_path)
    
    resampled_image = resample_image(image)
    
    image_array = sitk.GetArrayFromImage(resampled_image)
    
    lung_mask = get_lung_mask(resampled_image)
    
    masked_image = image_array * (lung_mask > 0)
    
    windowed_image = lung_window(masked_image)
    
    normalized_image = normalize_image(windowed_image, 
                                      windowed_image.min(), 
                                      windowed_image.max())
    
    if output_path:
        np.save(output_path, normalized_image)
        
    return normalized_image, lung_mask, resampled_image.GetSpacing()
