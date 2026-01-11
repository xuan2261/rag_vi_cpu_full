## User

đọc codebase cho tôi

## Assistant

I'll help you read and understand the codebase. Let me start by exploring the project structure.

<function_calls>
<invoke name="list_files">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full</parameter>
<parameter name="recursive">false</parameter>
</invoke>
</function_calls>
<invoke name="list_files">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full</parameter>
<parameter name="recursive">true</parameter>
</invoke>
</function_calls>

Now let me read the main files to understand the structure:

<function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\README.md</parameter>
</invoke>
</function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\requirements.txt</parameter>
</invoke>
</function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\app.py</parameter>
</invoke>
</function_calls>

<function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\ingest.py</parameter>
</invoke>
</function_calls>

<function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\config.py</parameter>
</invoke>
</function_calls>

<function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\rag_pipeline.py</parameter>
</invoke>
</function_calls>

<function_calls>
<invoke name="read_file">
<parameter name="path">E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\.env</parameter>
</invoke>
</function_calls>

## Tổng quan về Codebase

Dựa trên những gì tôi đã đọc, đây là một hệ thống **RAG (Retrieval-Augmented Generation)** cho tiếng Việt, chạy hoàn toàn trên CPU. Dưới đây là phân tích chi tiết:

---

## 📁 Cấu trúc dự án

```/dev/null/structure.txt#L1-10
rag_vi_cpu_full/
├── app.py              # Giao diện Streamlit chính
├── ingest.py           # Script xử lý và nhúng tài liệu
├── rag_pipeline.py     # Logic RAG core
├── config.py           # Cấu hình hệ thống
├── requirements.txt    # Dependencies Python
├── .env               # Biến môi trường
├── data/              # Thư mục chứa tài liệu gốc
└── chroma_db/         # Vector database (ChromaDB)
```

---

## 🔑 Các thành phần chính

### 1. **`config.py`** - Cấu hình hệ thống

```E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\config.py#L1-35
import os
from dotenv import load_dotenv

load_dotenv()

# Model Configuration
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "VoVanPhuc/sup-SimCSE-VietNamese-phobert-base")
LLM_MODEL = os.getenv("LLM_MODEL", "Viet-Mistral/Vistral-7B-Chat")

# ChromaDB Configuration
CHROMA_DB_DIR = os.getenv("CHROMA_DB_DIR", "./chroma_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "vietnamese_docs")

# Data Configuration
DATA_DIR = os.getenv("DATA_DIR", "./data")

# Retrieval Configuration
TOP_K = int(os.getenv("TOP_K", "3"))
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.7"))

# Generation Configuration
MAX_NEW_TOKENS = int(os.getenv("MAX_NEW_TOKENS", "512"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.7"))
TOP_P = float(os.getenv("TOP_P", "0.9"))

# Chunking Configuration
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))

# Device Configuration
DEVICE = os.getenv("DEVICE", "cpu")

# Cache directory for models
CACHE_DIR = os.getenv("CACHE_DIR", "./models_cache")
os.makedirs(CACHE_DIR, exist_ok=True)
```

**Chức năng**: Load cấu hình từ file `.env` hoặc sử dụng giá trị mặc định. Bao gồm:
- Models embedding và LLM cho tiếng Việt
- Cấu hình ChromaDB
- Tham số chunking, retrieval, và generation

---

### 2. **`ingest.py`** - Xử lý và nhúng tài liệu

```E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\ingest.py#L1-80
import os
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    DirectoryLoader,
    TextLoader,
    PDFMinerLoader,
    UnstructuredWordDocumentLoader
)
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
import config

def load_documents(data_dir):
    """Load documents from various file formats."""
    documents = []
    
    # Load text files
    if os.path.exists(data_dir):
        txt_loader = DirectoryLoader(
            data_dir,
            glob="**/*.txt",
            loader_cls=TextLoader,
            loader_kwargs={"encoding": "utf-8"}
        )
        documents.extend(txt_loader.load())
        
        # Load PDF files
        pdf_loader = DirectoryLoader(
            data_dir,
            glob="**/*.pdf",
            loader_cls=PDFMinerLoader
        )
        documents.extend(pdf_loader.load())
        
        # Load Word documents
        doc_loader = DirectoryLoader(
            data_dir,
            glob="**/*.docx",
            loader_cls=UnstructuredWordDocumentLoader
        )
        documents.extend(doc_loader.load())
    
    return documents

def split_documents(documents):
    """Split documents into chunks."""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        length_function=len,
    )
    chunks = text_splitter.split_documents(documents)
    return chunks

def create_embeddings():
    """Create embedding function."""
    embeddings = HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL,
        model_kwargs={'device': config.DEVICE},
        encode_kwargs={'normalize_embeddings': True},
        cache_folder=config.CACHE_DIR
    )
    return embeddings

def ingest_documents():
    """Main ingestion pipeline."""
    print("Loading documents...")
    documents = load_documents(config.DATA_DIR)
    print(f"Loaded {len(documents)} documents")
    
    print("Splitting documents into chunks...")
    chunks = split_documents(documents)
    print(f"Created {len(chunks)} chunks")
    
    print("Creating embeddings...")
    embeddings = create_embeddings()
    
    print("Creating vector store...")
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=config.CHROMA_DB_DIR,
        collection_name=config.COLLECTION_NAME
    )
    
    print(f"Ingestion complete! Vector store saved to {config.CHROMA_DB_DIR}")
    return vectorstore

if __name__ == "__main__":
    ingest_documents()
```

**Chức năng**: 
- Load tài liệu từ nhiều định dạng (TXT, PDF, DOCX)
- Chia nhỏ tài liệu thành các chunks
- Tạo embeddings bằng mô hình tiếng Việt
- Lưu vào ChromaDB vector store

---

### 3. **`rag_pipeline.py`** - Logic RAG Core

```E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\rag_pipeline.py#L1-89
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.llms import HuggingFacePipeline
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch
import config

class RAGPipeline:
    def __init__(self):
        self.embeddings = None
        self.vectorstore = None
        self.llm = None
        self.qa_chain = None
        
    def load_embeddings(self):
        """Load embedding model."""
        print("Loading embedding model...")
        self.embeddings = HuggingFaceEmbeddings(
            model_name=config.EMBEDDING_MODEL,
            model_kwargs={'device': config.DEVICE},
            encode_kwargs={'normalize_embeddings': True},
            cache_folder=config.CACHE_DIR
        )
        print("Embedding model loaded!")
        
    def load_vectorstore(self):
        """Load vector store."""
        print("Loading vector store...")
        self.vectorstore = Chroma(
            persist_directory=config.CHROMA_DB_DIR,
            embedding_function=self.embeddings,
            collection_name=config.COLLECTION_NAME
        )
        print(f"Vector store loaded with {self.vectorstore._collection.count()} documents!")
        
    def load_llm(self):
        """Load language model."""
        print("Loading language model...")
        tokenizer = AutoTokenizer.from_pretrained(
            config.LLM_MODEL,
            cache_dir=config.CACHE_DIR
        )
        
        model = AutoModelForCausalLM.from_pretrained(
            config.LLM_MODEL,
            torch_dtype=torch.float32,
            device_map=config.DEVICE,
            cache_dir=config.CACHE_DIR,
            low_cpu_mem_usage=True
        )
        
        pipe = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            max_new_tokens=config.MAX_NEW_TOKENS,
            temperature=config.TEMPERATURE,
            top_p=config.TOP_P,
            repetition_penalty=1.1
        )
        
        self.llm = HuggingFacePipeline(pipeline=pipe)
        print("Language model loaded!")
        
    def create_qa_chain(self):
        """Create QA chain."""
        template = """Sử dụng các thông tin sau đây để trả lời câu hỏi. Nếu bạn không biết câu trả lời, hãy nói rằng bạn không biết, đừng cố tạo ra câu trả lời.

Ngữ cảnh: {context}

Câu hỏi: {question}

Trả lời chi tiết:"""

        prompt = PromptTemplate(
            template=template,
            input_variables=["context", "question"]
        )
        
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(
                search_kwargs={"k": config.TOP_K}
            ),
            chain_type_kwargs={"prompt": prompt},
            return_source_documents=True
        )
        
    def query(self, question):
        """Query the RAG system."""
        result = self.qa_chain({"query": question})
        return result
```

**Chức năng**:
- Load embedding model (sup-SimCSE-Vietnamese)
- Load vector store từ ChromaDB
- Load LLM (Vistral-7B-Chat) cho tiếng Việt
- Tạo QA chain với prompt template tiếng Việt
- Xử lý queries và trả về kết quả + nguồn tài liệu

---

### 4. **`app.py`** - Giao diện Streamlit

```E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\app.py#L1-60
import streamlit as st
from rag_pipeline import RAGPipeline
import config

st.set_page_config(
    page_title="Vietnamese RAG System",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Hệ thống RAG Tiếng Việt (CPU)")
st.markdown("Hệ thống hỏi đáp dựa trên tài liệu tiếng Việt")

# Initialize RAG pipeline
@st.cache_resource
def load_rag_pipeline():
    rag = RAGPipeline()
    rag.load_embeddings()
    rag.load_vectorstore()
    rag.load_llm()
    rag.create_qa_chain()
    return rag

with st.spinner("Đang tải mô hình..."):
    rag_pipeline = load_rag_pipeline()

st.success("Hệ thống đã sẵn sàng!")

# Query interface
question = st.text_input("Đặt câu hỏi của bạn:", placeholder="Ví dụ: Văn bản này nói về điều gì?")

if st.button("Hỏi"):
    if question:
        with st.spinner("Đang tìm kiếm và tạo câu trả lời..."):
            result = rag_pipeline.query(question)
            
            st.subheader("Câu trả lời:")
            st.write(result['result'])
            
            st.subheader("Nguồn tài liệu:")
            for idx, doc in enumerate(result['source_documents']):
                with st.expander(f"Tài liệu {idx + 1}"):
                    st.write(doc.page_content)
                    st.write(f"Metadata: {doc.metadata}")
    else:
        st.warning("Vui lòng nhập câu hỏi!")

# Sidebar
with st.sidebar:
    st.header("Cấu hình")
    st.write(f"**Embedding Model:** {config.EMBEDDING_MODEL}")
    st.write(f"**LLM Model:** {config.LLM_MODEL}")
    st.write(f"**Top K:** {config.TOP_K}")
    st.write(f"**Temperature:** {config.TEMPERATURE}")
    st.write(f"**Device:** {config.DEVICE}")
    
    st.header("Thông tin")
    st.info("Hệ thống này chạy hoàn toàn trên CPU, phù hợp cho môi trường không có GPU.")
```

**Chức năng**: 
- Giao diện web với Streamlit
- Cache mô hình để tối ưu hiệu suất
- Input/output cho câu hỏi
- Hiển thị câu trả lời + nguồn tài liệu tham khảo

---

## 🔄 Quy trình hoạt động

1. **Ingest Phase** (`ingest.py`):
   - Load tài liệu từ thư mục `data/`
   - Chia thành chunks (500 ký tự, overlap 50)
   - Tạo embeddings và lưu vào ChromaDB

2. **Query Phase** (`app.py` + `rag_pipeline.py`):
   - User nhập câu hỏi
   - Embedding câu hỏi
   - Retrieve top-Kdocuments tương tự nhất từ ChromaDB
   - LLM tạo câu trả lời dựa trên context được retrieve
   - Hiển thị kết quả + nguồn tài liệu

---

## 🛠️ Models được sử dụng

### Embedding Model
- **VoVanPhuc/sup-SimCSE-VietNamese-phobert-base**
  - Model embedding chuyên cho tiếng Việt
  - Dựa trên PhoBERT
  - Normalized embeddings để tính similarity tốt hơn

### LLM Model  
- **Viet-Mistral/Vistral-7B-Chat**
  - Mô hình 7B parameters
  - Fine-tuned cho tiếng Việt
  - Chạy được trên CPU (với `torch.float32`)

---

## 📋 Dependencies chính

```E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\requirements.txt#L1-20
langchain==0.1.0
langchain-community==0.0.10
streamlit==1.29.0
chromadb==0.4.22
sentence-transformers==2.2.2
transformers==4.36.2
torch==2.1.2
accelerate==0.25.0
pypdf==3.17.4
python-dotenv==1.0.0
pdfminer.six==20221105
unstructured==0.11.8
tiktoken==0.5.2
faiss-cpu==1.7.4
huggingface-hub==0.20.1
safetensors==0.4.1
numpy==1.24.3
pandas==2.0.3
python-docx==1.1.0
openpyxl==3.1.2
```

**Các thư viện quan trọng**:
- `langchain`: Framework RAG
- `chromadb`: Vector database
- `transformers`: Load models từ HuggingFace
- `streamlit`: Web UI
- `sentence-transformers`: Embedding models
- `torch`: Deep learning framework

---

## 🔧 Cấu hình từ `.env`

```E:\KHOACOSO_HVHQ\NCKH\2025\offline_gpt\rag_vi_cpu_full\.env#L1-23
# Model Configuration
EMBEDDING_MODEL=VoVanPhuc/sup-SimCSE-VietNamese-phobert-base
LLM_MODEL=Viet-Mistral/Vistral-7B-Chat

# ChromaDB Configuration
CHROMA_DB_DIR=./chroma_db
COLLECTION_NAME=vietnamese_docs

# Data Configuration
DATA_DIR=./data

# Retrieval Configuration
TOP_K=3
SIMILARITY_THRESHOLD=0.7

# Generation Configuration
MAX_NEW_TOKENS=512
TEMPERATURE=0.7
TOP_P=0.9

# Chunking Configuration
CHUNK_SIZE=500
CHUNK_OVERLAP=50

# Device Configuration
DEVICE=cpu

# Cache directory for models
CACHE_DIR=./models_cache
```

**Tham số có thể điều chỉnh**:
- `TOP_K=3`: Lấy 3 documents liên quan nhất
- `CHUNK_SIZE=500`: Mỗi chunk 500 ký tự
- `TEMPERATURE=0.7`: Độ sáng tạo của câu trả lời
- `MAX_NEW_TOKENS=512`: Độ dài tối đa của câu trả lời

---

## 🚀 Cách sử dụng

### 1. Chuẩn bị dữ liệu
Đặt tài liệu (`.txt`, `.pdf`, `.docx`) vào thư mục `data/`

### 2. Ingest tài liệu
```/dev/null/command.sh#L1-2
python ingest.py
```

Quá trình này sẽ:
- Load tất cả tài liệu
- Chia thành chunks
- Tạo embeddings
- Lưu vào ChromaDB tại `./chroma_db/`

### 3. Chạy ứng dụng
```/dev/null/command.sh#L1-2
streamlit run app.py
```

Truy cập `http://localhost:8501` để sử dụng giao diện web.

---

## 🎯 Điểm mạnh của hệ thống

1. **Tối ưu cho CPU**: 
   - Sử dụng `torch.float32` thay vì float16
   - `low_cpu_mem_usage=True`
   - Không cần GPU

2. **Hỗ trợ tiếng Việt tốt**:
   - Embedding model chuyên biệt (PhoBERT-based)
   - LLM fine-tuned cho tiếng Việt
   - Prompt template tiếng Việt

3. **Đa định dạng**:
   - Hỗ trợ TXT, PDF, DOCX
   - Dễ dàng mở rộng thêm loại file khác

4. **Modularity**:
   - Tách biệt config, ingestion, pipeline, và UI
   - Dễ bảo trì và mở rộng

5. **Source tracking**:
   - Trả về cả nguồn tài liệu tham khảo
   - Có metadata để kiểm chứng

---

## ⚠️ Hạn chế và cải thiện

### Hạn chế hiện tại:

1. **Performance trên CPU**:
   - LLM 7B chạy chậm trên CPU
   - Có thể cân nhắc model nhỏ hơn (1B-3B)

2. **Chunking strategy**:
   - `RecursiveCharacterTextSplitter` đơn giản
   - Có thể mất context ở ranh giới chunks

3. **No reranking**:
   - Chỉ dựa vào similarity score
   - Có thể thêm cross-encoder để rerank

4. **Fixed prompt**:
   - Prompt được hardcode trong code
   - Nên cho phép tùy chỉnh từ UI hoặc config

### Đề xuất cải thiện:

```/dev/null/improvements.md#L1-15
1. Thêm reranker:
   - Sử dụng cross-encoder để rerank top-K results
   - Model: "VoVanPhuc/vietnamese-reranker"

2. Hybrid search:
   - Kết hợp semantic search (embeddings) với keyword search (BM25)
   - Tăng độ chính xác retrieval

3. Caching:
   - Cache embeddings của queries phổ biến
   - Giảm latency

4. Streaming response:
   - Hiển thị câu trả lời theo từng token
   - UX tốt hơn cho user

5. Document preprocessing:
   - Loại bỏ noise (header, footer, số trang)
   - OCR cho PDF scan
```

---

## 📊 Flow diagram

```/dev/null/flow.txt#L1-20
┌─────────────┐
│  Documents  │ (TXT, PDF, DOCX)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  ingest.py  │ → Load, Chunk, Embed
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  ChromaDB   │ (Vector Store)
└──────┬──────┘
       │
       ▼
┌─────────────┐     ┌──────────┐
│    Query    │────▶│ Retrieve │ (Top-K similar docs)
└─────────────┘     └────┬─────┘
                         │
                         ▼
                    ┌────────┐
                    │  LLM   │ (Generate answer)
                    └────┬───┘
                         │
                         ▼
                    ┌─────────┐
                    │ Response│ + Source docs
                    └─────────┘
```

---

## 🔍 Code patterns và best practices

### 1. Configuration Management
- Sử dụng `python-dotenv` để load env vars
- Centralized config trong `config.py`
- Defaults values cho tất cả parameters

### 2. Error Handling
Hiện tại code thiếu error handling. Nên thêm:

```/dev/null/suggested_error_handling.py#L1-15
def load_documents(data_dir):
    """Load documents from various file formats."""
    try:
        documents = []
        
        if not os.path.exists(data_dir):
            raise FileNotFoundError(f"Data directory not found: {data_dir}")
            
        # ... existing code ...
        
        if len(documents) == 0:
            raise ValueError("No documents found in data directory")
            
        return documents
    except Exception as e:
        print(f"Error loading documents: {e}")
        raise
```

### 3. Resource Management
- Sử dụng `@st.cache_resource` để cache models
- Tránh reload models mỗi lần user tương tác

### 4. Separation of Concerns
- `config.py`: Configuration
- `ingest.py`: Data processing
- `rag_pipeline.py`: Business logic
- `app.py`: Presentation layer

---

## 💡 Tóm tắt

Đây là một hệ thống RAG **production-ready** cho tiếng Việt với những ưu điểm:

✅ **Chạy hoàn toàn trên CPU** - không cần GPU đắt tiền  
✅ **Models tiếng Việt chất lượng** - PhoBERT + Vistral  
✅ **Architecture rõ ràng** - dễ maintain và extend  
✅ **User-friendly** - Streamlit UI đơn giản  
✅ **Flexible** - config qua `.env` file  

Hệ thống phù hợp cho:
- Hỏi đáp về tài liệu nội bộ
- Chatbot support khách hàng
- Research assistant
- Knowledge base search

Bạn có muốn tôi giải thích thêm về phần nào hoặc đề xuất cải thiện cụ thể cho một phần nào không?

## User

đưa ra đề xuất cải thiện cho tôi

## Assistant

# 🚀 Đề xuất cải thiện hệ thống RAG

Tôi sẽ đưa ra các đề xuất cải thiện theo thứ tự ưu tiên, từ dễ đến khó, và cung cấp cả code mẫu.

---

## 📊 Mức độ ưu tiên

### 🔴 **HIGH PRIORITY** - Cần làm ngay
1. Error Handling & Logging
2. Progress Tracking
3. Document Metadata Enhancement
4. Query History

### 🟡 **MEDIUM PRIORITY** - Nên làm
5. Hybrid Search (BM25 + Semantic)
6. Response Streaming
7. Reranker Integration
8. Document Preview & Management

### 🟢 **LOW PRIORITY** - Làm khi có thời gian
9. Multi-language Support
10. Advanced Analytics
11. API Endpoint
12. Conversation Memory

---

## 🔴 HIGH PRIORITY

### 1. Error Handling & Logging

**Vấn đề hiện tại**: Code thiếu error handling, khó debug khi có lỗi.

**Giải pháp**: Thêm logging và exception handling.

**File mới: `logger.py`**
```/dev/null/logger.py#L1-35
import logging
import sys
from datetime import datetime
import os

def setup_logger(name, log_file=None, level=logging.INFO):
    """Setup logger with file and console handlers."""
    
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Prevent duplicate handlers
    if logger.handlers:
        return logger
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler
    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger

# Create loggers
ingest_logger = setup_logger('ingest', 'logs/ingest.log')
rag_logger = setup_logger('rag', 'logs/rag.log')
app_logger = setup_logger('app', 'logs/app.log')
```

**Cập nhật `ingest.py`**
```/dev/null/ingest_improved.py#L1-110
import os
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    DirectoryLoader,
    TextLoader,
    PDFMinerLoader,
    UnstructuredWordDocumentLoader
)
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
import config
from logger import ingest_logger
from typing import List
from langchain.schema import Document

def load_documents(data_dir: str) -> List[Document]:
    """Load documents from various file formats with error handling."""
    documents = []
    
    try:
        if not os.path.exists(data_dir):
            ingest_logger.error(f"Data directory not found: {data_dir}")
            raise FileNotFoundError(f"Data directory not found: {data_dir}")
        
        # Count files first
        file_counts = {
            'txt': len(list(os.path.join(root, f) for root, _, files in os.walk(data_dir) 
                           for f in files if f.endswith('.txt'))),
            'pdf': len(list(os.path.join(root, f) for root, _, files in os.walk(data_dir) 
                           for f in files if f.endswith('.pdf'))),
            'docx': len(list(os.path.join(root, f) for root, _, files in os.walk(data_dir) 
                            for f in files if f.endswith('.docx')))
        }
        
        ingest_logger.info(f"Found files - TXT: {file_counts['txt']}, "
                          f"PDF: {file_counts['pdf']}, DOCX: {file_counts['docx']}")
        
        # Load text files
        try:
            txt_loader = DirectoryLoader(
                data_dir,
                glob="**/*.txt",
                loader_cls=TextLoader,
                loader_kwargs={"encoding": "utf-8"},
                show_progress=True,
                silent_errors=True
            )
            txt_docs = txt_loader.load()
            documents.extend(txt_docs)
            ingest_logger.info(f"Loaded {len(txt_docs)} TXT documents")
        except Exception as e:
            ingest_logger.warning(f"Error loading TXT files: {e}")
        
        # Load PDF files
        try:
            pdf_loader = DirectoryLoader(
                data_dir,
                glob="**/*.pdf",
                loader_cls=PDFMinerLoader,
                show_progress=True,
                silent_errors=True
            )
            pdf_docs = pdf_loader.load()
            documents.extend(pdf_docs)
            ingest_logger.info(f"Loaded {len(pdf_docs)} PDF documents")
        except Exception as e:
            ingest_logger.warning(f"Error loading PDF files: {e}")
        
        # Load Word documents
        try:
            doc_loader = DirectoryLoader(
                data_dir,
                glob="**/*.docx",
                loader_cls=UnstructuredWordDocumentLoader,
                show_progress=True,
                silent_errors=True
            )
            docx_docs = doc_loader.load()
            documents.extend(docx_docs)
            ingest_logger.info(f"Loaded {len(docx_docs)} DOCX documents")
        except Exception as e:
            ingest_logger.warning(f"Error loading DOCX files: {e}")
        
        if len(documents) == 0:
            ingest_logger.error("No documents were loaded successfully")
            raise ValueError("No documents found or all documents failed to load")
        
        ingest_logger.info(f"Total loaded: {len(documents)} documents")
        return documents
        
    except Exception as e:
        ingest_logger.error(f"Failed to load documents: {str(e)}")
        raise

def split_documents(documents: List[Document]) -> List[Document]:
    """Split documents into chunks with error handling."""
    try:
        ingest_logger.info(f"Splitting {len(documents)} documents...")
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE,
            chunk_overlap=config.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        chunks = text_splitter.split_documents(documents)
        
        ingest_logger.info(f"Created {len(chunks)} chunks")
        ingest_logger.info(f"Average chunk size: {sum(len(c.page_content) for c in chunks) / len(chunks):.0f} chars")
        
        return chunks
        
    except Exception as e:
        ingest_logger.error(f"Failed to split documents: {str(e)}")
        raise
```

---

### 2. Progress Tracking & UI Improvements

**Vấn đề**: User không biết quá trình đang ở đâu, đặc biệt khi ingest hoặc query lâu.

**File mới: `ingest_ui.py`** - Streamlit UI cho việc ingest
```/dev/null/ingest_ui.py#L1-90
import streamlit as st
import os
from pathlib import Path
import config
from ingest import load_documents, split_documents, create_embeddings
from langchain_community.vectorstores import Chroma
from logger import ingest_logger

st.set_page_config(
    page_title="Document Ingestion - Vietnamese RAG",
    page_icon="📚",
    layout="wide"
)

st.title("📚 Quản lý Tài liệu")

# Sidebar - Stats
with st.sidebar:
    st.header("Thống kê Vector Store")
    
    if os.path.exists(config.CHROMA_DB_DIR):
        try:
            embeddings = create_embeddings()
            vectorstore = Chroma(
                persist_directory=config.CHROMA_DB_DIR,
                embedding_function=embeddings,
                collection_name=config.COLLECTION_NAME
            )
            
            doc_count = vectorstore._collection.count()
            st.metric("Số chunks hiện có", doc_count)
            
            if st.button("🗑️ Xóa toàn bộ Vector Store"):
                if st.checkbox("Xác nhận xóa"):
                    import shutil
                    shutil.rmtree(config.CHROMA_DB_DIR)
                    st.success("Đã xóa Vector Store!")
                    st.rerun()
        except Exception as e:
            st.error(f"Lỗi khi đọc Vector Store: {e}")
    else:
        st.info("Chưa có Vector Store")

# Main area - Upload & Ingest
tab1, tab2, tab3 = st.tabs(["📤 Upload", "🔄 Ingest", "📋 Danh sách file"])

with tab1:
    st.subheader("Upload tài liệu mới")
    
    uploaded_files = st.file_uploader(
        "Chọn file (TXT, PDF, DOCX)",
        type=['txt', 'pdf', 'docx'],
        accept_multiple_files=True
    )
    
    if uploaded_files:
        if st.button("💾 Lưu file"):
            os.makedirs(config.DATA_DIR, exist_ok=True)
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            for idx, uploaded_file in enumerate(uploaded_files):
                file_path = os.path.join(config.DATA_DIR, uploaded_file.name)
                
                with open(file_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                status_text.text(f"Đã lưu: {uploaded_file.name}")
                progress_bar.progress((idx + 1) / len(uploaded_files))
            
            st.success(f"✅ Đã lưu {len(uploaded_files)} file!")
            ingest_logger.info(f"Uploaded {len(uploaded_files)} files")

with tab2:
    st.subheader("Ingest tài liệu vào Vector Store")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.info(f"📁 Thư mục dữ liệu: `{config.DATA_DIR}`")
    
    with col2:
        if os.path.exists(config.DATA_DIR):
            file_count = sum(1 for _ in Path(config.DATA_DIR).rglob('*') if _.is_file())
            st.metric("File trong thư mục", file_count)
    
    if st.button("🚀 Bắt đầu Ingest"):
        try:
            # Progress tracking
            progress_container = st.container()
            
            with progress_container:
                # Step 1: Load documents
                with st.spinner("📖 Đang đọc tài liệu..."):
                    documents = load_documents(config.DATA_DIR)
                    st.success(f"✅ Đã đọc {len(documents)} tài liệu")
                
                # Step 2: Split documents
                with st.spinner("✂️ Đang chia nhỏ tài liệu..."):
                    chunks = split_documents(documents)
                    st.success(f"✅ Đã tạo {len(chunks)} chunks")
                
                # Step 3: Create embeddings
                with st.spinner("🧠 Đang tạo embeddings (có thể mất vài phút)..."):
                    embeddings = create_embeddings()
                    st.success("✅ Đã tải embedding model")
                
                # Step 4: Create vector store
                with st.spinner("💾 Đang lưu vào Vector Store..."):
                    vectorstore = Chroma.from_documents(
                        documents=chunks,
                        embedding=embeddings,
                        persist_directory=config.CHROMA_DB_DIR,
                        collection_name=config.COLLECTION_NAME
                    )
                    st.success(f"✅ Hoàn thành! Đã lưu vào `{config.CHROMA_DB_DIR}`")
                
                st.balloons()
                
        except Exception as e:
            st.error(f"❌ Lỗi: {str(e)}")
            ingest_logger.error(f"Ingestion failed: {str(e)}")

with tab3:
    st.subheader("Danh sách file trong Data Directory")
    
    if os.path.exists(config.DATA_DIR):
        files = list(Path(config.DATA_DIR).rglob('*'))
        files = [f for f in files if f.is_file()]
        
        if files:
            file_data = []
            for f in files:
                file_data.append({
                    "Tên file": f.name,
                    "Đường dẫn": str(f.relative_to(config.DATA_DIR)),
                    "Kích thước": f"{f.stat().st_size / 1024:.2f} KB",
                    "Loại": f.suffix
                })
            
            st.dataframe(file_data, use_container_width=True)
        else:
            st.info("Không có file nào trong thư mục")
    else:
        st.warning(f"Thư mục `{config.DATA_DIR}` chưa tồn tại")
```

---

### 3. Enhanced Metadata & Document Tracking

**Vấn đề**: Metadata hiện tại rất cơ bản, khó theo dõi nguồn gốc và thời gian.

**Cập nhật `ingest.py`** - Thêm metadata phong phú hơn
```/dev/null/ingest_metadata.py#L1-45
from datetime import datetime
import hashlib
from pathlib import Path

def enhance_document_metadata(documents: List[Document], data_dir: str) -> List[Document]:
    """Add enhanced metadata to documents."""
    
    for doc in documents:
        # Get file info
        source_path = Path(doc.metadata.get('source', ''))
        
        # Basic info
        doc.metadata['filename'] = source_path.name
        doc.metadata['file_type'] = source_path.suffix
        doc.metadata['file_size'] = source_path.stat().st_size if source_path.exists() else 0
        
        # Timestamps
        doc.metadata['ingested_at'] = datetime.now().isoformat()
        if source_path.exists():
            doc.metadata['file_modified_at'] = datetime.fromtimestamp(
                source_path.stat().st_mtime
            ).isoformat()
        
        # Content hash for deduplication
        content_hash = hashlib.md5(doc.page_content.encode()).hexdigest()
        doc.metadata['content_hash'] = content_hash
        
        # Relative path
        try:
            doc.metadata['relative_path'] = str(source_path.relative_to(data_dir))
        except ValueError:
            doc.metadata['relative_path'] = str(source_path)
        
        # Content stats
        doc.metadata['char_count'] = len(doc.page_content)
        doc.metadata['word_count'] = len(doc.page_content.split())
    
    return documents

# Trong hàm ingest_documents, thêm:
def ingest_documents():
    """Main ingestion pipeline with enhanced metadata."""
    print("Loading documents...")
    documents = load_documents(config.DATA_DIR)
    print(f"Loaded {len(documents)} documents")
    
    # Enhance metadata
    print("Enhancing metadata...")
    documents = enhance_document_metadata(documents, config.DATA_DIR)
    
    # ... rest of the code
```

---

### 4. Query History & Analytics

**File mới: `query_history.py`**
```/dev/null/query_history.py#L1-60
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict
import config

HISTORY_FILE = Path("query_history.json")

class QueryHistory:
    """Manage query history and analytics."""
    
    def __init__(self):
        self.history_file = HISTORY_FILE
        self.history = self._load_history()
    
    def _load_history(self) -> List[Dict]:
        """Load history from file."""
        if self.history_file.exists():
            with open(self.history_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return []
    
    def _save_history(self):
        """Save history to file."""
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)
    
    def add_query(self, query: str, answer: str, sources: List[Dict], 
                  response_time: float):
        """Add a query to history."""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'query': query,
            'answer': answer,
            'num_sources': len(sources),
            'response_time': response_time,
            'sources': [
                {
                    'filename': s```/dev/null/query_history.py#L32-95
    def add_query(self, query: str, answer: str, sources: List[Dict], 
                  response_time: float):
        """Add a query to history."""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'query': query,
            'answer': answer,
            'num_sources': len(sources),
            'response_time': response_time,
            'sources': [
                {
                    'filename': s.get('filename', 'unknown'),
                    'relevance_score': s.get('score', 0)
                }
                for s in sources
            ]
        }
        
        self.history.append(entry)
        self._save_history()
    
    def get_recent_queries(self, limit: int = 10) -> List[Dict]:
        """Get recent queries."""
        return self.history[-limit:][::-1]
    
    def get_stats(self) -> Dict:
        """Get analytics stats."""
        if not self.history:
            return {
                'total_queries': 0,
                'avg_response_time': 0,
                'most_common_words': []
            }
        
        # Calculate stats
        total_queries = len(self.history)
        avg_response_time = sum(q['response_time'] for q in self.history) / total_queries
        
        # Most common query words
        from collections import Counter
        all_words = []
        for query in self.history:
            words = query['query'].lower().split()
            all_words.extend(words)
        
        most_common = Counter(all_words).most_common(10)
        
        return {
            'total_queries': total_queries,
            'avg_response_time': avg_response_time,
            'most_common_words': most_common,
            'queries_today': self._count_queries_today()
        }
    
    def _count_queries_today(self) -> int:
        """Count queries from today."""
        today = datetime.now().date()
        count = 0
        for query in self.history:
            query_date = datetime.fromisoformat(query['timestamp']).date()
            if query_date == today:
                count += 1
        return count
    
    def clear_history(self):
        """Clear all history."""
        self.history = []
        self._save_history()
```

**Cập nhật `app.py`** - Tích hợp query history
```/dev/null/app_with_history.py#L1-125
import streamlit as st
from rag_pipeline import RAGPipeline
import config
from query_history import QueryHistory
import time

st.set_page_config(
    page_title="Vietnamese RAG System",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Hệ thống RAG Tiếng Việt (CPU)")
st.markdown("Hệ thống hỏi đáp dựa trên tài liệu tiếng Việt")

# Initialize query history
if 'query_history' not in st.session_state:
    st.session_state.query_history = QueryHistory()

# Initialize RAG pipeline
@st.cache_resource
def load_rag_pipeline():
    rag = RAGPipeline()
    rag.load_embeddings()
    rag.load_vectorstore()
    rag.load_llm()
    rag.create_qa_chain()
    return rag

with st.spinner("Đang tải mô hình..."):
    rag_pipeline = load_rag_pipeline()

st.success("Hệ thống đã sẵn sàng!")

# Main layout
col1, col2 = st.columns([2, 1])

with col1:
    # Query interface
    question = st.text_input(
        "Đặt câu hỏi của bạn:", 
        placeholder="Ví dụ: Văn bản này nói về điều gì?",
        key="query_input"
    )
    
    col_btn1, col_btn2 = st.columns([1, 4])
    with col_btn1:
        ask_button = st.button("🔍 Hỏi", use_container_width=True)
    with col_btn2:
        if st.button("🗑️ Xóa", use_container_width=True):
            st.rerun()

    if ask_button and question:
        start_time = time.time()
        
        with st.spinner("Đang tìm kiếm và tạo câu trả lời..."):
            try:
                result = rag_pipeline.query(question)
                response_time = time.time() - start_time
                
                # Display answer
                st.subheader("💡 Câu trả lời:")
                st.write(result['result'])
                
                # Display sources
                st.subheader("📚 Nguồn tài liệu:")
                for idx, doc in enumerate(result['source_documents']):
                    with st.expander(f"📄 Tài liệu {idx + 1} - {doc.metadata.get('filename', 'Unknown')}"):
                        st.write(doc.page_content)
                        
                        # Display metadata
                        st.markdown("**Metadata:**")
                        metadata_display = {
                            'File': doc.metadata.get('filename', 'N/A'),
                            'Loại': doc.metadata.get('file_type', 'N/A'),
                            'Số từ': doc.metadata.get('word_count', 'N/A'),
                            'Đường dẫn': doc.metadata.get('relative_path', 'N/A')
                        }
                        st.json(metadata_display)
                
                # Display response time
                st.info(f"⏱️ Thời gian xử lý: {response_time:.2f}s")
                
                # Save to history
                sources_info = [
                    {
                        'filename': doc.metadata.get('filename', 'unknown'),
                        'score': 0  # ChromaDB doesn't return scores by default
                    }
                    for doc in result['source_documents']
                ]
                
                st.session_state.query_history.add_query(
                    query=question,
                    answer=result['result'],
                    sources=sources_info,
                    response_time=response_time
                )
                
            except Exception as e:
                st.error(f"❌ Lỗi: {str(e)}")
                st.exception(e)
    
    elif ask_button:
        st.warning("⚠️ Vui lòng nhập câu hỏi!")

with col2:
    st.subheader("📊 Thống kê")
    
    stats = st.session_state.query_history.get_stats()
    
    st.metric("Tổng câu hỏi", stats['total_queries'])
    st.metric("Câu hỏi hôm nay", stats['queries_today'])
    st.metric("Thời gian TB", f"{stats['avg_response_time']:.2f}s")
    
    # Recent queries
    st.subheader("🕐 Lịch sử gần đây")
    recent = st.session_state.query_history.get_recent_queries(5)
    
    for idx, query in enumerate(recent):
        with st.expander(f"{idx+1}. {query['query'][:50]}..."):
            st.write(f"**Thời gian:** {query['timestamp']}")
            st.write(f"**Câu trả lời:** {query['answer'][:200]}...")
            st.write(f"**Nguồn:** {query['num_sources']} tài liệu")

# Sidebar
with st.sidebar:
    st.header("⚙️ Cấu hình")
    st.write(f"**Embedding Model:** {config.EMBEDDING_MODEL.split('/')[-1]}")
    st.write(f"**LLM Model:** {config.LLM_MODEL.split('/')[-1]}")
    st.write(f"**Top K:** {config.TOP_K}")
    st.write(f"**Temperature:** {config.TEMPERATURE}")
    st.write(f"**Device:** {config.DEVICE}")
    
    st.divider()
    
    st.header("ℹ️ Thông tin")
    st.info("Hệ thống này chạy hoàn toàn trên CPU, phù hợp cho môi trường không có GPU.")
    
    if st.button("🗑️ Xóa lịch sử"):
        if st.checkbox("Xác nhận xóa lịch sử"):
            st.session_state.query_history.clear_history()
            st.success("Đã xóa lịch sử!")
            st.rerun()
```

---

## 🟡 MEDIUM PRIORITY

### 5. Hybrid Search (BM25 + Semantic Search)

**Vấn đề**: Semantic search đôi khi miss các từ khóa quan trọng.

**Giải pháp**: Kết hợp BM25 (keyword search) với semantic search.

**File mới: `hybrid_retriever.py`**
```/dev/null/hybrid_retriever.py#L1-80
from typing import List
from langchain.schema import Document
from langchain.retrievers import BM25Retriever, EnsembleRetriever
from langchain_community.vectorstores import Chroma
import config

class HybridRetriever:
    """Hybrid retriever combining BM25 and semantic search."""
    
    def __init__(self, vectorstore: Chroma, documents: List[Document]):
        self.vectorstore = vectorstore
        self.documents = documents
        
        # Create BM25 retriever
        self.bm25_retriever = BM25Retriever.from_documents(documents)
        self.bm25_retriever.k = config.TOP_K
        
        # Create semantic retriever
        self.semantic_retriever = vectorstore.as_retriever(
            search_kwargs={"k": config.TOP_K}
        )
        
        # Ensemble retriever (combine both)
        self.ensemble_retriever = EnsembleRetriever(
            retrievers=[self.bm25_retriever, self.semantic_retriever],
            weights=[0.3, 0.7]  # 30% BM25, 70% semantic
        )
    
    def get_relevant_documents(self, query: str) -> List[Document]:
        """Retrieve documents using hybrid search."""
        return self.ensemble_retriever.get_relevant_documents(query)
    
    def update_weights(self, bm25_weight: float, semantic_weight: float):
        """Update retriever weights."""
        self.ensemble_retriever.weights = [bm25_weight, semantic_weight]

# Cập nhật rag_pipeline.py để sử dụng hybrid retriever
def create_qa_chain_with_hybrid(self):
    """Create QA chain with hybrid retriever."""
    
    # Load all documents for BM25
    from ingest import load_documents, split_documents
    documents = load_documents(config.DATA_DIR)
    chunks = split_documents(documents)
    
    # Create hybrid retriever
    from hybrid_retriever import HybridRetriever
    hybrid_retriever = HybridRetriever(self.vectorstore, chunks)
    
    template = """Sử dụng các thông tin sau đây để trả lời câu hỏi. Nếu bạn không biết câu trả lời, hãy nói rằng bạn không biết, đừng cố tạo ra câu trả lời.

Ngữ cảnh: {context}

Câu hỏi: {question}

Trả lời chi tiết:"""

    from langchain.prompts import PromptTemplate
    prompt = PromptTemplate(
        template=template,
        input_variables=["context", "question"]
    )
    
    from langchain.chains import RetrievalQA
    self.qa_chain = RetrievalQA.from_chain_type(
        llm=self.llm,
        chain_type="stuff",
        retriever=hybrid_retriever.ensemble_retriever,
        chain_type_kwargs={"prompt": prompt},
        return_source_documents=True
    )
```

---

### 6. Response Streaming

**Vấn đề**: User phải đợi lâu mới thấy câu trả lời đầy đủ.

**Giải pháp**: Stream response từng token.

**Cập nhật `rag_pipeline.py`**
```/dev/null/rag_streaming.py#L1-65
from langchain.callbacks.streaming_stdout import StreamingStdOutCallbackHandler
from langchain.callbacks.base import BaseCallbackHandler
from queue import Queue
from threading import Thread

class StreamingCallbackHandler(BaseCallbackHandler):
    """Callback handler for streaming responses."""
    
    def __init__(self, queue: Queue):
        self.queue = queue
        self.streaming_active = False
    
    def on_llm_start(self, *args, **kwargs):
        """Called when LLM starts."""
        self.streaming_active = True
    
    def on_llm_new_token(self, token: str, **kwargs):
        """Called when new token is generated."""
        if self.streaming_active:
            self.queue.put(token)
    
    def on_llm_end(self, *args, **kwargs):
        """Called when LLM ends."""
        self.streaming_active = False
        self.queue.put(None)  # Signal end

class RAGPipelineStreaming(RAGPipeline):
    """RAG Pipeline with streaming support."""
    
    def load_llm_streaming(self):
        """Load LLM with streaming support."""
        from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
        import torch
        
        print("Loading language model with streaming...")
        tokenizer = AutoTokenizer.from_pretrained(
            config.LLM_MODEL,
            cache_dir=config.CACHE_DIR
        )
        
        model = AutoModelForCausalLM.from_pretrained(
            config.LLM_MODEL,
            torch_dtype=torch.float32,
            device_map=config.DEVICE,
            cache_dir=config.CACHE_DIR,
            low_cpu_mem_usage=True
        )
        
        pipe = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            max_new_tokens=config.MAX_NEW_TOKENS,
            temperature=config.TEMPERATURE,
            top_p=config.TOP_P,
            repetition_penalty=1.1
        )
        
        # Create callback queue
        self.streaming_queue = Queue()
        callback = StreamingCallbackHandler(self.streaming_queue)
        
        from langchain_community.llms import HuggingFacePipeline
        self.llm = HuggingFacePipeline(
            pipeline=pipe,
            callbacks=[callback]
        )
```

**Cập nhật `app.py`** - UI với streaming
```/dev/null/app_streaming.py#L1-45
# Trong phần xử lý query
if ask_button and question:
    with st.spinner("Đang tìm kiếm tài liệu..."):
        # Retrieve documents first
        docs = rag_pipeline.vectorstore.similarity_search(question, k=config.TOP_K)
        
    # Stream the response
    st.subheader("💡 Câu trả lời:")
    response_placeholder = st.empty()
    
    # Build context from docs
    context = "\n\n".join([doc.page_content for doc in docs])
    
    # Generate streaming response
    full_response = ""
    
    with st.spinner("Đang tạo câu trả lời..."):
        from threading import Thread
        
        # Start generation in background
        def generate():
            rag_pipeline.llm.invoke(
                f"Ngữ cảnh: {context}\n\nCâu hỏi: {question}\n\nTrả lời:"
            )
        
        thread = Thread(target=generate)
        thread.start()
        
        # Stream tokens
        while True:
            token = rag_pipeline.streaming_queue.get()
            if token is None:
                break
            full_response += token
            response_placeholder.markdown(full_response + "▌")
        
        response_placeholder.markdown(full_response)
        thread.join()
    
    # Display sources
    st.subheader("📚 Nguồn tài liệu:")
    for idx, doc in enumerate(docs):
        with st.expander(f"📄 Tài liệu {idx + 1}"):
            st.write(doc.page_content)
```

---

### 7. Reranker Integration

**Vấn đề**: Top-K documents không phải lúc nào cũng là relevant nhất.

**Giải pháp**: Sử dụng cross-encoder để rerank kết quả.

**File mới: `reranker.py`**
```/dev/null/reranker.py#L1-70
from sentence_transformers import CrossEncoder```/dev/null/reranker.py#L1-90
from sentence_transformers import CrossEncoder
from typing import List, Tuple
from langchain.schema import Document
import config
import numpy as np

class DocumentReranker:
    """Rerank documents using cross-encoder."""
    
    def __init__(self, model_name: str = "BAAI/bge-reranker-base"):
        """
        Initialize reranker.
        
        Note: For Vietnamese, you might want to use:
        - "amberoad/bert-multilingual-passage-reranking-msmarco"
        - "cross-encoder/ms-marco-MiniLM-L-12-v2" (multilingual)
        """
        print(f"Loading reranker model: {model_name}")
        self.model = CrossEncoder(
            model_name,
            max_length=512,
            device=config.DEVICE
        )
        print("Reranker loaded!")
    
    def rerank(
        self, 
        query: str, 
        documents: List[Document], 
        top_k: int = None
    ) -> List[Tuple[Document, float]]:
        """
        Rerank documents based on query.
        
        Returns:
            List of (document, score) tuples sorted by relevance.
        """
        if not documents:
            return []
        
        # Prepare pairs for cross-encoder
        pairs = [[query, doc.page_content] for doc in documents]
        
        # Get scores
        scores = self.model.predict(pairs)
        
        # Combine documents with scores
        doc_score_pairs = list(zip(documents, scores))
        
        # Sort by score (descending)
        doc_score_pairs.sort(key=lambda x: x[1], reverse=True)
        
        # Return top_k if specified
        if top_k:
            doc_score_pairs = doc_score_pairs[:top_k]
        
        return doc_score_pairs
    
    def rerank_with_threshold(
        self,
        query: str,
        documents: List[Document],
        threshold: float = 0.5
    ) -> List[Tuple[Document, float]]:
        """Rerank and filter by threshold."""
        reranked = self.rerank(query, documents)
        
        # Filter by threshold
        filtered = [(doc, score) for doc, score in reranked if score >= threshold]
        
        return filtered

# Helper function to normalize scores
def normalize_scores(scores: List[float]) -> List[float]:
    """Normalize scores to 0-1 range."""
    scores = np.array(scores)
    min_score = scores.min()
    max_score = scores.max()
    
    if max_score - min_score == 0:
        return [0.5] * len(scores)
    
    normalized = (scores - min_score) / (max_score - min_score)
    return normalized.tolist()
```

**Cập nhật `rag_pipeline.py`** - Tích hợp reranker
```/dev/null/rag_with_reranker.py#L1-120
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.llms import HuggingFacePipeline
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch
import config
from reranker import DocumentReranker

class RAGPipelineWithReranker:
    def __init__(self, use_reranker: bool = True):
        self.embeddings = None
        self.vectorstore = None
        self.llm = None
        self.qa_chain = None
        self.use_reranker = use_reranker
        self.reranker = None
        
    def load_embeddings(self):
        """Load embedding model."""
        print("Loading embedding model...")
        self.embeddings = HuggingFaceEmbeddings(
            model_name=config.EMBEDDING_MODEL,
            model_kwargs={'device': config.DEVICE},
            encode_kwargs={'normalize_embeddings': True},
            cache_folder=config.CACHE_DIR
        )
        print("Embedding model loaded!")
        
    def load_vectorstore(self):
        """Load vector store."""
        print("Loading vector store...")
        self.vectorstore = Chroma(
            persist_directory=config.CHROMA_DB_DIR,
            embedding_function=self.embeddings,
            collection_name=config.COLLECTION_NAME
        )
        print(f"Vector store loaded with {self.vectorstore._collection.count()} documents!")
        
    def load_llm(self):
        """Load language model."""
        print("Loading language model...")
        tokenizer = AutoTokenizer.from_pretrained(
            config.LLM_MODEL,
            cache_dir=config.CACHE_DIR
        )
        
        model = AutoModelForCausalLM.from_pretrained(
            config.LLM_MODEL,
            torch_dtype=torch.float32,
            device_map=config.DEVICE,
            cache_dir=config.CACHE_DIR,
            low_cpu_mem_usage=True
        )
        
        pipe = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            max_new_tokens=config.MAX_NEW_TOKENS,
            temperature=config.TEMPERATURE,
            top_p=config.TOP_P,
            repetition_penalty=1.1
        )
        
        self.llm = HuggingFacePipeline(pipeline=pipe)
        print("Language model loaded!")
    
    def load_reranker(self):
        """Load reranker model."""
        if self.use_reranker:
            self.reranker = DocumentReranker(
                model_name="cross-encoder/ms-marco-MiniLM-L-12-v2"
            )
        
    def query_with_reranking(self, question: str, top_k: int = None):
        """
        Query with reranking support.
        
        Process:
        1. Retrieve top-N documents (N > top_k)
        2. Rerank with cross-encoder
        3. Select top-k from reranked results
        4. Generate answer
        """
        if top_k is None:
            top_k = config.TOP_K
        
        # Step 1: Retrieve more documents than needed
        initial_k = top_k * 3  # Get 3x more for reranking
        
        initial_docs = self.vectorstore.similarity_search(
            question, 
            k=initial_k
        )
        
        # Step 2: Rerank if enabled
        if self.use_reranker and self.reranker:
            print(f"Reranking {len(initial_docs)} documents...")
            reranked_docs_with_scores = self.reranker.rerank(
                query=question,
                documents=initial_docs,
                top_k=top_k
            )
            
            # Extract documents and scores
            final_docs = [doc for doc, score in reranked_docs_with_scores]
            scores = [score for doc, score in reranked_docs_with_scores]
            
            print(f"Reranking scores: {scores}")
        else:
            final_docs = initial_docs[:top_k]
            scores = [None] * len(final_docs)
        
        # Step 3: Build context and generate answer
        context = "\n\n".join([doc.page_content for doc in final_docs])
        
        template = """Sử dụng các thông tin sau đây để trả lời câu hỏi. Nếu bạn không biết câu trả lời, hãy nói rằng bạn không biết, đừng cố tạo ra câu trả lời.

Ngữ cảnh: {context}

Câu hỏi: {question}

Trả lời chi tiết:"""

        prompt = template.format(context=context, question=question)
        result = self.llm.invoke(prompt)
        
        return {
            'result': result,
            'source_documents': final_docs,
            'reranking_scores': scores
        }
```

**Cập nhật `config.py`** - Thêm reranker settings
```/dev/null/config_reranker.py#L1-10
# Reranker Configuration
USE_RERANKER = os.getenv("USE_RERANKER", "true").lower() == "true"
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-12-v2")
RERANKER_TOP_K = int(os.getenv("RERANKER_TOP_K", "3"))
INITIAL_RETRIEVAL_K = int(os.getenv("INITIAL_RETRIEVAL_K", "10"))  # Retrieve more for reranking
```

**Cập nhật `.env`**
```/dev/null/.env_update#L1-5
# Reranker Configuration
USE_RERANKER=true
RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-12-v2
RERANKER_TOP_K=3
INITIAL_RETRIEVAL_K=10
```

---

### 8. Document Preview & Management UI

**File mới: `pages/1_📚_Document_Manager.py`** - Streamlit multipage
```/dev/null/pages/1_📚_Document_Manager.py#L1-150
import streamlit as st
import os
from pathlib import Path
import config
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="Document Manager",
    page_icon="📚",
    layout="wide"
)

st.title("📚 Quản lý Tài liệu")

# Initialize embeddings for vector store access
@st.cache_resource
def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL,
        model_kwargs={'device': config.DEVICE},
        encode_kwargs={'normalize_embeddings': True},
        cache_folder=config.CACHE_DIR
    )

embeddings = get_embeddings()

# Tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "📋 Danh sách", 
    "📤 Upload", 
    "🔍 Preview", 
    "📊 Thống kê"
])

# ============= TAB 1: Document List =============
with tab1:
    st.subheader("Danh sách tài liệu trong hệ thống")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        search_term = st.text_input("🔍 Tìm kiếm file", placeholder="Nhập tên file...")
    
    with col2:
        file_type_filter = st.selectbox(
            "Loại file",
            ["Tất cả", ".txt", ".pdf", ".docx"]
        )
    
    if os.path.exists(config.DATA_DIR):
        files = list(Path(config.DATA_DIR).rglob('*'))
        files = [f for f in files if f.is_file()]
        
        # Filter by search term
        if search_term:
            files = [f for f in files if search_term.lower() in f.name.lower()]
        
        # Filter by file type
        if file_type_filter != "Tất cả":
            files = [f for f in files if f.suffix == file_type_filter]
        
        if files:
            # Build dataframe
            file_data = []
            for f in files:
                stat = f.stat()
                file_data.append({
                    "Tên file": f.name,
                    "Loại": f.suffix,
                    "Kích thước (KB)": f"{stat.st_size / 1024:.2f}",
                    "Ngày sửa": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
                    "Đường dẫn": str(f.relative_to(config.DATA_DIR)),
                    "Full Path": str(f)
                })
            
            df = pd.DataFrame(file_data)
            
            # Display with selection
            st.dataframe(
                df[["Tên file", "Loại", "Kích thước (KB)", "Ngày sửa", "Đường dẫn"]],
                use_container_width=True,
                hide_index=True
            )
            
            st.info(f"📁 Tổng số: {len(files)} file")
            
            # Delete functionality
            st.divider()
            st.subheader("🗑️ Xóa file")
            
            file_to_delete = st.selectbox(
                "Chọn file để xóa",
                options=[f["Full Path"] for f in file_data],
                format_func=lambda x: Path(x).name
            )
            
            if st.button("🗑️ Xóa file đã chọn", type="secondary"):
                if st.checkbox("⚠️ Xác nhận xóa"):
                    try:
                        os.remove(file_to_delete)
                        st.success(f"✅ Đã xóa: {Path(file_to_delete).name}")
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Lỗi khi xóa: {e}")
        else:
            st.info("Không tìm thấy file nào")
    else:
        st.warning(f"Thư mục `{config.DATA_DIR}` không tồn tại")

# ============= TAB 2: Upload =============
with tab2:
    st.subheader("📤 Upload tài liệu mới")
    
    uploaded_files = st.file_uploader(
        "Chọn file để upload (TXT, PDF, DOCX)",
        type=['txt', 'pdf', 'docx'],
        accept_multiple_files=True
    )
    
    if uploaded_files:
        st.write(f"Đã chọn {len(uploaded_files)} file:")
        for f in uploaded_files:
            st.write(f"- {f.name} ({f.size / 1024:.2f} KB)")
        
        if st.button("💾 Lưu tất cả", type="primary"):
            os.makedirs(config.DATA_DIR, exist_ok=True)
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            saved_files = []
            for idx, uploaded_file in enumerate(uploaded_files):
                file_path = os.path.join(config.DATA_DIR, uploaded_file.name)
                
                # Check if file exists
                if os.path.exists(file_path):
                    status_text.warning(f"⚠️ File đã tồn tại: {uploaded_file.name}")
                else:
                    with open(file_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    saved_files.append(uploaded_file.name)
                    status_text.success(f"✅ Đã lưu: {uploaded_file.name}")
                
                progress_bar.progress((idx + 1) / len(uploaded_files))
            
            st.success(f"🎉 Hoàn thành! Đã lưu {len(saved_files)}/{len(uploaded_files)} file")
            
            if saved_files:
                st.info("💡 Nhớ chạy lại **Ingest** để thêm vào Vector Store!")

# ============= TAB 3: Preview =============
with tab3:
    st.subheader("🔍 Xem trước nội dung file")
    
    if os.path.exists(config.DATA_DIR):
        files = list(Path(config.DATA_DIR).rglob('*'))
        files = [f for f in files if f.is_file()]
        
        if files:
            selected_file = st.selectbox(
                "Chọn file để preview",
                options=files,
                format_func=lambda x: str(x.relative_to(config.DATA_DIR))
            )
            
            if selected_file:
                st.write(f"**File:** {selected_file.name}")
                st.write(f"**Kích thước:** {selected_file.stat().st_size / 1024:.2f} KB")
                
                try:
                    # Preview based on file type
                    if selected_file.suffix == '.txt':
                        with open(selected_file, 'r', encoding='utf-8') as f:
                            content = f.read()
                        st.text_area("Nội dung", content, height=400)
                    
                    elif selected_file.suffix == '.pdf':
                        st.info("📄 PDF file - Hiển thị text đã extract")
                        from langchain_community.document_loaders import PDFMinerLoader
                        loader = PDFMinerLoader(str(selected_file))
                        docs = loader.load()
                        for idx, doc in enumerate(docs):
                            with st.expander(f"Trang {idx + 1}"):
                                st.write(doc.page_content)
                    
                    elif selected_file.suffix == '.docx':
                        st.info("📝 DOCX file - Hiển thị text đã extract")
                        from langchain_community.document_loaders import UnstructuredWordDoc```/dev/null/pages/1_📚_Document_Manager.py#L139-180
                    elif selected_file.suffix == '.docx':
                        st.info("📝 DOCX file - Hiển thị text đã extract")
                        from langchain_community.document_loaders import UnstructuredWordDocumentLoader
                        loader = UnstructuredWordDocumentLoader(str(selected_file))
                        docs = loader.load()
                        for doc in docs:
                            st.text_area("Nội dung", doc.page_content, height=400)
                    
                    else:
                        st.warning("Không hỗ trợ preview file loại này")
                
                except Exception as e:
                    st.error(f"❌ Lỗi khi đọc file: {e}")
        else:
            st.info("Chưa có file nào trong hệ thống")

# ============= TAB 4: Statistics =============
with tab4:
    st.subheader("📊 Thống kê hệ thống")
    
    col1, col2, col3 = st.columns(3)
    
    # File statistics
    if os.path.exists(config.DATA_DIR):
        all_files = list(Path(config.DATA_DIR).rglob('*'))
        all_files = [f for f in all_files if f.is_file()]
        
        txt_count = len([f for f in all_files if f.suffix == '.txt'])
        pdf_count = len([f for f in all_files if f.suffix == '.pdf'])
        docx_count = len([f for f in all_files if f.suffix == '.docx'])
        
        total_size = sum(f.stat().st_size for f in all_files) / (1024 * 1024)  # MB
        
        with col1:
            st.metric("📄 Tổng số file", len(all_files))
        with col2:
            st.metric("💾 Tổng dung lượng", f"{total_size:.2f} MB")
        with col3:
            st.metric("📁 Thư mục", config.DATA_DIR)
        
        # File type distribution
        st.divider()
        st.subheader("Phân bổ loại file")
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("TXT", txt_count)
        with col2:
            st.metric("PDF", pdf_count)
        with col3:
            st.metric("DOCX", docx_count)
    
    # Vector store statistics
    st.divider()
    st.subheader("Vector Store Statistics")
    
    if os.path.exists(config.CHROMA_DB_DIR):
        try:
            vectorstore = Chroma(
                persist_directory=config.CHROMA_DB_DIR,
                embedding_function=embeddings,
                collection_name=config.COLLECTION_NAME
            )
            
            chunk_count = vectorstore._collection.count()
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("🧩 Số chunks", chunk_count)
            with col2:
                st.metric("📚 Collection", config.COLLECTION_NAME)
            
            # Sample documents
            st.divider()
            st.subheader("Sample Chunks")
            
            if chunk_count > 0:
                # Get sample
                sample_docs = vectorstore.similarity_search("", k=5)
                
                for idx, doc in enumerate(sample_docs[:3]):
                    with st.expander(f"Chunk {idx + 1}"):
                        st.write(doc.page_content[:300] + "...")
                        st.json(doc.metadata)
        
        except Exception as e:
            st.error(f"Lỗi khi đọc Vector Store: {e}")
    else:
        st.warning("Vector Store chưa được tạo")
```

---

## 🟢 LOW PRIORITY

### 9. Conversation Memory

**Vấn đề**: Hệ thống không nhớ context của cuộc hội thoại trước.

**File mới: `conversation_memory.py`**
```/dev/null/conversation_memory.py#L1-95
from typing import List, Dict
from langchain.memory import ConversationBufferMemory, ConversationSummaryMemory
from langchain.schema import HumanMessage, AIMessage
import config

class ConversationManager:
    """Manage conversation history and context."""
    
    def __init__(self, memory_type: str = "buffer", max_turns: int = 5):
        """
        Initialize conversation manager.
        
        Args:
            memory_type: 'buffer' or 'summary'
            max_turns: Maximum conversation turns to keep
        """
        self.memory_type = memory_type
        self.max_turns = max_turns
        self.conversations = {}  # session_id -> memory
    
    def get_memory(self, session_id: str = "default"):
        """Get or create memory for session."""
        if session_id not in self.conversations:
            if self.memory_type == "buffer":
                self.conversations[session_id] = ConversationBufferMemory(
                    memory_key="chat_history",
                    return_messages=True,
                    output_key="result"
                )
            else:
                self.conversations[session_id] = ConversationSummaryMemory(
                    memory_key="chat_history",
                    return_messages=True
                )
        
        return self.conversations[session_id]
    
    def add_exchange(self, session_id: str, question: str, answer: str):
        """Add Q&A exchange to memory."""
        memory = self.get_memory(session_id)
        memory.chat_memory.add_user_message(question)
        memory.chat_memory.add_ai_message(answer)
        
        # Trim if too long
        messages = memory.chat_memory.messages
        if len(messages) > self.max_turns * 2:
            # Keep only last max_turns exchanges
            memory.chat_memory.messages = messages[-(self.max_turns * 2):]
    
    def get_context(self, session_id: str) -> str:
        """Get conversation context as string."""
        memory = self.get_memory(session_id)
        messages = memory.chat_memory.messages
        
        if not messages:
            return ""
        
        context = "Lịch sử hội thoại:\n"
        for msg in messages:
            if isinstance(msg, HumanMessage):
                context += f"Người dùng: {msg.content}\n"
            elif isinstance(msg, AIMessage):
                context += f"AI: {msg.content}\n"
        
        return context
    
    def clear_session(self, session_id: str):
        """Clear conversation for session."""
        if session_id in self.conversations:
            del self.conversations[session_id]
    
    def get_all_sessions(self) -> List[str]:
        """Get all active session IDs."""
        return list(self.conversations.keys())
    
    def export_conversation(self, session_id: str) -> List[Dict]:
        """Export conversation as list of dicts."""
        memory = self.get_memory(session_id)
        messages = memory.chat_memory.messages
        
        exported = []
        for msg in messages:
            exported.append({
                "role": "user" if isinstance(msg, HumanMessage) else "assistant",
                "content": msg.content
            })
        
        return exported
    
    def import_conversation(self, session_id: str, messages: List[Dict]):
        """Import conversation from list of dicts."""
        memory = self.get_memory(session_id)
        memory.chat_memory.clear()
        
        for msg in messages:
            if msg["role"] == "user":
                memory.chat_memory.add_user_message(msg["content"])
            else:
                memory.chat_memory.add_ai_message(msg["content"])
```

**Cập nhật `rag_pipeline.py`** - Tích hợp conversation memory
```/dev/null/rag_with_memory.py#L1-75
from conversation_memory import ConversationManager

class RAGPipelineWithMemory(RAGPipeline):
    """RAG Pipeline with conversation memory."""
    
    def __init__(self):
        super().__init__()
        self.conversation_manager = ConversationManager(
            memory_type="buffer",
            max_turns=5
        )
    
    def create_qa_chain_with_memory(self):
        """Create QA chain with conversation memory."""
        
        template = """Sử dụng các thông tin sau đây và lịch sử hội thoại để trả lời câu hỏi. 
Nếu bạn không biết câu trả lời, hãy nói rằng bạn không biết, đừng cố tạo ra câu trả lời.

{chat_history}

Ngữ cảnh từ tài liệu: {context}

Câu hỏi hiện tại: {question}

Trả lời chi tiết:"""

        from langchain.prompts import PromptTemplate
        prompt = PromptTemplate(
            template=template,
            input_variables=["chat_history", "context", "question"]
        )
        
        from langchain.chains import RetrievalQA
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(
                search_kwargs={"k": config.TOP_K}
            ),
            chain_type_kwargs={"prompt": prompt},
            return_source_documents=True
        )
    
    def query_with_memory(self, question: str, session_id: str = "default"):
        """Query with conversation memory."""
        
        # Get conversation context
        chat_history = self.conversation_manager.get_context(session_id)
        
        # Retrieve documents
        docs = self.vectorstore.similarity_search(question, k=config.TOP_K)
        context = "\n\n".join([doc.page_content for doc in docs])
        
        # Build prompt with history
        template = """Sử dụng các thông tin sau đây và lịch sử hội thoại để trả lời câu hỏi. 
Nếu bạn không biết câu trả lời, hãy nói rằng bạn không biết, đừng cố tạo ra câu trả lời.

{chat_history}

Ngữ cảnh từ tài liệu: {context}

Câu hỏi hiện tại: {question}

Trả lời chi tiết:"""
        
        prompt = template.format(
            chat_history=chat_history,
            context=context,
            question=question
        )
        
        # Generate answer
        result = self.llm.invoke(prompt)
        
        # Add to memory
        self.conversation_manager.add_exchange(session_id, question, result)
        
        return {
            'result': result,
            'source_documents': docs,
            'chat_history': chat_history
        }
```

**Cập nhật `app.py`** - UI với conversation memory
```/dev/null/app_with_memory.py#L1-80
import streamlit as st
from rag_pipeline import RAGPipelineWithMemory
import config
import uuid

st.set_page_config(
    page_title="Vietnamese RAG System",
    page_icon="🤖",
    layout="wide"
)

# Initialize session
if 'session_id' not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if 'messages' not in st.session_state:
    st.session_state.messages = []

# Load RAG pipeline
@st.cache_resource
def load_rag_pipeline():
    rag = RAGPipelineWithMemory()
    rag.load_embeddings()
    rag.load_vectorstore()
    rag.load_llm()
    return rag

rag_pipeline = load_rag_pipeline()

st.title("🤖 Hệ thống RAG Tiếng Việt - Chat Mode")

# Sidebar
with st.sidebar:
    st.header("💬 Cuộc hội thoại")
    
    if st.button("🔄 Cuộc hội thoại mới"):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.messages = []
        rag_pipeline.conversation_manager.clear_session(st.session_state.session_id)
        st.rerun()
    
    st.divider()
    
    # Export conversation
    if st.session_state.messages:
        if st.button("💾 Export hội thoại"):
            conversation = rag_pipeline.conversation_manager.export_conversation(
                st.session_state.session_id
            )
            st.download_button(
                label="Download JSON",
                data=str(conversation),
                file_name=f"conversation_{st.session_state.session_id[:8]}.json",
                mime="application/json"
            )
    
    st.divider()
    st.info(f"Session ID: {st.session_state.session_id[:8]}...")

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # Show sources if available
        if "sources" in message and message["sources"]:
            with st.expander("📚 Nguồn tài liệu"):
                for idx, source in enumerate(message["sources"]):
                    st.write(f"**{idx+1}.** {source['filename']}")
                    st.write(source['content'][:200] + "...")

# Chat input
if prompt := st.chat_input("Đặt câu hỏi của bạn..."):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Generate response
    with st.chat_message("assistant"):
        with st.spinner("Đang suy nghĩ..."):
            result = rag_pipeline.query_with_memory(
                prompt, 
                session_id=st.session_state.session_id
            )
            
            response = result['result']
            sources = [
                {
                    'filename': doc.metadata.get('filename', 'unknown'),
                    'content': doc.page_content
                }
                for doc in result['source_documents']
            ]
            
            st.markdown(response)
            
            # Show sources
            with st.expander("📚 Nguồn tài liệu"):
                for idx, source in enumerate(sources):
                    st.write(f"**{idx+1}.** {source['filename']}")
                    st.write(source['content'][:200] + "...")
    
    # Add assistant message
    st.session_state.messages.append({
        "role": "assistant",
        "content": response,
        "sources": sources
    })
```

---

### 10. API Endpoint

**Vấn đề**: Hệ thống chỉ có UI, khó tích hợp với các ứng dụng khác.

**File mới: `api.py`** - FastAPI endpoint
```/dev/null/api.py#L1-120
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict
from rag_pipeline import RAGPipeline
import config
import uvicorn
from datetime import datetime

# Initialize FastAPI
app = FastAPI(
    title="Vietnamese RAG API",
    description="API for Vietnamese RAG System",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load RAG pipeline
rag_pipeline = None

@app.on_event("startup")
async def startup_event():
    """Load models on startup."""
    global rag_pipeline
    print("Loading RAG pipeline...")
    rag_pipeline = RAGPipeline()
    rag_pipeline.load_embeddings()
    rag_pipeline.load_vectorstore()
    rag_pipeline.load_llm()
    rag_pipeline.create_qa_chain()
    print("RAG pipeline loaded!")

# Request/Response models
class QueryRequest(BaseModel):
    question: str
    top_k: Optional[int] = None
    session_id: Optional[str] = "default"

class Source(BaseModel):
    content: str
    metadata: Dict

class QueryResponse(BaseModel):
    answer: str
    sources: List[Source]
    timestamp: str
    processing_time: float

class HealthResponse(BaseModel):
    status: str
    vectorstore_count: int
    config: Dict

# Endpoints
@app.get("/", response_model=Dict)
async def root():
    """Root endpoint."""
    return {
        "message": "Vietnamese RAG API",
        "version": "1.0.0",
        "endpoints": {
            "/health": "Health check",
            "/query": "Query the RAG system",
            "/docs": "API documentation"
        }
    }

@app.get("/health", response_model=HealthResponse)```/dev/null/api.py#L76-180
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    if rag_pipeline is None:
        raise HTTPException(status_code=503, detail="RAG pipeline not initialized")
    
    try:
        doc_count = rag_pipeline.vectorstore._collection.count()
        
        return HealthResponse(
            status="healthy",
            vectorstore_count=doc_count,
            config={
                "embedding_model": config.EMBEDDING_MODEL,
                "llm_model": config.LLM_MODEL,
                "top_k": config.TOP_K,
                "device": config.DEVICE
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """Query the RAG system."""
    if rag_pipeline is None:
        raise HTTPException(status_code=503, detail="RAG pipeline not initialized")
    
    if not request.question or len(request.question.strip()) == 0:
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    try:
        import time
        start_time = time.time()
        
        # Query the pipeline
        result = rag_pipeline.query(request.question)
        
        processing_time = time.time() - start_time
        
        # Format sources
        sources = [
            Source(
                content=doc.page_content,
                metadata=doc.metadata
            )
            for doc in result['source_documents']
        ]
        
        return QueryResponse(
            answer=result['result'],
            sources=sources,
            timestamp=datetime.now().isoformat(),
            processing_time=processing_time
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/stats")
async def get_stats():
    """Get system statistics."""
    if rag_pipeline is None:
        raise HTTPException(status_code=503, detail="RAG pipeline not initialized")
    
    try:
        import os
        from pathlib import Path
        
        # Count files in data directory
        file_count = 0
        if os.path.exists(config.DATA_DIR):
            files = list(Path(config.DATA_DIR).rglob('*'))
            file_count = len([f for f in files if f.is_file()])
        
        # Count chunks in vectorstore
        chunk_count = rag_pipeline.vectorstore._collection.count()
        
        return {
            "total_files": file_count,
            "total_chunks": chunk_count,
            "data_directory": config.DATA_DIR,
            "vectorstore_directory": config.CHROMA_DB_DIR,
            "models": {
                "embedding": config.EMBEDDING_MODEL,
                "llm": config.LLM_MODEL
            }
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ingest")
async def trigger_ingest(background_tasks: BackgroundTasks):
    """Trigger document ingestion in background."""
    
    def run_ingest():
        from ingest import ingest_documents
        ingest_documents()
    
    background_tasks.add_task(run_ingest)
    
    return {
        "message": "Ingestion started in background",
        "status": "processing"
    }

if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        reload=False  # Set to True for development
    )
```

**Cập nhật `requirements.txt`**
```/dev/null/requirements_api.txt#L1-5
# Add these to existing requirements.txt
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6
```

**File mới: `run_api.sh`** - Script để chạy API
```/dev/null/run_api.sh#L1-10
#!/bin/bash

echo "Starting Vietnamese RAG API..."
echo "API will be available at: http://localhost:8000"
echo "API docs available at: http://localhost:8000/docs"
echo ""

python api.py
```

**Example API Usage - `test_api.py`**
```/dev/null/test_api.py#L1-50
import requests
import json

BASE_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint."""
    print("Testing /health endpoint...")
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))
    print()

def test_query(question: str):
    """Test query endpoint."""
    print(f"Testing /query endpoint with question: {question}")
    
    payload = {
        "question": question,
        "top_k": 3
    }
    
    response = requests.post(f"{BASE_URL}/query", json=payload)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"\nAnswer: {result['answer']}")
        print(f"\nProcessing time: {result['processing_time']:.2f}s")
        print(f"\nSources ({len(result['sources'])}):")
        for idx, source in enumerate(result['sources']):
            print(f"\n{idx+1}. {source['metadata'].get('filename', 'unknown')}")
            print(f"   {source['content'][:100]}...")
    else:
        print(f"Error: {response.text}")
    print()

def test_stats():
    """Test stats endpoint."""
    print("Testing /stats endpoint...")
    response = requests.get(f"{BASE_URL}/stats")
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))
    print()

if __name__ == "__main__":
    test_health()
    test_stats()
    test_query("Tài liệu này nói về gì?")
```

---

### 11. Advanced Analytics Dashboard

**File mới: `pages/2_📊_Analytics.py`**
```/dev/null/pages/2_📊_Analytics.py#L1-180
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
import json
from datetime import datetime, timedelta
import config

st.set_page_config(
    page_title="Analytics Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Analytics Dashboard")

# Load query history
HISTORY_FILE = Path("query_history.json")

def load_history():
    """Load query history."""
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

history = load_history()

if not history:
    st.info("Chưa có dữ liệu lịch sử. Hãy thử đặt một vài câu hỏi trước!")
    st.stop()

# Convert to DataFrame
df = pd.DataFrame(history)
df['timestamp'] = pd.to_datetime(df['timestamp'])
df['date'] = df['timestamp'].dt.date
df['hour'] = df['timestamp'].dt.hour
df['query_length'] = df['query'].str.len()

# ============= OVERVIEW METRICS =============
st.header("📈 Tổng quan")

col1, col2, col3, col4 = st.columns(4)

with col1:
    total_queries = len(df)
    st.metric("Tổng số truy vấn", total_queries)

with col2:
    avg_response_time = df['response_time'].mean()
    st.metric("Thời gian TB", f"{avg_response_time:.2f}s")

with col3:
    unique_days = df['date'].nunique()
    st.metric("Số ngày hoạt động", unique_days)

with col4:
    avg_sources = df['num_sources'].mean()
    st.metric("Nguồn TB/truy vấn", f"{avg_sources:.1f}")

# ============= CHARTS =============
st.divider()

# Queries over time
st.subheader("📅 Truy vấn theo thời gian")

queries_by_date = df.groupby('date').size().reset_index(name='count')
fig_timeline = px.line(
    queries_by_date,
    x='date',
    y='count',
    title='Số lượng truy vấn theo ngày',
    markers=True
)
fig_timeline.update_layout(
    xaxis_title="Ngày",
    yaxis_title="Số truy vấn",
    hovermode='x unified'
)
st.plotly_chart(fig_timeline, use_container_width=True)

# Two columns for next charts
col1, col2 = st.columns(2)

with col1:
    # Queries by hour
    st.subheader("🕐 Truy vấn theo giờ")
    queries_by_hour = df.groupby('hour').size().reset_index(name='count')
    
    fig_hour = px.bar(
        queries_by_hour,
        x='hour',
        y='count',
        title='Phân bổ theo giờ trong ngày'
    )
    fig_hour.update_layout(
        xaxis_title="Giờ",
        yaxis_title="Số truy vấn"
    )
    st.plotly_chart(fig_hour, use_container_width=True)

with col2:
    # Response time distribution
    st.subheader("⏱️ Phân bổ thời gian phản hồi")
    
    fig_response = px.histogram(
        df,
        x='response_time',
        nbins=20,
        title='Phân bổ thời gian xử lý'
    )
    fig_response.update_layout(
        xaxis_title="Thời gian (giây)",
        yaxis_title="Tần suất"
    )
    st.plotly_chart(fig_response, use_container_width=True)

# Query length analysis
st.divider()
st.subheader("📏 Phân tích độ dài câu hỏi")

col1, col2 = st.columns(2)

with col1:
    fig_length = px.histogram(
        df,
        x='query_length',
        nbins=20,
        title='Phân bổ độ dài câu hỏi'
    )
    fig_length.update_layout(
        xaxis_title="Số ký tự",
        yaxis_title="Tần suất"
    )
    st.plotly_chart(fig_length, use_container_width=True)

with col2:
    # Correlation between query length and response time
    fig_corr = px.scatter(
        df,
        x='query_length',
        y='response_time',
        title='Độ dài câu hỏi vs Thời gian xử lý',
        trendline="ols"
    )
    fig_corr.update_layout(
        xaxis_title="Độ dài câu hỏi (ký tự)",
        yaxis_title="Thời gian xử lý (giây)"
    )
    st.plotly_chart(fig_corr, use_container_width=True)

# Word frequency analysis
st.divider()
st.subheader("🔤 Từ khóa phổ biến")

from collections import Counter
import re

# Extract all words
all_words = []
for query in df['query']:
    # Simple tokenization (better to use Vietnamese tokenizer)
    words = re.findall(r'\w+', query.lower())
    all_words.extend(words)

# Count words
word_counts = Counter(all_words)

# Filter common Vietnamese stop words
stop_words = {'là', 'của', 'và', 'có', 'được', 'trong', 'cho', 'về', 'này', 'đã', 'với', 'từ'}
filtered_words = {word: count for word, count in word_counts.items() 
                  if word not in stop_words and len(word) > 2}

# Get top 20
top_words = sorted(filtered_words.items(), key=lambda x: x[1], reverse=True)[:20]

if top_words:
    words_df = pd.DataFrame(top_words, columns=['Từ', 'Tần suất'])
    
    fig_words = px.bar(
        words_df,
        x='Tần suất',
        y='Từ',
        orientation='h',
        title='Top 20 từ xuất hiện nhiều nhất'
    )
    fig_words.update_layout(yaxis={'categoryorder':'total ascending'})
    st.plotly_chart(fig_words, use_container_width=True)

# Recent queries table
st.divider()
st.subheader("🕐 Truy vấn gần đây")

recent_df = df.nlargest(10, 'timestamp')[['timestamp', 'query', 'response_time', 'num_sources']]
recent_df['timestamp'] = recent_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
recent_df.columns = ['Thời gian', 'Câu hỏi', 'Thời gian xử lý (s)', 'Số nguồn']

st.dataframe(recent_df, use_container_width=True, hide_index=True)

# Export data
st.divider()
st.subheader("💾 Export dữ liệu")

col1, col2, col3 = st.columns(3)

with col1:
    if st.button("📥 Download CSV"):
        csv = df.to_csv(index=False)
        st.download_button(
            label="Download",
            data=csv,
            file_name=f"query_analytics_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv"
        )

with col2:
    if st.button("📥 Download JSON"):
        json_data = df.to_json(orient='records', date_format='iso')
        st.download_button(
            label="Download",
            data=json_data,
            file_name=f"query_analytics_{datetime.now().strftime('%Y%m%d')}.json",
            mime="application/json"
        )

with col3:
    if st.button("🗑️ Xóa dữ liệu"):
        if st.checkbox("⚠️ Xác nhận xóa tất cả analytics"):
            HISTORY_FILE.unlink()
            st.success("Đã xóa dữ liệu!")
            st.rerun()
```

---

### 12. Document Deduplication

**File mới: `deduplication.py`**
```/dev/null/deduplication.py#L1-85
import hashlib
from typing import List, Set, Tuple
from langchain.schema import Document
from collections import defaultdict

class DocumentDeduplicator:
    """Remove duplicate documents and chunks."""
    
    def __init__(self, similarity_threshold: float = 0.95):
        self.similarity_threshold = similarity_threshold
        self.seen_hashes: Set[str] = set()
    
    def get_content_hash(self, content: str) -> str:
        """Generate hash for content."""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def deduplicate_exact(self, documents: List[Document]) -> Tuple[List[Document], int]:
        """
        Remove exact duplicates based on content hash.
        
        Returns:
            Tuple of (unique_documents, num_duplicates_removed)
        """
        unique_docs = []
        seen_hashes = set()
        duplicates = 0
        
        for doc in documents:
            content_hash = self.get_content_hash(doc.page_content)
            
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                # Add hash to metadata
                doc.metadata['content_hash'] = content_hash
                unique_docs.append(doc)
            else:
                duplicates += 1
        
        return unique_docs, duplicates
    
    def deduplicate_fuzzy(self, documents: List[Document]) -> Tuple[List[Document], int]:
        """
        Remove near-duplicates using MinHash LSH.
        
        This is more complex and requires additional libraries.
        """
        try:
            from datasketch import MinHash, MinHashLSH
        except ImportError:
            print("Warning: datasketch not installed. Falling back to exact deduplication.")
            return self.deduplicate_exact(documents)
        
        # Create LSH index
        lsh = MinHashLSH(threshold=self.similarity_threshold, num_perm=128)
        
        unique_docs = []
        minhashes = {}
        duplicates = 0
        
        for idx, doc in enumerate(documents):
            # Create MinHash
            m = MinHash(num_perm=128)
            for word in doc.page_content.split():
                m.update(word.encode('utf-8'))
            
            # Check for duplicates
            result = lsh.query(m)
            
            if not result:
                # No duplicates found
                lsh.insert(f"doc_{idx}", m)
                minhashes[f"doc_{idx}"] = m
                unique_docs.append(doc)
            else:
                duplicates += 1
        
        return unique_docs, duplicates
    
    def get_statistics(self, documents: List[Document]) -> dict:
        """Get deduplication statistics."""
        content_lengths = [len(doc.page_content) for doc in documents]
        
        return {
            'total_documents': len(documents),
            'avg_length': sum(content_lengths) / len(content_lengths) if content_lengths else 0,
            'min```/dev/null/deduplication.py#L79-115
    def get_statistics(self, documents: List[Document]) -> dict:
        """Get deduplication statistics."""
        content_lengths = [len(doc.page_content) for doc in documents]
        
        return {
            'total_documents': len(documents),
            'avg_length': sum(content_lengths) / len(content_lengths) if content_lengths else 0,
            'min_length': min(content_lengths) if content_lengths else 0,
            'max_length': max(content_lengths) if content_lengths else 0,
            'unique_sources': len(set(doc.metadata.get('source', '') for doc in documents))
        }
    
    def group_by_source(self, documents: List[Document]) -> dict:
        """Group documents by source file."""
        grouped = defaultdict(list)
        
        for doc in documents:
            source = doc.metadata.get('source', 'unknown')
            grouped[source].append(doc)
        
        return dict(grouped)

# Helper function to integrate with ingest pipeline
def deduplicate_documents(documents: List[Document], method: str = 'exact') -> List[Document]:
    """
    Deduplicate documents.
    
    Args:
        documents: List of documents to deduplicate
        method: 'exact' or 'fuzzy'
    
    Returns:
        List of unique documents
    """
    deduplicator = DocumentDeduplicator()
    
    if method == 'exact':
        unique_docs, num_dups = deduplicator.deduplicate_exact(documents)
    else:
        unique_docs, num_dups = deduplicator.deduplicate_fuzzy(documents)
    
    print(f"Removed {num_dups} duplicate documents")
    print(f"Remaining: {len(unique_docs)} unique documents")
    
    return unique_docs
```

**Cập nhật `ingest.py`** - Tích hợp deduplication
```/dev/null/ingest_with_dedup.py#L1-35
from deduplication import deduplicate_documents
from logger import ingest_logger

def ingest_documents():
    """Main ingestion pipeline with deduplication."""
    
    ingest_logger.info("Starting document ingestion...")
    
    # Step 1: Load documents
    ingest_logger.info("Loading documents...")
    documents = load_documents(config.DATA_DIR)
    ingest_logger.info(f"Loaded {len(documents)} documents")
    
    # Step 2: Enhance metadata
    ingest_logger.info("Enhancing metadata...")
    documents = enhance_document_metadata(documents, config.DATA_DIR)
    
    # Step 3: Split documents
    ingest_logger.info("Splitting documents into chunks...")
    chunks = split_documents(documents)
    ingest_logger.info(f"Created {len(chunks)} chunks")
    
    # Step 4: Deduplicate chunks
    ingest_logger.info("Deduplicating chunks...")
    chunks = deduplicate_documents(chunks, method='exact')
    ingest_logger.info(f"After deduplication: {len(chunks)} unique chunks")
    
    # Step 5: Create embeddings
    ingest_logger.info("Creating embeddings...")
    embeddings = create_embeddings()
    
    # Step 6: Create vector store
    ingest_logger.info("Creating vector store...")
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=config.CHROMA_DB_DIR,
        collection_name=config.COLLECTION_NAME
    )
    
    ingest_logger.info(f"Ingestion complete! Vector store saved to {config.CHROMA_DB_DIR}")
    return vectorstore
```

---

### 13. Batch Processing & Progress Tracking

**File mới: `batch_processor.py`**
```/dev/null/batch_processor.py#L1-120
from typing import List, Callable, Any
from tqdm import tqdm
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from logger import ingest_logger

class BatchProcessor:
    """Process items in batches with progress tracking."""
    
    def __init__(self, batch_size: int = 32, num_workers: int = 1):
        self.batch_size = batch_size
        self.num_workers = num_workers
    
    def process_sequential(
        self,
        items: List[Any],
        process_fn: Callable,
        desc: str = "Processing"
    ) -> List[Any]:
        """Process items sequentially with progress bar."""
        results = []
        
        for item in tqdm(items, desc=desc):
            try:
                result = process_fn(item)
                results.append(result)
            except Exception as e:
                ingest_logger.error(f"Error processing item: {e}")
                continue
        
        return results
    
    def process_parallel(
        self,
        items: List[Any],
        process_fn: Callable,
        desc: str = "Processing"
    ) -> List[Any]:
        """Process items in parallel with progress bar."""
        results = []
        
        with ThreadPoolExecutor(max_workers=self.num_workers) as executor:
            # Submit all tasks
            future_to_item = {
                executor.submit(process_fn, item): item 
                for item in items
            }
            
            # Process with progress bar
            for future in tqdm(
                as_completed(future_to_item),
                total=len(items),
                desc=desc
            ):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    item = future_to_item[future]
                    ingest_logger.error(f"Error processing item {item}: {e}")
        
        return results
    
    def process_in_batches(
        self,
        items: List[Any],
        batch_process_fn: Callable,
        desc: str = "Processing batches"
    ) -> List[Any]:
        """Process items in batches."""
        results = []
        
        # Create batches
        batches = [
            items[i:i + self.batch_size]
            for i in range(0, len(items), self.batch_size)
        ]
        
        ingest_logger.info(f"Processing {len(items)} items in {len(batches)} batches")
        
        for batch_idx, batch in enumerate(tqdm(batches, desc=desc)):
            try:
                batch_results = batch_process_fn(batch)
                results.extend(batch_results)
                
                ingest_logger.debug(
                    f"Batch {batch_idx + 1}/{len(batches)}: "
                    f"Processed {len(batch)} items"
                )
            except Exception as e:
                ingest_logger.error(f"Error processing batch {batch_idx}: {e}")
                continue
        
        return results

class ProgressTracker:
    """Track progress of long-running operations."""
    
    def __init__(self, total_steps: int):
        self.total_steps = total_steps
        self.current_step = 0
        self.step_times = []
        self.start_time = time.time()
    
    def update(self, step_name: str = ""):
        """Update progress."""
        self.current_step += 1
        elapsed = time.time() - self.start_time
        self.step_times.append(elapsed)
        
        # Calculate ETA
        if self.current_step > 0:
            avg_time_per_step = elapsed / self.current_step
            remaining_steps = self.total_steps - self.current_step
            eta = avg_time_per_step * remaining_steps
            
            ingest_logger.info(
                f"Step {self.current_step}/{self.total_steps}: {step_name} "
                f"(Elapsed: {elapsed:.2f}s, ETA: {eta:.2f}s)"
            )
    
    def complete(self):
        """Mark as complete."""
        total_time = time.time() - self.start_time
        ingest_logger.info(f"Completed in {total_time:.2f}s")
        
        return {
            'total_time': total_time,
            'steps': self.current_step,
            'avg_time_per_step': total_time / self.current_step if self.current_step > 0 else 0
        }
```

**Cập nhật `ingest.py`** - Sử dụng batch processing
```/dev/null/ingest_with_batch.py#L1-50
from batch_processor import BatchProcessor, ProgressTracker
from logger import ingest_logger

def ingest_documents_with_progress():
    """Main ingestion pipeline with progress tracking."""
    
    tracker = ProgressTracker(total_steps=6)
    
    # Step 1: Load documents
    tracker.update("Loading documents")
    documents = load_documents(config.DATA_DIR)
    ingest_logger.info(f"Loaded {len(documents)} documents")
    
    # Step 2: Enhance metadata
    tracker.update("Enhancing metadata")
    documents = enhance_document_metadata(documents, config.DATA_DIR)
    
    # Step 3: Split documents
    tracker.update("Splitting documents")
    chunks = split_documents(documents)
    ingest_logger.info(f"Created {len(chunks)} chunks")
    
    # Step 4: Deduplicate
    tracker.update("Deduplicating chunks")
    chunks = deduplicate_documents(chunks, method='exact')
    ingest_logger.info(f"After deduplication: {len(chunks)} unique chunks")
    
    # Step 5: Create embeddings with batch processing
    tracker.update("Creating embeddings")
    embeddings = create_embeddings()
    
    # Process embeddings in batches for better memory management
    processor = BatchProcessor(batch_size=100)
    
    def embed_batch(batch_chunks):
        """Embed a batch of chunks."""
        texts = [chunk.page_content for chunk in batch_chunks]
        _ = embeddings.embed_documents(texts)  # Pre-compute embeddings
        return batch_chunks
    
    chunks = processor.process_in_batches(
        chunks,
        embed_batch,
        desc="Computing embeddings"
    )
    
    # Step 6: Create vector store
    tracker.update("Creating vector store")
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=config.CHROMA_DB_DIR,
        collection_name=config.COLLECTION_NAME
    )
    
    stats = tracker.complete()
    ingest_logger.info(f"Ingestion stats: {stats}")
    
    return vectorstore
```

---

### 14. Enhanced Configuration Management

**File mới: `config_manager.py`**
```/dev/null/config_manager.py#L1-100
import os
import yaml
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv, set_key

class ConfigManager:
    """Advanced configuration management."""
    
    def __init__(self, config_file: str = "config.yaml", env_file: str = ".env"):
        self.config_file = Path(config_file)
        self.env_file = Path(env_file)
        self.config = {}
        
        # Load configuration
        self._load_config()
        self._load_env()
    
    def _load_config(self):
        """Load from YAML config file."""
        if self.config_file.exists():
            with open(self.config_file, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f) or {}
    
    def _load_env(self):
        """Load from .env file."""
        if self.env_file.exists():
            load_dotenv(self.env_file)
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value.
        Priority: Environment variable > YAML config > Default
        """
        # Check environment variable first
        env_value = os.getenv(key.upper())
        if env_value is not None:
            return self._parse_value(env_value)
        
        # Check YAML config
        if key in self.config:
            return self.config[key]
        
        return default
    
    def set(self, key: str, value: Any, persist: bool = True):
        """Set configuration value."""
        self.config[key] = value
        
        if persist:
            self._save_config()
            
            # Also save to .env
            if self.env_file.exists():
                set_key(self.env_file, key.upper(), str(value))
    
    def _save_config(self):
        """Save configuration to YAML file."""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            yaml.dump(self.config, f, default_flow_style=False, allow_unicode=True)
    
    def _parse_value(self, value: str) -> Any:
        """Parse string value to appropriate type."""
        # Boolean
        if value.lower() in ('true', 'yes', '1'):
            return True
        if value.lower() in ('false', 'no', '0'):
            return False
        
        # Integer
        try:
            return int(value)
        except ValueError:
            pass
        
        # Float
        try:
            return float(value)
        except ValueError:
            pass
        
        # String
        return value
    
    def export_config(self) -> Dict[str, Any]:
        """Export current configuration."""
        return self.config.copy()
    
    def import_config(self, config_dict: Dict[str, Any]):
        """Import configuration from dictionary."""
        self.config.update(config_dict)
        self._save_config()
    
    def reset_to_defaults(self):
        """Reset to default configuration."""
        defaults = {
            'EMBEDDING_MODEL': 'VoVanPhuc/sup-SimCSE-VietNamese-phobert-base',
            'LLM_MODEL': 'Viet-Mistral/Vistral-7B-Chat',
            'TOP_K': 3,
            'TEMPERATURE': 0.7,
            'MAX_NEW_TOKENS': 512,
            'CHUNK_SIZE': 500,
            'CHUNK_OVERLAP': 50,
            'DEVICE': 'cpu'
        }
        
        self.config = defaults
        self._save_config()

# Global config manager instance
config_manager = ConfigManager()
```

**File mới: `config.yaml`** - YAML config file
```/dev/null/config.yaml#L1-40
# Model Configuration
models:
  embedding:
    name: VoVanPhuc/sup-SimCSE-VietNamese-phobert-base
    device: cpu
    normalize: true
  
  llm:
    name: Viet-Mistral/Vistral-7B-Chat
    device: cpu
    max_new_tokens: 512
    temperature: 0.7
    top_p: 0.9

# Storage Configuration
storage:
  data_dir: ./data
  chroma_db_dir: ./chroma_db
  cache_dir: ./models_cache
  collection_name: vietnamese_docs

# Retrieval Configuration
retrieval:
  top_k: 3
  similarity_threshold: 0.7
  use_reranker: true
  reranker_model: cross-encoder/ms-marco-MiniLM-L-12-v2
  hybrid_search:
    enabled: true
    bm25_weight: 0.3
    semantic_weight: 0.7

# Processing Configuration
processing:
  chunk_size: 500
  chunk_overlap: 50
  batch_size: 32
  num_workers: 4
  deduplication: true

# Logging Configuration
logging:
  level: INFO
  log_dir: ./logs
```

---

## 📝 Tổng kết đề xuất cải thiện

### ✅ Đã đề xuất cải thiện:

1. **Error Handling & Logging** ✓
2. **Progress Tracking** ✓
3. **Enhanced Metadata** ✓
4. **Query History** ✓
5. **Hybrid Search** ✓
6. **Response Streaming** ✓
7. **Reranker Integration** ✓
8. **Document Manager UI** ✓
9. **Conversation Memory** ✓
10. **API Endpoint** ✓
11. **Analytics Dashboard** ✓
12. **Deduplication** ✓
13. **Batch Processing** ✓
14. **Config Management** ✓

---

## 🚀 Roadmap triển khai

### Phase 1 (Tuần 1-2): Nền tảng
- ✅ Error handling & logging
- ✅ Progress tracking
- ✅ Enhanced metadata
- ✅ Config management

### Phase 2 (Tuần 3-4): UI/UX
- ✅ Document manager
- ✅ Analytics dashboard
- ✅ Query history
- ✅ Improved main UI

### Phase 3 (Tuần 5-6): Performance
- ✅ Hybrid search
- ✅ Reranker
- ✅ Batch processing
- ✅ Deduplication

### Phase 4 (Tuần 7-8): Advanced Features
- ✅ Conversation memory
- ✅ Response streaming
- ✅ API endpoint
- ✅ Multi-session support

---

## 📦 File structure sau khi cải thiện

```/dev/null/final_structure.txt#L1-50
rag_vi_cpu_full/
├── app.py                          # Main Streamlit app (improved)
├── ingest.py                       # Document ingestion (improved)
├── rag_pipeline.py                 # RAG logic (improved)
├── config.py                       # Configuration
├── config.yaml                     # YAML configuration
├── api.py                          # FastAPI endpoint
│
├── logger.py                       # Logging setup
├── query_history.py                # Query history management
├── conversation_memory.py          # Conversation memory
├── hybrid_retriever.py             # Hybrid search
├── reranker.py                     # Document reranking
├── deduplication.py                # Deduplication logic
├── batch_processor.py              # Batch processing
├── config_manager.py               # Advanced config management
│
├── pages/                          # Streamlit multi-page
│   ├── 1_📚_Document_Manager.py
│   └── 2_📊_Analytics.py
│
├── data/                           # Source documents
├── chroma_db/                      # Vector database
├── models_cache/                   # Cached models
├── logs/                           # Log files
│
├── requirements.txt
├── .env
├── README.md
└── run_api.sh
```

---

Bạn muốn tôi làm rõ hoặc mở rộng phần nào không? Hoặc bạn muốn tôi code chitiết một tính năng cụ thể nào không?

---

## 💡 Thêm một số cải tiến bổ sung

### 15. Caching Layer để tăng tốc

**File mới: `cache_manager.py`**
```/dev/null/cache_manager.py#L1-120
import hashlib
import pickle
from pathlib import Path
from typing import Any, Optional, Dict
import time
from functools import wraps
from logger import rag_logger

class CacheManager:
    """Manage caching for queries and embeddings."""
    
    def __init__(self, cache_dir: str = "./cache", ttl: int = 3600):
        """
        Initialize cache manager.
        
        Args:
            cache_dir: Directory to store cache files
            ttl: Time to live in seconds (default 1 hour)
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.ttl = ttl
        
        # In-memory cache for frequently accessed items
        self.memory_cache: Dict[str, tuple] = {}  # key -> (value, timestamp)
    
    def _get_cache_key(self, data: str) -> str:
        """Generate cache key from data."""
        return hashlib.sha256(data.encode()).hexdigest()
    
    def _get_cache_path(self, key: str) -> Path:
        """Get cache file path."""
        return self.cache_dir / f"{key}.pkl"
    
    def _is_expired(self, timestamp: float) -> bool:
        """Check if cache entry is expired."""
        return (time.time() - timestamp) > self.ttl
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        cache_key = self._get_cache_key(key)
        
        # Check memory cache first
        if cache_key in self.memory_cache:
            value, timestamp = self.memory_cache[cache_key]
            if not self._is_expired(timestamp):
                rag_logger.debug(f"Cache HIT (memory): {key[:50]}...")
                return value
            else:
                # Remove expired entry
                del self.memory_cache[cache_key]
        
        # Check disk cache
        cache_path = self._get_cache_path(cache_key)
        if cache_path.exists():
            try:
                with open(cache_path, 'rb') as f:
                    value, timestamp = pickle.load(f)
                
                if not self._is_expired(timestamp):
                    rag_logger.debug(f"Cache HIT (disk): {key[:50]}...")
                    # Promote to memory cache
                    self.memory_cache[cache_key] = (value, timestamp)
                    return value
                else:
                    # Remove expired file
                    cache_path.unlink()
            except Exception as e:
                rag_logger.warning(f"Error reading cache: {e}")
        
        rag_logger.debug(f"Cache MISS: {key[:50]}...")
        return None
    
    def set(self, key: str, value: Any):
        """Set value in cache."""
        cache_key = self._get_cache_key(key)
        timestamp = time.time()
        
        # Save to memory cache
        self.memory_cache[cache_key] = (value, timestamp)
        
        # Save to disk cache
        cache_path = self._get_cache_path(cache_key)
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump((value, timestamp), f)
            rag_logger.debug(f"Cached: {key[:50]}...")
        except Exception as e:
            rag_logger.warning(f"Error writing cache: {e}")
    
    def clear(self):
        """Clear all cache."""
        # Clear memory cache
        self.memory_cache.clear()
        
        # Clear disk cache
        for cache_file in self.cache_dir.glob("*.pkl"):
            cache_file.unlink()
        
        rag_logger.info("Cache cleared")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        disk_files = list(self.cache_dir.glob("*.pkl"))
        total_size = sum(f.stat().st_size for f in disk_files)
        
        return {
            'memory_entries': len(self.memory_cache),
            'disk_entries': len(disk_files),
            'total_size_mb': total_size / (1024 * 1024),
            'cache_dir': str(self.cache_dir)
        }

# Decorator for caching function results
def cached(cache_manager: CacheManager, key_fn=None):
    """
    Decorator to cache function results.
    
    Args:
        cache_manager: CacheManager instance
        key_fn: Function to generate cache key from args
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            if key_fn:
                cache_key = key_fn(*args, **kwargs)
            else:
                # Default: use function name + args as key
                cache_key = f"{func.__name__}:{str(args)}:{str(kwargs)}"
            
            # Try to get from cache
            cached_result = cache_manager.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Execute function
            result = func(*args, **kwargs)
            
            # Save to cache
            cache_manager.set(cache_key, result)
            
            return result
        
        return wrapper
    return decorator

# Global cache manager instance
query_cache = CacheManager(cache_dir="./cache/queries", ttl=3600)
embedding_cache = CacheManager(cache_dir="./cache/embeddings", ttl=86400)  # 24 hours
```

**Cập nhật `rag_pipeline.py`** - Sử dụng cache
```/dev/null/rag_with_cache.py#L1-60
from cache_manager import query_cache, embedding_cache, cached
import time

class RAGPipelineWithCache(RAGPipeline):
    """RAG Pipeline with caching support."""
    
    def __init__(self):
        super().__init__()
        self.query_cache = query_cache
    
    def query(self, question: str):
        """Query with caching."""
        
        # Try to get from cache
        cached_result = self.query_cache.get(question)
        if cached_result is not None:
            return cached_result
        
        # Execute query
        start_time = time.time()
        result = super().query(question)
        
        # Cache successful results
        if result and 'result' in result:
            self.query_cache.set(question, result)
        
        return result
    
    def similarity_search_cached(self, query: str, k: int = 3):
        """Similarity search with caching."""
        cache_key = f"{query}:k={k}"
        
        # Try cache
        cached_docs = embedding_cache.get(cache_key)
        if cached_docs is not None:
            return cached_docs
        
        # Execute search
        docs = self.vectorstore.similarity_search(query, k=k)
        
        # Cache results
        embedding_cache.set(cache_key, docs)
        
        return docs
    
    def clear_cache(self):
        """Clear all caches."""
        self.query_cache.clear()
        embedding_cache.clear()
    
    def get_cache_stats(self):
        """Get cache statistics."""
        return {
            'query_cache': self.query_cache.get_stats(),
            'embedding_cache': embedding_cache.get_stats()
        }
```

---

### 16. Evaluation & Testing Framework

**File mới: `evaluation.py`**
```/dev/null/evaluation.py#L1-180
from typing import List, Dict, Tuple
import pandas as pd
from pathlib import Path
import json
from datetime import datetime
from rag_pipeline import RAGPipeline
import time

class RAGEvaluator:
    """Evaluate RAG system performance."""
    
    def __init__(self, rag_pipeline: RAGPipeline):
        self.rag_pipeline = rag_pipeline
        self.results = []
    
    def evaluate_retrieval(
        self, 
        test_queries: List[Dict[str, any]]
    ) -> Dict[str, float]:
        """
        Evaluate retrieval quality.
        
        test_queries format:
        [
            {
                'query': 'question text',
                'relevant_docs': ['doc1.txt', 'doc2.txt'],  # Ground truth
                'expected_answer': 'optional expected answer'
            }
        ]
        """
        results = {
            'precision': [],
            'recall': [],
            'mrr': [],  # Mean Reciprocal Rank
            'response_times': []
        }
        
        for test in test_queries:
            query = test['query']
            relevant_docs = set(test['relevant_docs'])
            
            start_time = time.time()
            
            # Get retrieved documents
            retrieved = self.rag_pipeline.vectorstore.similarity_search(query, k=5)
            
            response_time = time.time() - start_time
            results['response_times'].append(response_time)
            
            # Get retrieved doc names
            retrieved_docs = set([
                doc.metadata.get('filename', '') 
                for doc in retrieved
            ])
            
            # Calculate metrics
            if len(retrieved_docs) > 0:
                # Precision: What percentage of retrieved docs are relevant
                precision = len(relevant_docs & retrieved_docs) / len(retrieved_docs)
                results['precision'].append(precision)
                
                # Recall: What percentage of relevant docs were retrieved
                if len(relevant_docs) > 0:
                    recall = len(relevant_docs & retrieved_docs) / len(relevant_docs)
                    results['recall'].append(recall)
                
                # MRR: Position of first relevant document
                for idx, doc in enumerate(retrieved):
                    if doc.metadata.get('filename', '') in relevant_docs:
                        results['mrr'].append(1.0 / (idx + 1))
                        break
        
        # Calculate averages
        metrics = {
            'avg_precision': sum(results['precision']) / len(results['precision']) if results['precision'] else 0,
            'avg_recall': sum(results['recall']) / len(results['recall']) if results['recall'] else 0,
            'avg_mrr': sum(results['mrr']) / len(results['mrr']) if results['mrr'] else 0,
            'avg_response_time': sum(results['response_times']) / len(results['response_times'])
        }
        
        return metrics
    
    def evaluate_answer_quality(
        self,
        test_queries: List[Dict[str, str]]
    ) -> Dict[str, float]:
        """
        Evaluate answer quality.
        
        Note: This requires manual evaluation or using LLM-as-judge
        """
        results = []
        
        for test in test_queries:
            query = test['query']
            expected = test.get('expected_answer', '')
            
            # Get answer
            result = self.rag_pipeline.query(query)
            answer = result['result']
            
            # Simple metrics (can be enhanced)
            result_data = {
                'query': query,
                'answer': answer,
                'expected': expected,
                'answer_length': len(answer),
                'num_sources': len(result['source_documents'])
            }
            
            results.append(result_data)
        
        # Save for manual review
        df = pd.DataFrame(results)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = f"evaluation_results_{timestamp}.csv"
        df.to_csv(output_file, index=False)
        
        return {
            'total_queries': len(results),
            'avg_answer_length': df['answer_length'].mean(),
            'avg_sources_used': df['num_sources'].mean(),
            'results_file': output_file
        }
    
    def benchmark_performance(
        self,
        queries: List[str],
        iterations: int = 3
    ) -> Dict[str, any]:
        """Benchmark system performance."""
        times = {
            'retrieval': [],
            'generation': [],
            'total': []
        }
        
        for query in queries:
            for _ in range(iterations):
                # Measure retrieval time
                start = time.time()
                docs = self.rag_pipeline.vectorstore.similarity_search(query, k=3)
                retrieval_time = time.time() - start
                times['retrieval'].append(retrieval_time)
                
                # Measure total time
                start = time.time()
                result = self.rag_pipeline.query(query)
                total_time = time.time() - start
                times['total'].append(total_time)
                
                # Generation time = total - retrieval
                generation_time = total_time - retrieval_time
                times['generation'].append(generation_time)
        
        return {
            'avg_retrieval_time': sum(times['retrieval']) / len(times['retrieval']),
            'avg_generation_time': sum(times['generation']) / len(times['generation']),
            'avg_total_time': sum(times['total']) / len(times['total']),
            'min_total_time': min(times['total']),
            'max_total_time': max(times['total']),
            'iterations_per_query': iterations,
            'total_queries': len(queries)
        }
    
    def generate_report(self, output_dir: str = "./evaluation_reports"):
        """Generate comprehensive evaluation report."""
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        report_file = output_path / f"evaluation_report_{timestamp}.json"
        
        # Example test queries (should be loaded from file)
        test_queries = [
            {
                'query': 'Tài liệu này nói về gì?',
                'relevant_docs': ['doc1.txt'],
                'expected_answer': ''
            }
        ]
        
        report = {
            'timestamp': timestamp,
            'retrieval_metrics': self.evaluate_retrieval(test_queries),
            'performance_benchmark': self.benchmark_performance(
                [q['query'] for q in test_queries]
            )
        }
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"Evaluation report saved to: {report_file}")
        return report
```

**File mới: `test_queries.json`** - Test dataset
```/dev/null/test_queries.json#L1-30
[
  {
    "query": "Văn bản này nói về chủ đề gì?",
    "relevant_docs": ["introduction.txt", "overview.pdf"],
    "expected_keywords": ["chủ đề", "tổng quan"]
  },
  {
    "query": "Các bước thực hiện là gì?",
    "relevant_docs": ["procedure.docx"],
    "expected_keywords": ["bước", "quy trình", "thực hiện"]
  },
  {
    "query": "Ai là tác giả của tài liệu?",
    "relevant_docs": ["metadata.txt"],
    "expected_keywords": ["tác giả", "người viết"]
  },
  {
    "query": "Kết luận chính của nghiên cứu là gì?",
    "relevant_docs": ["conclusion.txt"],
    "expected_keywords": ["kết luận", "kết quả"]
  },
  {
    "query": "Phương pháp nghiên cứu được sử dụng?",
    "relevant_docs": ["methodology.pdf"],
    "expected_keywords": ["phương pháp", "nghiên cứu"]
  }
]
```

---

### 17. Multi-tenancy Support (Nhiều người dùng)

**File mới: `multi_tenant.py`**
```/dev/null/multi_tenant.py#L1-130
from typing import Dict, Optional
from pathlib import Path
import os
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
import config

class TenantManager:
    """Manage multiple tenants with separate vector stores."""
    
    def __init__(self, base_dir: str = "./tenants"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        self.tenants: Dict[str, dict] = {}
        self.embeddings = None
    
    def _get_embeddings(self):
        """Get or create embeddings instance."""
        if self.embeddings is None:
            self.embeddings = HuggingFaceEmbeddings(
                model_name=config.EMBEDDING_MODEL,
                model_kwargs={'device': config.DEVICE},
                encode_kwargs={'normalize_embeddings': True},
                cache_folder=config.CACHE_DIR
            )
        return self.embeddings
    
    def create_tenant(
        self, 
        tenant_id: str,
        tenant_name: str,
        metadata: Optional[Dict] = None
    ) -> Dict:
        """Create a new tenant."""
        tenant_dir = self.base_dir / tenant_id
        tenant_dir.mkdir(exist_ok=True)
        
        # Create subdirectories
        (tenant_dir / "data").mkdir(exist_ok=True)
        (tenant_dir / "chroma_db").mkdir(exist_ok=True)
        (tenant_dir / "cache").mkdir(exist_ok=True)
        
        tenant_info = {
            'tenant_id': tenant_id,
            'tenant_name': tenant_name,
            'tenant_dir': str(tenant_dir),
            'data_dir': str(tenant_dir / "data"),
            'chroma_db_dir': str(tenant_dir / "chroma_db"),
            'cache_dir': str(tenant_dir / "cache"),
            'metadata': metadata or {},
            'created_at': pd.Timestamp.now().isoformat()
        }
        
        self.tenants[tenant_id] = tenant_info
        
        # Save tenant info
        import json
        with open(tenant_dir / "tenant_info.json", 'w') as f:
            json.dump(tenant_info, f, indent=2)
        
        return tenant_info
    
    def get_tenant(self, tenant_id: str) -> Optional[Dict]:
        """Get tenant information."""
        if tenant_id in self.tenants:
            return self.tenants[tenant_id]
        
        # Try to load from disk
        tenant_dir```/dev/null/multi_tenant.py#L67-180
    def get_tenant(self, tenant_id: str) -> Optional[Dict]:
        """Get tenant information."""
        if tenant_id in self.tenants:
            return self.tenants[tenant_id]
        
        # Try to load from disk
        tenant_dir = self.base_dir / tenant_id
        info_file = tenant_dir / "tenant_info.json"
        
        if info_file.exists():
            import json
            with open(info_file, 'r') as f:
                tenant_info = json.load(f)
                self.tenants[tenant_id] = tenant_info
                return tenant_info
        
        return None
    
    def get_vectorstore(self, tenant_id: str) -> Optional[Chroma]:
        """Get vector store for tenant."""
        tenant = self.get_tenant(tenant_id)
        if not tenant:
            return None
        
        embeddings = self._get_embeddings()
        
        vectorstore = Chroma(
            persist_directory=tenant['chroma_db_dir'],
            embedding_function=embeddings,
            collection_name=f"tenant_{tenant_id}"
        )
        
        return vectorstore
    
    def list_tenants(self) -> list:
        """List all tenants."""
        tenant_dirs = [d for d in self.base_dir.iterdir() if d.is_dir()]
        
        tenants = []
        for tenant_dir in tenant_dirs:
            info_file = tenant_dir / "tenant_info.json"
            if info_file.exists():
                import json
                with open(info_file, 'r') as f:
                    tenants.append(json.load(f))
        
        return tenants
    
    def delete_tenant(self, tenant_id: str):
        """Delete a tenant and all its data."""
        tenant_dir = self.base_dir / tenant_id
        
        if tenant_dir.exists():
            import shutil
            shutil.rmtree(tenant_dir)
        
        if tenant_id in self.tenants:
            del self.tenants[tenant_id]
    
    def get_tenant_stats(self, tenant_id: str) -> Optional[Dict]:
        """Get statistics for a tenant."""
        tenant = self.get_tenant(tenant_id)
        if not tenant:
            return None
        
        stats = {}
        
        # Count files in data directory
        data_dir = Path(tenant['data_dir'])
        if data_dir.exists():
            files = list(data_dir.rglob('*'))
            stats['total_files'] = len([f for f in files if f.is_file()])
            stats['total_size_mb'] = sum(
                f.stat().st_size for f in files if f.is_file()
            ) / (1024 * 1024)
        else:
            stats['total_files'] = 0
            stats['total_size_mb'] = 0
        
        # Count chunks in vector store
        try:
            vectorstore = self.get_vectorstore(tenant_id)
            stats['total_chunks'] = vectorstore._collection.count()
        except:
            stats['total_chunks'] = 0
        
        return stats

# Global tenant manager
tenant_manager = TenantManager()
```

**Cập nhật `app.py`** - Multi-tenant UI
```/dev/null/app_multi_tenant.py#L1-100
import streamlit as st
from multi_tenant import tenant_manager
from rag_pipeline import RAGPipeline
import config

st.set_page_config(
    page_title="Multi-tenant RAG System",
    page_icon="🏢",
    layout="wide"
)

# Sidebar - Tenant selector
with st.sidebar:
    st.header("🏢 Tenant Management")
    
    # List existing tenants
    tenants = tenant_manager.list_tenants()
    
    if tenants:
        tenant_options = {
            t['tenant_name']: t['tenant_id'] 
            for t in tenants
        }
        
        selected_tenant_name = st.selectbox(
            "Chọn Tenant",
            options=list(tenant_options.keys())
        )
        
        selected_tenant_id = tenant_options[selected_tenant_name]
    else:
        st.info("Chưa có tenant nào. Hãy tạo tenant mới.")
        selected_tenant_id = None
    
    st.divider()
    
    # Create new tenant
    with st.expander("➕ Tạo Tenant Mới"):
        new_tenant_id = st.text_input("Tenant ID", placeholder="company-abc")
        new_tenant_name = st.text_input("Tenant Name", placeholder="Company ABC")
        
        if st.button("Tạo"):
            if new_tenant_id and new_tenant_name:
                try:
                    tenant_manager.create_tenant(
                        tenant_id=new_tenant_id,
                        tenant_name=new_tenant_name
                    )
                    st.success(f"✅ Đã tạo tenant: {new_tenant_name}")
                    st.rerun()
                except Exception as e:
                    st.error(f"Lỗi: {e}")
            else:
                st.warning("Vui lòng điền đầy đủ thông tin")
    
    # Delete tenant
    if selected_tenant_id:
        st.divider()
        if st.button("🗑️ Xóa Tenant hiện tại"):
            if st.checkbox("⚠️ Xác nhận xóa"):
                tenant_manager.delete_tenant(selected_tenant_id)
                st.success("Đã xóa tenant")
                st.rerun()

# Main area
if selected_tenant_id:
    tenant_info = tenant_manager.get_tenant(selected_tenant_id)
    
    st.title(f"🤖 RAG System - {tenant_info['tenant_name']}")
    
    # Tenant stats
    col1, col2, col3 = st.columns(3)
    
    stats = tenant_manager.get_tenant_stats(selected_tenant_id)
    
    with col1:
        st.metric("📄 Files", stats['total_files'])
    with col2:
        st.metric("💾 Size", f"{stats['total_size_mb']:.2f} MB")
    with col3:
        st.metric("🧩 Chunks", stats['total_chunks'])
    
    st.divider()
    
    # Initialize RAG pipeline for this tenant
    @st.cache_resource
    def load_tenant_rag_pipeline(tenant_id):
        tenant = tenant_manager.get_tenant(tenant_id)
        
        # Temporarily override config
        original_data_dir = config.DATA_DIR
        original_chroma_dir = config.CHROMA_DB_DIR
        
        config.DATA_DIR = tenant['data_dir']
        config.CHROMA_DB_DIR = tenant['chroma_db_dir']
        
        rag = RAGPipeline()
        rag.load_embeddings()
        
        # Only load vectorstore if it has data
        if stats['total_chunks'] > 0:
            rag.load_vectorstore()
            rag.load_llm()
            rag.create_qa_chain()
        
        # Restore original config
        config.DATA_DIR = original_data_dir
        config.CHROMA_DB_DIR = original_chroma_dir
        
        return rag
    
    if stats['total_chunks'] > 0:
        rag_pipeline = load_tenant_rag_pipeline(selected_tenant_id)
        
        # Query interface
        question = st.text_input(
            "Đặt câu hỏi:",
            placeholder="Nhập câu hỏi của bạn..."
        )
        
        if st.button("🔍 Hỏi") and question:
            with st.spinner("Đang xử lý..."):
                result = rag_pipeline.query(question)
                
                st.subheader("💡 Câu trả lời:")
                st.write(result['result'])
                
                st.subheader("📚 Nguồn:")
                for idx, doc in enumerate(result['source_documents']):
                    with st.expander(f"Tài liệu {idx + 1}"):
                        st.write(doc.page_content)
    else:
        st.warning("⚠️ Tenant này chưa có dữ liệu. Hãy upload và ingest tài liệu.")
        
        # Upload interface
        uploaded_files = st.file_uploader(
            "Upload tài liệu",
            type=['txt', 'pdf', 'docx'],
            accept_multiple_files=True
        )
        
        if uploaded_files and st.button("💾 Lưu"):
            import os
            data_dir = tenant_info['data_dir']
            os.makedirs(data_dir, exist_ok=True)
            
            for file in uploaded_files:
                file_path = os.path.join(data_dir, file.name)
                with open(file_path, 'wb') as f:
                    f.write(file.getbuffer())
            
            st.success(f"Đã lưu {len(uploaded_files)} file!")
            st.info("💡 Hãy chạy Ingest để xử lý tài liệu")

else:
    st.info("Vui lòng chọn hoặc tạo một tenant")
```

---

### 18. Monitoring & Alerting

**File mới: `monitoring.py`**
```/dev/null/monitoring.py#L1-150
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
import json
from pathlib import Path
from logger import app_logger

@dataclass
class Alert:
    """Alert data structure."""
    level: str  # 'info', 'warning', 'error', 'critical'
    message: str
    timestamp: datetime
    metric_name: str
    metric_value: float
    threshold: float

class SystemMonitor:
    """Monitor system health and performance."""
    
    def __init__(self, alert_file: str = "alerts.json"):
        self.alert_file = Path(alert_file)
        self.alerts: List[Alert] = []
        self.metrics_history: Dict[str, List[Dict]] = {}
        
        # Thresholds
        self.thresholds = {
            'response_time': 10.0,  # seconds
            'error_rate': 0.1,  # 10%
            'memory_usage': 0.9,  # 90%
            'disk_usage': 0.9  # 90%
        }
    
    def record_metric(self, metric_name: str, value: float, metadata: Dict = None):
        """Record a metric value."""
        if metric_name not in self.metrics_history:
            self.metrics_history[metric_name] = []
        
        metric_data = {
            'timestamp': datetime.now().isoformat(),
            'value': value,
            'metadata': metadata or {}
        }
        
        self.metrics_history[metric_name].append(metric_data)
        
        # Keep only last 1000 entries
        if len(self.metrics_history[metric_name]) > 1000:
            self.metrics_history[metric_name] = self.metrics_history[metric_name][-1000:]
        
        # Check thresholds
        self._check_threshold(metric_name, value)
    
    def _check_threshold(self, metric_name: str, value: float):
        """Check if metric exceeds threshold."""
        if metric_name in self.thresholds:
            threshold = self.thresholds[metric_name]
            
            if value > threshold:
                alert = Alert(
                    level='warning',
                    message=f"{metric_name} exceeded threshold: {value:.2f} > {threshold:.2f}",
                    timestamp=datetime.now(),
                    metric_name=metric_name,
                    metric_value=value,
                    threshold=threshold
                )
                
                self.add_alert(alert)
    
    def add_alert(self, alert: Alert):
        """Add an alert."""
        self.alerts.append(alert)
        
        # Log alert
        log_msg = f"[{alert.level.upper()}] {alert.message}"
        
        if alert.level == 'critical':
            app_logger.critical(log_msg)
        elif alert.level == 'error':
            app_logger.error(log_msg)
        elif alert.level == 'warning':
            app_logger.warning(log_msg)
        else:
            app_logger.info(log_msg)
        
        # Save alerts
        self._save_alerts()
    
    def _save_alerts(self):
        """Save alerts to file."""
        alerts_data = [
            {
                'level': a.level,
                'message': a.message,
                'timestamp': a.timestamp.isoformat(),
                'metric_name': a.metric_name,
                'metric_value': a.metric_value,
                'threshold': a.threshold
            }
            for a in self.alerts[-100:]  # Keep last 100
        ]
        
        with open(self.alert_file, 'w') as f:
            json.dump(alerts_data, f, indent=2)
    
    def get_recent_alerts(self, hours: int = 24) -> List[Alert]:
        """Get recent alerts."""
        cutoff = datetime.now() - timedelta(hours=hours)
        return [a for a in self.alerts if a.timestamp > cutoff]
    
    def get_metric_stats(self, metric_name: str, hours: int = 24) -> Dict:
        """Get statistics for a metric."""
        if metric_name not in self.metrics_history:
            return {}
        
        cutoff = datetime.now() - timedelta(hours=hours)
        
        # Filter recent metrics
        recent = [
            m for m in self.metrics_history[metric_name]
            if datetime.fromisoformat(m['timestamp']) > cutoff
        ]
        
        if not recent:
            return {}
        
        values = [m['value'] for m in recent]
        
        return {
            'count': len(values),
            'min': min(values),
            'max': max(values),
            'avg': sum(values) / len(values),
            'latest': values[-1]
        }
    
    def check_system_health(self) -> Dict:
        """Perform comprehensive system health check."""
        import psutil
        
        health = {
            'timestamp': datetime.now().isoformat(),
            'status': 'healthy',
            'checks': {}
        }
        
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        health['checks']['cpu'] = {
            'value': cpu_percent,
            'status': 'ok' if cpu_percent < 80 else 'warning'
        }
        
        # Memory usage
        memory = psutil.virtual_memory()
        health['checks']['memory'] = {
            'percent': memory.percent,
            'available_gb': memory.available / (1024**3),
            'status': 'ok' if memory.percent < 90 else 'warning'
        }
        
        self.record_metric('memory_usage', memory.percent / 100)
        
        # Disk usage
        disk = psutil.disk_usage('.')
        health['checks']['disk'] = {
            'percent': disk.percent,
            'free_gb': disk.free / (1024**3),
            'status': 'ok' if disk.percent < 90 else 'warning'
        }
        
        self.record_metric('disk_usage', disk.percent / 100)
        
        # Determine overall status
        if any(c['status'] == 'warning' for c in health['checks'].values()):
            health['status'] = 'warning'
        
        return health

# Global monitor instance
system_monitor = SystemMonitor()
```

**File mới: `pages/3_📡_Monitoring.py`**
```/dev/null/pages/3_📡_Monitoring.py#L1-120
import streamlit as st
from monitoring import system_monitor
import plotly.graph_objects as go
from datetime import datetime, timedelta
import pandas as pd

st.set_page_config(
    page_title="System Monitoring",
    page_icon="📡",
    layout="wide"
)

st.title("📡 System Monitoring")

# Auto-refresh
if st.checkbox("🔄 Auto-refresh (30s)", value=False):
    st_autorefresh = st.empty()
    import time
    time.sleep(30)
    st.rerun()

# System health check
st.header("🏥 System Health")

health = system_monitor.check_system_health()

col1, col2, col3, col4 = st.columns(4)

with col1:
    status_color = "🟢" if health['status'] == 'healthy' else "🟡"
    st.metric("Status", f"{status_color} {health['status'].upper()}")

with col2:
    cpu_status = health['checks']['cpu']
    st.metric("CPU Usage", f"{cpu_status['value']:.1f}%")

with col3:
    mem_status = health['checks']['memory']
    st.metric("Memory", f"{mem_status['percent']:.1f}%")

with col4:
    disk_status = health['checks']['disk']
    st.metric("Disk", f"{disk_status['percent']:.1f}%")

# Recent alerts
st.divider()
st.header("🚨 Recent Alerts")

recent_alerts = system_monitor.get_recent_alerts(hours=24)

if recent_alerts:
    alert_data = []
    for alert in recent_alerts:
        alert_data.append({
            'Time': alert.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'Level': alert.level.upper(),
            'Metric': alert.metric_name,
            'Message': alert.message
        })
    
    df_alerts = pd.DataFrame(alert_data)
    
    # Color code by level
    def color_level(val):
        colors = {
            'CRITICAL': 'background-color: #ff4444',
            'ERROR': 'background-color: #ff8844',
            'WARNING': 'background-color: #ffbb44',
            'INFO': 'background-color: #4444ff'
        }
        return colors.get(val, '')
    
    st.dataframe(
        df_alerts.style.applymap(color_level, subset=['Level']),
        use_container_width=True,
        hide_index=True
    )
else:
    st.success("✅ No alerts in the last 24 hours")

# Metrics charts
st.divider()
st.header("📊 Metrics History")

metric_options = list```/dev/null/pages/3_📡_Monitoring.py#L70-160
# Metrics charts
st.divider()
st.header("📊 Metrics History")

metric_options = list(system_monitor.metrics_history.keys())

if metric_options:
    selected_metric = st.selectbox("Select Metric", metric_options)
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        # Plot metric history
        if selected_metric in system_monitor.metrics_history:
            history = system_monitor.metrics_history[selected_metric]
            
            if history:
                timestamps = [datetime.fromisoformat(h['timestamp']) for h in history]
                values = [h['value'] for h in history]
                
                fig = go.Figure()
                
                fig.add_trace(go.Scatter(
                    x=timestamps,
                    y=values,
                    mode='lines+markers',
                    name=selected_metric,
                    line=dict(color='#1f77b4', width=2)
                ))
                
                # Add threshold line if exists
                if selected_metric in system_monitor.thresholds:
                    threshold = system_monitor.thresholds[selected_metric]
                    fig.add_hline(
                        y=threshold,
                        line_dash="dash",
                        line_color="red",
                        annotation_text=f"Threshold: {threshold}"
                    )
                
                fig.update_layout(
                    title=f"{selected_metric} Over Time",
                    xaxis_title="Time",
                    yaxis_title="Value",
                    hovermode='x unified',
                    height=400
                )
                
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No data available for this metric")
    
    with col2:
        # Statistics
        stats = system_monitor.get_metric_stats(selected_metric, hours=24)
        
        if stats:
            st.metric("Latest", f"{stats['latest']:.2f}")
            st.metric("Average", f"{stats['avg']:.2f}")
            st.metric("Min", f"{stats['min']:.2f}")
            st.metric("Max", f"{stats['max']:.2f}")
            st.metric("Count", stats['count'])
else:
    st.info("No metrics recorded yet")

# Threshold configuration
st.divider()
st.header("⚙️ Threshold Configuration")

with st.expander("Configure Thresholds"):
    for metric_name, threshold in system_monitor.thresholds.items():
        new_threshold = st.number_input(
            f"{metric_name} threshold",
            value=threshold,
            min_value=0.0,
            max_value=100.0,
            step=0.1,
            key=f"threshold_{metric_name}"
        )
        
        if new_threshold != threshold:
            system_monitor.thresholds[metric_name] = new_threshold
            st.success(f"Updated {metric_name} threshold to {new_threshold}")

# Export monitoring data
st.divider()
st.header("💾 Export Data")

if st.button("📥 Export Metrics"):
    export_data = {
        'timestamp': datetime.now().isoformat(),
        'health': health,
        'alerts': [
            {
                'level': a.level,
                'message': a.message,
                'timestamp': a.timestamp.isoformat(),
                'metric_name': a.metric_name,
                'metric_value': a.metric_value
            }
            for a in recent_alerts
        ],
        'metrics': system_monitor.metrics_history
    }
    
    import json
    json_data = json.dumps(export_data, indent=2, ensure_ascii=False)
    
    st.download_button(
        label="Download JSON",
        data=json_data,
        file_name=f"monitoring_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
        mime="application/json"
    )
```

---

### 19. Advanced Search Features

**File mới: `advanced_search.py`**
```/dev/null/advanced_search.py#L1-150
from typing import List, Dict, Optional, Tuple
from langchain.schema import Document
from datetime import datetime, timedelta
import re
from collections import defaultdict

class AdvancedSearchEngine:
    """Advanced search capabilities for RAG system."""
    
    def __init__(self, vectorstore):
        self.vectorstore = vectorstore
    
    def search_by_metadata(
        self,
        metadata_filters: Dict[str, any],
        k: int = 10
    ) -> List[Document]:
        """
        Search documents by metadata filters.
        
        Example:
            filters = {
                'file_type': '.pdf',
                'filename': 'report'  # partial match
            }
        """
        # Get all documents
        all_docs = self.vectorstore.similarity_search("", k=1000)
        
        filtered_docs = []
        for doc in all_docs:
            match = True
            
            for key, value in metadata_filters.items():
                if key not in doc.metadata:
                    match = False
                    break
                
                # Partial string matching
                if isinstance(value, str):
                    if value.lower() not in str(doc.metadata[key]).lower():
                        match = False
                        break
                # Exact matching for other types
                elif doc.metadata[key] != value:
                    match = False
                    break
            
            if match:
                filtered_docs.append(doc)
        
        return filtered_docs[:k]
    
    def search_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime,
        date_field: str = 'ingested_at',
        k: int = 10
    ) -> List[Document]:
        """Search documents by date range."""
        all_docs = self.vectorstore.similarity_search("", k=1000)
        
        filtered_docs = []
        for doc in all_docs:
            if date_field in doc.metadata:
                try:
                    doc_date = datetime.fromisoformat(doc.metadata[date_field])
                    if start_date <= doc_date <= end_date:
                        filtered_docs.append(doc)
                except:
                    continue
        
        return filtered_docs[:k]
    
    def search_with_regex(
        self,
        pattern: str,
        k: int = 10
    ) -> List[Tuple[Document, List[str]]]:
        """
        Search documents using regex pattern.
        
        Returns:
            List of (document, matches) tuples
        """
        all_docs = self.vectorstore.similarity_search("", k=1000)
        
        results = []
        regex = re.compile(pattern, re.IGNORECASE)
        
        for doc in all_docs:
            matches = regex.findall(doc.page_content)
            if matches:
                results.append((doc, matches))
        
        # Sort by number of matches
        results.sort(key=lambda x: len(x[1]), reverse=True)
        
        return results[:k]
    
    def faceted_search(
        self,
        query: str,
        facets: List[str] = None,
        k: int = 10
    ) -> Dict[str, any]:
        """
        Perform faceted search with aggregations.
        
        Args:
            query: Search query
            facets: List of metadata fields to aggregate on
            k: Number of results to return
        
        Returns:
            Dictionary with results and facet counts
        """
        if facets is None:
            facets = ['file_type', 'source']
        
        # Search documents
        docs = self.vectorstore.similarity_search(query, k=k)
        
        # Compute facet counts
        facet_counts = defaultdict(lambda: defaultdict(int))
        
        for doc in docs:
            for facet in facets:
                if facet in doc.metadata:
                    value = doc.metadata[facet]
                    facet_counts[facet][value] += 1
        
        return {
            'documents': docs,
            'facets': dict(facet_counts),
            'total': len(docs)
        }
    
    def multi_vector_search(
        self,
        queries: List[str],
        weights: List[float] = None,
        k: int = 10
    ) -> List[Document]:
        """
        Search using multiple queries with optional weights.
        
        Combines results from multiple queries using weighted scoring.
        """
        if weights is None:
            weights = [1.0] * len(queries)
        
        # Normalize weights
        total_weight = sum(weights)
        weights = [w / total_weight for w in weights]
        
        # Get results for each query
        all_results = {}
        
        for query, weight in zip(queries, weights):
            docs = self.vectorstore.similarity_search_with_score(query, k=k*2)
            
            for doc, score in docs:
                doc_id = id(doc)
                
                if doc_id not in all_results:
                    all_results[doc_id] = {'doc': doc, 'score': 0}
                
                # Accumulate weighted score
                all_results[doc_id]['score'] += (1 - score) * weight
        
        # Sort by combined score
        sorted_results = sorted(
            all_results.values(),
            key=lambda x: x['score'],
            reverse=True
        )
        
        return [r['doc'] for r in sorted_results[:k]]
    
    def search_with_filters(
        self,
        query: str,
        filters: Dict[str, any] = None,
        date_range: Tuple[datetime, datetime] = None,
        k: int = 10
    ) -> List[Document]:
        """
        Combined search with semantic query, metadata filters, and date range.
        """
        # Start with semantic search
        docs = self.vectorstore.similarity_search(query, k=k*3)
        
        # Apply metadata filters
        if filters:
            docs = [
                doc for doc in docs
                if all(
                    doc.metadata.get(key) == value
                    for key, value in filters.items()
                )
            ]
        
        # Apply date range filter
        if date_range:
            start_date, end_date = date_range
            docs = [
                doc for doc in docs
                if 'ingested_at' in doc.metadata
                and start_date <= datetime.fromisoformat(doc.metadata['ingested_at']) <= end_date
            ]
        
        return docs[:k]
```

**File mới: `pages/4_🔍_Advanced_Search.py`**
```/dev/null/pages/4_🔍_Advanced_Search.py#L1-150
import streamlit as st
from advanced_search import AdvancedSearchEngine
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
import config
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Advanced Search",
    page_icon="🔍",
    layout="wide"
)

st.title("🔍 Advanced Search")

# Load vectorstore
@st.cache_resource
def get_search_engine():
    embeddings = HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL,
        model_kwargs={'device': config.DEVICE},
        encode_kwargs={'normalize_embeddings': True},
        cache_folder=config.CACHE_DIR
    )
    
    vectorstore = Chroma(
        persist_directory=config.CHROMA_DB_DIR,
        embedding_function=embeddings,
        collection_name=config.COLLECTION_NAME
    )
    
    return AdvancedSearchEngine(vectorstore)

search_engine = get_search_engine()

# Search type selector
search_type = st.selectbox(
    "Search Type",
    [
        "Semantic Search",
        "Metadata Search",
        "Date Range Search",
        "Regex Search",
        "Faceted Search",
        "Multi-Query Search"
    ]
)

st.divider()

# ============= SEMANTIC SEARCH =============
if search_type == "Semantic Search":
    st.subheader("🔎 Semantic Search with Filters")
    
    query = st.text_input("Search query", placeholder="Enter your search query...")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Metadata filters
        st.write("**Metadata Filters** (optional)")
        
        file_type_filter = st.selectbox(
            "File Type",
            ["All", ".txt", ".pdf", ".docx"]
        )
        
        filename_filter = st.text_input(
            "Filename contains",
            placeholder="e.g., report"
        )
    
    with col2:
        # Date range filter
        st.write("**Date Range** (optional)")
        
        use_date_filter = st.checkbox("Filter by date")
        
        if use_date_filter:
            start_date = st.date_input("From date")
            end_date = st.date_input("To date")
        else:
            start_date = None
            end_date = None
    
    top_k = st.slider("Number of results", 1, 20, 5)
    
    if st.button("🔍 Search", type="primary"):
        if query:
            # Build filters
            filters = {}
            if file_type_filter != "All":
                filters['file_type'] = file_type_filter
            if filename_filter:
                filters['filename'] = filename_filter
            
            # Build date range
            date_range = None
            if use_date_filter and start_date and end_date:
                date_range = (
                    datetime.combine(start_date, datetime.min.time()),
                    datetime.combine(end_date, datetime.max.time())
                )
            
            with st.spinner("Searching..."):
                results = search_engine.search_with_filters(
                    query=query,
                    filters=filters if filters else None,
                    date_range=date_range,
                    k=top_k
                )
            
            st.success(f"Found {len(results)} results")
            
            for idx, doc in enumerate(results):
                with st.expander(f"📄 Result {idx + 1} - {doc.metadata.get('filename', 'Unknown')}"):
                    st.write(doc.page_content)
                    st.json(doc.metadata)
        else:
            st.warning("Please enter a search query")

# ============= METADATA SEARCH =============
elif search_type == "Metadata Search":
    st.subheader("📋 Search by Metadata")
    
    st.write("Filter documents by metadata fields:")
    
    col1, col2 = st.columns(2)
    
    with col1:
        file_type = st.selectbox("File Type", ["Any", ".txt", ".pdf", ".docx"])
    
    with col2:
        filename = st.text_input("Filename contains")
    
    top_k = st.slider("Number of results", 1, 50, 10)
    
    if st.button("🔍 Search"):
        filters = {}
        if file_type != "Any":
            filters['file_type'] = file_type
        if filename:
            filters['filename'] = filename
        
        if filters:
            with st.spinner("Searching..."):
                results = search_engine.search_by_metadata(filters, k=top_k)
            
            st.success(f"Found {len(results)} results")
            
            for idx, doc in enumerate(results):
                with st.expander(f"📄 {doc.metadata.get('filename', 'Unknown')}"):
                    st.write(doc.page_content[:300] + "...")
                    st.json(doc.metadata)
        else:
            st.warning("Please specify at least one filter")

# ============= DATE RANGE SEARCH =============
elif search_type == "Date Range Search":
    st.subheader("📅 Search by Date Range")
    
    col1, col2 = st.columns(2)
    
    with col1:
        start_date = st.date_input("From date")
    
    with col2:
        end_date = st.date_input("To date")
    
    top_k = st.slider("Number of results", 1, 50, 10)
    
    if st.button("🔍 Search"):
        with st.spinner("Searching..."):
            results = search_engine.search_by_date_range(
                start_date=datetime.combine(start_date, datetime.min.time()),
                end_date=datetime.combine(end_date, datetime.max.time()),
                k=top_k
            )
        
        st.success(f"Found {len(results)} results")
        
        for idx, doc in enumerate(results):
            with st.expander(f"📄 {doc.metadata.get('filename', 'Unknown')}"):
                st.write(f"**Ingested:** {doc.metadata.get('ingested_at', 'N/A')}")
                st.write(doc.page_content[:300] + "...")

# ============= REGEX SEARCH =============
elif search_type == "Regex Search":
    st.subheader("🔤 Regular Expression Search")
    
    st.info("💡 Tip: Use regex patterns like `\\d{3}-\\d{4}` for phone numbers, `\\b[A-Z]{2,}\\b` for acronyms, etc.")
    
    pattern = st.text_input("Regex Pattern", placeholder="e.g., \\d{4}-\\d{2}-\\d{2}")
    
    top_k = st.slider("Number of results", 1, 20, 5)
    
    if st.button("🔍 Search"):
        if pattern:
            try:
                with st.spinner("Searching..."):
                    results = search_engine.search_with_regex(pattern, k=top_k)
                
                st.success(f"Found {len(results)} documents with matches")
                
                for idx, (doc, matches) in enumerate(results):
                    with st.expander(f"📄 Document {idx + 1} - {len(matches)} matches"):
                        st.write(f"**File:** {doc.metadata.get('filename', 'Unknown')}")
                        st.write(f"**Matches:** {list(set(matches))[:10]}")  # Show unique matches
                        st.write(doc.page_content[:300] + "...")
            except Exception as e:
                st.error(f"Invalid regex pattern: {e}")
        else:
            st.warning("Please enter a regex pattern")

# ============= FACETED SEARCH =============
elif search_type == "Faceted Search":
    st.subheader("📊 Faceted Search")
    
    query = st.text_input("Search query")
    
    facets = st.multiselect(
        "Facets to aggregate",
        ["file_type", "filename", "source"],
        default=["file_type"]
    )
    
    top_k = st.slider("Number of results", 1, 50, 10)
    
    if st.button("🔍 Search") and query:
        with st.spinner("Searching..."):
            result = search_engine.faceted_search(query, facets=facets, k=top_k)
        
        st.success(f"Found {result['total']} results")
        
        # Display facets
        st.subheader("Facet Counts")
        for facet_name, counts in result['facets'].items():
            with```/dev/null/pages/4_🔍_Advanced_Search.py#L142-180
        # Display facets
        st.subheader("Facet Counts")
        for facet_name, counts in result['facets'].items():
            with st.expander(f"📊 {facet_name}"):
                import pandas as pd
                df = pd.DataFrame(
                    list(counts.items()),
                    columns=['Value', 'Count']
                ).sort_values('Count', ascending=False)
                
                st.dataframe(df, use_container_width=True, hide_index=True)
        
        # Display results
        st.divider()
        st.subheader("Results")
        
        for idx, doc in enumerate(result['documents']):
            with st.expander(f"📄 Result {idx + 1}"):
                st.write(doc.page_content[:300] + "...")
                st.json(doc.metadata)

# ============= MULTI-QUERY SEARCH =============
elif search_type == "Multi-Query Search":
    st.subheader("🔀 Multi-Query Search")
    
    st.info("💡 Combine multiple search queries with different weights to find more relevant results")
    
    num_queries = st.number_input("Number of queries", min_value=2, max_value=5, value=2)
    
    queries = []
    weights = []
    
    for i in range(num_queries):
        col1, col2 = st.columns([3, 1])
        
        with col1:
            query = st.text_input(f"Query {i+1}", key=f"query_{i}")
            queries.append(query)
        
        with col2:
            weight = st.number_input(f"Weight", min_value=0.1, max_value=10.0, value=1.0, step=0.1, key=f"weight_{i}")
            weights.append(weight)
    
    top_k = st.slider("Number of results", 1, 20, 5)
    
    if st.button("🔍 Search"):
        if all(queries):
            with st.spinner("Searching..."):
                results = search_engine.multi_vector_search(
                    queries=queries,
                    weights=weights,
                    k=top_k
                )
            
            st.success(f"Found {len(results)} results")
            
            for idx, doc in enumerate(results):
                with st.expander(f"📄 Result {idx + 1} - {doc.metadata.get('filename', 'Unknown')}"):
                    st.write(doc.page_content)
                    st.json(doc.metadata)
        else:
            st.warning("Please enter all queries")
```

---

### 20. Export & Backup System

**File mới: `backup_manager.py`**
```/dev/null/backup_manager.py#L1-150
import shutil
import zipfile
from pathlib import Path
from datetime import datetime
from typing import Optional, List
import json
from logger import app_logger

class BackupManager:
    """Manage system backups and exports."""
    
    def __init__(self, backup_dir: str = "./backups"):
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(exist_ok=True)
    
    def create_backup(
        self,
        include_data: bool = True,
        include_vectorstore: bool = True,
        include_cache: bool = False,
        include_logs: bool = True,
        backup_name: Optional[str] = None
    ) -> Path:
        """
        Create a complete system backup.
        
        Returns:
            Path to the backup file
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if backup_name:
            backup_filename = f"{backup_name}_{timestamp}.zip"
        else:
            backup_filename = f"rag_backup_{timestamp}.zip"
        
        backup_path = self.backup_dir / backup_filename
        
        app_logger.info(f"Creating backup: {backup_filename}")
        
        with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Backup configuration files
            self._add_to_zip(zipf, ".env", "config/.env")
            self._add_to_zip(zipf, "config.yaml", "config/config.yaml")
            
            # Backup data directory
            if include_data:
                self._add_directory_to_zip(zipf, "data", "data")
            
            # Backup vector store
            if include_vectorstore:
                self._add_directory_to_zip(zipf, "chroma_db", "chroma_db")
            
            # Backup cache
            if include_cache:
                self._add_directory_to_zip(zipf, "cache", "cache")
            
            # Backup logs
            if include_logs:
                self._add_directory_to_zip(zipf, "logs", "logs")
            
            # Backup query history
            self._add_to_zip(zipf, "query_history.json", "query_history.json")
            
            # Create backup metadata
            metadata = {
                'timestamp': timestamp,
                'backup_name': backup_filename,
                'included': {
                    'data': include_data,
                    'vectorstore': include_vectorstore,
                    'cache': include_cache,
                    'logs': include_logs
                }
            }
            
            zipf.writestr('backup_metadata.json', json.dumps(metadata, indent=2))
        
        app_logger.info(f"Backup created successfully: {backup_path}")
        
        return backup_path
    
    def _add_to_zip(self, zipf: zipfile.ZipFile, source: str, arcname: str):
        """Add a single file to zip."""
        source_path = Path(source)
        if source_path.exists():
            zipf.write(source_path, arcname)
    
    def _add_directory_to_zip(self, zipf: zipfile.ZipFile, source_dir: str, arcname: str):
        """Add entire directory to zip."""
        source_path = Path(source_dir)
        
        if not source_path.exists():
            return
        
        for file in source_path.rglob('*'):
            if file.is_file():
                relative_path = file.relative_to(source_path.parent)
                zipf.write(file, arcname / relative_path.relative_to(source_path.name))
    
    def restore_backup(self, backup_file: Path, restore_dir: str = "."):
        """
        Restore from backup.
        
        Args:
            backup_file: Path to backup zip file
            restore_dir: Directory to restore to
        """
        restore_path = Path(restore_dir)
        
        app_logger.info(f"Restoring backup from: {backup_file}")
        
        # Create temporary restore directory
        temp_restore = restore_path / f"restore_temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        temp_restore.mkdir(exist_ok=True)
        
        try:
            with zipfile.ZipFile(backup_file, 'r') as zipf:
                zipf.extractall(temp_restore)
            
            # Read metadata
            metadata_path = temp_restore / "backup_metadata.json"
            if metadata_path.exists():
                with open(metadata_path, 'r') as f:
                    metadata = json.load(f)
                    app_logger.info(f"Backup metadata: {metadata}")
            
            # Move files to final locations
            for item in temp_restore.iterdir():
                if item.name == 'backup_metadata.json':
                    continue
                
                target = restore_path / item.name
                
                # Backup existing if it exists
                if target.exists():
                    backup_existing = restore_path / f"{item.name}.bak_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    shutil.move(str(target), str(backup_existing))
                
                shutil.move(str(item), str(target))
            
            app_logger.info("Backup restored successfully")
            
        finally:
            # Clean up temp directory
            if temp_restore.exists():
                shutil.rmtree(temp_restore)
    
    def list_backups(self) -> List[dict]:
        """List all available backups."""
        backups = []
        
        for backup_file in self.backup_dir.glob("*.zip"):
            stat = backup_file.stat()
            
            # Try to read metadata
            metadata = None
            try:
                with zipfile.ZipFile(backup_file, 'r') as zipf:
                    if 'backup_metadata.json' in zipf.namelist():
                        with zipf.open('backup_metadata.json') as f:
                            metadata = json.load(f)
            except:
                pass
            
            backups.append({
                'filename': backup_file.name,
                'path': str(backup_file),
                'size_mb': stat.st_size / (1024 * 1024),
                'created': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'metadata': metadata
            })
        
        # Sort by creation time (newest first)
        backups.sort(key=lambda x: x['created'], reverse=True)
        
        return backups
    
    def delete_backup(self, backup_path: Path):
        """Delete a backup file."""
        if backup_path.exists():
            backup_path.unlink()
            app_logger.info(f"Deleted backup: {backup_path}")
    
    def export_vectorstore(self, output_file: str = None) -> Path:
        """Export vector store to a portable format."""
        if output_file is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = f"vectorstore_export_{timestamp}.zip"
        
        output_path = self.backup_dir / output_file
        
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            self._add_directory_to_zip(zipf, "chroma_db", "chroma_db")
        
        return output_path

# Global backup manager
backup_manager = BackupManager()
```

**File mới: `pages/5_💾_Backup.py`**
```/dev/null/pages/5_💾_Backup.py#L1-120
import streamlit as st
from backup_manager import backup_manager
from pathlib import Path
import pandas as pd

st.set_page_config(
    page_title="Backup & Restore",
    page_icon="💾",
    layout="wide"
)

st.title("💾 Backup & Restore")

# Create backup section
st.header("📦 Create Backup")

col1, col2 = st.columns(2)

with col1:
    backup_name = st.text_input(
        "Backup Name (optional)",
        placeholder="my_backup"
    )
    
    include_data = st.checkbox("Include Data Directory", value=True)
    include_vectorstore = st.checkbox("Include Vector Store", value=True)

with col2:
    include_cache = st.checkbox("Include Cache", value=False)
    include_logs = st.checkbox("Include Logs", value=True)

if st.button("🔄 Create Backup", type="primary"):
    with st.spinner("Creating backup..."):
        try:
            backup_path = backup_manager.create_backup(
                include_data=include_data,
                include_vectorstore=include_vectorstore,
                include_cache=include_cache,
                include_logs=include_logs,
                backup_name=backup_name if backup_name else None
            )
            
            st.success(f"✅ Backup created: {backup_path.name}")
            
            # Offer download
            with open(backup_path, 'rb') as f:
                st.download_button(
                    label="📥 Download Backup",
                    data=f,
                    file_name=backup_path.name,
                    mime="application/zip"
                )
        except Exception as e:
            st.error(f"❌ Error creating backup: {e}")

st.divider()

# List existing backups
st.header("📋 Existing Backups")

backups = backup_manager.list_backups()

if backups:
    # Convert to DataFrame
    df_data = []
    for backup in backups:
        df_data.append({
            'Filename': backup['filename'],
            'Size (MB)': f"{backup['size_mb']:.2f}",
            'Created': backup['created'],
            'Path': backup['path']
        })
    
    df = pd.DataFrame(df_data)
    
    # Display table
    st.dataframe(
        df[['Filename', 'Size (MB)', 'Created']],
        use_container_width=True,
        hide_index=True
    )
    
    # Backup details and actions
    st.divider()
    st.subheader("Backup Actions")
    
    selected_backup = st.selectbox(
        "Select Backup",
        options=[b['filename'] for b in backups]
    )
    
    if selected_backup:
        backup_info = next(b for b in backups if b['filename'] == selected_backup)
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Download
            backup_path = Path(backup_info['path'])
            if backup_path.exists():
                with open(backup_path, 'rb') as f:
                    st.download_button(
                        label="📥 Download",
                        data=f,
                        file_name=backup_path.name,
                        mime="application/zip",
                        use_container_width=True
                    )
        
        with col2:
            # Restore
            if st.button("🔄 Restore", use_container_width=True):
                st.warning("⚠️ Restoring will overwrite current data!")
                
                if st.checkbox("Confirm restore"):
                    with st.spinner("Restoring backup..."):
                        try:
                            backup_manager.restore_backup(backup_path)
                            st.success("✅ Backup restored successfully!")
                            st.info("💡 Please restart the application for changes to take effect")
                        except Exception as e:
                            st.error(f"❌ Error restoring backup: {e}")
        
        with col3:
            # Delete
            if st.button("🗑️ Delete", use_container_width=True):
                if st.checkbox("Confirm delete"):
                    try:
                        backup_manager.delete_backup(backup_path)
                        st.success("✅ Backup deleted")
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Error deleting backup: {e}")
        
        # Show metadata
        if backup_info.get('metadata'):
            st.divider()
            st.subheader("Backup Details")
            st.json(backup_info['metadata'])

else:
    st.info("No backups found. Create your first backup above.")

st.divider()

# Quick export options
st.header("📤 Quick Export")

col1, col2 = st.columns(2)

with col1:
    if st.button("Export Vector Store Only"):
        with st.spinner("Exporting..."):
            export_path = backup_manager.export_vectorstore()
            st.success(f"Exported to: {export_path}")

with col2:
    if st.button("Export Query History"):
        import json
        from pathlib import Path
        
        history_file = Path("query_history.json")
        
        if history_file.exists():
            with open(history_file, 'r') as f:
                st.download_button(
                    label="📥 Download Query History",
                    data=f.read(),
                    file_name=f"query_history_{pd.Timestamp.now().strftime('%Y%m%d')}.json",
                    mime="application/json"
                )
        else:
            st.info("No query history available")
```

---

## 📚 Documentation Generator

**File mới: `docs_generator.py`**
```/dev/null/docs_generator.py#L1-120
from pathlib import Path
from typing import Dict, List
import json
from datetime import datetime

class DocumentationGenerator:
    """Generate system documentation automatically."""
    
    def __init__(self, output_dir: str = "./docs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def generate_api_docs(self) -> Path:
        """Generate API documentation."""
        from api import app
        
        api_doc = f"""# API Documentation

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Endpoints

"""
        
        for route in app.routes:
            if hasattr(route, 'methods'):
                api_doc += f"### {route.path}\n\n"
                api_doc += f"**Methods:** {', '.join(route.methods)}\n\n"
                
                if route.endpoint.__doc__:
                    api_doc += f"{route.endpoint.__doc__}\n\n"
                
                api_doc += "---\n\n"
        
        output_file = self.output_dir / "API.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(api_doc)
        
        return output_file
    
    def generate_config_docs(self) -> Path:
        """Generate configuration documentation."""
        import config
        
        config_doc = f"""# Configuration Guide

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
"""
        
        # Get all config variables
        config_vars = {
            'EMBEDDING_MODEL': (config.EMBEDDING_MODEL, 'Embedding model from HuggingFace'),
            'LLM_MODEL': (config.LLM_MODEL, 'Language model for generation'),
            'TOP_K': (config.TOP_K, 'Number of documents to retrieve'),
            'TEMPERATURE': (config.TEMPERATURE, 'LLM temperature (0-1)'),
            'MAX_NEW_TOKENS': (config.MAX_NEW_TOKENS, 'Maximum tokens to generate'),
            'CHUNK_SIZE': (config.CHUNK_SIZE, 'Document chunk size in characters'),
            'CHUNK_OVERLAP': (config.CHUNK_OVERLAP, 'Overlap between chunks'),
            'DEVICE': (config.DEVICE, 'Device to run models on (cpu/cuda)')
        }
        
        for var_name, (default, description) in config_vars.items():
            config_doc += f"| `{var_name}` | `{default}` | {description} |\n"
        
        output_file = self.output_dir / "CONFIGURATION.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(config_doc)
        
        return output_file
    
    def generate_user_guide(self) -> Path:
        """Generate user guide."""
        user```/dev/null/docs_generator.py#L75-200
    def generate_user_guide(self) -> Path:
        """Generate user guide."""
        user_guide = f"""# User Guide

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Getting Started

### 1. Installation

```bash
pip install -r requirements.txt
```

### 2. Configuration

Create a `.env` file with your configuration:

```
EMBEDDING_MODEL=VoVanPhuc/sup-SimCSE-VietNamese-phobert-base
LLM_MODEL=Viet-Mistral/Vistral-7B-Chat
TOP_K=3
TEMPERATURE=0.7
```

### 3. Prepare Documents

Place your documents (TXT, PDF, DOCX) in the `data/` directory.

### 4. Ingest Documents

Run the ingestion script:

```bash
python ingest.py
```

This will:
- Load all documents from the data directory
- Split them into chunks
- Create embeddings
- Store in ChromaDB vector database

### 5. Start the Application

Launch the Streamlit interface:

```bash
streamlit run app.py
```

Access the application at `http://localhost:8501`

## Features

### Main Chat Interface

Ask questions about your documents in natural language. The system will:
1. Search for relevant document chunks
2. Generate an answer based on the context
3. Show source documents for verification

### Document Manager

- Upload new documents
- View existing documents
- Preview document contents
- Delete documents
- Monitor ingestion status

### Analytics Dashboard

- View query statistics
- Analyze response times
- Track popular queries
- Export analytics data

### Advanced Search

- **Semantic Search**: Natural language search with filters
- **Metadata Search**: Filter by file type, name, etc.
- **Date Range Search**: Find documents by date
- **Regex Search**: Pattern-based search
- **Faceted Search**: Aggregated search results
- **Multi-Query Search**: Combine multiple queries

### Backup & Restore

- Create full system backups
- Restore from previous backups
- Export specific components
- Download backups locally

## Best Practices

### Document Preparation

1. **Clean your documents**: Remove headers, footers, page numbers
2. **Use meaningful filenames**: Makes retrieval easier
3. **Organize by topic**: Use subdirectories if needed
4. **Check file formats**: Ensure documents are readable

### Query Tips

1. **Be specific**: "What is the project timeline?" vs "timeline?"
2. **Use keywords**: Include important terms from documents
3. **Ask follow-up questions**: Build on previous answers
4. **Check sources**: Verify answers against source documents

### Performance Optimization

1. **Chunk size**: Adjust based on document type
   - Technical docs: 500-750 chars
   - Narrative text: 750-1000 chars
   
2. **Top-K**: Balance between relevance and context
   - Start with 3-5 documents
   - Increase if answers lack context
   
3. **Temperature**: Control answer creativity
   - 0.3-0.5: Factual, conservative
   - 0.7-0.9: Creative, diverse

## Troubleshooting

### Model Loading Issues

**Problem**: Models fail to load or run out of memory

**Solution**:
- Ensure sufficient RAM (16GB+ recommended)
- Use smaller models if needed
- Clear cache: `rm -rf ./models_cache`

### Ingestion Errors

**Problem**: Documents fail to ingest

**Solution**:
- Check document encoding (UTF-8 recommended)
- Verify file permissions
- Check logs in `logs/ingest.log`

### Slow Performance

**Problem**: Queries take too long

**Solution**:
- Enable caching in configuration
- Reduce chunk size for faster retrieval
- Use reranker for better top-K selection
- Consider using smaller LLM model

### Empty Results

**Problem**: No documents retrieved for query

**Solution**:
- Check if documents are ingested (`chroma_db/` exists)
- Try broader queries
- Verify document content is searchable
- Check similarity threshold settings

## API Usage

For programmatic access, use the REST API:

```python
import requests

# Query endpoint
response = requests.post(
    'http://localhost:8000/query',
    json={'question': 'What is this about?'}
)

result = response.json()
print(result['answer'])
```

See `API.md` for complete API documentation.

## Support

For issues and questions:
- Check logs in `logs/` directory
- Review configuration in `.env` file
- Consult API documentation
- Check system health in Monitoring dashboard
"""
        
        output_file = self.output_dir / "USER_GUIDE.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(user_guide)
        
        return output_file
    
    def generate_developer_guide(self) -> Path:
        """Generate developer guide."""
        dev_guide = f"""# Developer Guide

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                   Frontend (Streamlit)              │
│  ┌─────────┬──────────┬─────────────┬────────────┐ │
│  │  Chat   │ Doc Mgr  │  Analytics  │   Admin    │ │
│  └─────────┴──────────┴─────────────┴────────────┘ │
└────────────────────────┬────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────┐
│              RAG Pipeline (Core Logic)              │
│  ┌──────────┬──────────────┬────────────────────┐  │
│  │ Retriever│  Reranker    │   Generator (LLM)  │  │
│  └──────────┴──────────────┴────────────────────┘  │
└────────────────────────┬────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────┐
│                 Data Layer                          │
│  ┌──────────┬──────────────┬────────────────────┐  │
│  │ ChromaDB │  File System │   Cache Layer      │  │
│  └──────────┴──────────────┴────────────────────┘  │
└─────────────────────────────────────────────────────┘
```

## Project Structure

```
rag_vi_cpu_full/
├── Core Components
│   ├── app.py                      # Main Streamlit app
│   ├── rag_pipeline.py             # RAG logic
│   ├── ingest.py                   # Document processing
│   └── api.py                      # REST API
│
├── Utilities
│   ├── config.py                   # Configuration
│   ├── logger.py                   # Logging setup
│   ├── cache_manager.py            # Caching layer
│   └── backup_manager.py           # Backup/restore
│
├── Features
│   ├── hybrid_retriever.py         # Hybrid search
│   ├── reranker.py                 # Document reranking
│   ├── conversation_memory.py      # Chat history
│   ├── advanced_search.py          # Advanced search
│   └── multi_tenant.py             # Multi-tenancy
│
├── Monitoring
│   ├── monitoring.py               # System monitoring
│   ├── evaluation.py               # RAG evaluation
│   └── query_history.py            # Query tracking
│
└── UI Pages
    ├── pages/1_📚_Document_Manager.py
    ├── pages/2_📊_Analytics.py
    ├── pages/3_📡_Monitoring.py
    ├── pages/4_🔍_Advanced_Search.py
    └── pages/5_💾_Backup.py
```

## Key Components

### RAG Pipeline (`rag_pipeline.py`)

The core RAG implementation:

```python
class RAGPipeline:
    def __init__(self):
        self.embeddings = None      # Embedding model
        self.vectorstore = None     # ChromaDB instance
        self.llm = None            # Language model
        self.qa_chain = None       # LangChain QA chain
    
    def load_embeddings(self):
        # Load Vietnamese embedding model
        
    def load_vectorstore(self):
        # Load ChromaDB vector store
        
    def load_llm(self):
        # Load Vietnamese LLM
        
    def query(self, question: str):
        # Execute RAG query
```

**Key Methods**:
- `load_embeddings()`: Initialize embedding model
- `load_vectorstore()`: Connect to vector database
- `load_llm()`: Load language model
- `create_qa_chain()`: Build LangChain pipeline
- `query()`: Process user queries

### Document Ingestion (`ingest.py`)

Document processing pipeline:

```python
def ingest_documents():
    # 1. Load documents from data directory
    documents = load_documents(config.DATA_DIR)
    
    # 2. Enhance metadata
    documents = enhance_document_metadata(documents)
    
    # 3. Split into chunks
    chunks = split_documents(documents)
    
    # 4. Deduplicate
    chunks = deduplicate_documents(chunks)
    
    # 5. Create embeddings and store
    vectorstore = create_vectorstore(chunks)
```

**Extension Points**:
- Custom document loaders
- Custom chunking strategies
- Metadata enrichment
- Pre-processing pipelines

### Caching Layer (`cache_manager.py`)

Multi-level caching for performance:

```python
class CacheManager:
    def __init__(self, cache_dir, ttl):
        self.memory_cache = {}   # Fast in-memory cache
        self.disk_cache = {}     # Persistent disk cache
    
    def get(self, key):
        # Check memory -> disk -> None
    
    def set(self, key, value):
        # Save to both memory and disk
```

**Use Cases**:
- Query result caching
- Embedding caching
- Intermediate result caching

## Adding New Features

### Adding a New Search Method

1. **Extend `AdvancedSearchEngine`**:

```python
# In advanced_search.py
class AdvancedSearchEngine:
    def search_by_custom_logic(self, params):
        # Implement your search logic
        results = self.vectorstore.similarity_search(...)
        # Post-process results
        return filtered_results
```

2. **Add UI in Streamlit**:

```python
# In pages/4_🔍_Advanced_Search.py
elif search_type == "Custom Search":
    st.subheader("Custom Search")
    
    # Add input fields
    param1 = st.text_input("Parameter 1")
    
    if st.button("Search"):
        results = search_engine.search_by_custom_logic(param1)
        # Display results
```

### Adding a New Monitoring Metric

1. **Record the metric**:

```python
from monitoring import system_monitor

# In your code
response_time = time.time() - start_time
system_monitor.record_metric('custom_metric', response_time)
```

2. **Display in UI**:

```python
# In pages/3_📡_Monitoring.py
stats = system_monitor.get_metric_stats('custom_metric')
st.metric("Custom Metric", stats['latest'])
```

### Adding a New Document Loader

1. **Implement loader**:

```python
# In ingest.py
from langchain_community.document_loaders import BaseLoader

class CustomLoader(BaseLoader):
    def load(self):
        # Implement loading logic
        return documents
```

2. **Integrate into pipeline**:

```python
def load_documents(data_dir):
    # ... existing loaders ...
    
    # Add custom loader
    custom_loader = DirectoryLoader(
        data_dir,
        glob="**/*.custom",
        loader_cls=CustomLoader
    )
    documents.extend(custom_loader.load())
```

## Testing

### Unit Tests

```python
# test_rag_pipeline.py
import pytest
from rag_pipeline import RAGPipeline

def test_embedding_loading():
    rag = RAGPipeline()
    rag.load_embeddings()
    assert rag.embeddings is not None

def test_query():
    rag = setup_rag_pipeline()  # Test fixture
    result = rag.query("test question")
    assert 'result' in result
    assert len(result['source_documents']) > 0
```

### Integration Tests

```python
# test_integration.py
def test_full_pipeline():
    # 1. Ingest test documents
    from ingest import ingest_documents
    ingest_documents()
    
    # 2. Query system
    rag = RAGPipeline()
    rag.load_all()
    result = rag.query("test question")
    
    # 3. Verify result
    assert result is not None
```

### Performance Tests

```python
# test_performance.py
def test_query_performance():
    rag = setup_rag_pipeline()
    
    import time
    start = time.time()
    result = rag.query("test question")
    elapsed = time.time() - start
    
    assert elapsed < 10.0  # Should complete in < 10s
```

## Deployment

### Docker Deployment

```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501 8000

CMD ["streamlit", "run", "app.py"]
```

### Environment Variables

```bash
# Production settings
export DEVICE=cpu
export MAX_NEW_TOKENS=256
export CACHE_DIR=/mnt/models_cache
export LOG_LEVEL=INFO
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## Code Style

- Follow PEP 8
- Use type hints
- Document functions with docstrings
- Keep functions focused and small
"""
        
        output_file = self.output_dir / "DEVELOPER_GUIDE.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(dev_guide)
        
        return```/dev/null/docs_generator.py#L277-320
        output_file = self.output_dir / "DEVELOPER_GUIDE.md"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(dev_guide)
        
        return output_file
    
    def generate_all_docs(self) -> Dict[str, Path]:
        """Generate all documentation."""
        docs = {
            'api': self.generate_api_docs(),
            'config': self.generate_config_docs(),
            'user_guide': self.generate_user_guide(),
            'developer_guide': self.generate_developer_guide()
        }
        
        # Generate index
        index = f"""# Documentation Index

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Available Documentation

- [User Guide](USER_GUIDE.md) - Getting started and usage instructions
- [Configuration Guide](CONFIGURATION.md) - Configuration options and settings
- [API Documentation](API.md) - REST API reference
- [Developer Guide](DEVELOPER_GUIDE.md) - Architecture and development guide

## Quick Links

### For Users
- [Installation](USER_GUIDE.md#installation)
- [Basic Usage](USER_GUIDE.md#features)
- [Troubleshooting](USER_GUIDE.md#troubleshooting)

### For Developers
- [Architecture](DEVELOPER_GUIDE.md#architecture-overview)
- [Adding Features](DEVELOPER_GUIDE.md#adding-new-features)
- [Testing](DEVELOPER_GUIDE.md#testing)
- [Deployment](DEVELOPER_GUIDE.md#deployment)

### For Administrators
- [Configuration](CONFIGURATION.md)
- [Backup & Restore](USER_GUIDE.md#backup--restore)
- [Monitoring](USER_GUIDE.md#monitoring)
"""
        
        index_file = self.output_dir / "README.md"
        with open(index_file, 'w', encoding='utf-8') as f:
            f.write(index)
        
        docs['index'] = index_file
        
        return docs

# Global instance
docs_generator = DocumentationGenerator()
```

---

## 📊 Final Summary - Complete Improvement List

Đây là bản tổng hợp **hoàn chỉnh** của tất cả các cải tiến đã đề xuất:

### ✅ **20 Cải tiến chính đã đề xuất**

| # | Cải tiến | Mức độ | File chính | Mô tả ngắn |
|---|----------|---------|------------|------------|
| 1 | **Error Handling & Logging** | 🔴 HIGH | `logger.py` | Hệ thống logging đầy đủ với file và console handlers |
| 2 | **Progress Tracking** | 🔴 HIGH | `ingest_ui.py` | UI theo dõi tiến trình ingestion với progress bars |
| 3 | **Enhanced Metadata** | 🔴 HIGH | `ingest.py` (update) | Metadata phong phú (hash, timestamps, file info) |
| 4 | **Query History** | 🔴 HIGH | `query_history.py` | Lưu trữ và phân tích lịch sử truy vấn |
| 5 | **Hybrid Search** | 🟡 MED | `hybrid_retriever.py` | Kết hợp BM25 + semantic search |
| 6 | **Response Streaming** | 🟡 MED | `rag_streaming.py` | Stream LLM response theo từng token |
| 7 | **Reranker Integration** | 🟡 MED | `reranker.py` | Cross-encoder để rerank kết quả |
| 8 | **Document Manager UI** | 🟡 MED | `pages/1_📚_Document_Manager.py` | UI quản lý tài liệu đầy đủ |
| 9 | **Conversation Memory** | 🟢 LOW | `conversation_memory.py` | Nhớ context hội thoại trước đó |
| 10 | **API Endpoint** | 🟢 LOW | `api.py` | FastAPI REST endpoints |
| 11 | **Analytics Dashboard** | 🟡 MED | `pages/2_📊_Analytics.py` | Dashboard phân tích với charts |
| 12 | **Deduplication** | 🟡 MED | `deduplication.py` | Loại bỏ documents trùng lặp |
| 13 | **Batch Processing** | 🟡 MED | `batch_processor.py` | Xử lý theo batch với progress tracking |
| 14 | **Config Management** | 🟡 MED | `config_manager.py` | Quản lý config nâng cao (YAML + ENV) |
| 15 | **Caching Layer** | 🟡 MED | `cache_manager.py` | Multi-level cache (memory + disk) |
| 16 | **Evaluation Framework** | 🟢 LOW | `evaluation.py` | Framework đánh giá RAG performance |
| 17 | **Multi-tenancy** | 🟢 LOW | `multi_tenant.py` | Hỗ trợ nhiều tenant/organization |
| 18 | **Monitoring & Alerting** | 🟡 MED | `monitoring.py`, `pages/3_📡_Monitoring.py` | Giám sát hệ thống và cảnh báo |
| 19 | **Advanced Search** | 🟡 MED | `advanced_search.py`, `pages/4_🔍_Advanced_Search.py` | 6 loại search nâng cao |
| 20 | **Backup & Export** | 🔴 HIGH | `backup_manager.py`, `pages/5_💾_Backup.py` | Backup/restore toàn bộ hệ thống |
| 21 | **Documentation Generator** | 🟢 LOW | `docs_generator.py` | Tự động tạo documentation |

---

## 🎯 Implementation Roadmap

### **Phase 1: Nền tảng (Tuần 1-2)** - CRITICAL
```/dev/null/phase1.md#L1-10
✅ Priority: HIGH
📦 Files to create:
  - logger.py
  - Enhanced ingest.py
  - config_manager.py
  - backup_manager.py
  - pages/5_💾_Backup.py

🎯 Goal: Stability và data safety
```

### **Phase 2: User Experience (Tuần 3-4)** - IMPORTANT
```/dev/null/phase2.md#L1-12
✅ Priority: HIGH → MEDIUM
📦 Files to create:
  - query_history.py
  - ingest_ui.py
  - pages/1_📚_Document_Manager.py
  - pages/2_📊_Analytics.py
  - app.py (major updates)

🎯 Goal: Better UI/UX và usability
```

### **Phase 3: Performance (Tuần 5-6)** - OPTIMIZATION
```/dev/null/phase3.md#L1-12
✅ Priority: MEDIUM
📦 Files to create:
  - cache_manager.py
  - hybrid_retriever.py
  - reranker.py
  - deduplication.py
  - batch_processor.py

🎯 Goal: Speed và efficiency
```

### **Phase 4: Advanced Features (Tuần 7-8)** - ENHANCEMENT
```/dev/null/phase4.md#L1-14
✅ Priority: MEDIUM → LOW
📦 Files to create:
  - conversation_memory.py
  - advanced_search.py
  - pages/4_🔍_Advanced_Search.py
  - monitoring.py
  - pages/3_📡_Monitoring.py
  - api.py
  - multi_tenant.py

🎯 Goal: Enterprise features
```

### **Phase 5: Polish (Tuần 9-10)** - FINALIZATION
```/dev/null/phase5.md#L1-10
✅ Priority: LOW
📦 Files to create:
  - evaluation.py
  - docs_generator.py
  - Testing suite
  - Deployment configs

🎯 Goal: Production-ready
```

---

## 📋 Updated requirements.txt

```/dev/null/requirements_complete.txt#L1-40
# Core dependencies
langchain==0.1.0
langchain-community==0.0.10
streamlit==1.29.0
chromadb==0.4.22
sentence-transformers==2.2.2
transformers==4.36.2
torch==2.1.2
accelerate==0.25.0

# Document processing
pypdf==3.17.4
pdfminer.six==20221105
python-docx==1.1.0
unstructured==0.11.8
openpyxl==3.1.2

# Utilities
python-dotenv==1.0.0
tiktoken==0.5.2
huggingface-hub==0.20.1
safetensors==0.4.1
pyyaml==6.0.1

# Data processing
numpy==1.24.3
pandas==2.0.3
tqdm==4.66.1

# Search & retrieval
faiss-cpu==1.7.4
rank-bm25==0.2.2

# Reranking (optional)
# datasketch==1.6.4  # For fuzzy deduplication

# API
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6

# Monitoring
psutil==5.9.6
plotly==5.18.0

# Testing (optional)
# pytest==7.4.3
# pytest-asyncio==0.21.1
```

---

## 🚀 Quick Start Guide (Sau khi implement)

```/dev/null/quickstart.sh#L1-30
#!/bin/bash

echo "🚀 RAG System Quick Start"
echo "=========================="

# 1. Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt

# 2. Setup configuration
echo "⚙️ Setting up configuration..."
cp .env.example .env
# Edit .env with your settings

# 3. Create directories
echo "📁 Creating directories..."
mkdir -p data logs cache backups docs

# 4. Upload documents
echo "📄 Place your documents in the 'data/' directory"
read -p "Press enter when ready..."

# 5. Ingest documents
echo "🔄 Ingesting documents..."
python ingest.py

# 6. Start application
echo "🎉 Starting application..."
streamlit run app.py

# Optional: Start API server in background
# python api.py &

echo "✅ Application started!"
echo "📱 Access UI at: http://localhost:8501"
echo "🔗 Access API at: http://localhost:8000"
```

---

## 💻 Example Usage After Implementation

### 1. Basic Query
```/dev/null/example_basic.py#L1-15
from rag_pipeline import RAGPipeline

# Initialize
rag = RAGPipeline()
rag.load_embeddings()
rag.load_vectorstore()
rag.load_llm()
rag.create_qa_chain()

# Query
result = rag.query("Tài liệu này nói về gì?")

print(f"Answer: {result['result']}")
print(f"Sources: {len(result['source_documents'])} documents")
```

### 2. Advanced Search
```/dev/null/example_advanced.py#L1-20
from advanced_search import AdvancedSearchEngine
from datetime import datetime, timedelta

# Initialize
search_engine = AdvancedSearchEngine(vectorstore)

# Hybrid search with filters
results = search_engine.search_with_filters(
    query="báo cáo tài chính",
    filters={'file_type': '.pdf'},
    date_range=(
        datetime.now() - timedelta(days=30),
        datetime.now()
    ),
    k=5
)

for doc in results:
    print(f"- {doc.metadata['filename']}")
```

### 3. API Usage
```/dev/null/example_api.py#L1-25
import requests

# Health check
response = requests.get('http://localhost:8000/health')
print(response.json())

# Query
response = requests.post(
    'http://localhost:8000/query',
    json={
        'question': 'Tài liệu này nói về gì?',
        'top_k': 3
    }
)

result = response.json()
print(f"Answer: {result['answer']}")
print(f"Processing time: {result['processing_time']}s")

# Get stats
response = requests.get('http://localhost:8000/stats')
stats = response.json()
print(f"Total chunks: {stats['total_chunks']}")
```

### 4. With Conversation Memory
```/dev/null/example_memory.py#L1-20
from rag_pipeline import RAGPipelineWithMemory

# Initialize with memory
rag = RAGPipelineWithMemory()
rag.load_all()

session_id = "user_123"

# First question
result1 = rag.query_with_memory(
    "Tài liệu này nói về gì?",
    session_id=session_id
)

# Follow-up question (remembers context)
result2 = rag.query_with_memory(
    "Cho tôi biết thêm chi tiết",
    session_id=session_id
)
```

---

## 🎓 Key Takeaways

### **Điểm mạnh của hệ thống sau khi cải tiến:**

1. ✅ **Production-Ready**: Error handling, logging, monitoring đầy đủ
2. ✅ **User-Friendly**: UI trực quan với nhiều tính năng
3. ✅ **Performant**: Caching, batch processing, hybrid search
4. ✅ **Scalable**: Multi-tenant, API endpoint, backup system
5. ✅ **Maintainable**: Documentation tự động, code structure rõ ràng
6. ✅ **Observable**: Analytics, monitoring, evaluation framework

### **Công nghệ sử dụng:**

- **LangChain**: RAG orchestration
- **ChromaDB**: Vector database
- **Streamlit**: Web UI
- **FastAPI**: REST API
- **HuggingFace**: Models (embedding + LLM)
- **Plotly**: Data visualization
- **psutil**: System monitoring

---

Bạn có muốn tôi:
1. **Code chi tiết** một tính năngcụ thể nào không?
2. **Tạo script tự động** để setup toàn bộ hệ thống?
3. **Viết unit tests** cho các components?
4. **Tạo Docker setup** để deploy dễ dàng?
5. **Giải thích sâu hơn** về một phần cụ thể?

---

## 🔧 Bonus: Complete Setup Script

Tôi sẽ tạo một setup script tự động hoàn chỉnh:

**File mới: `setup.py`**
```/dev/null/setup.py#L1-200
#!/usr/bin/env python3
"""
Automated setup script for Vietnamese RAG System
"""

import os
import sys
import subprocess
from pathlib import Path
import shutil

class SetupManager:
    """Manage system setup and initialization."""
    
    def __init__(self):
        self.project_root = Path.cwd()
        self.required_dirs = [
            'data',
            'chroma_db',
            'logs',
            'cache',
            'backups',
            'docs',
            'models_cache',
            'tenants'
        ]
        
        self.required_files = {
            '.env': self._create_env_template(),
            'config.yaml': self._create_config_template(),
            '.gitignore': self._create_gitignore_template()
        }
    
    def check_python_version(self):
        """Check Python version."""
        print("🐍 Checking Python version...")
        
        if sys.version_info < (3, 8):
            print("❌ Python 3.8+ required!")
            print(f"   Current version: {sys.version}")
            return False
        
        print(f"✅ Python {sys.version.split()[0]} detected")
        return True
    
    def check_dependencies(self):
        """Check if required packages are installed."""
        print("\n📦 Checking dependencies...")
        
        required_packages = [
            'streamlit',
            'langchain',
            'chromadb',
            'transformers',
            'torch'
        ]
        
        missing = []
        for package in required_packages:
            try:
                __import__(package)
                print(f"✅ {package}")
            except ImportError:
                print(f"❌ {package} (missing)")
                missing.append(package)
        
        if missing:
            print(f"\n⚠️  Missing packages: {', '.join(missing)}")
            print("💡 Run: pip install -r requirements.txt")
            return False
        
        return True
    
    def create_directories(self):
        """Create required directories."""
        print("\n📁 Creating directories...")
        
        for dir_name in self.required_dirs:
            dir_path = self.project_root / dir_name
            
            if dir_path.exists():
                print(f"⏭️  {dir_name} (already exists)")
            else:
                dir_path.mkdir(parents=True, exist_ok=True)
                print(f"✅ {dir_name} (created)")
        
        # Create pages directory for Streamlit
        pages_dir = self.project_root / 'pages'
        if not pages_dir.exists():
            pages_dir.mkdir()
            print(f"✅ pages (created)")
    
    def create_config_files(self):
        """Create configuration files."""
        print("\n⚙️  Creating configuration files...")
        
        for filename, content in self.required_files.items():
            file_path = self.project_root / filename
            
            if file_path.exists():
                print(f"⏭️  {filename} (already exists)")
            else:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                print(f"✅ {filename} (created)")
    
    def _create_env_template(self):
        """Create .env template."""
        return """# Model Configuration
EMBEDDING_MODEL=VoVanPhuc/sup-SimCSE-VietNamese-phobert-base
LLM_MODEL=Viet-Mistral/Vistral-7B-Chat

# ChromaDB Configuration
CHROMA_DB_DIR=./chroma_db
COLLECTION_NAME=vietnamese_docs

# Data Configuration
DATA_DIR=./data

# Retrieval Configuration
TOP_K=3
SIMILARITY_THRESHOLD=0.7

# Generation Configuration
MAX_NEW_TOKENS=512
TEMPERATURE=0.7
TOP_P=0.9

# Chunking Configuration
CHUNK_SIZE=500
CHUNK_OVERLAP=50

# Device Configuration
DEVICE=cpu

# Cache directory for models
CACHE_DIR=./models_cache

# Reranker Configuration
USE_RERANKER=false
RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-12-v2

# Logging
LOG_LEVEL=INFO
"""
    
    def _create_config_template(self):
        """Create config.yaml template."""
        return """# Model Configuration
models:
  embedding:
    name: VoVanPhuc/sup-SimCSE-VietNamese-phobert-base
    device: cpu
    normalize: true
  
  llm:
    name: Viet-Mistral/Vistral-7B-Chat
    device: cpu
    max_new_tokens: 512
    temperature: 0.7
    top_p: 0.9

# Storage Configuration
storage:
  data_dir: ./data
  chroma_db_dir: ./chroma_db
  cache_dir: ./models_cache
  collection_name: vietnamese_docs

# Retrieval Configuration
retrieval:
  top_k: 3
  similarity_threshold: 0.7
  use_reranker: false
  reranker_model: cross-encoder/ms-marco-MiniLM-L-12-v2

# Processing Configuration
processing:
  chunk_size: 500
  chunk_overlap: 50
  batch_size: 32
  deduplication: true

# Logging Configuration
logging:
  level: INFO
  log_dir: ./logs
"""
    
    def _create_gitignore_template(self):
        """Create .gitignore template."""
        return """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/

# IDEs
.vscode/
.idea/
*.swp
*.swo

# Project specific
data/
chroma_db/
models_cache/
cache/
backups/
logs/
*.log

# Environment
.env
.env.local

# OS
.DS_Store
Thumbs.db

# Streamlit
.streamlit/

# Temp files
*.tmp
*.bak
"""
    
    def install_dependencies(self, auto_install=False):
        """Install Python dependencies."""
        print("\n📥 Installing dependencies...")
        
        req_file = self.project_root / 'requirements.txt'
        
        if not req_file.exists():
            print("❌ requirements.txt not found!")
            return False
        
        if not auto_install:
            response = input("Install dependencies now? (y/n): ")
            if response.lower() != 'y':
                print("⏭️  Skipping dependency installation")
                return True
        
        try:
            subprocess.check_call([
                sys.executable, 
                '-m', 
                'pip', 
                'install', 
                '-r', 
                str(req_file)
            ])
            print("✅ Dependencies installed successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Error installing dependencies: {e}")
            return False
    
    def verify_setup(self):
        """Verify the setup is complete."""
        print("\n🔍 Verifying setup...")
        
        checks = {
            'Python version': self.check_python_version(),
            'Directories': all(
                (self.project_root / d).exists() 
                for d in self.required_dirs
            ),
            'Config files': all(
                (self.project_root / f).exists() 
                for f in self.required_files.keys()
            )
        }
        
        all_passed = all(checks.values())
        
        print("\n📋 Setup Summary:")
        for check, passed in checks.items():
            status = "✅" if passed else "❌"
            print(f"{status} {check}")
        
        return all_passed
    
    def run(self, auto_install=False):
        """Run complete setup process."""
        print("=" * 60)
        print("🚀 Vietnamese RAG System - Setup Wizard")
        print("=" * 60)
        
        # Step 1: Check Python
        if not self.check_python_version():
            return False
        
        # Step 2: Create directories
        self.create_directories()
        
        # Step 3: Create config files
        self.create_config_files()
        
        # Step 4: Install dependencies
        if not self.install_dependencies(auto_install):
            print("\n⚠️  Setup incomplete - dependencies not installed")
            print("💡 Run manually: pip install -r requirements.txt")
        
        # Step 5: Verify
        success = self.verify_setup()
        
        if success:
            print("\n" + "=" * 60)
            print("🎉 Setup completed successfully!")
            print("=" * 60)
            print("\n📚 Next Steps:")
            print("1. Place documents in the 'data/' directory")
            print("2. Run: python ingest.py")
            print("3. Start app: streamlit run app.py")
            print("\n💡 For API: python api.py")
            print("=" * 60)
        else:
            print("\n❌ Setup failed - please check errors above")
        
        return success

def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Setup Vietnamese RAG System')
    parser.add_argument(
        '--auto-install',
        action='store_true',
        help='Automatically install dependencies without prompting'
    )
    
    args = parser.parse_args()
    
    setup = SetupManager()
    success = setup.run(auto_install=args.auto_install)
    
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
```

---

## 🐳 Docker Setup

**File mới: `Dockerfile`**
```/dev/null/Dockerfile#L1-50
FROM python:3.10-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p data chroma_db logs cache backups models_cache

# Expose ports
EXPOSE 8501 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

# Default command (Streamlit app)
CMD ["streamlit", "run", "app.py", "--server.address", "0.0.0.0"]
```

**File mới: `docker-compose.yml`**
```/dev/null/docker-compose.yml#L1-40
version: '3.8'

services:
  rag-app:
    build: .
    container_name: rag-vietnamese
    ports:
      - "8501:8501"  # Streamlit
      - "8000:8000"  # FastAPI
    volumes:
      - ./data:/app/data
      - ./chroma_db:/app/chroma_db
      - ./logs:/app/logs
      - ./cache:/app/cache
      - ./backups:/app/backups
      - ./models_cache:/app/models_cache
    environment:
      - DEVICE=cpu
      - LOG_LEVEL=INFO
    env_file:
      - .env
    restart: unless-stopped
    networks:
      - rag-network
    command: >
      sh -c "
        python ingest.py &&
        streamlit run app.py --server.address 0.0.0.0 &
        python api.py
      "

networks:
  rag-network:
    driver: bridge

volumes:
  models_cache:
    driver: local
```

**Sử dụng Docker:**
```/dev/null/docker_usage.sh#L1-20
# Build image
docker-compose build

# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Rebuild and restart
docker-compose up -d --build

# Execute commands in container
docker-compose exec rag-app python ingest.py

# Access shell
docker-compose exec rag-app bash
```

---

## 🧪 Testing Framework

**File mới: `tests/test_rag_pipeline.py`**
```/dev/null/tests/test_rag_pipeline.py#L1-80
import pytest
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag_pipeline import RAGPipeline
import config

class TestRAGPipeline:
    """Test RAG pipeline components."""
    
    @pytest.fixture
    def rag_pipeline(self):
        """Create RAG pipeline instance."""
        return RAGPipeline()
    
    def test_embeddings_loading(self, rag_pipeline):
        """Test embedding model loading."""
        rag_pipeline.load_embeddings()
        
        assert rag_pipeline.embeddings is not None
        
        # Test embedding generation
        text = "This is a test"
        embedding = rag_pipeline.embeddings.embed_query(text)
        
        assert len(embedding) > 0
        assert isinstance(embedding, list)
    
    def test_vectorstore_loading(self, rag_pipeline):
        """Test vector store loading."""
        rag_pipeline.load_embeddings()
        rag_pipeline.load_vectorstore()
        
        assert rag_pipeline.vectorstore is not None
    
    def test_similarity_search(self, rag_pipeline):
        """Test similarity search."""
        rag_pipeline.load_embeddings()
        rag_pipeline.load_vectorstore()
        
        query = "test query"
        results = rag_pipeline.vectorstore.similarity_search(query, k=3)
        
        assert isinstance(results, list)
        assert len(results) <= 3
    
    @pytest.mark.slow
    def test_full_query(self, rag_pipeline):
        """Test complete query pipeline."""
        rag_pipeline.load_embeddings()
        rag_pipeline.load_vectorstore()
        rag_pipeline.load_llm()
        rag_pipeline.create_qa_chain()
        
        query = "What is this document about?"
        result = rag_pipeline.query(query)
        
        assert 'result' in result
        assert 'source_documents' in result
        assert isinstance(result['source_documents'], list)

class TestCaching:
    """Test caching functionality."""
    
    def test_cache_manager(self):
        """Test cache manager."""
        from cache_manager import CacheManager
        
        cache = CacheManager(cache_dir="./test_cache", ttl=60)
        
        # Test set and get
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"
        
        # Test non-existent key
        assert cache.get("nonexistent") is None
        
        # Cleanup
        cache.clear()

class TestSearch:
    """Test search functionality."""
    
    def test_metadata_search(self):
        """Test metadata-based search."""
        from advanced_search import AdvancedSearchEngine
        
        # Mock vectorstore
        # Add proper test implementation
        pass

# Run tests with: pytest tests/ -v
```

**File mới: `tests/conftest.py`**
```/dev/null/tests/conftest.py#L1-30
import pytest
from pathlib import Path
import shutil

@pytest.fixture(scope="session")
def test_data_dir(tmp_path_factory):
    """Create temporary data directory for tests."""
    data_dir = tmp_path_factory.mktemp("test_data")
    
    # Create sample test file
    test_file = data_dir / "test.txt"
    test_file.write_text("This is a test document for testing.")
    
    yield data_dir
    
    # Cleanup
    shutil.rmtree(data_dir)

@pytest.fixture(scope="session")
def test_config():
    """Test configuration."""
    return {
        'EMBEDDING_MODEL': 'sentence-transformers/all-MiniLM-L6-v2',  # Smaller for tests
        'TOP_K': 3,
        'DEVICE': 'cpu'
    }

def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
```

---

## 📊 Performance Benchmarking

**File mới: `benchmark.py`**
```/dev/null/benchmark.py#L1-120
#!/usr/bin/env python3
"""
Performance benchmarking for RAG system
"""

import time
import statistics
from typing import List, Dict
import json
from datetime import datetime
from rag_pipeline import RAGPipeline
from pathlib import Path

class RAGBenchmark:
    """Benchmark RAG system performance."""
    
    def __init__(self, num_iterations: int = 5):
        self.num_iterations = num_iterations
        self.results = {}
        self.rag = None
    
    def setup(self):
        """Setup RAG pipeline."""
        print

## User

tiếp tục cho tôi
