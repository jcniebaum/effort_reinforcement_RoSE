#!/bin/bash

export EYNA_STATE_MACHINE=true
#export SOLO=true

# Run Experiment
# Includes checks for dependencies
# Includes error logging 

# Make clickable with:
# chmod +xr /path/to/run_experiment.bash

# Create Running log named by timestamp initially, will be renamed after experiment with subject #
SCRIPT_DIR=$(cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd)
mkdir -p "$SCRIPT_DIR/data/logs"
TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
LOG_FILE="$SCRIPT_DIR/data/logs/temp_${TIMESTAMP}.txt"

# Redirect all output to both console and log file
exec > >(tee -a "$LOG_FILE") 2>&1

# Script run log header
printf '%64s\n' | tr ' ' '='
echo "Script started at: $(date)"
echo "Script path: $0"
echo "Log file: $LOG_FILE"
printf '%64s\n' | tr ' ' '='

# === Directory Setup ===
# Creates a variable SCRIPT_DIR that contains the absolute path of the script's directory
WORKING_DIR="$SCRIPT_DIR"
cd "$WORKING_DIR"
echo "Current working Directory: $WORKING_DIR"

# === Function to rename log file with subject number ===
rename_log_file() {
    local subject_num=$(grep -oP 'Subject: \K[0-9]+' "$LOG_FILE" 2>/dev/null | head -1)
    if [[ -n "$subject_num" ]]; then
        local new_log_file="$SCRIPT_DIR/data/logs/subject_${subject_num}_${TIMESTAMP}.txt"
        mv "$LOG_FILE" "$new_log_file" 2>/dev/null
        echo "Full log saved to: $new_log_file"
    else
        echo "Full log saved to: $LOG_FILE"
    fi
}

# === Function for error handling ===
error_exit() {
    echo "ERROR: $1" >&2
    echo "Script failed at: $(date)"
    echo "Exit code: ${2:-1}"
    echo "=========================================="
    rename_log_file
    echo "=========================================="
    exit "${2:-1}"
}

# === Function for logging with timestamps ===
log_message() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}


log_message "Starting dependency checks"

printf '\n\n%64s\n' | tr ' ' '='
echo "Checking for dependencies" 
printf '%64s\n' | tr ' ' '-'

echo "Checking for uv"

if command -v uv &> /dev/null; then
    echo "uv installed ✅"
else
    error_exit "uv not installed. Refer to the EYNA documentation on installing dependencies. \
    Try these steps: \
    1. Install uv: curl -LsSf https://astral.sh/uv/install.sh | sh \
    2. Restart your shell (uv installs to ~/.local/bin) \
    3. Verify installation: uv --version " 1
fi

UV_VERSION=$(uv --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
log_message "uv version ${UV_VERSION} detected ✅ (uv manages Python 3.11 automatically)"
printf '%64s\n\n' | tr ' ' '='

printf '%64s\n' | tr ' ' '='
log_message "Preparing uv environment in: $WORKING_DIR"
printf '%64s\n\n' | tr ' ' '='

cd "$WORKING_DIR/config" || error_exit "Failed to change to config directory" 1

printf '%64s\n' | tr ' ' '='
log_message "Installing experiment dependencies (uv sync)"
printf '%64s\n' | tr ' ' '-'

if ! uv sync; then
    error_exit "Failed to sync uv dependencies" 1
fi
printf '%64s\n\n' | tr ' ' '='

log_message "Dependencies installed successfully"
printf '%64s\n\n' | tr ' ' '='

printf '%64s\n' | tr ' ' '='
log_message "Running Experiment with uv (Python 3.11, uv-managed)"
printf '%64s\n' | tr ' ' '-'

# Run the experiment and capture its exit status
if uv run python ../experiment/experiment.py; then
    log_message "Experiment completed successfully ✅"
else
    error_exit "Error running experiment" $?
fi
printf '%64s\n\n' | tr ' ' '='

log_message "Script completed successfully at: $(date)"
echo "=========================================="
rename_log_file
echo "=========================================="
