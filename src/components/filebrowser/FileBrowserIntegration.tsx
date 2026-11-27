import { useState, useEffect, useCallback } from "react";
import {
  Folder,
  File,
  Upload,
  Download,
  Trash2,
  RefreshCw,
  ChevronRight,
  Home,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { apiClient } from "../../api/client";

interface FileBrowserIntegrationProps {
  onFileSelect?: (file: { path: string; name: string; size: number; isDir: boolean; modified: string; type: string }) => void;
  initialPath?: string;
}

const DOCUMENTS_API = "/api/v1/documents";

export default function FileBrowserIntegration({
  onFileSelect,
  initialPath = "/",
}: FileBrowserIntegrationProps) {
  const { user } = useAuth();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentPath, setCurrentPath] = useState(initialPath);
  const [files, setFiles] = useState<any[]>([]);
  const [uploading, setUploading] = useState(false);

  const authHeaders = (): HeadersInit => {
    const token = apiClient.getStoredLocalAuthToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  };

  const loadFiles = useCallback(async (path: string) => {
    setLoading(true);
    try {
      const resp = await fetch(`${DOCUMENTS_API}?path=${encodeURIComponent(path)}`, {
        headers: authHeaders(),
      });
      if (!resp.ok) throw new Error("Impossible de charger les fichiers");
      const fileList = await resp.json();
      setFiles(fileList);
    } catch {
      setError("Impossible de charger les fichiers.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user) {
      loadFiles(currentPath);
    }
  }, [user, currentPath, loadFiles]);

  const handleNavigate = (path: string) => {
    setCurrentPath(path);
  };

  const handleFileClick = (file: any) => {
    if (file.isDir) {
      handleNavigate(file.path);
    } else {
      onFileSelect?.(file);
    }
  };

  const handleDownload = async (file: any) => {
    try {
      const resp = await fetch(`${DOCUMENTS_API}/download/${encodeURIComponent(file.path)}`, {
        headers: authHeaders(),
      });
      if (!resp.ok) throw new Error("Download failed");
      const blob = await resp.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = file.name;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch {
      alert("Erreur lors du téléchargement");
    }
  };

  const handleDelete = async (file: any) => {
    if (!confirm(`Supprimer ${file.name} ?`)) return;
    try {
      const resp = await fetch(`${DOCUMENTS_API}/${encodeURIComponent(file.path)}`, {
        method: "DELETE",
        headers: authHeaders(),
      });
      if (!resp.ok) throw new Error("Delete failed");
      loadFiles(currentPath);
    } catch {
      alert("Erreur lors de la suppression");
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("path", currentPath);
      formData.append("file", file);
      const resp = await fetch(`${DOCUMENTS_API}/upload`, {
        method: "POST",
        headers: authHeaders(),
        body: formData,
      });
      if (!resp.ok) throw new Error("Upload failed");
      loadFiles(currentPath);
    } catch {
      alert("Erreur lors de l'upload");
    } finally {
      setUploading(false);
    }
  };

  const formatSize = (bytes: number): string => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + " " + sizes[i];
  };

  const formatDate = (dateString: string): string => {
    return new Date(dateString).toLocaleDateString("fr-FR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  // Accès restreint si utilisateur EGS non authentifié
  if (!user) {
    return (
      <div className="flex items-center justify-center h-96 bg-amber-50 rounded-xl border border-amber-200">
        <div className="text-center p-6">
          <h3 className="text-lg font-semibold text-amber-900 mb-2">
            Accès Restreint
          </h3>
          <p className="text-amber-700">
            Vous devez être connecté avec un compte EGS pour accéder aux
            documents.
          </p>
        </div>
      </div>
    );
  }

  // Interface de navigation des fichiers
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200">
      {/* En-tête */}
      <div className="p-4 border-b border-gray-200 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
            <Folder size={18} className="text-blue-600" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900">Fichiers</h3>
            <p className="text-xs text-gray-500">{currentPath}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => loadFiles(currentPath)}
            disabled={loading}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
            title="Rafraîchir"
          >
            <RefreshCw
              size={18}
              className={`text-gray-600 ${loading ? "animate-spin" : ""}`}
            />
          </button>
          <label
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors cursor-pointer"
            title="Uploader"
          >
            <Upload size={18} className="text-gray-600" />
            <input
              type="file"
              onChange={handleUpload}
              className="hidden"
              disabled={uploading}
            />
          </label>
        </div>
      </div>

      {/* Fil d'ariane */}
      <div className="p-3 bg-gray-50 border-b border-gray-200 flex items-center gap-2 text-sm">
        <button
          onClick={() => handleNavigate("/")}
          className="flex items-center gap-1 text-gray-600 hover:text-blue-600 transition-colors"
        >
          <Home size={16} />
          <span>Accueil</span>
        </button>
        {currentPath !== "/" && (
          <>
            <ChevronRight size={16} className="text-gray-400" />
            <span className="text-gray-900 font-medium">
              {currentPath.split("/").pop()}
            </span>
          </>
        )}
      </div>

      {/* Liste des fichiers */}
      <div className="divide-y divide-gray-100 max-h-96 overflow-y-auto">
        {loading && files.length === 0 ? (
          <div className="p-8 text-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto" />
            <p className="text-sm text-gray-500 mt-2">Chargement...</p>
          </div>
        ) : files.length === 0 ? (
          <div className="p-8 text-center text-gray-500">
            <Folder size={48} className="mx-auto mb-2 opacity-20" />
            <p>Ce dossier est vide</p>
          </div>
        ) : (
          files.map((file) => (
            <div
              key={file.path}
              className="p-3 hover:bg-gray-50 transition-colors flex items-center gap-3 group"
            >
              <button
                onClick={() => handleFileClick(file)}
                className="flex items-center gap-3 flex-1 text-left"
              >
                {file.isDir ? (
                  <Folder size={20} className="text-blue-500 flex-shrink-0" />
                ) : (
                  <File size={20} className="text-gray-400 flex-shrink-0" />
                )}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-gray-900 truncate">
                    {file.name}
                  </p>
                  <p className="text-xs text-gray-500">
                    {formatDate(file.modified)} •{" "}
                    {file.isDir ? "Dossier" : formatSize(file.size)}
                  </p>
                </div>
              </button>

              {!file.isDir && (
                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    onClick={() => handleDownload(file)}
                    className="p-1.5 hover:bg-blue-50 rounded transition-colors"
                    title="Télécharger"
                  >
                    <Download size={16} className="text-blue-600" />
                  </button>
                  <button
                    onClick={() => handleDelete(file)}
                    className="p-1.5 hover:bg-red-50 rounded transition-colors"
                    title="Supprimer"
                  >
                    <Trash2 size={16} className="text-red-600" />
                  </button>
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {uploading && (
        <div className="p-3 bg-blue-50 border-t border-blue-200 text-sm text-blue-700">
          Upload en cours...
        </div>
      )}
    </div>
  );
}
