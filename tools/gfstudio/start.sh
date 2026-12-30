#!/bin/sh
# GLOBAL FUNN Video Studio container start (python:3.12-slim)
apt-get update -qq && apt-get install -y -qq --no-install-recommends ffmpeg curl git ca-certificates libcairo2 >/dev/null
pip install -q --no-cache-dir numpy opencv-python-headless pillow soundfile kokoro-onnx==0.6.1 cairocffi "pyjwt[crypto]" "kaggle>=1.8" json-repair
rm -rf /tmp/repo /app && git clone -q --depth 1 -b "${REPO_BRANCH:-live-news-v2}" https://github.com/niteshkumar0326-web/global-funn-live-news /tmp/repo && cp -r /tmp/repo/tools/gfstudio /app
mkdir -p /data/models
R=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
[ -s /data/models/kokoro.onnx ] || curl -sL -o /data/models/kokoro.onnx $R/kokoro-v1.0.int8.onnx
[ -s /data/models/voices.bin ] || curl -sL -o /data/models/voices.bin $R/voices-v1.0.bin
[ -s /data/models/midas_small.onnx ] || curl -sL -o /data/models/midas_small.onnx https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx
cd /app && exec python -u runner.py
