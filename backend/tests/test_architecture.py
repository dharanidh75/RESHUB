"""Low-cost dependency checks for M1 layer boundaries."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Boundaries(unittest.TestCase):
    def test_no_controller_or_graph_database_queries(self):
        for path in [*ROOT.glob("routers/*.py"), ROOT / "agents/graph.py"]:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    if node.value.id in ("db", "session"):
                        self.assertNotIn(node.attr, {"query", "execute", "scalar", "scalars",
                                                     "commit", "rollback", "add", "delete"},
                                         f"{path.name}:{node.lineno}")

    def test_http_independent_services(self):
        for path in [*ROOT.glob("*_service.py"), *ROOT.glob("*_repository.py")]:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn((node.module or "").split(".")[0], {"routers","fastapi","starlette"},
                                     f"{path.name}:{node.lineno}")

    def test_agent_and_document_boundaries(self):
        for file in ["agents/graph.py", "agents/item_tools.py", "agents/classifier.py", "routers/document.py"]:
            for node in ast.walk(ast.parse((ROOT / file).read_text(encoding="utf8"))):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                    for name in names:
                        self.assertFalse(name.endswith("_repository") or name.split(".")[0] in
                                         {"chromadb", "groq", "duckduckgo_search", "sqlalchemy"} or
                                         name == "rag.chroma_store", f"{file}:{node.lineno}")
