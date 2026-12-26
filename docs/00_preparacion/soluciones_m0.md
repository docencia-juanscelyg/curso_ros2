# Soluciones · Módulo 0: preparación del entorno

[⬅ Volver al módulo 0](README.md) | [🏠 Índice](../../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas que se muestran son las del equipo de referencia; los valores de tu equipo pueden variar.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)
- [Ejercicio 5](#ejercicio-5)

## Ejercicio 1

**Radiografía de la instalación.**

```bash
source /opt/ros/lyrical/setup.bash
ros2 doctor --report | grep -A4 'ROS 2 INFORMATION'
ros2 doctor --report | grep -A1 'RMW MIDDLEWARE'
printenv | grep -E '^(ROS|RMW)_'
```

Salida en el equipo de referencia:

```text
   ROS 2 INFORMATION
distribution name      : lyrical
distribution type      : ros2
distribution status    : active
release platforms      : {'debian': ['trixie'], 'fedora': ['43', '45'], 'rhel': ['10'], 'ubuntu': ['resolute']}
   RMW MIDDLEWARE
middleware name    : rmw_cyclonedds_cpp
ROS_DISTRO=lyrical
ROS_DOMAIN_ID=32
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
...
```

- **Distribución:** `lyrical`, con estado `active` (una distribución publicada y con soporte).
- **Plataformas de Ubuntu:** `resolute` (26.04).
- **Middleware:** el que indique `RMW MIDDLEWARE`. Si `RMW_IMPLEMENTATION` no está definida, será el predeterminado, Fast DDS (`rmw_fastrtps_cpp`).
- **`ROS_DOMAIN_ID`:** si no aparece en `printenv`, vale `0` (el predeterminado).

## Ejercicio 2

**Dominios separados.**

```bash
# Terminal 1
ROS_DOMAIN_ID=5 ros2 run demo_nodes_cpp talker
# Terminal 2
ROS_DOMAIN_ID=6 ros2 run demo_nodes_py listener   # no recibe nada
```

El `listener` no muestra ningún mensaje. El *domain ID* separa los nodos en «redes lógicas» independientes: el descubrimiento de DDS (y de Zenoh) solo pone en contacto a nodos del mismo dominio. Para arreglarlo sin cerrar el `talker`, reinicia **el listener** en el dominio 5:

```bash
# Terminal 2 (Ctrl+C y de nuevo)
ROS_DOMAIN_ID=5 ros2 run demo_nodes_py listener
```

La documentación recomienda elegir un domain ID entre **0 y 101** (ambos incluidos) para no chocar con los puertos efímeros del sistema operativo. Más detalles en [About Domain ID](https://docs.ros.org/en/lyrical/ROS-Framework/nodes/About-Domain-ID.html).

## Ejercicio 3

**Depurar Python.**

1. Abre `curso_ros2` en VS Code desde una terminal con el entorno activado.
2. Abre `ros2_ws/src/m0_0_hello_py/m0_0_hello_py/hello_node.py` y pon un punto de ruptura en `self.count_ += 1`.
3. Elige *Python: nodo ROS 2 (archivo actual)* y pulsa F5.
4. Cuando se detenga, en *Variables* despliega `self`, haz doble clic sobre `count_` y escribe `100`.
5. Pulsa F5 (continuar).

La línea `self.count_ += 1` aún no se había ejecutado cuando cambiaste el valor, así que el siguiente saludo es el **101**:

```text
[INFO] [...] [hello_node]: ¡Hola, ROS 2 Lyrical! Saludo número 101
```

## Ejercicio 4

**Breakpoint condicional en C++.**

1. Abre `ros2_ws/src/m0_0_hello_cpp/src/hello_node.cpp` y pon un punto de ruptura en `++count_;`.
2. Clic derecho sobre el punto rojo → *Editar punto de interrupción* → *Expresión* → `count_ == 5` → Intro.
3. Elige *C++: lanzar nodo con gdb* y pulsa F5. Acepta `m0_0_hello_cpp` y `hello_node`.

El nodo saluda 5 veces y se detiene antes del sexto incremento, con `count_` = 5. La condición la evalúa gdb antes de ejecutar la línea. Si no se detiene nunca, comprueba que se ejecutó la tarea `colcon: build (Debug)`: sin símbolos de depuración, gdb no puede asociar el breakpoint a la línea.

Sin VS Code, lo mismo con gdb en la terminal:

```bash
ros2 run --prefix 'gdb --args' m0_0_hello_cpp hello_node
(gdb) break hello_node.cpp:75 if count_ == 5
(gdb) run
```

(Ajusta el número de línea al de `++count_;` en tu archivo).

## Ejercicio 5

**Tarea `ros2 run` (una solución posible).** Añade esto a la lista `tasks` de `.vscode/tasks.json`:

```jsonc
{
  "label": "ros2: run",
  "detail": "Activa el workspace y ejecuta un nodo",
  "type": "shell",
  "command": "source /opt/ros/lyrical/setup.bash && source install/setup.bash && ros2 run ${input:runPackage} ${input:runExecutable}",
  "isBackground": false,
  "problemMatcher": []
}
```

Y estos dos elementos a la lista `inputs`:

```jsonc
{
  "id": "runPackage",
  "type": "pickString",
  "description": "Paquete",
  "options": ["m0_0_hello_py", "m0_0_hello_cpp"],
  "default": "m0_0_hello_py"
},
{
  "id": "runExecutable",
  "type": "promptString",
  "description": "Ejecutable",
  "default": "hello_node"
}
```

Mejoras posibles:

- Añadir a `options` los paquetes de cada módulo según avances.
- Un input `promptString` adicional para argumentos (`--ros-args -p ...`).
- `"presentation": {"panel": "dedicated"}` para que cada nodo tenga su propio terminal.

## Para saber más

- [Referencias del módulo 0](README.md#8-para-saber-más)
- [IDEs y depuración con VS Code](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/ROS-2-IDEs.html)
- [Obtener backtraces con gdb](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/Getting-Backtraces-in-ROS-2.html)
- [Extensión Robot Developer Extensions for ROS 2](https://marketplace.visualstudio.com/items?itemName=Ranch-Hand-Robotics.rde-ros-2)

[⬅ Volver al módulo 0](README.md) | [🏠 Índice](../../README.md)
