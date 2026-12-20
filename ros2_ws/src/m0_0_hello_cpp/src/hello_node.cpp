// Nodo mínimo de comprobación del entorno (módulo 0, versión C++).
//
// Qué hace
//   Crea un nodo llamado "hello_node" que, una vez por segundo, escribe en el
//   log un saludo con un contador. No publica ni se suscribe a nada: sirve para
//   comprobar que el entorno (ROS 2 Rolling + colcon + VS Code) compila, que
//   IntelliSense encuentra las cabeceras y que se puede depurar con gdb.
//
// Conceptos de ROS 2 que demuestra
//   - Ciclo de vida de un programa rclcpp: rclcpp::init -> crear nodo ->
//     rclcpp::spin -> rclcpp::shutdown.
//   - Clase que hereda de rclcpp::Node y uso de rclcpp::Node::SharedPtr.
//   - Timers (create_wall_timer) con un callback escrito como lambda.
//   - Logging con RCLCPP_INFO.
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   rosdep install --from-paths src --ignore-src -r -y
//   colcon build --symlink-install --packages-select m0_0_hello_cpp
//     --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON     (en una sola línea)
//   source install/setup.bash
//   ros2 run m0_0_hello_cpp hello_node
//
// Documentación oficial
//   - Crear un paquete:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-Your-First-ROS2-Package.html
//   - Depurar (gdb):
//     https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Getting-Backtraces-in-ROS-2.html
//   - API de rclcpp: https://docs.ros.org/en/rolling/p/rclcpp/

// --- Cabeceras ---------------------------------------------------------------
// <chrono> aporta los literales de tiempo (1s, 500ms...). Usarlos evita errores
// de unidades: el compilador sabe que 1s son segundos y no milisegundos.
#include <chrono>
// <memory> aporta std::make_shared y std::shared_ptr (smart pointers).
#include <memory>

// rclcpp/rclcpp.hpp es la cabecera "paraguas" de la biblioteca cliente de C++:
// incluye Node, timers, publicadores, executors, logging, etc.
#include "rclcpp/rclcpp.hpp"

// Activa los literales 1s, 500ms... dentro de este archivo.
using namespace std::chrono_literals;

// --- Definición del nodo -------------------------------------------------------
// Heredamos de rclcpp::Node para obtener toda la funcionalidad de un nodo.
class HelloNode : public rclcpp::Node
{
public:
  // El constructor llama al constructor de la clase base con el nombre del nodo.
  // Ese nombre ("hello_node") es el que aparece en `ros2 node list` y es el
  // mismo que en la versión Python, para poder compararlas.
  HelloNode()
  : Node("hello_node"), count_(0)
  {
    // --- Timer ---------------------------------------------------------------
    // create_wall_timer(periodo, callback) programa una llamada periódica medida
    // con el reloj de pared (steady). El callback lo ejecuta el executor dentro
    // de rclcpp::spin(); si nadie llama a spin, el timer nunca dispara.
    //
    // ¿Por qué una lambda y no std::bind? Las lambdas son más legibles, el
    // compilador las optimiza mejor y dan mensajes de error más claros.
    // [this] captura el puntero al propio nodo para poder usar sus miembros.
    // (La alternativa clásica sería:
    //    std::bind(&HelloNode::timer_callback, this) )
    timer_ = this->create_wall_timer(1s, [this]() {this->timer_callback();});

    RCLCPP_INFO(this->get_logger(), "hello_node arrancado: saludaré una vez por segundo.");
  }

private:
  // Callback del timer: se ejecuta una vez por segundo.
  void timer_callback()
  {
    ++count_;
    // RCLCPP_INFO es una macro de logging: escribe en la terminal y en /rosout
    // (se ve en rqt_console). Usa formato estilo printf.
    // ERROR TÍPICO: usar std::cout. No llega a /rosout, no tiene nivel de
    // severidad y no se puede filtrar.
    RCLCPP_INFO(this->get_logger(), "¡Hola, ROS 2 Rolling! Saludo número %zu", count_);
  }

  // --- Miembros ------------------------------------------------------------
  // rclcpp::TimerBase::SharedPtr es un std::shared_ptr<rclcpp::TimerBase>.
  // ERROR TÍPICO: guardar el timer en una variable local del constructor.
  // Al terminar el constructor el shared_ptr se destruye, el timer
  // desaparece y el callback no se llama nunca. Por eso es un miembro.
  rclcpp::TimerBase::SharedPtr timer_;
  size_t count_;
};

// --- Punto de entrada ----------------------------------------------------------
int main(int argc, char ** argv)
{
  // rclcpp::init inicializa el contexto global de ROS 2: procesa argumentos
  // como --ros-args y arranca el middleware. Debe ir antes de crear nodos.
  rclcpp::init(argc, argv);

  // std::make_shared crea el nodo en memoria dinámica y devuelve un
  // std::shared_ptr<HelloNode>. rclcpp trabaja con shared_ptr porque el nodo lo
  // comparten varios dueños (nuestro main, el executor...) y debe destruirse
  // solo cuando el último deja de usarlo. rclcpp::Node::SharedPtr es
  // precisamente un alias de std::shared_ptr<rclcpp::Node>.
  // ERROR TÍPICO: crear el nodo en la pila (HelloNode node;). Muchas APIs
  // de rclcpp llaman internamente a shared_from_this() y fallarían.
  rclcpp::Node::SharedPtr node = std::make_shared<HelloNode>();

  // rclcpp::spin bloquea y ejecuta callbacks hasta que se pulsa Ctrl+C
  // (rclcpp instala un manejador de SIGINT que apaga el contexto).
  rclcpp::spin(node);

  // Apaga el contexto y libera los recursos del middleware.
  rclcpp::shutdown();
  return 0;
}
