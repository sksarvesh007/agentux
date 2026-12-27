import unittest

from agentux_raven import normalize


class Formats(unittest.TestCase):
    def test_exports(self):
        for row in [
            {
                "type": "response_item",
                "payload": {
                    "type": "message",
                    "role": "user",
                    "content": [{"text": "hello"}],
                },
            },
            {"type": "user", "message": {"role": "user", "content": "hello"}},
            {"info": {"role": "user"}, "parts": [{"type": "text", "text": "hello"}]},
        ]:
            self.assertEqual(normalize([row]), [{"role": "user", "content": "hello"}])

    def test_tools(self):
        trace = normalize(
            [
                {
                    "type": "response_item",
                    "payload": {
                        "type": "function_call",
                        "name": "run",
                        "arguments": '{"password":"hidden"}',
                        "call_id": "a",
                    },
                },
                {
                    "type": "response_item",
                    "payload": {
                        "type": "function_call_output",
                        "call_id": "a",
                        "output": "Authorization: Bearer hidden",
                    },
                },
            ]
        )
        self.assertEqual(trace[1]["tool_call_id"], trace[0]["tool_calls"][0]["id"])
        self.assertNotIn("hidden", repr(trace))

    def test_jsonl(self):
        self.assertEqual(
            len(
                normalize(
                    '{"role":"user","content":"x"}\n{"role":"assistant","content":"y"}'
                )
            ),
            2,
        )

    def test_claude_result_not_duplicated(self):
        trace = normalize(
            [
                {
                    "type": "user",
                    "message": {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": "1",
                                "content": "done",
                            }
                        ],
                    },
                }
            ]
        )
        self.assertEqual(
            trace, [{"role": "tool", "content": "done", "tool_call_id": "1"}]
        )
