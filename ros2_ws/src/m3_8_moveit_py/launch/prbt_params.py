"""
Parámetros de MoveIt 2 para el brazo PRBT, compartidos por los launch del paquete.

Qué hace:
  prbt_parameters() devuelve un diccionario con todo lo que necesitan
  move_group y los clientes de MoveIt: URDF, SRDF, cinemática inversa,
  límites, pipelines de planificación (OMPL y Pilz) y controladores.

Por qué un módulo aparte:
  Un archivo .launch.py no se puede importar con import (el nombre lleva
  puntos), así que la función vive aquí. Es la misma función que
  m3_8_moveit_cpp/launch/prbt_params.py (solo cambia este comentario): así
  cada paquete funciona solo y los dos lenguajes usan el mismo modelo.

Documentación oficial:
  https://moveit.picknik.ai/main/doc/examples/urdf_srdf/urdf_srdf_tutorial.html
"""

import os
from typing import Any

from ament_index_python.packages import get_package_share_directory
import xacro
import yaml

# Paquetes del PRBT que publica MoveIt (moveit_resources). Se usan tal cual,
# sin copiarlos: así cualquier corrección de MoveIt llega con apt.
SUPPORT_PKG = 'moveit_resources_prbt_support'
CONFIG_PKG = 'moveit_resources_prbt_moveit_config'


def load_yaml(package: str, relative_path: str) -> dict:
    """Lee un YAML de la carpeta share de un paquete."""
    path = os.path.join(get_package_share_directory(package), relative_path)
    with open(path, encoding='utf-8') as stream:
        return yaml.safe_load(stream)


def prbt_parameters() -> dict:
    """
    Devuelve los parámetros de MoveIt para el PRBT, agrupados por papel.

    Se construyen a mano (en lugar de con MoveItConfigsBuilder) para que cada
    pieza se vea: así se entiende qué lee move_group y de dónde sale.
    """
    support = get_package_share_directory(SUPPORT_PKG)
    config = get_package_share_directory(CONFIG_PKG)

    # 1) URDF: geometría, cinemática y bloque <ros2_control> del brazo.
    urdf = xacro.process_file(os.path.join(support, 'urdf', 'prbt.xacro')).toxml()
    # 2) SRDF: grupos de planificación ('manipulator'), pares de enlaces que
    #    nunca chocan entre sí, etc. Es información «semántica» sobre el URDF.
    srdf = xacro.process_file(os.path.join(config, 'config', 'prbt.srdf.xacro')).toxml()

    # 3) Planificadores. OMPL (muestreo aleatorio, esquiva obstáculos) y Pilz
    #    (trayectorias industriales deterministas: PTP, LIN, CIRC).
    # ERROR TÍPICO: cargar solo el ompl_planning.yaml del PRBT. Ese archivo no
    # trae 'planning_plugins' ni los adaptadores, así que move_group arranca
    # sin planificador. Hay que completarlo, como se hace aquí.
    ompl: dict[str, Any] = {
        'planning_plugins': ['ompl_interface/OMPLPlanner'],
        'request_adapters': [
            'default_planning_request_adapters/ResolveConstraintFrames',
            'default_planning_request_adapters/ValidateWorkspaceBounds',
            'default_planning_request_adapters/CheckStartStateBounds',
            'default_planning_request_adapters/CheckStartStateCollision',
        ],
        'response_adapters': [
            'default_planning_response_adapters/AddTimeOptimalParameterization',
            'default_planning_response_adapters/ValidateSolution',
            # Publica cada plan en /display_planned_path para que RViz lo dibuje.
            'default_planning_response_adapters/DisplayMotionPath',
        ],
    }
    ompl.update(load_yaml(CONFIG_PKG, 'config/ompl_planning.yaml'))
    # OMPL comprueba colisiones en los tramos rectos entre estados cada
    # longest_valid_segment_fraction × (tamaño del espacio articular). Con el
    # valor por defecto (0,005) puede «saltarse» una caja fina que luego sí
    # detecta ValidateSolution, y el plan se rechaza. Afinamos la comprobación.
    ompl['manipulator']['longest_valid_segment_fraction'] = 0.001
    # ERROR TÍPICO: olvidar DisplayMotionPath. En MoveIt 2 el plan ya no lo
    # publica move_group sino este adaptador: sin él, RViz no dibuja ningún
    # plan (ni el panel MotionPlanning ni el display Trajectory).
    # ERROR TÍPICO: declarar Pilz sin el adaptador ValidateSolution. Pilz no
    # esquiva obstáculos y, sin ese adaptador, tampoco comprueba colisiones:
    # devuelve (y move_group ejecuta) un plan que atraviesa la caja.
    # ERROR TÍPICO: poner listas vacías ('request_adapters': []) en un
    # diccionario de parámetros de launch: launch no sabe de qué tipo es una
    # lista vacía y falla al arrancar. Si no hay adaptadores, se omite la clave.
    pilz = {
        'planning_plugins': ['pilz_industrial_motion_planner/CommandPlanner'],
        'request_adapters': ompl['request_adapters'],
        'response_adapters': ['default_planning_response_adapters/ValidateSolution',
                              'default_planning_response_adapters/DisplayMotionPath'],
    }

    return {
        'robot_description': urdf,
        'robot_description_semantic': srdf,
        # 4) IK: el PRBT trae un solver IKFast analítico (plugin compilado).
        'robot_description_kinematics': load_yaml(CONFIG_PKG, 'config/kinematics.yaml'),
        # 5) Límites de velocidad y aceleración (y cartesianos, para Pilz).
        'robot_description_planning': {
            **load_yaml(CONFIG_PKG, 'config/joint_limits.yaml'),
            **load_yaml(CONFIG_PKG, 'config/pilz_cartesian_limits.yaml'),
        },
        'planning_pipelines': ['ompl', 'pilz'],
        'default_planning_pipeline': 'ompl',
        'ompl': ompl,
        'pilz': pilz,
        # 6) Ejecución: MoveIt envía la trayectoria a la acción
        #    /prbt_arm_controller/follow_joint_trajectory de ros2_control.
        'moveit_controller_manager':
            'moveit_simple_controller_manager/MoveItSimpleControllerManager',
        'moveit_simple_controller_manager': load_yaml(CONFIG_PKG, 'config/prbt_controllers.yaml'),
        'trajectory_execution.allowed_execution_duration_scaling': 1.2,
        'trajectory_execution.allowed_goal_duration_margin': 0.5,
        'trajectory_execution.allowed_start_tolerance': 0.01,
        # 7) Que move_group publique la escena para RViz y otros clientes.
        'publish_planning_scene': True,
        'publish_geometry_updates': True,
        'publish_state_updates': True,
        'publish_transforms_updates': True,
    }
