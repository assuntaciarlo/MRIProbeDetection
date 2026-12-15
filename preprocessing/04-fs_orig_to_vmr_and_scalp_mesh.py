"""FreeSurfer orig.mgz -> BrainVoyager VMR + scalp mesh (SRF).
Run from inside BV Python console
"""

from pathlib import Path
import numpy as np
import nibabel as nib
from bvbabel import vmr
from __feature__ import true_property

# --- Settings
BIDS_DIR = Path(r"/Volumes/Data/sparse-sync")
FS_DIR = BIDS_DIR / "derivatives" / "freesurfer-8.1.0"
BV_DIR = BIDS_DIR / "derivatives" / "rawdata_bv"
SUBJECTS = "all"  # "all", or folder names in FS_DIR, e.g. ["sub-03_ses-01"]
SHRINK_ITERATIONS = 1500 
SHRINK_VMRINTENSITY = 15 

if SUBJECTS == "all":
    SUBJECTS = sorted(p.name for p in FS_DIR.glob("sub-*") if (p / "mri" / "orig.mgz").exists())

for subject in SUBJECTS:

    sub = subject.split("_")[0]
    anat_dir = BV_DIR / sub / "anat"
    anat_dir.mkdir(parents=True, exist_ok=True)
    vmr_file = anat_dir / f"{subject}_fs-orig.vmr"
    srf_file = anat_dir / f"{subject}_orig-scalp_shrink-{SHRINK_ITERATIONS}-{SHRINK_VMRINTENSITY}.srf"
    print(f"--- {subject}")

    # --- 1) orig.mgz -> VMR (RAS orientation as expected by bvbabel)
    img = nib.as_closest_canonical(nib.load(FS_DIR / subject / "mri" / "orig.mgz"))
    data = img.get_fdata()
    data = np.round(data / data.max() * 225)  # BV reserves values > 225 for colors

    hdr, _ = vmr.create_vmr()
    hdr["DimZ"], hdr["DimX"], hdr["DimY"] = data.shape
    hdr["VoxelSizeZ"], hdr["VoxelSizeX"], hdr["VoxelSizeY"] = img.header.get_zooms()[:3]
    vmr.write_vmr(str(vmr_file), hdr, data)

    # --- 2) Scalp mesh: shrink-wrap a sphere onto the VMR (BrainVoyager only)
    if "bv" not in globals():
        continue
    doc_vmr = bv.open(vmr_file.as_posix())
    scene = doc_vmr.create_mesh_scene()
    sphere_mesh = scene.create_sphere_mesh(140, 1)
    sphere_mesh.shrink_wrap_morph(SHRINK_ITERATIONS, SHRINK_VMRINTENSITY)
    sphere_mesh.save_as(srf_file.as_posix())
    doc_vmr.close()
