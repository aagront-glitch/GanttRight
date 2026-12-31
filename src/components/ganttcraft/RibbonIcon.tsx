import {
  BarChart3,
  Bold,
  Calendar,
  CalendarClock,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardPaste,
  Columns3,
  Copy,
  Diamond,
  FileCode2,
  FileDown,
  FilePlus2,
  FileSpreadsheet,
  FolderTree,
  FunctionSquare,
  GitBranch,
  HelpCircle,
  Highlighter,
  History,
  IndentDecrease,
  IndentIncrease,
  Info,
  Italic,
  Keyboard,
  Layers,
  Link2,
  Maximize2,
  Minimize2,
  PanelRight,
  PlusSquare,
  Redo2,
  RefreshCw,
  Save,
  Scissors,
  Settings,
  SlidersHorizontal,
  Trash2,
  Undo2,
  Unlink2,
  UserPlus,
  Users,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';

export function RibbonIcon({ id, className }: { id: string; className?: string }) {
  const cls = className ?? 'w-4 h-4';
  switch (id) {
    case 'save':
      return <Save className={cls} aria-hidden="true" />;
    case 'undo':
      return <Undo2 className={cls} aria-hidden="true" />;
    case 'redo':
      return <Redo2 className={cls} aria-hidden="true" />;
    case 'view_gantt':
      return <BarChart3 className={cls} aria-hidden="true" />;
    case 'view_network':
      return <GitBranch className={cls} aria-hidden="true" />;
    case 'view_wbs':
      return <FolderTree className={cls} aria-hidden="true" />;
    case 'view_task_usage':
    case 'view_resource_usage':
      return <FileSpreadsheet className={cls} aria-hidden="true" />;
    case 'view_resources':
      return <Users className={cls} aria-hidden="true" />;
    case 'view_report':
      return <FileCode2 className={cls} aria-hidden="true" />;
    case 'paste':
      return <ClipboardPaste className={cls} aria-hidden="true" />;
    case 'cut':
      return <Scissors className={cls} aria-hidden="true" />;
    case 'copy':
      return <Copy className={cls} aria-hidden="true" />;
    case 'toggle_bold':
      return <Bold className={cls} aria-hidden="true" />;
    case 'toggle_italic':
      return <Italic className={cls} aria-hidden="true" />;
    case 'highlight_bar':
      return <Highlighter className={cls} aria-hidden="true" />;
    case 'mark_on_track':
      return <CheckCircle2 className={cls} aria-hidden="true" />;
    case 'indent':
      return <IndentIncrease className={cls} aria-hidden="true" />;
    case 'outdent':
      return <IndentDecrease className={cls} aria-hidden="true" />;
    case 'link_tasks':
      return <Link2 className={cls} aria-hidden="true" />;
    case 'unlink_tasks':
      return <Unlink2 className={cls} aria-hidden="true" />;
    case 'insert_task':
    case 'insert_summary':
      return <PlusSquare className={cls} aria-hidden="true" />;
    case 'insert_milestone':
      return <Diamond className={cls} aria-hidden="true" />;
    case 'delete_task':
      return <Trash2 className={cls} aria-hidden="true" />;
    case 'inspect_task':
    case 'project_info':
    case 'open_about':
      return <Info className={cls} aria-hidden="true" />;
    case 'add_resource':
    case 'assign_resource':
      return <UserPlus className={cls} aria-hidden="true" />;
    case 'resource_calendar':
    case 'edit_calendars':
      return <Calendar className={cls} aria-hidden="true" />;
    case 'set_status_date':
    case 'update_project':
      return <CalendarClock className={cls} aria-hidden="true" />;
    case 'level_all':
    case 'clear_leveling':
    case 'file_settings':
      return <SlidersHorizontal className={cls} aria-hidden="true" />;
    case 'custom_fields':
      return <FunctionSquare className={cls} aria-hidden="true" />;
    case 'set_baseline':
      return <Layers className={cls} aria-hidden="true" />;
    case 'recalculate':
      return <RefreshCw className={cls} aria-hidden="true" />;
    case 'toggle_critical':
    case 'filter_critical':
      return <GitBranch className={cls} aria-hidden="true" />;
    case 'expand_all':
      return <Maximize2 className={cls} aria-hidden="true" />;
    case 'collapse_all':
      return <Minimize2 className={cls} aria-hidden="true" />;
    case 'table_columns':
      return <Columns3 className={cls} aria-hidden="true" />;
    case 'zoom_in':
      return <ZoomIn className={cls} aria-hidden="true" />;
    case 'zoom_out':
      return <ZoomOut className={cls} aria-hidden="true" />;
    case 'zoom_fit':
      return <Maximize2 className={cls} aria-hidden="true" />;
    case 'toggle_inspector':
      return <PanelRight className={cls} aria-hidden="true" />;
    case 'toggle_ribbon':
      return <ChevronUp className={cls} aria-hidden="true" />;
    case 'open_options':
      return <Settings className={cls} aria-hidden="true" />;
    case 'export_pdf':
    case 'export_xml':
    case 'export_csv':
      return <FileDown className={cls} aria-hidden="true" />;
    case 'open_help':
      return <HelpCircle className={cls} aria-hidden="true" />;
    case 'open_customizations_help':
      return <SlidersHorizontal className={cls} aria-hidden="true" />;
    case 'open_history':
      return <History className={cls} aria-hidden="true" />;
    case 'open_shortcuts':
      return <Keyboard className={cls} aria-hidden="true" />;
    default:
      return <FilePlus2 className={cls} aria-hidden="true" />;
  }
}

export function RibbonChevron({ collapsed }: { collapsed: boolean }) {
  return collapsed ? (
    <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
  ) : (
    <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
  );
}
