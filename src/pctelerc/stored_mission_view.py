"""Modeless FC mission snapshot; no editing or vehicle-command access."""
from datetime import datetime
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QTableWidget,QTableWidgetItem,
    QHeaderView,QDialogButtonBox,QAbstractItemView)


class StoredMissionView(QDialog):
    def __init__(self, payload, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f'Stored FC mission · Rover {payload["rover"]}')
        self.setObjectName('StoredMissionView')
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose,True)
        self.setModal(False)
        self.resize(620,390)
        layout=QVBoxLayout(self);layout.setContentsMargins(18,16,18,16);layout.setSpacing(12)
        rows=payload['rows']
        heading=QLabel(f'Rover {payload["rover"]} · '+('No stored mission' if not rows else f'{len(rows)} rows'))
        heading.setObjectName('SectionTitle')
        layout.addWidget(heading)
        stamp=datetime.fromtimestamp(payload['read_at']).strftime('%H:%M:%S')
        note=QLabel(f'Read-only snapshot at {stamp} · PC draft unchanged')
        note.setObjectName('Muted')
        note.setWordWrap(True);layout.addWidget(note)
        self.table=QTableWidget(len(rows),3)
        self.table.setHorizontalHeaderLabels(['#','Action','Details'])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch)
        for i,row in enumerate(rows):
            label, detail = format_mission_row(row)
            for col,text in enumerate((str(row['seq'])+(' •' if row.get('current') else ''),label,detail)):
                item=QTableWidgetItem(text);item.setToolTip(text)
                self.table.setItem(i,col,item)
        layout.addWidget(self.table,1)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close);layout.addWidget(buttons)


def format_mission_row(row) -> tuple[str, str]:
    """Return a concise, human-readable (action, detail) pair for a MAVLink mission row."""
    command = row['command']
    params = row['params']
    labels = {16: 'Waypoint', 93: 'Hold', 112: 'Settle', 178: 'Speed', 183: 'Aux output'}
    label = labels.get(command, f'CMD {command}')
    if row['seq'] == 0 and command == 16:
        label = 'Home'
    if command == 16:
        detail = f'{row["x"] / 1e7:.6f}, {row["y"] / 1e7:.6f}'
    elif command == 93:
        detail = f'{params[0]:g} s'
    elif command == 112:
        detail = f'{params[0]:g} s'
    elif command == 178:
        detail = f'{params[1]:g} m/s'
    elif command == 183:
        detail = f'CH{int(params[0])} → {int(params[1])} µs'
    else:
        detail = ' · '.join(f'p{j + 1}: {value:g}' for j, value in enumerate(params))
    return label, detail
