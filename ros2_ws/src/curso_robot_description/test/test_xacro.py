"""
Comprueba que el xacro del robot genera un URDF válido.

Se ejecuta con ``colcon test --packages-select curso_robot_description``.
Procesa el modelo con y sin Gazebo, lo valida con ``check_urdf`` (urdfdom) y
verifica que existen los frames que usan los demás paquetes del curso.
"""

import os
import pathlib
import subprocess
import tempfile

import pytest
import xacro

URDF_DIR = pathlib.Path(os.environ.get(
    'CURSO_ROBOT_URDF_DIR', pathlib.Path(__file__).resolve().parents[1] / 'urdf'))
EXPECTED_LINKS = {
    'base_footprint', 'base_link', 'left_wheel_link', 'right_wheel_link',
    'front_caster_link', 'rear_caster_link', 'laser_link', 'camera_link',
    'camera_optical_link', 'imu_link',
}


@pytest.mark.parametrize('use_gazebo', ['false', 'true'])
def test_xacro_generates_valid_urdf(use_gazebo: str) -> None:
    """El URDF pasa check_urdf y contiene todos los links esperados."""
    doc = xacro.process_file(
        str(URDF_DIR / 'curso_robot.urdf.xacro'), mappings={'use_gazebo': use_gazebo})
    links = {link.getAttribute('name') for link in doc.getElementsByTagName('link')}
    assert EXPECTED_LINKS <= links

    with tempfile.NamedTemporaryFile('w', suffix='.urdf', delete=False) as f:
        f.write(doc.toxml())
    try:
        result = subprocess.run(['check_urdf', f.name], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Successfully Parsed XML' in result.stdout


def test_gazebo_blocks_only_with_gazebo() -> None:
    """Los plugins de Gazebo solo aparecen si use_gazebo es true."""
    plain = xacro.process_file(str(URDF_DIR / 'curso_robot.urdf.xacro'))
    sim = xacro.process_file(
        str(URDF_DIR / 'curso_robot.urdf.xacro'), mappings={'use_gazebo': 'true'})
    assert not plain.getElementsByTagName('plugin')
    plugins = {p.getAttribute('filename') for p in sim.getElementsByTagName('plugin')}
    assert {'gz-sim-diff-drive-system', 'gz-sim-joint-state-publisher-system'} <= plugins


def _process(**mappings: str):
    """Procesa el xacro principal con los argumentos indicados."""
    return xacro.process_file(str(URDF_DIR / 'curso_robot.urdf.xacro'), mappings=mappings)


def test_ros2_control_replaces_gazebo_diff_drive() -> None:
    """Con use_ros2_control, gz_ros2_control sustituye a DiffDrive (módulo 3.6)."""
    doc = _process(use_gazebo='true', use_ros2_control='true')
    plugins = {p.getAttribute('filename') for p in doc.getElementsByTagName('plugin')}
    assert 'gz_ros2_control-system' in plugins
    assert 'gz-sim-diff-drive-system' not in plugins
    systems = doc.getElementsByTagName('ros2_control')
    assert len(systems) == 1
    joints = {j.getAttribute('name') for j in systems[0].getElementsByTagName('joint')}
    assert joints == {'left_wheel_joint', 'right_wheel_joint'}


def test_depth_camera_is_optional() -> None:
    """La cámara RGB-D solo aparece con use_depth_camera (módulo 3.7)."""
    extra = {'depth_camera_link', 'depth_camera_optical_link'}
    plain = {lk.getAttribute('name') for lk in _process().getElementsByTagName('link')}
    with_cam = {lk.getAttribute('name')
                for lk in _process(use_depth_camera='true').getElementsByTagName('link')}
    assert not extra & plain
    assert extra <= with_cam


def test_namespace_prefixes_gazebo_topics() -> None:
    """Con namespace, los topics de Gazebo llevan prefijo (módulo 3.9)."""
    doc = _process(use_gazebo='true', namespace='robot1')
    topics = [t.firstChild.data for t in doc.getElementsByTagName('topic')]
    assert topics and all(t.startswith('robot1/') for t in topics)
