"""experiments.legal_graph - experimental, disabled by default.

H11-sec - this module's `LegalGraphRAG.load()` calls `pickle.load()` on a
caller-supplied path. With KB-side write primitives an attacker who can
plant a `.pkl` and trip a load gets RCE on import. Two-step containment:

  1. This package raises ImportError unless `ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1`
     is set, so production ingests cannot accidentally import it.
  2. The pickle call is annotated `# SAFETY:` so the threat model survives
     refactors. Operators who flip the flag must trust every `.pkl` path
     passed to `LegalGraphRAG.load()`.

Long-term: replace pickle with json (data is plain dicts of strings + a
networkx graph that is JSON-serialisable via node_link_data).
"""
import os

if os.getenv("ENABLE_EXPERIMENTAL_LEGAL_GRAPH") != "1":
    raise ImportError(
        "experiments.legal_graph is experimental and disabled by default. "
        "Set ENABLE_EXPERIMENTAL_LEGAL_GRAPH=1 to enable. "
        "WARNING: this module loads pickle files which can execute arbitrary "
        "code; do not enable in production with untrusted KB data."
    )
