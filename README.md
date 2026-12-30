# ANPR Automatic Toll Collection System

A full-stack Automatic Number Plate Recognition (ANPR) toll deduction prototype that detects Indian vehicle number plates from images, validates and cleans OCR output, deducts toll fees from registered wallets, prevents double charging with a cooldown window, and displays live transaction logs in a React dashboard.

## Tech Stack
- **Computer Vision / OCR:** Python, OpenCV, EasyOCR
- **Backend:** FastAPI, SQLAlchemy, SQLite
- **Frontend:** React (Vite)

## Features
- **Indian Plate Recognition & Cleaning:** Extracts number plates from uploaded car images using OpenCV preprocessing (grayscale + contrast enhancement) and EasyOCR, correcting common OCR character mix-ups (e.g., `O`→`0`, `Z`→`2`) with regex validation (`LL DD LL DDDD`).
- **Automated Toll Deduction:** Deducts a flat ₹100 toll fee from the vehicle's wallet balance via FastAPI + SQLite.
- **Anti-Duplicate Cooldown Logic:** Enforces a 5-minute cooldown window per vehicle to prevent double charging (`SKIPPED_COOLDOWN`).
- **Interactive Dashboard:** React UI to register vehicles, top up wallet balances, upload car images for live OCR toll deduction, and monitor real-time transaction logs.

## How to Run Locally

### 1. Backend (FastAPI)
```bash
source venv/bin/activate
pip install fastapi uvicorn sqlalchemy opencv-python easyocr requests python-multipart
uvicorn main:app --reload