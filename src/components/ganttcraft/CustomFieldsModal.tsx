import { useMemo, useState } from 'react';
import { FunctionSquare, Plus, Trash2, X } from 'lucide-react';
import {
  CUSTOM_FIELD_TYPE_OPTIONS,
  evaluateAndFormatCustomField,
  MAX_CUSTOM_FIELDS,
  nextCustomFieldId,
  SUGGESTED_FUNCTIONS,
  SUGGESTED_TASK_FIELDS,
  SUMMARY_ROW_ACTION_OPTIONS,
  validateCustomFieldName,
  validateFormulaSyntax,
  type CustomFieldDef,
  type CustomFieldType,
  type SummaryRowAction,
} from '../../ganttcraft/customFields';
import type { DurationUnit, ProjectData, TaskItem, ThemeTokens, WorkingTimeSettings } from '../../ganttcraft/types';

interface CustomFieldsModalProps {
  project: ProjectData;
  previewTask: TaskItem | null;
  durationUnit: DurationUnit;
  workingTime: WorkingTimeSettings;
  tokens: ThemeTokens;
  onSave: (fields: CustomFieldDef[], addedIds: string[], removedIds: string[]) => void;
  onClose: () => void;
}

export function CustomFieldsModal({
  project,
  previewTask,
  durationUnit,
  workingTime,
  tokens,
  onSave,
  onClose,
}: CustomFieldsModalProps) {
  const initialFields = project.customFields ?? [];
  const origIds = useMemo(() => new Set(initialFields.map((f) => f.fieldId)), [initialFields]);

  const [fields, setFields] = useState<CustomFieldDef[]>(() => initialFields.map((f) => ({ ...f })));
  const [addedIds, setAddedIds] = useState<string[]>([]);
  const [removedIds, setRemovedIds] = useState<string[]>([]);
  const [editingId, setEditingId] = useState<string | null>(initialFields[0]?.fieldId ?? null);

  const [name, setName] = useState(initialFields[0]?.name ?? '');
  const [summaryAction, setSummaryAction] = useState<SummaryRowAction>(initialFields[0]?.summaryAction ?? 'none');
  const [fieldType, setFieldType] = useState<CustomFieldType>(initialFields[0]?.fieldType ?? 'text');
  const [formula, setFormula] = useState(initialFields[0]?.formula ?? '');
  const [activeInsertMenu, setActiveInsertMenu] = useState<'fields' | 'functions' | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const activePreviewTask = previewTask ?? project.tasks[0] ?? null;

  const selectField = (cf: CustomFieldDef) => {
    setEditingId(cf.fieldId);
    setName(cf.name);
    setSummaryAction(cf.summaryAction ?? 'none');
    setFieldType(cf.fieldType);
    setFormula(cf.formula);
    setSubmitError(null);
    setActiveInsertMenu(null);
  };

  const startNewField = () => {
    if (fields.length >= MAX_CUSTOM_FIELDS) return;
    setEditingId(null);
    setName('');
    setSummaryAction('none');
    setFieldType('text');
    setFormula('');
    setSubmitError(null);
    setActiveInsertMenu(null);
  };

  const deleteField = (fieldId: string) => {
    const next = fields.filter((f) => f.fieldId !== fieldId);
    setFields(next);
    if (origIds.has(fieldId)) {
      setRemovedIds((prev) => (prev.includes(fieldId) ? prev : [...prev, fieldId]));
    }
    setAddedIds((prev) => prev.filter((id) => id !== fieldId));
    if (editingId === fieldId) {
      if (next[0]) selectField(next[0]);
      else startNewField();
    }
  };

  const nameError = name.trim() || editingId !== null
    ? validateCustomFieldName(name, fields, editingId)
    : null;

  const formulaSyntaxError = formula.trim() ? validateFormulaSyntax(formula) : null;

  const previewResult = useMemo(() => {
    if (!formula.trim() || formulaSyntaxError || !activePreviewTask) return null;
    const temp: CustomFieldDef = {
      fieldId: editingId ?? '__preview__',
      name: name.trim() || 'Preview',
      fieldType,
      formula: formula.trim(),
      summaryAction,
    };
    return evaluateAndFormatCustomField(
      temp,
      activePreviewTask,
      { ...project, customFields: fields },
      durationUnit,
      workingTime.hoursPerDay,
      workingTime.daysPerWeek,
      workingTime.workingWeekdays,
    );
  }, [formula, formulaSyntaxError, activePreviewTask, editingId, name, fieldType, summaryAction, project, fields, durationUnit, workingTime]);

  const commitCurrentToList = (): { list: CustomFieldDef[]; added: string[] } | null => {
    const cleanedName = name.trim();
    const err = validateCustomFieldName(cleanedName, fields, editingId);
    if (err) {
      setSubmitError(err);
      return null;
    }
    const cleanedFormula = formula.trim();
    if (cleanedFormula) {
      const fErr = validateFormulaSyntax(cleanedFormula);
      if (fErr) {
        setSubmitError(`Formula error: ${fErr}`);
        return null;
      }
    }
    setSubmitError(null);
    if (editingId) {
      const updated = fields.map((f) =>
        f.fieldId === editingId
          ? { ...f, name: cleanedName, fieldType, formula: cleanedFormula, summaryAction }
          : f
      );
      setFields(updated);
      return { list: updated, added: addedIds };
    }
    if (fields.length >= MAX_CUSTOM_FIELDS) {
      setSubmitError(`Projects can have up to ${MAX_CUSTOM_FIELDS} Custom Fields.`);
      return null;
    }
    const newId = nextCustomFieldId(fields);
    const created: CustomFieldDef = {
      fieldId: newId,
      name: cleanedName,
      fieldType,
      formula: cleanedFormula,
      summaryAction,
    };
    const nextList = [...fields, created];
    const nextAdded = [...addedIds, newId];
    setFields(nextList);
    setAddedIds(nextAdded);
    setEditingId(newId);
    return { list: nextList, added: nextAdded };
  };

  const handleSaveAll = () => {
    const hasDraft = Boolean(name.trim() || formula.trim());
    const current = editingId ? fields.find((f) => f.fieldId === editingId) : null;
    const isDirty =
      hasDraft &&
      (!current ||
        current.name !== name.trim() ||
        current.fieldType !== fieldType ||
        (current.summaryAction ?? 'none') !== summaryAction ||
        current.formula !== formula.trim());

    if (isDirty) {
      const committed = commitCurrentToList();
      if (!committed) return;
      onSave(committed.list, committed.added, removedIds);
      return;
    }
    onSave(fields, addedIds, removedIds);
  };

  const insertToken = (snippet: string) => {
    setFormula((prev) => (prev ? `${prev}${snippet}` : snippet));
    setActiveInsertMenu(null);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ background: 'rgba(0,0,0,0.44)' }}
      onClick={onClose}
    >
      <div
        className="w-full max-w-4xl max-h-[90vh] rounded-lg border shadow-2xl overflow-hidden flex flex-col"
        style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="Custom Fields"
      >
        <div
          className="px-5 py-3 border-b flex items-center justify-between gap-3"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <span style={{ color: tokens.accent }}>
              <FunctionSquare className="w-5 h-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <h2 className="text-sm font-semibold">Custom Fields (Tasks Only)</h2>
              <p className="text-[11px] truncate" style={{ color: tokens.muted }}>
                Define up to {MAX_CUSTOM_FIELDS} task fields with Microsoft Project formula functions. Leading &ldquo;=&rdquo; is optional.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded hover:opacity-80 cursor-pointer"
            style={{ color: tokens.muted }}
            aria-label="Close"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex flex-1 min-h-0 overflow-hidden">
          {/* Left list */}
          <div
            className="w-64 shrink-0 border-r flex flex-col min-h-0"
            style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
          >
            <div className="px-3 py-2.5 border-b flex items-center justify-between text-xs" style={{ borderColor: tokens.border }}>
              <span className="font-semibold">Fields ({fields.length} / {MAX_CUSTOM_FIELDS})</span>
              <button
                type="button"
                disabled={fields.length >= MAX_CUSTOM_FIELDS}
                onClick={startNewField}
                className="inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium text-white cursor-pointer disabled:opacity-40"
                style={{ background: tokens.accent }}
              >
                <Plus className="w-3 h-3" aria-hidden="true" />
                New
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-2 space-y-1">
              {fields.length === 0 ? (
                <div className="px-2 py-6 text-center text-[11px]" style={{ color: tokens.muted }}>
                  No custom fields yet. Create up to {MAX_CUSTOM_FIELDS} task fields on the right.
                </div>
              ) : (
                fields.map((cf) => {
                  const selected = cf.fieldId === editingId;
                  return (
                    <div
                      key={cf.fieldId}
                      onClick={() => selectField(cf)}
                      className="px-2.5 py-2 rounded border cursor-pointer flex items-center justify-between gap-2 text-xs"
                      style={{
                        borderColor: selected ? tokens.accent : 'transparent',
                        background: selected ? tokens.surface : 'transparent',
                      }}
                    >
                      <div className="min-w-0">
                        <div className="font-medium truncate">{cf.name}</div>
                        <div className="text-[10px] capitalize" style={{ color: tokens.muted }}>
                          {cf.fieldType}
                        </div>
                      </div>
                      <button
                        type="button"
                        title="Delete custom field"
                        onClick={(e) => {
                          e.stopPropagation();
                          deleteField(cf.fieldId);
                        }}
                        className="p-1 rounded hover:opacity-80 cursor-pointer shrink-0"
                        style={{ color: tokens.muted }}
                      >
                        <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* Right editor */}
          <div className="flex-1 p-5 overflow-y-auto flex flex-col gap-3 min-w-0">
            <div className="space-y-3">
              <label className="space-y-1 text-xs block">
                <span className="font-semibold block">Custom Field Name</span>
                <input
                  type="text"
                  maxLength={50}
                  value={name}
                  onChange={(e) => {
                    setName(e.target.value);
                    setSubmitError(null);
                  }}
                  placeholder="e.g., Risk Score, Schedule Health, Target Date"
                  className="w-full px-2.5 py-1.5 rounded border text-xs"
                  style={{
                    background: tokens.surface,
                    borderColor: nameError ? '#C50F1F' : tokens.border,
                    color: tokens.text,
                  }}
                />
                {nameError && (
                  <span className="block text-[11px]" style={{ color: '#C50F1F' }}>
                    {nameError}
                  </span>
                )}
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-[1fr_160px] gap-3">
                <label className="space-y-1 text-xs">
                  <span className="font-semibold block">Summary Rows</span>
                  <select
                    value={summaryAction}
                    onChange={(e) => setSummaryAction(e.target.value as SummaryRowAction)}
                    title="Choose what to display on Summary (parent) rows for this custom field."
                    className="w-full px-2.5 py-1.5 rounded border text-xs"
                    style={{
                      background: tokens.surface,
                      borderColor: tokens.border,
                      color: tokens.text,
                    }}
                  >
                    {SUMMARY_ROW_ACTION_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-semibold block">Field Type</span>
                  <select
                    value={fieldType}
                    onChange={(e) => setFieldType(e.target.value as CustomFieldType)}
                    className="w-full px-2.5 py-1.5 rounded border text-xs"
                    style={{
                      background: tokens.surface,
                      borderColor: tokens.border,
                      color: tokens.text,
                    }}
                  >
                    {CUSTOM_FIELD_TYPE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            </div>

            <div className="space-y-1.5 flex-1 flex flex-col min-h-[220px] relative">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="text-xs font-semibold">Field Formula (leading &ldquo;=&rdquo; optional)</span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setActiveInsertMenu((m) => (m === 'fields' ? null : 'fields'))}
                    className="px-2 py-1 rounded border text-[11px] font-medium cursor-pointer hover:opacity-85"
                    style={{ background: tokens.surfaceAlt, borderColor: tokens.border, color: tokens.text }}
                  >
                    Insert Field ▾
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveInsertMenu((m) => (m === 'functions' ? null : 'functions'))}
                    className="px-2 py-1 rounded border text-[11px] font-medium cursor-pointer hover:opacity-85"
                    style={{ background: tokens.surfaceAlt, borderColor: tokens.border, color: tokens.text }}
                  >
                    Insert Function ▾
                  </button>
                </div>
              </div>

              {activeInsertMenu === 'fields' && (
                <div
                  className="p-2.5 rounded border text-[11px] flex flex-wrap gap-1.5"
                  style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
                >
                  {SUGGESTED_TASK_FIELDS.map((tok) => (
                    <button
                      key={tok}
                      type="button"
                      onClick={() => insertToken(tok)}
                      className="px-2 py-0.5 rounded border font-mono cursor-pointer hover:opacity-85"
                      style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
                    >
                      {tok}
                    </button>
                  ))}
                  {fields.map((cf) => (
                    <button
                      key={cf.fieldId}
                      type="button"
                      onClick={() => insertToken(`[${cf.name}]`)}
                      className="px-2 py-0.5 rounded border font-mono cursor-pointer hover:opacity-85"
                      style={{ background: tokens.surface, borderColor: tokens.accent, color: tokens.accent }}
                    >
                      [{cf.name}]
                    </button>
                  ))}
                </div>
              )}

              {activeInsertMenu === 'functions' && (
                <div
                  className="p-2.5 rounded border text-[11px] max-h-40 overflow-y-auto space-y-2"
                  style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
                >
                  {SUGGESTED_FUNCTIONS.map((group) => (
                    <div key={group.category} className="space-y-1">
                      <div className="font-semibold text-[10px] uppercase tracking-wide" style={{ color: tokens.muted }}>
                        {group.category}
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {group.items.map((fn) => (
                          <button
                            key={fn}
                            type="button"
                            onClick={() => insertToken(fn)}
                            className="px-1.5 py-0.5 rounded border font-mono text-[10.5px] cursor-pointer hover:opacity-85"
                            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
                          >
                            {fn}
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <textarea
                value={formula}
                onChange={(e) => {
                  setFormula(e.target.value);
                  setSubmitError(null);
                }}
                placeholder={
                  'Example:\nIIf([% Complete] = 100, "Done", IIf([Critical], "At Risk", "On Track"))\n\nOr with leading = (ignored in computation):\n=ProjDateDiff([Start], [Finish]) / [Minutes Per Day]'
                }
                className="flex-1 w-full min-h-[190px] p-3 rounded border font-mono text-xs resize-y leading-relaxed"
                style={{
                  background: tokens.surface,
                  borderColor: formulaSyntaxError ? '#C50F1F' : tokens.border,
                  color: tokens.text,
                }}
              />

              <div className="text-[11px] min-h-[18px]">
                {formulaSyntaxError ? (
                  <span style={{ color: '#C50F1F' }}>Formula error: {formulaSyntaxError}</span>
                ) : submitError ? (
                  <span style={{ color: '#C50F1F' }}>{submitError}</span>
                ) : !formula.trim() ? (
                  <span style={{ color: tokens.muted }}>
                    Blank formula is allowed — column displays empty/No values.
                  </span>
                ) : activePreviewTask ? (
                  <span style={{ color: '#1D6F42' }}>
                    Valid formula · Preview on &ldquo;{activePreviewTask.name}&rdquo;:{' '}
                    <strong>{previewResult || '(blank)'}</strong>
                  </span>
                ) : (
                  <span style={{ color: '#1D6F42' }}>Valid formula syntax.</span>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={commitCurrentToList}
                className="px-3 py-1.5 rounded border text-xs font-medium cursor-pointer hover:opacity-85"
                style={{ background: tokens.surfaceAlt, borderColor: tokens.border, color: tokens.text }}
              >
                {editingId ? 'Update Field' : 'Add Field'}
              </button>
              <span className="text-[11px]" style={{ color: tokens.muted }}>
                Supports Math, Conversion, Date/Time, Project Calendar, Text &amp; Conditional MS Project functions.
              </span>
            </div>
          </div>
        </div>

        <div
          className="px-5 py-3 border-t flex items-center justify-end gap-2"
          style={{ background: tokens.surfaceAlt, borderColor: tokens.border }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-1.5 text-xs rounded border cursor-pointer hover:opacity-85"
            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSaveAll}
            className="px-4 py-1.5 text-xs font-semibold rounded text-white cursor-pointer hover:opacity-90"
            style={{ background: tokens.accent }}
          >
            Save Changes
          </button>
        </div>
      </div>
    </div>
  );
}
