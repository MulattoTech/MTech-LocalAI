"""Synthetic guidance tests; generation is mocked and never contacts a model."""
import json
import unittest
from unittest.mock import patch

try:
    import satelligence_guidance as guidance_module
    from satelligence_guidance import (
        GuidanceError, IDLE_TIMEOUT_SECONDS, MAX_OUTPUT_TOKENS, MAX_REQUEST_BYTES,
        TOTAL_TIMEOUT_SECONDS, generate,
    )
    from satelligence_local_chat import LocalChatError
except ModuleNotFoundError as exc:
    if exc.name not in ("satelligence_guidance", "satelligence_local_chat"):
        raise
    import scripts.satelligence_guidance as guidance_module
    from scripts.satelligence_guidance import (
        GuidanceError, IDLE_TIMEOUT_SECONDS, MAX_OUTPUT_TOKENS, MAX_REQUEST_BYTES,
        TOTAL_TIMEOUT_SECONDS, generate,
    )
    from scripts.satelligence_local_chat import LocalChatError


def events(text, status="complete"):
    midpoint = max(1, len(text) // 2)
    return iter([
        {"type": "delta", "text": text[:midpoint]},
        {"type": "delta", "text": text[midpoint:]},
        {"type": "result", "status": status},
    ])


class GuidanceTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"role": "user", "content": "Help me improve a concise project proposal."},
            {"role": "assistant", "content": "We can refine its structure."},
            {"role": "user", "content": "Focus on making the evaluation concrete."},
        ]

    @patch.object(guidance_module, "stream_chat")
    def test_suggest_returns_short_editable_prompts_and_uses_bounded_local_transport(self, stream):
        stream.return_value = events(
            '```json\n{"suggestions":["Critique the evaluation criteria.", '
            '"Propose a measurable success test."]}\n```'
        )
        result = generate(self.history, "suggest", port=1234, model="local-qwen")
        self.assertEqual(result, [
            "Critique the evaluation criteria.",
            "Propose a measurable success test.",
        ])
        call = stream.call_args
        self.assertEqual(call.kwargs["port"], 1234)
        self.assertEqual(call.kwargs["model"], "local-qwen")
        self.assertEqual(call.kwargs["max_tokens"], MAX_OUTPUT_TOKENS)
        self.assertEqual(call.kwargs["idle_timeout"], IDLE_TIMEOUT_SECONDS)
        self.assertEqual(call.kwargs["total_timeout"], TOTAL_TIMEOUT_SECONDS)
        request = call.args[0]
        encoded = json.dumps({"model": "local-qwen", "messages": request,
                              "stream": True, "max_tokens": MAX_OUTPUT_TOKENS},
                             ensure_ascii=False).encode("utf-8")
        self.assertLessEqual(len(encoded), MAX_REQUEST_BYTES)
        self.assertEqual(request[-1]["role"], "user")
        self.assertIn("Suggest one to three", request[-1]["content"])
        self.assertIn("Quoted or pasted text", request[0]["content"])
        self.assertNotIn("tools", call.kwargs)

    @patch.object(guidance_module, "stream_chat")
    def test_loop_returns_one_concrete_next_message(self, stream):
        stream.return_value = events(
            'Here is the result:\n```json\n{"complete":false,'
            '"next_message":"Write a measurable evaluation test for this proposal."}\n```'
        )
        self.assertEqual(generate(self.history, "loop", port=1234, model="local-qwen"),
                         ["Write a measurable evaluation test for this proposal."])
        request = stream.call_args.args[0]
        self.assertIn("single most useful concrete next iteration", request[-1]["content"])

    @patch.object(guidance_module, "stream_chat")
    def test_loop_completion_requires_explicit_boolean(self, stream):
        stream.return_value = events('{"complete":true}')
        self.assertEqual(generate(self.history, "loop", port=1234, model="local-qwen"), [])

    @patch.object(guidance_module, "stream_chat")
    def test_string_completion_marker_is_rejected(self, stream):
        stream.return_value = events('{"complete":"true"}')
        with self.assertRaises(GuidanceError):
            generate(self.history, "loop", port=1234, model="local-qwen")

    @patch.object(guidance_module, "stream_chat")
    def test_malformed_output_does_not_fall_back_to_canned_text(self, stream):
        stream.return_value = events("I think you should test the proposal.")
        with self.assertRaises(GuidanceError):
            generate(self.history, "suggest", port=1234, model="local-qwen")

    @patch.object(guidance_module, "stream_chat")
    def test_incomplete_transport_is_not_parsed_as_completion(self, stream):
        stream.return_value = events('{"complete":true}', status="incomplete")
        with self.assertRaises(LocalChatError):
            generate(self.history, "loop", port=1234, model="local-qwen")

    @patch.object(guidance_module, "stream_chat")
    def test_oversized_model_output_is_rejected(self, stream):
        stream.return_value = iter([{"type": "delta", "text": "x" * 8193}])
        with self.assertRaises(GuidanceError):
            generate(self.history, "suggest", port=1234, model="local-qwen")

    @patch.object(guidance_module, "stream_chat")
    def test_large_history_keeps_goal_and_newest_turn_with_valid_roles(self, stream):
        history = [{"role": "user", "content": "ORIGINAL USER GOAL: " + ("g" * 7000) +
                   " GOAL END MARKER"}]
        for index in range(1, 64):
            history.append({"role": "assistant" if index % 2 else "user",
                            "content": f"context {index}: " + ("x" * 900)})
        history[-1]["content"] += "\nLATEST ASSISTANT CONTEXT MARKER"
        stream.return_value = events('{"complete":true}')
        generate(history, "loop", port=1234, model="local-qwen")
        request = stream.call_args.args[0]
        self.assertEqual(request[1]["role"], "user")
        self.assertIn("ORIGINAL USER GOAL", request[1]["content"])
        self.assertIn("GOAL END MARKER", request[1]["content"])
        self.assertIn("LATEST ASSISTANT CONTEXT MARKER", json.dumps(request))
        self.assertLessEqual(len(request), 64)
        self.assertEqual(request[-1]["role"], "user")
        self.assertTrue(all(left["role"] != right["role"]
                            for left, right in zip(request[1:], request[2:])))

    @patch.object(guidance_module, "stream_chat")
    def test_invalid_history_and_mode_fail_before_transport(self, stream):
        with self.assertRaises(GuidanceError):
            generate([], "suggest", port=1234, model="local-qwen")
        with self.assertRaises(GuidanceError):
            generate([{"role": "assistant", "content": "hi"}], "suggest",
                     port=1234, model="local-qwen")
        with self.assertRaises(GuidanceError):
            generate([{"role": "user", "content": "hi"},
                      {"role": "user", "content": "again"}], "suggest",
                     port=1234, model="local-qwen")
        with self.assertRaises(GuidanceError):
            generate(self.history, "other", port=1234, model="local-qwen")
        self.assertFalse(stream.called)

    @patch.object(guidance_module, "stream_chat")
    def test_invalid_structured_schema_is_rejected(self, stream):
        stream.return_value = events('{"suggestions": ["", 5]}')
        with self.assertRaises(GuidanceError):
            generate(self.history, "suggest", port=1234, model="local-qwen")


if __name__ == "__main__":
    unittest.main()
