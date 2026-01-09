# Phase 3: Legal Document Graph RAG

## Context Links

- [Research: CRAG & Graph RAG](./research/researcher-02-crag-graph-rag.md)
- [Scout: RAG Pipeline](./scout/scout-01-rag-pipeline.md)
- [Main Plan](./plan.md)

## Overview

Implement Graph RAG for Vietnamese legal documents: parse Dieu/Khoan/Muc references, build in-memory NetworkX graph, extract entities from queries, retrieve graph neighborhoods, and merge with FAISS/BM25 results. Target: improve multi-hop legal reasoning and cross-reference retrieval.

## Key Insights from Research

1. **Vietnamese legal structure**: Dieu (Article), Khoan (Clause), Diem (Point), Chuong (Chapter), Phu luc (Annex)
2. **Cross-references**: "theo Dieu X", "tai khoan Y Dieu Z" patterns common
3. **NetworkX**: Adequate for <100k nodes, in-memory, no external DB needed
4. **K-hop expansion**: Find related chunks via graph traversal (2 hops default)
5. **Existing patterns**: `RE_ARTICLE`, `NEONODES` in `core/constants.py`

## Requirements

### Functional
- FR-1: Parse legal documents for Dieu/Khoan/Muc structure
- FR-2: Extract cross-references between legal entities
- FR-3: Build in-memory NetworkX graph during indexing
- FR-4: Extract legal entities from user queries
- FR-5: Retrieve graph neighborhood (k-hop expansion)
- FR-6: Merge graph results with FAISS/BM25 results
- FR-7: Persist graph to disk, reload on startup
- FR-8: Feature flag to enable/disable

### Non-Functional
- NFR-1: Graph build time <60s for 10k chunks
- NFR-2: Query latency increase <500ms
- NFR-3: Memory usage <100MB for graph
- NFR-4: Backwards compatible

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         INDEXING PHASE                                   │
│                                                                         │
│  ┌─────────────┐    ┌─────────────────┐    ┌─────────────────────────┐  │
│  │   Chunks    │───▶│ Entity Extractor│───▶│    NetworkX Graph       │  │
│  │  (existing) │    │                 │    │                         │  │
│  └─────────────┘    │ - RE_ARTICLE    │    │  Nodes:                 │  │
│                     │ - RE_SECTION    │    │  - chunk_id (text,emb)  │  │
│                     │ - ref patterns  │    │  - dieu_X               │  │
│                     └─────────────────┘    │  - khoan_X_dieu_Y       │  │
│                                            │                         │  │
│                                            │  Edges:                 │  │
│                                            │  - CONTAINS             │  │
│                                            │  - REFERENCES           │  │
│                                            └───────────┬─────────────┘  │
│                                                        │                │
│                                                        ▼                │
│                                            ┌─────────────────────────┐  │
│                                            │   Pickle to disk        │  │
│                                            │   legal_graph.pkl       │  │
│                                            └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                          QUERY PHASE                                     │
│                                                                         │
│  ┌─────────────┐                                                        │
│  │ User Query  │                                                        │
│  └──────┬──────┘                                                        │
│         │                                                               │
│         ▼                                                               │
│  ┌─────────────────┐     ┌─────────────────┐                           │
│  │ Entity Extract  │────▶│  Graph Lookup   │                           │
│  │ "Dieu 15"       │     │  Find node      │                           │
│  └─────────────────┘     └────────┬────────┘                           │
│                                   │                                     │
│                                   ▼                                     │
│                          ┌─────────────────┐                           │
│                          │  K-hop Expand   │                           │
│                          │  (2 hops)       │                           │
│                          └────────┬────────┘                           │
│                                   │                                     │
│         ┌─────────────────────────┼─────────────────────────┐          │
│         │                         │                         │          │
│         ▼                         ▼                         ▼          │
│  ┌─────────────┐          ┌─────────────┐          ┌─────────────┐     │
│  │ FAISS/BM25  │          │ Graph Nodes │          │   Merge     │     │
│  │  Results    │─────────▶│  (chunks)   │─────────▶│   (RRF)     │     │
│  └─────────────┘          └─────────────┘          └──────┬──────┘     │
│                                                           │            │
│                                                           ▼            │
│                                                    ┌─────────────┐     │
│                                                    │  Reranker   │     │
│                                                    └─────────────┘     │
└─────────────────────────────────────────────────────────────────────────┘
```

## Related Code Files

| File | Line | Function/Pattern | Integration |
|------|------|------------------|-------------|
| `core/constants.py` | 11 | `RE_ARTICLE` | Extend for graph extraction |
| `core/constants.py` | 12-13 | `RE_ANNEX`, `RE_SECTION` | Reuse patterns |
| `core/constants.py` | 38 | `NEONODES` | Legal entity types |
| `index_and_run.py` | 720-952 | `hybrid_search()` | Merge graph results here |
| `index_and_run.py` | ~300-400 | Index building | Add graph building |
| `core/chunking.py` | - | Chunk creation | Attach entity metadata |
| `core/config_values.py` | - | Config | Add graph config |
| `core/search.py` | 209-263 | `multi_hop_context()` | Reference for multi-source |

## Implementation Steps

### Step 1: Add Configuration (core/config_values.py)

```python
# Line ~75, after CRAG config
self.USE_GRAPH_RAG = self._safe_bool("USE_GRAPH_RAG", False)
self.GRAPH_HOPS = self._safe_int("GRAPH_HOPS", 2)
self.GRAPH_TOP_K = self._safe_int("GRAPH_TOP_K", 5)
self.GRAPH_MERGE_WEIGHT = self._safe_float("GRAPH_MERGE_WEIGHT", 0.3)  # 30% graph, 70% FAISS/BM25
```

### Step 2: Extend Legal Patterns (core/constants.py)

```python
# Add after line 13 (RE_SECTION)

# Extended patterns for Graph RAG
LEGAL_ENTITY_PATTERNS = {
    "dieu": re.compile(r"Điều\s+(\d+)\.?\s*([^\n]{0,100})"),
    "khoan": re.compile(r"(\d+)\.\s+(?=[A-ZÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬ])"),
    "diem": re.compile(r"([a-zđ])\)\s+"),
    "chuong": re.compile(r"Chương\s+([IVXLC]+|\d+)"),
    "muc": re.compile(r"Mục\s+(\d+)"),
    "phu_luc": re.compile(r"Phụ\s+lục\s+([IVXLC]+|\d+)", re.IGNORECASE),
}

# Cross-reference patterns
LEGAL_REF_PATTERNS = {
    "ref_dieu": re.compile(r"(?:theo|tại|quy định tại|căn cứ)\s+Điều\s+(\d+)"),
    "ref_khoan_dieu": re.compile(r"khoản\s+(\d+)\s+Điều\s+(\d+)"),
    "ref_diem_khoan_dieu": re.compile(r"điểm\s+([a-zđ])\s+khoản\s+(\d+)\s+Điều\s+(\d+)"),
}
```

### Step 3: Create Graph RAG Module (core/legal_graph.py)

```python
"""
Legal Document Graph RAG for Vietnamese legal documents.
Builds knowledge graph from Dieu/Khoan/Muc structure.
"""
import pickle
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import networkx as nx
import numpy as np

from .constants import (
    LEGAL_ENTITY_PATTERNS,
    LEGAL_REF_PATTERNS,
    RE_ARTICLE,
    RE_SECTION,
)


class LegalGraphRAG:
    """
    In-memory knowledge graph for Vietnamese legal documents.
    """

    def __init__(self):
        self.graph = nx.DiGraph()
        self._chunk_embeddings: Dict[str, np.ndarray] = {}

    def extract_entities(self, text: str) -> List[Dict]:
        """
        Extract legal entities from text.

        Returns:
            List of dicts with type, value, span, context
        """
        entities = []

        for etype, pattern in LEGAL_ENTITY_PATTERNS.items():
            for match in pattern.finditer(text):
                entities.append({
                    "type": etype,
                    "value": match.group(1),
                    "span": (match.start(), match.end()),
                    "full_match": match.group(0),
                    "context": text[max(0, match.start()-30):match.end()+30]
                })

        return entities

    def extract_references(self, text: str) -> List[Dict]:
        """
        Extract cross-references from text.

        Returns:
            List of dicts with ref_type, target_entity
        """
        references = []

        for ref_type, pattern in LEGAL_REF_PATTERNS.items():
            for match in pattern.finditer(text):
                if ref_type == "ref_dieu":
                    references.append({
                        "type": ref_type,
                        "target": f"dieu_{match.group(1)}",
                        "span": (match.start(), match.end())
                    })
                elif ref_type == "ref_khoan_dieu":
                    references.append({
                        "type": ref_type,
                        "target": f"khoan_{match.group(1)}_dieu_{match.group(2)}",
                        "parent": f"dieu_{match.group(2)}",
                        "span": (match.start(), match.end())
                    })
                elif ref_type == "ref_diem_khoan_dieu":
                    references.append({
                        "type": ref_type,
                        "target": f"diem_{match.group(1)}_khoan_{match.group(2)}_dieu_{match.group(3)}",
                        "parent": f"dieu_{match.group(3)}",
                        "span": (match.start(), match.end())
                    })

        return references

    def add_chunk(
        self,
        chunk_id: str,
        text: str,
        embedding: Optional[np.ndarray] = None,
        metadata: Optional[Dict] = None
    ):
        """
        Add a chunk node and its extracted entities to graph.
        """
        # Add chunk node
        self.graph.add_node(
            chunk_id,
            type="chunk",
            text=text[:500],  # Store truncated text
            meta=metadata or {}
        )

        if embedding is not None:
            self._chunk_embeddings[chunk_id] = embedding

        # Extract and add entity nodes
        entities = self.extract_entities(text)
        for ent in entities:
            ent_id = f"{ent['type']}_{ent['value']}"

            if not self.graph.has_node(ent_id):
                self.graph.add_node(
                    ent_id,
                    type=ent["type"],
                    value=ent["value"]
                )

            # Edge: chunk CONTAINS entity
            self.graph.add_edge(chunk_id, ent_id, rel="CONTAINS")

        # Extract and add reference edges
        references = self.extract_references(text)
        for ref in references:
            target_id = ref["target"]

            # Ensure target node exists (may reference external article)
            if not self.graph.has_node(target_id):
                # Parse type from ID
                ref_type = target_id.split("_")[0]
                ref_value = target_id.split("_")[1]
                self.graph.add_node(
                    target_id,
                    type=ref_type,
                    value=ref_value,
                    external=True  # Mark as external reference
                )

            # Edge: chunk REFERENCES entity
            self.graph.add_edge(chunk_id, target_id, rel="REFERENCES")

    def build_from_chunks(
        self,
        chunks: List[Dict],
        embed_fn=None,
        logger=None
    ):
        """
        Build graph from list of chunks.

        Args:
            chunks: List of chunk dicts with 'text' and 'meta'
            embed_fn: Optional embedding function
            logger: Optional logger
        """
        if logger:
            logger.info("GRAPH", f"Building legal graph from {len(chunks)} chunks")

        for i, chunk in enumerate(chunks):
            chunk_id = f"chunk_{i}"
            text = chunk.get("text", "")
            meta = chunk.get("meta", {})

            embedding = None
            if embed_fn:
                embedding = embed_fn(text)

            self.add_chunk(chunk_id, text, embedding, meta)

            if logger and (i + 1) % 500 == 0:
                logger.info("GRAPH", f"Processed {i + 1}/{len(chunks)} chunks")

        if logger:
            logger.info(
                "GRAPH",
                f"Graph built: {self.graph.number_of_nodes()} nodes, "
                f"{self.graph.number_of_edges()} edges"
            )

    def get_chunk_neighbors(
        self,
        chunk_id: str,
        hops: int = 2
    ) -> Set[str]:
        """
        Get all chunk nodes within k hops of a chunk.
        """
        if not self.graph.has_node(chunk_id):
            return set()

        # BFS to find all nodes within k hops
        neighbors = nx.single_source_shortest_path_length(
            self.graph.to_undirected(),
            chunk_id,
            cutoff=hops
        )

        # Filter to chunk nodes only
        chunk_neighbors = {
            n for n in neighbors.keys()
            if self.graph.nodes[n].get("type") == "chunk"
        }

        return chunk_neighbors

    def get_entity_chunks(self, entity_id: str) -> Set[str]:
        """
        Get all chunks that contain or reference an entity.
        """
        if not self.graph.has_node(entity_id):
            return set()

        chunks = set()

        # Chunks that contain this entity (predecessors)
        for pred in self.graph.predecessors(entity_id):
            if self.graph.nodes[pred].get("type") == "chunk":
                chunks.add(pred)

        # Also check successors (for bidirectional traversal)
        for succ in self.graph.successors(entity_id):
            if self.graph.nodes[succ].get("type") == "chunk":
                chunks.add(succ)

        return chunks

    def query_by_entities(
        self,
        entity_ids: List[str],
        hops: int = 2
    ) -> List[str]:
        """
        Find relevant chunks by entity IDs with k-hop expansion.

        Args:
            entity_ids: List of entity IDs to search (e.g., ["dieu_15", "dieu_20"])
            hops: Number of hops for expansion

        Returns:
            List of chunk IDs sorted by relevance
        """
        all_chunks = set()

        for ent_id in entity_ids:
            # Get chunks directly related to entity
            direct_chunks = self.get_entity_chunks(ent_id)
            all_chunks.update(direct_chunks)

            # Expand each chunk by k hops
            for chunk_id in list(direct_chunks):
                neighbors = self.get_chunk_neighbors(chunk_id, hops=hops)
                all_chunks.update(neighbors)

        return list(all_chunks)

    def query_by_embedding(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        hops: int = 2
    ) -> List[Tuple[str, float]]:
        """
        Find relevant chunks by embedding similarity + graph expansion.

        Args:
            query_embedding: Query embedding vector
            top_k: Number of seed chunks
            hops: Expansion hops

        Returns:
            List of (chunk_id, score) tuples
        """
        # Step 1: Find seed chunks by embedding similarity
        similarities = []
        for chunk_id, emb in self._chunk_embeddings.items():
            sim = np.dot(query_embedding, emb) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(emb) + 1e-8
            )
            similarities.append((chunk_id, float(sim)))

        similarities.sort(key=lambda x: -x[1])
        seeds = similarities[:top_k]

        # Step 2: Expand via graph
        expanded = set()
        for chunk_id, _ in seeds:
            neighbors = self.get_chunk_neighbors(chunk_id, hops=hops)
            expanded.update(neighbors)

        # Step 3: Re-rank expanded set by similarity
        ranked = []
        for chunk_id in expanded:
            if chunk_id in self._chunk_embeddings:
                emb = self._chunk_embeddings[chunk_id]
                sim = np.dot(query_embedding, emb) / (
                    np.linalg.norm(query_embedding) * np.linalg.norm(emb) + 1e-8
                )
                ranked.append((chunk_id, float(sim)))

        ranked.sort(key=lambda x: -x[1])
        return ranked[:top_k * 2]

    def save(self, path: Path):
        """Save graph to pickle file."""
        data = {
            "graph": self.graph,
            "embeddings": self._chunk_embeddings
        }
        with open(path, "wb") as f:
            pickle.dump(data, f)

    def load(self, path: Path) -> bool:
        """Load graph from pickle file."""
        if not path.exists():
            return False

        with open(path, "rb") as f:
            data = pickle.load(f)

        self.graph = data["graph"]
        self._chunk_embeddings = data.get("embeddings", {})
        return True

    def stats(self) -> Dict:
        """Return graph statistics."""
        node_types = {}
        for _, data in self.graph.nodes(data=True):
            ntype = data.get("type", "unknown")
            node_types[ntype] = node_types.get(ntype, 0) + 1

        edge_types = {}
        for _, _, data in self.graph.edges(data=True):
            etype = data.get("rel", "unknown")
            edge_types[etype] = edge_types.get(etype, 0) + 1

        return {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "node_types": node_types,
            "edge_types": edge_types,
            "embeddings_count": len(self._chunk_embeddings)
        }


def extract_query_entities(query: str) -> List[str]:
    """
    Extract legal entity IDs from user query.

    Args:
        query: User query string

    Returns:
        List of entity IDs (e.g., ["dieu_15", "khoan_2_dieu_15"])
    """
    entities = []

    # Match "Dieu X"
    for match in re.finditer(r"[Đđ]iều\s+(\d+)", query, re.IGNORECASE):
        entities.append(f"dieu_{match.group(1)}")

    # Match "khoan X Dieu Y"
    for match in re.finditer(
        r"khoản\s+(\d+)\s+[Đđ]iều\s+(\d+)",
        query,
        re.IGNORECASE
    ):
        entities.append(f"khoan_{match.group(1)}_dieu_{match.group(2)}")
        # Also add parent Dieu
        entities.append(f"dieu_{match.group(2)}")

    # Match "Chuong X"
    for match in re.finditer(r"[Cc]hương\s+([IVXLC]+|\d+)", query):
        entities.append(f"chuong_{match.group(1)}")

    # Match "Phu luc X"
    for match in re.finditer(
        r"[Pp]hụ\s+lục\s+([IVXLC]+|\d+)",
        query,
        re.IGNORECASE
    ):
        entities.append(f"phu_luc_{match.group(1)}")

    return list(set(entities))


def merge_graph_with_hybrid(
    graph_chunks: List[str],
    hybrid_results: List[Dict],
    chunks: List[Dict],
    graph_weight: float = 0.3,
    top_n: int = 10
) -> List[Dict]:
    """
    Merge graph retrieval results with hybrid search results.

    Args:
        graph_chunks: Chunk IDs from graph retrieval
        hybrid_results: Results from hybrid_search
        chunks: Full chunks list for ID mapping
        graph_weight: Weight for graph results in merge
        top_n: Number of results to return

    Returns:
        Merged and deduplicated result list
    """
    # Convert graph chunk IDs to indices
    graph_indices = set()
    for chunk_id in graph_chunks:
        if chunk_id.startswith("chunk_"):
            idx = int(chunk_id.split("_")[1])
            if 0 <= idx < len(chunks):
                graph_indices.add(idx)

    # Score documents
    doc_scores: Dict[int, Tuple[float, Dict]] = {}

    # Add hybrid results
    for rank, doc in enumerate(hybrid_results):
        # Find chunk index from meta
        idx = doc.get("meta", {}).get("order", -1)
        if idx >= 0:
            # RRF-style scoring for hybrid
            hybrid_score = 1.0 / (60 + rank + 1)
            if idx in doc_scores:
                doc_scores[idx] = (
                    doc_scores[idx][0] + (1 - graph_weight) * hybrid_score,
                    doc
                )
            else:
                doc_scores[idx] = ((1 - graph_weight) * hybrid_score, doc)

    # Add graph results
    for rank, idx in enumerate(graph_indices):
        if idx < len(chunks):
            graph_score = 1.0 / (60 + rank + 1)
            if idx in doc_scores:
                doc_scores[idx] = (
                    doc_scores[idx][0] + graph_weight * graph_score,
                    doc_scores[idx][1]
                )
            else:
                doc_scores[idx] = (graph_weight * graph_score, chunks[idx])

    # Sort by combined score
    sorted_docs = sorted(
        doc_scores.values(),
        key=lambda x: x[0],
        reverse=True
    )

    return [doc for _, doc in sorted_docs[:top_n]]
```

### Step 4: Integrate Graph Building into Indexing (index_and_run.py)

```python
# At imports section (~line 50)
from core.legal_graph import LegalGraphRAG, extract_query_entities, merge_graph_with_hybrid

# In index building section (around line 300-400), after chunks are created:
# Add after FAISS index building:

if config.USE_GRAPH_RAG:
    rag_logger.info("INDEX", "Building legal knowledge graph...")
    legal_graph = LegalGraphRAG()
    legal_graph.build_from_chunks(
        chunks,
        embed_fn=lambda t: emb_model.encode([t], normalize_embeddings=True)[0],
        logger=rag_logger
    )

    graph_path = config.INDEX_DIR / kb_name / "legal_graph.pkl"
    legal_graph.save(graph_path)
    rag_logger.info("INDEX", f"Legal graph saved: {legal_graph.stats()}")
```

### Step 5: Integrate Graph Query into hybrid_search (index_and_run.py)

```python
# In hybrid_search or main query flow, after initial retrieval:
# Around line 950 (after hybrid_search, before rerank)

if config.USE_GRAPH_RAG and legal_graph is not None:
    # Extract entities from query
    query_entities = extract_query_entities(query)

    if query_entities:
        rag_logger.step_debugging(f"Graph query entities: {query_entities}")

        # Get graph results
        graph_chunks = legal_graph.query_by_entities(
            query_entities,
            hops=config.GRAPH_HOPS
        )

        # Merge with hybrid results
        items = merge_graph_with_hybrid(
            graph_chunks=graph_chunks,
            hybrid_results=items,
            chunks=chunks,
            graph_weight=config.GRAPH_MERGE_WEIGHT,
            top_n=top_k * 2
        )

        rag_logger.step_debugging(
            f"Graph merged: {len(graph_chunks)} graph chunks + hybrid"
        )
```

### Step 6: Load Graph on Startup

```python
# In load_index function or startup:
def load_legal_graph(kb_name: str) -> Optional[LegalGraphRAG]:
    """Load legal graph for a knowledge base."""
    if not config.USE_GRAPH_RAG:
        return None

    graph_path = config.INDEX_DIR / kb_name / "legal_graph.pkl"
    graph = LegalGraphRAG()

    if graph.load(graph_path):
        rag_logger.info("GRAPH", f"Loaded legal graph: {graph.stats()}")
        return graph

    rag_logger.warning("GRAPH", f"No graph found at {graph_path}")
    return None
```

### Step 7: Add Debug Breakpoints

```python
# In graph query flow:
rag_debugger.breakpoint(
    "graph_rag",
    session_id=session_id,
    query=query,
    extracted_entities=query_entities,
    graph_chunks_count=len(graph_chunks),
    graph_stats=legal_graph.stats() if legal_graph else None
)
```

### Step 8: Add Tests (tests/test_legal_graph.py)

```python
import pytest
import numpy as np
from core.legal_graph import (
    LegalGraphRAG,
    extract_query_entities,
    merge_graph_with_hybrid
)

def test_entity_extraction():
    """Test Vietnamese legal entity extraction"""
    graph = LegalGraphRAG()
    text = "Theo Điều 15. Điều kiện bổ nhiệm giảng viên, khoản 2 quy định..."

    entities = graph.extract_entities(text)

    assert len(entities) >= 1
    assert any(e["type"] == "dieu" and e["value"] == "15" for e in entities)

def test_reference_extraction():
    """Test cross-reference extraction"""
    graph = LegalGraphRAG()
    text = "Căn cứ Điều 20, theo quy định tại khoản 3 Điều 15..."

    refs = graph.extract_references(text)

    assert len(refs) >= 2
    targets = [r["target"] for r in refs]
    assert "dieu_20" in targets
    assert "khoan_3_dieu_15" in targets

def test_query_entity_extraction():
    """Test entity extraction from user query"""
    query = "Điều kiện theo Điều 15 khoản 2 là gì?"

    entities = extract_query_entities(query)

    assert "dieu_15" in entities
    assert "khoan_2_dieu_15" in entities

def test_graph_build_and_query():
    """Test graph building and querying"""
    graph = LegalGraphRAG()

    chunks = [
        {"text": "Điều 15. Tiêu chuẩn giảng viên...", "meta": {"source": "doc1"}},
        {"text": "Theo quy định tại Điều 15, giảng viên cần...", "meta": {"source": "doc2"}},
        {"text": "Điều 20. Quy trình bổ nhiệm...", "meta": {"source": "doc3"}},
    ]

    graph.build_from_chunks(chunks)

    # Query for Dieu 15 related chunks
    results = graph.query_by_entities(["dieu_15"], hops=1)

    assert len(results) >= 2  # chunk_0 and chunk_1 both reference Dieu 15

def test_merge_graph_hybrid():
    """Test merging graph results with hybrid results"""
    graph_chunks = ["chunk_0", "chunk_2"]
    hybrid_results = [
        {"meta": {"source": "doc1", "order": 1}, "text": "hybrid 1"},
        {"meta": {"source": "doc2", "order": 0}, "text": "hybrid 2"},
    ]
    chunks = [
        {"text": "chunk 0", "meta": {"source": "doc0"}},
        {"text": "chunk 1", "meta": {"source": "doc1"}},
        {"text": "chunk 2", "meta": {"source": "doc2"}},
    ]

    merged = merge_graph_with_hybrid(
        graph_chunks, hybrid_results, chunks,
        graph_weight=0.3, top_n=5
    )

    assert len(merged) >= 2
```

## Todo List

- [ ] Extend `core/constants.py` with LEGAL_ENTITY_PATTERNS and LEGAL_REF_PATTERNS
- [ ] Create `core/legal_graph.py` module with LegalGraphRAG class
- [ ] Add config values to `core/config_values.py`
- [ ] Integrate graph building into indexing pipeline
- [ ] Integrate graph query into hybrid_search/query flow
- [ ] Add graph loading on startup
- [ ] Add debug breakpoints for tracing
- [ ] Create unit tests for graph functions
- [ ] Performance testing: graph build time, query latency
- [ ] Memory profiling for large KBs

## Success Criteria

| Criterion | Measurement | Target |
|-----------|-------------|--------|
| Feature works | Unit tests pass | 100% |
| Build time | 10k chunks | <60s |
| Query latency | Per-query increase | <500ms |
| Memory usage | Graph for 10k chunks | <100MB |
| Cross-ref retrieval | Manual eval on legal queries | 20%+ improvement |
| No regressions | Existing 156 tests pass | 100% |

## Risk Assessment

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| Regex misses entities | Medium | Medium | Comprehensive pattern testing |
| Graph too large for memory | High | Low | Limit node storage, lazy loading |
| Entity extraction errors | Medium | Medium | Fallback to pure hybrid search |
| Pickle security risk | Low | Low | Only load from trusted paths |
| Graph stale after KB update | Medium | Medium | Rebuild on index rebuild |

## Security Considerations

1. **Pickle safety**: Only load graphs from trusted index directories
2. **Path validation**: Validate graph file paths before loading
3. **Memory limits**: Cap graph size, reject if too large
4. **Input sanitization**: Sanitize query before entity extraction

## Performance Optimization

1. **Lazy embedding storage**: Don't store embeddings in graph if not needed
2. **Batch entity extraction**: Process chunks in batches
3. **Graph pruning**: Remove low-degree entity nodes
4. **Incremental updates**: Add chunks without full rebuild (future)
5. **Async graph query**: Non-blocking graph traversal

## Interaction with Phase 1 & 2

- Phase 1 (RAG Fusion): Graph results can be fused with RRF alongside hybrid variants
- Phase 2 (CRAG): Graph-retrieved docs also go through CRAG evaluation
- Combined flow: Query -> RAG Fusion -> Graph Merge -> Rerank -> CRAG -> Generate

## Unresolved Questions

1. **Graph scope**: Build separate graph per KB or unified graph?
2. **Embedding storage**: Store in graph or reference external index?
3. **Entity normalization**: How to handle "Điều 15" vs "điều 15" vs "ĐIỀU 15"?
4. **Cross-document references**: Handle refs to docs in different KBs?
5. **Graph versioning**: How to handle schema changes?
6. **Rebuild trigger**: When to rebuild graph (on every index, on-demand)?
