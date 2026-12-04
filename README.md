# StereonetStudio – standalone

A desktop version of the [StereonetStudio](https://github.com/drFaustino/StereonetStudio) QGIS plugin by drFaustino that runs **without QGIS**. It adds fold-analysis tools and a map window.

## Features

- **Stereonet**: equal-area or equal-angle projection, either hemisphere, poles, planes, global mean, best-fit girdle with the **β fold hinge**, and pole density contours.
- **Kinematics**: planar sliding, wedge sliding and toppling checks.
- **Folds**:
  - suggested limb poles (S1/S2), or pick L1/L2 yourself; the fold axis, axial plane and interlimb angle are then calculated;
  - live plane cursor;
  - contour transparency, low-density emphasis and pole fade sliders;
  - saved picks table with CSV export.
- **Rosette** diagram.
- **Map window**: measurements plotted at their X/Y, coloured by structure type, with strike/dip symbols.
  - Select with a box, a lasso or a click. **Shift** adds to the selection and **Ctrl** removes from it.
  - Tick structure types on or off.
  - The stereonet shows only the measurements that pass the filter, or only the selection.
  - You can dock the map or float it onto a second monitor.

## Data format (CSV)

The first row must hold the column names. Commas, semicolons or tabs are all accepted.

| Column | Required | Recognised names (case-insensitive) |
|---|---|---|
| Dip (value 1) | yes | `Dip` |
| Dip direction (value 2) | yes | `DipDir`, `Dip_Direction`, `Azimuth`, `DD` |
| Structure type | optional | `Type`, `Structure`, `Feature`, `Code` |
| Set / group | optional | `Set`, `Group` (if empty, the structure type is used) |
| X / Y | optional (for the map) | `X`/`Y`, `Easting`/`Northing`, `Lon`/`Lat` |

The program guesses the columns when you open a file, and you can change them on the Stereonet tab. If you choose a different **Global Orientation Format** (for example strike/dip, right-hand rule, or trend/plunge), value 1 and value 2 are read in that format instead. Rows without X/Y still go into the stereonet; they just don't appear on the map.

An example dataset is in `sample_data/sample_structures.csv`.

## Running

- **Windows program**: download `StereonetStudio-windows.zip` from this repository's *Actions* or *Releases* page, unzip it, and run `StereonetStudio.exe`.
- **From source**:
  ```
  pip install -r requirements.txt
  python StereonetStudio.py [optional.csv]
  ```

## Building the Windows program

- **On GitHub (automatic)**: every push to `main` runs the workflow in `.github/workflows/build-windows.yml`. When it finishes, the zip is listed under *Actions → latest run → Artifacts*. If you push a tag such as `v1.0.0`, the zip is also attached to a Release.
- **On your own PC**: install Python 3.10 or later from python.org (tick *Add python.exe to PATH*), then double-click `build_windows.bat`. The program ends up in `dist\StereonetStudio\`.

## Licence

GNU GPL v3, the same as the original plugin. See `LICENSE`. Original plugin © drFaustino.
