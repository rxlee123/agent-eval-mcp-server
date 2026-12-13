import unittest

from server import dispatch


class Discovery(unittest.TestCase):
    def test_documentation_and_required_fields(self):
        def check(node):
            self.assertTrue(node['description'].strip())
            self.assertTrue(node['examples'])
            for prop in node.get('properties', {}).values():
                check(prop)
            for key in ('items', 'additionalProperties'):
                if isinstance(node.get(key), dict):
                    check(node[key])

        tools = dispatch({'method': 'tools/list'})['tools']
        self.assertEqual({t['name']: t['inputSchema']['required'] for t in tools}, {
            'score_agent_eval': ['cases'],
            'diff_eval_runs': ['baseline', 'candidate'],
            'audit_eval_coverage': ['cases'],
            'check_tool_call_contract': ['calls', 'allowed_tools'],
        })
        for tool in tools:
            check(tool['inputSchema'])

    def test_examples_pass(self):
        verdicts = {'score_agent_eval': 'pass_rate', 'diff_eval_runs': 'ci_pass',
                    'audit_eval_coverage': 'coverage_pass', 'check_tool_call_contract': 'valid'}
        for tool in dispatch({'method': 'tools/list'})['tools']:
            name = tool['name']
            with self.subTest(tool=name):
                args = tool['inputSchema']['examples'][0]
                result = dispatch({'method': 'tools/call', 'params': {'name': name, 'arguments': args}})
                self.assertFalse(result['isError'])
                self.assertTrue(result['structuredContent'][verdicts[name]])
