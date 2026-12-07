#!/usr/bin/env bash

export FREESURFER_HOME=/usr/local/freesurfer/8.1.0
source "$FREESURFER_HOME/SetUpFreeSurfer.sh"
export FREESURFER="$FREESURFER_HOME"

export PERSIST=/workspace/persistent
export BIDS_ROOT="$PERSIST/bids"
export SUBJECTS_DIR="$PERSIST/derivatives/freesurfer-8.1.0"
export FS_LICENSE="$PERSIST/license.txt"

MAX_JOBS="${MAX_JOBS:-2}"
THREADS_PER_JOB="${THREADS_PER_JOB:-8}"

LOG_DIR="$PERSIST/logs/freesurfer-8.1.0"
STATUS_DIR="$PERSIST/logs/freesurfer-8.1.0/status"

mkdir -p \
    "$SUBJECTS_DIR" \
    "$LOG_DIR" \
    "$STATUS_DIR"

set -o pipefail

if [[ ! -f "$FS_LICENSE" ]]; then
    echo "ERROR: FreeSurfer license not found: $FS_LICENSE" >&2
    exit 1
fi

if [[ ! -d "$BIDS_ROOT" ]]; then
    echo "ERROR: BIDS directory not found: $BIDS_ROOT" >&2
    exit 1
fi

if ! [[ "$MAX_JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: MAX_JOBS must be a positive integer." >&2
    exit 1
fi

if ! [[ "$THREADS_PER_JOB" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: THREADS_PER_JOB must be a positive integer." >&2
    exit 1
fi

is_complete() {
    local subject_dir="$1"

    [[ -f "$subject_dir/scripts/recon-all.done" ]] ||
    {
        [[ -f "$subject_dir/scripts/recon-all.log" ]] &&
        grep -q "finished without error" \
            "$subject_dir/scripts/recon-all.log"
    }
}

run_subject() {
    local t1="$1"
    local filename subject_id t2 subject_dir console_log rc
    local -a recon_args

    filename="$(basename "$t1")"
    subject_id="${filename%_T1w.nii.gz}"
    t2="${t1%_T1w.nii.gz}_T2w.nii.gz"

    subject_dir="$SUBJECTS_DIR/$subject_id"
    console_log="$LOG_DIR/${subject_id}-console.log"

    if is_complete "$subject_dir"; then
        echo "SKIP: $subject_id is already complete."
        touch "$STATUS_DIR/${subject_id}.success"
        return 0
    fi

    # Prevent simultaneous batch launches from processing the same subject.
    if compgen -G "$subject_dir/scripts/IsRunning*" >/dev/null; then
        echo "SKIP: $subject_id has an IsRunning file."
        echo "Check whether recon-all is genuinely running or whether this is stale."
        return 0
    fi

    recon_args=(
        -subject "$subject_id"
    )

    if [[ ! -d "$subject_dir" ]]; then
        # Only use -i when initially creating the FreeSurfer subject.
        recon_args+=(
            -i "$t1"
        )
    elif [[ ! -f "$subject_dir/mri/orig/001.mgz" ]]; then
        echo "ERROR: $subject_dir exists but mri/orig/001.mgz is missing." \
            | tee "$console_log"
        echo "Inspect this incomplete subject manually before continuing." \
            | tee -a "$console_log"
        touch "$STATUS_DIR/${subject_id}.failed"
        return 1
    else
        echo "RESUME: Existing incomplete reconstruction for $subject_id"
    fi

    if [[ -f "$t2" ]]; then
        recon_args+=(
            -T2 "$t2"
            -T2pial
        )
    else
        echo "WARNING: No corresponding T2w found for $subject_id:"
        echo "         $t2"
        echo "         Continuing with T1w only."
    fi

    recon_args+=(
        -all
        -nobalabels
        -parallel
        -openmp "$THREADS_PER_JOB"
    )

    {
        echo "============================================================"
        echo "Starting: $subject_id"
        echo "Date:     $(date -Is)"
        echo "T1w:      $t1"
        echo "T2w:      $t2"
        echo "Output:   $subject_dir"
        echo "Threads:  $THREADS_PER_JOB"
        printf "Command:  recon-all "
        printf "%q " "${recon_args[@]}"
        printf "\n"
        echo "============================================================"
    } > "$console_log"

    recon-all "${recon_args[@]}" >> "$console_log" 2>&1
    rc=$?

    if (( rc == 0 )); then
        echo "SUCCESS: $subject_id finished at $(date -Is)" \
            | tee -a "$console_log"
        touch "$STATUS_DIR/${subject_id}.success"
        rm -f "$STATUS_DIR/${subject_id}.failed"
    else
        echo "FAILED: $subject_id exited with status $rc at $(date -Is)" \
            | tee -a "$console_log"
        touch "$STATUS_DIR/${subject_id}.failed"
        return "$rc"
    fi
}

mapfile -d '' T1_FILES < <(
    find "$BIDS_ROOT" \
        -type f \
        -name 'sub-*_T1w.nii.gz' \
        -print0 |
    sort -z
)

if (( ${#T1_FILES[@]} == 0 )); then
    echo "ERROR: No T1w images found under $BIDS_ROOT" >&2
    exit 1
fi

echo "Found ${#T1_FILES[@]} T1w image(s)."
echo "Running at most $MAX_JOBS subjects simultaneously."
echo "Each subject may use $THREADS_PER_JOB OpenMP threads."
echo

active_jobs=0

for t1 in "${T1_FILES[@]}"; do
    run_subject "$t1" &
    ((active_jobs += 1))

    if (( active_jobs >= MAX_JOBS )); then
        wait -n || true
        ((active_jobs -= 1))
    fi
done

wait || true

echo
echo "==================== Batch summary ===================="

success_count="$(
    find "$STATUS_DIR" -maxdepth 1 -type f -name '*.success' | wc -l
)"
failure_count="$(
    find "$STATUS_DIR" -maxdepth 1 -type f -name '*.failed' | wc -l
)"

echo "Successful: $success_count"
echo "Failed:     $failure_count"

if (( failure_count > 0 )); then
    echo
    echo "Failed subjects:"
    find "$STATUS_DIR" \
        -maxdepth 1 \
        -type f \
        -name '*.failed' \
        -printf '%f\n' |
    sed 's/\.failed$//'
fi

echo "Batch finished at $(date -Is)"