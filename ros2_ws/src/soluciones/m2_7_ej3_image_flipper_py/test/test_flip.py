"""Test unitario de flip_vertical (solución 2.7, ejercicio 3)."""

from m2_7_ej3_image_flipper_py.image_flipper import flip_vertical


def test_even_height() -> None:
    assert flip_vertical(bytes([1, 1, 2, 2, 3, 3, 4, 4]), 4, 2) == bytes([4, 4, 3, 3, 2, 2, 1, 1])


def test_odd_height_keeps_middle_row() -> None:
    assert flip_vertical(bytes([1, 2, 3]), 3, 1) == bytes([3, 2, 1])


def test_twice_is_identity() -> None:
    data = bytes(range(9))
    assert flip_vertical(flip_vertical(data, 3, 3), 3, 3) == data


def test_malformed_message_is_ignored() -> None:
    assert flip_vertical(bytes([1, 2, 3]), 10, 10) == bytes([1, 2, 3])
