#!/usr/bin/env python3
"""Arranca un plugin de rqt en modo standalone y lo prepara para una captura.

Uso: rqt_driver.py <escenario> <idfile> [opciones k=v ...] -- [argumentos del plugin]

Intercepta QApplication.exec para programar, ya dentro del bucle de eventos,
las acciones del escenario (marcar casillas, elegir un servicio, seleccionar un
nodo...). Al terminar escribe en <idfile> el id X11 de la ventana principal para
que el script de captura haga `import -window`.
"""
import importlib
import sys

from python_qt_binding.QtCore import QTimer
from python_qt_binding.QtWidgets import QApplication, QMainWindow, QTreeWidgetItemIterator

scenario, idfile = sys.argv[1], sys.argv[2]
rest = sys.argv[3:]
sep = rest.index('--') if '--' in rest else len(rest)
opts = dict(kv.split('=', 1) for kv in rest[:sep])
plugin_args = rest[sep + 1:]
WAIT = float(opts.get('wait', '6'))
W, H = (int(v) for v in opts.get('size', '1100x700').split('x'))

MAINS = {
    'graph': 'rqt_graph.main',
    'plot': 'rqt_plot.main',
    'service': 'rqt_service_caller.main',
    'reconfigure': 'rqt_reconfigure.__main__',
    'console': 'rqt_console.main',
    'controller': 'rqt_controller_manager.main',
}


def main_window():
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QMainWindow) and w.isVisible():
            return w
    return None


def child(name):
    return main_window().findChild(object, name)


def b(key, default):
    return opts.get(key, default) in ('1', 'true', 'True')


def setup_graph():
    child('graph_type_combo_box').setCurrentIndex(int(opts.get('type', '2')))
    child('quiet_check_box').setChecked(b('hide_debug', '1'))
    child('actionlib_check_box').setChecked(b('group_actions', '1'))
    child('dead_sinks_check_box').setChecked(b('dead_sinks', '0'))
    child('leaf_topics_check_box').setChecked(b('leaf_topics', '0'))
    if 'ns_cluster' in opts:
        child('namespace_cluster_spin_box').setValue(int(opts['ns_cluster']))
    # Casillas «Hide: tf» y «Hide: Params» y filtros de nodos y topics (fase 3).
    # rqt guarda la configuración entre ejecuciones: se fija siempre, con los
    # valores por defecto de rqt_graph si el escenario no dice otra cosa.
    child('hide_tf_nodes_check_box').setChecked(b('hide_tf', '1'))
    child('hide_dynamic_reconfigure_check_box').setChecked(b('hide_params', '1'))
    child('filter_line_edit').setText(opts.get('node_filter', '/'))
    child('topic_filter_line_edit').setText(opts.get('topic_filter', '/'))
    child('refresh_graph_push_button').click()


def fit_graph():
    child('fit_in_view_push_button').click()


def setup_service():
    combo = child('service_combo_box')
    child('refresh_services_button').click()
    combo.setCurrentIndex(combo.findText(opts['service']))
    tree = child('request_tree_widget')
    it = QTreeWidgetItemIterator(tree)
    while it.value():
        item = it.value()
        field = item.text(0).rsplit('/', 1)[-1]
        if field in opts.get('fields', ''):
            value = dict(kv.split(':', 1) for kv in opts['fields'].split(','))[field]
            item.setText(2, value)
        it += 1


def call_service():
    child('call_service_button').click()
    for name in ('request_tree_widget', 'response_tree_widget'):
        tree = child(name)
        for i in range(tree.columnCount()):
            tree.resizeColumnToContents(i)


def setup_reconfigure():
    from rqt_reconfigure.node_selector_widget import NodeSelectorWidget
    sel = main_window().findChildren(NodeSelectorWidget)[0]
    # Despliega el árbol de nodos y selecciona el pedido.
    sel._node_selector_view.expandAll()
    sel.node_selected(opts['node'], scroll_to=True)


def setup_plot():
    from rqt_plot.data_plot import DataPlot
    for dp in main_window().findChildren(DataPlot):
        dp.set_xlim([0.0, float(opts.get('xwidth', '25'))])
        # rqt guarda los límites del eje Y de la gráfica anterior: sin esto, una
        # señal entre 0 y 2 se dibuja con el eje de -2 a 10 de otra captura.
        dp.set_autoscale(y=DataPlot.SCALE_ALL)


def setup_console():
    from python_qt_binding.QtWidgets import QSplitter
    for sp in main_window().findChildren(QSplitter):
        n = sp.count()
        if n >= 2:
            sp.setSizes([1000] + [110] * (n - 1))


def setup_controller(tries=40):
    """Elige el primer controller_manager del desplegable (el plugin no lo hace solo)."""
    combo = child('cm_combo')
    if combo.count() == 0 and tries > 0:
        QTimer.singleShot(500, lambda: setup_controller(tries - 1))
        return
    combo.setCurrentIndex(0)


STEPS = {
    'graph': [(WAIT, setup_graph), (WAIT + 3, fit_graph)],
    'plot': [(2, setup_plot)],
    'service': [(WAIT, setup_service), (WAIT + 2, call_service)],
    'reconfigure': [(WAIT, setup_reconfigure)],
    'console': [(2, setup_console)],
    'image': [(2, lambda: None)],
    'controller': [(2, setup_controller)],
}


def finish():
    win = main_window()
    with open(idfile, 'w') as f:
        f.write(hex(int(win.winId())))


def schedule(app):
    win = main_window()
    if win is None:
        QTimer.singleShot(300, lambda: schedule(app))
        return
    win.resize(W, H)
    last = 0.0
    for delay, fn in STEPS[scenario]:
        QTimer.singleShot(int(delay * 1000), fn)
        last = max(last, delay)
    QTimer.singleShot(int((last + float(opts.get('settle', '4'))) * 1000), finish)


_orig_exec = QApplication.exec


def _exec(self):
    QTimer.singleShot(500, lambda: schedule(self))
    return _orig_exec()


QApplication.exec = _exec
if scenario == 'image':
    # rqt_image_view es un plugin C++: se arranca como su script de lanzamiento.
    from rqt_gui.main import Main

    def _topic_arg(parser):
        parser.add_argument_group('rqt_image_view').add_argument('topic', nargs='?')

    sys.exit(Main().main(['rqt_image_view'] + plugin_args,
                         standalone='rqt_image_view/ImageView',
                         plugin_argument_provider=_topic_arg))
sys.argv = [MAINS[scenario].split('.')[0]] + plugin_args
importlib.import_module(MAINS[scenario]).main()
