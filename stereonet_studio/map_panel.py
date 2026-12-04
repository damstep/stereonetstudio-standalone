# -*- coding: utf-8 -*-
"""
StereonetStudio standalone - map_panel.py

Finestra mappa 2D: le misure del CSV sono disegnate alle loro coordinate X/Y,
colorate per tipo di struttura, con simbolo di giacitura opzionale.
Si possono selezionare punti (rettangolo, lazo, click) e filtrare per tipo:
lo stereogramma mostra solo le misure filtrate / selezionate.
"""

import logging
import math

import numpy as np
from matplotlib.backends.backend_qtagg import (
    FigureCanvasQTAgg as FigureCanvas, NavigationToolbar2QT)
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.path import Path
from matplotlib.widgets import LassoSelector, RectangleSelector

from PyQt6.QtCore import Qt, pyqtSignal, QSize, QTimer
from PyQt6.QtGui import QColor, QIcon, QPixmap, QPainter, QBrush, QPen
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QToolButton, QCheckBox, QButtonGroup, QSplitter, QApplication,
    QGroupBox
)

from .widgets_common import HintLabel

# l'aspetto 1:1 ('datalim') fa scrivere un avviso a ogni zoom: inutile qui
logging.getLogger('matplotlib.axes._base').setLevel(logging.ERROR)

TYPE_COLORS = ['#1f77b4', '#d62728', '#2ca02c', '#9467bd', '#ff7f0e', '#17becf',
               '#8c564b', '#e377c2', '#bcbd22', '#7f7f7f', '#393b79', '#637939']
SEL_COLOR = '#ffb000'


def _swatch(color, size=14):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QBrush(QColor(color)))
    p.setPen(QPen(QColor('#222222'), 1))
    p.drawEllipse(2, 2, size - 4, size - 4)
    p.end()
    return QIcon(pm)


class MapPanel(QWidget):

    # misure da passare allo stereogramma, messaggio di stato
    rows_changed = pyqtSignal(list, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.records = []
        self.type_colors = {}
        self.selected = set()          # id dei record selezionati
        self.orientation = None        # callable (v1, v2) -> (dipdir, dip)
        self.is_lineation = lambda: False
        self._xy = np.empty((0, 2))
        self._xy_ids = np.empty(0, dtype=int)
        self._sym_coll = None
        self._labels = []
        self._build_ui()
        self._draw()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        split = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(split)

        # ---- colonna filtri ----
        side = QWidget()
        side.setMinimumWidth(165)
        side.setMaximumWidth(260)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 4, 0)

        grp_t = QGroupBox(self.tr('Structure types'))
        gl = QVBoxLayout(grp_t)
        self.lst_types = QListWidget()
        self.lst_types.setIconSize(QSize(14, 14))
        self.lst_types.itemChanged.connect(self._on_types_changed)
        self.lst_types.setMaximumHeight(190)
        gl.addWidget(self.lst_types)
        row = QHBoxLayout()
        self.btn_all = QPushButton(self.tr('All'))
        self.btn_none = QPushButton(self.tr('None'))
        self.btn_all.clicked.connect(lambda: self._set_all_types(True))
        self.btn_none.clicked.connect(lambda: self._set_all_types(False))
        row.addWidget(self.btn_all)
        row.addWidget(self.btn_none)
        gl.addLayout(row)
        sl.addWidget(grp_t)

        grp_s = QGroupBox(self.tr('Selection'))
        ss = QVBoxLayout(grp_s)
        self.chk_use_sel = QCheckBox(self.tr('Plot selection only'))
        self.chk_use_sel.setToolTip(self.tr(
            'When points are selected, the stereonet shows only the selected measurements.'))
        self.chk_use_sel.setChecked(True)
        self.chk_use_sel.toggled.connect(lambda *_: self._emit_rows())
        ss.addWidget(self.chk_use_sel)
        self.btn_clear_sel = QPushButton(self.tr('Clear selection'))
        self.btn_clear_sel.clicked.connect(self.clear_selection)
        ss.addWidget(self.btn_clear_sel)
        self.btn_invert_sel = QPushButton(self.tr('Invert selection'))
        self.btn_invert_sel.clicked.connect(self._invert_selection)
        ss.addWidget(self.btn_invert_sel)
        self.lbl_counts = QLabel('')
        self.lbl_counts.setWordWrap(True)
        self.lbl_counts.setMinimumHeight(52)
        self.lbl_counts.setAlignment(Qt.AlignmentFlag.AlignTop)
        ss.addWidget(self.lbl_counts)
        sl.addWidget(grp_s)

        grp_d = QGroupBox(self.tr('Display'))
        dl = QVBoxLayout(grp_d)
        self.chk_symbols = QCheckBox(self.tr('Strike/dip symbols'))
        self.chk_symbols.setChecked(True)
        self.chk_labels = QCheckBox(self.tr('Dip labels'))
        self.chk_unselected = QCheckBox(self.tr('Fade unselected'))
        self.chk_unselected.setChecked(True)
        for c in (self.chk_symbols, self.chk_labels, self.chk_unselected):
            c.toggled.connect(lambda *_: self._draw())
            dl.addWidget(c)
        sl.addWidget(grp_d)

        sl.addStretch()
        sl.addWidget(HintLabel(self.tr(
            'Shift = add to selection, Ctrl = remove. Mouse wheel zooms. '
            'Measurements without X/Y are filtered by type but are not on the map.')))
        split.addWidget(side)

        # ---- mappa ----
        mapw = QWidget()
        ml = QVBoxLayout(mapw)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(2)

        bar = QHBoxLayout()
        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(False)
        self.btn_pan = self._tool(self.tr('Pan'), self.tr('Drag to pan the map'))
        self.btn_zoom = self._tool(self.tr('Zoom box'), self.tr('Drag a box to zoom in'))
        self.btn_rect = self._tool(self.tr('Select box'), self.tr('Drag a box (or click a point) to select'))
        self.btn_lasso = self._tool(self.tr('Lasso'), self.tr('Draw around points to select them'))
        for b in (self.btn_pan, self.btn_zoom, self.btn_rect, self.btn_lasso):
            bar.addWidget(b)
        self.btn_home = QToolButton()
        self.btn_home.setText(self.tr('Zoom to data'))
        self.btn_home.clicked.connect(self.zoom_to_data)
        bar.addWidget(self.btn_home)
        bar.addStretch()
        ml.addLayout(bar)

        self.figure = Figure(figsize=(6, 6), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        self.nav = NavigationToolbar2QT(self.canvas, self)
        self.nav.hide()
        ml.addWidget(self.canvas, 1)
        self.lbl_info = QLabel(self.tr('Load a CSV with X/Y columns to see the map.'))
        self.lbl_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        ml.addWidget(self.lbl_info)
        split.addWidget(mapw)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([185, 700])

        self.ax = self.figure.add_axes([0.075, 0.07, 0.905, 0.91])
        self.canvas.mpl_connect('scroll_event', self._on_scroll)
        # pan/zoom con la toolbar: aggiorna i simboli (lunghezza costante a schermo)
        self._sym_timer = QTimer(self)
        self._sym_timer.setSingleShot(True)
        self._sym_timer.setInterval(60)
        self._sym_timer.timeout.connect(self.view_changed)
        self.ax.callbacks.connect('xlim_changed', lambda _ax: self._sym_timer.start())
        self.ax.callbacks.connect('ylim_changed', lambda _ax: self._sym_timer.start())
        self.canvas.mpl_connect('motion_notify_event', self._on_motion)
        self._make_selectors()
        self.btn_rect.setChecked(True)
        self._on_tool(self.btn_rect, True)

    def _tool(self, text, tip):
        b = QToolButton()
        b.setText(text)
        b.setToolTip(tip)
        b.setCheckable(True)
        b.toggled.connect(lambda on, btn=b: self._on_tool(btn, on))
        self.tool_group.addButton(b)
        return b

    def _make_selectors(self):
        self.rect_sel = RectangleSelector(
            self.ax, self._on_rect, useblit=True, button=[1], minspanx=0, minspany=0,
            spancoords='pixels', interactive=False,
            props=dict(facecolor=SEL_COLOR, edgecolor='#a06000', alpha=0.2, fill=True))
        self.lasso_sel = LassoSelector(self.ax, self._on_lasso, useblit=True, button=[1],
                                       props=dict(color='#a06000', linewidth=1.5))
        self.rect_sel.set_active(False)
        self.lasso_sel.set_active(False)

    def _on_tool(self, btn, on):
        if not on:
            if btn is self.btn_pan and self.nav.mode.name == 'PAN':
                self.nav.pan()
            elif btn is self.btn_zoom and self.nav.mode.name == 'ZOOM':
                self.nav.zoom()
            elif btn is self.btn_rect:
                self.rect_sel.set_active(False)
            elif btn is self.btn_lasso:
                self.lasso_sel.set_active(False)
            return
        for other in (self.btn_pan, self.btn_zoom, self.btn_rect, self.btn_lasso):
            if other is not btn and other.isChecked():
                other.setChecked(False)
        if btn is self.btn_pan and self.nav.mode.name != 'PAN':
            self.nav.pan()
        elif btn is self.btn_zoom and self.nav.mode.name != 'ZOOM':
            self.nav.zoom()
        elif btn is self.btn_rect:
            self.rect_sel.set_active(True)
        elif btn is self.btn_lasso:
            self.lasso_sel.set_active(True)

    # ------------------------------------------------------------------
    # Dati
    # ------------------------------------------------------------------
    def set_records(self, records, status=''):
        self.records = records
        self.selected = set()
        types = []
        for r in records:
            if r['type'] not in types:
                types.append(r['type'])
        types.sort(key=lambda t: (t == '(no type)', t.lower()))
        self.type_colors = {t: TYPE_COLORS[i % len(TYPE_COLORS)] for i, t in enumerate(types)}
        self.lst_types.blockSignals(True)
        self.lst_types.clear()
        for t in types:
            n = sum(1 for r in records if r['type'] == t)
            it = QListWidgetItem(_swatch(self.type_colors[t]), '{}  ({})'.format(t, n))
            it.setData(Qt.ItemDataRole.UserRole, t)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked)
            self.lst_types.addItem(it)
        self.lst_types.blockSignals(False)
        self._load_status = status
        self._draw(reset_view=True)
        self._emit_rows()

    def clear(self):
        self.set_records([], '')

    def enabled_types(self):
        out = set()
        for i in range(self.lst_types.count()):
            it = self.lst_types.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                out.add(it.data(Qt.ItemDataRole.UserRole))
        return out

    def _set_all_types(self, on):
        self.lst_types.blockSignals(True)
        for i in range(self.lst_types.count()):
            self.lst_types.item(i).setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.lst_types.blockSignals(False)
        self._on_types_changed()

    def _on_types_changed(self, *args):
        self._draw()
        self._emit_rows()

    def visible_records(self):
        types = self.enabled_types()
        return [r for r in self.records if r['type'] in types]

    def _emit_rows(self):
        vis = self.visible_records()
        sel = [r for r in vis if r['id'] in self.selected]
        use_sel = self.chk_use_sel.isChecked() and bool(self.selected)
        rows = sel if use_sel else vis
        n_types = len(self.enabled_types())
        n_all_types = self.lst_types.count()
        no_xy = sum(1 for r in vis if r['x'] is None or r['y'] is None)
        txt = self.tr('{v} of {n} shown ({t}/{at} types)').format(
            v=len(vis), n=len(self.records), t=n_types, at=n_all_types)
        if self.selected:
            txt += self.tr('; {s} selected').format(s=len(sel))
        if no_xy:
            txt += self.tr('; {k} without X/Y').format(k=no_xy)
        self.lbl_counts.setText(txt + '.')
        if use_sel:
            status = self.tr('Stereonet: {n} selected measurements.').format(n=len(rows))
        else:
            status = self.tr('Stereonet: {n} measurements ({t}/{at} structure types).').format(
                n=len(rows), t=n_types, at=n_all_types)
        if getattr(self, '_load_status', ''):
            status = self._load_status + '  ' + status
            self._load_status = ''
        self.rows_changed.emit(rows, status)

    # ------------------------------------------------------------------
    # Selezione
    # ------------------------------------------------------------------
    def _mode(self):
        mods = QApplication.keyboardModifiers()
        if mods & Qt.KeyboardModifier.ShiftModifier:
            return 'add'
        if mods & Qt.KeyboardModifier.ControlModifier:
            return 'remove'
        return 'replace'

    def _apply_selection(self, ids):
        mode = self._mode()
        ids = set(int(i) for i in ids)
        if mode == 'add':
            self.selected |= ids
        elif mode == 'remove':
            self.selected -= ids
        else:
            self.selected = ids
        self._draw()
        self._emit_rows()

    def _on_rect(self, eclick, erelease):
        if len(self._xy) == 0:
            return
        x0, y0, x1, y1 = eclick.x, eclick.y, erelease.x, erelease.y
        if abs(x1 - x0) < 4 and abs(y1 - y0) < 4:       # click: punto piu' vicino
            pid = self._nearest(eclick.x, eclick.y, tol_px=10)
            self._apply_selection([] if pid is None else [pid])
            return
        pix = self.ax.transData.transform(self._xy)
        xmin, xmax = sorted((x0, x1))
        ymin, ymax = sorted((y0, y1))
        m = (pix[:, 0] >= xmin) & (pix[:, 0] <= xmax) & (pix[:, 1] >= ymin) & (pix[:, 1] <= ymax)
        self._apply_selection(self._xy_ids[m])

    def _on_lasso(self, verts):
        if len(self._xy) == 0 or len(verts) < 3:
            return
        m = Path(verts).contains_points(self._xy)
        self._apply_selection(self._xy_ids[m])

    def clear_selection(self):
        self.selected = set()
        self._draw()
        self._emit_rows()

    def _invert_selection(self):
        self.selected = set(int(i) for i in self._xy_ids) - self.selected
        self._draw()
        self._emit_rows()

    def _nearest(self, px, py, tol_px=10):
        if len(self._xy) == 0:
            return None
        pix = self.ax.transData.transform(self._xy)
        d = np.hypot(pix[:, 0] - px, pix[:, 1] - py)
        k = int(np.argmin(d))
        return int(self._xy_ids[k]) if d[k] <= tol_px else None

    # ------------------------------------------------------------------
    # Disegno
    # ------------------------------------------------------------------
    def _draw(self, reset_view=False):
        ax = self.ax
        old_xlim, old_ylim = ax.get_xlim(), ax.get_ylim()
        for coll in list(ax.collections) + list(ax.lines) + list(ax.texts):
            coll.remove()
        if ax.get_legend():
            ax.get_legend().remove()
        self._labels = []
        self._sym_coll = None

        vis = [r for r in self.visible_records() if r['x'] is not None and r['y'] is not None]
        self._xy = np.array([[r['x'], r['y']] for r in vis]) if vis else np.empty((0, 2))
        self._xy_ids = np.array([r['id'] for r in vis], dtype=int)
        geographic = bool(len(self._xy)) and np.all(np.abs(self._xy[:, 0]) <= 180) \
            and np.all(np.abs(self._xy[:, 1]) <= 90)
        self._geographic = geographic
        if geographic:
            ax.set_aspect(1.0 / max(0.1, math.cos(math.radians(float(np.mean(self._xy[:, 1]))))))
        else:
            ax.set_aspect('equal', adjustable='datalim')
        ax.ticklabel_format(useOffset=False, style='plain')
        ax.tick_params(labelsize=7)
        ax.tick_params(axis='y', labelrotation=90)
        for lbl in ax.get_yticklabels():
            lbl.set_verticalalignment('center')
        ax.grid(True, color='#e3e6ea', linewidth=0.6)

        if not len(self._xy):
            ax.axis('off')
            msg = self.tr('No measurements with X/Y to map.') if self.records else \
                self.tr('Load a CSV and press Generate.')
            ax.text(0.5, 0.5, msg, transform=ax.transAxes, ha='center', va='center',
                    color='#7f8c8d', fontsize=10)
            self.canvas.draw_idle()
            return
        ax.axis('on')

        fade = self.chk_unselected.isChecked() and bool(self.selected)
        handles = []
        sel_mask = np.isin(self._xy_ids, list(self.selected)) if self.selected else np.zeros(len(self._xy), bool)
        types = [r['type'] for r in vis]
        for t, col in self.type_colors.items():
            m = np.array([tt == t for tt in types])
            if not m.any():
                continue
            ax.scatter(self._xy[m, 0], self._xy[m, 1], s=22, c=col, edgecolors='#222222',
                       linewidths=0.4, alpha=0.25 if fade else 0.95, zorder=3)
            handles.append(Line2D([0], [0], marker='o', color='none', markerfacecolor=col,
                                  markeredgecolor='#222222', markersize=6, label=t))
        if sel_mask.any():
            sel_cols = [self.type_colors[types[i]] for i in np.where(sel_mask)[0]]
            ax.scatter(self._xy[sel_mask, 0], self._xy[sel_mask, 1], s=34, c=sel_cols,
                       edgecolors='#222222', linewidths=0.5, zorder=5)
            ax.scatter(self._xy[sel_mask, 0], self._xy[sel_mask, 1], s=110, facecolors='none',
                       edgecolors=SEL_COLOR, linewidths=1.8, zorder=4)
            handles.append(Line2D([0], [0], marker='o', color='none', markerfacecolor='none',
                                  markeredgecolor=SEL_COLOR, markeredgewidth=1.8, markersize=9,
                                  label=self.tr('Selected ({})').format(int(sel_mask.sum()))))
        self._vis_records = vis
        if handles:
            ax.legend(handles=handles, loc='upper right', fontsize=7, framealpha=0.9)

        if reset_view or old_xlim == (0.0, 1.0):
            self._fit_view()
        else:
            ax.set_xlim(old_xlim)
            ax.set_ylim(old_ylim)
        self._update_symbols()
        self.canvas.draw_idle()

    def _fit_view(self):
        if not len(self._xy):
            return
        x0, y0 = self._xy.min(axis=0)
        x1, y1 = self._xy.max(axis=0)
        pad = max(x1 - x0, y1 - y0, 1e-6) * 0.08 or 1.0
        self.ax.set_xlim(x0 - pad, x1 + pad)
        self.ax.set_ylim(y0 - pad, y1 + pad)

    def zoom_to_data(self):
        self._fit_view()
        self._update_symbols()
        self.canvas.draw_idle()

    def _update_symbols(self):
        """Simboli di giacitura (lunghezza costante sullo schermo)."""
        ax = self.ax
        if self._sym_coll is not None:
            self._sym_coll.remove()
            self._sym_coll = None
        for t in self._labels:
            t.remove()
        self._labels = []
        if not len(self._xy) or self.orientation is None:
            return
        want_sym = self.chk_symbols.isChecked()
        want_lbl = self.chk_labels.isChecked()
        if not (want_sym or want_lbl):
            return
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        L = 0.022 * max(abs(x1 - x0), abs(y1 - y0))
        ky = 1.0
        if self._geographic:     # gradi di longitudine piu' corti
            ky = math.cos(math.radians(float(np.mean(self._xy[:, 1]))))
        lin = self.is_lineation()
        segs, cols = [], []
        inview = 0
        for r, (x, y) in zip(self._vis_records, self._xy):
            if not (x0 <= x <= x1 and y0 <= y <= y1):
                continue
            inview += 1
            try:
                dd, dip = self.orientation(r['v1'], r['v2'])
            except Exception:
                continue
            col = self.type_colors.get(r['type'], '#333333')
            if want_sym:
                if lin:      # lineazione: freccia lungo il trend (dd = trend + 180)
                    tr = math.radians(dd - 180.0)
                    ex, ey = math.sin(tr) * L / ky, math.cos(tr) * L
                    hx, hy = x + ex, y + ey
                    segs.append([(x, y), (hx, hy)])
                    for da in (150, -150):
                        b = tr + math.radians(da)
                        segs.append([(hx, hy), (hx + math.sin(b) * 0.4 * L / ky, hy + math.cos(b) * 0.4 * L)])
                    cols += [col] * 3
                else:        # piano: direzione (strike) + trattino d'immersione
                    st = math.radians(dd - 90.0)
                    sx, sy = math.sin(st) * L / ky, math.cos(st) * L
                    segs.append([(x - sx, y - sy), (x + sx, y + sy)])
                    dr = math.radians(dd)
                    segs.append([(x, y), (x + math.sin(dr) * 0.45 * L / ky, y + math.cos(dr) * 0.45 * L)])
                    cols += [col] * 2
            if want_lbl and inview <= 400:
                val = r['v2'] if lin else dip
                self._labels.append(ax.text(x, y, ' {:.0f}'.format(val), fontsize=6.5,
                                            color='#222222', ha='left', va='bottom', zorder=6))
        if segs:
            self._sym_coll = LineCollection(segs, colors=cols, linewidths=1.3, zorder=2.5)
            ax.add_collection(self._sym_coll)

    # ------------------------------------------------------------------
    # Interazione
    # ------------------------------------------------------------------
    def _on_scroll(self, event):
        if event.inaxes is not self.ax or event.xdata is None:
            return
        f = 1 / 1.25 if event.button == 'up' else 1.25
        x, y = event.xdata, event.ydata
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        self.ax.set_xlim(x - (x - x0) * f, x + (x1 - x) * f)
        self.ax.set_ylim(y - (y - y0) * f, y + (y1 - y) * f)
        self._update_symbols()
        self.canvas.draw_idle()

    def _on_motion(self, event):
        if event.inaxes is not self.ax or not len(self._xy):
            return
        pid = self._nearest(event.x, event.y, tol_px=8)
        if pid is None:
            self.lbl_info.setText('X {:.1f}   Y {:.1f}'.format(event.xdata, event.ydata))
            return
        r = self.records[pid]
        self.lbl_info.setText(self.tr('Row {row}: {t} — {v1:g} / {v2:g}   (X {x:.1f}, Y {y:.1f})').format(
            row=r['row'], t=r['type'], v1=r['v1'], v2=r['v2'], x=r['x'], y=r['y']))

    def refresh(self):
        """Ridisegna (es. dopo un cambio di formato/declinazione)."""
        self._draw()

    def view_changed(self):
        self._update_symbols()
        self.canvas.draw_idle()
