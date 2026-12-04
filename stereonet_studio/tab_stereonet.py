
# -*- coding: utf-8 -*-
"""
StereonetStudio - tab_stereonet.py

Scheda principale "Stereonet": Input Data (file CSV/TXT o layer vettoriale
con selezione campi), Stereonet Options, Plot Options, Kinematic Analysis
e pulsanti Generate / Clear / Export PNG - come da interfaccia di riferimento.
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QComboBox,
    QCheckBox, QLabel, QLineEdit, QPushButton, QDoubleSpinBox, QScrollArea,
    QStackedWidget, QFileDialog, QMessageBox, QFrame
)


from . import settings as cfg
from . import data_io
from . import icons
from . import i18n_labels as trc
from .widgets_common import ColorButton, HintLabel


class StereonetTab(QWidget):

    generate_requested = pyqtSignal()
    clear_requested = pyqtSignal()
    export_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(8, 8, 8, 4)
        lay.setSpacing(10)

        lay.addWidget(self._build_input_data_group())
        lay.addWidget(self._build_stereonet_options_group())
        lay.addWidget(self._build_plot_options_group())
        lay.addWidget(self._build_kinematic_group())
        lay.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        outer.addWidget(self._build_action_bar())

    # ------------------------------------------------------------------
    # Input Data
    # ------------------------------------------------------------------
    def _build_input_data_group(self):
        grp = QGroupBox(self.tr('Input Data (CSV)'))
        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        row = QHBoxLayout()
        self.txt_csv_path = QLineEdit()
        self.txt_csv_path.setReadOnly(True)
        self.txt_csv_path.setPlaceholderText(self.tr('No file selected...'))
        self.btn_browse_csv = QPushButton(icons.icon_folder(), self.tr(' Browse...'))
        self.btn_browse_csv.clicked.connect(lambda: self._browse_csv())
        row.addWidget(self.txt_csv_path, 1)
        row.addWidget(self.btn_browse_csv)
        form.addRow(self.tr('File:'), row)

        self.cmb_csv_dip = QComboBox()
        self.cmb_csv_dipdir = QComboBox()
        self.cmb_csv_set = QComboBox()
        self.cmb_csv_type = QComboBox()
        self.cmb_csv_x = QComboBox()
        self.cmb_csv_y = QComboBox()
        form.addRow(self.tr('Dip (value 1):'), self.cmb_csv_dip)
        form.addRow(self.tr('Dip direction (value 2):'), self.cmb_csv_dipdir)
        form.addRow(self.tr('Structure type:'), self.cmb_csv_type)
        form.addRow(self.tr('Set / Group:'), self.cmb_csv_set)
        xy = QHBoxLayout()
        xy.addWidget(QLabel('X')); xy.addWidget(self.cmb_csv_x, 1)
        xy.addWidget(QLabel('Y')); xy.addWidget(self.cmb_csv_y, 1)
        form.addRow(self.tr('Map coordinates:'), xy)

        decl_row = QHBoxLayout()
        self.chk_use_declination = QCheckBox(self.tr('Use Declination'))
        self.spn_declination = QDoubleSpinBox()
        self.spn_declination.setRange(-180.0, 180.0)
        self.spn_declination.setDecimals(1)
        self.spn_declination.setSuffix(' °')
        decl_row.addWidget(self.chk_use_declination)
        decl_row.addWidget(self.spn_declination)
        decl_row.addStretch()
        form.addRow(self.tr('Declination:'), decl_row)
        self.chk_use_declination.toggled.connect(self.spn_declination.setEnabled)
        self.spn_declination.setEnabled(False)

        self.lbl_source_hint = HintLabel(self.tr(
            'Columns are guessed from their names; check them, then press Generate. '
            'If Set / Group is empty the structure type is used as the set. '
            'The value format is set by "Global Orientation Format" in Plot Options.'))
        form.addRow(self.lbl_source_hint)
        return grp

    def _browse_csv(self, path=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(
                self, self.tr('Open data file'), '',
                self.tr('CSV/TXT (*.csv *.txt);;All files (*.*)'))
        if not path:
            return False
        try:
            header, _delim, _has_header = data_io.read_header(path)
        except Exception as exc:
            QMessageBox.warning(self, self.tr('Error'),
                                self.tr('Could not read the file:') + '\n{}'.format(exc))
            return False

        self.txt_csv_path.setText(path)
        guess = data_io.guess_columns(header)
        combos = [(self.cmb_csv_dip, 'dip', False), (self.cmb_csv_dipdir, 'dipdir', False),
                  (self.cmb_csv_type, 'type', True), (self.cmb_csv_set, 'set', True),
                  (self.cmb_csv_x, 'x', True), (self.cmb_csv_y, 'y', True)]
        for combo, role, optional in combos:
            combo.clear()
            if optional:
                combo.addItem(self.tr('-- none --'), '')
            for name in header:
                combo.addItem(name, name)
            if guess.get(role):
                combo.setCurrentIndex(combo.findData(guess[role]))
        if not guess.get('dip') and len(header) > 0:
            self.cmb_csv_dip.setCurrentIndex(0)
        if not guess.get('dipdir') and len(header) > 1:
            self.cmb_csv_dipdir.setCurrentIndex(1)
        return True

    def load_dataset(self):
        """Legge il CSV con le colonne scelte. Ritorna (records, messaggio)."""
        path = self.txt_csv_path.text().strip()
        if not path:
            return [], self.tr('No file selected.')
        try:
            records, skipped = data_io.read_csv_dataset(
                path, self.cmb_csv_dip.currentData(), self.cmb_csv_dipdir.currentData(),
                self.cmb_csv_set.currentData() or None, self.cmb_csv_type.currentData() or None,
                self.cmb_csv_x.currentData() or None, self.cmb_csv_y.currentData() or None)
        except Exception as exc:
            return [], self.tr('Error reading file: {}').format(exc)
        name = path.replace('\\', '/').split('/')[-1]
        msg = self.tr('{} measurements read from {}.').format(len(records), name)
        if skipped:
            msg += self.tr(' {} rows skipped (no valid dip/dip direction).').format(skipped)
        return records, msg

    # ------------------------------------------------------------------
    # Stereonet Options
    # ------------------------------------------------------------------
    def _build_stereonet_options_group(self):
        grp = QGroupBox(self.tr('Stereonet Options'))
        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.cmb_overlay = QComboBox()
        trc.populate_combo(self.cmb_overlay, self.tr, cfg.OVERLAY_TYPES)
        form.addRow(self.tr('Stereonet Overlay:'), self.cmb_overlay)

        self.cmb_projection = QComboBox()
        trc.populate_combo(self.cmb_projection, self.tr, cfg.PROJECTION_TYPES)
        form.addRow(self.tr('Projection:'), self.cmb_projection)

        self.cmb_hemisphere = QComboBox()
        trc.populate_combo(self.cmb_hemisphere, self.tr, cfg.HEMISPHERE_TYPES)
        form.addRow(self.tr('Hemisphere:'), self.cmb_hemisphere)

        self.cmb_labels = QComboBox()
        trc.populate_combo(self.cmb_labels, self.tr, cfg.LABEL_MODES)
        form.addRow(self.tr('Labels:'), self.cmb_labels)

        chk_row = QHBoxLayout()
        self.chk_ext_ticks = QCheckBox(self.tr('Exterior Ticks'))
        self.chk_center_cross = QCheckBox(self.tr('Center Cross'))
        chk_row.addWidget(self.chk_ext_ticks)
        chk_row.addWidget(self.chk_center_cross)
        chk_row.addStretch()
        form.addRow(chk_row)

        self.cmb_tick_spacing = QComboBox()
        self.cmb_tick_spacing.addItems(
            ['{}°'.format(t) for t in cfg.TICK_SPACINGS]
        )
        form.addRow(self.tr('Tick Spacing:'), self.cmb_tick_spacing)

        self.cmb_outer_width = QComboBox()
        self.cmb_outer_width.addItems([str(w) for w in cfg.OUTER_GRID_WIDTHS])
        form.addRow(self.tr('Outer Grid Width:'), self.cmb_outer_width)

        self.cmb_overlay_width = QComboBox()
        self.cmb_overlay_width.addItems([str(w) for w in cfg.OVERLAY_WIDTHS])
        form.addRow(self.tr('Overlay Width:'), self.cmb_overlay_width)

        color_row = QHBoxLayout()
        self.btn_bg = ColorButton('#ffffff')
        self.btn_grid = ColorButton('#1a1a1a')

        for lbl, btn in (
            (self.tr('Background'), self.btn_bg),
            (self.tr('Grid Outer'), self.btn_grid)
        ):
            box = QVBoxLayout()
            cap = QLabel(lbl)
            cap.setStyleSheet(
                'font-weight: normal; font-size: 8pt; color:#7f8c8d;'
            )
            box.addWidget(cap, 0, Qt.AlignmentFlag.AlignHCenter)
            box.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
            color_row.addLayout(box)

        color_row.addStretch()
        form.addRow(self.tr('Colors:'), color_row)

        return grp

    # ------------------------------------------------------------------
    # Plot Options
    # ------------------------------------------------------------------
    def _build_plot_options_group(self):
        grp = QGroupBox(self.tr('Plot Options'))
        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        chk_row = QHBoxLayout()
        self.chk_pole = QCheckBox(self.tr('Poli'))
        self.chk_planes = QCheckBox(self.tr('Piani'))
        self.chk_global_mean = QCheckBox(self.tr('Global Mean'))
        self.chk_best_fit = QCheckBox(self.tr('Global Best Fit'))
        chk_row.addWidget(self.chk_pole)
        chk_row.addWidget(self.chk_planes)
        chk_row.addWidget(self.chk_global_mean)
        chk_row.addWidget(self.chk_best_fit)
        chk_row.addStretch()
        form.addRow(chk_row)

        plot_color_row = QHBoxLayout()
        self.btn_pole = ColorButton('#1f6fb2')
        self.btn_plane = ColorButton('#4a4a4a')
        self.btn_mean = ColorButton('#1b5e20')
        self.btn_best_fit = ColorButton('#0000ff')

        for lbl, btn in (
            (self.tr('Poli'), self.btn_pole),
            (self.tr('Piani'), self.btn_plane),
            (self.tr('Global Mean'), self.btn_mean),
            (self.tr('Global Best Fit'), self.btn_best_fit)
        ):
            box = QVBoxLayout()
            cap = QLabel(lbl)
            cap.setStyleSheet(
                'font-weight: normal; font-size: 8pt; color:#7f8c8d;'
            )
            box.addWidget(cap, 0, Qt.AlignmentFlag.AlignHCenter)
            box.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
            plot_color_row.addLayout(box)

        plot_color_row.addStretch()
        form.addRow(self.tr('Colors:'), plot_color_row)

        contour_row = QHBoxLayout()
        self.cmb_contours = QComboBox()
        trc.populate_combo(
            self.cmb_contours, self.tr, cfg.CONTOUR_MODES
        )
        self.cmb_contour_style = QComboBox()
        trc.populate_combo(
            self.cmb_contour_style, self.tr, cfg.CONTOUR_STYLES
        )
        contour_row.addWidget(self.cmb_contours, 1)
        contour_row.addWidget(QLabel(self.tr('Contour Style:')))
        contour_row.addWidget(self.cmb_contour_style)
        form.addRow(self.tr('Contours:'), contour_row)

        self.txt_contour_col = QLineEdit()
        self.txt_contour_col.setPlaceholderText(
            self.tr('Nome Set/Colonna da contornare (solo se "Colonna dati")')
        )
        form.addRow(self.tr('Contour Column:'), self.txt_contour_col)

        self.cmb_format = QComboBox()
        trc.populate_combo(
            self.cmb_format, self.tr, cfg.ORIENTATION_FORMATS
        )
        form.addRow(
            self.tr('Global Orientation Format:'), self.cmb_format
        )

        rosette_row = QHBoxLayout()
        self.chk_rosette = QCheckBox(self.tr('Rosette Plot'))
        rosette_row.addWidget(self.chk_rosette)
        rosette_row.addStretch()
        form.addRow(rosette_row)

        # --------------------------------------------------------------
        # Dimensione testo
        #
        # Ogni controllo viene disposto su una riga separata.
        # L'etichetta "Dimensione Testo:" rimane nella colonna sinistra
        # del QFormLayout, mentre i tre controlli sono nella colonna destra.
        # --------------------------------------------------------------
        font_container = QWidget()

        font_form = QFormLayout(font_container)
        font_form.setContentsMargins(0, 0, 0, 0)
        font_form.setHorizontalSpacing(8)
        font_form.setVerticalSpacing(4)
        font_form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.spn_font_title = QDoubleSpinBox()
        self.spn_font_title.setRange(6.0, 24.0)
        self.spn_font_title.setDecimals(1)
        self.spn_font_title.setSuffix(' pt')

        self.spn_font_label = QDoubleSpinBox()
        self.spn_font_label.setRange(6.0, 24.0)
        self.spn_font_label.setDecimals(1)
        self.spn_font_label.setSuffix(' pt')

        self.spn_font_elements = QDoubleSpinBox()
        self.spn_font_elements.setRange(5.0, 20.0)
        self.spn_font_elements.setDecimals(1)
        self.spn_font_elements.setSuffix(' pt')

        font_form.addRow(
            self.tr('Titolo:'),
            self.spn_font_title
        )

        font_form.addRow(
            self.tr('Legenda / Densità:'),
            self.spn_font_label
        )

        font_form.addRow(
            self.tr('Elementi / Valori:'),
            self.spn_font_elements
        )

        form.addRow(
            self.tr('Dimensione Testo:'),
            font_container
        )

        return grp

    # ------------------------------------------------------------------
    # Kinematic Analysis
    # ------------------------------------------------------------------
    def _build_kinematic_group(self):
        grp = QGroupBox(self.tr('Kinematic Analysis'))
        grp.setCheckable(True)
        self.grp_kinematic = grp

        form = QFormLayout(grp)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.cmb_kin_mode = QComboBox()
        trc.populate_combo(
            self.cmb_kin_mode, self.tr, cfg.KINEMATIC_MODES
        )
        form.addRow(self.tr('Type:'), self.cmb_kin_mode)

        # Ogni parametro geometrico è ora disposto su una riga separata.
        self.spn_slope_dip = QDoubleSpinBox()
        self.spn_slope_dip.setRange(0.0, 90.0)
        self.spn_slope_dip.setSuffix(' °')
        form.addRow(self.tr('Slope Dip:'), self.spn_slope_dip)

        self.spn_slope_dipdir = QDoubleSpinBox()
        self.spn_slope_dipdir.setRange(0.0, 360.0)
        self.spn_slope_dipdir.setSuffix(' °')
        form.addRow(
            self.tr('Slope Dip Direction:'), self.spn_slope_dipdir
        )

        self.spn_friction = QDoubleSpinBox()
        self.spn_friction.setRange(0.0, 90.0)
        self.spn_friction.setSuffix(' °')
        form.addRow(self.tr('Friction Angle:'), self.spn_friction)

        self.spn_lateral = QDoubleSpinBox()
        self.spn_lateral.setRange(0.0, 90.0)
        self.spn_lateral.setSuffix(' °')
        form.addRow(self.tr('Lateral Limit:'), self.spn_lateral)

        self.chk_construction = QCheckBox(
            self.tr('Show Construction Lines')
        )
        form.addRow(self.chk_construction)

        self.chk_highlight = QCheckBox(self.tr('Show Highlight'))
        form.addRow(self.chk_highlight)

        return grp

    # ------------------------------------------------------------------
    # Barra azioni
    # ------------------------------------------------------------------
    def _build_action_bar(self):
        bar = QFrame()
        bar.setFrameShape(QFrame.Shape.NoFrame)
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 6, 8, 8)

        self.btn_generate = QPushButton(
            icons.icon_play(color='#ffffff'), self.tr(' Generate')
        )
        self.btn_generate.setObjectName('SNPrimaryButton')

        self.btn_clear = QPushButton(
            icons.icon_clear(), self.tr(' Clear')
        )
        self.btn_clear.setObjectName('SNDangerButton')

        self.btn_export = QPushButton(
            icons.icon_export(), self.tr(' Export PNG')
        )

        self.btn_generate.clicked.connect(self.generate_requested.emit)
        self.btn_clear.clicked.connect(self.clear_requested.emit)
        self.btn_export.clicked.connect(self.export_requested.emit)

        row.addWidget(self.btn_generate, 1)
        row.addWidget(self.btn_clear)
        row.addWidget(self.btn_export)

        return bar

    # ------------------------------------------------------------------
    # Sincronizzazione con il dizionario 'settings'
    # ------------------------------------------------------------------
    def set_from_settings(self, s):
        self.txt_csv_path.setText(s.get('csv_path', ''))
        self.chk_use_declination.setChecked(
            s.get('use_declination', False)
        )
        self.spn_declination.setValue(s.get('declination', 0.0))

        trc.set_combo_value(self.cmb_overlay, s['overlay'])
        trc.set_combo_value(self.cmb_projection, s['projection'])
        trc.set_combo_value(self.cmb_hemisphere, s['hemisphere'])
        trc.set_combo_value(self.cmb_labels, s['labels'])
        self.chk_ext_ticks.setChecked(s['exterior_ticks'])
        self.chk_center_cross.setChecked(s['center_cross'])
        self.cmb_tick_spacing.setCurrentText(
            '{}°'.format(s['tick_spacing'])
        )
        self.cmb_outer_width.setCurrentText(
            str(s['outer_grid_width'])
        )
        self.cmb_overlay_width.setCurrentText(
            str(s['overlay_width'])
        )
        self.btn_bg.set_color(s['color_background'])
        self.btn_grid.set_color(s['color_grid_outer'])
        self.btn_mean.set_color(
            s.get('color_global_mean', '#1b5e20')
        )

        self.chk_pole.setChecked(s['show_pole'])
        self.chk_planes.setChecked(s.get('show_planes', False))
        self.btn_pole.set_color(s.get('color_pole', '#1f6fb2'))
        self.btn_plane.set_color(s.get('color_plane', '#4a4a4a'))
        self.chk_global_mean.setChecked(s['show_global_mean'])
        self.chk_best_fit.setChecked(s.get('show_best_fit', False))
        self.btn_best_fit.set_color(s.get('color_best_fit', '#0000ff'))
        trc.set_combo_value(self.cmb_contours, s['contour_mode'])
        trc.set_combo_value(
            self.cmb_contour_style, s['contour_style']
        )
        self.txt_contour_col.setText(s.get('contour_column', ''))
        trc.set_combo_value(
            self.cmb_format, s['orientation_format']
        )
        self.chk_rosette.setChecked(s['show_rosette'])

        self.spn_font_title.setValue(
            s.get('font_size_title', 9.0)
        )
        self.spn_font_label.setValue(
            s.get('font_size_label', 8.5)
        )
        self.spn_font_elements.setValue(
            s.get('font_size_elements', 7.0)
        )

        self.grp_kinematic.setChecked(s['kinematic_enabled'])
        trc.set_combo_value(
            self.cmb_kin_mode, s['kinematic_mode']
        )
        self.spn_slope_dip.setValue(s['slope_dip'])
        self.spn_slope_dipdir.setValue(s['slope_dipdir'])
        self.spn_friction.setValue(s['friction_angle'])
        self.spn_lateral.setValue(s['lateral_limit'])
        self.chk_construction.setChecked(
            s['show_construction_lines']
        )
        self.chk_highlight.setChecked(s['show_highlight'])

    def get_settings(self, base_settings):
        s = dict(base_settings)
        s['csv_path'] = self.txt_csv_path.text()

        s['use_declination'] = self.chk_use_declination.isChecked()
        s['declination'] = self.spn_declination.value()

        s['overlay'] = trc.combo_value(self.cmb_overlay)
        s['projection'] = trc.combo_value(self.cmb_projection)
        s['hemisphere'] = trc.combo_value(self.cmb_hemisphere)
        s['labels'] = trc.combo_value(self.cmb_labels)
        s['exterior_ticks'] = self.chk_ext_ticks.isChecked()
        s['center_cross'] = self.chk_center_cross.isChecked()
        s['tick_spacing'] = int(
            self.cmb_tick_spacing.currentText().replace('°', '')
        )
        s['outer_grid_width'] = int(
            self.cmb_outer_width.currentText()
        )
        s['overlay_width'] = int(
            self.cmb_overlay_width.currentText()
        )
        s['color_background'] = self.btn_bg.color_hex()
        s['color_grid_outer'] = self.btn_grid.color_hex()
        s['color_global_mean'] = self.btn_mean.color_hex()

        s['show_pole'] = self.chk_pole.isChecked()
        s['show_planes'] = self.chk_planes.isChecked()
        s['color_pole'] = self.btn_pole.color_hex()
        s['color_plane'] = self.btn_plane.color_hex()
        s['show_global_mean'] = self.chk_global_mean.isChecked()
        s['show_best_fit'] = self.chk_best_fit.isChecked()
        s['color_best_fit'] = self.btn_best_fit.color_hex()
        s['contour_mode'] = trc.combo_value(self.cmb_contours)
        s['contour_style'] = trc.combo_value(
            self.cmb_contour_style
        )
        s['contour_column'] = self.txt_contour_col.text().strip()
        s['orientation_format'] = trc.combo_value(self.cmb_format)
        s['show_rosette'] = self.chk_rosette.isChecked()

        s['font_size_title'] = self.spn_font_title.value()
        s['font_size_label'] = self.spn_font_label.value()
        s['font_size_elements'] = self.spn_font_elements.value()

        s['kinematic_enabled'] = self.grp_kinematic.isChecked()
        s['kinematic_mode'] = trc.combo_value(self.cmb_kin_mode)
        s['slope_dip'] = self.spn_slope_dip.value()
        s['slope_dipdir'] = self.spn_slope_dipdir.value()
        s['friction_angle'] = self.spn_friction.value()
        s['lateral_limit'] = self.spn_lateral.value()
        s['show_construction_lines'] = (
            self.chk_construction.isChecked()
        )
        s['show_highlight'] = self.chk_highlight.isChecked()

        return s
