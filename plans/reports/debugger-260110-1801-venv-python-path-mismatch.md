# Diagnostic Report: Virtual Environment Python Path Mismatch

**Date:** 2026-01-10
**Issue ID:** debugger-260110-1801
**Severity:** High (blocks application startup)

---

## Executive Summary

Virtual environment `.venv` được tạo bởi user `xuan2261` nhưng đang chạy trên máy của user `Z10PAD8C_Xuan2261`. Venv chứa hardcoded paths trỏ đến Python installation không tồn tại.

---

## Root Cause

**User profile mismatch** - Venv được tạo trên máy/profile khác:
- **Original user:** `xuan2261`
- **Current user:** `Z10PAD8C_Xuan2261`

Venv's `pyvenv.cfg` và internal executables chứa absolute paths đến Python của user cũ.

---

## Evidence

### 1. pyvenv.cfg Configuration
```ini
home = C:\Users\xuan2261\AppData\Local\Programs\Python\Python311
executable = C:\Users\xuan2261\AppData\Local\Programs\Python\Python311\python.exe
command = C:\Users\xuan2261\AppData\Local\Programs\Python\Python311\python.exe -m venv D:\Downloads\rag_vi_cpu_full\.venv
```
→ Path trỏ đến user `xuan2261` (không tồn tại trên máy hiện tại)

### 2. Available Python on Current System
```
C:\Users\Z10PAD8C_Xuan2261\AppData\Local\Programs\Python\Python311\python.exe
```
→ Python 3.11.5 có sẵn, compatible version

### 3. Error Reproduction
```
No Python at '"C:\Users\xuan2261\AppData\Local\Programs\Python\Python311\python.exe'
```
→ Venv's python.exe launcher tìm base Python ở path cũ

### 4. Venv Structure
- `.venv\Scripts\python.exe` exists (270KB, dated 15/09/2025)
- File là launcher/wrapper, không phải Python executable thật

---

## Recommended Fix

### Option A: Recreate Venv (Recommended)
```powershell
# 1. Backup requirements nếu có
pip freeze > requirements_backup.txt  # Nếu venv còn activate được

# 2. Xóa venv cũ
Remove-Item -Recurse -Force "d:\NCKH_2025\rag_vi_cpu_full\.venv"

# 3. Tạo venv mới với Python hiện tại
& "C:\Users\Z10PAD8C_Xuan2261\AppData\Local\Programs\Python\Python311\python.exe" -m venv "d:\NCKH_2025\rag_vi_cpu_full\.venv"

# 4. Activate và cài lại dependencies
d:\NCKH_2025\rag_vi_cpu_full\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Option B: Manual Fix (Nếu không muốn reinstall packages)
```powershell
# Sửa pyvenv.cfg
$cfg = "d:\NCKH_2025\rag_vi_cpu_full\.venv\pyvenv.cfg"
(Get-Content $cfg) -replace 'xuan2261', 'Z10PAD8C_Xuan2261' | Set-Content $cfg

# Xóa và tạo lại Scripts folder
Remove-Item -Recurse "d:\NCKH_2025\rag_vi_cpu_full\.venv\Scripts"
& "C:\Users\Z10PAD8C_Xuan2261\AppData\Local\Programs\Python\Python311\python.exe" -m venv --upgrade "d:\NCKH_2025\rag_vi_cpu_full\.venv"
```

---

## Summary

| Item | Value |
|------|-------|
| Root Cause | Venv created by different user profile |
| Impact | Cannot run Python in venv |
| Fix Complexity | Low (5 min) |
| Recommended | Option A - Recreate venv |

---

## Unresolved Questions

- Không có
