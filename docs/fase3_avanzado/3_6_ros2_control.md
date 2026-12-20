# 3.6 ros2_control

[⬅ Anterior](3_5_comparativa_nav2_easynav.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_7_percepcion.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Las piezas de ros2_control](#21-las-piezas-de-ros2_control)
  - [2.2 El bucle de control: read, update, write](#22-el-bucle-de-control-read-update-write)
  - [2.3 Ciclo de vida del hardware y de los controladores](#23-ciclo-de-vida-del-hardware-y-de-los-controladores)
  - [2.4 El bloque ros2_control del URDF](#24-el-bloque-ros2_control-del-urdf)
  - [2.5 El robot del curso con ros2_control](#25-el-robot-del-curso-con-ros2_control)
  - [2.6 Cuándo usarlo y cuándo no](#26-cuándo-usarlo-y-cuándo-no)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Explicar la arquitectura de [ros2_control](https://control.ros.org/rolling/doc/getting_started/getting_started.html): *controller manager*, controladores, *resource manager*, componentes de hardware e interfaces de mando y de estado.
- Describir el hardware de un robot con el bloque `<ros2_control>` del URDF y cargar los controladores desde un YAML.
- Mover el robot del curso con [`diff_drive_controller`](https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html), tanto en Gazebo como sobre un hardware simulado, sin cambiar ni una línea del controlador.
- Escribir en C++ un componente de hardware (`SystemInterface`) y exportarlo con pluginlib.
- Listar, activar y desactivar controladores desde la línea de comandos y desde un nodo propio (Python y C++).

## 1. El problema

Un robot diferencial necesita siempre lo mismo: convertir la velocidad pedida (`/cmd_vel`) en velocidad de cada rueda, limitar aceleraciones, calcular la odometría y publicar el estado de las ruedas. Lo habitual al empezar es escribir **un nodo por robot** que lo hace todo y, además, habla el protocolo de su placa de motores (serie, CAN…). El resultado: cuando cambias de motores hay que reescribir el nodo; cuando quieres probar en simulación necesitas otro nodo distinto (el sistema `DiffDrive` de Gazebo, con otros parámetros y otro comportamiento); y cada equipo reimplementa la cinemática, la odometría y los límites, con sus propios errores.

```mermaid
flowchart LR
    TEL[teleop] --> CV(["/cmd_vel"])
    CV --> N1["nodo_motores_v1<br/>cinemática + odometría<br/>+ límites + protocolo serie"]
    CV --> N2["plugin DiffDrive de Gazebo<br/>otra cinemática, otros límites"]
    CV --> N3["nodo_motores_v2<br/>¡reescrito para el bus CAN!"]
    N1 --> H1[("Placa de motores A")]
    N2 --> H2[("Gazebo")]
    N3 --> H3[("Placa de motores B")]
    class TEL rosnode
    class CV topic
    class N1,N2,N3 bad
    class H1,H2,H3 hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

Tres implementaciones de lo mismo, que se comportan distinto: lo que funciona en simulación no tiene por qué funcionar en el robot.

## 2. La solución

[**ros2_control**](https://control.ros.org/rolling/) separa el problema en dos mitades que se comunican por una interfaz fija:

- **Controladores**: algoritmos genéricos (un controlador diferencial, uno de trayectorias para un brazo, un *broadcaster* de estados…). No saben qué hardware hay debajo. Son *plugins* que se cargan en marcha.
- **Componentes de hardware**: el código que habla con los motores (o con Gazebo, o con una simulación sencilla). No saben qué controlador hay encima. También son *plugins*.

Entre los dos solo hay **interfaces**: valores con nombre como `left_wheel_joint/velocity`. Un controlador **escribe** en interfaces de **mando** (*command interfaces*) y **lee** interfaces de **estado** (*state interfaces*); el hardware hace lo contrario. Cambiar de hardware es cambiar un nombre de *plugin* en el URDF.

### 2.1 Las piezas de ros2_control

```mermaid
flowchart TB
    CV(["/cmd_vel"]) --> DDC
    subgraph CM["controller_manager (un proceso, un bucle a update_rate Hz)"]
        DDC["diff_drive_controller<br/>(plugin)"]
        JSB["joint_state_broadcaster<br/>(plugin)"]
        RM[("resource manager<br/>interfaces de mando y de estado")]
        DDC -->|"escribe mando<br/>left/right_wheel_joint/velocity"| RM
        RM -->|"lee estado<br/>position, velocity"| DDC
        RM -->|"lee estado"| JSB
        RM <--> HW["componente de hardware<br/>(plugin)"]
    end
    DDC --> OD(["/odom y /tf"])
    JSB --> JS(["/joint_states"])
    HW <-.->|"UNO de estos"| G[("Gazebo<br/>gz_ros2_control/GazeboSimSystem")]
    HW <-.-> S[("Simulación sencilla<br/>m3_6_ros2_control_cpp/DiffBotSimHardware")]
    HW <-.-> R[("Motores reales<br/>driver del fabricante")]
    SP[spawner] -->|"servicios<br/>load / configure / switch"| CM
    class DDC,JSB,SP rosnode
    class CV,OD,JS topic
    class RM param
    class HW,G,S,R hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

| Pieza | Qué hace | En el curso |
|---|---|---|
| **controller_manager** | Nodo que carga controladores y hardware, y ejecuta el bucle de control a `update_rate` Hz. Ofrece servicios (`~/list_controllers`, `~/switch_controller`…) | `ros2_control_node` (hardware sin Gazebo) o el que crea `gz_ros2_control` dentro de Gazebo |
| **Resource manager** | Parte del controller_manager que guarda las interfaces y decide quién puede escribir en cada una (*claim*): un mando solo puede tener un dueño | — |
| **Componente de hardware** | *Plugin* que implementa `read()` (hardware → interfaces de estado) y `write()` (interfaces de mando → hardware). Tres tipos: `SystemInterface` (varias articulaciones), `ActuatorInterface` (una) y `SensorInterface` (solo estados) | `DiffBotSimHardware` (este módulo), `GazeboSimSystem` |
| **Controlador** | *Plugin* con un método `update()` que lee estados y escribe mandos. Suele tener también topics propios | `diff_drive_controller`, `joint_state_broadcaster` |
| **spawner** | Programa que pide al controller_manager que cargue, configure y active un controlador, y termina | Uno por controlador en los launch |

Los controladores disponibles están en el paquete [`ros2_controllers`](https://control.ros.org/rolling/doc/ros2_controllers/doc/controllers_index.html): diferencial, Ackermann, trayectorias de articulaciones, PID, *broadcasters* de IMU y de fuerza…

### 2.2 El bucle de control: read, update, write

El controller_manager ejecuta, en un hilo propio y a frecuencia fija, siempre la misma secuencia:

```mermaid
sequenceDiagram
    participant CM as controller_manager (100 Hz)
    participant HW as hardware (DiffBotSimHardware)
    participant DDC as diff_drive_controller
    participant JSB as joint_state_broadcaster
    loop cada 10 ms
        CM->>HW: read(time, period)
        Note over HW: motores -> interfaces de estado<br/>(posición y velocidad de cada rueda)
        CM->>DDC: update(time, period)
        Note over DDC: último /cmd_vel + límites -> velocidad de cada rueda<br/>estados -> odometría (/odom, /tf)
        CM->>JSB: update(time, period)
        Note over JSB: estados -> /joint_states
        CM->>HW: write(time, period)
        Note over HW: interfaces de mando -> motores
    end
```

Como todo ocurre en el mismo proceso y en el mismo hilo, no hay mensajes de ROS entre controlador y hardware: las interfaces son variables compartidas en memoria. Eso permite bucles de cientos o miles de Hz con retardo predecible, algo imposible con topics.

> **Tiempo real:** el hilo del bucle pide al sistema operativo la política de planificación `SCHED_FIFO`. Sin permisos de tiempo real verás el aviso `Could not enable FIFO RT scheduling policy ... (Operation not permitted)`. Para aprender y simular no importa; con un robot real conviene configurar los permisos como explica la [guía del controller_manager](https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html).

### 2.3 Ciclo de vida del hardware y de los controladores

Componentes de hardware y controladores son **nodos gestionados** ([módulo 2.6](../fase2_intermedio/2_6_lifecycle.md)): pasan por los mismos estados. El spawner lleva cada controlador de `unconfigured` a `active`; el hardware se activa al arrancar el controller_manager.

```mermaid
stateDiagram-v2
    [*] --> unconfigured: on_init()
    unconfigured --> inactive: on_configure()
    inactive --> active: on_activate()
    active --> inactive: on_deactivate()
    inactive --> finalized: on_shutdown()
    note right of active
        Solo en active se ejecutan
        read()/write() del hardware
        y update() del controlador
    end note
```

Un controlador **inactive** sigue cargado, con sus parámetros, pero no escribe en el hardware: es lo que permite **cambiar de controlador en marcha** (por ejemplo, de un controlador de velocidad a uno de posición) con el servicio `switch_controller`.

### 2.4 El bloque ros2_control del URDF

El hardware se describe en el URDF, junto al robot. Este es el bloque del robot del curso (`curso_robot_description/urdf/ros2_control.xacro`); el *plugin* es un argumento de la macro:

```xml
<xacro:macro name="curso_ros2_control" params="hardware_plugin max_wheel_vel:=10.0">
  <ros2_control name="curso_robot_system" type="system">
    <hardware>
      <plugin>${hardware_plugin}</plugin>   <!-- QUIÉN mueve las ruedas -->
    </hardware>
    <joint name="left_wheel_joint">
      <command_interface name="velocity">    <!-- mando: rad/s -->
        <param name="min">${-max_wheel_vel}</param>
        <param name="max">${max_wheel_vel}</param>
      </command_interface>
      <state_interface name="position"/>     <!-- estado: rad -->
      <state_interface name="velocity"/>     <!-- estado: rad/s -->
    </joint>
    <joint name="right_wheel_joint"> ... lo mismo ... </joint>
  </ros2_control>
</xacro:macro>
```

Y los controladores, en un YAML (`curso_robot_description/config/ros2_control.yaml`, fragmento):

```yaml
/**/controller_manager:
  ros__parameters:
    update_rate: 100                       # Hz del bucle read/update/write
    joint_state_broadcaster:
      type: joint_state_broadcaster/JointStateBroadcaster
    diff_drive_controller:
      type: diff_drive_controller/DiffDriveController

/**/diff_drive_controller:
  ros__parameters:
    left_wheel_names: ["left_wheel_joint"]
    right_wheel_names: ["right_wheel_joint"]
    wheel_separation: 0.36                 # los mismos valores que el xacro
    wheel_radius: 0.07
    odom_frame_id: odom
    base_frame_id: base_footprint
    cmd_vel_timeout: 0.5                   # sin órdenes durante 0.5 s: frena
    linear.x.max_velocity: 0.6
    linear.x.max_acceleration: 1.0
    angular.z.max_velocity: 1.5
    angular.z.max_acceleration: 2.0
```

> **Nota de Rolling:** los parámetros de `diff_drive_controller` han cambiado respecto a tutoriales antiguos. `publish_rate` **ya no existe** (la odometría se publica en cada ciclo, a `update_rate`: 100 Hz aquí) y tampoco `linear.x.min_acceleration`; los límites de frenada y de marcha atrás tienen parámetros propios (`linear.x.max_deceleration`, `linear.x.max_acceleration_reverse`…). Comprueba siempre la [página del controlador](https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html) de Rolling.

### 2.5 El robot del curso con ros2_control

El robot del curso admite ahora tres formas de mover las ruedas. Los controladores, el YAML y el bloque `<ros2_control>` son los mismos en las dos últimas: solo cambia el *plugin*.

| Modo | Cómo se lanza | Quién mueve las ruedas | `/odom` y TF `odom → base_footprint` |
|---|---|---|---|
| Por defecto (fases 2 y 3) | `ros2 launch curso_robot_gazebo sim.launch.py` | Sistema `DiffDrive` de Gazebo | `DiffDrive` (vía `ros_gz_bridge`) |
| Gazebo + ros2_control | `ros2 launch curso_robot_gazebo sim.launch.py use_ros2_control:=true` | `gz_ros2_control/GazeboSimSystem` | `diff_drive_controller` |
| Sin Gazebo (este módulo) | `ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py` | `m3_6_ros2_control_cpp/DiffBotSimHardware` | `diff_drive_controller` |

Con `use_ros2_control:=true`, el xacro cambia el sistema `DiffDrive` por el *plugin* de Gazebo `gz_ros2_control-system`, que crea **dentro de Gazebo** un controller_manager con el hardware `GazeboSimSystem`; el launch arranca los dos spawners y un puente que ya no lleva `cmd_vel`, `odom`, `tf` ni `joint_states` (`config/bridge_sensors.yaml`). Los topics que ven tus nodos son los mismos (`/cmd_vel` de tipo `TwistStamped`, `/odom`, `/tf`, `/joint_states`): Nav2, EasyNav o tu teleoperación funcionan igual.

```mermaid
flowchart LR
    subgraph D["Modo por defecto"]
        A1(["/cmd_vel"]) --> B1[ros_gz_bridge] --> C1[("Gazebo: DiffDrive")]
    end
    subgraph R["use_ros2_control:=true"]
        A2(["/cmd_vel"]) --> C2["diff_drive_controller"]
        C2 --> H2[("Gazebo: GazeboSimSystem")]
    end
    class A1,A2 topic
    class B1,C2 rosnode
    class C1,H2 hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

No son equivalentes: `diff_drive_controller` **limita** la velocidad (0.6 m/s) y **frena** si dejan de llegar órdenes; el `DiffDrive` de Gazebo mantiene la última orden para siempre. Lo mides en el [ejercicio 1](#6-ejercicios).

### 2.6 Cuándo usarlo y cuándo no

**Úsalo** cuando escribas el *driver* de un robot propio (ganas controladores probados, odometría, límites y la misma configuración en simulación y en el robot real), cuando necesites bucles rápidos y deterministas (brazos, control de fuerza) o cuando quieras cambiar de controlador en marcha. MoveIt 2 ([módulo 3.8](3_8_moveit2.md)) y la mayoría de robots comerciales con ROS 2 lo usan.

**No hace falta** si tu robot ya trae un *driver* de ROS 2 que publica `/odom` y acepta `/cmd_vel` (muchos robots comerciales), o si solo necesitas leer un sensor que ya publica en un topic. Y no sustituye a la navegación: ros2_control ejecuta la orden de velocidad, no decide cuál dar.

## 3. Ejemplo guiado

El ejemplo tiene dos partes:

1. **Un componente de hardware simulado** (`DiffBotSimHardware`), sin Gazebo: cada rueda gira exactamente a la velocidad ordenada y su posición es la integral. Solo existe en C++: los *plugins* de ros2_control se cargan con pluginlib, que **exige C++**.
2. **Un cliente del controller_manager** (`controller_client`), en Python y en C++ con el mismo comportamiento: lista los controladores y activa o desactiva uno con los servicios `list_controllers` y `switch_controller`.

### 3.1 Python

```text
m3_6_ros2_control_py/
├── package.xml
├── setup.py
├── setup.cfg
├── resource/m3_6_ros2_control_py
├── m3_6_ros2_control_py/
│   ├── __init__.py
│   ├── py.typed
│   └── controller_client.py      # nodo controller_client
└── test/                         # flake8, pep257, mypy, xmllint, copyright
```

El nodo usa los servicios del controller_manager (paquete `controller_manager_msgs`). Fragmento de [`controller_client.py`](../../ros2_ws/src/m3_6_ros2_control_py/m3_6_ros2_control_py/controller_client.py):

```python
# Parámetros: qué hacer (list | activate | deactivate), con qué controlador
# y con qué controller_manager (con varios robots, cada uno tiene el suyo).
self.command_ = self.declare_parameter('command', 'list').value
self.controller_ = self.declare_parameter('controller', 'diff_drive_controller').value
self.manager_ = self.declare_parameter('controller_manager', '/controller_manager').value
self.switch_client_ = self.create_client(
    SwitchController, f'{self.manager_}/switch_controller')
...
request = SwitchController.Request()
request.deactivate_controllers = [self.controller_]
# STRICT: si algo no se puede hacer, no se hace NADA y ok = False.
request.strictness = SwitchController.Request.STRICT
request.timeout = Duration(sec=2)
future = self.switch_client_.call_async(request)
rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
```

El `package.xml` declara las dependencias de ejecución; rosdep las instala todas:

```xml
<depend>rclpy</depend>
<depend>controller_manager_msgs</depend>   <!-- ListControllers, SwitchController -->
<depend>builtin_interfaces</depend>        <!-- Duration del timeout -->
<exec_depend>m3_6_ros2_control_cpp</exec_depend>  <!-- el launch del hardware simulado -->
```

Compilar y ejecutar (dos terminales; primero el hardware simulado del [apartado 3.2](#32-c)):

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m3_6_ros2_control_py
source install/setup.bash

# Terminal 1: robot_state_publisher + controller_manager + controladores
ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py

# Terminal 2
ros2 run m3_6_ros2_control_py controller_client
ros2 run m3_6_ros2_control_py controller_client --ros-args -p command:=deactivate
ros2 run m3_6_ros2_control_py controller_client --ros-args -p command:=activate -p controller:=nonexistent
```

Salida real (sin las marcas de tiempo):

```text
[INFO] [controller_client]: Controladores en /controller_manager:
[INFO] [controller_client]:   joint_state_broadcaster  active    joint_state_broadcaster/JointStateBroadcaster
[INFO] [controller_client]:   diff_drive_controller    active    diff_drive_controller/DiffDriveController

[INFO] [controller_client]: Desactivando diff_drive_controller...
[INFO] [controller_client]: Hecho
[INFO] [controller_client]: Controladores en /controller_manager:
[INFO] [controller_client]:   joint_state_broadcaster  active    joint_state_broadcaster/JointStateBroadcaster
[INFO] [controller_client]:   diff_drive_controller    inactive  diff_drive_controller/DiffDriveController

[INFO] [controller_client]: Activando nonexistent...
[ERROR] [controller_client]: El cambio falló: Could not activate controller with name 'nonexistent' because no controller with this name exists
```

Con el controlador `inactive`, las órdenes en `/cmd_vel` ya no mueven el robot (nadie escribe en las interfaces de mando de las ruedas). En el último caso el programa termina con código de salida 1, útil en *scripts*.

### 3.2 C++

```text
m3_6_ros2_control_cpp/
├── CMakeLists.txt
├── package.xml
├── m3_6_ros2_control_cpp.xml                  # descripción del plugin (pluginlib)
├── include/m3_6_ros2_control_cpp/diffbot_sim_hardware.hpp
├── src/
│   ├── diffbot_sim_hardware.cpp               # el componente de hardware
│   └── controller_client.cpp                  # nodo controller_client
├── urdf/diffbot_sim.urdf.xacro                # robot del curso + <ros2_control> con nuestro plugin
├── launch/diffbot_sim.launch.py
└── rviz/diffbot_sim.rviz
```

**El componente de hardware.** Hereda de `hardware_interface::SystemInterface` y sobrescribe cinco métodos ([`diffbot_sim_hardware.cpp`](../../ros2_ws/src/m3_6_ros2_control_cpp/src/diffbot_sim_hardware.cpp)):

```cpp
hardware_interface::CallbackReturn DiffBotSimHardware::on_init(
  const hardware_interface::HardwareComponentInterfaceParams & params)
{
  // Primero la clase base: guarda el bloque <ros2_control> del URDF y crea
  // las interfaces declaradas. ERROR TÍPICO: olvidar esta llamada.
  if (hardware_interface::SystemInterface::on_init(params) !=
    hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }
  for (const auto & joint : get_hardware_info().joints) {
    // ... comprobar 1 mando de velocidad y 2 estados por rueda ...
    joints_.push_back(joint.name);
  }
  commanded_velocity_.assign(joints_.size(), 0.0);   // memoria reservada AQUÍ,
  position_.assign(joints_.size(), 0.0);             // no en read()/write()
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::return_type DiffBotSimHardware::read(
  const rclcpp::Time &, const rclcpp::Duration & period)
{
  // Simulación ideal: la rueda gira a la velocidad ordenada.
  for (std::size_t i = 0; i < joints_.size(); ++i) {
    position_[i] += commanded_velocity_[i] * period.seconds();
    set_state(joints_[i] + "/" + hardware_interface::HW_IF_POSITION, position_[i]);
    set_state(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, commanded_velocity_[i]);
  }
  return hardware_interface::return_type::OK;
}

hardware_interface::return_type DiffBotSimHardware::write(
  const rclcpp::Time &, const rclcpp::Duration &)
{
  // Lo que diff_drive_controller dejó en los mandos. En un driver real, aquí
  // se enviaría por el bus (CAN, serie...).
  for (std::size_t i = 0; i < joints_.size(); ++i) {
    commanded_velocity_[i] =
      get_command<double>(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY);
  }
  return hardware_interface::return_type::OK;
}

PLUGINLIB_EXPORT_CLASS(
  m3_6_ros2_control_cpp::DiffBotSimHardware, hardware_interface::SystemInterface)
```

> **Nota de Rolling:** muchos tutoriales usan la firma antigua `on_init(const hardware_interface::HardwareInfo &)` e implementan `export_state_interfaces()` y `export_command_interfaces()` con punteros a variables propias. En Rolling, `on_init` recibe `HardwareComponentInterfaceParams`, la clase base crea las interfaces declaradas en el URDF y se accede a ellas con `set_state()`, `get_state()`, `set_command()` y `get_command()`. El ejemplo usa la forma actual, la que describe la guía [Writing a Hardware Component](https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html).

**pluginlib.** Tres piezas hacen que el controller_manager encuentre la clase por su nombre:

1. La macro `PLUGINLIB_EXPORT_CLASS` al final del `.cpp` (arriba).
2. El archivo [`m3_6_ros2_control_cpp.xml`](../../ros2_ws/src/m3_6_ros2_control_cpp/m3_6_ros2_control_cpp.xml), que dice en qué biblioteca está:

   ```xml
   <library path="m3_6_ros2_control_cpp">
     <class name="m3_6_ros2_control_cpp/DiffBotSimHardware"
            type="m3_6_ros2_control_cpp::DiffBotSimHardware"
            base_class_type="hardware_interface::SystemInterface">
       <description>Hardware simulado de un robot diferencial...</description>
     </class>
   </library>
   ```

3. El `CMakeLists.txt`, que compila una **biblioteca compartida** (no un ejecutable) y registra el XML:

   ```cmake
   add_library(${PROJECT_NAME} SHARED src/diffbot_sim_hardware.cpp)
   # ament_target_dependencies está obsoleto en Rolling: enlazamos con los targets.
   target_link_libraries(${PROJECT_NAME} PUBLIC
     ${hardware_interface_TARGETS} ${rclcpp_TARGETS} ${rclcpp_lifecycle_TARGETS}
     pluginlib::pluginlib)
   # El primer argumento es el paquete de la CLASE BASE (hardware_interface).
   pluginlib_export_plugin_description_file(hardware_interface m3_6_ros2_control_cpp.xml)
   install(TARGETS ${PROJECT_NAME}
     EXPORT export_${PROJECT_NAME}
     ARCHIVE DESTINATION lib
     LIBRARY DESTINATION lib
     RUNTIME DESTINATION bin)
   ...
   ament_export_targets(export_${PROJECT_NAME} HAS_LIBRARY_TARGET)
   ```

El URDF [`diffbot_sim.urdf.xacro`](../../ros2_ws/src/m3_6_ros2_control_cpp/urdf/diffbot_sim.urdf.xacro) reutiliza el robot del curso y la macro de la sección 2.4 con nuestro *plugin*:

```xml
<xacro:include filename="$(find curso_robot_description)/urdf/curso_robot.urdf.xacro"/>
<xacro:curso_ros2_control hardware_plugin="m3_6_ros2_control_cpp/DiffBotSimHardware"/>
```

**El launch** ([`diffbot_sim.launch.py`](../../ros2_ws/src/m3_6_ros2_control_cpp/launch/diffbot_sim.launch.py)) arranca cuatro procesos:

```python
controller_manager = Node(
    package='controller_manager',
    executable='ros2_control_node',
    parameters=[controllers_file],                 # ros2_control.yaml
    # El controller_manager lee el URDF del topic ~/robot_description
    # (/controller_manager/robot_description); lo publica robot_state_publisher
    # en /robot_description.
    remappings=[('~/robot_description', '/robot_description')],
)
diff_drive_spawner = Node(
    package='controller_manager',
    executable='spawner',
    arguments=[
        'diff_drive_controller',
        '--param-file', controllers_file,
        # Los topics del controlador son ~/cmd_vel y ~/odom: los llevamos a
        # /cmd_vel y /odom, los de siempre.
        '--controller-ros-args',
        '-r /diff_drive_controller/cmd_vel:=/cmd_vel '
        '-r /diff_drive_controller/odom:=/odom',
    ],
)
```

El nodo `controller_client` en C++ hace lo mismo que el de Python con `rclcpp::Client` y `rclcpp::spin_until_future_complete` ([`controller_client.cpp`](../../ros2_ws/src/m3_6_ros2_control_cpp/src/controller_client.cpp)).

Compilar y ejecutar:

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-up-to m3_6_ros2_control_cpp \
  --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash

ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py rviz:=true      # terminal 1
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped \
  "{twist: {linear: {x: 0.2}, angular: {z: 0.5}}}"                     # terminal 2
ros2 run m3_6_ros2_control_cpp controller_client                        # terminal 3
```

Salida real del launch (fragmento, sin marcas de tiempo):

```text
[ros2_control_node-2] [INFO] [controller_manager]: update rate is 100 Hz
[ros2_control_node-2] [WARN] [controller_manager]: Could not enable FIFO RT scheduling policy: with error number <1>(Operation not permitted). ...
[ros2_control_node-2] [INFO] [controller_manager]: Received robot description from topic.
[ros2_control_node-2] [INFO] [controller_manager]: Loaded hardware 'curso_robot_system' from plugin 'm3_6_ros2_control_cpp/DiffBotSimHardware'
[ros2_control_node-2] [INFO] [controller_manager.hardware_component.system.curso_robot_system]: DiffBotSimHardware listo con 2 ruedas
[ros2_control_node-2] [INFO] [controller_manager.hardware_component.system.curso_robot_system]: Hardware activado: las ruedas aceptan órdenes
[spawner-3] [INFO] [spawner_joint_state_broadcaster]: Configured and activated joint_state_broadcaster
[ros2_control_node-2] [WARN] [diff_drive_controller]: Please use tilde ('~') character in 'tf_frame_prefix' as it replaced with node namespace
[spawner-4] [INFO] [spawner_diff_drive_controller]: Configured and activated diff_drive_controller
[ros2_control_node-2] [WARN] [diff_drive_controller]: Velocity command timed out. Braking.
```

El aviso de `tf_frame_prefix` es inofensivo (el valor por defecto está vacío y no se usa prefijo). `Velocity command timed out. Braking.` aparece cada vez que dejas de publicar en `/cmd_vel` durante más de `cmd_vel_timeout` (0.5 s): el controlador frena el robot.

Tras 5 s con la orden (0.2 m/s, 0.5 rad/s), los valores medidos con `ros2 topic echo --once /odom` y `ros2 topic echo --once /joint_states` muestran el robot girando en círculo, con la rueda exterior (la derecha) más rápida:

| Magnitud | Valor medido |
|---|---|
| `/odom` posición (x, y) | (0.332, 0.630) m |
| `/odom` orientación (z, w) | (0.890, 0.456): unos 2.2 rad de giro |
| `/joint_states` posición (izquierda, derecha) | (6.90, 18.19) rad |

![RViz con el robot del curso moviéndose sobre el hardware simulado de ros2_control](assets/3_6_diffbot_rviz.png)

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Componente de hardware | **No es posible**: pluginlib carga bibliotecas C++ | `SystemInterface` + `PLUGINLIB_EXPORT_CLASS` + XML de descripción |
| Controladores propios | **No es posible** (mismo motivo) | `controller_interface::ControllerInterface` |
| Cliente del controller_manager | `create_client` + `call_async` + `rclpy.spin_until_future_complete` | `create_client` + `async_send_request` + `rclcpp::spin_until_future_complete` |
| Tipos de los mensajes | `controller_manager_msgs.srv.SwitchController` | `controller_manager_msgs::srv::SwitchController` |
| Dónde encaja | Herramientas, pruebas, supervisión (cambiar de controlador según la misión) | Todo lo que va dentro del bucle de control |

## 4. Inspección y depuración

La CLI `ros2 control` (paquete [`ros2controlcli`](https://control.ros.org/rolling/doc/ros2_control/ros2controlcli/doc/userdoc.html)) habla con los servicios del controller_manager. Salida real con `diffbot_sim.launch.py` en marcha:

```text
$ ros2 control list_controllers
diff_drive_controller   diff_drive_controller/DiffDriveController      active
joint_state_broadcaster joint_state_broadcaster/JointStateBroadcaster  active

$ ros2 control list_hardware_components
Hardware Component 1
	name: curso_robot_system
	type: system
	plugin name: m3_6_ros2_control_cpp/DiffBotSimHardware
	state: id=3 label=active
	read/write rate: 100 Hz
	is_async: False
	command interfaces
		right_wheel_joint/velocity [available] [claimed]
		left_wheel_joint/velocity [available] [claimed]

$ ros2 control list_hardware_interfaces
command interfaces
	diff_drive_controller/angular/velocity [available] [unclaimed]
	diff_drive_controller/linear/velocity [available] [unclaimed]
	left_wheel_joint/velocity [available] [claimed]
	right_wheel_joint/velocity [available] [claimed]
state interfaces
	left_wheel_joint/position
	left_wheel_joint/velocity
	right_wheel_joint/position
	right_wheel_joint/velocity
```

`[claimed]` indica que un controlador (aquí, `diff_drive_controller`) es el dueño de ese mando. Las dos interfaces `diff_drive_controller/...` son interfaces **del propio controlador**: permitirían encadenar otro controlador encima (*chaining*).

Otras órdenes útiles:

| Orden | Para qué |
|---|---|
| `ros2 control switch_controllers --deactivate diff_drive_controller` | Lo mismo que el `controller_client` del ejemplo |
| `ros2 control list_controller_types` | Controladores instalados que se pueden cargar |
| `ros2 node list` | Además de los controladores, en Rolling aparece un nodo por componente de hardware (`/curso_robot_system`) |
| `ros2 topic hz /odom` | 100 Hz: la odometría se publica en cada ciclo |
| `ros2 param get /diff_drive_controller wheel_separation` | Los parámetros de cada controlador son parámetros de su nodo |
| `ros2 run rqt_controller_manager rqt_controller_manager` | Interfaz gráfica para ver y cambiar el estado de los controladores |

> **Nota de Rolling: `rqt_controller_manager` no tiene binario.** El paquete forma parte de la release de ros2_control para Rolling (6.14.0), pero el buildfarm solo genera su paquete de fuentes: no hay trabajo binario para Ubuntu 26.04 y `apt-cache policy ros-rolling-rqt-controller-manager` no da ningún candidato, ni en el repositorio principal ni en el de pruebas. Sus dependencias sí se resuelven con rosdep, así que se compila desde el código, en la misma versión que el resto de ros2_control instalado. Para no compilar otra vez todo ros2_control (y tapar a los binarios), se clona **solo esa carpeta** con un *sparse checkout*:
>
> ```bash
> cd ~/ws/ros_ws/src/curso_ros2/ros2_ws/src/externos
> dpkg -s ros-rolling-controller-manager | grep Version     # 6.14.0-1resolute...: usa ese tag
> git clone --filter=blob:none --sparse --depth 1 --branch 6.14.0 \
>     https://github.com/ros-controls/ros2_control.git
> git -C ros2_control sparse-checkout set rqt_controller_manager
> cd ../.. && rosdep install --from-paths src --ignore-src -r -y
> colcon build --symlink-install --packages-select rqt_controller_manager
> ```
>
> Al abrirlo, el desplegable **namespace** aparece vacío aunque el `controller_manager` esté en marcha: el plugin lo ha encontrado, pero no lo selecciona. Elige `/controller_manager` en la lista.

![rqt_controller_manager con los dos controladores activos](assets/3_6_rqt_controller_manager.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El spawner falla con `The 'type' param was not defined for 'diff_drive_controller'` | El `type` del controlador está solo en su propio bloque del YAML | Pon `<controlador>: type: ...` dentro de `controller_manager: ros__parameters:` |
| El controlador no se configura: `wheel_separation ... doesn't comply with floating point range` | El controller_manager de `gz_ros2_control` no pasa el YAML a los controladores: `wheel_separation` vale 0 | Añade `--param-file <yaml>` a cada spawner |
| `Loaded hardware ... failed` / `Could not find library corresponding to plugin` | El nombre del `<plugin>` del URDF no coincide con el del XML de pluginlib, o falta `pluginlib_export_plugin_description_file` | Copia el `name` exacto del XML; recompila y vuelve a hacer `source install/setup.bash` |
| El controller_manager espera para siempre: `The resource manager is not yet initialized, will wait for the robot description` | No recibe el URDF por `~/robot_description` | Remapea `('~/robot_description', '/robot_description')` y comprueba que `robot_state_publisher` está en marcha |
| El robot no se mueve aunque publicas en `/cmd_vel` | Falta el remapeo de `/diff_drive_controller/cmd_vel`, el controlador está `inactive`, o publicas `Twist` en vez de `TwistStamped` | `ros2 topic info /cmd_vel` (1 suscriptor), `ros2 control list_controllers`, y usa `geometry_msgs/msg/TwistStamped` |
| El robot se para a los 0.5 s de publicar una sola orden | `cmd_vel_timeout`: es el comportamiento esperado | Publica de forma continua (`-r 10`) o sube `cmd_vel_timeout` |
| El robot gira de más o de menos y la odometría no cuadra | `wheel_separation` o `wheel_radius` no son los del URDF | Copia los valores del xacro |
| El hardware se comporta de forma errática o el bucle se retrasa | Reservas de memoria, logs o esperas dentro de `read()`/`write()` | Reserva en `on_init`; usa `RCLCPP_*_THROTTLE` si necesitas logs |

## 6. Ejercicios

**Ejercicio 1 — `diff_drive_controller` frente al `DiffDrive` de Gazebo.** Lanza la simulación del curso en los dos modos (`sim.launch.py` y `sim.launch.py use_ros2_control:=true`). En cada uno, ordena 1.0 m/s durante 3 s, deja de publicar y mide la velocidad de `/odom` a los 3 s y 0.3, 0.6, 1.0 y 2.0 s después de la última orden. Repite con el hardware simulado (`diffbot_sim.launch.py`). Explica las diferencias con los parámetros de `ros2_control.yaml`.

<details><summary>Pista</summary>

Un pequeño nodo de Python que publique `TwistStamped` a 10 Hz y se suscriba a `/odom` te da las medidas con precisión; a mano, con `ros2 topic pub` y `ros2 topic echo /odom --field twist.twist.linear.x`, también se ve la tendencia. Mira `linear.x.max_velocity` y `cmd_vel_timeout`.

</details>

[Ver solución](soluciones/3_6_ros2_control.md#ejercicio-1)

**Ejercicio 2 — Hardware simulado con inercia.** Las ruedas de `DiffBotSimHardware` alcanzan al instante la velocidad ordenada, algo que ningún motor real hace. Crea un nuevo componente de hardware, `MotorLagHardware`, en el que cada rueda responda como un sistema de primer orden con constante de tiempo `time_constant` (un parámetro del bloque `<hardware>` del URDF). Ordena 0.35 m/s (5 rad/s en cada rueda) y compara la velocidad de la rueda en `/joint_states` cada 0.5 s con `time_constant = 0.5` s y con `time_constant = 0` (motor ideal).

<details><summary>Pista</summary>

Los parámetros de `<hardware><param name="...">` llegan en `get_hardware_info().hardware_parameters` (un mapa de `std::string`). Un primer orden discreto: `v += (v_cmd - v) * (1 - exp(-dt / tau))`. Para el URDF no puedes reutilizar la macro `curso_ros2_control` tal cual, porque no tiene parámetros de hardware: escribe el bloque `<ros2_control>` completo.

</details>

[Ver solución](soluciones/3_6_ros2_control.md#ejercicio-2)

**Ejercicio 3 (reto abierto) — Un controlador propio o un driver real.** Elige uno: (a) escribe un controlador propio (`controller_interface::ControllerInterface`) que limite la velocidad de las ruedas según la distancia al obstáculo más cercano del láser; o (b) si tienes una placa de motores, escribe su componente de hardware y conduce el robot real con el **mismo** YAML de controladores que en simulación.

<details><summary>Pista</summary>

Para (a), parte del tutorial [Writing a new controller](https://control.ros.org/rolling/doc/ros2_controllers/doc/writing_new_controller.html) y recuerda que `update()` corre en el hilo de tiempo real: recibe el láser con un buffer de tiempo real (`realtime_tools`), no con una cola sin límite. Para (b), lo más delicado es `on_activate`: lee la posición actual de los motores antes de aceptar órdenes.

</details>

[Ver solución](soluciones/3_6_ros2_control.md#ejercicio-3)

## 7. Resumen

- ros2_control separa **controladores** (algoritmos genéricos) y **hardware** (código específico) mediante **interfaces de mando y de estado** con nombre.
- El **controller_manager** ejecuta a frecuencia fija `read()` → `update()` → `write()` en un solo hilo: sin mensajes entre controlador y hardware.
- El hardware se describe en el bloque `<ros2_control>` del URDF; cambiar de Gazebo a un robot real es cambiar el `<plugin>`.
- Los controladores se declaran en un YAML (`type` dentro de `controller_manager`) y los arranca el **spawner**.
- `diff_drive_controller` da cinemática, odometría, límites y parada por *timeout*; el `DiffDrive` de Gazebo no limita ni frena.
- Componentes de hardware y controladores son *plugins* de **pluginlib** y por eso se escriben en C++; desde Python se supervisan con los servicios del controller_manager.
- `ros2 control list_controllers`, `list_hardware_interfaces` y `switch_controllers` son las herramientas básicas de depuración.

## 8. Para saber más

- [ros2_control: Getting Started](https://control.ros.org/rolling/doc/getting_started/getting_started.html)
- [Writing a Hardware Component](https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html)
- [controller_manager](https://control.ros.org/rolling/doc/ros2_control/controller_manager/doc/userdoc.html)
- [diff_drive_controller](https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html)
- [joint_state_broadcaster](https://control.ros.org/rolling/doc/ros2_controllers/joint_state_broadcaster/doc/userdoc.html)
- [Lista de controladores de ros2_controllers](https://control.ros.org/rolling/doc/ros2_controllers/doc/controllers_index.html)
- [Writing a new controller](https://control.ros.org/rolling/doc/ros2_controllers/doc/writing_new_controller.html)
- [ros2controlcli (`ros2 control`)](https://control.ros.org/rolling/doc/ros2_control/ros2controlcli/doc/userdoc.html)
- [gz_ros2_control: ros2_control en Gazebo](https://control.ros.org/rolling/doc/gz_ros2_control/doc/index.html)
- [ros2_control_demos: ejemplos oficiales](https://control.ros.org/rolling/doc/ros2_control_demos/doc/index.html)
- [pluginlib: crear y usar plugins](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html)

[⬅ Anterior](3_5_comparativa_nav2_easynav.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_7_percepcion.md)
