import unittest

from workflow_engine import Step, Workflow
from workflow_engine.actions import default_registry
from workflow_engine.errors import CycleError, ValidationError
from workflow_engine.graph import (ancestors, descendants, find_cycle, layers,
                                   leaves, roots, topological_sort)
from workflow_engine.validation import assert_valid, validate_workflow


def diamond():
    return [
        Step(id="a", action="echo"),
        Step(id="b", action="echo", depends_on=["a"]),
        Step(id="c", action="echo", depends_on=["a"]),
        Step(id="d", action="echo", depends_on=["b", "c"]),
    ]


class GraphTests(unittest.TestCase):
    def test_topological_order(self):
        order = [s.id for s in topological_sort(diamond())]
        self.assertEqual(order[0], "a")
        self.assertEqual(order[-1], "d")
        self.assertLess(order.index("b"), order.index("d"))

    def test_layers(self):
        grouped = [[s.id for s in layer] for layer in layers(diamond())]
        self.assertEqual(grouped, [["a"], ["b", "c"], ["d"]])

    def test_cycle_detected(self):
        steps = [Step(id="a", action="echo", depends_on=["b"]),
                 Step(id="b", action="echo", depends_on=["a"])]
        self.assertIsNotNone(find_cycle(steps))
        with self.assertRaises(CycleError):
            topological_sort(steps)

    def test_unknown_dependency(self):
        with self.assertRaises(ValidationError):
            topological_sort([Step(id="a", action="echo", depends_on=["ghost"])])

    def test_ancestors_descendants(self):
        self.assertEqual(ancestors(diamond(), "d"), {"a", "b", "c"})
        self.assertEqual(descendants(diamond(), "a"), {"b", "c", "d"})

    def test_roots_and_leaves(self):
        self.assertEqual([s.id for s in roots(diamond())], ["a"])
        self.assertEqual([s.id for s in leaves(diamond())], ["d"])


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.registry = default_registry()

    def test_valid_workflow(self):
        wf = Workflow(name="ok", steps=diamond())
        self.assertEqual(validate_workflow(wf, self.registry), [])
        self.assertIs(assert_valid(wf, self.registry), wf)

    def test_missing_name_and_steps(self):
        errors = validate_workflow(Workflow(name="", steps=[]), self.registry)
        self.assertEqual(len(errors), 2)

    def test_duplicate_ids(self):
        wf = Workflow(name="d", steps=[Step(id="a", action="echo"),
                                       Step(id="a", action="echo")])
        self.assertTrue(any("duplicate" in e for e in validate_workflow(wf, self.registry)))

    def test_unknown_action_and_dependency(self):
        wf = Workflow(name="u", steps=[Step(id="a", action="nope", depends_on=["ghost"])])
        errors = validate_workflow(wf, self.registry)
        self.assertTrue(any("unknown action" in e for e in errors))
        self.assertTrue(any("unknown dependency" in e for e in errors))

    def test_bad_retries_and_on_failure(self):
        wf = Workflow(name="b", steps=[Step(id="a", action="echo", retries=99,
                                            on_failure="explode")])
        errors = validate_workflow(wf, self.registry)
        self.assertEqual(len(errors), 2)

    def test_self_dependency_and_bad_condition(self):
        wf = Workflow(name="s", steps=[Step(id="a", action="echo",
                                            depends_on=["a"], condition="x >>")])
        errors = validate_workflow(wf, self.registry)
        self.assertTrue(any("itself" in e for e in errors))
        self.assertTrue(any("condition" in e for e in errors))

    def test_assert_valid_raises_with_errors(self):
        with self.assertRaises(ValidationError) as ctx:
            assert_valid(Workflow(name="", steps=[]), self.registry)
        self.assertTrue(ctx.exception.errors)


if __name__ == "__main__":
    unittest.main()
