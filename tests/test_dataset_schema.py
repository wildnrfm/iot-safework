import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _model_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "MODEL_NAMES" for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError(f"MODEL_NAMES tidak ditemukan di {path}")


class DatasetSchemaTests(unittest.TestCase):
    def test_contoh_dataset_sama_dengan_prelabel_dan_siapkan_dataset(self):
        prelabel = _model_names(ROOT / "scripts" / "prelabel_gambar.py")
        siapkan = _model_names(ROOT / "scripts" / "siapkan_dataset_v3.py")
        entries = {}
        for line in (ROOT / "docs" / "local-dataset.example.yaml").read_text(encoding="utf-8").splitlines():
            match = re.match(r"^\s+(\d+):\s+([A-Za-z0-9_]+)\s*(?:#.*)?$", line)
            if match:
                entries[int(match.group(1))] = match.group(2)
        contoh = [entries[index] for index in sorted(entries)]
        self.assertEqual(len(prelabel), 14)
        self.assertEqual(prelabel, siapkan)
        self.assertEqual(prelabel, contoh)


if __name__ == "__main__":
    unittest.main()
