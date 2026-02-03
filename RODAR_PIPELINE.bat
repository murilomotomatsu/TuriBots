@echo off
setlocal
title INSS Predictor Pipeline

:: Garante que o terminal use UTF-8 para exibir acentos corretamente
chcp 65001 > nul

echo ============================================================
echo           INSS PREDICTOR - INICIANDO PIPELINE
echo ============================================================
echo.

:: Verifica se o Python está instalado
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRO] Python não encontrado! Por favor, instale o Python.
    pause
    exit /b 1
)

:: Define o caminho da pasta de inputs (assume que está na mesma pasta do .bat)
set INPUT_FOLDER=input

echo [*] Processando casos em: %CD%\%INPUT_FOLDER%
echo.

:: Roda a pipeline
python inss_predictor\run_pipeline.py --input-dir %INPUT_FOLDER%

echo.
echo ============================================================
echo   PROCESSO CONCLUÍDO! 
echo.
echo   - Relatórios: reports\v1\
echo   - Datasets: data\datasets\v1\
echo ============================================================
echo.
pause
