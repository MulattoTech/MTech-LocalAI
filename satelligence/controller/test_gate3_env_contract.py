"""Independent Gate 3 package environment pilot contract regressions."""
import hashlib
from pathlib import Path
import unittest

import gate3_env_contract as g


def source():
    return (b'// reviewed-source\n'
            + ('const keyAllowed = (key) => !'+g.BEFORE+';\n').encode())


class ContractTests(unittest.TestCase):
    def test_fixed_baseline_and_single_exact_replacement(self):
        base=source()
        self.assertEqual(g.approve_baseline(base), hashlib.sha256(base).hexdigest())
        candidate=base.replace(g.BEFORE.encode(),g.AFTER.encode())
        self.assertEqual(g.approve_implementation(base,candidate),hashlib.sha256(candidate).hexdigest())

    def test_any_unrelated_code_or_import_is_refused(self):
        original=source()
        good=original.replace(g.BEFORE.encode(),g.AFTER.encode())
        changes=[good+b'\n', good+b'process.exit(0);',
                 good.replace(b'// reviewed-source', b'// tampered'),
                 good.replace(b'const keyAllowed', b'export const keyAllowed'),
                 good.replace(g.AFTER.encode(),b'/token|secret|password|credential/i.test(key)')]
        for value in changes:
            with self.subTest(value=value[:80]), self.assertRaises(ValueError):
                g.approve_implementation(original,value)

    def test_baseline_untrusted_or_ambiguous_fails(self):
        for value in (b'',b'unchanged',source()+source(),source().replace(g.BEFORE.encode(),g.AFTER.encode()),
                      b'x'*(g.SOURCE_MAX_BYTES+1)):
            with self.subTest(length=len(value)),self.assertRaises(ValueError):
                g.approve_baseline(value)

    def test_markers_require_true_exit_and_exact_word(self):
        self.assertTrue(g.assess_test('red',1,g.RED_MARKER+'\n'))
        self.assertTrue(g.assess_test('green',0,g.GREEN_MARKER+'\n'))
        invalid=[('red',0,g.RED_MARKER),('red',1,'other failure'),('red',1,g.RED_MARKER*2),
                 ('red',1,g.RED_MARKER+'\n'+g.GREEN_MARKER),
                 ('green',1,g.GREEN_MARKER),('green',0,g.GREEN_MARKER+'\nUNEXPECTED_FAILURE'),
                 ('other',1,g.RED_MARKER)]
        for args in invalid:
            with self.subTest(args=args),self.assertRaises(ValueError):
                g.assess_test(*args)

    def test_identity_is_reviewable_and_bounded(self):
        ident=g.identity()
        self.assertEqual(ident['contract_id'],g.CHECKER_ID)
        self.assertEqual(ident['checker_sha256'],hashlib.sha256(Path(g.__file__).read_bytes()).hexdigest())
        self.assertEqual(ident['node_test_sha256'],hashlib.sha256(g.NODE_CHECK.encode()).hexdigest())
        self.assertLess(len(g.NODE_CHECK),4000)

    def test_static_test_uses_no_external_calls(self):
        self.assertEqual(g.FIXED_ARGV[0:3],('node','--input-type=module','-e'))
        self.assertNotIn('fetch(',g.NODE_CHECK)
        self.assertNotIn('spawn(',g.NODE_CHECK)
        self.assertNotIn('exec(',g.NODE_CHECK)
        self.assertIn('withPackageWorkspace(',g.NODE_CHECK)


if __name__=='__main__':
    unittest.main()
