#!/usr/bin/env bash
# Download the Conjura MMM dataset (CC BY 4.0) into data/raw/
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/raw
curl -L --fail -o data/raw/conjura_mmm_data.csv https://ndownloader.figshare.com/files/46779652
curl -L --fail -o data/raw/conjura_mmm_data_dictionary.xlsx https://ndownloader.figshare.com/files/44743624
echo "Downloaded to data/raw/"
ls -lh data/raw
