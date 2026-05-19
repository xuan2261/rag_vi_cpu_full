"""
Legal Document Graph RAG for Vietnamese legal documents.
Builds knowledge graph from Dieu/Khoan/Muc structure.
"""
import logging
import pickle
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import networkx as nx
import numpy as np

logger = logging.getLogger(__name__)

# Legal entity patterns for Vietnamese documents
LEGAL_ENTITY_PATTERNS = {
    "dieu": re.compile(r"Điều\s+(\d+)\.?\s*([^\n]{0,100})", re.IGNORECASE),
    "khoan": re.compile(r"(\d+)\.\s+(?=[A-ZÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬĐÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴ])"),
    "diem": re.compile(r"([a-zđ])\)\s+"),
    "chuong": re.compile(r"Chương\s+([IVXLC]+|\d+)", re.IGNORECASE),
    "muc": re.compile(r"Mục\s+(\d+)", re.IGNORECASE),
    "phu_luc": re.compile(r"Phụ\s+lục\s+([IVXLC]+|\d+)", re.IGNORECASE),
}

# Cross-reference patterns
LEGAL_REF_PATTERNS = {
    "ref_dieu": re.compile(r"(?:theo|tại|quy định tại|căn cứ)\s+Điều\s+(\d+)", re.IGNORECASE),
    "ref_khoan_dieu": re.compile(r"khoản\s+(\d+)\s+Điều\s+(\d+)", re.IGNORECASE),
    "ref_diem_khoan_dieu": re.compile(r"điểm\s+([a-zđ])\s+khoản\s+(\d+)\s+Điều\s+(\d+)", re.IGNORECASE),
}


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
                parts = target_id.split("_")
                ref_type = parts[0]
                ref_value = parts[1] if len(parts) > 1 else ""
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
        embed_fn: Optional[Callable] = None,
        rag_logger: Optional[Any] = None
    ):
        """
        Build graph from list of chunks.

        Args:
            chunks: List of chunk dicts with 'text' and 'meta'
            embed_fn: Optional embedding function
            rag_logger: Optional logger
        """
        if rag_logger:
            rag_logger.info("GRAPH", f"Building legal graph from {len(chunks)} chunks")

        for i, chunk in enumerate(chunks):
            chunk_id = f"chunk_{i}"
            text = chunk.get("text", "")
            meta = chunk.get("meta", {})

            embedding = None
            if embed_fn:
                try:
                    embedding = embed_fn(text)
                except Exception as e:
                    logger.warning(f"Embedding failed for chunk {i}: {e}")

            self.add_chunk(chunk_id, text, embedding, meta)

            if rag_logger and (i + 1) % 500 == 0:
                rag_logger.info("GRAPH", f"Processed {i + 1}/{len(chunks)} chunks")

        if rag_logger:
            rag_logger.info(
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
        if not self._chunk_embeddings:
            return []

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

        # SAFETY: pickle.load executes arbitrary code on a malicious payload.
        # H11-sec - this module is gated behind ENABLE_EXPERIMENTAL_LEGAL_GRAPH
        # at __init__ import time. Operators who enable the flag accept that
        # `path` MUST come from a trusted source (graph snapshots written by
        # this same process). Never feed a user-uploaded `.pkl` here.
        with open(path, "rb") as f:
            data = pickle.load(f)  # SAFETY: see comment above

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
            try:
                idx = int(chunk_id.split("_")[1])
                if 0 <= idx < len(chunks):
                    graph_indices.add(idx)
            except (ValueError, IndexError):
                continue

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
