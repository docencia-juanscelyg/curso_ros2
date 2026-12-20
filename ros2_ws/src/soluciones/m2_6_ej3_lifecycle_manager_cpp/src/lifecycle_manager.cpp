// Gestor de ciclo de vida propio (solución del reto, ejercicio 3 del módulo 2.6, C++).
//
// Qué hace
//   lifecycle_manager lleva a active, en orden, una lista de nodos lifecycle:
//   1. Espera a que cada nodo ofrezca su servicio <nodo>/change_state.
//   2. Configura TODOS los nodos, en el orden de la lista.
//   3. Activa TODOS los nodos, en el mismo orden.
//   Si una transición falla o no responde a tiempo, se detiene y lo dice.
//   Parámetros: node_names (["front_lidar", "rear_lidar"]) y service_timeout (10.0 s).
//
// Conceptos de ROS 2 que demuestra
//   - Servicios lifecycle_msgs/srv/ChangeState y GetState de cada nodo gestionado.
//   - Orquestación ordenada de varios nodos desde código.
//   - rclcpp::spin_until_future_complete desde main (fuera de callbacks: sin
//     interbloqueo, ver módulo 2.5).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-up-to m2_6_ej3_lifecycle_manager_cpp
//   ros2 launch m2_6_ej3_lifecycle_manager_cpp two_lidars.launch.py
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html
//   https://design.ros2.org/articles/node_lifecycle.html

#include <chrono>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "lifecycle_msgs/msg/transition.hpp"
#include "lifecycle_msgs/srv/change_state.hpp"
#include "lifecycle_msgs/srv/get_state.hpp"
#include "rclcpp/rclcpp.hpp"

using ChangeState = lifecycle_msgs::srv::ChangeState;
using GetState = lifecycle_msgs::srv::GetState;
using Transition = lifecycle_msgs::msg::Transition;

class LifecycleManager : public rclcpp::Node
{
public:
  LifecycleManager()
  : Node("lifecycle_manager")
  {
    node_names_ = declare_parameter<std::vector<std::string>>(
      "node_names", {"front_lidar", "rear_lidar"});
    timeout_ = std::chrono::duration<double>(declare_parameter<double>("service_timeout", 10.0));

    // Un cliente de change_state y otro de get_state por nodo gestionado:
    // /front_lidar/change_state, /front_lidar/get_state...
    for (const auto & name : node_names_) {
      const std::string base = "/" + name.substr(name.find_first_not_of('/'));
      change_clients_[name] = create_client<ChangeState>(base + "/change_state");
      get_clients_[name] = create_client<GetState>(base + "/get_state");
    }
  }

  // Espera a los nodos, los configura todos y luego los activa todos.
  bool startup()
  {
    for (const auto & name : node_names_) {
      // ERROR TÍPICO: llamar al servicio sin esperar a que exista. Si el nodo
      // aún está arrancando, la petición no llega a nadie.
      if (!change_clients_[name]->wait_for_service(timeout_)) {
        RCLCPP_ERROR(get_logger(), "%s: no ofrece change_state; ¿está lanzado?", name.c_str());
        return false;
      }
    }
    std::string list;
    for (const auto & name : node_names_) {
      list += (list.empty() ? "" : ", ") + name;
    }
    RCLCPP_INFO(get_logger(), "Nodos encontrados: %s", list.c_str());

    // Primero se configuran todos y después se activan todos: ningún nodo
    // empieza a publicar mientras otro aún no está listo.
    const std::vector<std::pair<uint8_t, std::string>> steps = {
      {Transition::TRANSITION_CONFIGURE, "configure"},
      {Transition::TRANSITION_ACTIVATE, "activate"}};
    for (const auto & [transition_id, label] : steps) {
      for (const auto & name : node_names_) {
        if (!change_state(name, transition_id, label)) {
          RCLCPP_ERROR(get_logger(), "Arranque abortado");
          return false;
        }
      }
    }
    RCLCPP_INFO(get_logger(), "Todos los nodos están activos");
    return true;
  }

private:
  // Llama a un servicio y espera la respuesta como mucho timeout_.
  // Plantilla: sirve igual para ChangeState que para GetState.
  template<typename ServiceT>
  typename ServiceT::Response::SharedPtr call(
    const typename rclcpp::Client<ServiceT>::SharedPtr & client,
    typename ServiceT::Request::SharedPtr request)
  {
    auto future = client->async_send_request(request);
    // spin_until_future_complete hace girar ESTE nodo hasta que llega la
    // respuesta. Se llama desde main (vía startup), no desde un callback.
    // shared_from_this(): la función necesita un shared_ptr al nodo.
    if (rclcpp::spin_until_future_complete(shared_from_this(), future, timeout_) !=
      rclcpp::FutureReturnCode::SUCCESS)
    {
      client->remove_pending_request(future);
      return nullptr;
    }
    return future.get();
  }

  std::string get_state(const std::string & name)
  {
    auto response = call<GetState>(get_clients_[name], std::make_shared<GetState::Request>());
    return response ? response->current_state.label : "?";
  }

  bool change_state(const std::string & name, uint8_t transition_id, const std::string & label)
  {
    auto request = std::make_shared<ChangeState::Request>();
    request->transition.id = transition_id;
    auto response = call<ChangeState>(change_clients_[name], request);
    if (!response) {
      RCLCPP_ERROR(get_logger(), "%s: sin respuesta a \"%s\"", name.c_str(), label.c_str());
      return false;
    }
    if (!response->success) {
      // success=false: la transición no existe desde el estado actual o el
      // callback del nodo devolvió FAILURE.
      RCLCPP_ERROR(
        get_logger(), "%s: \"%s\" ha fallado; el nodo sigue en %s",
        name.c_str(), label.c_str(), get_state(name).c_str());
      return false;
    }
    RCLCPP_INFO(
      get_logger(), "%s: %s -> %s", name.c_str(), label.c_str(), get_state(name).c_str());
    return true;
  }

  std::vector<std::string> node_names_;
  std::chrono::duration<double> timeout_{10.0};
  std::map<std::string, rclcpp::Client<ChangeState>::SharedPtr> change_clients_;
  std::map<std::string, rclcpp::Client<GetState>::SharedPtr> get_clients_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // startup() usa shared_from_this(): el nodo TIENE que crearse con make_shared.
  // ERROR TÍPICO: crear el nodo en la pila (LifecycleManager node;) y llamar
  // a shared_from_this() -> excepción std::bad_weak_ptr.
  auto node = std::make_shared<LifecycleManager>();
  node->startup();
  rclcpp::shutdown();
  return 0;
}
