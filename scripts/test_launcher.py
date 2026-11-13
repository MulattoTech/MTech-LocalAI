"""Launcher safety tests: no model loads, network requests, or process termination."""
import json
from types import SimpleNamespace
import unittest
from unittest import mock
import local_ai


class LauncherSafetyTests(unittest.TestCase):

    def test_indefinite_load_config(self):
        self.assertIsNone(local_ai.CONFIG['ttl_seconds'])
        self.assertEqual(local_ai.CONFIG['identifier'], 'mtech-local')

    def test_low_ram_blocks_load(self):
        with mock.patch.object(local_ai, 'available_ram_gib', return_value=float(local_ai.CONFIG['minimum_available_ram_gib'])-0.1):
            with self.assertRaisesRegex(RuntimeError, 'No running applications were stopped'):
                local_ai.ensure_memory_headroom()

    def test_threshold_allows_load(self):
        with mock.patch.object(local_ai, 'available_ram_gib', return_value=float(local_ai.CONFIG['minimum_available_ram_gib'])):
            local_ai.ensure_memory_headroom()

    def test_memory_query_failure_is_not_ignored(self):
        with mock.patch.object(local_ai, 'available_ram_gib', side_effect=RuntimeError('query failed')):
            with self.assertRaisesRegex(RuntimeError, 'query failed'):
                local_ai.ensure_memory_headroom()

    def test_release_preserves_other_models(self):
        own = {'path': local_ai.CONFIG['model_path'], 'identifier': 'owned-instance'}
        other = {'path': 'different/model.gguf', 'identifier': 'other-instance'}
        with mock.patch.object(local_ai, 'args', SimpleNamespace(console=True), create=True):
            with mock.patch.object(local_ai, 'run_cli', side_effect=[json.dumps([own, other]), '', json.dumps([other])]) as cli:
                local_ai.stop()
                self.assertEqual([c.args for c in cli.call_args_list], [('ps','--json'),('unload','owned-instance'),('ps','--json')])

    def test_failed_release_is_not_reported_as_success(self):
        own = {'path': local_ai.CONFIG['model_path'], 'identifier': 'owned-instance'}
        with mock.patch.object(local_ai, 'run_cli', side_effect=[json.dumps([own]), '', json.dumps([own])]):
            with self.assertRaisesRegex(RuntimeError, 'GPU release was not confirmed'):
                local_ai.stop()

    def test_server_stop_failure_is_not_silenced(self):
        with mock.patch.object(local_ai, 'run_cli', side_effect=['[]','[]',RuntimeError('server stop failed')]):
            with self.assertRaisesRegex(RuntimeError, 'server stop failed'):
                local_ai.stop()


if __name__ == '__main__':
    unittest.main(verbosity=2)
