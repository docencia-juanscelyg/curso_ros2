# Introducción práctica a ROS 2

**Curso de ROS 2 de nivel básico a avanzado, con ROS 2 Lyrical Luth, en Python y en C++.**

Este curso te lleva desde la instalación de ROS 2 hasta la navegación autónoma de un robot simulado. Está pensado para cualquier persona con conocimientos básicos de programación que quiera iniciarse en ROS 2. Cada módulo parte de un **problema real de un robot**, presenta la **solución que ofrece ROS 2**, la explica con **diagramas** y la pone en práctica con **código ejecutable en Python y en C++**, comentado línea a línea, y con **ejercicios resueltos**.

## Contenido

- [Índice general](#índice-general)
- [Requisitos previos](#requisitos-previos)
- [Cómo usar este curso](#cómo-usar-este-curso)
- [Recorrido del curso](#recorrido-del-curso)
- [Calendario orientativo](#calendario-orientativo)
- [Leyenda de colores de los diagramas](#leyenda-de-colores-de-los-diagramas)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Convenciones](#convenciones)
- [Para saber más](#para-saber-más)

## Índice general

### [0 · Preparación del entorno](docs/00_preparacion/README.md)

- [Instalación de Lyrical, rosdep, VS Code y primera prueba](docs/00_preparacion/README.md) · [Soluciones](docs/00_preparacion/soluciones_m0.md)

### [Fase 1 · Básico](docs/fase1_basico/README.md)

| Módulo | Tema |
|---|---|
| [1.1 Entorno y workspace](docs/fase1_basico/1_1_entorno_workspace.md) | Workspace, colcon, underlay/overlay |
| [1.2 Nodos y grafo](docs/fase1_basico/1_2_nodos_grafo.md) | Nodos, descubrimiento, `rqt_graph` |
| [1.3 Topics](docs/fase1_basico/1_3_topics.md) | Publicar y suscribirse |
| [1.4 Interfaces](docs/fase1_basico/1_4_interfaces.md) | `.msg`, `.srv`, `.action` propios |
| [1.5 Servicios](docs/fase1_basico/1_5_servicios.md) | Petición/respuesta |
| [1.6 Acciones](docs/fase1_basico/1_6_acciones.md) | Objetivo, feedback, resultado, cancelación |
| [1.7 Parámetros y launch](docs/fase1_basico/1_7_parametros_launch.md) | YAML, launch, remapping, namespaces |
| [1.8 Herramientas](docs/fase1_basico/1_8_herramientas.md) | CLI, rqt, RViz, rosbag2 |
| [P1 Proyecto: tortuga patrullera](docs/fase1_basico/proyecto_fase1.md) | Integración de la fase 1 |

### [Fase 2 · Intermedio](docs/fase2_intermedio/README.md)

| Módulo | Tema |
|---|---|
| [2.1 TF2](docs/fase2_intermedio/2_1_tf2.md) | Transformaciones estáticas y dinámicas |
| [2.2 URDF y xacro](docs/fase2_intermedio/2_2_urdf_xacro.md) | Descripción del robot |
| [2.3 Gazebo](docs/fase2_intermedio/2_3_gazebo.md) | Simulación y `ros_gz_bridge` |
| [2.4 QoS y DDS](docs/fase2_intermedio/2_4_qos_dds.md) | Fiabilidad, durabilidad, historial |
| [2.5 Executors](docs/fase2_intermedio/2_5_executors.md) | Executors y callback groups |
| [2.6 Lifecycle](docs/fase2_intermedio/2_6_lifecycle.md) | Nodos gestionados |
| [2.7 Componentes](docs/fase2_intermedio/2_7_componentes.md) | Composición e intra-process |
| [2.8 Testing](docs/fase2_intermedio/2_8_testing.md) | pytest, gtest, launch_testing |
| [P2 Proyecto: robot diferencial simulado](docs/fase2_intermedio/proyecto_fase2.md) | Integración de la fase 2 |

### [Fase 3 · Avanzado](docs/fase3_avanzado/README.md)

| Módulo | Tema |
|---|---|
| [3.1 SLAM y localización](docs/fase3_avanzado/3_1_slam_localizacion.md) | slam_toolbox, AMCL |
| [3.2 Nav2](docs/fase3_avanzado/3_2_nav2.md) | Planificadores, controladores, costmaps, BT |
| [3.3 EasyNav: arquitectura](docs/fase3_avanzado/3_3_easynav_arquitectura.md) | Estado de navegación compartido |
| [3.4 EasyNav: plugins y mapas](docs/fase3_avanzado/3_4_easynav_plugins_mapas.md) | pluginlib, costmap, NavMap |
| [3.5 Comparativa Nav2 vs EasyNav](docs/fase3_avanzado/3_5_comparativa_nav2_easynav.md) | Métricas en el mismo escenario |
| [3.6 ros2_control](docs/fase3_avanzado/3_6_ros2_control.md) | Hardware interfaces, controller manager |
| [3.7 Percepción](docs/fase3_avanzado/3_7_percepcion.md) | cv_bridge, image_transport, PCL |
| [3.8 MoveIt 2 (opcional)](docs/fase3_avanzado/3_8_moveit2.md) | Planificación de brazos |
| [3.9 Distribuido y micro-ROS](docs/fase3_avanzado/3_9_distribuido_microros.md) | Domain IDs, Zenoh, micro-ROS |
| [3.10 Rendimiento y reproducibilidad](docs/fase3_avanzado/3_10_rendimiento_reproducibilidad.md) | ros2_tracing, Docker, CI |
| [P3 Proyecto final](docs/fase3_avanzado/proyecto_final.md) | Navegación autónoma reproducible |

### Material de referencia

- [Glosario](docs/glosario.md)
- [Chuleta de comandos (`ros2`, `colcon`, `rosdep`)](docs/chuleta_comandos.md)
- [Capturas pendientes](docs/capturas_pendientes.md)

## Requisitos previos

**Conocimientos**

- Programación básica en **Python** (funciones, clases, módulos).
- Lectura de **C++** básico (clases, punteros, `#include`). Los conceptos avanzados, como los *smart pointers* o las lambdas, se explican en el curso.
- Manejo elemental de la **terminal de Linux** (`cd`, `ls`, variables de entorno, `sudo`).

**Equipo**

| Elemento | Versión del curso |
|---|---|
| Sistema operativo | Ubuntu 26.04 LTS «Resolute Raccoon» (plataforma de Lyrical) |
| ROS 2 | Lyrical Luth, desde los paquetes deb oficiales |
| Simulador | Gazebo Jetty (vendor packages de ROS) |
| Editor | Visual Studio Code ≥ 1.121 (renderiza Mermaid de serie) |
| Hardware | Un PC con 8 GB de RAM como mínimo (16 GB recomendados para Gazebo y Nav2). No hace falta un robot real: todo tiene alternativa simulada |

Todo se instala paso a paso en el [módulo 0](docs/00_preparacion/README.md).

> **Sobre las salidas que muestran los módulos.** El curso se escribió con ROS 2 Rolling y se migró a Lyrical en diciembre de 2026. Con Lyrical se ha comprobado que todos los paquetes compilan sin avisos, que los tests pasan y que los ejemplos funcionan (las capturas se han vuelto a hacer). Las salidas de terminal que no dependen de la versión se han conservado; los experimentos con números de la fase 3 que se han repetido con Lyrical lo indican en su página. Las marcas de tiempo, los PID y las latencias cambian en cada ejecución.

## Cómo usar este curso

1. Sigue el [módulo 0](docs/00_preparacion/README.md) para instalar ROS 2 Lyrical y configurar VS Code.
2. Abre la carpeta `curso_ros2` en VS Code **desde una terminal con ROS activado** (`source /opt/ros/lyrical/setup.bash && code .`). Usa `Ctrl+Shift+V` para ver la documentación con los diagramas renderizados.
3. Recorre los módulos en orden dentro de cada fase. Cada página tiene barras de navegación arriba y abajo.
4. En cada módulo, lee el problema y la solución, ejecuta el ejemplo guiado en los dos lenguajes, inspecciona el sistema con las herramientas y haz los ejercicios **antes** de consultar las soluciones.
5. Al final de cada fase hay un **proyecto** que integra lo aprendido.

Todos los comandos del curso se ejecutan desde `curso_ros2/ros2_ws`, salvo que se indique otra cosa:

```bash
cd curso_ros2/ros2_ws
source /opt/ros/lyrical/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
```

## Recorrido del curso

```mermaid
flowchart TD
    M0[0 Preparación del entorno] --> F1

    subgraph F1 [Fase 1 · Básico]
        direction LR
        M11[1.1 Workspace] --> M12[1.2 Nodos] --> M13[1.3 Topics] --> M14[1.4 Interfaces]
        M14 --> M15[1.5 Servicios] --> M16[1.6 Acciones] --> M17[1.7 Parámetros y launch] --> M18[1.8 Herramientas]
    end
    F1 --> P1(P1 Tortuga patrullera)
    P1 --> F2

    subgraph F2 [Fase 2 · Intermedio]
        direction LR
        M21[2.1 TF2] --> M22[2.2 URDF/xacro] --> M23[2.3 Gazebo] --> M24[2.4 QoS y DDS]
        M24 --> M25[2.5 Executors] --> M26[2.6 Lifecycle] --> M27[2.7 Componentes] --> M28[2.8 Testing]
    end
    F2 --> P2(P2 Robot diferencial simulado)
    P2 --> F3

    subgraph F3 [Fase 3 · Avanzado: módulos independientes]
        direction LR
        M31[3.1 SLAM] --> M32[3.2 Nav2]
        M31 --> M33[3.3 EasyNav: arquitectura] --> M34[3.4 EasyNav: plugins]
        M32 --> M35[3.5 Nav2 vs EasyNav]
        M34 --> M35
        M36[3.6 ros2_control]
        M37[3.7 Percepción]
        M38[3.8 MoveIt 2]
        M39[3.9 Distribuido y micro-ROS]
        M310[3.10 Rendimiento]
    end
    F3 --> P3(P3 Proyecto final: navegación autónoma)

    class M0 prep
    class M11,M12,M13,M14,M15,M16,M17,M18 f1
    class M21,M22,M23,M24,M25,M26,M27,M28 f2
    class M31,M32,M33,M34,M35,M36,M37,M38,M39,M310 f3
    class P1,P2,P3 proj
    classDef prep fill:#eceff1,stroke:#546e7a,color:#263238
    classDef f1 fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef f2 fill:#e8f5e9,stroke:#2e7d32,color:#1b5e20
    classDef f3 fill:#f3e5f5,stroke:#6a1b9a,color:#4a148c
    classDef proj fill:#fff8e1,stroke:#f9a825,color:#5d4037,stroke-width:2px
```

## Calendario orientativo

Dedicación estimada con unas 6 horas semanales. Ajústala a tu ritmo: los módulos de la fase 3 se pueden cursar en cualquier orden.

```mermaid
timeline
    title Calendario orientativo (≈ 6 h por semana)
    section Preparación
        Semana 1 : Módulo 0, instalación y VS Code
    section Fase 1 · Básico
        Semanas 2-3 : 1.1 Workspace : 1.2 Nodos : 1.3 Topics
        Semanas 4-5 : 1.4 Interfaces : 1.5 Servicios : 1.6 Acciones
        Semanas 6-7 : 1.7 Parámetros y launch : 1.8 Herramientas : P1 Tortuga patrullera
    section Fase 2 · Intermedio
        Semanas 8-9 : 2.1 TF2 : 2.2 URDF/xacro : 2.3 Gazebo
        Semanas 10-11 : 2.4 QoS : 2.5 Executors : 2.6 Lifecycle
        Semanas 12-13 : 2.7 Componentes : 2.8 Testing : P2 Robot simulado
    section Fase 3 · Avanzado
        Semanas 14-16 : 3.1 SLAM : 3.2 Nav2 : 3.3-3.5 EasyNav y comparativa
        Semanas 17-19 : 3.6 ros2_control : 3.7 Percepción : 3.8 MoveIt 2
        Semanas 20-22 : 3.9 Distribuido : 3.10 Rendimiento : P3 Proyecto final
```

## Leyenda de colores de los diagramas

Todos los diagramas del curso usan la misma convención de colores:

| Elemento | Color | Ejemplo |
|---|---|---|
| Nodo de ROS 2 | 🟦 Azul `#1565c0` | `talker`, `turtlesim_node` |
| Topic | 🟩 Verde `#2e7d32` | `/chatter`, `/scan` |
| Servicio | 🟧 Naranja `#ef6c00` | `/spawn`, `/add_two_ints` |
| Acción | 🟪 Morado `#6a1b9a` | `/navigate_to_pose` |
| Parámetros, archivos de configuración, capas del entorno | ⬜ Gris azulado `#546e7a` | `params.yaml`, `/opt/ros/lyrical` |
| Frame de TF | 🟨 Amarillo `#f9a825` | `map`, `base_link` |
| Herramienta | Turquesa `#00838f` | `colcon`, `rosdep`, RViz, VS Code |
| Hardware, simulador o sistema externo | 🟫 Marrón `#6d4c41` | sensor, Gazebo, microcontrolador |
| Problema o error | 🟥 Rojo `#c62828` | «mensajes perdidos» |

```mermaid
flowchart LR
    N1[talker] -->|publica| T1(["/chatter"]) -->|entrega| N2[listener]
    N3[cliente] -.->|petición| S1{{"/add_two_ints"}}
    N4[cliente de acción] ==>|objetivo| A1[["/navigate_to_pose"]]
    Y[(params.yaml)] --> N1
    F1>map] --- F2>base_link]
    HW[(Sensor / Gazebo)] --> N1
    X[Herramienta: rqt_graph]
    class N1,N2,N3,N4 rosnode
    class T1 topic
    class S1 service
    class A1 action
    class Y param
    class F1,F2 frame
    class HW hw
    class X tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef service fill:#ef6c00,stroke:#e65100,color:#ffffff
    classDef action fill:#6a1b9a,stroke:#4a148c,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

Formas: rectángulo = nodo · rectángulo redondeado `( )` = proyecto o hito · estadio `([ ])` = topic · hexágono `{{ }}` = servicio · subrutina `[[ ]]` = acción · cilindro `[( )]` = datos, configuración o hardware · bandera `>` = frame de TF.

## Estructura del repositorio

```text
curso_ros2/
├── README.md                  ← esta página: portada e índice general
├── docs/
│   ├── 00_preparacion/        ← módulo 0 (+ assets/ con capturas)
│   ├── fase1_basico/          ← README de fase + un .md por módulo + proyecto
│   ├── fase2_intermedio/
│   ├── fase3_avanzado/
│   ├── glosario.md
│   ├── chuleta_comandos.md
│   └── capturas_pendientes.md
├── ros2_ws/                   ← workspace de ROS 2 (colcon)
│   └── src/
│       ├── curso_interfaces/  ← .msg/.srv/.action comunes (fase 1)
│       ├── curso_robot_description/ ← robot diferencial del curso (xacro), fases 2 y 3
│       ├── curso_robot_gazebo/      ← mundo de Gazebo y puente ROS 2, fases 2 y 3
│       ├── curso_navigation/        ← mapa y configuración de SLAM, Nav2 y EasyNav (fase 3)
│       ├── m0_0_hello_py/     ← un paquete por módulo y lenguaje
│       ├── m0_0_hello_cpp/
│       ├── ...
│       └── soluciones/        ← soluciones de los ejercicios (_py y _cpp)
├── tools/                     ← utilidades: fusionar compile_commands, comprobar enlaces,
│   │                             verificar el curso (verificar_curso.py), listar capturas, CI (ci.sh)
│   └── capturas/              ←   regenerar las capturas de pantalla (run_caps.sh)
├── .github/workflows/ci.yml   ← CI: documentación, rosdep, compilación sin avisos y tests (cada push y cada lunes)
└── .vscode/                   ← extensiones, ajustes, tareas y depuración
```

## Convenciones

- **Idioma.** Textos, comentarios y diagramas en español. Nombres de paquetes, nodos, topics, clases y variables en inglés, como es habitual en ROS.
- **Paquetes.** `m<fase>_<módulo>_<tema>_<py|cpp>`; por ejemplo, `m1_3_topics_py` o `m2_1_tf2_cpp`. Las dos versiones de un ejemplo usan los mismos nombres de nodos y topics, para poder compararlas línea a línea.
- **Dependencias.** Primero rosdep, después apt (documentando por qué), después código fuente en `src/`. **Nunca pip, conda ni pixi** para dependencias de ROS. Detalles en el [módulo 0](docs/00_preparacion/README.md#21-política-de-dependencias-del-curso).
- **Compilación.** `colcon build --symlink-install`, con `ament_python` para Python y `ament_cmake` para C++.
- **Comentarios.** Cada archivo empieza con una cabecera (qué hace, conceptos, cómo compilar y ejecutar, documentación). Los fallos típicos se señalan con `# ERROR TÍPICO:` o `// ERROR TÍPICO:`.
- **Capturas.** Si falta una imagen, su lugar se marca con `<!-- CAPTURA PENDIENTE: ... -->` y aparece en [capturas_pendientes.md](docs/capturas_pendientes.md).

## Para saber más

| Tema | Enlace |
|---|---|
| Documentación de ROS 2 Lyrical | <https://docs.ros.org/en/lyrical/> |
| Primeros pasos (ruta de aprendizaje oficial) | <https://docs.ros.org/en/lyrical/First-Steps.html> |
| Marco de ROS 2: conceptos y tutoriales | <https://docs.ros.org/en/lyrical/ROS-Framework.html> |
| Herramientas de desarrollo | <https://docs.ros.org/en/lyrical/Developer-Tools.html> |
| rosdep | <https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Rosdep.html> |
| Índice de paquetes | <https://index.ros.org/> |
| Artículos de diseño | <https://design.ros2.org/> |
| Gazebo | <https://gazebosim.org/docs> |
| Nav2 (documentación de Lyrical) | <https://docs.nav2.org/lyrical/> |
| EasyNav | <https://easynavigation.github.io/> · <https://github.com/EasyNavigation> |
| ros2_control | <https://control.ros.org/lyrical/> |
| MoveIt 2 | <https://moveit.picknik.ai/main/> |
| micro-ROS | <https://micro.ros.org/> |
| REP (estándares de ROS) | <https://reps.openrobotics.org/> |
| Mermaid (sintaxis de diagramas) | <https://mermaid.js.org/> |

> **Nota sobre la documentación oficial.** La documentación oficial de ROS 2 se reorganizó: las antiguas páginas `Tutorials.html` y `Concepts.html` ya no existen en el código fuente de la documentación (rama `lyrical` de `ros2/ros2_documentation`). Sus contenidos están ahora en *First Steps*, *ROS Framework* y *Developer Tools*, y el curso enlaza siempre a las rutas nuevas. Los REP se publican ahora en `reps.openrobotics.org`.
