import { useCallback, useEffect, useState } from 'react';
import type { User } from 'firebase/auth';
import {
  Check,
  Copy,
  Download,
  ExternalLink,
  Folder,
  FolderOpen,
  Loader2,
  LogOut,
  RefreshCw,
  Search,
  Upload,
} from 'lucide-react';
import {
  DESKTOP_TEST_CATEGORIES,
  TOTAL_DESKTOP_TEST_CASES,
  buildDesktopTestPlanHtml,
  buildDesktopTestPlanMarkdown,
} from '../../ganttcraft/desktopTestPlan';
import {
  DriveApiError,
  getDriveAccessToken,
  googleDriveSignIn,
  googleDriveSignOut,
  initDriveAuth,
  listDriveFolders,
  uploadFileToDriveFolder,
  type DriveFolder,
  type UploadedDriveFile,
} from '../../ganttcraft/googleDrive';
import type { ThemeTokens } from '../../ganttcraft/types';

interface DesktopTestingDrivePanelProps {
  tokens: ThemeTokens;
  onNotify: (msg: string) => void;
}

type UploadFormat = 'google_doc' | 'markdown';

function GoogleSignInButton({
  onClick,
  disabled,
}: {
  onClick: () => void;
  disabled: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="inline-flex items-center gap-3 px-4 h-10 rounded border border-[#747775] bg-white text-[#1f1f1f] text-sm font-medium shadow-sm hover:bg-[#f8f9fa] disabled:opacity-60 cursor-pointer transition-colors"
    >
      <svg
        version="1.1"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 48 48"
        className="w-4 h-4 shrink-0"
        aria-hidden="true"
      >
        <path
          fill="#EA4335"
          d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
        />
        <path
          fill="#4285F4"
          d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
        />
        <path
          fill="#FBBC05"
          d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
        />
        <path
          fill="#34A853"
          d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
        />
        <path fill="none" d="M0 0h48v48H0z" />
      </svg>
      <span>{disabled ? 'Signing in…' : 'Sign in with Google'}</span>
    </button>
  );
}

export function DesktopTestingDrivePanel({ tokens, onNotify }: DesktopTestingDrivePanelProps) {
  const [isCheckingAuth, setIsCheckingAuth] = useState(true);
  const [needsAuth, setNeedsAuth] = useState(true);
  const [isLoggingIn, setIsLoggingIn] = useState(false);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);

  const [folders, setFolders] = useState<DriveFolder[]>([]);
  const [isLoadingFolders, setIsLoadingFolders] = useState(false);
  const [foldersError, setFoldersError] = useState<string | null>(null);
  const [folderSearch, setFolderSearch] = useState('');
  const [selectedFolder, setSelectedFolder] = useState<DriveFolder | null>(null);

  const [docTitle, setDocTitle] = useState('GanttRight Desktop Test Plan (v1.2.3 & v1.1)');
  const [uploadFormat, setUploadFormat] = useState<UploadFormat>('google_doc');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadedFile, setUploadedFile] = useState<UploadedDriveFile | null>(null);
  const [copiedMd, setCopiedMd] = useState(false);

  const fetchFolders = useCallback(async (token: string, search = '') => {
    setIsLoadingFolders(true);
    setFoldersError(null);
    try {
      const list = await listDriveFolders(token, { search });
      setFolders(list);
      setSelectedFolder((prev) => (prev && list.some((f) => f.id === prev.id) ? prev : null));
    } catch (err) {
      if (err instanceof DriveApiError && err.status === 401) {
        setAccessToken(null);
        setNeedsAuth(true);
        setAuthNotice('Your Google Drive session expired. Please sign in again.');
        setFolders([]);
      } else {
        setFoldersError(err instanceof Error ? err.message : 'Unable to load Google Drive folders.');
      }
    } finally {
      setIsLoadingFolders(false);
    }
  }, []);

  useEffect(() => {
    const unsubscribe = initDriveAuth(
      (signedInUser, token) => {
        setUser(signedInUser);
        setAccessToken(token);
        setNeedsAuth(false);
        setIsCheckingAuth(false);
        void fetchFolders(token);
      },
      () => {
        setUser(null);
        setAccessToken(null);
        setNeedsAuth(true);
        setIsCheckingAuth(false);
      },
    );
    return unsubscribe;
  }, [fetchFolders]);

  const handleLogin = async () => {
    setIsLoggingIn(true);
    setAuthNotice(null);
    setUploadError(null);
    try {
      const result = await googleDriveSignIn();
      setUser(result.user);
      setAccessToken(result.accessToken);
      setNeedsAuth(false);
      await fetchFolders(result.accessToken, folderSearch);
      onNotify('Connected to Google Drive');
    } catch {
      setAuthNotice('Sign-in was cancelled or blocked. Please allow pop-ups and try again.');
    } finally {
      setIsLoggingIn(false);
    }
  };

  const handleLogout = async () => {
    await googleDriveSignOut();
    setUser(null);
    setAccessToken(null);
    setNeedsAuth(true);
    setFolders([]);
    setSelectedFolder(null);
    setUploadedFile(null);
    onNotify('Disconnected from Google Drive');
  };

  const handleConfirmUpload = async () => {
    const token = accessToken ?? getDriveAccessToken();
    if (!token || !selectedFolder) {
      setConfirmOpen(false);
      setNeedsAuth(true);
      setAuthNotice('Please sign in to Google Drive before posting.');
      return;
    }
    const cleanTitle = docTitle.trim() || 'GanttRight Desktop Test Plan';
    setIsUploading(true);
    setUploadError(null);
    try {
      const uploaded =
        uploadFormat === 'google_doc'
          ? await uploadFileToDriveFolder(token, {
              folderId: selectedFolder.id,
              name: cleanTitle,
              sourceMimeType: 'text/html',
              targetMimeType: 'application/vnd.google-apps.document',
              content: buildDesktopTestPlanHtml(cleanTitle),
            })
          : await uploadFileToDriveFolder(token, {
              folderId: selectedFolder.id,
              name: cleanTitle.endsWith('.md') ? cleanTitle : `${cleanTitle}.md`,
              sourceMimeType: 'text/markdown',
              content: buildDesktopTestPlanMarkdown(cleanTitle),
            });
      setUploadedFile(uploaded);
      setConfirmOpen(false);
      onNotify(`Posted "${uploaded.name}" to ${selectedFolder.name}`);
    } catch (err) {
      setConfirmOpen(false);
      if (err instanceof DriveApiError && err.status === 401) {
        setAccessToken(null);
        setNeedsAuth(true);
        setAuthNotice('Your Google Drive session expired. Please sign in again.');
      } else {
        setUploadError(err instanceof Error ? err.message : 'Failed to post file to Google Drive.');
      }
    } finally {
      setIsUploading(false);
    }
  };

  const handleCopyMarkdown = async () => {
    await navigator.clipboard.writeText(buildDesktopTestPlanMarkdown(docTitle.trim() || undefined));
    setCopiedMd(true);
    onNotify('Copied desktop test plan (Markdown)');
    setTimeout(() => setCopiedMd(false), 1600);
  };

  const handleDownloadMarkdown = () => {
    const cleanTitle = (docTitle.trim() || 'GanttRight-Desktop-Test-Plan').replace(/[^a-zA-Z0-9._-]+/g, '_');
    const blob = new Blob([buildDesktopTestPlanMarkdown(docTitle.trim() || undefined)], {
      type: 'text/markdown;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = cleanTitle.endsWith('.md') ? cleanTitle : `${cleanTitle}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    onNotify('Downloaded Markdown test plan');
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Desktop Testing &amp; Google Drive</h1>
          <p className="text-sm mt-1" style={{ color: tokens.muted }}>
            Full {TOTAL_DESKTOP_TEST_CASES}-case manual test checklist covering GanttRight 1.2.3 (baselined) and 1.1
            (previous baseline), including regression checks for Usage grids, edge resizing, recovery, and column layout.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleCopyMarkdown}
            className="px-3 py-1.5 text-xs font-medium rounded border inline-flex items-center gap-1.5 cursor-pointer"
            style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
          >
            {copiedMd ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
            {copiedMd ? 'Copied' : 'Copy Markdown'}
          </button>
          <button
            type="button"
            onClick={handleDownloadMarkdown}
            className="px-3 py-1.5 text-xs font-medium rounded border inline-flex items-center gap-1.5 cursor-pointer"
            style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
          >
            <Download className="w-3.5 h-3.5" />
            Download .md
          </button>
        </div>
      </div>

      {/* Google Drive Connect / Folder Picker Card */}
      <div
        className="rounded-lg border p-5 space-y-4"
        style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
      >
        {isCheckingAuth ? (
          <div className="flex items-center gap-2.5 text-sm py-3" style={{ color: tokens.muted }}>
            <Loader2 className="w-4 h-4 animate-spin" />
            Checking Google Drive connection…
          </div>
        ) : needsAuth ? (
          <div className="space-y-3">
            <div>
              <h2 className="text-base font-semibold">Post This Test Plan to Your Google Drive Folder</h2>
              <p className="text-xs mt-1" style={{ color: tokens.muted }}>
                Sign in with Google to browse your existing Drive folders and upload the formatted test checklist
                directly into the folder you choose. Only folder metadata is read, and only the file you post is
                created.
              </p>
            </div>
            {authNotice && (
              <div className="text-xs px-3 py-2 rounded border border-amber-300 bg-amber-50 text-amber-900">
                {authNotice}
              </div>
            )}
            <GoogleSignInButton onClick={handleLogin} disabled={isLoggingIn} />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-sm font-semibold">Connected to Google Drive</div>
                <div className="text-xs" style={{ color: tokens.muted }}>
                  Signed in as {user?.displayName || user?.email || 'Google user'}
                  {user?.displayName && user?.email ? ` (${user.email})` : ''}
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="px-3 py-1.5 text-xs font-medium rounded border inline-flex items-center gap-1.5 cursor-pointer"
                style={{ borderColor: tokens.border, background: tokens.surface }}
              >
                <LogOut className="w-3.5 h-3.5" />
                Sign out
              </button>
            </div>

            {/* Search & Refresh */}
            <div className="flex flex-wrap gap-2">
              <div className="relative flex-1 min-w-[200px]">
                <Search
                  className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2"
                  style={{ color: tokens.muted }}
                />
                <input
                  type="text"
                  value={folderSearch}
                  onChange={(e) => setFolderSearch(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && accessToken) {
                      void fetchFolders(accessToken, folderSearch);
                    }
                  }}
                  placeholder="Filter Drive folders by name…"
                  className="w-full pl-8 pr-3 py-1.5 text-xs rounded border"
                  style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                />
              </div>
              <button
                type="button"
                onClick={() => accessToken && void fetchFolders(accessToken, folderSearch)}
                className="px-3 py-1.5 text-xs font-medium rounded border inline-flex items-center gap-1.5 cursor-pointer"
                style={{ borderColor: tokens.border, background: tokens.surface }}
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isLoadingFolders ? 'animate-spin' : ''}`} />
                {folderSearch.trim() ? 'Search' : 'Refresh'}
              </button>
            </div>

            {/* Folder List */}
            {foldersError ? (
              <div className="text-xs px-3 py-2.5 rounded border border-red-300 bg-red-50 text-red-900 flex items-center justify-between gap-3">
                <span>{foldersError}</span>
                <button
                  type="button"
                  onClick={() => accessToken && void fetchFolders(accessToken, folderSearch)}
                  className="underline font-semibold cursor-pointer"
                >
                  Retry
                </button>
              </div>
            ) : isLoadingFolders ? (
              <div className="space-y-2 py-2">
                {[0, 1, 2].map((i) => (
                  <div
                    key={i}
                    className="h-9 rounded animate-pulse"
                    style={{ background: tokens.hover }}
                  />
                ))}
              </div>
            ) : folders.length === 0 ? (
              <div
                className="text-xs py-6 text-center rounded border border-dashed"
                style={{ borderColor: tokens.border, color: tokens.muted }}
              >
                {folderSearch.trim()
                  ? `No Google Drive folders matched "${folderSearch.trim()}".`
                  : 'No folders found in your Google Drive yet.'}
              </div>
            ) : (
              <div
                className="max-h-56 overflow-auto rounded border divide-y"
                style={{ borderColor: tokens.border, background: tokens.surface }}
              >
                {folders.map((folder) => {
                  const isSelected = selectedFolder?.id === folder.id;
                  return (
                    <button
                      key={folder.id}
                      type="button"
                      onClick={() => setSelectedFolder(folder)}
                      className="w-full px-3 py-2 text-left text-xs flex items-center justify-between gap-3 cursor-pointer"
                      style={{
                        background: isSelected ? tokens.hover : 'transparent',
                        fontWeight: isSelected ? 700 : 400,
                      }}
                    >
                      <span className="inline-flex items-center gap-2 min-w-0">
                        {isSelected ? (
                          <FolderOpen className="w-4 h-4 shrink-0" style={{ color: tokens.accent }} />
                        ) : (
                          <Folder className="w-4 h-4 shrink-0" style={{ color: tokens.muted }} />
                        )}
                        <span className="truncate">{folder.name}</span>
                      </span>
                      {folder.modifiedTime && (
                        <span className="text-[11px] shrink-0" style={{ color: tokens.muted }}>
                          {new Date(folder.modifiedTime).toLocaleDateString()}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            )}

            {/* File name, format, and Post action */}
            <div className="grid grid-cols-1 md:grid-cols-[1fr_180px_auto] gap-3 items-end">
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: tokens.muted }}>
                  Document Title
                </label>
                <input
                  type="text"
                  value={docTitle}
                  onChange={(e) => setDocTitle(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded border"
                  style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1" style={{ color: tokens.muted }}>
                  Save As
                </label>
                <select
                  value={uploadFormat}
                  onChange={(e) => setUploadFormat(e.target.value as UploadFormat)}
                  className="w-full px-2.5 py-1.5 text-xs rounded border"
                  style={{ borderColor: tokens.border, background: tokens.surface, color: tokens.text }}
                >
                  <option value="google_doc">Google Doc (formatted)</option>
                  <option value="markdown">Markdown (.md)</option>
                </select>
              </div>
              <button
                type="button"
                disabled={!selectedFolder || isUploading}
                onClick={() => setConfirmOpen(true)}
                className="px-4 py-1.5 text-xs font-semibold rounded text-white inline-flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer h-[30px]"
                style={{ background: tokens.accent }}
              >
                <Upload className="w-3.5 h-3.5" />
                Post to Folder
              </button>
            </div>

            {selectedFolder && (
              <div className="text-[11px]" style={{ color: tokens.muted }}>
                Selected destination: <strong>{selectedFolder.name}</strong>
              </div>
            )}

            {uploadError && (
              <div className="text-xs px-3 py-2 rounded border border-red-300 bg-red-50 text-red-900">
                {uploadError}
              </div>
            )}

            {uploadedFile && (
              <div
                className="text-xs px-3.5 py-2.5 rounded border flex flex-wrap items-center justify-between gap-2"
                style={{ borderColor: tokens.accent, background: tokens.surface }}
              >
                <span>
                  Posted <strong>{uploadedFile.name}</strong> successfully.
                </span>
                {uploadedFile.webViewLink && (
                  <a
                    href={uploadedFile.webViewLink}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-semibold underline"
                    style={{ color: tokens.accent }}
                  >
                    Open in Google Drive
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Preview of all test categories */}
      <div className="space-y-4">
        <h2 className="text-lg font-bold">Desktop Test Checklist Preview ({TOTAL_DESKTOP_TEST_CASES} Cases)</h2>
        {DESKTOP_TEST_CATEGORIES.map((category) => (
          <div
            key={category.name}
            className="rounded-lg border overflow-hidden"
            style={{ borderColor: tokens.border }}
          >
            <div
              className="px-4 py-2 text-sm font-semibold border-b"
              style={{ borderColor: tokens.border, background: tokens.surfaceAlt }}
            >
              {category.name}
            </div>
            <div className="divide-y" style={{ borderColor: tokens.border }}>
              {category.cases.map((tc) => (
                <div key={tc.id} className="px-4 py-2.5 text-xs grid grid-cols-1 md:grid-cols-[54px_190px_1fr_56px] gap-2">
                  <div className="font-mono font-bold" style={{ color: tokens.accent }}>
                    {tc.id}
                  </div>
                  <div className="font-semibold">{tc.title}</div>
                  <div className="space-y-0.5" style={{ color: tokens.muted }}>
                    <div>
                      <strong style={{ color: tokens.text }}>Steps:</strong> {tc.steps}
                    </div>
                    <div>
                      <strong style={{ color: tokens.text }}>Expected:</strong> {tc.expected}
                    </div>
                  </div>
                  <div className="text-[11px] font-mono md:text-right" style={{ color: tokens.muted }}>
                    {tc.version}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Explicit confirmation dialog before creating file in Google Drive */}
      {confirmOpen && selectedFolder && (
        <div className="fixed inset-0 z-50 bg-black/45 flex items-center justify-center p-4">
          <div
            className="w-full max-w-md rounded-lg border shadow-xl p-5 space-y-4"
            style={{ background: tokens.surface, borderColor: tokens.border, color: tokens.text }}
          >
            <h3 className="text-base font-bold">Post Test Plan to Google Drive?</h3>
            <p className="text-xs leading-relaxed" style={{ color: tokens.muted }}>
              Create a new{' '}
              <strong style={{ color: tokens.text }}>
                {uploadFormat === 'google_doc' ? 'Google Doc' : 'Markdown (.md) file'}
              </strong>{' '}
              named <strong style={{ color: tokens.text }}>{docTitle.trim() || 'GanttRight Desktop Test Plan'}</strong>{' '}
              containing all {TOTAL_DESKTOP_TEST_CASES} desktop test cases inside your Google Drive folder{' '}
              <strong style={{ color: tokens.text }}>{selectedFolder.name}</strong>?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                disabled={isUploading}
                onClick={() => setConfirmOpen(false)}
                className="px-3.5 py-1.5 text-xs font-medium rounded border cursor-pointer"
                style={{ borderColor: tokens.border }}
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isUploading}
                onClick={() => void handleConfirmUpload()}
                className="px-3.5 py-1.5 text-xs font-semibold rounded text-white inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
                style={{ background: tokens.accent }}
              >
                {isUploading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                {isUploading ? 'Posting…' : 'Confirm & Post'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
