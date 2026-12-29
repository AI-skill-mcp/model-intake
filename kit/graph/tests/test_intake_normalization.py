"""批量模型实际 I/O 与权限字段的归一化回归检查。"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from etl.config import Paths
from etl.graph_builder import build_graph
from etl.normalize import infer_file_types


class IntakeNormalizationTests(unittest.TestCase):
    def test_distinct_file_types(self):
        for text, expected in [
            ('FASTQ .fastq.gz', {'fastq'}),
            ('JSONL', {'jsonl'}),
            ('JSON + JSONL', {'json', 'jsonl'}),
            ('H5AD (AnnData)', {'h5ad'}),
            ('mmCIF + PDB', {'mmcif', 'pdb'}),
            ('Arrow + NPY', {'arrow', 'npy'}),
            ('embedding tensors', set()),
        ]:
            with self.subTest(text=text):
                self.assertEqual(set(infer_file_types(text)), expected)

    def test_workspace_registry_is_authoritative(self):
        with tempfile.TemporaryDirectory() as tmp:
            mapping = Path(tmp) / 'mappings'
            mapping.mkdir()
            (mapping / 'format-keywords.yaml').write_text(
                'keywords:\n  - keyword: specialformat\n    format_id: special\n'
            )
            with patch.dict(os.environ, {'GRAPH_DB_ROOT': tmp}):
                self.assertEqual(infer_file_types('specialformat'), ['special'])
                self.assertEqual(infer_file_types('FASTA'), [])

    def test_template_boolean_and_conditional_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bio = root / 'bioinformatics'
            models = bio / 'model' / 'protein'
            models.mkdir(parents=True)
            for mid, value in [('open', 'true（代码与权重）'),
                               ('research', 'false（非商业）'),
                               ('unspecified', 'None'),
                               ('conditional', '有条件：依许可使用')]:
                (models / f'{mid}.md').write_text(
                    f'# {mid}\n\n' + '用于回归检查权限值的模型说明。' * 4 + '\n\n'
                    f'| `model_id` | {mid} |\n| `name` | {mid} |\n'
                    f'| `commercial_use` | {value} |\n'
                )
            paths = Paths(root, bio, root / 'data', root / 'schema',
                          root / 'mappings', root / 'overrides')
            nodes, _, _, _ = build_graph(paths)
            permissions = {n['model_id']: n['commercial_use']
                           for n in nodes.values() if n['node_type'] == 'Model'}
            self.assertEqual(permissions, {'open': 'allowed', 'research': 'denied',
                                           'conditional': 'restricted', 'unspecified': 'unknown'})


if __name__ == '__main__':
    unittest.main()
