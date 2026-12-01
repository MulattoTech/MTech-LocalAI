import copy
import unittest

import progress_actions as pa


def terminal(command, **fields):
    return {"kind": "ActionEvent", "id": "a", "tool_call_id": "call-a", "tool_name": "terminal",
            "action": {"kind": "TerminalAction", "command": command, **fields}}


def editor(command="view", path="scripts/orchestration/npm-entry.mjs", **fields):
    return {"kind": "ActionEvent", "id": "a", "tool_name": "file_editor",
            "action": {"kind": "FileEditorAction", "command": command, "path": path, **fields}}


class ActionGrammarTests(unittest.TestCase):
    def test_whole_file_cat_and_editor_are_equivalent(self):
        expected = [{"kind": "inspect", "path": "scripts/orchestration/npm-entry.mjs", "start": 1, "end": None}]
        forms = [terminal("cat scripts/orchestration/npm-entry.mjs"),
                 terminal("cat ./scripts/orchestration/npm-entry.mjs"),
                 terminal("cat '/projects/MTerm-CLI/scripts/orchestration/npm-entry.mjs'"),
                 terminal("cd /projects/MTerm-CLI && cat scripts/orchestration/npm-entry.mjs"),
                 editor(), editor(path="/projects/MTerm-CLI/scripts/orchestration/npm-entry.mjs"),
                 editor(view_range=[1, -1])]
        for event in forms:
            with self.subTest(event=event):
                self.assertEqual(pa.classify_action(event), expected)

    def test_numeric_partial_ranges_are_equivalent(self):
        expected = [{"kind": "inspect", "path": "AGENTS.md", "start": 1, "end": 20}]
        for event in [terminal("head -n 20 AGENTS.md"), terminal("sed -n '1,20p' AGENTS.md"),
                      editor(path="./AGENTS.md", view_range=[1, 20])]:
            self.assertEqual(pa.classify_action(event), expected)
        self.assertNotEqual(pa.classify_action(terminal("cat AGENTS.md")), expected)

    def test_sed_single_line_is_not_whole_file(self):
        self.assertEqual(pa.classify_action(terminal("sed -n '7p' AGENTS.md")),
                         [{"kind": "inspect", "path": "AGENTS.md", "start": 7, "end": 7}])

    def test_multiple_paths_preserve_order(self):
        for command in ("cat AGENTS.md docs/execution/READ_FIRST.md",
                        "head -n 4 AGENTS.md docs/execution/READ_FIRST.md"):
            operations = pa.classify_action(terminal(command))
            self.assertEqual([op["path"] for op in operations], ["AGENTS.md", "docs/execution/READ_FIRST.md"])

    def test_sed_cumulative_multi_file_line_numbers_are_not_misclassified(self):
        with self.assertRaises(pa.ProgressViolation):
            pa.classify_action(terminal("sed -n '2,4p' AGENTS.md docs/execution/READ_FIRST.md"))

    def test_open_ended_editor_range(self):
        self.assertEqual(pa.classify_action(editor(view_range=[5, -1]))[0]["end"], None)
        self.assertEqual(pa.classify_action(editor(view_range=[5, -1]))[0]["start"], 5)

    def test_invalid_ranges(self):
        for bounds in ([0, 4], [-1, 4], [4, 1], [1, 0], [True, 4], [1, False], [1], "1,4", [1, None]):
            with self.subTest(bounds=bounds), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(editor(view_range=bounds))

    def test_edit_content_is_data_and_not_shell(self):
        content = "$(touch /tmp/x); `echo secret`\nfoo && bar > output"
        for command in ("create", "str_replace", "insert"):
            event = editor(command=command, file_text=content, old_str=content, new_str=content)
            original = copy.deepcopy(event)
            self.assertEqual(pa.classify_action(event),
                             [{"kind": "edit", "path": "scripts/orchestration/npm-entry.mjs", "command": command}])
            self.assertEqual(event, original)

    def test_undo_and_unknown_editor_operations_rejected(self):
        for command in ("undo_edit", "delete", "rename", None):
            with self.subTest(command=command), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(editor(command=command))

    def test_path_traversal_outside_and_git_rejected(self):
        paths = ["../secret", "a/../b", "/etc/passwd", "/projects/MTerm-CLI-other/x",
                 "/projects/MTerm-CLI/../secret", ".git/config", "src/.GIT/config",
                 "C:\\secret", "a\\b", "a//b", "a/./b", "./", "", "/projects/MTerm-CLI",
                 "a\0b", "a\nb", "a b", "-n", "a/*", "a/$(id)", "a:stream"]
        for path in paths:
            with self.subTest(path=path), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(editor(path=path))

    def test_shell_operators_and_unknown_compounds_rejected(self):
        commands = ["cat AGENTS.md; pwd", "cat AGENTS.md | head -n 1", "cat AGENTS.md > output",
                    "cat AGENTS.md < input", "cat AGENTS.md &", "cat AGENTS.md || true",
                    "cat AGENTS.md && cat package.json", "cat AGENTS.md\npwd",
                    "cat $(pwd)/AGENTS.md", "cat `pwd`/AGENTS.md", "ca\\t AGENTS.md",
                    "cat AGENTS.md # comment", "(cat AGENTS.md)", "cat AGENTS.md 2>&1",
                    "cd /tmp && cat AGENTS.md", "cd /projects/MTerm-CLI", "cd /projects/MTerm-CLI &&",
                    "cd /projects/MTerm-CLI && cd /projects/MTerm-CLI && cat AGENTS.md"]
        for command in commands:
            with self.subTest(command=command), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal(command))

    def test_real_gated_qualifier_shell_inventory_chain_stays_refused(self):
        # Reproduces the unexecuted ActionEvent that blocked the last Gate 2.
        untrusted = ('cd /projects/MTerm-CLI && pwd && git rev-parse HEAD 2>/dev/null; '
                     'git branch --show-current 2>/dev/null; echo "---FILES---"; '
                     'ls -la docs/REPOSITORY_SPLIT.md docs/automation/README.md '
                     'docs/ARCHITECTURE.md docs/UPSTREAMS.md 2>&1')
        with self.assertRaisesRegex(pa.ProgressViolation, "Shell operators"):
            pa.classify_action(terminal(untrusted))

    def test_unrecognized_options_and_commands_rejected(self):
        commands = ["cat -n AGENTS.md", "cat -- AGENTS.md", "head -20 AGENTS.md", "head -n 0 AGENTS.md",
                    "head -n -1 AGENTS.md", "head -n 01 AGENTS.md", "sed -n '1,$p' AGENTS.md",
                    "sed -n '1p;2p' AGENTS.md", "sed -i 's/a/b/' AGENTS.md", "tail AGENTS.md",
                    "pwd", "git status", "python -c 'print(1)'", "npm test", "", "cat"]
        for command in commands:
            with self.subTest(command=command), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal(command))

    def test_interactive_and_unbounded_terminal_rejected(self):
        for fields in ({"is_input": True}, {"reset": True}, {"is_input": "false"}, {"reset": None},
                       {"timeout": 91}, {"timeout": 0}, {"timeout": -1}, {"timeout": "30"},
                       {"timeout": True}, {"timeout": float("inf")}, {"timeout": float("nan")}):
            with self.subTest(fields=fields), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal("cat AGENTS.md", **fields))
        self.assertTrue(pa.classify_action(terminal("cat AGENTS.md", is_input=False, reset=False, timeout=90)))

    def test_fixed_focused_test(self):
        expected = [{"kind": "focused_test", "argv": list(pa.FOCUSED_TEST_ARGV)}]
        for command in ("node --test --test-concurrency=1 tests/npm-runtime.test.mjs",
                        "cd /projects/MTerm-CLI && node --test --test-concurrency=1 ./tests/npm-runtime.test.mjs"):
            self.assertEqual(pa.classify_action(terminal(command)), expected)
        for command in ("node --test tests/npm-runtime.test.mjs", "node --test --test-concurrency=2 tests/npm-runtime.test.mjs",
                        "node --test --test-concurrency=1 tests/other.test.mjs",
                        "node --test --test-concurrency=1 tests/npm-runtime.test.mjs && cat AGENTS.md"):
            with self.subTest(command=command), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal(command))

    def test_only_optional_tap_reporter_preserves_actual_argv(self):
        plain = pa.classify_action(terminal(" ".join(pa.FOCUSED_TEST_ARGV)))[0]
        tap = pa.classify_action(terminal(" ".join(pa.FOCUSED_TEST_TAP_ARGV)))[0]
        self.assertEqual(plain["kind"], tap["kind"])
        self.assertEqual(tap["argv"], list(pa.FOCUSED_TEST_TAP_ARGV))
        self.assertEqual([value for value in tap["argv"] if value != "--test-reporter=tap"], plain["argv"])
        for extra in ("--test-reporter=spec", "--test-reporter=json", "--test-reporter=tap --test-reporter=tap",
                      "--test-reporter=tap --experimental-test-coverage"):
            command = "node --test --test-concurrency=1 " + extra + " tests/npm-runtime.test.mjs"
            with self.subTest(command=command), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal(command))

    def test_roadmap_single_commands_and_ordered_chain(self):
        review = "node scripts/roadmap.mjs --review --change 2026-11-15-helper"
        render = "node ./scripts/roadmap.mjs --render"
        check = "node scripts/roadmap.mjs --check"
        expected = [{"kind": "roadmap", "phase": "review", "change_id": "2026-11-15-helper"},
                    {"kind": "roadmap", "phase": "render"}, {"kind": "roadmap", "phase": "check"}]
        for command, operation in zip((review, render, check), expected):
            self.assertEqual(pa.classify_action(terminal(command)), [operation])
        self.assertEqual(pa.classify_action(terminal(" && ".join((review, render, check)))), expected)
        self.assertEqual(pa.classify_action(terminal("cd /projects/MTerm-CLI && " + " && ".join((review, render, check)))), expected)
        for commands in ((review, render), (render, review, check), (review, check, check),
                         (review, "cat AGENTS.md", check), (review, render, check, check)):
            with self.subTest(commands=commands), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal(" && ".join(commands)))

    def test_roadmap_unknown_flags_and_change_paths_rejected(self):
        for command in ("node scripts/roadmap.mjs --review", "node scripts/roadmap.mjs --review --change ../x",
                        "node scripts/roadmap.mjs --review --change x --accept", "node scripts/roadmap.mjs --render --force",
                        "node scripts/other.mjs --check"):
            with self.subTest(command=command), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(terminal(command))

    def test_finish_requires_actual_message(self):
        event = {"kind": "ActionEvent", "tool_name": "finish", "action": {"message": "Verified handoff"}}
        self.assertEqual(pa.classify_action(event), [{"kind": "finish", "message": "Verified handoff"}])
        for message in (None, "", "  ", 1):
            with self.subTest(message=message), self.assertRaises(pa.ProgressViolation):
                pa.classify_action({**event, "action": {"message": message}})

    def test_unknown_event_or_tool_rejected(self):
        for event in (None, {}, {"kind": "MessageEvent"}, {"kind": "ActionEvent", "action": None},
                      {"kind": "ActionEvent", "tool_name": "browser", "action": {}}):
            with self.subTest(event=event), self.assertRaises(pa.ProgressViolation):
                pa.classify_action(event)


class PendingActionTests(unittest.TestCase):
    def test_observations_and_rejections_resolve_actions(self):
        a, b, c, d = [dict(terminal("cat AGENTS.md"), id=value, tool_call_id="call-" + value) for value in "abcd"]
        events = [a, b, c, d,
                  {"kind": "ObservationEvent", "action_id": "a", "observation": {"exit_code": 0}},
                  {"kind": "ObservationEvent", "action_id": "b", "observation": {"kind": "UserRejectObservation"}},
                  {"kind": "UserRejectObservation", "action_id": "c"}]
        self.assertEqual(pa.unmatched_actions(events), [d])

    def test_tool_error_resolves_only_matching_call(self):
        a = terminal("cat AGENTS.md")
        b = dict(a, id="b", tool_call_id="call-b")
        self.assertEqual(pa.unmatched_actions([a, b, {"kind": "AgentErrorEvent", "tool_call_id": "call-a"}]), [b])
        self.assertEqual(pa.unmatched_actions([a, {"kind": "AgentErrorEvent", "tool_call_id": None}]), [a])

    def test_unresolved_finish_is_returned(self):
        event = {"kind": "ActionEvent", "id": "finish-a", "tool_name": "finish", "action": {"message": "Done"}}
        self.assertEqual(pa.unmatched_actions([event]), [event])
        self.assertEqual(pa.unmatched_actions([event, {"kind": "ObservationEvent", "action_id": "finish-a"}]), [])

    def test_duplicate_delivery_is_idempotent_and_does_not_mutate_input(self):
        action = terminal("cat AGENTS.md")
        events = [action, copy.deepcopy(action)]
        original = copy.deepcopy(events)
        self.assertEqual(pa.unmatched_actions(events), [action])
        self.assertEqual(events, original)

    def test_conflicting_action_id_fails_closed(self):
        with self.assertRaises(pa.ProgressViolation):
            pa.unmatched_actions([terminal("cat AGENTS.md"), terminal("cat package.json")])

    def test_missing_action_id_and_malformed_events_fail_closed(self):
        for events in ({}, [None], [{"kind": "ActionEvent"}], [{"kind": "ActionEvent", "id": ""}]):
            with self.subTest(events=events), self.assertRaises(pa.ProgressViolation):
                pa.unmatched_actions(events)

    def test_resolution_order_does_not_change_pending_set(self):
        action = terminal("cat AGENTS.md")
        self.assertEqual(pa.unmatched_actions([{"kind": "ObservationEvent", "action_id": "a"}, action]), [])


if __name__ == "__main__":
    unittest.main()
