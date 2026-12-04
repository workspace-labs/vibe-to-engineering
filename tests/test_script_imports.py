"""Check dependency direction for every packaged Python module, including imports inside functions."""
import ast
from pathlib import Path
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "vibe-to-engineering" / "scripts"


def package_imports():
    modules = {path.stem: path for path in SCRIPTS.glob("*.py")}
    graph = {name: set() for name in modules}
    for name, path in modules.items():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                dependencies = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                dependencies = [node.module] if node.module else [item.name for item in node.names]
            else:
                continue
            for dependency in dependencies:
                target = dependency.split(".", 1)[0]
                if target in modules:
                    graph[name].add(target)
    return graph


class ScriptImports(unittest.TestCase):
    def test_all_package_imports_are_acyclic(self):
        graph = package_imports()
        checked = set()

        def visit(name, path):
            if name in path:
                self.fail("Package import cycle: " + " -> ".join(path[path.index(name):] + [name]))
            if name not in checked:
                for dependency in sorted(graph[name]):
                    visit(dependency, path + [name])
                checked.add(name)

        for name in sorted(graph):
            visit(name, [])

    def test_final_verification_and_map_layout_are_independent(self):
        graph = package_imports()

        def reachable(name):
            found = set()
            remaining = [name]
            while remaining:
                current = remaining.pop()
                if current not in found:
                    found.add(current)
                    remaining.extend(graph[current])
            return found

        for module in ("checkpoint", "final_checkpoint"):
            self.assertEqual(reachable(module) & {"map_layout", "render_map", "render_pdf", "planstate"}, set(), module)
        self.assertNotIn("final_checkpoint", reachable("map_layout"))
