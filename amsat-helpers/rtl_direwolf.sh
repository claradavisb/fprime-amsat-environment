#!/bin/bash
# Usage: ./rtl_direwolf.sh [frequency_in_hz]

FREQUENCY=${1:-145800000}  # Default to 145.8 MHz
SAMPLE_RATE=48000

echo "=== RTL-SDR to Direwolf ==="
echo "Frequency: ${FREQUENCY} Hz"
echo "Sample Rate: ${SAMPLE_RATE}"
echo ""

# Verify RTL-SDR exists
if ! rtl_test -t >/dev/null 2>&1; then
    echo "ERROR: RTL-SDR not found!"
    echo "If using WSL, make sure you've run: usbipd attach --wsl --busid X-X"
    exit 1
fi

echo "RTL-SDR detected"
echo "Starting RTL-SDR → Direwolf pipeline..."

rtl_fm -f ${FREQUENCY} \
       -s ${SAMPLE_RATE} \
       -r ${SAMPLE_RATE} \
       -M fm \
       -l 0 \
       -E deemp \
       -F 9 \
       -g 20 | \
direwolf -c direwolf.conf -r ${SAMPLE_RATE} -D 1 -

