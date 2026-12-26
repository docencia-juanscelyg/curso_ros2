# Glosario

[⬅ Anterior](fase3_avanzado/proyecto_final.md) | [🏠 Índice](../README.md) | [Siguiente ➡](chuleta_comandos.md)

> Los términos están en orden alfabético. Entre paréntesis, los módulos donde se explican, con enlace a cada uno.

| Término | Definición |
|---|---|
| **Acción** | Comunicación para tareas largas: objetivo, feedback periódico, resultado y cancelación. Se implementa con 3 servicios y 2 topics ocultos. ([1.6](fase1_basico/1_6_acciones.md)) |
| **Agente de micro-ROS** | Proceso del PC que crea en el grafo de ROS 2 las entidades pedidas por la placa. ([3.9](fase3_avanzado/3_9_distribuido_microros.md)) |
| **AMCL** | Localización con un filtro de partículas sobre un mapa conocido. ([3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **ament** | Sistema de compilación de ROS 2. `ament_cmake` sirve para paquetes C++ (y de interfaces) y `ament_python` para paquetes Python. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **ament index** | Índice de recursos instalados que permite localizar paquetes y sus archivos (`get_package_share_path`). ([1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **apt** | Gestor de paquetes de Ubuntu. Instala ROS 2 y, a través de rosdep, las dependencias. ([0](00_preparacion/README.md)) |
| **Árbol de TF** | Conjunto de frames de un sistema, en el que cada frame tiene un único padre; TF2 encadena sus aristas para relacionar dos frames cualesquiera. ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **Archivo de parámetros (YAML)** | Archivo con la clave `ros__parameters` que asigna valores a los parámetros de uno o varios nodos; admite comodines como `/**/nodo`. ([1.7](fase1_basico/1_7_parametros_launch.md)) |
| **Bag** | Grabación de topics con rosbag2: una carpeta con `metadata.yaml` y los archivos de datos. ([1.8](fase1_basico/1_8_herramientas.md)) |
| **base_footprint** | Frame en el suelo bajo el robot (z = 0), usado por la odometría y la navegación. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **Behavior tree** | Árbol de nodos de control y de acción que decide la secuencia de navegación. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Benchmark de navegación** | Experimento que repite la misma ruta con distintos stacks o configuraciones y mide las mismas métricas (éxito, tiempo, suavidad...) para compararlos. ([3.5](fase3_avanzado/3_5_comparativa_nav2_easynav.md)) |
| **Broadcaster** | Objeto de TF2 que publica transformaciones (`TransformBroadcaster` o `StaticTransformBroadcaster`). ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **bt_navigator** | Nodo de Nav2 que ejecuta el behavior tree de navegación y ofrece las acciones `NavigateToPose` y `NavigateThroughPoses`. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Buffer de TF** | Almacén con la historia reciente (10 s por defecto) de las transformaciones, al que se consulta con `lookup_transform`. ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **Callback** | Función que el executor llama (dentro de `spin`) cuando ocurre un evento: llega un mensaje, vence un timer, etc. ([0](00_preparacion/README.md), [1.3](fase1_basico/1_3_topics.md)) |
| **Callback de parámetros (on-set / post-set)** | El callback *on-set* valida un cambio de parámetro sin efectos secundarios y puede rechazarlo; el *post-set* aplica el cambio ya aceptado. ([1.7](fase1_basico/1_7_parametros_launch.md)) |
| **Callback group** | Regla de concurrencia para un conjunto de callbacks: `MutuallyExclusive` (uno a la vez; es el grupo por defecto) o `Reentrant` (`ReentrantCallbackGroup`: sus miembros pueden ejecutarse a la vez en un executor multihilo). ([1.6](fase1_basico/1_6_acciones.md), [2.5](fase2_intermedio/2_5_executors.md)) |
| **Cero-copia** | El suscriptor recibe el mismo objeto en memoria que publicó el publicador. ([2.7](fase2_intermedio/2_7_componentes.md)) |
| **Ciclo de tiempo real (EasyNav)** | Bucle de alta prioridad (SCHED_FIFO si hay permisos) con sensores, controlador, suavizador y reflejo anti-colisión. ([3.3](fase3_avanzado/3_3_easynav_arquitectura.md)) |
| **Cierre de bucle** | Reconocer una zona ya visitada; añade una arista que corrige la deriva acumulada. ([3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **Cinemática inversa (IK)** | Cálculo de los ángulos de las articulaciones que llevan la herramienta a una pose; puede tener varias soluciones o ninguna. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **`/clock`** | Topic con el tiempo de la simulación; los nodos con `use_sim_time` lo usan como reloj. ([2.3](fase2_intermedio/2_3_gazebo.md)) |
| **colcon** | Herramienta de línea de comandos que compila y prueba todos los paquetes de un workspace en el orden correcto. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **`COLCON_IGNORE`** | Archivo vacío que hace que colcon ignore la carpeta en la que está. ([1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **compile_commands.json** | Archivo con las órdenes exactas de compilación de cada `.cpp`. VS Code lo usa para IntelliSense. ([0](00_preparacion/README.md)) |
| **Componente** | Nodo C++ compilado como biblioteca compartida y registrado con `RCLCPP_COMPONENTS_REGISTER_NODE`, que un contenedor carga en su proceso. ([2.7](fase2_intermedio/2_7_componentes.md)) |
| **Componente de hardware** | Plugin C++ (`SystemInterface`, `ActuatorInterface`, `SensorInterface`) que comunica ros2_control con los motores o el simulador. ([3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **Comunicación intra-proceso** | Entrega de mensajes entre nodos del mismo proceso sin pasar por el middleware; con `unique_ptr`, sin copias. ([2.7](fase2_intermedio/2_7_componentes.md)) |
| **Constante de mensaje** | Valor con nombre definido en un `.msg` (`uint8 LEVEL_DANGER=2`); no ocupa espacio en el mensaje. ([1.4](fase1_basico/1_4_interfaces.md)) |
| **Contenedor de componentes** | Proceso (`component_container`, `component_container_mt`) que carga y descarga componentes mediante servicios. ([2.7](fase2_intermedio/2_7_componentes.md)) |
| **controller_manager** | Nodo de ros2_control que carga hardware y controladores y ejecuta el bucle de control a frecuencia fija. ([3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **Costmap** | Rejilla de costes (0-254) que usan el planificador y el controlador. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Cuaternión** | Representación de una rotación con cuatro números (x, y, z, w); «sin giro» es (0, 0, 0, 1). ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **cv_bridge** | Conversión entre `sensor_msgs/Image` y matrices de OpenCV. ([3.7](fase3_avanzado/3_7_percepcion.md)) |
| **Daemon de `ros2`** | Proceso en segundo plano que memoriza el grafo para que la CLI responda más rápido. Se reinicia con `ros2 daemon stop`. ([1.2](fase1_basico/1_2_nodos_grafo.md), [1.8](fase1_basico/1_8_herramientas.md)) |
| **Dataset** | Bag recortado, comprimido y con metadatos, sumas SHA-256 y ficha. ([3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **DDS** | *Data Distribution Service*: estándar publicador/suscriptor sobre el que funcionan Fast DDS y Cyclone DDS. ([2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **Deadline** | Política QoS: plazo máximo entre mensajes; su incumplimiento genera un evento. ([2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **Deadlock (interbloqueo)** | Bloqueo permanente. Por ejemplo, un callback espera una respuesta que solo puede entregar el executor que ese mismo callback está ocupando. ([1.5](fase1_basico/1_5_servicios.md)) |
| **debugpy / gdb** | Depuradores de Python y de C++ que VS Code usa para parar un nodo en un *breakpoint*. ([0](00_preparacion/README.md)) |
| **Descriptor de parámetro** | Metadatos de un parámetro: descripción, rango válido, solo lectura… (`ParameterDescriptor`). ([1.7](fase1_basico/1_7_parametros_launch.md)) |
| **Descubrimiento** (*discovery*) | Proceso por el que los nodos se encuentran solos a través del middleware, sin un servidor central. ([1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **`diff_drive_controller`** | Controlador de ros2_control para robots diferenciales: convierte `/cmd_vel` en velocidades de rueda y publica la odometría. ([3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **Digest de imagen** | Hash `sha256` que fija exactamente una imagen de Docker. ([3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **Docker / Dockerfile** | Contenedores con el entorno completo (sistema, ROS y dependencias); el `Dockerfile` lo describe como código. ([1.1](fase1_basico/1_1_entorno_workspace.md), [3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **Domain ID** (`ROS_DOMAIN_ID`) | Número que separa los nodos en redes lógicas independientes: solo se comunican los nodos del mismo dominio. ([0](00_preparacion/README.md), [3.9](fase3_avanzado/3_9_distribuido_microros.md)) |
| **Durabilidad (durability)** | Política QoS: `TRANSIENT_LOCAL` guarda los últimos mensajes para suscriptores tardíos; `VOLATILE` no. ([2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **easynav_nav2_bridge** | Servidor de la acción `nav2_msgs/action/NavigateToPose` que traduce los objetivos al protocolo `/easynav_control`: las herramientas de Nav2 pueden mandar a EasyNav sin cambios. ([3.5](fase3_avanzado/3_5_comparativa_nav2_easynav.md)) |
| **Evento de QoS** | Callback que avisa de QoS incompatible, *deadline* incumplido, *liveliness* o mensajes perdidos. ([2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **EventsCBGExecutor** | Executor de C++ basado en eventos, con uno o varios hilos; respeta los callback groups y sustituirá al `EventsExecutor` experimental. ([2.5](fase2_intermedio/2_5_executors.md)) |
| **Executor** | Objeto que espera a que haya trabajo listo (mensajes, timers, servicios) y ejecuta los callbacks; `spin()` usa uno de un solo hilo. ([2.5](fase2_intermedio/2_5_executors.md)) |
| **Experimento reproducible** | Experimento que otra persona puede repetir y obtener lo mismo: código y entorno fijados (contenedor), configuración versionada y datos grabados en bags. ([3.5](fase3_avanzado/3_5_comparativa_nav2_easynav.md), [3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md), [P3](fase3_avanzado/proyecto_final.md)) |
| **Feedback** | Mensaje de progreso que publica el servidor de una acción mientras ejecuta un objetivo. ([1.6](fase1_basico/1_6_acciones.md)) |
| **Fiabilidad (reliability)** | Política QoS: `RELIABLE` reintenta la entrega; `BEST_EFFORT` envía una vez. ([2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **Fixed Frame** | En RViz, el frame respecto al que se dibujan todos los datos. ([1.8](fase1_basico/1_8_herramientas.md), [2.1](fase2_intermedio/2_1_tf2.md)) |
| **Frame** | Sistema de referencia con nombre (origen y ejes) en el que se expresan posiciones y orientaciones. ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **Frame óptico** | Frame de una cámara con Z hacia delante, X a la derecha e Y hacia abajo (sufijo `_optical`). ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **Future** | Objeto que representa un resultado que llegará más tarde; lo devuelven `call_async`, `async_send_request` y las llamadas de acciones. ([1.5](fase1_basico/1_5_servicios.md)) |
| **Gazebo Jetty** | Versión de Gazebo recomendada para ROS 2 Lyrical; se instala con los paquetes *vendor* de ROS. ([2.3](fase2_intermedio/2_3_gazebo.md)) |
| **Gestor de ciclo de vida** | Nodo o herramienta que llama a `~/change_state` para configurar y activar nodos en orden (p. ej., `nav2_lifecycle_manager`). ([2.6](fase2_intermedio/2_6_lifecycle.md)) |
| **GIL** | Cerrojo global del intérprete de Python: solo un hilo ejecuta bytecode a la vez; las esperas y la E/S lo liberan. ([2.5](fase2_intermedio/2_5_executors.md)) |
| **Goal handle** | Objeto que identifica un objetivo de acción (UUID) y permite consultar su estado, publicar feedback, terminarlo o cancelarlo. ([1.6](fase1_basico/1_6_acciones.md)) |
| **GoalManagerClient** | Clase de EasyNav (C++ y Python) que implementa el protocolo de objetivos de /easynav_control. ([3.3](fase3_avanzado/3_3_easynav_arquitectura.md)) |
| **Grafo de poses** | Representación del recorrido del SLAM: nodos con escaneos y aristas con restricciones. ([3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **Grafo de ROS** | Conjunto de nodos y de sus conexiones (topics, servicios, acciones) dentro de un mismo dominio. ([1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **GroupAction** | Acción de launch que agrupa otras y, por defecto, aísla sus argumentos; necesaria al incluir otro launch para que sus argumentos no sobrescriban los del padre. ([P2](fase2_intermedio/proyecto_fase2.md)) |
| **Grupo por defecto** | Callback group `MutuallyExclusive` al que va toda entidad creada sin grupo explícito. ([2.5](fase2_intermedio/2_5_executors.md)) |
| **gtest / pytest** | Marcos de tests unitarios de C++ y de Python que usa `colcon test`. ([2.8](fase2_intermedio/2_8_testing.md)) |
| **Header** (`std_msgs/Header`) | Cabecera con el instante (`stamp`) y el sistema de referencia (`frame_id`) de un dato. ([1.3](fase1_basico/1_3_topics.md)) |
| **Histéresis** | Uso de dos umbrales distintos para activar y desactivar un estado, de modo que no oscile. ([1.3](fase1_basico/1_3_topics.md)) |
| **Historial y profundidad** (*history*, *depth*) | Políticas QoS: `KEEP_LAST(N)` guarda los N mensajes más recientes (N es la profundidad de la cola: al llenarse se descartan los más antiguos); `KEEP_ALL`, todos los que quepan. ([1.3](fase1_basico/1_3_topics.md), [2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **Hombre muerto (*deadman*)** | Mecanismo de seguridad que detiene el robot si dejan de llegar órdenes durante un tiempo (`cmd_timeout`). ([P2](fase2_intermedio/proyecto_fase2.md)) |
| **IKFast** | Solver analítico de cinemática inversa generado para un brazo concreto. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **image_transport** | Capa que publica una imagen en varios transportes (raw, compressed…) de forma transparente. ([3.7](fase3_avanzado/3_7_percepcion.md)) |
| **IMU** | Unidad inercial: acelerómetro y giróscopo (`sensor_msgs/Imu`). ([2.3](fase2_intermedio/2_3_gazebo.md), [3.9](fase3_avanzado/3_9_distribuido_microros.md)) |
| **Inflación** | Coste decreciente alrededor de los obstáculos, hasta `inflation_radius`. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Integración continua (CI)** | Compilar y probar automáticamente cada cambio en un servidor (por ejemplo, GitHub Actions). ([2.8](fase2_intermedio/2_8_testing.md), [3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **Interfaz** | Definición de los datos que intercambian los nodos: mensaje (`.msg`), servicio (`.srv`) o acción (`.action`). ([1.4](fase1_basico/1_4_interfaces.md)) |
| **Interfaz de mando / de estado** | Valor con nombre (`joint/velocity`) que el controlador escribe (mando) o lee (estado) del hardware. ([3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **Joint** | Unión entre dos links en URDF (`fixed`, `continuous`, `revolute`, `prismatic`), con su origen y su eje. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **`/joint_states`** | Topic con mensajes `sensor_msgs/JointState`: nombres, posiciones, velocidades y esfuerzos de los joints. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **`LaserScan`** | Mensaje `sensor_msgs/LaserScan` de un láser 2D: un vector de distancias, una por ángulo. ([2.3](fase2_intermedio/2_3_gazebo.md), [3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **Latencia de reacción** | En el benchmark del curso, tiempo desde que el stack acepta un objetivo hasta la primera orden de velocidad no nula. ([3.5](fase3_avanzado/3_5_comparativa_nav2_easynav.md)) |
| **Launch file** | Programa (en Python, en el curso) que describe qué nodos arrancar y con qué parámetros, remapeos y namespaces. ([1.7](fase1_basico/1_7_parametros_launch.md)) |
| **`LaunchConfiguration`** (sustitución) | Valor de un launch file que se resuelve al ejecutarlo, por ejemplo el de un argumento `nombre:=valor`. ([1.7](fase1_basico/1_7_parametros_launch.md)) |
| **launch_testing** | Framework que arranca procesos con un launch y ejecuta tests activos y post-shutdown sobre ellos. ([2.8](fase2_intermedio/2_8_testing.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **LifecyclePublisher** | Publicador que solo entrega mensajes cuando el nodo está activo. ([2.6](fase2_intermedio/2_6_lifecycle.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **Link** | Pieza rígida del robot en URDF, con `visual`, `collision` e `inertial`; es también un frame. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **Linter** (`ament_lint`) | Herramienta que revisa el estilo y errores comunes del código sin ejecutarlo (flake8, pep257, cpplint, uncrustify…); colcon test los ejecuta como tests. ([1.1](fase1_basico/1_1_entorno_workspace.md), [2.8](fase2_intermedio/2_8_testing.md)) |
| **Llamada síncrona / asíncrona** | La síncrona bloquea el hilo hasta recibir la respuesta (`call()`); la asíncrona vuelve enseguida con un future. ([1.5](fase1_basico/1_5_servicios.md)) |
| **`local_setup.bash`** | Script que activa solo los paquetes de un workspace, sin su underlay (a diferencia de `setup.bash`). ([1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **LTTng** | Trazador de bajo coste para Linux que usa ros2_tracing. ([3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **Mapa de ocupación** (`OccupancyGrid`) | Rejilla 2D en la que cada celda vale de 0 (libre) a 100 (ocupada), o -1 si es desconocida. Lo producen SLAM y `map_server` y se publica con QoS *transient local*. ([2.4](fase2_intermedio/2_4_qos_dds.md), [3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **MCAP** | Formato de almacenamiento por defecto de los bags en Lyrical. La alternativa es sqlite3. ([1.8](fase1_basico/1_8_herramientas.md)) |
| **`member_of_group`** (`rosidl_interface_packages`) | Etiqueta obligatoria en el `package.xml` de un paquete que genera interfaces. ([1.4](fase1_basico/1_4_interfaces.md)) |
| **micro-ROS** | ROS 2 para microcontroladores: cliente XRCE-DDS en la placa y agente en el PC. ([3.9](fase3_avanzado/3_9_distribuido_microros.md)) |
| **Middleware** | Capa de comunicaciones entre los nodos (DDS o Zenoh); ROS 2 la abstrae con el RMW. ([0](00_preparacion/README.md), [2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **move_group** | Nodo central de MoveIt que ofrece planificación, escena y ejecución mediante acciones y servicios. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **MoveIt 2** | Marco de manipulación de ROS 2: IK, colisiones, planificación y ejecución de trayectorias. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **MoveItPy** | API de Python de MoveIt: lleva MoveItCpp dentro del proceso, sin move_group. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **MultiThreadedExecutor** | Executor que reparte los callbacks entre varios hilos para ejecutarlos en paralelo. ([1.6](fase1_basico/1_6_acciones.md), [2.5](fase2_intermedio/2_5_executors.md)) |
| **Namespace** | Prefijo (p. ej. `/robot2`) que se antepone a los nombres relativos de nodos, topics, servicios y acciones. Se cambia con `__ns` o con `PushROSNamespace`. ([1.2](fase1_basico/1_2_nodos_grafo.md), [1.7](fase1_basico/1_7_parametros_launch.md)) |
| **NavMap** | Mapa de superficies navegables como malla de triángulos con capas; representa terreno con altura. ([3.4](fase3_avanzado/3_4_easynav_plugins_mapas.md)) |
| **NavState** | Pizarra en memoria (clave → valor) por la que se comunican todos los módulos de EasyNav. ([3.3](fase3_avanzado/3_3_easynav_arquitectura.md)) |
| **Nodo** | Proceso (o parte de un proceso) con una única responsabilidad que participa en el grafo de ROS. ([0](00_preparacion/README.md), [1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **Nodo lifecycle (gestionado)** | Nodo con máquina de estados estándar (`unconfigured`, `inactive`, `active`, `finalized`) controlada desde fuera. ([2.6](fase2_intermedio/2_6_lifecycle.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **Nodo oculto** | Nodo cuyo nombre empieza por `_`; `ros2 node list` solo lo muestra con `--all`. ([1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **Nombre completo** (*fully qualified name*) | Namespace más nombre de un nodo (`/robot2/graph_explorer_2`). Debe ser único. ([1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **Nombre privado** | Nombre que empieza por `~/` y se expande con el nombre del nodo: `~/pause` → `/patrol_controller/pause`. ([P1](fase1_basico/proyecto_fase1.md)) |
| **Odometría** | Estimación de la pose del robot integrando el giro de las ruedas (u otros sensores); deriva con el tiempo. Se publica como `nav_msgs/Odometry` y como la TF `odom → base_footprint`. ([1.3](fase1_basico/1_3_topics.md), [2.3](fase2_intermedio/2_3_gazebo.md), [3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **OMPL** | Biblioteca de planificadores por muestreo (RRTConnect…) que esquivan obstáculos. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **on_error / ErrorProcessing** | Estado al que se llega si un callback de transición lanza una excepción o devuelve `ERROR`; `on_error` decide si se vuelve a `unconfigured` o a `finalized`. ([2.6](fase2_intermedio/2_6_lifecycle.md)) |
| **OpenCV / PCL** | Bibliotecas de visión por computador (imágenes) y de nubes de puntos que se usan desde ROS con `cv_bridge` y `pcl_conversions`. ([3.7](fase3_avanzado/3_7_percepcion.md)) |
| **Overlay** | Workspace propio que se activa encima de otro (el underlay) y puede añadir o sustituir paquetes. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **`package.xml`** | Manifiesto de un paquete: nombre, versión, licencia y dependencias (que rosdep lee). ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **Paquete** | Unidad mínima de código de ROS: tiene un `package.xml` y un sistema de compilación. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **Paquete vendor** (*vendor package*) | Paquete de ROS que empaqueta una biblioteca externa (por ejemplo, Gazebo) con la versión exacta que necesita la distribución, para instalarla con rosdep. ([0](00_preparacion/README.md), [2.3](fase2_intermedio/2_3_gazebo.md)) |
| **Parámetro** | Valor de configuración de un nodo que se puede cambiar sin recompilar, al arrancar o en caliente. ([1.7](fase1_basico/1_7_parametros_launch.md)) |
| **Percentil (p50/p95/p99)** | Valor por debajo del cual queda ese porcentaje de las muestras. ([3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **Pilz** | Planificador industrial determinista (PTP, LIN, CIRC) que no esquiva obstáculos. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **Planificador y controlador (Nav2)** | El planificador (`planner_server`) calcula una ruta global sobre el costmap; el controlador (`controller_server`) la sigue generando `/cmd_vel` a alta frecuencia. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Planning scene** | Modelo del mundo de MoveIt: estado del robot, objetos de colisión y matriz de colisiones permitidas. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **PlayGround** | Paquete de EasyNav con un robot y un mundo de Gazebo listos para probar la navegación. ([3.3](fase3_avanzado/3_3_easynav_arquitectura.md)) |
| **Plugin (pluginlib)** | Clase C++ en una biblioteca compartida que un programa carga en tiempo de ejecución por su nombre. ([3.4](fase3_avanzado/3_4_easynav_plugins_mapas.md)) |
| **PointCloud2** | Mensaje binario de nube de puntos con campos configurables. ([3.7](fase3_avanzado/3_7_percepcion.md)) |
| **Preemption** | Sustituir un objetivo en curso por otro; el antiguo acaba en ABORTED. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Pre-shutdown callback** | Función registrada en el contexto de rclcpp (`add_pre_shutdown_callback`) que se ejecuta antes de cerrarlo; sirve para llevar un nodo lifecycle a `finalized` al pulsar Ctrl+C. ([2.6](fase2_intermedio/2_6_lifecycle.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **Publicador / suscriptor** | Extremo que envía mensajes a un topic / extremo que los recibe en un callback. Un topic admite N de cada. ([1.3](fase1_basico/1_3_topics.md)) |
| **QoS** | Calidad de servicio: conjunto de políticas que definen cómo se entregan los mensajes de un topic. ([2.4](fase2_intermedio/2_4_qos_dds.md)) |
| **rclcpp / rclpy** | Bibliotecas cliente de ROS 2 para C++ y Python. Las dos se apoyan en la misma capa en C (`rcl`), por eso los nodos de ambos lenguajes se comunican sin diferencias. ([0](00_preparacion/README.md), [1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **Recuperación** | Acción del BT ante un fallo (girar, esperar, retroceder, borrar costmaps). ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Regulated Pure Pursuit** | Controlador que sigue un punto adelantado del camino y frena en las curvas. ([3.2](fase3_avanzado/3_2_nav2.md)) |
| **Rejilla de vóxeles** | Filtro que sustituye los puntos de cada cubo del espacio por su centroide. ([3.7](fase3_avanzado/3_7_percepcion.md)) |
| **Remapeo** (*remapping*) | Regla que cambia al arrancar un nombre fijado en el código: de un topic (`-r a:=b`), de un nodo (`__node:=`) o de un namespace (`__ns:=`). ([1.2](fase1_basico/1_2_nodos_grafo.md), [1.7](fase1_basico/1_7_parametros_launch.md)) |
| **REP 105** | Estándar que fija los frames de un robot móvil: `map`, `odom`, `base_link`. ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **RMW** (*ROS middleware*) | Capa que conecta ROS 2 con la implementación de comunicaciones (Fast DDS, Cyclone DDS, Zenoh…). Se elige con `RMW_IMPLEMENTATION`. ([0](00_preparacion/README.md), [2.4](fase2_intermedio/2_4_qos_dds.md), [3.9](fase3_avanzado/3_9_distribuido_microros.md)) |
| **robot_state_publisher** | Nodo que, a partir del URDF y de `/joint_states`, publica las TF de todas las piezas del robot y el topic `/robot_description`. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **Lyrical Luth** | Duodécima distribución de ROS 2, publicada en mayo de 2026. Es LTS: soporte hasta mayo de 2031 y APIs estables durante su vida. ([0](00_preparacion/README.md)) |
| **ros2_control** | Framework que separa controladores y hardware mediante interfaces de mando y de estado, ejecutadas en un bucle read/update/write. ([3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **ros2_tracing** | Instrumentación de ROS 2 con LTTng para medir callbacks y publicaciones. ([3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **ROS_AUTOMATIC_DISCOVERY_RANGE** | Alcance del descubrimiento automático: SUBNET, LOCALHOST, OFF o SYSTEM_DEFAULT. ([3.9](fase3_avanzado/3_9_distribuido_microros.md)) |
| **rosbag2** | Sistema de grabación y reproducción de datos de ROS 2 (`ros2 bag`, `rosbag2_py`, `rosbag2_cpp`). ([1.8](fase1_basico/1_8_herramientas.md)) |
| **rosdep** | Herramienta que traduce las dependencias declaradas en `package.xml` a paquetes del sistema operativo y los instala. ([0](00_preparacion/README.md)) |
| **ros_gz_bridge** | Nodo que traduce topics entre Gazebo (gz-transport) y ROS 2 según un YAML con tipo y dirección. ([2.3](fase2_intermedio/2_3_gazebo.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **rosidl** | Conjunto de herramientas que genera, a partir de las interfaces, el código C, C++ y Python y el soporte de serialización. ([1.4](fase1_basico/1_4_interfaces.md)) |
| **rqt** | Marco de interfaces gráficas hechas de plugins: `rqt_graph`, `rqt_console`, `rqt_plot`… ([1.8](fase1_basico/1_8_herramientas.md)) |
| **RTT** | Tiempo de ida y vuelta de un mensaje, medido con un solo reloj. ([3.10](fase3_avanzado/3_10_rendimiento_reproducibilidad.md)) |
| **RViz** | Visualizador 3D de los datos de ROS 2 (sensores, TF, modelos de robot). ([1.8](fase1_basico/1_8_herramientas.md), [2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **Scan matching** | Alinear un escaneo con los anteriores para corregir la odometría. ([3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **SDF** | *Simulation Description Format*: formato XML de Gazebo para mundos y modelos. ([2.3](fase2_intermedio/2_3_gazebo.md)) |
| **Serialización CDR** | Formato binario en que viajan los mensajes por el middleware y en que se guardan en los bags. ([1.8](fase1_basico/1_8_herramientas.md)) |
| **Servicio** | Comunicación petición/respuesta uno a uno entre un cliente y un servidor, con un tipo `.srv`. ([1.5](fase1_basico/1_5_servicios.md)) |
| **Share directory** | `install/<pkg>/share/<pkg>`: `package.xml`, launch, config y demás archivos no ejecutables de un paquete. ([1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **`SharedPtr`** | Alias de `std::shared_ptr` que define cada clase de rclcpp (`rclcpp::Node::SharedPtr`): un puntero inteligente que libera el objeto cuando deja de usarse. ([0](00_preparacion/README.md), [1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **Singularidad** | Configuración en la que un movimiento cartesiano pequeño exige velocidades articulares enormes. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **Sistema (Gazebo)** | *Plugin* de Gazebo que añade comportamiento (física, sensores, DiffDrive…) a un mundo o modelo. ([2.3](fase2_intermedio/2_3_gazebo.md)) |
| **SLAM** | Construir el mapa y localizarse en él a la vez. ([3.1](fase3_avanzado/3_1_slam_localizacion.md)) |
| **`source`** | Orden de bash que ejecuta un script en la shell actual. `source setup.bash` activa un entorno de ROS. ([0](00_preparacion/README.md)) |
| **spawner** | Programa que pide al controller_manager cargar, configurar y activar un controlador. ([3.6](fase3_avanzado/3_6_ros2_control.md)) |
| **spin** | Bucle (`rclpy.spin`, `rclcpp::spin`) que entrega al executor los eventos de un nodo y llama a sus callbacks; sin él, los callbacks nunca se ejecutan. ([0](00_preparacion/README.md), [1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **SRDF** | Descripción semántica del robot: grupos de planificación y pares de enlaces que no se comprueban. ([3.8](fase3_avanzado/3_8_moveit2.md)) |
| **Suavidad del mando** | Media de \|Δv/Δt\| y de \|Δω/Δt\| entre órdenes consecutivas de `/cmd_vel`: cuánto «tironea» el controlador. ([3.5](fase3_avanzado/3_5_comparativa_nav2_easynav.md)) |
| **`--symlink-install`** | Opción de colcon que enlaza en vez de copiar los archivos Python, launch y config, de modo que los cambios se ven sin recompilar. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **SystemNode** | Nodo de EasyNav que compone y ejecuta, en un solo proceso, los nodos de sensores, mapas, localización, planificación, control y recuperación. ([3.3](fase3_avanzado/3_3_easynav_arquitectura.md)) |
| **Tasa de éxito** | Fracción de intentos de navegación que terminan en `SUCCEEDED`. ([3.5](fase3_avanzado/3_5_comparativa_nav2_easynav.md)) |
| **Teleoperación** | Mover el robot a mano enviando órdenes de velocidad desde el teclado o un mando (`turtle_teleop_key` en turtlesim, `teleop_twist_keyboard` en un robot). ([1.2](fase1_basico/1_2_nodos_grafo.md), [2.3](fase2_intermedio/2_3_gazebo.md)) |
| **Test aislado** | Test que se ejecuta en su propio dominio ROS (`EnableRmwIsolation`, `run_test_isolated.py`) para no interferir con otros. ([2.8](fase2_intermedio/2_8_testing.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **Test de propiedades** | Prueba que comprueba reglas que deben cumplirse siempre, en lugar de un resultado exacto. ([2.8](fase2_intermedio/2_8_testing.md)) |
| **Test de regresión** | Prueba que comprueba que el comportamiento con datos grabados no ha cambiado. ([2.8](fase2_intermedio/2_8_testing.md)) |
| **Test inestable (flaky)** | Test que falla a veces sin cambios en el código, típicamente por tiempos o interferencias. ([2.8](fase2_intermedio/2_8_testing.md)) |
| **Test unitario** | Prueba de una función aislada, sin ROS, en milisegundos (pytest, gtest). ([2.8](fase2_intermedio/2_8_testing.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **TF estática** | Transformación que no cambia; se publica una vez en `/tf_static` con durabilidad *transient local*. ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **Timer** | Temporizador que pide al executor ejecutar un callback periódicamente (`create_timer` en rclpy, `create_wall_timer` en rclcpp). Es la forma de hacer trabajo periódico sin bucles con `sleep`. ([1.2](fase1_basico/1_2_nodos_grafo.md)) |
| **Topic** | Canal con nombre y tipo por el que los nodos intercambian mensajes según el modelo publicador/suscriptor, de forma asíncrona y anónima. ([1.3](fase1_basico/1_3_topics.md)) |
| **Transformación (TF)** | Traslación y rotación (cuaternión) que relaciona un frame padre con uno hijo en un instante dado. ([2.1](fase2_intermedio/2_1_tf2.md)) |
| **TransformListener** | Objeto que se suscribe a `/tf` y `/tf_static` y rellena un buffer de TF. ([2.1](fase2_intermedio/2_1_tf2.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **Transición** | Paso entre estados de un nodo lifecycle (`configure`, `activate`, `deactivate`, `cleanup`, `shutdown`) que ejecuta un callback `on_<transición>`. ([2.6](fase2_intermedio/2_6_lifecycle.md)) |
| **turtlesim** | Simulador 2D de tortugas para aprender topics, servicios, acciones y parámetros sin hardware. ([1.1](fase1_basico/1_1_entorno_workspace.md), [1.3](fase1_basico/1_3_topics.md)) |
| **Type hash (RIHS)** | Huella del tipo de una interfaz (`RIHS01_...` en `ros2 topic info -v`); cambia si cambia la definición. ([1.4](fase1_basico/1_4_interfaces.md)) |
| **Underlay** | Entorno base sobre el que se construye un workspace; normalmente `/opt/ros/lyrical`. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **URDF** | Formato XML que describe un robot como un árbol de links unidos por joints. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **use_sim_time** | Parámetro que hace que un nodo use el reloj de `/clock` (simulación) en lugar del reloj del sistema. ([2.3](fase2_intermedio/2_3_gazebo.md), [P2](fase2_intermedio/proyecto_fase2.md)) |
| **vision_msgs** | Mensajes estándar para detecciones y clasificaciones. ([3.7](fase3_avanzado/3_7_percepcion.md)) |
| **Waypoint** | Punto de paso de una ruta: posición (y orientación) que el robot debe alcanzar. ([1.4](fase1_basico/1_4_interfaces.md), [P1](fase1_basico/proyecto_fase1.md), [P3](fase3_avanzado/proyecto_final.md)) |
| **Workspace** | Directorio con una carpeta `src/` de paquetes que colcon compila en `build/` e instala en `install/`. ([0](00_preparacion/README.md), [1.1](fase1_basico/1_1_entorno_workspace.md)) |
| **xacro** | Lenguaje de macros que genera URDF a partir de propiedades, expresiones, macros, includes y condiciones. ([2.2](fase2_intermedio/2_2_urdf_xacro.md)) |
| **Zenoh / rmw_zenohd** | Middleware no DDS que descubre nodos a través de un router. ([3.9](fase3_avanzado/3_9_distribuido_microros.md)) |

## Para saber más

- [Glosario oficial de ROS 2](https://docs.ros.org/en/lyrical/Get-Started/Glossary.html)

[⬅ Anterior](fase3_avanzado/proyecto_final.md) | [🏠 Índice](../README.md) | [Siguiente ➡](chuleta_comandos.md)
