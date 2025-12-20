"""
=============================================================================
                    VIETNAMESE ERROR MESSAGES
                    HỌC VIỆN HẢI QUÂN VIỆT NAM
=============================================================================

Centralized error messages in Vietnamese for better user experience.
"""

# Error message templates in Vietnamese
ERROR_MESSAGES_VI = {
    # Model errors
    "model_not_found": "❌ Không tìm thấy mô hình '{model_path}'. Vui lòng kiểm tra đường dẫn và thử lại.",
    "model_load_failed": "❌ Lỗi khi tải mô hình: {error}. Vui lòng kiểm tra file mô hình và cấu hình.",
    "embedding_model_missing": "❌ Không tìm thấy mô hình embedding '{model_name}'. Vui lòng tải xuống mô hình trước.",
    # Knowledge Base errors
    "kb_not_found": "❌ Không tìm thấy cơ sở tri thức '{kb_name}'. Các KB khả dụng: {available_kbs}",
    "kb_empty": "❌ Cơ sở tri thức '{kb_name}' không có tài liệu. Vui lòng upload tài liệu vào thư mục data/{kb_name}/",
    "kb_index_missing": "❌ Cơ sở tri thức '{kb_name}' chưa có chỉ mục. Vui lòng build index trước khi sử dụng.",
    "kb_create_failed": "❌ Không thể tạo KB '{kb_name}': {error}",
    "kb_delete_failed": "❌ Không thể xóa KB '{kb_name}': {error}",
    # Index errors
    "index_build_failed": "❌ Lỗi khi xây dựng index cho KB '{kb_name}': {error}",
    "index_corrupt": "❌ Index của KB '{kb_name}' bị lỗi. Vui lòng build lại index.",
    "index_outdated": "⚠️ Index của KB '{kb_name}' đã cũ. Khuyến nghị build lại để có kết quả tốt nhất.",
    # Embedding consistency errors
    "embedding_mismatch": "⚠️ Mô hình embedding đã thay đổi!\n- Mô hình cũ (khi build): {stored_model}\n- Mô hình hiện tại: {current_model}\n\n💡 Khuyến nghị: Build lại index cho KB '{kb_name}' để đảm bảo chất lượng tìm kiếm.",
    "embedding_hash_mismatch": "⚠️ Phiên bản mô hình embedding đã thay đổi. Vui lòng build lại index.",
    # Upload errors
    "upload_failed": "❌ Lỗi khi upload file '{filename}': {error}",
    "upload_invalid_type": "❌ File '{filename}' không được hỗ trợ. Chỉ chấp nhận: {allowed_types}",
    "upload_too_large": "❌ File '{filename}' quá lớn ({size}MB). Kích thước tối đa: {max_size}MB",
    # Query errors
    "query_empty": "❌ Câu hỏi không được để trống. Vui lòng nhập câu hỏi.",
    "query_too_long": "❌ Câu hỏi quá dài ({length} ký tự). Vui lòng rút gọn xuống dưới {max_length} ký tự.",
    "query_failed": "❌ Lỗi khi xử lý câu hỏi: {error}. Vui lòng thử lại.",
    # Generation errors
    "generation_failed": "❌ Lỗi khi tạo câu trả lời: {error}. Vui lòng thử lại hoặc đặt câu hỏi khác.",
    "generation_timeout": "⏱️ Quá thời gian chờ khi tạo câu trả lời. Vui lòng thử lại.",
    "no_relevant_docs": "❓ Không tìm thấy tài liệu liên quan đến câu hỏi của bạn. Vui lòng thử:\n- Đặt câu hỏi rõ ràng hơn\n- Kiểm tra chính tả\n- Sử dụng từ khóa khác",
    # Configuration errors
    "config_load_failed": "❌ Lỗi khi tải cấu hình: {error}",
    "config_save_failed": "❌ Lỗi khi lưu cấu hình: {error}",
    "config_invalid": "❌ Cấu hình không hợp lệ: {error}",
    # System errors
    "insufficient_memory": "❌ Không đủ bộ nhớ RAM. Vui lòng:\n- Đóng các ứng dụng khác\n- Giảm context_length trong cấu hình\n- Sử dụng mô hình nhỏ hơn",
    "disk_full": "❌ Không đủ dung lượng ổ đĩa. Vui lòng giải phóng dung lượng và thử lại.",
    "permission_denied": "❌ Không có quyền truy cập file/thư mục: {path}",
    # API errors
    "invalid_request": "❌ Yêu cầu không hợp lệ: {error}",
    "missing_parameter": "❌ Thiếu tham số bắt buộc: {parameter}",
    "invalid_parameter": "❌ Tham số '{parameter}' không hợp lệ: {error}",
    # Generic errors
    "unknown_error": "❌ Đã xảy ra lỗi không xác định: {error}\n\n💡 Vui lòng báo cáo lỗi này cho quản trị viên.",
    "feature_not_available": "⚠️ Tính năng '{feature}' hiện chưa khả dụng.",
}

# Success messages
SUCCESS_MESSAGES_VI = {
    "kb_created": "✅ Đã tạo cơ sở tri thức '{kb_name}' thành công!",
    "kb_deleted": "✅ Đã xóa cơ sở tri thức '{kb_name}' thành công!",
    "index_built": "✅ Đã xây dựng index cho KB '{kb_name}' thành công!\n- Số tài liệu: {doc_count}\n- Số chunks: {chunk_count}\n- Thời gian: {elapsed:.2f}s",
    "upload_success": "✅ Đã upload file '{filename}' thành công!",
    "config_saved": "✅ Đã lưu cấu hình thành công!",
    "model_loaded": "✅ Đã tải mô hình '{model_name}' thành công!",
    "model_changed": "✅ Đã chuyển sang mô hình '{model_name}'!",
}

# Warning messages
WARNING_MESSAGES_VI = {
    "embedding_change_detected": "⚠️ Phát hiện thay đổi mô hình embedding. Khuyến nghị build lại index.",
    "low_quality_results": "⚠️ Kết quả tìm kiếm có chất lượng thấp. Có thể câu hỏi không liên quan đến dữ liệu.",
    "deprecated_feature": "⚠️ Tính năng '{feature}' sắp bị loại bỏ. Vui lòng sử dụng '{new_feature}' thay thế.",
}

# Info messages
INFO_MESSAGES_VI = {
    "building_index": "🔨 Đang xây dựng index cho KB '{kb_name}'... Vui lòng đợi.",
    "loading_model": "📦 Đang tải mô hình '{model_name}'...",
    "processing_query": "🔍 Đang xử lý câu hỏi...",
    "searching_docs": "📚 Đang tìm kiếm tài liệu liên quan...",
    "generating_answer": "✍️ Đang tạo câu trả lời...",
}


def get_error_message(error_key: str, **kwargs) -> str:
    """
    Get formatted error message in Vietnamese.

    Args:
        error_key: Key of the error message
        **kwargs: Parameters to format the message

    Returns:
        Formatted error message string
    """
    template = ERROR_MESSAGES_VI.get(error_key, ERROR_MESSAGES_VI["unknown_error"])
    try:
        return template.format(**kwargs)
    except KeyError as e:
        return f"❌ Lỗi định dạng message: {e}"


def get_success_message(success_key: str, **kwargs) -> str:
    """Get formatted success message in Vietnamese."""
    template = SUCCESS_MESSAGES_VI.get(success_key, "✅ Thành công!")
    try:
        return template.format(**kwargs)
    except KeyError:
        return template


def get_warning_message(warning_key: str, **kwargs) -> str:
    """Get formatted warning message in Vietnamese."""
    template = WARNING_MESSAGES_VI.get(warning_key, "⚠️ Cảnh báo!")
    try:
        return template.format(**kwargs)
    except KeyError:
        return template


def get_info_message(info_key: str, **kwargs) -> str:
    """Get formatted info message in Vietnamese."""
    template = INFO_MESSAGES_VI.get(info_key, "ℹ️ Thông tin")
    try:
        return template.format(**kwargs)
    except KeyError:
        return template


# Helper function to format list of available KBs
def format_kb_list(kb_list: list) -> str:
    """Format list of KBs for error messages."""
    if not kb_list:
        return "(không có)"
    return ", ".join(f"'{kb}'" for kb in kb_list)


# Helper function to format file size
def format_file_size(size_bytes: int) -> str:
    """Format file size in MB."""
    return f"{size_bytes / (1024 * 1024):.1f}"
