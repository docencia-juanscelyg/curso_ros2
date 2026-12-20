#!/usr/bin/env python3
"""Muestra en directo, lado a lado, la salida de dos procesos (sus logs).

Uso: term_view.py <idfile> <segundos> "<prompt1>" <log1> "<prompt2>" <log2>
Sustituye a dos ventanas de terminal, porque el equipo no tiene emulador de
terminal X11. Tras <segundos> escribe el id X11 de la ventana en <idfile>.
"""
import sys

from python_qt_binding.QtCore import QTimer
from python_qt_binding.QtGui import QFont
from python_qt_binding.QtWidgets import (QApplication, QHBoxLayout, QLabel,
                                         QPlainTextEdit, QVBoxLayout, QWidget)

idfile, secs = sys.argv[1], float(sys.argv[2])
panes = list(zip(sys.argv[3::2], sys.argv[4::2]))
app = QApplication(sys.argv[:1])
win = QWidget()
win.setWindowTitle('Terminal')
win.setStyleSheet('background:#300a24; color:#ffffff;')
row = QHBoxLayout(win)
font = QFont('Ubuntu Mono')
font.setStyleHint(QFont.StyleHint.Monospace)
font.setPointSize(11)
views = []
for prompt, log in panes:
    col = QVBoxLayout()
    label = QLabel(f'  Terminal {len(views) + 1}: {prompt.split()[3]}')
    label.setStyleSheet('background:#2c2c2c; color:#dddddd; padding:4px;')
    text = QPlainTextEdit()
    text.setReadOnly(True)
    text.setFont(font)
    text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    text.setStyleSheet('border:none;')
    col.addWidget(label)
    col.addWidget(text)
    row.addLayout(col)
    views.append((prompt, log, text))
win.resize(1250, 330)
win.show()


def refresh():
    for prompt, log, text in views:
        try:
            body = open(log).read()
        except OSError:
            body = ''
        lines = [ln for ln in body.splitlines() if 'rmem_max' not in ln]
        text.setPlainText(f'$ {prompt}\n' + '\n'.join(lines))


def finish():
    with open(idfile, 'w') as f:
        f.write(hex(int(win.winId())))


timer = QTimer()
timer.timeout.connect(refresh)
timer.start(200)
QTimer.singleShot(int(secs * 1000), finish)
sys.exit(app.exec())
