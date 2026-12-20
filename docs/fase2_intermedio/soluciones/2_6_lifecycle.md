# Soluciones · 2.6 Nodos lifecycle (gestionados)

[⬅ Volver al módulo 2.6](../2_6_lifecycle.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Un driver que falla.** Paquetes: [`m2_6_ej1_failing_driver_py`](../../../ros2_ws/src/soluciones/m2_6_ej1_failing_driver_py/) y [`m2_6_ej1_failing_driver_cpp`](../../../ros2_ws/src/soluciones/m2_6_ej1_failing_driver_cpp/). El nodo `failing_driver` es un lidar simulado más sencillo que `lidar_driver` (una sala circular de 2 m a 10 Hz), con los dos fallos del enunciado.

**Fallo al configurar** ([`failing_driver.py`](../../../ros2_ws/src/soluciones/m2_6_ej1_failing_driver_py/m2_6_ej1_failing_driver_py/failing_driver.py)):

```python
def on_configure(self, state: LifecycleState) -> TransitionCallbackReturn:
    self.attempts_ += 1                                   # estado interno, no un parámetro
    if self.attempts_ <= self.get_parameter('connect_failures').value:
        self.get_logger().warning(
            f'on_configure: el lidar no responde (intento {self.attempts_}); devuelvo FAILURE')
        return TransitionCallbackReturn.FAILURE           # sin recursos a medio crear
    self.scan_pub_ = self.create_lifecycle_publisher(LaserScan, 'scan', 10)
    return TransitionCallbackReturn.SUCCESS
```

El publicador se crea **después** de comprobar el «hardware». Si se creara antes y luego se devolviera FAILURE sin liberarlo, el siguiente `configure` crearía un segundo publicador.

**Excepción al activar y recuperación en `on_error`** (C++, [`failing_driver.cpp`](../../../ros2_ws/src/soluciones/m2_6_ej1_failing_driver_cpp/src/failing_driver.cpp)):

```cpp
CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
{
  if (get_parameter("crash_on_activate").as_bool()) {
    throw std::runtime_error("cable del lidar desconectado");   // ≠ FAILURE
  }
  // ...
}

CallbackReturn on_error(const rclcpp_lifecycle::State & state) override
{
  release();                         // dejar el nodo limpio
  RCLCPP_ERROR(get_logger(), "on_error: falló una transición desde \"%s\"; ...", state.label().c_str());
  return CallbackReturn::SUCCESS;    // SUCCESS → unconfigured; FAILURE → finalized
}
```

Prueba con `crash_on_activate:=true`:

```bash
# Terminal 1
ros2 run m2_6_ej1_failing_driver_py failing_driver --ros-args -p crash_on_activate:=true
# Terminal 2
ros2 lifecycle set /failing_driver configure     # tres veces
ros2 lifecycle set /failing_driver activate
ros2 lifecycle get /failing_driver
```

Terminal 2 (salida real, idéntica en Python y C++):

```text
$ ros2 lifecycle get /failing_driver
unconfigured [1]
$ ros2 lifecycle set /failing_driver configure
Transitioning failed
$ ros2 lifecycle get /failing_driver
unconfigured [1]
$ ros2 lifecycle set /failing_driver configure
Transitioning failed
$ ros2 lifecycle get /failing_driver
unconfigured [1]
$ ros2 lifecycle set /failing_driver configure
Transitioning successful
$ ros2 lifecycle get /failing_driver
inactive [2]
$ ros2 lifecycle set /failing_driver activate
Transitioning failed
$ ros2 lifecycle get /failing_driver
unconfigured [1]
```

Terminal 1, en C++:

```text
[WARN] [failing_driver]: on_configure: el lidar no responde (intento 1); devuelvo FAILURE
[WARN] [failing_driver]: on_configure: el lidar no responde (intento 2); devuelvo FAILURE
[INFO] [failing_driver]: on_configure: lidar conectado al intento 3
[ERROR] [failing_driver]: Caught exception in callback for transition 13
[ERROR] [failing_driver]: Original error: cable del lidar desconectado
[WARN] [failing_driver]: Callback returned ERROR during the transition: activate
[ERROR] [failing_driver]: on_error: falló una transición desde "inactive"; recursos liberados, vuelvo a unconfigured
```

En Python, rclpy escribe la traza completa de la excepción (`Caught exception in transition callback for state 13:` + `Traceback ...` + `RuntimeError: cable del lidar desconectado`) y después se ejecuta el mismo `on_error`. El 13 es el identificador del estado de transición `activating`.

**Respuestas:**

| Fallo | Estado después | Cómo recuperarlo |
|---|---|---|
| `on_configure` devuelve FAILURE | `unconfigured` (la transición se rechaza) | Repetir `configure` |
| `on_activate` lanza una excepción, `on_error` devuelve SUCCESS | `unconfigured` (pasa por `errorprocessing`) | `configure` + `activate` de nuevo |
| `on_error` devuelve FAILURE | `finalized` | Solo reiniciando el proceso |

Sin `crash_on_activate`, el tercer `configure` y el `activate` funcionan y el nodo publica en `/scan`. Fíjate en que `on_error` recibe el estado **de partida** de la transición que falló (`inactive`), no `errorprocessing`.

## Ejercicio 2

**Controlar las transiciones a mano.** Con `ros2 run m2_6_lifecycle_cpp lidar_driver` (o `_py`) en marcha, salida real:

```text
$ ros2 service call /lidar_driver/change_state lifecycle_msgs/srv/ChangeState "{transition: {id: 1}}"
requester: making request: lifecycle_msgs.srv.ChangeState_Request(transition=lifecycle_msgs.msg.Transition(id=1, label=''))

response:
lifecycle_msgs.srv.ChangeState_Response(success=True)

$ ros2 lifecycle set /lidar_driver activate
Transitioning successful
$ ros2 topic hz /scan
average rate: 10.007
	min: 0.099s max: 0.100s std dev: 0.00024s window: 9
$ ros2 param set /lidar_driver rate_hz 2.0
Set parameter successful
$ ros2 topic hz /scan
average rate: 9.998
	min: 0.100s max: 0.100s std dev: 0.00020s window: 9
$ ros2 lifecycle set /lidar_driver deactivate
Transitioning successful
$ ros2 lifecycle set /lidar_driver cleanup
Transitioning successful
$ ros2 lifecycle set /lidar_driver configure
Transitioning successful
$ ros2 lifecycle set /lidar_driver activate
Transitioning successful
$ ros2 topic hz /scan
average rate: 2.002
	min: 0.500s max: 0.500s std dev: 0.00000s window: 1
$ ros2 lifecycle set /lidar_driver shutdown
Transitioning successful
```

1. **Configurar sin publicar.** El primer paso usa el servicio directamente (`id: 1` = configure) para que veas que `ros2 lifecycle set` no hace nada más. Tras `configure`, `ros2 topic info /scan` muestra `Publisher count: 1`, pero `ros2 topic hz /scan` no imprime nada (ver la [sección 4 del módulo](../2_6_lifecycle.md#4-inspección-y-depuración)).
2. **Activar y medir:** 10 Hz.
3. **Cambiar `rate_hz` sin reiniciar.** `ros2 param set` cambia el parámetro, pero **el driver no se entera**: lo lee en `on_configure`, que ya pasó, y sigue a 10 Hz. Hay que volver a pasar por `configure`: `deactivate` → `cleanup` → `configure` → `activate`. El log del nodo lo confirma:

   ```text
   [INFO] [lidar_driver]: on_cleanup: recursos liberados
   [INFO] [lidar_driver]: on_configure: publicador /scan creado (frame laser_link, 2.0 Hz, 360 muestras)
   ```

   Si quisieras aplicar algunos parámetros en caliente, sin pasar por `cleanup`, tendrías que registrar un callback de cambio de parámetros, como en el [módulo 1.7](../../fase1_basico/1_7_parametros_launch.md).
4. **Activar desde `unconfigured`** responde `Unknown transition requested, available ones are: - configure [1] - shutdown [5]`. `activate` solo existe desde `inactive`, y el mensaje lista las transiciones posibles desde el estado actual (lo mismo que `ros2 lifecycle list`).
5. **`shutdown`** funciona desde cualquier estado primario. El nodo pasa a `finalized` y su log muestra `on_shutdown: apagado desde el estado "active"`. El proceso sigue vivo hasta que lo paras con Ctrl+C.

## Ejercicio 3

**Reto: un gestor de ciclo de vida propio.** Paquetes: [`m2_6_ej3_lifecycle_manager_py`](../../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_py/) y [`m2_6_ej3_lifecycle_manager_cpp`](../../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_cpp/). Cada uno tiene el nodo `lifecycle_manager` y el launch `two_lidars.launch.py`, que arranca dos `lidar_driver` del módulo (el de Python o el de C++) y el gestor.

```mermaid
sequenceDiagram
    participant M as lifecycle_manager
    participant F as front_lidar
    participant R as rear_lidar
    M->>F: wait_for_service change_state
    M->>R: wait_for_service change_state
    M->>F: change_state(configure)
    F-->>M: success
    M->>R: change_state(configure)
    R-->>M: success
    M->>F: change_state(activate)
    F-->>M: success
    M->>R: change_state(activate)
    R-->>M: success
    Note over M: Todos los nodos están activos
```

**El gestor** ([`lifecycle_manager.py`](../../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_py/m2_6_ej3_lifecycle_manager_py/lifecycle_manager.py)) crea un cliente de `change_state` y otro de `get_state` por nodo, y hace la secuencia **desde `main`**, fuera de cualquier callback:

```python
def call(self, client: Client[Any, Any], request: Any) -> Any | None:
    future = client.call_async(request)
    rclpy.spin_until_future_complete(self, future, timeout_sec=self.timeout_)
    if not future.done():
        client.remove_pending_request(future)
        return None
    return future.result()

def startup(self) -> bool:
    for name in self.node_names_:
        if not self.change_clients_[name].wait_for_service(timeout_sec=self.timeout_):
            return False                                  # ese nodo no existe
    steps = ((Transition.TRANSITION_CONFIGURE, 'configure'),
             (Transition.TRANSITION_ACTIVATE, 'activate'))
    for transition_id, label in steps:                    # primero todos configure...
        for name in self.node_names_:                     # ...en el orden de la lista
            if not self.change_state(name, transition_id, label):
                return False                              # abortar al primer fallo
    return True
```

La versión C++ ([`lifecycle_manager.cpp`](../../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_cpp/src/lifecycle_manager.cpp)) es igual, con una función plantilla `call<ServiceT>()` que sirve para `ChangeState` y `GetState`, y `rclcpp::spin_until_future_complete(shared_from_this(), future, timeout_)`. Como usa `shared_from_this()`, el nodo **tiene** que crearse con `std::make_shared`.

**El launch** ([`two_lidars.launch.py`](../../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_py/launch/two_lidars.launch.py)) lanza los lidar con `Node`, no con `LifecycleNode`: aquí las transiciones las pide el gestor, no launch.

```python
def lidar(name: str) -> Node:
    return Node(package='m2_6_lifecycle_py', executable='lidar_driver',
                name=name,                                   # /front_lidar/change_state...
                parameters=[{'frame_id': f'{name}_link'}],
                remappings=[('scan', f'{name}/scan')],       # un topic por lidar
                output='screen')

manager = Node(package='m2_6_ej3_lifecycle_manager_py', executable='lifecycle_manager',
               parameters=[{'node_names': ['front_lidar', 'rear_lidar']}], output='screen')
```

```bash
colcon build --symlink-install --packages-up-to m2_6_ej3_lifecycle_manager_py
ros2 launch m2_6_ej3_lifecycle_manager_py two_lidars.launch.py
```

Salida real (Python; con `m2_6_ej3_lifecycle_manager_cpp` la secuencia es la misma). El orden de las dos líneas «Creado…» varía de una ejecución a otra, porque los dos procesos arrancan a la vez; el de las transiciones, no:

```text
[INFO] [lidar_driver-1]: process started with pid [368628]
[INFO] [lidar_driver-2]: process started with pid [368629]
[INFO] [lifecycle_manager-3]: process started with pid [368630]
[lidar_driver-2] [INFO] [rear_lidar]: Creado en estado unconfigured: esperando "configure"
[lidar_driver-1] [INFO] [front_lidar]: Creado en estado unconfigured: esperando "configure"
[lifecycle_manager-3] [INFO] [lifecycle_manager]: Nodos encontrados: front_lidar, rear_lidar
[lidar_driver-1] [INFO] [front_lidar]: on_configure: publicador /front_lidar/scan creado (frame front_lidar_link, 10.0 Hz, 360 muestras)
[lifecycle_manager-3] [INFO] [lifecycle_manager]: front_lidar: configure -> inactive
[lidar_driver-2] [INFO] [rear_lidar]: on_configure: publicador /rear_lidar/scan creado (frame rear_lidar_link, 10.0 Hz, 360 muestras)
[lifecycle_manager-3] [INFO] [lifecycle_manager]: rear_lidar: configure -> inactive
[lidar_driver-1] [INFO] [front_lidar]: on_activate: publicando en /front_lidar/scan
[lifecycle_manager-3] [INFO] [lifecycle_manager]: front_lidar: activate -> active
[lidar_driver-2] [INFO] [rear_lidar]: on_activate: publicando en /rear_lidar/scan
[lifecycle_manager-3] [INFO] [lifecycle_manager]: rear_lidar: activate -> active
[lifecycle_manager-3] [INFO] [lifecycle_manager]: Todos los nodos están activos
[INFO] [lifecycle_manager-3]: process has finished cleanly [pid 368630]
```

El gestor termina al acabar el arranque; los lidar siguen activos. En otra terminal:

```text
$ ros2 lifecycle nodes
/front_lidar
/rear_lidar
$ ros2 lifecycle get /front_lidar
active [3]
$ ros2 topic list | grep scan
/front_lidar/scan
/rear_lidar/scan
$ ros2 topic hz /rear_lidar/scan
average rate: 9.988
	min: 0.099s max: 0.101s std dev: 0.00059s window: 9
```

**Para ir más allá** (abierto):

- **Apagado ordenado:** en lugar de terminar, que el gestor siga girando y, al recibir Ctrl+C, haga `deactivate` en orden **inverso** (rear, front) antes de salir. Cuidado: igual que en el driver, tras Ctrl+C el contexto de rclpy ya está apagado. En C++ usa un callback *pre-shutdown*. En Python, una opción es un servicio `~/shutdown_all` que se llame antes de parar.
- **Pausar y reanudar:** un servicio `std_srvs/srv/SetBool` (`true` = activar todo, `false` = desactivar todo).
- **Vigilancia:** suscribirse a `/<nodo>/transition_event` y avisar si un nodo sale de `active`. Nav2 usa además *bonds* (latidos entre gestor y nodos) para detectar procesos caídos; mira [`nav2_lifecycle_manager`](https://index.ros.org/p/nav2_lifecycle_manager/).

## Para saber más

- [Referencias del módulo «2.6 Nodos lifecycle (gestionados)»](../2_6_lifecycle.md#8-para-saber-más)
- [Nodos gestionados (tutorial y demo)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)
- [Artículo de diseño del ciclo de vida](https://design.ros2.org/articles/node_lifecycle.html)

[⬅ Volver al módulo 2.6](../2_6_lifecycle.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
