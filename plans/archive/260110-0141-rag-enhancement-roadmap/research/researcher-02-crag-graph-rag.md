# CRAG-Lite & Graph RAG Research Report

**Date:** 2026-01-10 | **ID:** researcher-02-crag-graph-rag

---

## 1. CRAG-Lite: Offline Relevance Evaluation

### Core Concept
CRAG (Corrective RAG) adds feedback loop to evaluate retrieved documents before generation. For offline systems, skip web search fallback - use only LLM-based grading + query rewriting.

### Architecture Flow
```
Query → Retrieve → Grade Documents → [Relevant?] → Generate
                         ↓ No
                   Rewrite Query → Re-retrieve → Generate
```

### LLM Relevance Scoring (0-1 Scale)

```python
RELEVANCE_PROMPT = """Score document relevance to query (0.0-1.0).
Query: {query}
Document: {doc_text}

Criteria:
- 1.0: Directly answers query
- 0.7-0.9: Contains relevant info
- 0.4-0.6: Partially relevant
- 0.1-0.3: Tangentially related
- 0.0: Irrelevant

Output JSON: {{"score": float, "reason": "brief"}}"""

def grade_relevance(llm, query: str, doc: str) -> float:
    """LLM-based relevance scoring."""
    response = llm(RELEVANCE_PROMPT.format(query=query, doc_text=doc[:1500]))
    try:
        result = json.loads(response)
        return float(result.get("score", 0.5))
    except:
        return 0.5  # Default mid-score on parse failure

def crag_lite_filter(llm, query: str, docs: list, threshold: float = 0.5) -> list:
    """Filter docs by relevance, rewrite query if all fail."""
    scored = [(doc, grade_relevance(llm, query, doc["text"])) for doc in docs]
    relevant = [(d, s) for d, s in scored if s >= threshold]

    if not relevant:
        # Query rewriting fallback (no web search)
        rewritten = rewrite_query(llm, query)
        return None, rewritten  # Signal to re-retrieve

    return sorted(relevant, key=lambda x: -x[1]), None
```

### Query Rewriting (Offline Fallback)

```python
REWRITE_PROMPT = """Rewrite query for better document retrieval.
Original: {query}
Issues: Retrieved documents were irrelevant.

Generate 2-3 alternative phrasings focusing on:
- Different keywords
- Broader/narrower scope
- Vietnamese legal terminology (Điều, Khoản, quy định)

Output JSON: {{"rewrites": ["query1", "query2"]}}"""
```

---

## 2. Graph RAG with NetworkX

### Knowledge Graph Structure for Legal Docs

```python
import networkx as nx
from typing import Dict, List, Tuple

class LegalGraphRAG:
    def __init__(self):
        self.graph = nx.DiGraph()

    def add_legal_entity(self, entity_id: str, entity_type: str,
                         text: str, embedding: np.ndarray):
        """Add legal structure node."""
        self.graph.add_node(entity_id,
            type=entity_type,      # Điều, Khoản, Điểm, Chương
            text=text,
            embedding=embedding,
            doc_source=None)

    def add_relationship(self, src: str, dst: str, rel_type: str):
        """Add edge: CONTAINS, REFERENCES, AMENDS, etc."""
        self.graph.add_edge(src, dst, relationship=rel_type)
```

### Vietnamese Legal Entity Extraction

Existing patterns in `core/constants.py`:
```python
RE_ARTICLE = re.compile(r"(?m)^Điều\s+(\d+)\.")
RE_SECTION = re.compile(r"(?m)^(Chương|Mục)\s+(\d+)")
NEONODES = ["Điều", "Khoản", "Điểm", "Phụ lục", "Chương"]
```

Extended extraction:
```python
import re

LEGAL_PATTERNS = {
    "dieu": re.compile(r"Điều\s+(\d+)\.?\s*([^\n]{0,100})"),
    "khoan": re.compile(r"(\d+)\.\s+(?=[A-ZÀÁẢÃẠ])"),  # Khoản numbered
    "diem": re.compile(r"([a-zđ])\)\s+"),              # Điểm lettered
    "chuong": re.compile(r"Chương\s+([IVXLC]+|\d+)"),
    "muc": re.compile(r"Mục\s+(\d+)"),
    "phu_luc": re.compile(r"Phụ\s+lục\s+([IVXLC]+|\d+)", re.IGNORECASE),
    # Cross-references
    "ref_dieu": re.compile(r"(?:theo|tại|quy định tại)\s+Điều\s+(\d+)"),
    "ref_khoan": re.compile(r"khoản\s+(\d+)\s+Điều\s+(\d+)"),
}

def extract_legal_entities(text: str) -> List[Dict]:
    """Extract Vietnamese legal structure entities."""
    entities = []

    for etype, pattern in LEGAL_PATTERNS.items():
        for match in pattern.finditer(text):
            entities.append({
                "type": etype,
                "value": match.group(1),
                "span": (match.start(), match.end()),
                "context": text[max(0,match.start()-50):match.end()+50]
            })
    return entities

def build_legal_graph(chunks: List[Dict], embed_fn) -> nx.DiGraph:
    """Build graph from chunked legal documents."""
    G = nx.DiGraph()

    for chunk in chunks:
        text = chunk["text"]
        chunk_id = chunk.get("id", hash(text))

        # Add chunk as node
        G.add_node(chunk_id,
            type="chunk",
            text=text,
            embedding=embed_fn(text),
            meta=chunk.get("meta", {}))

        # Extract and link entities
        entities = extract_legal_entities(text)
        for ent in entities:
            ent_id = f"{ent['type']}_{ent['value']}"
            if not G.has_node(ent_id):
                G.add_node(ent_id, type=ent["type"], value=ent["value"])
            G.add_edge(chunk_id, ent_id, rel="CONTAINS")

        # Cross-reference edges
        refs = LEGAL_PATTERNS["ref_dieu"].findall(text)
        for ref_num in refs:
            ref_id = f"dieu_{ref_num}"
            G.add_edge(chunk_id, ref_id, rel="REFERENCES")

    return G
```

---

## 3. Graph Neighborhood Retrieval

### Algorithm: K-Hop Expansion

```python
def graph_retrieve(G: nx.DiGraph, query_embedding: np.ndarray,
                   top_k: int = 5, hops: int = 2) -> List[str]:
    """Retrieve nodes via embedding similarity + graph expansion."""

    # Step 1: Find seed nodes by embedding similarity
    chunk_nodes = [n for n, d in G.nodes(data=True) if d.get("type") == "chunk"]
    similarities = []

    for node in chunk_nodes:
        emb = G.nodes[node].get("embedding")
        if emb is not None:
            sim = np.dot(query_embedding, emb) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(emb) + 1e-8)
            similarities.append((node, sim))

    seeds = sorted(similarities, key=lambda x: -x[1])[:top_k]

    # Step 2: Expand via graph neighborhood
    expanded = set()
    for seed_node, _ in seeds:
        # BFS k-hop expansion
        neighbors = nx.single_source_shortest_path_length(G, seed_node, cutoff=hops)
        expanded.update(neighbors.keys())

    # Step 3: Filter to chunk nodes, re-rank
    result_chunks = [n for n in expanded if G.nodes[n].get("type") == "chunk"]

    # Re-rank expanded set by similarity
    ranked = []
    for node in result_chunks:
        emb = G.nodes[node].get("embedding")
        if emb is not None:
            sim = np.dot(query_embedding, emb) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(emb) + 1e-8)
            ranked.append((node, sim))

    return [n for n, _ in sorted(ranked, key=lambda x: -x[1])[:top_k * 2]]
```

### Community-Based Retrieval (Optional)

```python
from networkx.algorithms.community import louvain_communities

def build_communities(G: nx.DiGraph) -> Dict[str, int]:
    """Detect communities for summary-based retrieval."""
    # Convert to undirected for community detection
    G_undirected = G.to_undirected()
    communities = louvain_communities(G_undirected, seed=42)

    node_to_community = {}
    for idx, comm in enumerate(communities):
        for node in comm:
            node_to_community[node] = idx

    return node_to_community
```

---

## 4. Integration Pattern

```python
class EnhancedRAG:
    def __init__(self, llm, embedder, chunks):
        self.llm = llm
        self.embedder = embedder
        self.graph = build_legal_graph(chunks, embedder.encode)
        self.relevance_threshold = 0.5

    def query(self, question: str, max_retries: int = 2) -> str:
        query_emb = self.embedder.encode(question)

        for attempt in range(max_retries):
            # Graph-based retrieval
            nodes = graph_retrieve(self.graph, query_emb, top_k=5, hops=2)
            docs = [self.graph.nodes[n]["text"] for n in nodes]

            # CRAG-lite filtering
            relevant, rewrite = crag_lite_filter(
                self.llm, question,
                [{"text": d} for d in docs],
                self.relevance_threshold
            )

            if relevant:
                context = "\n\n".join([d["text"] for d, _ in relevant[:3]])
                return self.llm.generate(question, context)

            # Query rewriting for next attempt
            if rewrite:
                question = rewrite[0]
                query_emb = self.embedder.encode(question)

        return "Không tìm thấy thông tin phù hợp."
```

---

## 5. CPU-Friendly Optimizations

| Component | Optimization |
|-----------|-------------|
| Embedding | Use `all-MiniLM-L6-v2` or Vietnamese `bkai-nsl` |
| Graph ops | NetworkX adequate for <100k nodes |
| LLM grading | Batch multiple docs in single call |
| Caching | LRU cache for repeated queries |
| Persistence | `pickle` graph, reload on startup |

---

## Sources

- [Medium - CRAG Implementation](https://medium.com)
- [Meilisearch RAG Guide](https://meilisearch.com)
- [Analytics Vidhya - CRAG](https://analyticsvidhya.com)
- [Salfati Group - Graph RAG](https://salfati.group)
- [arXiv - Vietnamese NER](https://arxiv.org)

---

## Unresolved Questions

1. Optimal relevance threshold for Vietnamese legal docs (0.5 default, needs tuning)
2. Graph persistence format - pickle vs JSON for portability
3. Community summarization: worth the complexity for <10k chunks?
4. LLM grading latency impact on response time (batch vs sequential)
