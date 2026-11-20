"""Launcher safety tests: no model loads, network requests, or process termination."""
from contextlib import ExitStack
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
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


class LauncherStartupTests(unittest.TestCase):
    """Exercise start(), with all process and network boundaries replaced."""

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        (root / 'config').mkdir()
        manifest = {'repository': 'fixture-repo',
                    'files': [{'rfilename': 'fixture.gguf', 'size': 0}]}
        (root / 'config/model-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        model = root / '.lmstudio/models/fixture-repo/fixture.gguf'
        model.parent.mkdir(parents=True)
        model.touch()
        app, lms = root / 'app.exe', root / 'lms.exe'
        app.touch()
        lms.touch()
        stack.enter_context(mock.patch.object(local_ai, 'ROOT', root))
        stack.enter_context(mock.patch.object(local_ai, 'APP', app))
        stack.enter_context(mock.patch.object(local_ai, 'LMS', lms))
        stack.enter_context(mock.patch.object(local_ai, 'CONFIG', dict(local_ai.CONFIG)))
        stack.enter_context(mock.patch.object(local_ai.Path, 'home', return_value=root))
        self.gui = stack.enter_context(mock.patch.object(local_ai.subprocess, 'Popen'))
        self.cli = stack.enter_context(mock.patch.object(local_ai, 'run_cli', return_value=''))
        self.native_models = local_ai.models
        self.inventory = stack.enter_context(mock.patch.object(local_ai, 'models'))
        self.ram = stack.enter_context(mock.patch.object(local_ai, 'available_ram_gib', return_value=16))
        # A missed mock must fail before creating a real process or HTTP request.
        self.real_cli = stack.enter_context(mock.patch.object(
            local_ai.subprocess, 'run', side_effect=AssertionError('Unmocked process launch')))
        self.real_http = stack.enter_context(mock.patch.object(
            local_ai.urllib.request.OpenerDirector, 'open',
            side_effect=AssertionError('Unmocked network request')))
        self.sleep = stack.enter_context(mock.patch.object(
            local_ai.time, 'sleep', side_effect=AssertionError('Unexpected startup retry')))

    def managed(self):
        return {'key': local_ai.CONFIG['model_key'], 'type': 'llm',
                'loaded_instances': [{'id': local_ai.CONFIG['identifier'], 'config': {
                    'context_length': local_ai.CONFIG['context_length'],
                    'parallel': local_ai.CONFIG['parallel']}}]}

    def unloaded(self):
        result = self.managed()
        result['loaded_instances'] = []
        return result

    def other(self):
        result = self.managed()
        result['key'] = 'other-model'
        result['loaded_instances'][0]['id'] = 'other-instance'
        return result

    def assert_no_load_or_unload(self):
        self.assertFalse(any(call.args[0] in ('load', 'unload') for call in self.cli.call_args_list))
        self.real_cli.assert_not_called()
        self.real_http.assert_not_called()
        self.sleep.assert_not_called()

    def test_exact_managed_instance_and_profile_are_reused(self):
        self.inventory.return_value = [self.managed()]
        local_ai.start()
        self.inventory.assert_called_once_with()
        self.ram.assert_not_called()
        self.assert_no_load_or_unload()

    def test_correct_instance_with_distinct_other_llm_is_reused(self):
        self.inventory.return_value = [self.managed(), self.other()]
        local_ai.start()
        self.ram.assert_not_called()
        self.assert_no_load_or_unload()

    def test_alias_on_wrong_model_does_not_satisfy_start(self):
        wrong = self.other()
        wrong['loaded_instances'][0]['id'] = local_ai.CONFIG['identifier']
        self.inventory.return_value = [self.unloaded(), wrong]
        with self.assertRaisesRegex(RuntimeError, 'alias|identifier'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_expected_model_under_wrong_alias_blocks_load(self):
        wrong = self.managed()
        wrong['loaded_instances'][0]['id'] = 'gui-created-instance'
        self.inventory.return_value = [wrong]
        with self.assertRaisesRegex(RuntimeError, 'alias|identifier'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_expected_key_with_wrong_model_type_is_refused(self):
        wrong = self.managed()
        wrong['type'] = 'embedding'
        self.inventory.return_value = [wrong]
        with self.assertRaisesRegex(RuntimeError, 'model|LLM'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_missing_managed_profile_is_unverifiable(self):
        for missing in ('config', 'context_length', 'parallel'):
            with self.subTest(missing=missing):
                wrong = self.managed()
                instance = wrong['loaded_instances'][0]
                if missing == 'config':
                    del instance['config']
                else:
                    del instance['config'][missing]
                self.inventory.return_value = [wrong]
                with self.assertRaisesRegex(RuntimeError, 'verif|profile'):
                    local_ai.start()
                self.assert_no_load_or_unload()

    def test_different_managed_profile_blocks_reuse(self):
        for field in ('context_length', 'parallel'):
            with self.subTest(field=field):
                wrong = self.managed()
                wrong['loaded_instances'][0]['config'][field] += 1
                self.inventory.return_value = [wrong]
                with self.assertRaisesRegex(RuntimeError, 'profile|settings'):
                    local_ai.start()
                self.assert_no_load_or_unload()

    def test_invalid_profile_values_never_match(self):
        for value in (True, 0, -1, '1', 1.0, None, float('nan'), float('inf')):
            with self.subTest(value=value):
                wrong = self.managed()
                wrong['loaded_instances'][0]['config']['parallel'] = value
                self.inventory.return_value = [wrong]
                with self.assertRaisesRegex((RuntimeError, ValueError), 'inventory|profile|verif'):
                    local_ai.start()
                self.assert_no_load_or_unload()

    def test_duplicate_expected_model_records_are_ambiguous(self):
        self.inventory.return_value = [self.managed(), self.managed()]
        with self.assertRaisesRegex((RuntimeError, ValueError), 'ambiguous|duplicate|inventory'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_duplicate_alias_across_models_is_ambiguous(self):
        other = self.other()
        other['loaded_instances'][0]['id'] = local_ai.CONFIG['identifier']
        self.inventory.return_value = [self.managed(), other]
        with self.assertRaisesRegex((RuntimeError, ValueError), 'ambiguous|duplicate|inventory'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_multiple_instances_under_managed_key_are_ambiguous(self):
        for second_id in (local_ai.CONFIG['identifier'], 'second-qwen-instance'):
            with self.subTest(second_id=second_id):
                wrong = self.managed()
                second = deepcopy(wrong['loaded_instances'][0])
                second['id'] = second_id
                wrong['loaded_instances'].append(second)
                self.inventory.return_value = [wrong]
                with self.assertRaisesRegex((RuntimeError, ValueError), 'ambiguous|duplicate|inventory'):
                    local_ai.start()
                self.assert_no_load_or_unload()

    def test_other_loaded_llm_blocks_new_load_without_unloading_it(self):
        self.inventory.return_value = [self.unloaded(), self.other()]
        with self.assertRaisesRegex(RuntimeError, 'Another LLM|other LLM'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_embedding_alias_collision_blocks_new_load(self):
        embedding = self.other()
        embedding['type'] = 'embedding'
        embedding['loaded_instances'][0]['id'] = local_ai.CONFIG['identifier']
        del embedding['loaded_instances'][0]['config']['parallel']
        self.inventory.return_value = [self.unloaded(), embedding]
        with self.assertRaisesRegex(RuntimeError, 'alias|identifier'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_unrelated_embedding_does_not_require_llm_parallel_setting(self):
        embedding = self.other()
        embedding['type'] = 'embedding'
        del embedding['loaded_instances'][0]['config']['parallel']
        self.inventory.side_effect = [[self.unloaded(), embedding], [self.managed(), embedding]]
        local_ai.start()
        self.assertEqual(self.inventory.call_count, 2)
        self.assertEqual([call.args[0] for call in self.cli.call_args_list], ['server', 'load'])

    def test_cold_start_checks_memory_and_reads_back_exact_loaded_profile(self):
        self.inventory.side_effect = [[self.unloaded()], [self.managed()]]
        local_ai.start()
        self.ram.assert_called_once_with()
        self.assertEqual(self.inventory.call_count, 2)
        self.cli.assert_has_calls([
            mock.call('server', 'start', '--bind', '127.0.0.1', '--port', '1234', timeout=12),
            mock.call('load', local_ai.CONFIG['model_key'], '--gpu', local_ai.CONFIG['gpu'],
                      '--context-length', str(local_ai.CONFIG['context_length']), '--parallel',
                      str(local_ai.CONFIG['parallel']), '--identifier', local_ai.CONFIG['identifier'],
                      '-y', timeout=240)])
        self.assertEqual(self.cli.call_count, 2)

    def test_low_ram_blocks_the_load_command(self):
        self.inventory.return_value = [self.unloaded()]
        self.ram.return_value = float(local_ai.CONFIG['minimum_available_ram_gib']) - 0.1
        with self.assertRaisesRegex(RuntimeError, 'No running applications were stopped'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_failed_memory_query_blocks_the_load_command(self):
        self.inventory.return_value = [self.unloaded()]
        self.ram.side_effect = RuntimeError('query failed')
        with self.assertRaisesRegex(RuntimeError, 'query failed'):
            local_ai.start()
        self.assert_no_load_or_unload()

    def test_malformed_inventory_never_becomes_permission_to_load(self):
        missing_type = self.unloaded()
        del missing_type['type']
        missing_instances = self.unloaded()
        del missing_instances['loaded_instances']
        null_instances = self.unloaded()
        null_instances['loaded_instances'] = None
        missing_id = self.managed()
        del missing_id['loaded_instances'][0]['id']
        bad_config = self.managed()
        bad_config['loaded_instances'][0]['config'] = []
        for inventory in (None, {}, [{}], [missing_type], [missing_instances],
                          [null_instances], [missing_id], [bad_config]):
            with self.subTest(inventory=inventory):
                self.inventory.return_value = inventory
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    local_ai.start()
                self.assert_no_load_or_unload()

    def test_invalid_native_response_does_not_retry_server_start(self):
        opener = mock.Mock()
        opener.open.return_value = io.BytesIO(b'{}')
        self.inventory.side_effect = self.native_models
        with mock.patch.object(local_ai.urllib.request, 'build_opener', return_value=opener):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                local_ai.start()
        self.assertEqual([call.args[0] for call in self.cli.call_args_list], ['server'])
        self.assert_no_load_or_unload()

    def test_successful_load_exit_requires_matching_native_readback(self):
        wrong_alias = self.managed()
        wrong_alias['loaded_instances'][0]['id'] = 'unexpected-instance'
        wrong_profile = self.managed()
        wrong_profile['loaded_instances'][0]['config']['context_length'] = 8192
        missing_profile = self.managed()
        del missing_profile['loaded_instances'][0]['config']['parallel']
        for observed in ([], [self.unloaded()], [wrong_alias], [wrong_profile], [missing_profile]):
            with self.subTest(observed=observed):
                self.cli.reset_mock()
                self.inventory.side_effect = [[self.unloaded()], observed]
                with self.assertRaisesRegex(RuntimeError, 'loaded|alias|profile|verif|settings'):
                    local_ai.start()
                self.assertEqual([call.args[0] for call in self.cli.call_args_list], ['server', 'load'])

    def test_post_load_inventory_failure_is_not_retried_or_repaired(self):
        self.inventory.side_effect = [[self.unloaded()], OSError('inventory unavailable')]
        with self.assertRaisesRegex((OSError, RuntimeError), 'inventory|verif'):
            local_ai.start()
        self.assertEqual([call.args[0] for call in self.cli.call_args_list], ['server', 'load'])
        self.sleep.assert_not_called()


class NativeInventoryTests(unittest.TestCase):
    def fetch(self, body):
        opener = mock.Mock()
        opener.open.return_value = io.BytesIO(body)
        with mock.patch.object(local_ai.urllib.request, 'build_opener', return_value=opener):
            return local_ai.models()

    def test_valid_empty_inventory_is_distinct_from_missing_inventory(self):
        self.assertEqual(self.fetch(b'{"models": []}'), [])

    def test_invalid_or_missing_inventory_has_fixed_error(self):
        for body in (b'private malformed response', b'{}', b'[]', b'{"models": null}',
                     b'{"models": {}}', b'{"models": [], "models": []}',
                     b'{"models": [], "private": NaN}', b'{"models": [], "private": 1e999}'):
            with self.subTest(body=body):
                with self.assertRaisesRegex(ValueError, 'inventory') as caught:
                    self.fetch(body)
                self.assertNotIn('private', str(caught.exception))


if __name__ == '__main__':
    unittest.main(verbosity=2)
