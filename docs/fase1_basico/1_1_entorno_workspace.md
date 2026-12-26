# 1.1 Entorno y workspace

[⬅ Anterior](README.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_2_nodos_grafo.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Anatomía de un workspace](#21-anatomía-de-un-workspace)
  - [2.2 Underlay y overlay](#22-underlay-y-overlay)
  - [2.3 setup.bash frente a local_setup.bash](#23-setupbash-frente-a-local_setupbash)
  - [2.4 Paquetes: package.xml y tipos de compilación](#24-paquetes-packagexml-y-tipos-de-compilación)
  - [2.5 colcon en la práctica](#25-colcon-en-la-práctica)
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

- Describir la estructura de un [workspace](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html) (`src/`, `build/`, `install/`, `log/`) y qué genera cada fase de la compilación.
- Crear paquetes `ament_python` y `ament_cmake` con `ros2 pkg create` y compilarlos con [colcon](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html).
- Explicar el modelo **underlay/overlay**, la diferencia entre `setup.bash` y `local_setup.bash`, y comprobar qué capa aporta cada paquete.
- Usar las opciones más habituales de colcon: `--packages-select`, `--packages-up-to`, `--symlink-install`, `colcon list` y `colcon graph`.

## 1. El problema

Tu robot usa ROS 2 Lyrical, instalado en `/opt/ros/lyrical`, más tus propios paquetes, más un driver de un compañero que todavía no está publicado como binario. Si copias tu código dentro de `/opt/ros/lyrical` (con `sudo`), la próxima actualización de apt lo borrará o lo mezclará con versiones incompatibles. Si cada persona compila «a su manera», nadie sabe qué versión de cada paquete está usando. Y si necesitas modificar un paquete de ROS para probar un arreglo, no quieres romper la instalación del sistema.

```mermaid
flowchart LR
    YOU[Tu código] -->|sudo cp| OPT[("/opt/ros/lyrical")]
    MATE[Driver de un compañero] -->|sudo make install| OPT
    FIX[Parche a un paquete de ROS] -->|sobrescribe archivos| OPT
    APT[apt upgrade] -->|reinstala y borra| OPT
    OPT --> E1[Versiones mezcladas]
    OPT --> E2[Cambios perdidos tras actualizar]
    OPT --> E3[Imposible volver atrás]
    class YOU,MATE,FIX tool
    class APT tool
    class OPT param
    class E1,E2,E3 bad
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 separa el código en **workspaces** que se apilan en **capas**. La instalación del sistema nunca se toca: tu código vive en tu propio workspace, que se compila con **colcon** y se activa *encima* de ROS con un simple `source`.

- Un **workspace** es una carpeta con un subdirectorio `src/` que contiene **paquetes**.
- Un **paquete** es la unidad mínima de código de ROS: tiene un `package.xml` (nombre, versión, dependencias) y un tipo de compilación (`ament_cmake` para C++, `ament_python` para Python).
- **colcon** recorre `src/`, ordena los paquetes según sus dependencias, compila cada uno con su herramienta (CMake o setuptools) y los instala en `install/`.
- Cada workspace instalado es una **capa**. La primera capa (ROS) es el **underlay**; tu workspace, activado encima, es un **overlay**. Si un paquete existe en las dos, gana el overlay.

**Cuándo usarlo:** siempre que escribas código para ROS 2. **Cuándo no:** para probar paquetes que ya existen como binarios (`apt install ros-lyrical-...`) no hace falta un workspace; solo lo necesitas cuando compilas código.

### 2.1 Anatomía de un workspace

```mermaid
flowchart LR
    SRC[("src/<br/>código fuente<br/>(lo único que editas)")] -->|colcon build| BUILD[("build/<br/>archivos intermedios<br/>por paquete")]
    BUILD -->|instala| INSTALL[("install/<br/>ejecutables, librerías,<br/>share/ y setup.bash")]
    SRC -.->|registros| LOG[("log/<br/>salida de cada<br/>compilación y test")]
    INSTALL -->|source install/setup.bash| ENV[Terminal con tu overlay activo]
    class SRC,BUILD,INSTALL,LOG param
    class ENV tool
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

| Carpeta | Contenido | ¿Se versiona en git? |
|---|---|---|
| `src/` | Paquetes con su código fuente | Sí |
| `build/` | Archivos intermedios (CMake, objetos `.o`, `compile_commands.json`) | No |
| `install/` | Resultado instalado: `lib/<paquete>/` (ejecutables), `share/<paquete>/` (package.xml, launch, config), scripts `setup.*` | No |
| `log/` | Registros de cada `colcon build` y `colcon test` | No |

`build/`, `install/` y `log/` se pueden borrar en cualquier momento: se regeneran al compilar. Por eso el [`.gitignore`](../../.gitignore) del curso los excluye.

### 2.2 Underlay y overlay

```mermaid
graph TD
    OS["Ubuntu 26.04 (librerías del sistema)"] --> UNDER["Underlay: /opt/ros/lyrical<br/>rclcpp, rclpy, std_msgs, turtlesim..."]
    UNDER --> OVER["Overlay: curso_ros2/ros2_ws/install<br/>m1_1_workspace_py, m1_1_workspace_cpp..."]
    OVER --> RES{"¿Dónde está el paquete X?"}
    RES -->|"1º busca en el overlay"| OVER
    RES -->|"2º busca en el underlay"| UNDER
    class UNDER,OVER param
    class OS hw
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

Al hacer `source` de un workspace, sus rutas se añaden **delante** de las que ya había en variables como `AMENT_PREFIX_PATH`, `PATH`, `PYTHONPATH` o `LD_LIBRARY_PATH`. Cuando `ros2 run`, un launch file o un nodo buscan un paquete, recorren esas rutas en orden y se quedan con la primera coincidencia. Consecuencias:

- **Puedes sobrescribir un paquete del underlay** sin tocar `/opt/ros`: clona su código en tu `src/`, compílalo y, tras el `source`, se usará tu versión. Es la forma habitual de probar un arreglo en un paquete de ROS. Eso sí: los paquetes del underlay que dependan de él **siguen compilados contra la versión original**; si cambias su API (ABI en C++), puede haber fallos difíciles de diagnosticar.
- **Puedes apilar varios overlays** (por ejemplo, un workspace de drivers y encima el de tu aplicación).

> Por defecto, colcon instala cada paquete en su propio prefijo (`install/<paquete>/`), y cada uno se convierte en una entrada de `AMENT_PREFIX_PATH`. Lo verás en la salida del ejemplo guiado. La alternativa `colcon build --merge-install` instala todos los paquetes en un único prefijo.

### 2.3 setup.bash frente a local_setup.bash

Cada `install/` contiene dos scripts de activación:

| Script | Qué activa | Cuándo usarlo |
|---|---|---|
| `install/setup.bash` | Este workspace **y** el underlay con el que se compiló (lo recuerda) | Lo normal: una sola línea activa todo |
| `install/local_setup.bash` | **Solo** los paquetes de este workspace | Para encadenar capas a mano o cuando el underlay ya está activo |

```mermaid
flowchart TD
    A["source install/setup.bash"] --> B["source /opt/ros/lyrical/local_setup.bash<br/>(underlay con el que se compiló)"]
    B --> C["source install/local_setup.bash<br/>(paquetes de este workspace)"]
    D["source install/local_setup.bash"] --> C
    class A,D tool
    class B,C param
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

> **Regla práctica:** abre una terminal **nueva** para compilar (solo con el underlay activo) y otra para ejecutar (con `source install/setup.bash`). Compilar en una terminal donde ya activaste el propio overlay funciona casi siempre, pero puede hacer que un paquete se encuentre a sí mismo instalado de una compilación anterior.

### 2.4 Paquetes: package.xml y tipos de compilación

Todo paquete tiene un `package.xml` en **formato 3** ([REP 149](https://reps.openrobotics.org/rep-0149/)), con estas etiquetas:

| Etiqueta | Significado | Quién la usa |
|---|---|---|
| `<name>`, `<version>`, `<description>`, `<maintainer>`, `<license>` | Metadatos obligatorios | colcon, el índice de paquetes |
| `<buildtool_depend>` | Herramienta de compilación (`ament_cmake`) | colcon |
| `<depend>` | Necesaria para compilar **y** para ejecutar | rosdep, colcon |
| `<build_depend>` / `<exec_depend>` | Solo para compilar / solo para ejecutar | rosdep, colcon |
| `<test_depend>` | Solo para `colcon test` | rosdep |
| `<export><build_type>` | `ament_cmake` o `ament_python` | colcon |

La forma recomendada de crear un paquete es `ros2 pkg create`, que genera la estructura y los archivos de configuración actuales de Lyrical:

```bash
cd curso_ros2/ros2_ws/src
ros2 pkg create --build-type ament_python --license Apache-2.0 --node-name my_first_node my_first_py
ros2 pkg create --build-type ament_cmake  --license Apache-2.0 --node-name my_first_node my_first_cpp
```

Salida real de la primera orden (resumida; `maintainer` sale de tu configuración de git):

```text
going to create a new package
package name: my_first_py
destination directory: .../src
package format: 3
version: 0.0.0
description: TODO: Package description
maintainer: ['Tu Nombre <tu@correo>']
licenses: ['Apache-2.0']
build type: ament_python
dependencies: []
node_name: my_first_node
creating folder ./my_first_py
creating ./my_first_py/package.xml
...
creating ./my_first_py/setup.py
creating ./my_first_py/setup.cfg
creating ./my_first_py/resource/my_first_py
creating ./my_first_py/my_first_py/py.typed
creating ./my_first_py/test/test_copyright.py
...
creating ./my_first_py/my_first_py/my_first_node.py
```

Añade `--dependencies rclpy std_msgs` (o `rclcpp ...`) para que rellene las dependencias en `package.xml` y, en C++, también en `CMakeLists.txt`.

### 2.5 colcon en la práctica

| Orden | Para qué |
|---|---|
| `colcon build --symlink-install` | Compila todo `src/`. Con `--symlink-install`, los archivos Python, launch y config se enlazan en lugar de copiarse: los cambios se ven sin recompilar |
| `colcon build --packages-select A B` | Compila **solo** A y B (sus dependencias ya deben estar compiladas) |
| `colcon build --packages-up-to A` | Compila A **y todo lo que necesita** del workspace |
| `colcon build --cmake-args -DCMAKE_BUILD_TYPE=Debug` | Pasa opciones a CMake (paquetes C++) |
| `colcon list` | Lista los paquetes que encuentra y su tipo |
| `colcon graph` | Muestra las dependencias entre los paquetes del workspace |
| `colcon test` + `colcon test-result --verbose` | Ejecuta los tests y muestra el resultado |

Salida real de `colcon list` en el workspace del curso (parte):

```text
curso_interfaces	src/curso_interfaces	(ros.ament_cmake)
m0_0_hello_py	src/m0_0_hello_py	(ros.ament_python)
m1_1_workspace_cpp	src/m1_1_workspace_cpp	(ros.ament_cmake)
m1_1_workspace_py	src/m1_1_workspace_py	(ros.ament_python)
```

colcon ignora cualquier carpeta que contenga un archivo vacío llamado `COLCON_IGNORE`. Así se excluye, por ejemplo, la carpeta del Dockerfile del ejercicio 3.

## 3. Ejemplo guiado

El ejemplo es un nodo, `workspace_info`, que **pregunta al sistema dónde está instalado cada paquete**. Escribe:

1. el *share directory* de su propio paquete (en el overlay);
2. el de `std_msgs` (en el underlay);
3. las capas de `AMENT_PREFIX_PATH`, en el orden en que se consultan.

Después termina. Las funciones que usa son las mismas que usan `ros2 run` y `ros2 launch` para encontrar ejecutables y archivos: el **índice de recursos de ament** (*ament index*).

### 3.1 Python

Código completo: [`ros2_ws/src/m1_1_workspace_py`](../../ros2_ws/src/m1_1_workspace_py/).

```text
m1_1_workspace_py/
├── package.xml
├── setup.py / setup.cfg
├── resource/m1_1_workspace_py        ← marcador para el ament index
├── m1_1_workspace_py/
│   ├── __init__.py
│   ├── py.typed
│   └── workspace_info.py             ← el nodo
└── test/                             ← linters
```

Fragmento clave de [`workspace_info.py`](../../ros2_ws/src/m1_1_workspace_py/m1_1_workspace_py/workspace_info.py):

```python
from ament_index_python.packages import get_package_share_path
from ament_index_python.packages import PackageNotFoundError
from ament_index_python.search_paths import get_search_paths

    def report(self) -> None:
        for package in ('m1_1_workspace_py', 'std_msgs'):
            try:
                share = get_package_share_path(package)      # devuelve un pathlib.Path
                logger.info(f'share de {package}: {share}')
            except PackageNotFoundError:
                logger.error(f'No encuentro el paquete {package}: ¿hiciste source?')
        layers = get_search_paths()                          # AMENT_PREFIX_PATH, en orden
        ...
```

```python
with rclpy.init(args=args):
    node = WorkspaceInfo()
    try:
        node.report()          # sin rclpy.spin(): no hay callbacks que atender
    finally:
        node.destroy_node()
```

- **`get_package_share_path`** devuelve un `pathlib.Path` a `install/<paquete>/share/<paquete>`. Es la forma correcta de localizar archivos instalados (launch, YAML, URDF) sin rutas absolutas. Existe también `get_package_share_directory`, que devuelve una cadena.
- Este nodo **no llama a `spin`**: no tiene timers ni suscripciones, así que hace su trabajo y termina.

En [`package.xml`](../../ros2_ws/src/m1_1_workspace_py/package.xml) se declaran `ament_index_python` y `rclpy` con `<depend>`, y `std_msgs` con `<exec_depend>`, porque el nodo solo la **busca al ejecutarse**, no la importa. En [`setup.py`](../../ros2_ws/src/m1_1_workspace_py/setup.py), `entry_points` crea el ejecutable `workspace_info`.

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
source /opt/ros/lyrical/setup.bash
colcon build --symlink-install --packages-select m1_1_workspace_py
source install/setup.bash
ros2 run m1_1_workspace_py workspace_info
```

Salida esperada (salida real, con el workspace completo de los módulos 1.1 y 1.2 compilado; el principio de las rutas depende de dónde tengas el curso):

```text
[INFO] [1797710269.388373361] [workspace_info]: share de m1_1_workspace_py: <ruta>/curso_ros2/ros2_ws/install/m1_1_workspace_py/share/m1_1_workspace_py
[INFO] [1797710269.388577605] [workspace_info]: share de std_msgs: /opt/ros/lyrical/share/std_msgs
[INFO] [1797710269.388680508] [workspace_info]: AMENT_PREFIX_PATH tiene 9 capas (se buscan en este orden):
[INFO] [1797710269.388777756] [workspace_info]:   1. <ruta>/curso_ros2/ros2_ws/install/m1_2_nodes_py
[INFO] [1797710269.388874670] [workspace_info]:   2. <ruta>/curso_ros2/ros2_ws/install/m1_2_nodes_cpp
...
[INFO] [1797710269.389147242] [workspace_info]:   5. <ruta>/curso_ros2/ros2_ws/install/m1_1_workspace_py
[INFO] [1797710269.389232363] [workspace_info]:   6. <ruta>/curso_ros2/ros2_ws/install/m1_1_workspace_cpp
...
[INFO] [1797710269.389488179] [workspace_info]:   9. /opt/ros/lyrical
```

Fíjate en dos cosas: cada paquete del overlay es una capa propia (instalación aislada, la opción por defecto de colcon) y `/opt/ros/lyrical` es **la última**. Por eso un paquete de tu workspace tiene prioridad sobre uno del underlay con el mismo nombre. El número de capas depende de cuántos paquetes hayas compilado.

### 3.2 C++

Código completo: [`ros2_ws/src/m1_1_workspace_cpp`](../../ros2_ws/src/m1_1_workspace_cpp/).

```text
m1_1_workspace_cpp/
├── package.xml
├── CMakeLists.txt
└── src/
    └── workspace_info.cpp
```

Fragmento clave de [`workspace_info.cpp`](../../ros2_ws/src/m1_1_workspace_cpp/src/workspace_info.cpp):

```cpp
#include "ament_index_cpp/get_package_prefix.hpp"      // declara PackageNotFoundError
#include "ament_index_cpp/get_package_share_path.hpp"
#include "ament_index_cpp/get_search_paths.hpp"

  void report()
  {
    for (const std::string package : {"m1_1_workspace_cpp", "std_msgs"}) {
      try {
        const std::filesystem::path share = ament_index_cpp::get_package_share_path(package);
        RCLCPP_INFO(this->get_logger(), "share de %s: %s", package.c_str(), share.c_str());
      } catch (const ament_index_cpp::PackageNotFoundError &) {
        RCLCPP_ERROR(this->get_logger(), "No encuentro el paquete %s: ¿hiciste source?", ...);
      }
    }
    const auto layers = ament_index_cpp::get_searcheable_paths();   // std::list<std::filesystem::path>
    ...
  }

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<WorkspaceInfo>();   // std::shared_ptr<WorkspaceInfo>
  node->report();                                  // sin rclcpp::spin()
  rclcpp::shutdown();
  return 0;
}
```

> **Nota de API (Lyrical).** La función `get_package_share_directory()` (cabecera `ament_index_cpp/get_package_share_directory.hpp`), que aparece en muchos tutoriales, está **obsoleta** en Lyrical: compila, pero da el aviso *«Use get_package_share_path(...) instead»*. La API actual es `get_package_share_path()`, que devuelve un `std::filesystem::path`. Además, la excepción `PackageNotFoundError` se declara en `get_package_prefix.hpp`, que hay que incluir para poder capturarla.

En [`CMakeLists.txt`](../../ros2_ws/src/m1_1_workspace_cpp/CMakeLists.txt):

```cmake
find_package(ament_index_cpp REQUIRED)
find_package(rclcpp REQUIRED)
add_executable(workspace_info src/workspace_info.cpp)
target_compile_features(workspace_info PUBLIC c_std_17 cxx_std_20)
target_link_libraries(workspace_info ${ament_index_cpp_TARGETS} ${rclcpp_TARGETS})
install(TARGETS workspace_info DESTINATION lib/${PROJECT_NAME})
```

`std_msgs` no aparece en CMake (no se compila contra ella), pero sí en `package.xml` como `<exec_depend>`.

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_1_workspace_cpp
source install/setup.bash
ros2 run m1_1_workspace_cpp workspace_info
```

Salida esperada (real): idéntica a la de Python, salvo el nombre del paquete propio:

```text
[INFO] [1797710269.660246707] [workspace_info]: share de m1_1_workspace_cpp: <ruta>/curso_ros2/ros2_ws/install/m1_1_workspace_cpp/share/m1_1_workspace_cpp
[INFO] [1797710269.660311028] [workspace_info]: share de std_msgs: /opt/ros/lyrical/share/std_msgs
[INFO] [1797710269.660325515] [workspace_info]: AMENT_PREFIX_PATH tiene 9 capas (se buscan en este orden):
[INFO] [1797710269.660329967] [workspace_info]:   1. <ruta>/curso_ros2/ros2_ws/install/m1_2_nodes_py
...
[INFO] [1797710269.660357099] [workspace_info]:   9. /opt/ros/lyrical
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Biblioteca del índice | `ament_index_python` | `ament_index_cpp` |
| Share directory | `get_package_share_path(pkg)` → `pathlib.Path` | `get_package_share_path(pkg)` → `std::filesystem::path` |
| Capas | `get_search_paths()` → `list[str]` | `get_searcheable_paths()` → `std::list<std::filesystem::path>` |
| Paquete no encontrado | excepción `PackageNotFoundError` | excepción `ament_index_cpp::PackageNotFoundError` (incluir `get_package_prefix.hpp`) |
| Dependencia en `package.xml` | `<depend>ament_index_python</depend>` | `<depend>ament_index_cpp</depend>` + `find_package` + `target_link_libraries` |
| Recompilar tras editar | No (`--symlink-install`) | Sí |

## 4. Inspección y depuración

```bash
# ¿Qué capas están activas y en qué orden?
echo $AMENT_PREFIX_PATH | tr ':' '\n'

# ¿Dónde está instalado un paquete? (prefijo de su capa)
ros2 pkg prefix m1_1_workspace_py
ros2 pkg prefix std_msgs

# ¿Qué ejecutables tiene un paquete?
ros2 pkg executables m1_1_workspace_cpp

# ¿Qué paquetes ve colcon y cómo dependen entre sí?
colcon list
colcon graph

# ¿Qué falló en la última compilación?
less log/latest_build/m1_1_workspace_cpp/stdout_stderr.log
```

Para comprobar que `--symlink-install` funciona en Python: cambia el texto de un `logger.info` en `workspace_info.py` y vuelve a ejecutar `ros2 run` **sin recompilar**. Verás el texto nuevo. En C++ tendrás que recompilar.

![Árbol de install/ en el explorador de VS Code](assets/1_1_install_tree.png)

`install/m1_1_workspace_py` desplegado en el explorador de VS Code. La flecha `↳` junto a un archivo indica que es un **enlace simbólico** a `build/` o a `src/`: `package.xml`, abierto a la derecha, es el de `src/` (la pestaña también lleva la flecha). En `lib/python3.14/site-packages` no hay una copia del código, sino `m1-1-workspace-py.egg-link`, que apunta a `build/m1_1_workspace_py`, y de ahí se llega a `src/`: por eso basta con guardar el `.py` para que `ros2 run` use la versión nueva. `lib/m1_1_workspace_py/workspace_info` es el ejecutable que busca `ros2 run`.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `Package 'm1_1_workspace_py' not found` | No se activó el overlay en esta terminal | `source install/setup.bash` desde `ros2_ws/` |
| Los cambios en C++ no tienen efecto | No se recompiló, o se ejecuta otra copia instalada | `colcon build --packages-select <pkg>` y comprueba con `ros2 pkg prefix <pkg>` |
| `colcon build` ejecutado desde `src/` crea `src/build`, `src/install`... | colcon trabaja en el directorio actual | Ejecuta colcon siempre desde la raíz del workspace (`ros2_ws/`) y borra las carpetas creadas por error |
| `Duplicate package names not supported` | Dos carpetas de `src/` contienen paquetes con el mismo `<name>` | Renombra uno o añade `COLCON_IGNORE` a la copia que no quieres compilar |
| `warning: 'get_package_share_directory' is deprecated: Use get_package_share_path(...) instead` | Función antigua, obsoleta en Lyrical | Usa `get_package_share_path.hpp` y `get_package_share_path()` |
| `could not find package configuration file provided by "xxx"` al compilar C++ | Dependencia no instalada o no declarada | Declárala en `package.xml` y ejecuta `rosdep install --from-paths src --ignore-src -r -y` |
| Tras borrar un paquete de `src/`, `ros2 run` aún lo encuentra | Sigue en `install/` | Borra `install/<pkg>` y `build/<pkg>`, o limpia todo con `rm -rf build install log` |
| Comportamiento extraño tras sobrescribir un paquete del underlay | Otros paquetes del underlay se compilaron contra la versión original | Sobrescribe también los paquetes que dependen de él, o no cambies su API |

## 6. Ejercicios

Las soluciones están en [soluciones/1_1_entorno_workspace.md](soluciones/1_1_entorno_workspace.md).

**Ejercicio 1: talker y listener desde la terminal.** Sin escribir código, ejecuta el `talker` de C++ y el `listener` de Python en dos terminales. Después responde: ¿en qué capa (underlay u overlay) están instalados `demo_nodes_cpp` y `demo_nodes_py`? ¿Qué ejecutables tiene cada paquete?

<details><summary>Pista</summary>

`ros2 pkg prefix <paquete>` te dice la capa, y `ros2 pkg executables <paquete>` lista sus ejecutables.

</details>

[Ver solución](soluciones/1_1_entorno_workspace.md#ejercicio-1)

**Ejercicio 2: tu primer paquete Python y C++.** Crea con `ros2 pkg create` dos paquetes, uno `ament_python` y otro `ament_cmake`, cada uno con un nodo `my_first_node` que salude una vez con el logger de ROS y termine. Compílalos solo a ellos y ejecútalos.

<details><summary>Pista</summary>

Usa `--node-name my_first_node` y `--dependencies rclpy` (o `rclcpp`). Compila con `colcon build --packages-select ...`. La plantilla genera un `main` sin ROS: tendrás que añadir `rclpy.init` / `rclcpp::init` y el nodo.

</details>

[Ver solución](soluciones/1_1_entorno_workspace.md#ejercicio-2)

**Ejercicio 3 (reto abierto): el entorno en un Dockerfile.** Escribe un `Dockerfile` que, partiendo de la imagen oficial `ros:lyrical`, copie el workspace del curso, instale sus dependencias **solo con rosdep** y lo compile, de modo que `docker run ... ros2 run m1_2_nodes_cpp graph_explorer` funcione. Mejóralo como quieras: caché de capas, imagen de desarrollo frente a imagen de ejecución, usuario no root…

<details><summary>Pista</summary>

La imagen `ros:lyrical` ya trae `rosdep` y `colcon`. Haz `apt-get update`, `rosdep update` y `rosdep install` en la **misma** instrucción `RUN`. Para no enviar `build/` e `install/` a Docker, usa `ros2_ws/src` como contexto de construcción.

</details>

[Ver solución](soluciones/1_1_entorno_workspace.md#ejercicio-3)

## 7. Resumen

- Un **workspace** tiene `src/` (lo que editas) y genera `build/`, `install/` y `log/`, que se pueden borrar sin miedo.
- Un **paquete** se define por su `package.xml` (formato 3) y su tipo de compilación: `ament_python` o `ament_cmake`. Se crea con `ros2 pkg create`.
- **colcon** compila los paquetes en orden de dependencias. Las opciones clave son `--symlink-install`, `--packages-select` y `--packages-up-to`.
- Las capas se apilan con `source`: el **overlay** (tu workspace) tiene prioridad sobre el **underlay** (`/opt/ros/lyrical`).
- `setup.bash` activa el workspace y su underlay; `local_setup.bash`, solo el workspace.
- Los nodos localizan sus archivos instalados con el **ament index** (`get_package_share_path`), nunca con rutas absolutas.
- En Lyrical, `ament_index_cpp` ofrece `get_package_share_path()` (`std::filesystem::path`); la antigua `get_package_share_directory()` está obsoleta.

## 8. Para saber más

- [Crear un workspace](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html)
- [Usar colcon para compilar paquetes](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html)
- [Crear tu primer paquete](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-Your-First-ROS2-Package.html)
- [Configurar el entorno de ROS 2](https://docs.ros.org/en/lyrical/Get-Started/Configuring-ROS2-Environment.html)
- [Gestionar dependencias con rosdep](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Rosdep.html)
- [REP 149: formato 3 de package.xml](https://reps.openrobotics.org/rep-0149/)
- [Documentación de colcon](https://colcon.readthedocs.io/en/released/)
- [Imagen oficial de ROS en Docker Hub](https://hub.docker.com/_/ros)

[⬅ Anterior](README.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_2_nodos_grafo.md)
