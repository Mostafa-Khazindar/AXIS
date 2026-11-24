@echo off
title AXIS - ML Benchmark & Confusion Matrix Evaluator
cd /d "%~dp0"

echo ============================================================
echo       AXIS - MACHINE LEARNING CLASSIFIER EVALUATION
echo ============================================================
echo.
echo Running benchmark evaluation against models\gesture_model.pkl...
echo.

python -m training.evaluate --model models\gesture_model.pkl --data data\landmarks_sample.csv

echo.
echo Results saved in: evaluation\results\
echo.
pause
