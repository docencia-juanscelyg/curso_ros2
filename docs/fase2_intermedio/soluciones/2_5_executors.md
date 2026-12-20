# Soluciones · 2.5 Executors y callback groups

[⬅ Volver al módulo 2.5](../2_5_executors.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Reproducir el bloqueo.** Se usa el nodo del módulo, [`m2_5_executors_py`](../../../ros2_ws/src/m2_5_executors_py/) o [`m2_5_executors_cpp`](../../../ros2_ws/src/m2_5_executors_cpp/), sin parámetros:

```bash
# Terminal 1
ros2 run m2_5_executors_py blocking_demo
# Terminal 2
ros2 topic hz /heartbeat --window 20
```

`ros2 topic hz` muestra un peor hueco (`max`) de unos **2 s**, que es justo `slow_duration`:

```text
average rate: 3.448
	min: 0.099s max: 2.001s std dev: 0.57030s window: 10
```

El nodo avisa una vez cada 3 s (`slow_period`), cada vez que se ejecuta `slow_work`.

**Con `slow_duration:=0.5`** el hueco baja a medio segundo, pero sigue ahí:

```text
[INFO] [blocking_demo]: slow_work: empieza (0.5 s)
[INFO] [blocking_demo]: slow_work: termina
[WARN] [blocking_demo]: heartbeat #31 con retraso: 501 ms (esperado 100 ms)
```

**Con `slow_duration` mayor que `slow_period`** (por ejemplo, `4.0`), el resultado es mucho peor: en cuanto `slow_work` termina, su timer ya ha vencido otra vez, y el latido solo consigue colarse **una vez** entre dos ejecuciones:

```text
[INFO] [blocking_demo]: slow_work: empieza (4.0 s)
[INFO] [blocking_demo]: slow_work: termina
[WARN] [blocking_demo]: heartbeat #31 con retraso: 4001 ms (esperado 100 ms)
[INFO] [blocking_demo]: slow_work: empieza (4.0 s)
[INFO] [blocking_demo]: slow_work: termina
[WARN] [blocking_demo]: heartbeat #32 con retraso: 4001 ms (esperado 100 ms)
```

Fíjate también en que los latidos que «tocaban» durante el bloqueo **no se recuperan**: un timer que llega tarde se ejecuta una vez y vuelve a su ritmo; no ejecuta las veces que se ha perdido.

## Ejercicio 2

**Arreglarlo.** Comandos (igual en C++ cambiando el paquete):

```bash
ros2 run m2_5_executors_py blocking_demo --ros-args -p executor:=multi                              # sin grupos
ros2 run m2_5_executors_py blocking_demo --ros-args -p callback_groups:=separate                    # un hilo
ros2 run m2_5_executors_py blocking_demo --ros-args -p executor:=multi -p callback_groups:=separate
ros2 run m2_5_executors_py blocking_demo --ros-args -p executor:=multi -p callback_groups:=reentrant
```

Resultados reales (peor hueco del latido durante `slow_work`):

| `executor` | `callback_groups` | Python | C++ |
|---|---|---|---|
| `single` | `none` | 2002 ms | 2100 ms |
| `multi` | `none` | 2002 ms | 2100 ms |
| `single` | `separate` | 2001 ms | 2100 ms |
| `multi` | `separate` | 100–103 ms | 100–101 ms |
| `multi` | `reentrant` | 100–107 ms | 100 ms |

**Por qué `multi` sin grupos no arregla nada.** Los dos timers se crearon sin `callback_group=`, así que están en el grupo por defecto del nodo, que es **MutuallyExclusive**. El executor tiene cuatro hilos libres, pero el grupo le prohíbe ejecutar `heartbeat_callback` mientras `slow_callback` sigue dentro. La salida es idéntica a la de un solo hilo:

```text
[INFO] [blocking_demo]: executor=multi, callback_groups=none
[INFO] [blocking_demo]: slow_work: empieza (2.0 s)
[INFO] [blocking_demo]: slow_work: termina
[WARN] [blocking_demo]: heartbeat #31 con retraso: 2002 ms (esperado 100 ms)
```

**`separate` frente a `reentrant`.** Los dos arreglan el latido, pero no son equivalentes:

- Con `separate`, cada timer está en su propio grupo MutuallyExclusive. Un callback **nunca** se ejecuta en paralelo consigo mismo.
- Con `reentrant`, todo puede ejecutarse a la vez, **incluido el mismo callback dos veces**. Se ve con `slow_duration:=4.0` (más que `slow_period`). Salida real en C++, con las marcas de tiempo recortadas:

```text
== callback_groups:=separate
[...72.06] slow_work: empieza (4.0 s)
[...76.06] slow_work: termina
[...76.06] slow_work: empieza (4.0 s)
== callback_groups:=reentrant
[...89.06] slow_work: empieza (4.0 s)
[...92.06] slow_work: empieza (4.0 s)     ← la segunda empieza antes de que acabe la primera
[...93.06] slow_work: termina
```

Si los dos callbacks compartieran un contador (por ejemplo, `self.count_ += 1`), con `reentrant` habría que protegerlo con un `threading.Lock` (Python) o un `std::mutex` / `std::atomic` (C++). Con `separate` tampoco te libras: `heartbeat_callback` y `slow_callback` están en grupos distintos y pueden tocar el contador a la vez. La única configuración sin carreras **y** sin bloqueo es separar en grupos distintos solo los callbacks que **no** comparten datos.

## Ejercicio 3

**El interbloqueo de la llamada síncrona.** Paquetes: [`m2_5_ej3_sync_call_py`](../../../ros2_ws/src/soluciones/m2_5_ej3_sync_call_py/) y [`m2_5_ej3_sync_call_cpp`](../../../ros2_ws/src/soluciones/m2_5_ej3_sync_call_cpp/). El nodo `sync_caller` contiene el servidor de `/get_status`, un cliente del mismo servicio y un timer de 1 s que llama al servicio **esperando la respuesta**. Tiene los mismos parámetros `executor` y `callback_groups` que `blocking_demo` (aquí `separate` mueve solo el **timer** a su propio grupo).

Python ([`sync_caller.py`](../../../ros2_ws/src/soluciones/m2_5_ej3_sync_call_py/m2_5_ej3_sync_call_py/sync_caller.py)):

```python
timer_group = MutuallyExclusiveCallbackGroup() if self.group_mode_ == 'separate' else None
self.srv_ = self.create_service(Trigger, '/get_status', self.handle_status)   # grupo por defecto
self.client_ = self.create_client(Trigger, '/get_status')                      # grupo por defecto
self.timer_ = self.create_timer(1.0, self.timer_callback, callback_group=timer_group)

def timer_callback(self) -> None:
    try:
        response = self.client_.call(Trigger.Request(), timeout_sec=self.timeout_)
    except TimeoutError:
        self.get_logger().error('Sin respuesta en 2.0 s: interbloqueo ...')
        return
```

C++ ([`sync_caller.cpp`](../../../ros2_ws/src/soluciones/m2_5_ej3_sync_call_cpp/src/sync_caller.cpp)): `rclcpp` no tiene `call()`, así que la llamada se hace con `async_send_request` y se espera con `future.wait_for(timeout)`. Si vence el tiempo, se llama a `client_->remove_pending_request(future)` para que el cliente no guarde la petición para siempre.

```bash
ros2 run m2_5_ej3_sync_call_py sync_caller                                   # se bloquea
ros2 run m2_5_ej3_sync_call_py sync_caller --ros-args -p executor:=multi -p callback_groups:=separate
```

Salida real con un solo hilo (igual con `multi` sin grupos o con `separate` y un hilo):

```text
[INFO] [sync_caller]: executor=single, callback_groups=none
[INFO] [sync_caller]: Llamando a /get_status de forma síncrona...
[ERROR] [sync_caller]: Sin respuesta en 2.0 s: interbloqueo (nadie puede atender el servicio ni la respuesta)
```

Con `executor:=multi callback_groups:=separate` (C++; en Python las respuestas tardan entre 1,0 y 1,7 ms):

```text
[INFO] [sync_caller]: executor=multi, callback_groups=separate
[INFO] [sync_caller]: Llamando a /get_status de forma síncrona...
[INFO] [sync_caller]: Respuesta en 0.3 ms: todo en orden (petición #1)
[INFO] [sync_caller]: Llamando a /get_status de forma síncrona...
[INFO] [sync_caller]: Respuesta en 0.3 ms: todo en orden (petición #2)
```

**Por qué funciona.** Mientras `timer_callback` espera, otro hilo tiene que ejecutar dos cosas: el callback del **servicio** (para generar la respuesta) y el del **cliente** (para recibirla y completar el future). Las dos están en el grupo por defecto, y el timer, en otro grupo. Si el timer estuviera en el grupo por defecto, ese grupo MutuallyExclusive estaría «ocupado» por el propio timer y nadie podría atender la respuesta: interbloqueo, aunque haya cuatro hilos.

**¿Es buena idea?** Funciona, pero cada llamada ocupa un hilo esperando. La solución preferida sigue siendo la del [módulo 1.5](../../fase1_basico/soluciones/1_5_servicios.md#ejercicio-3): llamada asíncrona con callback de finalización. Esta otra es útil cuando el código que espera es difícil de reescribir de forma asíncrona.

## Ejercicio 4

**Reto abierto: medir y diseñar.** No hay una única respuesta; estas son orientaciones con medidas reales donde las hay.

**El GIL en Python.** Si en `slow_callback` sustituyes `time.sleep(self.slow_duration_)` por un bucle de cálculo:

```python
end = time.monotonic() + self.slow_duration_
while time.monotonic() < end:
    sum(i * i for i in range(1000))
```

y lanzas `executor:=multi callback_groups:=separate`, el latido **ya no** se mantiene en 100 ms. Salida real (Python 3.14 con GIL):

```text
[INFO] [blocking_demo]: slow_work: empieza (2.0 s)
[INFO] [blocking_demo]: heartbeat #70: hueco máximo en el último segundo = 110 ms
[WARN] [blocking_demo]: heartbeat #71 con retraso: 165 ms (esperado 100 ms)
[WARN] [blocking_demo]: heartbeat #72 con retraso: 200 ms (esperado 100 ms)
[INFO] [blocking_demo]: slow_work: termina
```

No se bloquea del todo, porque el intérprete reparte el GIL entre hilos cada pocos milisegundos. Pero el latido pierde la regularidad. En C++ el mismo cambio no afecta al latido. Opciones en Python: hacer el cálculo con NumPy u otra biblioteca que libere el GIL, moverlo a otro proceso o a un nodo de C++.

**Executor de eventos (C++).** Añade a `main` una tercera rama:

```cpp
#include "rclcpp/executors/events_cbg_executor/events_cbg_executor.hpp"
// ...
executor = std::make_shared<rclcpp::executors::EventsCBGExecutor>(
  rclcpp::ExecutorOptions(), static_cast<size_t>(node->num_threads()));
```

Mide con `pidstat -u -p <PID> 1` (paquete `sysstat`) o con `top -p <PID>`, con `heartbeat_hz:=1000` y `slow_duration:=0.0`, y compara la columna `%CPU` entre los tres executors. Según su documentación, `EventsCBGExecutor` usa menos CPU que los clásicos con la misma carga, y con varios hilos respeta los callback groups igual que `MultiThreadedExecutor`.

**Diseño de un nodo real.** Una propuesta razonable:

| Callback | Grupo | Motivo |
|---|---|---|
| Lazo de control 100 Hz | `control_group` (MutuallyExclusive) | Nunca debe esperar a nadie ni ejecutarse dos veces a la vez |
| Cámara 30 Hz | `perception_group` (MutuallyExclusive) | Procesar las imágenes en orden; si se acumulan, mejor descartar que paralelizar |
| Planificador 1 s | `planning_group` (MutuallyExclusive) | Largo; en su propio grupo para no bloquear el control |

Datos compartidos: la **ruta** (la escribe el planificador y la lee el control) y la **última detección** (la escribe la cámara y la lee el planificador). Protégelas con un mutex durante el menor tiempo posible: el planificador calcula sobre una copia local y solo bloquea al **sustituir** la ruta. Executor: `MultiThreadedExecutor` con 3 hilos (uno por grupo) o `EventsCBGExecutor`.

## Para saber más

- [Referencias del módulo «2.5 Executors y callback groups»](../2_5_executors.md#8-para-saber-más)
- [Executors (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html)
- [Usar callback groups](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html)

[⬅ Volver al módulo 2.5](../2_5_executors.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
