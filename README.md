# HISAAB — Intelligent Invoice Extraction & Verification System

> **"Paper in. Hisab sorted."**

HISAB is an intelligent invoice assistant built for small businesses. It allows users to drop invoice PDFs or receipt photos, or capture them using their mobile browser camera, automatically extracts financial details, independently audits arithmetic calculations, and organizes invoices without complex accounting overhead.

---

## The Product Experience

The user journey is built around effortless simplicity:

$$\text{Upload} \longrightarrow \text{HISAB Processes (Animated)} \longrightarrow \text{Review Summary (Only if needed)} \longrightarrow \text{Done}$$

- **Step 1 — Upload**: Prominently integrated into the dashboard with drag-and-drop, file browsing, and mobile camera capture.
- **Step 2 — Animated Processing**: A laser scanning beam, document recognition, and multi-stage status indicators (*Reading invoice $\rightarrow$ Extracting details $\rightarrow$ Checking calculations $\rightarrow$ Summary ready*).
- **Step 3 — Simple Review**: Displays a clean summary card with the total amount, vendor, date, and arithmetic validation result (*✓ Calculations look correct* or *Something doesn't add up*). Advanced details (line items, taxes, field editing, original document) are progressively disclosed under expandable accordions.
- **Step 4 — Done**: One-click confirmation saving the invoice with a compact success screen and instant options to view all invoices or scan another.

---

## Local Development Quick Start

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 2. Backend Setup
```bash
cd backend
# Activate virtual environment
source venv/bin/activate

# Run FastAPI server
uvicorn app.main:app --reload --port 8000
```
- API Endpoint: `http://localhost:8000/api`
- Swagger Documentation: `http://localhost:8000/docs`

### 3. Frontend Setup
In a new terminal:
```bash
cd frontend
# Run development server
npm run dev
```
- Open browser at: `http://localhost:5173`
- Click **"Quick Demo Login"** on the login screen, or sign in with:
  - **Email**: `demo@hisab.app`
  - **Password**: `demo12345`

---

## Cloud Deployment Guide (Deployment-Ready)

### Deploying the Backend (Render / Railway)
1. **Repository**: Push the repository to GitHub.
2. **Build & Start Commands**:
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. **Environment Variables**:
   - `DATABASE_URL`: Your cloud PostgreSQL connection string (e.g. `postgresql://user:password@host:5432/hisab`). If omitted, falls back to SQLite.
   - `SECRET_KEY`: A secure random secret string for JWT authentication.
   - `UPLOAD_DIR`: Path to writable directory (e.g. `/tmp/uploads` or persistent disk).
   - `BACKEND_CORS_ORIGINS`: Comma-separated or wildcard allowed origins including your frontend URL.

### Deploying the Frontend (Vercel / Netlify)
1. **Framework Preset**: Vite
2. **Root Directory**: `frontend`
3. **Build Command**: `npm run build`
4. **Output Directory**: `dist`
5. **Environment Variables**:
   - `VITE_API_BASE_URL`: URL of your deployed backend API (e.g. `https://hisab-api.onrender.com/api`).
