"""
Valida los dos modelos de simple_robot con check_urdf.

Se ejecuta con ``colcon test --packages-select m2_2_ej1_simple_robot``.
Comprueba que el URDF a mano y el xacro pasan check_urdf, que tienen los
mismos links y joints, y que las ruedas son joints continuous.
"""

import os
import pathlib
import subprocess
import tempfile
from xml.dom.minidom import Document, parse

import pytest
import xacro

URDF_DIR = pathlib.Path(__file__).resolve().parents[1] / 'urdf'
EXPECTED_LINKS = {
    'base_footprint', 'base_link', 'left_wheel_link', 'right_wheel_link', 'caster_link'}


def load(model: str) -> Document:
    """Carga el modelo pedido ('urdf' o 'xacro') como documento XML."""
    if model == 'urdf':
        return parse(str(URDF_DIR / 'simple_robot.urdf'))
    return xacro.process_file(str(URDF_DIR / 'simple_robot.urdf.xacro'))


@pytest.mark.parametrize('model', ['urdf', 'xacro'])
def test_check_urdf(model: str) -> None:
    """El modelo pasa check_urdf y contiene los links esperados."""
    doc = load(model)
    links = {link.getAttribute('name') for link in doc.getElementsByTagName('link')}
    assert links == EXPECTED_LINKS
    with tempfile.NamedTemporaryFile('w', suffix='.urdf', delete=False) as f:
        f.write(doc.toxml())
    try:
        result = subprocess.run(['check_urdf', f.name], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Successfully Parsed XML' in result.stdout


def test_same_joints_in_both_models() -> None:
    """Las dos versiones tienen los mismos joints y del mismo tipo."""
    def joints(doc: Document) -> dict[str, str]:
        return {j.getAttribute('name'): j.getAttribute('type')
                for j in doc.getElementsByTagName('joint')}
    urdf_joints = joints(load('urdf'))
    assert urdf_joints == joints(load('xacro'))
    assert urdf_joints['left_wheel_joint'] == 'continuous'
    assert urdf_joints['right_wheel_joint'] == 'continuous'
