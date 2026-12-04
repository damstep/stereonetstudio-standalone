# -*- coding: utf-8 -*-
"""
StereonetStudio standalone - main_window.py

Finestra principale: pannello stereogramma al centro e finestra mappa
agganciabile (o flottante, es. su un secondo monitor).
"""

import os

from PyQt6.QtCore import Qt, QSettings, QCoreApplication
from PyQt6.QtGui import QIcon, QAction, QKeySequence
from PyQt6.QtWidgets import QMainWindow, QDockWidget, QMessageBox

from . import i18n_labels as trc
from .stereonet_dock import StereonetPanel
from .map_panel import MapPanel

APP_NAME = 'StereonetStudio'
APP_VERSION = '1.2.1-standalone'
PKG_DIR = os.path.dirname(os.path.abspath(__file__))


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        icon_path = os.path.join(PKG_DIR, 'icon.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.panel = StereonetPanel()
        self.setCentralWidget(self.panel)

        self.map = MapPanel()
        self.map_dock = QDockWidget(self.tr('Map'), self)
        self.map_dock.setObjectName('MapDock')
        self.map_dock.setWidget(self.map)
        self.map_dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable
                                  | QDockWidget.DockWidgetFeature.DockWidgetFloatable
                                  | QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.map_dock)

        # ---- collegamenti dati: CSV -> mappa (filtri/selezione) -> stereogramma ----
        self.panel.dataset_loaded.connect(self.map.set_records)
        self.map.rows_changed.connect(self.panel.apply_rows)
        self.panel.data_cleared.connect(self.map.clear)
        self.map.orientation = self._orientation
        self.map.is_lineation = self._is_lineation
        tab = self.panel.stereonet_tab
        tab.cmb_format.currentIndexChanged.connect(lambda *_: self.map.refresh())
        tab.chk_use_declination.toggled.connect(lambda *_: self.map.refresh())
        tab.spn_declination.valueChanged.connect(lambda *_: self.map.refresh())

        self._build_menus()
        self._restore_layout()

    # ------------------------------------------------------------------
    def _orientation(self, v1, v2):
        from . import stereonet_math as sm
        tab = self.panel.stereonet_tab
        dd, dip = sm.to_internal_dipdir_dip(v1, v2, trc.combo_value(tab.cmb_format))
        if tab.chk_use_declination.isChecked():
            dd = sm.wrap360(dd + tab.spn_declination.value())
        return dd, dip

    def _is_lineation(self):
        return trc.combo_value(self.panel.stereonet_tab.cmb_format) == 'Trend / Plunge'

    # ------------------------------------------------------------------
    def _build_menus(self):
        mb = self.menuBar()
        m_file = mb.addMenu(self.tr('&File'))
        a = QAction(self.tr('&Open CSV...'), self)
        a.setShortcut(QKeySequence.StandardKey.Open)
        a.triggered.connect(self.open_csv)
        m_file.addAction(a)
        a = QAction(self.tr('&Generate / reload'), self)
        a.setShortcut('F5')
        a.triggered.connect(self.panel.on_generate)
        m_file.addAction(a)
        m_file.addSeparator()
        a = QAction(self.tr('Export stereonet &image...'), self)
        a.triggered.connect(self.panel.export_image)
        m_file.addAction(a)
        a = QAction(self.tr('Export &picks CSV...'), self)
        a.triggered.connect(self.panel._export_picks_csv)
        m_file.addAction(a)
        m_file.addSeparator()
        a = QAction(self.tr('E&xit'), self)
        a.setShortcut(QKeySequence.StandardKey.Quit)
        a.triggered.connect(self.close)
        m_file.addAction(a)

        m_view = mb.addMenu(self.tr('&View'))
        act_map = self.map_dock.toggleViewAction()
        act_map.setText(self.tr('&Map window'))
        act_map.setShortcut('Ctrl+M')
        m_view.addAction(act_map)
        a = QAction(self.tr('Zoom map to data'), self)
        a.triggered.connect(self.map.zoom_to_data)
        m_view.addAction(a)

        m_help = mb.addMenu(self.tr('&Help'))
        a = QAction(self.tr('&About StereonetStudio'), self)
        a.triggered.connect(self._about)
        m_help.addAction(a)

    def open_csv(self, path=None):
        tab = self.panel.stereonet_tab
        if tab._browse_csv(path or None):
            # se le colonne Dip / Dip direction sono state riconosciute, carica subito
            if tab.cmb_csv_dip.currentData() and tab.cmb_csv_dipdir.currentData():
                self.panel.on_generate()

    def _about(self):
        QMessageBox.about(self, self.tr('About StereonetStudio'), self.tr(
            '<b>StereonetStudio</b> {v}<br><br>'
            'Standalone version of the StereonetStudio QGIS plugin by drFaustino '
            '(github.com/drFaustino/StereonetStudio), with fold analysis tools and a '
            'map window.<br><br>'
            'Free software under the GNU General Public License v3.<br>'
            'Built with PyQt6, matplotlib and NumPy.').format(v=APP_VERSION))

    # ------------------------------------------------------------------
    def _restore_layout(self):
        st = QSettings(APP_NAME, APP_NAME)
        geo = st.value('geometry')
        state = st.value('windowState')
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            self.resize(1700, 950)
        if state is not None:
            self.restoreState(state)
        else:
            self.resizeDocks([self.map_dock], [620], Qt.Orientation.Horizontal)

    def closeEvent(self, event):
        st = QSettings(APP_NAME, APP_NAME)
        st.setValue('geometry', self.saveGeometry())
        st.setValue('windowState', self.saveState())
        super().closeEvent(event)
