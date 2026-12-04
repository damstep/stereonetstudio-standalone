# -*- coding: utf-8 -*-
"""StereonetStudio standalone - entry point.

Run with:  python StereonetStudio.py [data.csv]
"""

import os
import sys

os.environ.setdefault('QT_API', 'pyqt6')

import matplotlib
matplotlib.use('QtAgg')

from PyQt6.QtWidgets import QApplication

from stereonet_studio.i18n_runtime import load_translator
from stereonet_studio.main_window import MainWindow, PKG_DIR, APP_NAME


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setStyle('Fusion')
    load_translator(PKG_DIR, app)
    win = MainWindow()
    win.show()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        win.open_csv(sys.argv[1])
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
