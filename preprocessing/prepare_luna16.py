import os
import numpy as np
import pandas as pd
import SimpleITK as sitk
from glob import glob
from tqdm import tqdm


def load_annotations(annotation_path):
    annotations = pd.read_csv(annotation_path)
    return annotations



def load_ct_scan(mhd_path):
    image = sitk.ReadImage(mhd_path)
    spacing = np.array(image.GetSpacing())
    origin = np.array(image.GetOrigin())

    image_array = sitk.GetArrayFromImage(image).astype(np.int16)
    image_array[image_array <= -2000] = -1000

    return image_array, spacing, origin


def world_to_voxel_coordinates(world_coordinates, origin, spacing):
    voxel_coordinates = np.absolute(world_coordinates - origin)
    voxel_coordinates = voxel_coordinates / spacing
    return voxel_coordinates.astype(int)


def extract_nodule_candidate(image_array, center, diameter_mm, spacing, margin=10):
    diameter_voxel = diameter_mm / spacing[0]
    radius_voxel = int(diameter_voxel / 2) + margin
    
    z, y, x = center
    
    z_start = max(0, z - radius_voxel)
    z_end = min(image_array.shape[0], z + radius_voxel + 1)
    y_start = max(0, y - radius_voxel)
    y_end = min(image_array.shape[1], y + radius_voxel + 1)
    x_start = max(0, x - radius_voxel)
    x_end = min(image_array.shape[2], x + radius_voxel + 1)
    
    nodule_crop = image_array[z_start:z_end, y_start:y_end, x_start:x_end]
    
    return nodule_crop


def create_nodule_mask(image_shape, center, diameter_mm, spacing):
    diameter_voxel = diameter_mm / spacing[0]
    radius_voxel = int(diameter_voxel / 2)
    
    mask = np.zeros(image_shape, dtype=np.uint8)
    
    z, y, x = center
    
    z_start = max(0, z - radius_voxel)
    z_end = min(image_shape[0], z + radius_voxel + 1)
    y_start = max(0, y - radius_voxel)
    y_end = min(image_shape[1], y + radius_voxel + 1)
    x_start = max(0, x - radius_voxel)
    x_end = min(image_shape[2], x + radius_voxel + 1)
    
    zs, ys, xs = np.meshgrid(
        np.arange(z_start, z_end),
        np.arange(y_start, y_end),
        np.arange(x_start, x_end),
        indexing='ij'
    )
    
    distance = np.sqrt(
        (zs - z)**2 + 
        (ys - y)**2 + 
        (xs - x)**2
    )
    
    mask[zs[distance <= radius_voxel], 
         ys[distance <= radius_voxel], 
         xs[distance <= radius_voxel]] = 1
    
    return mask


def prepare_luna16_dataset(ct_scans_dir, annotations_path, output_dir, nodule_size=32):
    os.makedirs(os.path.join(output_dir, 'images'), exist_ok=True)
    os.makedirs(os.path.join(output_dir, 'masks'), exist_ok=True)
    
    annotations = load_annotations(annotations_path)
    
    series_groups = annotations.groupby('seriesuid')
    
    for series_uid, group in tqdm(series_groups):
        scan_paths = glob(os.path.join(ct_scans_dir, f"**/{series_uid}.mhd"), recursive=True)
        if not scan_paths:
            continue
        mhd_path = scan_paths[0]

        image_array, spacing, origin = load_ct_scan(mhd_path)
        
        for idx, row in group.iterrows():
            world_coords = np.array([row['coordZ'], row['coordY'], row['coordX']])
            
            voxel_coords = world_to_voxel_coordinates(world_coords, origin, spacing)
            
            nodule_crop = extract_nodule_candidate(
                image_array, 
                voxel_coords, 
                row['diameter_mm'], 
                spacing
            )
            
            resized_nodule = np.zeros((nodule_size, nodule_size, nodule_size), dtype=np.int16)
            z_pad = max(0, nodule_size - nodule_crop.shape[0])
            y_pad = max(0, nodule_size - nodule_crop.shape[1])
            x_pad = max(0, nodule_size - nodule_crop.shape[2])

            z_start = z_pad // 2
            y_start = y_pad // 2
            x_start = x_pad // 2

            z_crop = nodule_crop.shape[0] - max(0, nodule_crop.shape[0] - nodule_size)
            y_crop = nodule_crop.shape[1] - max(0, nodule_crop.shape[1] - nodule_size)
            x_crop = nodule_crop.shape[2] - max(0, nodule_crop.shape[2] - nodule_size)

            z_src = (nodule_crop.shape[0] - z_crop) // 2
            y_src = (nodule_crop.shape[1] - y_crop) // 2
            x_src = (nodule_crop.shape[2] - x_crop) // 2

            resized_nodule[z_start:z_start+z_crop, y_start:y_start+y_crop, x_start:x_start+x_crop] = \
                nodule_crop[z_src:z_src+z_crop, y_src:y_src+y_crop, x_src:x_src+x_crop]
            
            mask = create_nodule_mask(
                image_array.shape, 
                voxel_coords, 
                row['diameter_mm'], 
                spacing
            )
            
            mask_crop = extract_nodule_candidate(
                mask, 
                voxel_coords, 
                row['diameter_mm'], 
                spacing
            )
            
            resized_mask = np.zeros((nodule_size, nodule_size, nodule_size), dtype=np.uint8)
            resized_mask[z_start:z_start+z_crop, y_start:y_start+y_crop, x_start:x_start+x_crop] = \
                mask_crop[z_src:z_src+z_crop, y_src:y_src+y_crop, x_src:x_src+x_crop]
            
            filename = f"{series_uid}_nodule{idx}.npy"
            np.save(os.path.join(output_dir, 'images', filename), resized_nodule)
            np.save(os.path.join(output_dir, 'masks', filename), resized_mask)
    
    print(f"Dataset preparation complete. Saved to {output_dir}")


if __name__ == "__main__":
    ct_scans_dir = "C:/files/code_repositories/Dataset/seg-lungs-LUNA16"
    annotations_path = "C:/files/code_repositories/Dataset/annotations.csv"
    output_dir = "C:/files/code_repositories/cuit/Project/CtLungDetect/output/dataset"
    prepare_luna16_dataset(ct_scans_dir, annotations_path, output_dir)
