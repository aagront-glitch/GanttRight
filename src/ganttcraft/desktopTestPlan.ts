export interface DesktopTestCase {
  id: string;
  title: string;
  steps: string;
  expected: string;
  version: 'Both' | '1.2.1';
}

export interface DesktopTestCategory {
  name: string;
  cases: DesktopTestCase[];
}

export const DESKTOP_TEST_CATEGORIES: DesktopTestCategory[] = [
  {
    name: '1. Startup, Splash Screen & Blank Workspace',
    cases: [
      {
        id: 'T-01',
        title: 'Splash screen appearance & timing',
        steps: 'Launch GanttRight Desktop (./run.sh or python -m ganttcraft). Observe the startup window.',
        expected: 'Rounded-corner #1D6F42 splash screen displays centered light-grey "Gantt" (upright) + "Right" (italic) + small superscript "™" above the app logo for ~6 seconds, then closes cleanly and brings the main window to the front.',
        version: '1.2.1',
      },
      {
        id: 'T-02',
        title: 'Blank project on startup',
        steps: 'Wait for the splash screen to close and inspect the Task Table, Gantt Chart, Task Information pane, and status bar.',
        expected: 'Opens to a blank "Untitled Project" with 0 tasks, 0 resources, no task selected in Task Information, and status bar showing "0 tasks · Blank project — add a task or open a schedule file".',
        version: '1.2.1',
      },
      {
        id: 'T-03',
        title: 'File → New resets workspace',
        steps: 'Open samples/sample_schedule.xml, make an edit, then click File → New.',
        expected: 'Workspace resets to a clean blank "Untitled Project", clears current file path / undo history / selected task, and returns to the Gantt Chart view.',
        version: '1.2.1',
      },
      {
        id: 'T-04',
        title: 'CLI file launch (.xml / .mpp / .mpx)',
        steps: 'Run ./run.sh samples/sample_schedule.xml (and repeat with a .mpp and .mpx file if available).',
        expected: 'Selected schedule loads automatically on startup and appears once the splash screen closes.',
        version: 'Both',
      },
    ],
  },
  {
    name: '2. File Open, Import, Save & Export',
    cases: [
      {
        id: 'T-05',
        title: 'Open bundled sample_schedule.xml',
        steps: 'Click File → Open (Ctrl+O) and select samples/sample_schedule.xml.',
        expected: 'Loads 12 tasks (with 3 summary phases & 2 milestones), 4 resources, 8 assignments, holidays, and critical path cleanly.',
        version: '1.2.1',
      },
      {
        id: 'T-06',
        title: 'MS Project 2007 XML round-trip',
        steps: 'Edit a task name, duration, constraint, and holiday; save with Ctrl+S; close & reopen the saved .xml file.',
        expected: 'All tasks, WBS levels, dependencies with lag/lead, constraints, resources, assignments, holidays, and baselines 0–9 round-trip intact.',
        version: 'Both',
      },
      {
        id: 'T-07',
        title: 'Direct .mpp (MPP14+) binary import',
        steps: 'Open a Project 2010–365 .mpp file via File → Open (without Java installed).',
        expected: 'Native pure-Python parser imports tasks, hierarchy, durations, priorities, constraints, dependencies, resources, assignments, and notes without Java or Node.js.',
        version: 'Both',
      },
      {
        id: 'T-08',
        title: 'Legacy .mpx import',
        steps: 'Open a .mpx file (e.g., tests/fixtures/sample_legacy.mpx) via File → Open.',
        expected: 'Project, resources, tasks, and dependencies load and schedule properly with no errors.',
        version: 'Both',
      },
      {
        id: 'T-09',
        title: 'CSV & PDF export',
        steps: 'Export CSV (Report tab / File → Export) and PDF report.',
        expected: 'CSV opens cleanly in a spreadsheet with populated columns and active duration units; PDF renders the schedule summary cleanly.',
        version: 'Both',
      },
      {
        id: 'T-10',
        title: 'Save Area metadata & Recent Files',
        steps: 'Save a project, rename it in File → Save, and check Recent Files.',
        expected: 'Active file path, last-saved timestamp, window title, QAT title, and Recent Files list all update immediately; double-clicking a recent file reopens it.',
        version: 'Both',
      },
    ],
  },
  {
    name: '3. Task Table, WBS Hierarchy & Direct Editing',
    cases: [
      {
        id: 'T-11',
        title: 'Insert Task & Milestone',
        steps: 'From a blank project, click Task → Insert Task twice and Insert Milestone once.',
        expected: 'New tasks appear with default duration (1d) and milestone appears as a 0d diamond on the Gantt chart.',
        version: 'Both',
      },
      {
        id: 'T-12',
        title: 'Inline Task Table editing',
        steps: 'Edit Task Name, Duration, % Complete, and Priority directly in the table.',
        expected: 'Gantt bars, progress fills, summary rollups, and Task Information fields update immediately.',
        version: 'Both',
      },
      {
        id: 'T-13',
        title: 'Indent / Outdent & WBS rollup',
        steps: 'Indent two tasks under a parent task, then outdent one back out.',
        expected: 'Parent becomes a bold summary task with automatic WBS numbering, bracket bar, rolled-up start/finish/duration/% complete.',
        version: 'Both',
      },
      {
        id: 'T-14',
        title: 'WBS 0 Project Summary Task',
        steps: 'Toggle "Show Project Summary Task" in File Settings → Task Table.',
        expected: 'Top summary row WBS 0 appears/disappears cleanly and table/Gantt rows remain aligned pixel-for-pixel.',
        version: 'Both',
      },
      {
        id: 'T-15',
        title: 'Delete tasks including the last task',
        steps: 'Delete a linked task, undo with Ctrl+Z, then delete tasks down to 0 tasks.',
        expected: 'Zero crash when deleting the last task; Task Information disables fields and displays "Select a task".',
        version: 'Both',
      },
      {
        id: 'T-16',
        title: 'Synchronized vertical scrolling',
        steps: 'Add 20+ tasks and scroll the Task Table and Gantt Chart vertically.',
        expected: 'Table rows and Gantt bars stay locked horizontally across all scroll positions.',
        version: 'Both',
      },
    ],
  },
  {
    name: '4. Task Information Pane (Regression Focus — Zero Crashes)',
    cases: [
      {
        id: 'T-17',
        title: 'Rapid tab switching (crash regression check)',
        steps: 'Open samples/sample_schedule.xml, select a task with predecessors and resources, and switch rapidly between General, Predecessors, and Resources 15+ times.',
        expected: 'Zero crashes, aborts, or console exceptions. Predecessors relationship dropdowns render abbreviated codes (FS/SS/FF/SF) cleanly on every repaint.',
        version: 'Both',
      },
      {
        id: 'T-18',
        title: 'Focus-loss tab switch while editing',
        steps: 'Type into Task Name (General), edit Lag (Predecessors), or change Units % (Resources) and immediately click another tab without pressing Enter.',
        expected: 'Edits commit cleanly with zero crash or widget-destroyed error.',
        version: 'Both',
      },
      {
        id: 'T-19',
        title: 'Quick close × button & re-open',
        steps: 'Click the small × button at the top-right corner of the Task Information header, then re-open via Task → Information and View → Details Pane.',
        expected: 'Pane closes immediately and re-opens smoothly with both ribbon toggles staying synchronized.',
        version: '1.2.1',
      },
      {
        id: 'T-20',
        title: 'Constraints & Constraint Date toggling',
        steps: 'On General tab, verify dropdown lists all 8 spelled-out constraints. Select ASAP, ALAP, then SNET, MSO, FNLT.',
        expected: 'Constraint Date is disabled/greyed out for ASAP & ALAP, enabled for all other constraints, and persists across task selection.',
        version: 'Both',
      },
      {
        id: 'T-21',
        title: 'Predecessors table layout & 5–30 row expansion',
        steps: 'Open Predecessors tab on a task with 0–2 links. Click "+ Add Row" repeatedly up to 30, then remove an extra empty row.',
        expected: 'Starts with 5 visible rows, grows up to a hard cap of 30 (button disables at 30 with limit message), and shrinks back down to min 5.',
        version: 'Both',
      },
      {
        id: 'T-22',
        title: 'Predecessor dropdowns, Task Name & Lag/Lead',
        steps: 'Select a predecessor ID, open the Type dropdown, pick SS/FF/SF, and enter lag values: 0d, 2d, and -1d.',
        expected: 'Self and already-linked IDs are excluded/disabled; Task Name auto-populates read-only; Type menu shows full label with abbreviation while closed cell shows only abbreviation; lag accepts negative, zero, and positive days.',
        version: 'Both',
      },
      {
        id: 'T-23',
        title: 'Resources tab 3–30 rows & duplicate guard',
        steps: 'Open Resources tab, verify 3 initial rows, assign a resource, change % units, verify same resource is disabled in other rows, and add/remove rows up to 30.',
        expected: 'Assignments update work/overallocation live, duplicate assignment is prevented, and every edit supports Ctrl+Z undo.',
        version: 'Both',
      },
      {
        id: 'T-24',
        title: 'Notes autosave across task switch',
        steps: 'Edit Notes text for Task A, wait ~1s (or switch tasks), then switch back to Task A.',
        expected: 'Notes save cleanly and remain attached to Task A without leaking into Task B.',
        version: 'Both',
      },
    ],
  },
  {
    name: '5. CPM Scheduling Engine, Critical Path & Baselines',
    cases: [
      {
        id: 'T-25',
        title: 'FS / SS / FF / SF & lag/lead math',
        steps: 'Create linked tasks using each relationship type with positive lag and negative lead.',
        expected: 'Start/Finish dates match expected working-day math and dependency connectors render behind bars/labels.',
        version: 'Both',
      },
      {
        id: 'T-26',
        title: 'Weekends & holiday skipping',
        steps: 'Schedule a 2-day task starting Friday across a weekend plus a custom Monday holiday added in Working Time.',
        expected: 'Task spans Friday to Tuesday (skipping Saturday, Sunday, and Monday holiday) with non-working shading shown on Gantt.',
        version: 'Both',
      },
      {
        id: 'T-27',
        title: 'Critical Path toggle',
        steps: 'Toggle View/Format Critical Path on and off.',
        expected: 'Zero-slack tasks and critical connectors highlight in critical color when enabled and return to normal color when disabled.',
        version: 'Both',
      },
      {
        id: 'T-28',
        title: 'Multiple Baselines (Main + 1–9)',
        steps: 'Open Project → Save Baseline. Save Main Baseline and Baseline 9 (selected task only), change a task duration, inspect ghost bars, then clear Main Baseline.',
        expected: 'Timestamps record accurately; ghost bars display when enabled; clearing Main Baseline preserves Baseline 9.',
        version: 'Both',
      },
    ],
  },
  {
    name: '6. Resource Leveling & Grouped Multi-Level Undo',
    cases: [
      {
        id: 'T-29',
        title: 'Resource overallocation detection & Level All',
        steps: 'Assign one Work resource at 100% to 3 overlapping tasks with different priorities (e.g., 800, 200, 100). Click Resource → Level All.',
        expected: 'Lower-priority conflicting tasks delay sequentially until overallocations drop to 0.',
        version: 'Both',
      },
      {
        id: 'T-30',
        title: 'Single Ctrl+Z undoes entire leveling run',
        steps: 'After Level All performs multiple shifts, press Ctrl+Z once, then Ctrl+Y once.',
        expected: 'One Undo reverts every delay shift from that run together; one Redo reapplies them identically.',
        version: 'Both',
      },
      {
        id: 'T-31',
        title: 'Clear Leveling Delays & Undo History jump-back',
        steps: 'Click Clear Leveling Delays, then open Help → Undo History and click an older step.',
        expected: 'Clear Leveling Delays appears as one grouped entry; Undo History jumps back multiple steps cleanly in one click.',
        version: 'Both',
      },
    ],
  },
  {
    name: '7. Customizations & File Settings',
    cases: [
      {
        id: 'T-32',
        title: 'Bar Colors, Styles & Theme fallback buttons',
        steps: 'Open File Settings → Bar Colors & Style. Adjust corner radius, bar height, 3D shading, right-side labels, and custom colors. Click a color\'s "Theme" button.',
        expected: 'Live preview updates immediately; custom overrides persist after OK; "Theme" button reverts only that color back to theme default.',
        version: 'Both',
      },
      {
        id: 'T-33',
        title: 'Synced dependency lines / arrows checkbox',
        steps: 'Toggle "Show dependency lines / arrows in Gantt chart" in Bar Colors & Style, switch to Gantt Display Area tab, then toggle it there and click OK.',
        expected: 'Both checkboxes stay synchronized; live preview updates immediately; turning off hides all arrows on the Gantt chart without deleting links.',
        version: '1.2.1',
      },
      {
        id: 'T-34',
        title: 'Task Table fonts, colors & alternating rows',
        steps: 'Customize font family, size, header bg/text, primary/alternate/summary row colors, and toggle alternating shading.',
        expected: 'Task Table and Gantt alternating row shading stay synchronized and persist across restart.',
        version: 'Both',
      },
      {
        id: 'T-35',
        title: 'Columns order, Duration Units & Row Height',
        steps: 'Reorder/hide columns, switch duration unit (Minutes/Hours/Days/Weeks), and adjust row height.',
        expected: 'Table headers/cells, Task Information duration field, and Gantt bar heights update together.',
        version: 'Both',
      },
      {
        id: 'T-36',
        title: 'Working Time shifts & holiday exceptions',
        steps: 'Change Start Date, Status Date, working weekdays, shift windows, and add/remove a custom holiday.',
        expected: 'Schedule recalculates dates accurately and Status Date vertical line moves accordingly.',
        version: 'Both',
      },
      {
        id: 'T-37',
        title: 'Ribbon customization, themes & KeyTips',
        steps: 'Open File → Options → Customize Ribbon. Reorder/hide tabs, create a custom tab, switch Colorful/Light/Dark themes, press Alt for KeyTips, restart app, then test Reset Defaults.',
        expected: 'All changes persist in ~/.config/ganttcraft/config.json; KeyTips display cleanly; Reset Defaults restores factory layout.',
        version: 'Both',
      },
    ],
  },
  {
    name: '8. Help Center, About This Release & Feedback',
    cases: [
      {
        id: 'T-38',
        title: 'Streamlined Help ribbon tab & F1',
        steps: 'Click the Help ribbon tab and verify button layout, then press F1.',
        expected: 'Help ribbon shows ONLY 3 equal-sized large buttons: Help Center, Undo History, and About (no Customizations/Shortcuts buttons on ribbon). F1 opens Help Center.',
        version: '1.2.1',
      },
      {
        id: 'T-39',
        title: 'Narrative Help submenus & Back button',
        steps: 'Click topics inside Getting Started, Customizations, Scheduling & Undo, and File Formats.',
        expected: 'Lists show clean titles only; selecting a topic opens a dedicated Narrative Help view with explanation, action link where applicable, and "← Back to Help Center" buttons.',
        version: '1.2.1',
      },
      {
        id: 'T-40',
        title: 'About This Release & live .mpp status',
        steps: 'Open Help Center → About This Release and File Formats & .mpp.',
        expected: 'About This Release summarizes 1.2.1 improvements over 1.1; File Formats displays accurate local .mpp backend status.',
        version: '1.2.1',
      },
      {
        id: 'T-41',
        title: 'Feedback links to GitHub Discussions',
        steps: 'Open Help Center → Feedback and click both buttons/links.',
        expected: 'Thank-you note and product overview display cleanly; New Ideas opens discussions/2 and Bugs & Fixes opens discussions/3 in default browser.',
        version: '1.2.1',
      },
    ],
  },
  {
    name: '9. Alternate Views, Zoom & Window Persistence',
    cases: [
      {
        id: 'T-42',
        title: 'All views with populated & blank projects',
        steps: 'Switch between Gantt Chart, Network Diagram, Resource Sheet, WBS View, and Report view using both ribbon buttons and status-bar icons.',
        expected: 'Every view renders cleanly with both sample_schedule.xml and a completely blank project (zero crashes).',
        version: 'Both',
      },
      {
        id: 'T-43',
        title: 'Zoom slider & Zoom In/Out',
        steps: 'Move the bottom zoom slider across 16–80 px/d and test ribbon Zoom In / Zoom Out.',
        expected: 'Timeline headers, gridlines, bars, and dependency lines rescale crisply without overlapping text.',
        version: 'Both',
      },
      {
        id: 'T-44',
        title: 'Window geometry & config persistence',
        steps: 'Resize window, close the app cleanly, and relaunch.',
        expected: 'App reopens with the previous window size and saved theme/settings intact.',
        version: 'Both',
      },
    ],
  },
];

export const TOTAL_DESKTOP_TEST_CASES = DESKTOP_TEST_CATEGORIES.reduce(
  (sum, cat) => sum + cat.cases.length,
  0,
);

export function buildDesktopTestPlanMarkdown(title = 'GanttRight Desktop Test Plan (v1.3.0 & v1.2.3)'): string {
  const lines: string[] = [
    `# ${title}`,
    '',
    `- **Generated:** ${new Date().toISOString().slice(0, 10)}`,
    `- **Target Archives:** \`GanttRight-1.3.0-linux-amd64.zip\` (latest baseline) & \`GanttRight-1.2.3-linux-amd64.zip\` (previous baseline)`,
    `- **Total Manual Test Cases:** ${TOTAL_DESKTOP_TEST_CASES}`,
    `- **Automated Suite Baseline:** \`python3 -m unittest discover -s tests -v\` (46/46 on 1.3.0, 38/38 on 1.2.3)`,
    '',
    '## Quick Setup',
    '```bash',
    'unzip GanttRight-1.3.0-linux-amd64.zip',
    'cd GanttRight-1.3.0-linux-amd64',
    'chmod +x run.sh ganttright packaging/build_appimage.sh',
    'python3 -m unittest discover -s tests -v',
    './ganttright info samples/sample_schedule.xml',
    './run.sh',
    '```',
    '',
    '---',
    '',
  ];

  for (const cat of DESKTOP_TEST_CATEGORIES) {
    lines.push(`## ${cat.name}`, '');
    lines.push('| Done | ID | Test Case | Version | Steps | Expected Result | Status / Notes |');
    lines.push('| :---: | :---: | --- | :---: | --- | --- | --- |');
    for (const tc of cat.cases) {
      const esc = (s: string) => s.replace(/\|/g, '\\|');
      lines.push(
        `| [ ] | ${tc.id} | **${esc(tc.title)}** | ${tc.version} | ${esc(tc.steps)} | ${esc(tc.expected)} | |`,
      );
    }
    lines.push('');
  }

  lines.push(
    '## Sign-Off',
    '',
    '- [ ] All automated tests passed',
    '- [ ] Zero crashes during Task Information tab switching (T-17, T-18)',
    '- [ ] All P0 import/export, leveling undo, and customization checks passed',
    '- [ ] Ready to baseline?  ☐ Yes  ☐ No (issues logged on GitHub Discussions #3)',
    '',
  );

  return lines.join('\n');
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function buildDesktopTestPlanHtml(title = 'GanttRight Desktop Test Plan (v1.3.0 & v1.2.3)'): string {
  const sectionsHtml = DESKTOP_TEST_CATEGORIES.map((cat) => {
    const rows = cat.cases
      .map(
        (tc) => `
        <tr>
          <td style="border:1px solid #cbd5e1;padding:6px;text-align:center;">&#9744;</td>
          <td style="border:1px solid #cbd5e1;padding:6px;font-family:monospace;white-space:nowrap;"><strong>${escapeHtml(tc.id)}</strong></td>
          <td style="border:1px solid #cbd5e1;padding:6px;"><strong>${escapeHtml(tc.title)}</strong></td>
          <td style="border:1px solid #cbd5e1;padding:6px;text-align:center;">${escapeHtml(tc.version)}</td>
          <td style="border:1px solid #cbd5e1;padding:6px;">${escapeHtml(tc.steps)}</td>
          <td style="border:1px solid #cbd5e1;padding:6px;">${escapeHtml(tc.expected)}</td>
          <td style="border:1px solid #cbd5e1;padding:6px;min-width:90px;"></td>
        </tr>`,
      )
      .join('');

    return `
      <h2 style="color:#1D6F42;margin-top:24px;margin-bottom:8px;">${escapeHtml(cat.name)}</h2>
      <table style="border-collapse:collapse;width:100%;font-size:10pt;">
        <thead>
          <tr style="background:#eef5f0;">
            <th style="border:1px solid #cbd5e1;padding:6px;">Done</th>
            <th style="border:1px solid #cbd5e1;padding:6px;">ID</th>
            <th style="border:1px solid #cbd5e1;padding:6px;">Test Case</th>
            <th style="border:1px solid #cbd5e1;padding:6px;">Version</th>
            <th style="border:1px solid #cbd5e1;padding:6px;">Steps</th>
            <th style="border:1px solid #cbd5e1;padding:6px;">Expected Result</th>
            <th style="border:1px solid #cbd5e1;padding:6px;">Status / Notes</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>`;
  }).join('');

  return `<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /><title>${escapeHtml(title)}</title></head>
<body style="font-family:Arial,sans-serif;color:#111827;line-height:1.45;">
  <h1 style="color:#1D6F42;margin-bottom:4px;">${escapeHtml(title)}</h1>
  <p style="color:#4b5563;font-size:10pt;margin-top:0;">
    Generated ${new Date().toISOString().slice(0, 10)} &middot;
    Target archives: <code>GanttRight-1.3.0-linux-amd64.zip</code> (latest baseline) &amp;
    <code>GanttRight-1.2.3-linux-amd64.zip</code> (previous baseline) &middot;
    ${TOTAL_DESKTOP_TEST_CASES} manual test cases
  </p>
  <p style="font-size:10pt;">
    <strong>Quick Setup:</strong>
    <code>unzip GanttRight-1.3.0-linux-amd64.zip &amp;&amp; cd GanttRight-1.3.0-linux-amd64 &amp;&amp; chmod +x run.sh ganttright packaging/build_appimage.sh &amp;&amp; python3 -m unittest discover -s tests -v &amp;&amp; ./run.sh</code>
  </p>
  ${sectionsHtml}
  <h2 style="color:#1D6F42;margin-top:24px;">Sign-Off</h2>
  <ul style="font-size:10pt;">
    <li>&#9744; All automated tests passed (46/46 on 1.3.0, 38/38 on 1.2.3)</li>
    <li>&#9744; Zero crashes during Task Information tab switching (T-17, T-18)</li>
    <li>&#9744; All import/export, leveling undo, and customization checks passed</li>
    <li>&#9744; Ready to baseline? &nbsp;&#9744; Yes &nbsp;&#9744; No (log bugs at https://github.com/aagront-glitch/GanttRight/discussions/3)</li>
  </ul>
</body>
</html>`;
}
