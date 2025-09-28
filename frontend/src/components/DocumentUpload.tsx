import React, { useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { documentsAPI, analysisAPI } from "../services/api";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "./ui/card";
import {
  Upload,
  FileText,
  CheckCircle,
  AlertCircle,
  X,
  Loader2,
} from "lucide-react";

interface UploadedFile {
  file: File;
  id: string;
  status: "pending" | "uploading" | "success" | "error" | "analyzing";
  progress: number;
  error?: string;
  documentId?: string;
  analysisId?: string;
}

const DocumentUpload: React.FC = () => {
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFiles(Array.from(e.dataTransfer.files));
    }
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      handleFiles(Array.from(e.target.files));
    }
  };

  const handleFiles = (newFiles: File[]) => {
    const validFiles = newFiles.filter((file) => {
      const validTypes = [
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      ];
      const maxSize = 100 * 1024 * 1024; // 100MB

      if (!validTypes.includes(file.type)) {
        alert(
          `File ${file.name} is not a supported format. Please upload PDF, DOC, or DOCX files.`
        );
        return false;
      }

      if (file.size > maxSize) {
        alert(`File ${file.name} is too large. Maximum size is 100MB.`);
        return false;
      }

      return true;
    });

    const newUploadedFiles: UploadedFile[] = validFiles.map((file) => ({
      file,
      id: Math.random().toString(36).substr(2, 9),
      status: "pending",
      progress: 0,
    }));

    setFiles((prev) => [...prev, ...newUploadedFiles]);
  };

  const uploadFile = async (uploadedFile: UploadedFile) => {
    try {
      // Update status to uploading
      setFiles((prev) =>
        prev.map((f) =>
          f.id === uploadedFile.id
            ? { ...f, status: "uploading", progress: 0 }
            : f
        )
      );

      // Simulate progress
      const progressInterval = setInterval(() => {
        setFiles((prev) =>
          prev.map((f) => {
            if (f.id === uploadedFile.id && f.status === "uploading") {
              const newProgress = Math.min(f.progress + 10, 90);
              return { ...f, progress: newProgress };
            }
            return f;
          })
        );
      }, 200);

      // Upload file
      const document = await documentsAPI.upload(uploadedFile.file);

      clearInterval(progressInterval);

      // Update status to success
      setFiles((prev) =>
        prev.map((f) =>
          f.id === uploadedFile.id
            ? {
                ...f,
                status: "success",
                progress: 100,
                documentId: document.id,
              }
            : f
        )
      );

      // Show success toast
      toast.success(`"${uploadedFile.file.name}" uploaded successfully!`, {
        duration: 3000,
      });
    } catch (error: any) {
      setFiles((prev) =>
        prev.map((f) =>
          f.id === uploadedFile.id
            ? {
                ...f,
                status: "error",
                error: error.response?.data?.detail || "Upload failed",
              }
            : f
        )
      );

      // Show error toast
      toast.error(
        `Failed to upload "${uploadedFile.file.name}": ${
          error.response?.data?.detail || "Upload failed"
        }`
      );
    }
  };

  const removeFile = (id: string) => {
    setFiles((prev) => prev.filter((f) => f.id !== id));
  };

  const uploadAllFiles = async () => {
    const pendingFiles = files.filter((f) => f.status === "pending");

    for (const file of pendingFiles) {
      await uploadFile(file);
    }
  };

  const startAnalysis = async (uploadedFile: UploadedFile) => {
    if (!uploadedFile.documentId) return;

    try {
      // Update status to analyzing
      setFiles((prev) =>
        prev.map((f) =>
          f.id === uploadedFile.id ? { ...f, status: "analyzing" } : f
        )
      );

      // Start analysis
      const analysis = await analysisAPI.analyze(
        uploadedFile.documentId,
        "Analyze this financial document and provide investment insights, risk assessment, and market recommendations."
      );

      // Update with analysis ID
      setFiles((prev) =>
        prev.map((f) =>
          f.id === uploadedFile.id ? { ...f, analysisId: analysis.id } : f
        )
      );

      // Show success toast
      toast.success("Analysis started successfully!", {
        duration: 3000,
        style: {
          background: "#10B981",
          color: "#fff",
        },
      });
      toast("You'll be notified when the analysis completes.", {
        duration: 3000,
        style: {
          background: "#6B7280",
          color: "#fff",
        },
      });

      // Navigate to analysis history
      navigate("/history");
    } catch (error: any) {
      setFiles((prev) =>
        prev.map((f) =>
          f.id === uploadedFile.id
            ? {
                ...f,
                status: "error",
                error: error.response?.data?.detail || "Analysis failed",
              }
            : f
        )
      );

      // Show error toast
      toast.error(
        error.response?.data?.detail ||
          "Failed to start analysis. Please try again."
      );
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  };

  const getStatusIcon = (status: UploadedFile["status"]) => {
    switch (status) {
      case "success":
        return <CheckCircle className="h-5 w-5 text-green-600" />;
      case "error":
        return <AlertCircle className="h-5 w-5 text-red-600" />;
      case "uploading":
        return <Loader2 className="h-5 w-5 text-blue-600 animate-spin" />;
      case "analyzing":
        return <Loader2 className="h-5 w-5 text-purple-600 animate-spin" />;
      default:
        return <FileText className="h-5 w-5 text-gray-400" />;
    }
  };

  const hasPendingFiles = files.some((f) => f.status === "pending");
  const hasUploadingFiles = files.some((f) => f.status === "uploading");

  return (
    <div className="w-full space-y-6 p-4">
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Upload Documents</h1>
        <p className="text-gray-600 mt-2">
          Upload financial documents for AI-powered analysis
        </p>
      </div>

      {/* Upload Area */}
      <Card>
        <CardHeader>
          <CardTitle>Upload Files</CardTitle>
          <CardDescription>
            Drag and drop files here, or click to select files. Supported
            formats: PDF, DOC, DOCX (max 100MB)
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div
            className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
              dragActive
                ? "border-primary bg-primary/5"
                : "border-gray-300 hover:border-gray-400"
            }`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
          >
            <Upload className="h-12 w-12 text-gray-400 mx-auto mb-4" />
            <p className="text-lg font-medium text-gray-900 mb-2">
              Drop files here or click to browse
            </p>
            <p className="text-gray-500 mb-4">
              PDF, DOC, DOCX files up to 100MB
            </p>
            <Button
              onClick={() => fileInputRef.current?.click()}
              variant="outline"
            >
              <Upload className="h-4 w-4 mr-2" />
              Choose Files
            </Button>
            <Input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.doc,.docx"
              onChange={handleFileInput}
              className="hidden"
            />
          </div>
        </CardContent>
      </Card>

      {/* File List */}
      {files.length > 0 && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Files ({files.length})</CardTitle>
                <CardDescription>
                  Review and upload your selected files
                </CardDescription>
              </div>
              {hasPendingFiles && (
                <Button onClick={uploadAllFiles} disabled={hasUploadingFiles}>
                  {hasUploadingFiles ? (
                    <>
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                      Uploading...
                    </>
                  ) : (
                    <>
                      <Upload className="h-4 w-4 mr-2" />
                      Upload All
                    </>
                  )}
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {files.map((uploadedFile) => (
                <div
                  key={uploadedFile.id}
                  className="flex items-center justify-between p-4 border rounded-lg"
                >
                  <div className="flex items-center space-x-3">
                    {getStatusIcon(uploadedFile.status)}
                    <div>
                      <p className="font-medium text-gray-900">
                        {uploadedFile.file.name}
                      </p>
                      <p className="text-sm text-gray-500">
                        {formatFileSize(uploadedFile.file.size)}
                      </p>
                      {uploadedFile.status === "uploading" && (
                        <div className="w-32 bg-gray-200 rounded-full h-2 mt-2">
                          <div
                            className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                            style={{ width: `${uploadedFile.progress}%` }}
                          />
                        </div>
                      )}
                      {uploadedFile.status === "analyzing" && (
                        <p className="text-sm text-purple-600 mt-1">
                          Starting AI analysis... Please wait while we process
                          your document.
                        </p>
                      )}
                      {uploadedFile.error && (
                        <p className="text-sm text-red-600 mt-1">
                          {uploadedFile.error}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center space-x-2">
                    {uploadedFile.status === "success" && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => startAnalysis(uploadedFile)}
                      >
                        <Loader2 className="h-4 w-4 mr-1" />
                        Start Analysis
                      </Button>
                    )}
                    {uploadedFile.status === "analyzing" && (
                      <Button variant="outline" size="sm" disabled>
                        <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                        Starting Analysis...
                      </Button>
                    )}
                    {uploadedFile.status === "pending" && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => uploadFile(uploadedFile)}
                        disabled={hasUploadingFiles}
                      >
                        Upload
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => removeFile(uploadedFile.id)}
                    >
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Instructions */}
      <Card>
        <CardHeader>
          <CardTitle>Upload Instructions</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-start space-x-3">
              <div className="flex-shrink-0 w-6 h-6 bg-blue-100 rounded-full flex items-center justify-center">
                <span className="text-sm font-medium text-blue-600">1</span>
              </div>
              <div>
                <h4 className="font-medium text-gray-900">Select Files</h4>
                <p className="text-sm text-gray-600">
                  Choose PDF, DOC, or DOCX files from your computer. Maximum
                  file size is 100MB.
                </p>
              </div>
            </div>

            <div className="flex items-start space-x-3">
              <div className="flex-shrink-0 w-6 h-6 bg-blue-100 rounded-full flex items-center justify-center">
                <span className="text-sm font-medium text-blue-600">2</span>
              </div>
              <div>
                <h4 className="font-medium text-gray-900">Upload Documents</h4>
                <p className="text-sm text-gray-600">
                  Click "Upload All" or upload files individually. You'll see
                  real-time progress.
                </p>
              </div>
            </div>

            <div className="flex items-start space-x-3">
              <div className="flex-shrink-0 w-6 h-6 bg-blue-100 rounded-full flex items-center justify-center">
                <span className="text-sm font-medium text-blue-600">3</span>
              </div>
              <div>
                <h4 className="font-medium text-gray-900">Start Analysis</h4>
                <p className="text-sm text-gray-600">
                  Click "Start Analysis" to begin AI-powered analysis. You'll be
                  redirected to the Analysis History page to monitor progress.
                </p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default DocumentUpload;
