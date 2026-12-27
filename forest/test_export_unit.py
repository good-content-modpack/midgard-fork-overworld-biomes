import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import generate


class ExportPublicationTest(unittest.TestCase):
    def test_rejected_transform_preserves_previous_complete_export(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)/'forests'
            target.mkdir()
            (target/'old.json').write_text('accepted')

            def invalid_transform():
                generate.OUT.mkdir()
                (generate.OUT/'raw.json').write_text('unvalidated')
                raise ValueError('bad stand rule')

            with patch.object(generate, 'OUT', target), patch.object(generate, 'compile_into_output', invalid_transform):
                with self.assertRaisesRegex(ValueError, 'bad stand rule'):
                    generate.generate()
                self.assertEqual(target, generate.OUT)
                self.assertEqual('accepted', (target/'old.json').read_text())
                self.assertEqual([target], list(Path(temp).iterdir()))

    def test_promotion_failure_restores_previous_complete_export(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)/'forests'
            target.mkdir()
            (target/'old').touch()
            rename = Path.rename

            def permit_only_previous_moves(path, destination):
                if path.name == 'staged':
                    raise OSError('injected promotion failure')
                return rename(path, destination)

            with patch.object(generate, 'OUT', target), patch.object(generate, 'compile_into_output', lambda: generate.OUT.mkdir()), patch.object(Path, 'rename', permit_only_previous_moves):
                with self.assertRaisesRegex(OSError, 'promotion failure'):
                    generate.generate()
                self.assertTrue((target/'old').is_file())
                self.assertEqual([target], list(Path(temp).iterdir()))


if __name__ == '__main__':
    unittest.main()
