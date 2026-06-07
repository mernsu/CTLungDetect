import numpy as np
from scipy import ndimage
import os

SERIES_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'series')
sid = '1.3.6.1.4.1.14519.5.2.1.6279.6001.550599855064600241623943717588'
series_dir = os.path.join(SERIES_FOLDER, sid)

volume = np.load(os.path.join(series_dir, 'volume.npy'), allow_pickle=False)
print(f'Volume shape: {volume.shape}')
print(f'Volume dtype: {volume.dtype}')

factor = 1
dz0, dy0, dx0 = volume.shape
if max(dz0, dy0, dx0) > 400:
    max_dim = max(dz0, dy0, dx0)
    factor = max(1, int(np.floor(max_dim / 400)))
    slice_ids = np.arange(0, dz0, factor)
    rows = np.arange(0, dy0, factor)
    cols = np.arange(0, dx0, factor)
    volume_ds = volume[np.ix_(slice_ids, rows, cols)]
else:
    volume_ds = volume

dz, dy, dx = volume_ds.shape
print(f'Downsampled: ({dz}, {dy}, {dx})')

lung_mask = (volume_ds > -950) & (volume_ds < -150)
lung_mask = ndimage.binary_fill_holes(lung_mask)
lung_mask = ndimage.binary_dilation(lung_mask, np.ones((3,3,3)), iterations=1)
labeled, num_labels = ndimage.label(lung_mask)
if num_labels > 0:
    sizes = [(i, np.sum(labeled == i)) for i in range(1, num_labels+1)]
    sizes.sort(key=lambda x: x[1], reverse=True)
    threshold = sizes[0][1] * 0.02
    keep = {lab for lab, sz in sizes if sz >= threshold}
    lung_mask = np.isin(labeled, list(keep))

mesh_step = 1
total_mask = int(np.sum(lung_mask))
if total_mask > 600000:
    mesh_step = max(1, int(np.ceil((total_mask / 600000) ** (1.0/3.0))))

from skimage.measure import marching_cubes
verts, faces, normals, values = marching_cubes(
    lung_mask.astype(np.float32), level=0.5,
    allow_degenerate=False, step_size=mesh_step
)

print(f'\nRaw marching cubes output:')
print(f'verts shape: {verts.shape}')
print(f'faces shape: {faces.shape}')
print(f'Sample first 10 verts:')
for i in range(10):
    print(f'  [{i}] = ({verts[i,0]:.1f}, {verts[i,1]:.1f}, {verts[i,2]:.1f})')

print(f'\nRaw verts ranges:')
print(f'  slice (verts[:,0]): [{verts[:,0].min():.1f}, {verts[:,0].max():.1f}]')
print(f'  row   (verts[:,1]): [{verts[:,1].min():.1f}, {verts[:,1].max():.1f}]')
print(f'  col   (verts[:,2]): [{verts[:,2].min():.1f}, {verts[:,2].max():.1f}]')

# Now simulate the coordinate transform
spx = 2.5   # slice_thickness
spy = 0.859375  # col_spacing
spz = 0.859375  # row_spacing

scale_slice = factor * spx  # 2.5
scale_row = factor * spz    # 0.859
scale_col = factor * spy    # 0.859
base_scale = min(scale_col, scale_row, scale_slice)  # 0.859

print(f'\nScale factors:')
print(f'  scale_slice={scale_slice}, scale_row={scale_row}, scale_col={scale_col}')
print(f'  base_scale={base_scale}')

phys_col = verts[:, 2] * scale_col
phys_row = verts[:, 1] * scale_row
phys_slice = verts[:, 0] * scale_slice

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

print(f'\nAfter transform:')
print(f'  X: [{phys_col.min():.1f}, {phys_col.max():.1f}] diff={phys_col.max()-phys_col.min():.1f}')
print(f'  Y: [{phys_slice.min():.1f}, {phys_slice.max():.1f}] diff={phys_slice.max()-phys_slice.min():.1f}')
print(f'  Z: [{(-phys_row).min():.1f}, {(-phys_row).max():.1f}] diff={(-phys_row).max()-(-phys_row).min():.1f}')
print(f'  Y STD: {np.std(phys_slice):.2f}, Z STD: {np.std(-phys_row):.2f}')

verts_flat = verts_world.astype(np.float32).ravel()
print(f'\nVerts flat length: {len(verts_flat)}')
print(f'First 5 entries: {verts_flat[:15]}')