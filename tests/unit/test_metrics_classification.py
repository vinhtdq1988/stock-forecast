"""Chỉ số phân lớp so với tính tay. 0 là tăng, 1 đi ngang, 2 giảm."""

import numpy as np
import pytest

from stock_analysis.backtest.metrics_classification import (
    accuracy,
    balanced_accuracy,
    confusion_matrix,
    number,
    per_class,
)

TRUTH = np.array([0, 0, 0, 1, 1, 2])
PREDICTED = np.array([0, 0, 1, 1, 2, 2])
CONFUSION = [[2, 1, 0], [0, 1, 1], [0, 0, 1]]


def test_the_confusion_matrix_has_truth_in_rows() -> None:
    assert confusion_matrix(TRUTH, PREDICTED).tolist() == CONFUSION


def test_shares_of_predictions_count_as_fractions() -> None:
    shares = np.array([[0.5, 0.5, 0.0], [0.0, 0.25, 0.75]])

    found = confusion_matrix(np.array([0, 2]), shares)

    assert found.tolist() == [[0.5, 0.5, 0], [0, 0, 0], [0, 0.25, 0.75]]


def test_accuracy_and_balanced_accuracy() -> None:
    confusion = np.array(CONFUSION, dtype=float)

    assert number(accuracy(confusion)) == pytest.approx(4 / 6)
    assert number(balanced_accuracy(confusion)) == pytest.approx((2 / 3 + 1 / 2 + 1) / 3)


def test_a_class_without_true_cases_is_left_out_of_the_balance() -> None:
    confusion = confusion_matrix(np.array([0, 0, 1]), np.array([0, 2, 1]))

    assert number(balanced_accuracy(confusion)) == pytest.approx((1 / 2 + 1) / 2)


def test_a_stack_of_matrices_is_computed_at_once() -> None:
    stack = np.array([CONFUSION, np.zeros((3, 3))], dtype=float)

    found = balanced_accuracy(stack)

    assert found[0] == pytest.approx(13 / 18)
    assert np.isnan(found[1])


def test_precision_recall_and_f1_per_class() -> None:
    found = per_class(np.array(CONFUSION, dtype=float))

    assert found["UP"] == pytest.approx(
        {"precision": 1.0, "recall": 2 / 3, "f1": 0.8, "support": 3}
    )
    assert found["SIDEWAYS"] == pytest.approx(
        {"precision": 0.5, "recall": 0.5, "f1": 0.5, "support": 2}
    )
    assert found["DOWN"] == pytest.approx(
        {"precision": 0.5, "recall": 1.0, "f1": 2 / 3, "support": 1}
    )


def test_what_cannot_be_computed_is_empty_not_zero() -> None:
    found = per_class(confusion_matrix(np.array([0, 0]), np.array([1, 1])))

    assert found["UP"]["precision"] is None
    assert found["UP"]["recall"] == 0
    assert found["SIDEWAYS"]["recall"] is None
    assert number(accuracy(np.zeros((3, 3)))) is None
