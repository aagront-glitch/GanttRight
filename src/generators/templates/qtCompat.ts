import type { QtBinding } from '../../types/project';

export interface QtTokens {
  pkg: QtBinding;
  execCall: string;
  actionImport: 'QtGui' | 'QtWidgets';
  alignLeft: string;
  alignRight: string;
  alignCenter: string;
  alignVCenter: string;
  horizontal: string;
  vertical: string;
  selectRows: string;
  noEditTriggers: string;
  singleSelection: string;
  resizeStretch: string;
  resizeContents: string;
  resizeInteractive: string;
  noFrame: string;
  policyExpanding: string;
  msgYes: string;
  msgNo: string;
  msgCancel: string;
  fontBold: string;
  fixedFont: string;
  wordWrap: string;
  elideRight: string;
  keySequence: (combo: string) => string;
  processRunning: string;
}

export function getQtTokens(binding: QtBinding): QtTokens {
  const is6 = binding === 'PyQt6';
  return {
    pkg: binding,
    execCall: is6 ? 'exec()' : 'exec_()',
    actionImport: is6 ? 'QtGui' : 'QtWidgets',
    alignLeft: is6 ? 'Qt.AlignmentFlag.AlignLeft' : 'Qt.AlignLeft',
    alignRight: is6 ? 'Qt.AlignmentFlag.AlignRight' : 'Qt.AlignRight',
    alignCenter: is6 ? 'Qt.AlignmentFlag.AlignCenter' : 'Qt.AlignCenter',
    alignVCenter: is6 ? 'Qt.AlignmentFlag.AlignVCenter' : 'Qt.AlignVCenter',
    horizontal: is6 ? 'Qt.Orientation.Horizontal' : 'Qt.Horizontal',
    vertical: is6 ? 'Qt.Orientation.Vertical' : 'Qt.Vertical',
    selectRows: is6
      ? 'QAbstractItemView.SelectionBehavior.SelectRows'
      : 'QAbstractItemView.SelectRows',
    noEditTriggers: is6
      ? 'QAbstractItemView.EditTrigger.NoEditTriggers'
      : 'QAbstractItemView.NoEditTriggers',
    singleSelection: is6
      ? 'QAbstractItemView.SelectionMode.SingleSelection'
      : 'QAbstractItemView.SingleSelection',
    resizeStretch: is6 ? 'QHeaderView.ResizeMode.Stretch' : 'QHeaderView.Stretch',
    resizeContents: is6
      ? 'QHeaderView.ResizeMode.ResizeToContents'
      : 'QHeaderView.ResizeToContents',
    resizeInteractive: is6
      ? 'QHeaderView.ResizeMode.Interactive'
      : 'QHeaderView.Interactive',
    noFrame: is6 ? 'QFrame.Shape.NoFrame' : 'QFrame.NoFrame',
    policyExpanding: is6 ? 'QSizePolicy.Policy.Expanding' : 'QSizePolicy.Expanding',
    msgYes: is6 ? 'QMessageBox.StandardButton.Yes' : 'QMessageBox.Yes',
    msgNo: is6 ? 'QMessageBox.StandardButton.No' : 'QMessageBox.No',
    msgCancel: is6 ? 'QMessageBox.StandardButton.Cancel' : 'QMessageBox.Cancel',
    fontBold: is6 ? 'QFont.Weight.Bold' : 'QFont.Bold',
    fixedFont: is6
      ? 'QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)'
      : 'QFontDatabase.systemFont(QFontDatabase.FixedFont)',
    wordWrap: is6 ? 'QTextOption.WrapMode.WordWrap' : 'QTextOption.WordWrap',
    elideRight: is6 ? 'Qt.TextElideMode.ElideRight' : 'Qt.ElideRight',
    keySequence: (combo: string) => `QKeySequence("${combo}")`,
    processRunning: is6
      ? 'QProcess.ProcessState.Running'
      : 'QProcess.Running',
  };
}

export function pyEsc(value: string): string {
  return value.replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n');
}
