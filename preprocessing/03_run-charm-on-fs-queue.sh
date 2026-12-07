#!/usr/bin/env bash
set -uo pipefail   # note: no -e here, so one failed subject doesn't stop the loop

export SIMNIBS_HOME="/shared/apps/SimNIBS-4.6.0"
export SIMNIBS_CHARM="$SIMNIBS_HOME/simnibs_env/bin/charm"

export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=8
export OPENBLAS_NUM_THREADS=8
export ITK_GLOBAL_DEFAULT_NUMBER_OF_THREADS=8
export NUMEXPR_NUM_THREADS=8

FS_ROOT="/shared/derivatives-sparse/freesurfer-8.1.0"
CONVERTED_ROOT="/shared/derivatives-sparse/fs_mri_convert"
OUT="/shared/derivatives-sparse/simnibs-4.6.0-fsinputs"
LOG_DIR="$OUT/logs"
mkdir -p "$OUT" "$LOG_DIR"

SUBJECTS=(
    "sub-01"
    "sub-02"
    "sub-03"
    "sub-04"
    "sub-05"
    "sub-06"
    "sub-07"
    "sub-08"
    "sub-09"
    "sub-10"
    "sub-11"
    "sub-12"
    "sub-13"
    "sub-14"
    "sub-15"
    "sub-16"
    "sub-17"
    "sub-18"
)

FAILED=()

for SUBJECT_ID in "${SUBJECTS[@]}"; do
    echo "=============================================="
    echo "Starting $SUBJECT_ID at $(date)"
    echo "=============================================="

    FS_SUBJECT="$FS_ROOT/$SUBJECT_ID"
    CONVERTED_DIR="$CONVERTED_ROOT/$SUBJECT_ID"
    T1="$CONVERTED_DIR/${SUBJECT_ID}_orig_T1w.nii.gz"
    T2="$CONVERTED_DIR/${SUBJECT_ID}_T2prenorm_T2w.nii.gz"
    LOG_FILE="$LOG_DIR/${SUBJECT_ID}.log"

    if ! test -x "$SIMNIBS_CHARM"; then
        echo "ERROR: charm not found/executable"; FAILED+=("$SUBJECT_ID"); continue
    fi
    if ! test -f "$T1"; then
        echo "ERROR: missing T1 for $SUBJECT_ID: $T1"; FAILED+=("$SUBJECT_ID"); continue
    fi
    if ! test -f "$T2"; then
        echo "ERROR: missing T2 for $SUBJECT_ID: $T2"; FAILED+=("$SUBJECT_ID"); continue
    fi
    if ! test -f "$FS_SUBJECT/scripts/recon-all.done"; then
        echo "ERROR: recon-all not done for $SUBJECT_ID"; FAILED+=("$SUBJECT_ID"); continue
    fi

    cd "$OUT"

    if "$SIMNIBS_CHARM" \
        "$SUBJECT_ID" \
        "$T1" \
        "$T2" \
        --initatlas \
        --segment \
        --surfaces \
        --mesh \
        --fs-dir "$FS_SUBJECT" \
        > "$LOG_FILE" 2>&1
    then
        echo "$SUBJECT_ID completed successfully at $(date)"
    else
        echo "$SUBJECT_ID FAILED at $(date) — see $LOG_FILE"
        FAILED+=("$SUBJECT_ID")
    fi
done

echo ""
echo "=============================================="
echo "All subjects processed."
if [ ${#FAILED[@]} -eq 0 ]; then
    echo "All subjects completed successfully."
else
    echo "Failed subjects: ${FAILED[*]}"
fi