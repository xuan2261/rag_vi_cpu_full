#!/usr/bin/env python3
"""
Script kiểm tra và cài đặt packages cho RAG System
Đảm bảo tất cả dependencies được cài đặt đúng trong virtual environment

NOTE: Run this script from project root directory:
    python scripts/check_and_install_packages.py
"""

import subprocess
import sys
import os
from pathlib import Path

def check_venv():
    """Kiểm tra xem có đang trong virtual environment không"""
    venv_path = Path(".venv")
    if not venv_path.exists():
        print("❌ Thư mục .venv không tồn tại!")
        print("Tạo virtual environment bằng: python -m venv .venv")
        return False
    
    # Kiểm tra Python executable
    current_python = sys.executable
    expected_venv = str(venv_path.absolute())
    
    if expected_venv.lower() in current_python.lower():
        print(f"✅ Đang sử dụng virtual environment: {current_python}")
        return True
    else:
        print(f"⚠️  Không đang sử dụng .venv!")
        print(f"Current Python: {current_python}")
        print(f"Expected venv: {expected_venv}")
        print("Activate virtual environment bằng: .venv\\Scripts\\Activate.ps1")
        return False

def run_pip_command(command):
    """Chạy pip command và trả về kết quả"""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip"] + command,
            capture_output=True,
            text=True,
            check=True
        )
        return True, result.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stderr

def check_package_installed(package_name):
    """Kiểm tra xem package đã được cài đặt chưa"""
    success, output = run_pip_command(["show", package_name])
    return success

def install_package(package_name, extra_args=None):
    """Cài đặt package"""
    print(f"📦 Đang cài đặt {package_name}...")
    
    command = ["install", package_name]
    if extra_args:
        command.extend(extra_args)
    
    success, output = run_pip_command(command)
    
    if success:
        print(f"✅ {package_name} đã được cài đặt thành công")
        return True
    else:
        print(f"❌ Lỗi khi cài đặt {package_name}:")
        print(output)
        return False

def check_and_install_requirements():
    """Kiểm tra và cài đặt packages từ requirements.txt"""
    requirements_file = Path("requirements.txt")
    
    if not requirements_file.exists():
        print("❌ File requirements.txt không tồn tại!")
        return False
    
    print("📋 Cài đặt packages từ requirements.txt...")
    success, output = run_pip_command(["install", "-r", "requirements.txt"])
    
    if success:
        print("✅ Tất cả packages trong requirements.txt đã được cài đặt")
        return True
    else:
        print("❌ Lỗi khi cài đặt requirements.txt:")
        print(output)
        return False

def check_additional_packages():
    """Kiểm tra và cài đặt các packages bổ sung cần thiết"""
    additional_packages = {
        "rank_bm25": {
            "name": "rank_bm25",
            "description": "BM25 algorithm for keyword search"
        },
        "FlagEmbedding": {
            "name": "FlagEmbedding",
            "description": "Reranking model"
        },
        "llama-cpp-python": {
            "name": "llama-cpp-python",
            "description": "LLM inference engine",
            "extra_args": ["--extra-index-url", "https://abetlen.github.io/llama-cpp-python/whl/cpu"]
        }
    }
    
    print("\n🔍 Kiểm tra packages bổ sung...")
    
    for package_key, package_info in additional_packages.items():
        package_name = package_info["name"]
        description = package_info["description"]
        
        print(f"\n📦 Kiểm tra {package_name} ({description})...")
        
        if check_package_installed(package_name):
            print(f"✅ {package_name} đã được cài đặt")
        else:
            print(f"⚠️  {package_name} chưa được cài đặt")
            
            # Hỏi người dùng có muốn cài đặt không
            response = input(f"Bạn có muốn cài đặt {package_name}? (y/n): ").lower()
            
            if response in ['y', 'yes', 'có']:
                extra_args = package_info.get("extra_args")
                install_package(package_name, extra_args)
            else:
                print(f"⏭️  Bỏ qua {package_name}")

def test_imports():
    """Test import các modules chính"""
    print("\n🧪 Test import các modules...")
    
    test_modules = [
        ("fastapi", "FastAPI framework"),
        ("uvicorn", "ASGI server"),
        ("faiss", "Vector similarity search"),
        ("sentence_transformers", "Embedding models"),
        ("numpy", "Numerical computing"),
        ("rank_bm25", "BM25 keyword search"),
        ("FlagEmbedding", "Reranking models"),
        ("llama_cpp", "LLM inference")
    ]
    
    results = {}
    
    for module_name, description in test_modules:
        try:
            __import__(module_name)
            print(f"✅ {module_name} - OK")
            results[module_name] = True
        except ImportError as e:
            print(f"❌ {module_name} - FAILED: {e}")
            results[module_name] = False
    
    return results

def check_rag_modules():
    """Kiểm tra các modules của RAG system"""
    print("\n🔍 Kiểm tra RAG modules...")
    
    rag_modules = [
        "rag_logger",
        "rag_debugger", 
        "model_performance_tracker"
    ]
    
    for module_name in rag_modules:
        try:
            __import__(module_name)
            print(f"✅ {module_name} - OK")
        except ImportError as e:
            print(f"❌ {module_name} - FAILED: {e}")
            print(f"   Đảm bảo file {module_name}.py tồn tại trong thư mục project")

def generate_updated_requirements():
    """Tạo file requirements đầy đủ"""
    print("\n📝 Tạo file requirements đầy đủ...")
    
    success, output = run_pip_command(["freeze"])
    
    if success:
        requirements_full = Path("requirements_full.txt")
        requirements_full.write_text(output, encoding="utf-8")
        print(f"✅ Đã tạo {requirements_full}")
        
        # Hiển thị một số packages quan trọng
        important_packages = [
            "fastapi", "uvicorn", "faiss-cpu", "sentence-transformers",
            "rank-bm25", "FlagEmbedding", "llama-cpp-python"
        ]
        
        print("\n📦 Packages quan trọng đã cài đặt:")
        for line in output.split('\n'):
            for pkg in important_packages:
                if line.lower().startswith(pkg.lower()):
                    print(f"  {line}")
                    break
    else:
        print("❌ Không thể tạo requirements file")

def main():
    """Main function"""
    print("🔧 RAG SYSTEM PACKAGE CHECKER")
    print("=" * 50)
    
    # Kiểm tra virtual environment
    if not check_venv():
        print("\n⚠️  Vui lòng activate virtual environment trước khi chạy script này")
        return
    
    # Cài đặt requirements.txt
    check_and_install_requirements()
    
    # Kiểm tra packages bổ sung
    check_additional_packages()
    
    # Test imports
    import_results = test_imports()
    
    # Kiểm tra RAG modules
    check_rag_modules()
    
    # Tạo requirements đầy đủ
    generate_updated_requirements()
    
    # Tổng kết
    print("\n📊 TỔNG KẾT")
    print("=" * 50)
    
    failed_imports = [name for name, success in import_results.items() if not success]
    
    if failed_imports:
        print(f"❌ Các modules chưa cài đặt: {', '.join(failed_imports)}")
        print("\n💡 Hướng dẫn khắc phục:")
        print("1. Đảm bảo đang trong virtual environment (.venv)")
        print("2. Chạy lại script này để cài đặt packages còn thiếu")
        print("3. Kiểm tra kết nối internet nếu cài đặt thất bại")
    else:
        print("✅ Tất cả packages đã được cài đặt thành công!")
        print("\n🎉 Hệ thống RAG đã sẵn sàng để sử dụng!")
        print("\n🚀 Bước tiếp theo:")
        print("1. Mở VSCode và chọn Python interpreter từ .venv")
        print("2. Sử dụng debug configurations trong .vscode/launch.json")
        print("3. Chạy: python debug_hybrid_search.py để test system")

if __name__ == "__main__":
    main()
