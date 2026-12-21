import unittest

from workflow_engine.conditions import evaluate, validate_condition
from workflow_engine.errors import ConditionError, TemplateError
from workflow_engine.variables import (VariableScope, extract_variables,
                                       render_string, render_value, resolve)


class ConditionTests(unittest.TestCase):
    def test_comparison(self):
        self.assertTrue(evaluate("n >= 10", {"n": 10}))
        self.assertFalse(evaluate("n < 10", {"n": 10}))

    def test_boolean_logic(self):
        self.assertTrue(evaluate("a and not b", {"a": True, "b": False}))
        self.assertTrue(evaluate("a or b", {"a": False, "b": True}))

    def test_dotted_and_in(self):
        ctx = {"user": {"role": "admin"}, "tags": ["x", "y"]}
        self.assertTrue(evaluate("user.role == 'admin'", ctx))
        self.assertTrue(evaluate("'x' in tags", ctx))

    def test_arithmetic_and_len(self):
        self.assertTrue(evaluate("len(items) + 1 == 3", {"items": [1, 2]}))

    def test_empty_condition_true(self):
        self.assertTrue(evaluate(None, {}))
        self.assertTrue(evaluate("", {}))

    def test_unknown_name_raises(self):
        with self.assertRaises(ConditionError):
            evaluate("missing > 1", {})

    def test_syntax_error_raises(self):
        with self.assertRaises(ConditionError):
            evaluate("n >>", {"n": 1})
        self.assertIsNotNone(validate_condition("n >>"))
        self.assertIsNone(validate_condition("n > 1"))

    def test_no_arbitrary_calls(self):
        with self.assertRaises(ConditionError):
            evaluate("eval('1') == 1", {})


class VariableTests(unittest.TestCase):
    def test_render_string(self):
        self.assertEqual(render_string("Hi {{ name }}!", {"name": "Sam"}), "Hi Sam!")

    def test_lone_template_preserves_type(self):
        self.assertEqual(render_string("{{ n }}", {"n": 42}), 42)
        self.assertEqual(render_string("{{ items }}", {"items": [1]}), [1])

    def test_dotted_resolve(self):
        self.assertEqual(resolve("a.b.c", {"a": {"b": {"c": 3}}}), 3)

    def test_missing_raises_and_lenient(self):
        with self.assertRaises(TemplateError):
            render_string("{{ nope }}", {})
        self.assertEqual(render_string("{{ nope }}", {}, strict=False), "{{ nope }}")

    def test_render_nested(self):
        value = {"a": ["{{ x }}", {"b": "y={{ y }}"}]}
        self.assertEqual(render_value(value, {"x": 1, "y": 2}),
                         {"a": [1, {"b": "y=2"}]})

    def test_extract_variables(self):
        self.assertEqual(extract_variables({"a": "{{ x }} {{ y.z }}"}), {"x", "y.z"})

    def test_scope_precedence(self):
        scope = VariableScope(defaults={"a": 1, "b": 1},
                              workflow_vars={"b": 2, "c": 2}, inputs={"c": 3})
        self.assertEqual(scope.as_dict(), {"a": 1, "b": 2, "c": 3})
        scope.set("a", 9)
        self.assertEqual(scope.get("a"), 9)


if __name__ == "__main__":
    unittest.main()
