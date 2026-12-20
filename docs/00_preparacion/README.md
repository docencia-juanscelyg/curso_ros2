# 0 Preparación del entorno

[🏠 Índice](../../README.md) | [Siguiente ➡](../fase1_basico/README.md)

Antes de escribir el primer nodo necesitas un entorno que funcione igual en tu máquina, en la de tus compañeros y en la de cualquiera que quiera repetir tus experimentos. En este módulo instalas [ROS 2 Rolling Ridley](https://docs.ros.org/en/rolling/Releases/Release-Rolling-Ridley.html), preparas [`rosdep`](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Rosdep.html) y configuras VS Code para compilar, navegar y depurar código de ROS 2 en Python y en C++.

> **Plataforma verificada** (comprobada el 19/12/2026 en la documentación de Rolling y en este equipo)
>
> | Elemento | Versión | Fuente |
> |---|---|---|
> | Distribución de ROS 2 | **Rolling Ridley** (distribución de desarrollo continuo) | [Release Rolling Ridley](https://docs.ros.org/en/rolling/Releases/Release-Rolling-Ridley.html) |
> | Sistema operativo | **Ubuntu 26.04 LTS «Resolute Raccoon»** (plataforma de paquetes deb de Rolling) | [Instalación en Ubuntu](https://docs.ros.org/en/rolling/Get-Started/Installation/Ubuntu-Install-Debs.html) · `ros2 doctor --report` |
> | Simulador | **Gazebo Rotary** (*rolling*): Rolling usa *pre-releases* de la próxima versión de Gazebo, compiladas desde `main` y distribuidas como *vendor packages* de ROS | [Combinaciones ROS–Gazebo](https://gazebosim.org/docs/latest/ros_installation/) |
> | Python / C++ | Python 3.14 · C++20 (lo que genera `ros2 pkg create` en Rolling) | `python3 --version` · plantilla de `ros2 pkg create` |
>
> ⚠️ **Rolling cambia continuamente.** La plataforma objetivo se actualiza cuando se elige una nueva versión de Ubuntu para el desarrollo, y las APIs pueden cambiar. Si lees esto mucho después de la fecha indicada, vuelve a comprobar la [guía de instalación](https://docs.ros.org/en/rolling/Get-Started/Installation/Ubuntu-Install-Debs.html) y la tabla de [combinaciones ROS–Gazebo](https://gazebosim.org/docs/latest/ros_installation/).

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Política de dependencias del curso](#21-política-de-dependencias-del-curso)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.0 Instalación paso a paso](#30-instalación-paso-a-paso)
  - [3.1 Python: `m0_0_hello_py`](#31-python-m0_0_hello_py)
  - [3.2 C++: `m0_0_hello_cpp`](#32-c-m0_0_hello_cpp)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Instalar ROS 2 Rolling en Ubuntu 26.04 desde los paquetes oficiales y comprobar la instalación con `talker`/`listener` y `ros2 doctor`.
- Explicar qué hace `rosdep` y aplicar la política de dependencias del curso (primero rosdep, después apt, después código fuente; nunca pip, conda ni pixi).
- Compilar y probar el workspace del curso con `colcon` desde la terminal y desde las tareas de VS Code.
- Depurar un nodo de Python (debugpy) y uno de C++ (gdb) con puntos de ruptura en VS Code.

## 1. El problema

Quieres probar un algoritmo de navegación que encontraste en GitHub. Instalas una librería con `pip`, otra con `apt`, compilas una tercera desde el código fuente y otra viene en un entorno de `conda`. Al día siguiente un compañero intenta repetirlo y nada compila: tiene otras versiones, otro Python y otras rutas. Peor aún: tu propio ROS deja de funcionar porque `pip` sustituyó una librería del sistema por una versión incompatible.

```mermaid
flowchart LR
    DEV[Tu equipo] --> PIP[pip install ...]
    DEV --> APT[apt install ...]
    DEV --> SRC[git clone + make install]
    DEV --> CONDA[conda / pixi env]
    PIP --> MIX[Versiones mezcladas<br/>sin registro]
    APT --> MIX
    SRC --> MIX
    CONDA --> MIX
    MIX --> E1[«En mi máquina funciona»]
    MIX --> E2[ROS roto tras una<br/>actualización]
    MIX --> E3[Experimento<br/>irrepetible]
    class DEV hw
    class PIP,APT,SRC,CONDA tool
    class MIX,E1,E2,E3 bad
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 resuelve el problema con tres piezas que se apoyan unas en otras:

1. **Paquetes binarios oficiales.** ROS 2 Rolling se instala con `apt` desde el repositorio de ROS. Todo queda en `/opt/ros/rolling`, sin tocar el Python ni las librerías del sistema. El metapaquete `ros-dev-tools` añade las herramientas de desarrollo (`colcon`, `rosdep`, `vcstool`…).
2. **Dependencias declaradas, no instaladas a mano.** Cada paquete declara en su `package.xml` lo que necesita mediante *claves rosdep* (por ejemplo `rclpy` o `python3-numpy`). [`rosdep`](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Rosdep.html) traduce cada clave al paquete concreto de tu sistema operativo (en Ubuntu, un paquete `apt`) y lo instala. Quien clone tu workspace ejecuta un único comando y obtiene exactamente lo mismo.
3. **Un entorno por capas.** El *underlay* (`/opt/ros/rolling`) aporta ROS; tu *overlay* (`ros2_ws/install`) aporta tus paquetes y puede sobrescribir los del underlay. Cada capa se activa con `source …/setup.bash`. VS Code, abierto desde una terminal con esas capas activadas, hereda el mismo entorno ([recomendación oficial](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/ROS-2-IDEs.html)).

```mermaid
graph TD
    OS[Ubuntu 26.04 Resolute<br/>Python 3.14 del sistema] --> UNDER["Underlay: /opt/ros/rolling<br/>source /opt/ros/rolling/setup.bash"]
    UNDER --> OVER["Overlay: curso_ros2/ros2_ws/install<br/>source install/setup.bash"]
    OVER --> TERM[Terminal con el entorno activado]
    TERM --> CODE[VS Code abierto con «code .»<br/>hereda el entorno]
    TERM --> RUN[ros2 run / ros2 launch]
    class OS hw
    class UNDER,OVER param
    class TERM,CODE,RUN tool
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

Así funciona `rosdep install` por dentro:

```mermaid
sequenceDiagram
    actor U as Tú
    participant R as rosdep
    participant X as package.xml (src/*)
    participant DB as Base de datos rosdistro<br/>(caché de «rosdep update»)
    participant A as apt
    U->>R: rosdep install --from-paths src --ignore-src -r -y
    R->>X: Lee las etiquetas depend / build_depend / exec_depend / test_depend
    R->>R: Descarta las claves que son paquetes de src/ (--ignore-src)
    R->>DB: Resuelve cada clave para ubuntu:resolute
    DB-->>R: rclpy → ros-rolling-rclpy, python3-numpy → python3-numpy...
    R->>A: sudo apt-get install -y (solo lo que falta)
    A-->>U: All required rosdeps installed successfully
```

### 2.1 Política de dependencias del curso

Todo el curso sigue esta regla, **en este orden estricto**:

```mermaid
flowchart TD
    START(Necesito una dependencia) --> Q1{¿Tiene clave rosdep?<br/>rosdep resolve nombre}
    Q1 -- Sí --> D1[Declararla en package.xml<br/>y ejecutar rosdep install]
    Q1 -- No --> Q2{¿Existe como paquete apt<br/>en Ubuntu 26.04?}
    Q2 -- Sí --> D2[apt install + documentar en el módulo<br/>por qué rosdep no la cubre]
    Q2 -- No --> Q3{¿Es un paquete ROS disponible<br/>como código fuente?}
    Q3 -- Sí --> D3[Clonarlo en src/, anotar repositorio y rama,<br/>y resolver SUS dependencias con rosdep]
    Q3 -- No --> D4[Excepción documentada:<br/>se pide confirmación antes de seguir]
    NO[pip · conda · pixi] -. Prohibido para<br/>dependencias de ROS .-> START
    class D1 ok
    class D2,D3 warn
    class D4,NO bad
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef warn fill:#ef6c00,stroke:#e65100,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

¿Por qué no `pip`, `conda` ni `pixi`? Porque instalan versiones de librerías que no son las que usaron los paquetes binarios de ROS al compilarse. El resultado típico son errores de importación o fallos difíciles de rastrear, y el workspace deja de ser reproducible con un solo comando. La documentación de Rolling incluye una vía alternativa con pixi para otros escenarios, pero **este curso no la usa**.

## 3. Ejemplo guiado

### 3.0 Instalación paso a paso

Los comandos de esta sección salen de la [guía oficial de instalación en Ubuntu](https://docs.ros.org/en/rolling/Get-Started/Installation/Ubuntu-Install-Debs.html). Si ya tienes Rolling instalado, salta a [3.0.3](#303-inicializar-rosdep).

#### 3.0.1 Preparar el sistema y los repositorios

```bash
# 1) Locale con UTF-8 (en una instalación de escritorio normal ya lo está)
locale  # comprueba que aparece UTF-8
sudo apt update && sudo apt install locales
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8

# 2) Repositorio «universe» de Ubuntu
sudo apt install software-properties-common
sudo add-apt-repository universe

# 3) Paquete ros2-apt-source: instala la clave y la configuración del repositorio de ROS 2
sudo apt update && sudo apt install curl -y
export ROS_APT_SOURCE_VERSION=$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
curl -L -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb
```

> ⚠️ **Aviso vigente en la documentación de Rolling (diciembre de 2026).** Los paquetes de Rolling para Ubuntu Resolute **todavía no están en el repositorio principal** de ROS. Mientras dure esa situación, `apt install ros-rolling-desktop` falla con `Unable to locate package`. La guía oficial indica cambiar, justo después del paso 3, al repositorio `ros-testing` (*pre-releases*):
>
> ```bash
> sudo apt update && sudo apt install ros2-testing-apt-source
> ```
>
> Este paquete sustituye a `ros2-apt-source`: solo puede estar activo uno de los dos repositorios. Compruébalo con `cat /etc/apt/sources.list.d/ros2.sources`: la línea `URIs:` debe apuntar a `http://packages.ros.org/ros2-testing/ubuntu`. Cuando la guía oficial retire el aviso, vuelve a `ros2-apt-source` (`sudo apt install ros2-apt-source`).

#### 3.0.2 Instalar ROS 2 Rolling y las herramientas de desarrollo

```bash
sudo apt update
sudo apt upgrade                      # ROS se compila contra un Ubuntu actualizado
sudo apt install ros-rolling-desktop  # ROS + RViz + demos + tutoriales
sudo apt install ros-dev-tools        # colcon, rosdep, vcstool, etc.
```

Activa el entorno en cada terminal nueva (o añade la línea a tu `~/.bashrc`):

```bash
source /opt/ros/rolling/setup.bash
```

#### 3.0.3 Inicializar rosdep

```bash
sudo rosdep init   # solo una vez por equipo: crea /etc/ros/rosdep/sources.list.d/20-default.list
rosdep update      # descarga la base de datos de claves. SIN sudo
```

`rosdep init` necesita `sudo` porque escribe en `/etc`. `rosdep update`, en cambio, guarda su caché en `~/.ros/rosdep`, dentro de tu usuario: si lo ejecutas con `sudo`, la caché queda en la carpeta de root y tu usuario no la ve.

#### 3.0.4 Gazebo: no lo instales a mano

Para Rolling, Gazebo llega como **vendor packages** del propio repositorio de ROS (`gz_sim_vendor`, `gz_transport_vendor`…), que contienen *pre-releases* de Gazebo Rotary. **No hace falta añadir el repositorio `packages.osrfoundation.org`**, y si fuerzas otra versión de Gazebo dejarás de poder usar los paquetes oficiales de ROS que dependen de él. En la fase 2, los paquetes del curso declaran `ros_gz_sim` y `ros_gz_bridge` en su `package.xml`, y `rosdep install` instala todo lo necesario. Para comprobar qué versión tienes:

```bash
source /opt/ros/rolling/setup.bash
gz sim --versions     # en el equipo de referencia: 11.0.0~pre3 (pre-release de Rotary)
```

#### 3.0.5 Primera prueba: `talker` y `listener`

Abre dos terminales. En las dos, ejecuta `source /opt/ros/rolling/setup.bash`.

```bash
# Terminal 1: publicador escrito en C++
ros2 run demo_nodes_cpp talker
```

```bash
# Terminal 2: suscriptor escrito en Python
ros2 run demo_nodes_py listener
```

Salida esperada (las marcas de tiempo cambian):

```text
[INFO] [1797708799.313915089] [talker]: Publishing: 'Hello World: 1'
[INFO] [1797708800.313877460] [talker]: Publishing: 'Hello World: 2'
```

```text
[INFO] [1797708799.332035370] [listener]: I heard: [Hello World: 1]
[INFO] [1797708800.315581573] [listener]: I heard: [Hello World: 2]
```

Un nodo en C++ y otro en Python se comunican sin saber nada el uno del otro: esa es la idea central de ROS 2, y la estudiarás a fondo en la [fase 1](../fase1_basico/README.md).

![talker y listener en dos terminales](assets/0_talker_listener.png)

#### 3.0.6 El workspace del curso

El curso vive en la carpeta `curso_ros2/`. Su workspace de ROS 2 está en `curso_ros2/ros2_ws/`:

```text
curso_ros2/
├── README.md            ← índice general
├── docs/                ← esta documentación
├── ros2_ws/
│   └── src/             ← un paquete por módulo y lenguaje + soluciones/
├── tools/               ← utilidades del curso (fusionar compile_commands, comprobar enlaces)
└── .vscode/             ← extensiones, ajustes, tareas y depuración
```

Instala las dependencias, compila y prueba:

```bash
cd curso_ros2/ros2_ws
source /opt/ros/rolling/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
python3 ../tools/merge_compile_commands.py build   # un único compile_commands.json para VS Code
colcon test && colcon test-result --verbose
```

Salida esperada (resumen):

```text
#All required rosdeps installed successfully
...
Summary: 2 packages finished [2.89s]
...
Summary: 13 tests, 0 errors, 0 failures, 2 skipped
```

Los 2 tests omitidos (`skipped`) son normales: el de copyright de Python (los archivos del curso no llevan cabecera de licencia) y `cppcheck`. `ament_cppcheck` omite a propósito cppcheck 2.x (Ubuntu 26.04 trae la 2.19) porque es demasiado lento, salvo que definas la variable `AMENT_CPPCHECK_ALLOW_SLOW_VERSIONS`.

¿Qué hace cada opción?

| Opción | Para qué sirve |
|---|---|
| `--from-paths src` | Busca los `package.xml` dentro de `src/`. |
| `--ignore-src` | No intenta instalar con apt los paquetes que ya están en `src/`. |
| `-r` | Si una clave falla, sigue con las demás y muestra el error al final. |
| `-y` | Responde «sí» a apt automáticamente. |
| `--symlink-install` | Enlaza (en vez de copiar) los archivos de Python, launch y configuración: los cambios en `src/` se ven sin recompilar. |
| `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` | CMake genera `compile_commands.json`, que IntelliSense de C++ necesita para encontrar las cabeceras de ROS. |

#### 3.0.7 Configurar VS Code

**Abre siempre VS Code desde una terminal con el entorno activado**, para que herede `PYTHONPATH`, `AMENT_PREFIX_PATH`, `LD_LIBRARY_PATH`, etc.:

```bash
cd curso_ros2
source /opt/ros/rolling/setup.bash
source ros2_ws/install/setup.bash   # cuando ya hayas compilado
code .
```

Si añades paquetes nuevos y compilas, cierra VS Code y vuelve a abrirlo así para que vea el entorno actualizado.

**Extensiones recomendadas** ([`.vscode/extensions.json`](../../.vscode/extensions.json)). Al abrir la carpeta, VS Code te ofrece instalarlas. Se comprobaron en el Marketplace en diciembre de 2026:

| Extensión | Identificador | Para qué |
|---|---|---|
| Python, Pylance, Python Debugger | `ms-python.python`, `ms-python.vscode-pylance`, `ms-python.debugpy` | Autocompletado y depuración de nodos Python |
| C/C++ | `ms-vscode.cpptools` | IntelliSense (lee `compile_commands.json`) y depuración con gdb |
| CMake Tools | `ms-vscode.cmake-tools` | Edición de `CMakeLists.txt` (la configuración la hace colcon) |
| Robot Developer Extensions for ROS 2 | `ranch-hand-robotics.rde-ros-2` | Extensión de ROS 2 mantenida. La antigua `ms-iot.vscode-ros` está **obsoleta desde julio de 2025** y su página remite a Ranch Hand Robotics |
| Markdown All in One | `yzhang.markdown-all-in-one` | Edición de esta documentación (índice automático, atajos) |
| XML, YAML | `redhat.vscode-xml`, `redhat.vscode-yaml` | `package.xml`, URDF, archivos de parámetros |

> **¿Y Mermaid?** Los diagramas del curso se renderizan **de serie** en la vista previa de Markdown (`Ctrl+Shift+V`) desde VS Code 1.121. La extensión *Markdown Preview Mermaid Support* (`bierner.markdown-mermaid`) está marcada como obsoleta en el Marketplace por ese motivo, así que no se recomienda.

![Extensiones recomendadas en VS Code](assets/0_vscode_extensiones.png)

Vista Extensiones con el filtro `@recommended:workspace`: las 9 extensiones de `.vscode/extensions.json`, aún sin instalar. Abajo a la derecha, el aviso que aparece al abrir la carpeta por primera vez; **Install** las instala todas de una vez.

**Ajustes** ([`.vscode/settings.json`](../../.vscode/settings.json)):

- `python.analysis.extraPaths`: rutas de `rclpy` (`/opt/ros/rolling/lib/python3.14/site-packages`) y de las interfaces del curso, para que Pylance las encuentre.
- `C_Cpp.default.compileCommands`: apunta a `ros2_ws/build/compile_commands.json`. colcon genera un archivo por paquete; la tarea de compilación los fusiona con [`tools/merge_compile_commands.py`](../../tools/merge_compile_commands.py).
- Se excluyen `build/`, `install/` y `log/` de las búsquedas, y se asocian `.xacro`, `.urdf` y `.sdf` a XML.

**Tareas** ([`.vscode/tasks.json`](../../.vscode/tasks.json)): *Terminal → Ejecutar tarea…* (`Ctrl+Shift+B` para la compilación por defecto).

| Tarea | Qué ejecuta |
|---|---|
| `colcon: build` | `colcon build --symlink-install` con `compile_commands.json` y su fusión |
| `colcon: build (Debug)` | Igual, con `-DCMAKE_BUILD_TYPE=Debug` (símbolos para gdb) |
| `colcon: build paquete` | `--packages-up-to <paquete>` (te pregunta el nombre) |
| `colcon: test` | `colcon test && colcon test-result --verbose` |
| `colcon: clean` | Borra `build/`, `install/` y `log/` |
| `rosdep: update` / `rosdep: install` | Actualiza la caché / instala dependencias de `src/` |
| `curso: comprobar enlaces` | Verifica los enlaces relativos de toda la documentación |

**Depuración** ([`.vscode/launch.json`](../../.vscode/launch.json)), pestaña *Ejecutar y depurar* (`F5`):

| Configuración | Uso |
|---|---|
| Python: nodo ROS 2 (archivo actual) | Abre el `.py` del nodo y pulsa F5. Con `--symlink-install`, el archivo de `src/` es el que se ejecuta. |
| Python: nodo ROS 2 con remapeo de nombre | Igual, pasando `--ros-args -r __node:=<nombre>` |
| C++: lanzar nodo con gdb | Compila en Debug y lanza `install/<paquete>/lib/<paquete>/<ejecutable>` bajo gdb |
| C++: conectar a gdbserver (localhost:3000) | Para nodos lanzados con `ros2 run --prefix 'gdbserver localhost:3000' <paquete> <ejecutable>` |
| C++: adjuntar a proceso en marcha (gdb) | Se engancha a un proceso ya lanzado (puede requerir permisos de ptrace, ver [errores frecuentes](#5-errores-frecuentes)) |

### 3.1 Python: `m0_0_hello_py`

Un nodo mínimo que saluda una vez por segundo. Sirve para comprobar el entorno y practicar la depuración. El código completo está en [`ros2_ws/src/m0_0_hello_py`](../../ros2_ws/src/m0_0_hello_py/).

```text
m0_0_hello_py/
├── package.xml                 ← manifiesto: nombre, versión, dependencias (rosdep las lee)
├── setup.py                    ← cómo instalar el paquete y qué ejecutables crea
├── setup.cfg                   ← dónde instalar los ejecutables (lib/<paquete>)
├── resource/m0_0_hello_py      ← marcador vacío para el índice de paquetes (ament index)
├── m0_0_hello_py/
│   ├── __init__.py
│   ├── py.typed                ← indica que el código tiene anotaciones de tipo
│   └── hello_node.py           ← el nodo
└── test/                       ← linters: flake8, pep257, mypy, xmllint, copyright
```

Fragmentos clave de [`hello_node.py`](../../ros2_ws/src/m0_0_hello_py/m0_0_hello_py/hello_node.py):

```python
class HelloNode(Node):
    def __init__(self) -> None:
        super().__init__('hello_node')        # nombre del nodo en el grafo
        self.count_: int = 0
        # El callback lo ejecuta el executor dentro de rclpy.spin()
        self.timer_ = self.create_timer(1.0, self.timer_callback)

    def timer_callback(self) -> None:
        self.count_ += 1
        self.get_logger().info(f'¡Hola, ROS 2 Rolling! Saludo número {self.count_}')


def main(args: list[str] | None = None) -> None:
    try:
        with rclpy.init(args=args):           # init + shutdown automático al salir
            node = HelloNode()
            try:
                rclpy.spin(node)              # procesa callbacks hasta Ctrl+C
            finally:
                node.destroy_node()           # libera timers, publicadores...
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
```

- **`rclpy.init`** prepara el contexto de ROS 2 (procesa `--ros-args`, arranca el middleware). Usarlo como `with` garantiza que `rclpy.shutdown()` se llama al salir, incluso tras una excepción. Es el patrón de los ejemplos oficiales de Rolling.
- **`rclpy.spin`** bloquea y ejecuta los callbacks pendientes. Sin `spin`, el timer nunca dispara.
- **`destroy_node`** libera los recursos del nodo de forma explícita antes de apagar el contexto.

En [`setup.py`](../../ros2_ws/src/m0_0_hello_py/setup.py), `entry_points` convierte la función `main` en el ejecutable que lanza `ros2 run`:

```python
entry_points={
    'console_scripts': [
        'hello_node = m0_0_hello_py.hello_node:main',
    ],
},
```

En [`package.xml`](../../ros2_ws/src/m0_0_hello_py/package.xml), `<depend>rclpy</depend>` es la clave que rosdep resuelve a `ros-rolling-rclpy`, y `<build_type>ament_python</build_type>` indica a colcon cómo compilar el paquete.

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m0_0_hello_py
source install/setup.bash
ros2 run m0_0_hello_py hello_node
```

Salida esperada:

```text
[INFO] [1797708640.592513474] [hello_node]: hello_node arrancado: saludaré una vez por segundo.
[INFO] [1797708641.590784189] [hello_node]: ¡Hola, ROS 2 Rolling! Saludo número 1
[INFO] [1797708642.589887793] [hello_node]: ¡Hola, ROS 2 Rolling! Saludo número 2
[INFO] [1797708643.591077308] [hello_node]: ¡Hola, ROS 2 Rolling! Saludo número 3
```

### 3.2 C++: `m0_0_hello_cpp`

El mismo nodo, con el mismo nombre (`hello_node`) y el mismo comportamiento. Código completo en [`ros2_ws/src/m0_0_hello_cpp`](../../ros2_ws/src/m0_0_hello_cpp/).

```text
m0_0_hello_cpp/
├── package.xml        ← manifiesto (buildtool_depend: ament_cmake)
├── CMakeLists.txt     ← cómo compilar e instalar el ejecutable
└── src/
    └── hello_node.cpp ← el nodo
```

Fragmentos clave de [`hello_node.cpp`](../../ros2_ws/src/m0_0_hello_cpp/src/hello_node.cpp):

```cpp
class HelloNode : public rclcpp::Node
{
public:
  HelloNode()
  : Node("hello_node"), count_(0)
  {
    // Lambda que captura [this]: más legible que std::bind
    timer_ = this->create_wall_timer(1s, [this]() {this->timer_callback();});
  }

private:
  void timer_callback()
  {
    ++count_;
    RCLCPP_INFO(this->get_logger(), "¡Hola, ROS 2 Rolling! Saludo número %zu", count_);
  }

  rclcpp::TimerBase::SharedPtr timer_;   // miembro: si fuera local, el timer moriría
  size_t count_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::Node::SharedPtr node = std::make_shared<HelloNode>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
```

- **Smart pointers.** `std::make_shared<HelloNode>()` crea el nodo en memoria dinámica y devuelve un `std::shared_ptr`. `rclcpp::Node::SharedPtr` es un alias de `std::shared_ptr<rclcpp::Node>`. Se usa un puntero compartido porque el nodo tiene varios «dueños» (tu `main`, el executor…) y solo debe destruirse cuando el último lo suelta.
- **Callbacks.** El timer guarda una función (aquí, una lambda) que el executor llamará cuando venza el periodo.
- **`rclcpp::spin`** bloquea y ejecuta callbacks hasta Ctrl+C. **`rclcpp::shutdown`** apaga el contexto.

En [`CMakeLists.txt`](../../ros2_ws/src/m0_0_hello_cpp/CMakeLists.txt), lo esencial es:

```cmake
find_package(rclcpp REQUIRED)                              # cada find_package ↔ un <depend>
add_executable(hello_node src/hello_node.cpp)
target_compile_features(hello_node PUBLIC c_std_17 cxx_std_20)
target_link_libraries(hello_node ${rclcpp_TARGETS})       # forma moderna de enlazar
install(TARGETS hello_node DESTINATION lib/${PROJECT_NAME}) # donde lo busca ros2 run
```

> **Nota de API (Rolling).** Muchos tutoriales antiguos usan `ament_target_dependencies(...)`. En Rolling, el paquete `ament_cmake_target_dependencies` está **marcado como obsoleto** (muestra un aviso al usarlo), así que el curso enlaza con `target_link_libraries(<target> ${<paquete>_TARGETS})`.

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m0_0_hello_cpp --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 run m0_0_hello_cpp hello_node
```

Salida esperada:

```text
[INFO] [1797708643.974673141] [hello_node]: hello_node arrancado: saludaré una vez por segundo.
[INFO] [1797708644.974892027] [hello_node]: ¡Hola, ROS 2 Rolling! Saludo número 1
[INFO] [1797708645.974914855] [hello_node]: ¡Hola, ROS 2 Rolling! Saludo número 2
[INFO] [1797708646.974927099] [hello_node]: ¡Hola, ROS 2 Rolling! Saludo número 3
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| Tipo de paquete | `ament_python` (`setup.py`, `setup.cfg`) | `ament_cmake` (`CMakeLists.txt`) |
| Declarar el ejecutable | `entry_points` en `setup.py` | `add_executable` + `install(TARGETS ...)` |
| Inicializar | `with rclpy.init(args=args):` | `rclcpp::init(argc, argv);` |
| Crear el nodo | `node = HelloNode()` | `std::make_shared<HelloNode>()` → `SharedPtr` |
| Timer | `create_timer(1.0, callback)` (segundos, `float`) | `create_wall_timer(1s, lambda)` (`std::chrono`) |
| Log | `self.get_logger().info(f'...')` | `RCLCPP_INFO(get_logger(), "...%zu", n)` |
| Bucle | `rclpy.spin(node)` | `rclcpp::spin(node)` |
| Limpieza | `node.destroy_node()` + `shutdown` automático del `with` | Destructor del `shared_ptr` + `rclcpp::shutdown()` |
| ¿Recompilar tras editar? | No (con `--symlink-install`) | Sí |
| Depurador | debugpy | gdb (compilar en Debug) |

## 4. Inspección y depuración

**Diagnóstico general del sistema.**

```bash
ros2 doctor --report | less
```

Fíjate en estas secciones (salida real del equipo de referencia; tu domain ID y tu RMW pueden ser distintos):

```text
   ROS 2 INFORMATION
distribution name      : rolling
distribution type      : ros2
distribution status    : rolling
release platforms      : {'debian': ['trixie'], 'fedora': ['44', '45'], 'rhel': ['10'], 'ubuntu': ['resolute']}

   RMW MIDDLEWARE
middleware name    : rmw_cyclonedds_cpp
```

> El middleware (RMW) por defecto de ROS 2 es **Fast DDS** (`rmw_fastrtps_cpp`). El equipo de referencia muestra `rmw_cyclonedds_cpp` porque su entorno define `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`. Compruébalo con `printenv | grep -E 'ROS|RMW'`. Los ejemplos del curso funcionan con cualquiera de los dos.

**Ver el nodo en el grafo.** Con `hello_node` en marcha, en otra terminal:

```bash
ros2 node list
ros2 node info /hello_node
```

```text
/hello_node
  Publishers:
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /rosout: rcl_interfaces/msg/Log
  Service Servers:
    /hello_node/describe_parameters: rcl_interfaces/srv/DescribeParameters
    /hello_node/get_parameters: rcl_interfaces/srv/GetParameters
    ...
```

Aunque el nodo no publica nada por su cuenta, ROS 2 le añade el publicador de logs (`/rosout`) y los servicios de parámetros. Lo estudiarás en el módulo [1.2](../fase1_basico/1_2_nodos_grafo.md).

![rqt_graph con hello_node](assets/0_rqt_graph_hello.png)

**Depurar Python.** Abre `hello_node.py`, pon un punto de ruptura en la línea `self.count_ += 1` (clic a la izquierda del número de línea), elige *Python: nodo ROS 2 (archivo actual)* y pulsa F5. La ejecución se detiene cada segundo: en el panel *Variables* puedes ver y modificar `self.count_`.

![Depuración de hello_node.py](assets/0_vscode_debug_python.png)

Ejecución detenida en la línea 76, la primera vez que salta el timer. En *Variables > Locals > self* se ve `count_ = 0` junto al resto de atributos del nodo; en *Call Stack*, `timer_callback` llamado desde `main` a través de `rclpy.spin`. La terminal muestra el arranque del nodo: el aviso de `rmem_max` es de Cyclone DDS y no impide depurar (ver [Errores frecuentes](#5-errores-frecuentes)).

**Depurar C++.** Pon un punto de ruptura en `++count_;` de `hello_node.cpp`, elige *C++: lanzar nodo con gdb* y pulsa F5. Acepta los valores por defecto (`m0_0_hello_cpp`, `hello_node`). La tarea previa recompila en Debug, porque sin símbolos de depuración gdb no puede detenerse en las líneas del código fuente.

![Depuración de hello_node.cpp con gdb](assets/0_vscode_debug_cpp.png)

Ejecución detenida en `++count_;` (línea 75). `count_` se ha añadido al panel *Watch*: selecciónalo en el código y elige *Add to Watch* en el menú del botón derecho. *Call Stack* muestra todos los hilos del proceso: el que está en *PAUSED ON BREAKPOINT* es el del executor; los demás son de DDS y de LTTng (`-ust`). La *Debug Console* confirma el breakpoint y lista las bibliotecas de ROS cuyos símbolos ha cargado gdb.

Alternativa sin VS Code, recomendada por la [guía oficial de backtraces](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Getting-Backtraces-in-ROS-2.html):

```bash
ros2 run --prefix 'gdb -ex run --args' m0_0_hello_cpp hello_node
```

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `ros2: command not found` | No se ha activado el entorno en esta terminal | `source /opt/ros/rolling/setup.bash` (o añádelo a `~/.bashrc`) |
| `E: Unable to locate package ros-rolling-desktop` | Los paquetes de Rolling para Resolute aún no están en el repositorio principal | Instala `ros2-testing-apt-source` como indica el [aviso de 3.0.1](#301-preparar-el-sistema-y-los-repositorios) |
| `ERROR: your rosdep installation has not been initialized yet` | Falta `rosdep init` | `sudo rosdep init && rosdep update` |
| `rosdep update` muestra avisos de permisos | Se ejecutó alguna vez con `sudo` | Nunca uses `sudo rosdep update`. Borra la caché de root con `sudo rm -rf /root/.ros/rosdep` y repite sin sudo |
| `Cannot locate rosdep definition for [xxx]` | Clave mal escrita, inexistente o caché desactualizada | `rosdep update`, comprueba la clave con `rosdep resolve xxx` y búscala en [index.ros.org](https://index.ros.org/) |
| `Package 'm0_0_hello_py' not found` | No se activó el overlay tras compilar | `source install/setup.bash` en esa terminal |
| `No executable found` | Falta el `entry_points` (Python) o el `install(TARGETS ...)` (C++) | Revisa `setup.py` / `CMakeLists.txt` y recompila |
| VS Code subraya `#include "rclcpp/rclcpp.hpp"` en rojo | No existe `ros2_ws/build/compile_commands.json` | Ejecuta la tarea `colcon: build` y recarga la ventana |
| Pylance: `Import "rclpy" could not be resolved` | VS Code no se abrió desde una terminal con el entorno activado | Ciérralo y ábrelo con `source ... && code .` |
| `talker` y `listener` no se ven | Distinto `ROS_DOMAIN_ID` o `RMW_IMPLEMENTATION` en cada terminal, o un cortafuegos | `printenv \| grep -E 'ROS\|RMW'` en ambas terminales y deja los mismos valores |
| Aviso `system rmem_max (...) is lower than the recommended minimum` | Cyclone DDS recomienda un búfer de recepción de red mayor | Es un aviso, no un error. Para eliminarlo: `sudo sysctl -w net.core.rmem_max=8388608` |
| gdb no se detiene en los breakpoints | Paquete compilado sin símbolos (Release) | Usa `colcon: build (Debug)` o la configuración *C++: lanzar nodo con gdb* |
| *Adjuntar a proceso* falla con `ptrace: Operation not permitted` | Ubuntu limita ptrace (`/proc/sys/kernel/yama/ptrace_scope` = 1) | Usa *lanzar con gdb* o *gdbserver*; o, solo en tu equipo de desarrollo, `echo 0 \| sudo tee /proc/sys/kernel/yama/ptrace_scope` (se restablece al reiniciar) |

## 6. Ejercicios

Las soluciones están en [soluciones_m0.md](soluciones_m0.md).

**Ejercicio 1: radiografía de tu instalación.** Usa `ros2 doctor --report` y `printenv` para averiguar: la distribución, las plataformas de Ubuntu que soporta, el middleware en uso y el valor de `ROS_DOMAIN_ID`.

<details><summary>Pista</summary>

Busca las secciones `ROS 2 INFORMATION`, `RMW MIDDLEWARE` y `ROS ENVIRONMENT`. Con `| grep -A6 'ROS 2 INFORMATION'` filtras el informe.

</details>

[Ver solución](soluciones_m0.md#ejercicio-1)

**Ejercicio 2: dominios separados.** Lanza `talker` con `ROS_DOMAIN_ID=5` y `listener` con `ROS_DOMAIN_ID=6`. ¿Qué ocurre? ¿Por qué? Arréglalo sin cerrar el `talker`.

<details><summary>Pista</summary>

Una variable de entorno se puede fijar solo para un comando: `ROS_DOMAIN_ID=5 ros2 run ...`. Consulta [About Domain ID](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html).

</details>

[Ver solución](soluciones_m0.md#ejercicio-2)

**Ejercicio 3: depurar Python.** Depura `m0_0_hello_py` desde VS Code. Detén la ejecución en `timer_callback`, cambia `self.count_` a `100` en el panel *Variables* y continúa. ¿Qué número aparece en el siguiente saludo?

<details><summary>Pista</summary>

En el panel *Variables*, despliega `self` y haz doble clic sobre el valor de `count_` para editarlo.

</details>

[Ver solución](soluciones_m0.md#ejercicio-3)

**Ejercicio 4: depurar C++ con un breakpoint condicional.** Haz que gdb se detenga en `timer_callback` **solo** cuando `count_ == 5`.

<details><summary>Pista</summary>

Clic derecho sobre el punto de ruptura → *Editar punto de interrupción* → *Expresión*.

</details>

[Ver solución](soluciones_m0.md#ejercicio-4)

**Ejercicio 5 (reto abierto): una tarea `ros2 run`.** Añade a `.vscode/tasks.json` una tarea que pregunte el paquete y el ejecutable, active el workspace y lance el nodo. Mejórala como quieras: por ejemplo, con una lista desplegable de paquetes.

<details><summary>Pista</summary>

Mira cómo usa la tarea `colcon: build paquete` la sección `inputs`. Existe el tipo de input `pickString`, con una lista `options`.

</details>

[Ver solución propuesta](soluciones_m0.md#ejercicio-5)

## 7. Resumen

- ROS 2 Rolling se instala con apt en **Ubuntu 26.04 Resolute**; por ahora, desde el repositorio `ros-testing`, como indica la guía oficial.
- `ros-dev-tools` aporta `colcon` y `rosdep`. `sudo rosdep init` se ejecuta una vez y `rosdep update` siempre sin `sudo`.
- Las dependencias se **declaran** en `package.xml` y se instalan con `rosdep install --from-paths src --ignore-src -r -y`. Orden: rosdep → apt → código fuente. Nunca pip, conda ni pixi.
- Gazebo para Rolling (Rotary, *pre-release*) llega como *vendor packages* de ROS: no se añaden repositorios externos.
- Underlay (`/opt/ros/rolling`) + overlay (`ros2_ws/install`) se activan con `source`, y VS Code se abre desde esa terminal.
- `--symlink-install` evita recompilar Python, y `CMAKE_EXPORT_COMPILE_COMMANDS` hace que IntelliSense funcione en C++.
- Python se depura con debugpy y C++ con gdb, compilando en Debug.

## 8. Para saber más

- [Instalación de ROS 2 Rolling en Ubuntu (deb)](https://docs.ros.org/en/rolling/Get-Started/Installation/Ubuntu-Install-Debs.html)
- [Solución de problemas de instalación](https://docs.ros.org/en/rolling/Get-Started/Installation/Installation-Troubleshooting.html)
- [Configurar el entorno de ROS 2](https://docs.ros.org/en/rolling/Get-Started/Configuring-ROS2-Environment.html)
- [Gestionar dependencias con rosdep](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Rosdep.html)
- [Usar colcon para compilar paquetes](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html)
- [IDEs y depuración con VS Code](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/ROS-2-IDEs.html)
- [Obtener backtraces con gdb](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Getting-Backtraces-in-ROS-2.html)
- [Primeros pasos con ros2doctor](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Getting-Started-With-Ros2doctor.html)
- [Implementaciones de RMW](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations.html)
- [Combinaciones ROS–Gazebo (gazebosim.org)](https://gazebosim.org/docs/latest/ros_installation/)
- [REP 2000: plataformas objetivo de cada distribución](https://reps.openrobotics.org/rep-2000/)
- [Extensión Robot Developer Extensions for ROS 2](https://marketplace.visualstudio.com/items?itemName=Ranch-Hand-Robotics.rde-ros-2)

[🏠 Índice](../../README.md) | [Siguiente ➡](../fase1_basico/README.md)
