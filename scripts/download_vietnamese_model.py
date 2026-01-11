#!/usr/bin/env python3
"""
Script tải và cài đặt vietnamese-bi-encoder từ BKAI Foundation Models

NOTE: Run this script from project root directory:
    python scripts/download_vietnamese_model.py

Hướng dẫn sử dụng:
1. Chạy script này để tải model về
2. Model sẽ được lưu tại models/embedding/vietnamese-bi-encoder/
3. Script sẽ tự động test model sau khi tải xong

Tác giả: Khoa Kỹ thuật Cơ sở - Học viện Hải quân
"""

import os
import shutil
import time
from pathlib import Path
from typing import Optional
import json

def check_dependencies():
    """Kiểm tra và cài đặt các thư viện cần thiết"""
    required_packages = [
        'sentence-transformers',
        'transformers', 
        'torch',
        'numpy'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"✅ {package} đã được cài đặt")
        except ImportError:
            missing_packages.append(package)
            print(f"❌ {package} chưa được cài đặt")
    
    if missing_packages:
        print(f"\n🔧 Cần cài đặt các package sau: {', '.join(missing_packages)}")
        print("Chạy lệnh: pip install sentence-transformers transformers torch")
        return False
    
    return True

def download_vietnamese_bi_encoder():
    """Tải và setup vietnamese-bi-encoder"""
    
    print("🚀 Bắt đầu tải vietnamese-bi-encoder từ BKAI Foundation Models...")
    
    # Đường dẫn dự án (scripts/ is one level below root)
    project_root = Path(__file__).parent.parent
    target_dir = project_root / "models" / "embedding" / "vietnamese-bi-encoder"
    
    print(f"📁 Thư mục đích: {target_dir}")
    
    try:
        # Import sau khi đã kiểm tra dependencies
        from sentence_transformers import SentenceTransformer
        import numpy as np
        
        # Tạo thư mục đích
        target_dir.mkdir(parents=True, exist_ok=True)
        print(f"📂 Đã tạo thư mục: {target_dir}")
        
        print("🔄 Đang tải model từ Hugging Face...")
        print("   (Quá trình này có thể mất 5-10 phút tùy thuộc vào tốc độ internet)")
        
        start_time = time.time()
        
        # Tải model từ Hugging Face
        model = SentenceTransformer('bkai-foundation-models/vietnamese-bi-encoder')
        
        download_time = time.time() - start_time
        print(f"✅ Tải model thành công trong {download_time:.1f} giây")
        
        # Lưu model vào thư mục dự án
        print(f"💾 Đang lưu model vào: {target_dir}")
        model.save(str(target_dir))
        
        # Lấy thông tin model
        embedding_dimension = model.get_sentence_embedding_dimension()
        print(f"📏 Kích thước embedding: {embedding_dimension}")
        
        # Lưu thông tin model
        model_info = {
            "model_name": "vietnamese-bi-encoder",
            "source": "bkai-foundation-models/vietnamese-bi-encoder",
            "embedding_dimension": embedding_dimension,
            "download_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "download_duration_seconds": download_time,
            "description": "Vietnamese bi-encoder for semantic search optimized for Vietnamese text",
            "recommended_use": "Legal documents, academic texts, Vietnamese semantic search"
        }
        
        info_file = target_dir / "model_info.json"
        with open(info_file, 'w', encoding='utf-8') as f:
            json.dump(model_info, f, ensure_ascii=False, indent=2)
        
        print(f"📄 Đã lưu thông tin model: {info_file}")
        
        # Test model với câu tiếng Việt
        print("\n🧪 Đang test model với câu tiếng Việt...")
        test_vietnamese_model(model, target_dir)
        
        print(f"\n🎉 Hoàn tất! Model đã được lưu tại: {target_dir}")
        print("\n📝 Bước tiếp theo:")
        print("1. Chạy script: python update_model_config.py")
        print("2. Hoặc cập nhật thủ công EMB_MODEL_NAME trong index_and_run.py")
        print("3. Rebuild index: python index_and_run.py --build-index --kb chucdanh")
        
        return str(target_dir)
        
    except ImportError as e:
        print(f"❌ Lỗi import thư viện: {e}")
        print("💡 Hãy cài đặt các thư viện cần thiết trước:")
        print("   pip install sentence-transformers transformers torch")
        return None
        
    except Exception as e:
        print(f"❌ Lỗi khi tải model: {e}")
        print("💡 Gợi ý khắc phục:")
        print("   - Kiểm tra kết nối internet")
        print("   - Đảm bảo có đủ không gian đĩa cứng (ít nhất 1GB)")
        print("   - Thử chạy lại script")
        return None

def test_vietnamese_model(model, model_path: Path):
    """Test chất lượng của vietnamese-bi-encoder"""
    
    try:
        print("🔍 Đang test model với các câu tiếng Việt về chức danh...")
        
        # Test câu tiếng Việt về chức danh
        test_sentences = [
            "Quy định về chức danh giảng viên cao cấp",
            "Tiêu chuẩn bổ nhiệm giảng viên chính", 
            "Nghiên cứu viên cao cấp cần những điều kiện gì",
            "Kỹ sư trưởng có trách nhiệm gì",
            "Học phần không đạt phải làm gì",
            "Weather forecast for tomorrow"  # Test tiếng Anh
        ]
        
        print("📝 Các câu test:")
        for i, sent in enumerate(test_sentences, 1):
            print(f"   [{i}] {sent}")
        
        # Tạo embeddings
        embeddings = model.encode(test_sentences, normalize_embeddings=True)
        print(f"✅ Tạo embeddings thành công - Shape: {embeddings.shape}")
        
        # Tính similarity matrix
        import numpy as np
        similarities = np.dot(embeddings, embeddings.T)
        
        print("\n🔍 Ma trận tương đồng (top similarities):")
        
        # So sánh các câu quan trọng
        comparisons = [
            (0, 1, "Giảng viên cao cấp vs chính"),
            (0, 2, "Giảng viên vs Nghiên cứu viên"),
            (0, 5, "Tiếng Việt vs Tiếng Anh"),
            (1, 2, "Giảng viên chính vs Nghiên cứu viên cao cấp")
        ]
        
        for i, j, desc in comparisons:
            sim = similarities[i][j]
            print(f"   {desc}: {sim:.3f}")
        
        # Đánh giá chất lượng
        vn_vn_sim = similarities[0][1]  # Tiếng Việt tương tự
        vn_en_sim = similarities[0][5]  # Tiếng Việt vs Anh
        
        print(f"\n📊 Đánh giá chất lượng:")
        print(f"   Độ tương đồng VN-VN (cao hơn tốt hơn): {vn_vn_sim:.3f}")
        print(f"   Độ tương đồng VN-EN (thấp hơn tốt hơn): {vn_en_sim:.3f}")
        
        if vn_vn_sim > 0.6 and vn_en_sim < 0.4:
            print("✅ Model hoạt động tốt cho tiếng Việt!")
        elif vn_vn_sim > 0.4:
            print("⚠️ Model hoạt động ổn, có thể cần fine-tuning")
        else:
            print("❌ Model có vấn đề, cần kiểm tra lại")
            
        # Lưu kết quả test
        test_results = {
            "test_date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "test_sentences": test_sentences,
            "embedding_shape": embeddings.shape,
            "vietnamese_similarity": float(vn_vn_sim),
            "vietnamese_english_similarity": float(vn_en_sim),
            "quality_assessment": "good" if vn_vn_sim > 0.6 and vn_en_sim < 0.4 else "acceptable" if vn_vn_sim > 0.4 else "poor"
        }
        
        test_file = model_path / "test_results.json"
        with open(test_file, 'w', encoding='utf-8') as f:
            json.dump(test_results, f, ensure_ascii=False, indent=2)
        
        print(f"📄 Kết quả test đã lưu: {test_file}")
            
    except Exception as e:
        print(f"❌ Lỗi test model: {e}")

def main():
    """Hàm chính"""
    print("=" * 70)
    print("          TẢI VIETNAMESE-BI-ENCODER CHO HỆ THỐNG RAG")
    print("=" * 70)
    
    # Kiểm tra dependencies
    if not check_dependencies():
        print("\n❌ Thiếu thư viện cần thiết. Vui lòng cài đặt trước khi tiếp tục.")
        return
    
    # Tải model
    model_path = download_vietnamese_bi_encoder()
    
    if model_path:
        print("\n🎯 THÀNH CÔNG!")
        print(f"Vietnamese-bi-encoder đã được cài đặt tại: {model_path}")
        print("\nBạn có thể sử dụng model này bằng cách:")
        print("1. Cập nhật EMB_MODEL_NAME trong index_and_run.py")
        print("2. Rebuild các knowledge base")
        print("3. Kiểm tra chất lượng search với tiếng Việt")
    else:
        print("\n❌ Không thể tải model. Vui lòng kiểm tra lại.")

if __name__ == "__main__":
    main()