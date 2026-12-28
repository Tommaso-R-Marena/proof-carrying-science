"""Trusted reuse must not survive a change to the operation registry."""
from fractions import Fraction

from model.graph import Graph, Node
from model.ops import DEFAULT_POLICY, OP_RAT_ADD, OP_RAT_CONST, default_registry
from verifier.incremental import IncrementalVerifier


def _setup():
    registry = default_registry()
    registry.register_rat_const(7, Fraction(1, 3))
    graph = Graph(nodes=[Node(0, OP_RAT_CONST, (), DEFAULT_POLICY, 1, 7),
                         Node(1, OP_RAT_ADD, (0, 0), DEFAULT_POLICY, 1, 0)])
    verifier = IncrementalVerifier(registry)
    assert verifier.initial_verify(graph).accepted
    return registry, graph, verifier


def test_trusted_reuse_refuses_a_changed_constant():
    registry, graph, verifier = _setup()
    assert verifier.revalidate(graph.copy(), [], recheck_on_reuse=False, compare_fresh=False).accepted
    registry.register_rat_const(7, Fraction(1, 2))
    report = verifier.revalidate(graph.copy(), [], recheck_on_reuse=False, compare_fresh=False)
    assert not report.accepted and "registry changed" in report.error
    assert verifier.initial_verify(graph).accepted
    report = verifier.revalidate(graph.copy(), [], recheck_on_reuse=False, compare_fresh=False)
    assert report.accepted and report.outputs[1] == Fraction(1)


def test_default_mode_also_rejects_a_changed_constant():
    registry, graph, verifier = _setup()
    registry.register_rat_const(7, Fraction(1, 2))
    assert not verifier.revalidate(graph.copy(), []).accepted
