"""Khớp hồi quy logistic ba lớp có phạt L2 (spec 003, US2)."""

import numpy as np
import pytest

from stock_analysis.backtest.softmax_fit import fit_softmax

RNG = np.random.default_rng(3)
X = RNG.normal(size=(20_000, 3))
# Hệ số thật so với lớp đi ngang.
UP, DOWN = np.array([1.2, 0.0, -0.4]), np.array([-0.8, 0.5, 0.0])
SCORES = np.column_stack([X @ UP + 0.3, np.zeros(len(X)), X @ DOWN - 0.2])
TRUTH = (SCORES + RNG.gumbel(size=SCORES.shape)).argmax(axis=1)


def test_known_coefficients_are_recovered() -> None:
    found = fit_softmax(X, TRUTH, l2=1e-6)

    assert found.converged
    assert found.coefficients[0] - found.coefficients[1] == pytest.approx(UP, abs=0.08)
    assert found.coefficients[2] - found.coefficients[1] == pytest.approx(DOWN, abs=0.08)
    assert found.intercepts == pytest.approx([0.3, 0.0, -0.2], abs=0.08)


def test_two_fits_are_identical() -> None:
    first, second = (fit_softmax(X, TRUTH, l2=0.01) for _ in range(2))

    assert np.array_equal(first.coefficients, second.coefficients)
    assert np.array_equal(first.intercepts, second.intercepts)


def test_a_stronger_penalty_shrinks_the_coefficients() -> None:
    weak, strong = (np.abs(fit_softmax(X, TRUTH, l2=l2).coefficients).sum() for l2 in (0.001, 1.0))

    assert strong < weak / 2


def test_a_fit_that_does_not_converge_returns_no_model() -> None:
    found = fit_softmax(X, TRUTH, l2=0.01, max_iterations=1)

    assert not found.converged
    assert found.coefficients.size == found.intercepts.size == 0
    assert "không hội tụ" in found.detail


def test_values_that_are_not_finite_are_a_failed_fit() -> None:
    broken = X.copy()
    broken[0, 0] = np.nan

    assert not fit_softmax(broken, TRUTH, l2=0.01).converged
