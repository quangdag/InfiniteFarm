#!/bin/bash
# Chay tren Pi (make pi-setup gui qua ssh "bash -s"). Cai goi cho M0 KHONG can internet, KHONG can sudo:
# make pi-setup da chep san cac file .whl (tai tren PC bang make pi-wheels) vao ~/smartfarm/wheels.
# Dung numpy + picamera2 co san cua he dieu hanh (--system-site-packages), khong cai torch.
set -e
mkdir -p ~/smartfarm
cd ~/smartfarm
[ -d venv ] || python3 -m venv --system-site-packages venv
./venv/bin/pip install -q --no-index --find-links wheels ncnn opencv-python-headless
./venv/bin/python -c "import cv2, numpy, ncnn; print('OK opencv', cv2.__version__, 'numpy', numpy.__version__, 'ncnn', ncnn.__version__)"
