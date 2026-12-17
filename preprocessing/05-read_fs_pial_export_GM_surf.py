"""Convert Freesurfer *.surf mesh to BrainVoyager SRF format

This script transform FreeSurfer surface vertices into native anatomical volume space.

FreeSurfer surface coords are surface RAS (tkrRAS). Going to scanner RAS and
then to voxel indices of any volume that shares the scanner space:

    tkrRAS -> scanner RAS : vox2ras(conformed) @ inv(vox2ras_tkr(conformed))
    scanner RAS -> voxel  : inv(affine of target volume)

Target volume can be:
  * mri/orig.mgz    (conformed 256^3, 1 mm)
  * mri/rawavg.mgz  (native-resolution T1 that FreeSurfer was run on)
  * your original T1 NIfTI (same scanner space as rawavg)


Use DOTImager environment.
"""

import os
import numpy as np
import nibabel as nib
import timeit
import sys 
import bvbabel
import sys
from pathlib import Path
sys.path.append(r'/Users/sophie/repos/DOTImager/dotimager')
import matplotlib
matplotlib.use = lambda *a, **k: None  # stop DOTImager forcing Qt5Agg
from mesh import meshObj

# --- Settings
BIDS_DIR = Path(r"/Volumes/Data/decipher-sync")
FS_DIR = BIDS_DIR / "derivatives" / "freesurfer-8.1.0"
BV_DIR = BIDS_DIR / "derivatives" / "rawdata_bv"
SUBJECTS = ["sub-01"]  # "all", or folder names in FS_DIR, e.g. ["sub-03_ses-01"]
surf_names = ["lh.pial.T2", "rh.pial.T2"]

def surf_to_voxel(coords, img):
    """tkrRAS vertices -> (fractional) voxel indices of an MGH volume."""
    tkr = img.header.get_vox2ras_tkr()
    inv = np.linalg.inv(tkr)
    return coords @ inv[:3, :3].T + inv[:3, 3]

if SUBJECTS == "all":
    SUBJECTS = sorted(p.name for p in FS_DIR.glob("sub-*") if (p / "mri" / "orig.mgz").exists())

for subject in SUBJECTS:

    sub = subject.split("_")[0]
    anat_dir = BV_DIR / sub / "anat"
    anat_dir.mkdir(parents=True, exist_ok=True)
    print(f"--- {subject}")
     
    # ----------- Covent FS surfaces to BV surfaces
    bil_vert = []
    bil_faces = []

    for i, surf_name in enumerate(surf_names):

        img = nib.load( f"{FS_DIR}/{subject}/mri/orig.mgz")
        vol_size = img.shape
        coords, faces = nib.freesurfer.read_geometry(f"{FS_DIR}/{subject}/surf/{surf_name}")
        coords_trf = surf_to_voxel(coords, img)
        center = np.array(vol_size)/2 - 0.5
        coords_trf = coords_trf[:, [2, 1, 0]]
        coords_trf[:,0] = 2*center[0] - coords_trf[:,0]
        mesh = meshObj(coords_trf, faces)
        mesh.center = center
        mesh.export_srf(f"{anat_dir}/{sub}_{surf_name}.srf", zflip=False)

        bil_vert.append(coords_trf)
        if i == 0:
            bil_faces.append(faces)
        else:
            bil_faces.append(faces + len(bil_vert[i-1]))

    bil_vert = np.concatenate(bil_vert, axis=0)
    bil_faces = np.concatenate(bil_faces, axis=0)

    mesh = meshObj(bil_vert, bil_faces)
    mesh.center = np.array(vol_size) / 2 - 0.5
    mesh.export_srf(f"{anat_dir}/{sub}_orig-pialT2.srf", zflip=False)


