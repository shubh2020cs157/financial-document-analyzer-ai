import React, { useState, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { documentsAPI, analysisAPI, Analysis, Document } from "../services/api";
import { formatToIST, formatDuration } from "../utils/timeUtils";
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
  Search,
  FileText,
  Clock,
  CheckCircle,
  XCircle,
  Loader2,
  Download,
  Eye,
  Calendar,
  Filter,
  RefreshCw,
  X,
  Trash2,
} from "lucide-react";

const AnalysisHistory: React.FC = () => {
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [selectedAnalysis, setSelectedAnalysis] = useState<Analysis | null>(
    null
  );
  const [refreshing, setRefreshing] = useState(false);
  const [deletingAnalysis, setDeletingAnalysis] = useState<string | null>(null);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [analysisToDelete, setAnalysisToDelete] = useState<Analysis | null>(
    null
  );
  const [deleteConfirmationText, setDeleteConfirmationText] = useState("");
  const [previousAnalyses, setPreviousAnalyses] = useState<Analysis[]>([]);

  const fetchData = useCallback(
    async (showRefreshing = false) => {
      try {
        if (showRefreshing) setRefreshing(true);
        const [analysesData, documentsData] = await Promise.all([
          analysisAPI.list(),
          documentsAPI.list(),
        ]);

        // Check for newly completed analyses
        if (previousAnalyses.length > 0) {
          analysesData.forEach((currentAnalysis) => {
            const previousAnalysis = previousAnalyses.find(
              (prev) => prev.id === currentAnalysis.id
            );

            if (
              previousAnalysis &&
              previousAnalysis.status === "processing" &&
              currentAnalysis.status === "completed"
            ) {
              const documentName = getDocumentName(currentAnalysis.document_id);
              toast.success(`Analysis completed for "${documentName}"!`, {
                duration: 4000,
                style: {
                  background: "#10B981",
                  color: "#fff",
                },
              });
            }
          });
        }

        setPreviousAnalyses(analysesData);
        setAnalyses(analysesData);
        setDocuments(documentsData);
      } catch (error) {
        console.error("Failed to fetch data:", error);
      } finally {
        setLoading(false);
        if (showRefreshing) setRefreshing(false);
      }
    },
    [previousAnalyses]
  );

  useEffect(() => {
    fetchData();

    // Poll for updates every 5 seconds if there are pending/processing analyses
    const interval = setInterval(() => {
      const hasPendingAnalyses = analyses.some(
        (analysis) =>
          analysis.status === "pending" || analysis.status === "processing"
      );

      if (hasPendingAnalyses) {
        fetchData();
      }
    }, 5000);

    return () => clearInterval(interval);
  }, [analyses, fetchData]);

  const getDocumentName = (documentId: string) => {
    const document = documents.find((d) => d.id === documentId);
    return document?.original_filename || "Unknown Document";
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle className="h-5 w-5 text-green-600" />;
      case "failed":
        return <XCircle className="h-5 w-5 text-red-600" />;
      case "processing":
        return <Loader2 className="h-5 w-5 text-blue-600 animate-spin" />;
      default:
        return <Clock className="h-5 w-5 text-orange-600" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "completed":
        return "bg-green-100 text-green-800";
      case "failed":
        return "bg-red-100 text-red-800";
      case "processing":
        return "bg-blue-100 text-blue-800";
      default:
        return "bg-orange-100 text-orange-800";
    }
  };

  const formatDate = (dateString: string) => {
    return formatToIST(dateString);
  };

  const filteredAnalyses = analyses.filter((analysis) => {
    const matchesSearch =
      analysis.query.toLowerCase().includes(searchTerm.toLowerCase()) ||
      getDocumentName(analysis.document_id)
        .toLowerCase()
        .includes(searchTerm.toLowerCase());
    const matchesStatus =
      statusFilter === "all" || analysis.status === statusFilter;

    return matchesSearch && matchesStatus;
  });

  const exportAnalysis = (analysis: Analysis) => {
    const data = {
      id: analysis.id,
      document: getDocumentName(analysis.document_id),
      query: analysis.query,
      status: analysis.status,
      result: analysis.result,
      created_at: analysis.created_at,
      completed_at: analysis.completed_at,
      processing_time: analysis.processing_time,
    };

    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `analysis-${analysis.id}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const openDeleteModal = (analysis: Analysis) => {
    setAnalysisToDelete(analysis);
    setShowDeleteModal(true);
    setDeleteConfirmationText("");
  };

  const closeDeleteModal = () => {
    setShowDeleteModal(false);
    setAnalysisToDelete(null);
    setDeleteConfirmationText("");
  };

  const confirmDelete = async () => {
    if (!analysisToDelete || deleteConfirmationText !== "DELETE") {
      return;
    }

    try {
      setDeletingAnalysis(analysisToDelete.id);
      const result = await analysisAPI.delete(analysisToDelete.id);

      // Remove the analysis from the local state
      setAnalyses((prev) =>
        prev.filter((analysis) => analysis.id !== analysisToDelete.id)
      );

      // Close modal if the deleted analysis was selected
      if (selectedAnalysis?.id === analysisToDelete.id) {
        setSelectedAnalysis(null);
      }

      closeDeleteModal();

      // Show success message with details
      const deletedItems = result.deleted_items || ["analysis"];
      if (deletedItems.includes("document")) {
        toast.success("Analysis and document deleted successfully!", {
          duration: 4000,
          style: {
            background: "#10B981",
            color: "#fff",
          },
        });
        toast(
          "The document was also deleted because no other analyses reference it.",
          {
            duration: 3000,
            style: {
              background: "#6B7280",
              color: "#fff",
            },
          }
        );
      } else {
        toast.success("Analysis deleted successfully!", {
          duration: 3000,
        });
        toast(
          "The document was kept because other analyses still reference it.",
          {
            duration: 3000,
            style: {
              background: "#6B7280",
              color: "#fff",
            },
          }
        );
      }
    } catch (error: any) {
      console.error("Failed to delete analysis:", error);
      toast.error(
        error.response?.data?.detail ||
          "Failed to delete analysis. Please try again."
      );
    } finally {
      setDeletingAnalysis(null);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-64 space-y-4">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary"></div>
        <div className="text-center">
          <p className="text-lg font-medium text-gray-900">Loading........</p>
          <p className="text-sm text-gray-600">
            Please wait while we fetch your analysis results...
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full space-y-6 p-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Analysis History</h1>
          <p className="text-gray-600 mt-2">
            Review and manage your document analysis results
          </p>
        </div>
        <Button
          variant="outline"
          onClick={() => fetchData(true)}
          disabled={refreshing}
        >
          <RefreshCw
            className={`h-4 w-4 mr-2 ${refreshing ? "animate-spin" : ""}`}
          />
          Refresh
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-6">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="flex-1">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
                <Input
                  placeholder="Search analyses or documents..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="pl-10"
                />
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Filter className="h-4 w-4 text-gray-400" />
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3 py-2 border border-input bg-background rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-ring"
              >
                <option value="all">All Status</option>
                <option value="completed">Completed</option>
                <option value="processing">Processing</option>
                <option value="pending">Pending</option>
                <option value="failed">Failed</option>
              </select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Analysis List */}
      <div className="space-y-4">
        {filteredAnalyses.length === 0 ? (
          <Card>
            <CardContent className="p-12 text-center">
              <FileText className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                {analyses.length === 0
                  ? "No analyses yet"
                  : "No matching analyses"}
              </h3>
              <p className="text-gray-500 mb-6">
                {analyses.length === 0
                  ? "Upload and analyze your first document to see results here."
                  : "Try adjusting your search or filter criteria."}
              </p>
              {analyses.length === 0 && (
                <Link to="/upload">
                  <Button>
                    <FileText className="h-4 w-4 mr-2" />
                    Upload Document
                  </Button>
                </Link>
              )}
            </CardContent>
          </Card>
        ) : (
          filteredAnalyses.map((analysis) => (
            <Card key={analysis.id}>
              <CardContent className="p-6">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-2">
                      {getStatusIcon(analysis.status)}
                      <h3 className="text-lg font-semibold text-gray-900">
                        {getDocumentName(analysis.document_id)}
                      </h3>
                      <span
                        className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(
                          analysis.status
                        )}`}
                      >
                        {analysis.status}
                      </span>
                    </div>

                    <p className="text-gray-600 mb-3">
                      <strong>Query:</strong> {analysis.query}
                    </p>

                    <div className="flex items-center gap-6 text-sm text-gray-500">
                      <div className="flex items-center gap-1">
                        <Calendar className="h-4 w-4" />
                        {formatDate(analysis.created_at)}
                      </div>
                      {analysis.processing_time && (
                        <div className="flex items-center gap-1">
                          <Clock className="h-4 w-4" />
                          {formatDuration(analysis.processing_time)}
                        </div>
                      )}
                    </div>

                    {analysis.error_message && (
                      <div className="mt-3 p-3 bg-red-50 border border-red-200 rounded-md">
                        <p className="text-sm text-red-800">
                          <strong>Error:</strong> {analysis.error_message}
                        </p>
                      </div>
                    )}

                    {analysis.status === "pending" && (
                      <div className="mt-3 p-4 bg-blue-50 border border-blue-200 rounded-md">
                        <div className="flex items-start">
                          <Loader2 className="h-5 w-5 text-blue-600 animate-spin mr-3 mt-0.5" />
                          <div>
                            <p className="text-sm font-medium text-blue-800 mb-1">
                              Analysis Queued
                            </p>
                            <p className="text-sm text-blue-700">
                              Please wait while we prepare your document for
                              analysis. Your request is in the queue and will be
                              processed shortly.
                            </p>
                          </div>
                        </div>
                      </div>
                    )}

                    {analysis.status === "processing" && (
                      <div className="mt-3 p-4 bg-purple-50 border border-purple-200 rounded-md">
                        <div className="flex items-start">
                          <Loader2 className="h-5 w-5 text-purple-600 animate-spin mr-3 mt-0.5" />
                          <div>
                            <p className="text-sm font-medium text-purple-800 mb-1">
                              Analyzing Your Document
                            </p>
                            <p className="text-sm text-purple-700">
                              Please wait while our AI agents analyze your
                              financial document. We're extracting insights,
                              assessing risks, and generating investment
                              recommendations. This typically takes 1-2 minutes.
                            </p>
                          </div>
                        </div>
                      </div>
                    )}

                    {analysis.result && (
                      <div className="mt-3 p-3 bg-green-50 border border-green-200 rounded-md">
                        <p className="text-sm text-green-800">
                          <strong>Analysis completed successfully!</strong>
                        </p>
                      </div>
                    )}
                  </div>

                  <div className="flex items-center gap-2 ml-4">
                    {analysis.status === "completed" && (
                      <>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setSelectedAnalysis(analysis)}
                        >
                          <Eye className="h-4 w-4 mr-1" />
                          View
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => exportAnalysis(analysis)}
                        >
                          <Download className="h-4 w-4 mr-1" />
                          Export
                        </Button>
                      </>
                    )}
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openDeleteModal(analysis)}
                      disabled={deletingAnalysis === analysis.id}
                      className="text-red-600 hover:text-red-700 hover:bg-red-50 border-red-200"
                    >
                      {deletingAnalysis === analysis.id ? (
                        <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                      ) : (
                        <Trash2 className="h-4 w-4 mr-1" />
                      )}
                      {deletingAnalysis === analysis.id
                        ? "Deleting..."
                        : "Delete"}
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>

      {/* Analysis Detail Modal */}
      {selectedAnalysis && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <Card className="max-w-4xl w-full max-h-[80vh] overflow-y-auto">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Analysis Results</CardTitle>
                  <CardDescription>
                    {getDocumentName(selectedAnalysis.document_id)}
                  </CardDescription>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => setSelectedAnalysis(null)}
                  className="text-red-600 hover:text-red-700 hover:bg-red-50"
                >
                  <X className="h-5 w-5" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <h4 className="font-medium text-gray-900 mb-2">Query</h4>
                <p className="text-gray-600">{selectedAnalysis.query}</p>
              </div>

              <div>
                <h4 className="font-medium text-gray-900 mb-2">
                  Analysis Result
                </h4>
                <div className="bg-gray-50 p-4 rounded-md">
                  <pre className="whitespace-pre-wrap text-sm text-gray-800">
                    {selectedAnalysis.result?.analysis ||
                      "No analysis result available"}
                  </pre>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="font-medium text-gray-900">Status:</span>
                  <span
                    className={`ml-2 px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(
                      selectedAnalysis.status
                    )}`}
                  >
                    {selectedAnalysis.status}
                  </span>
                </div>
                <div>
                  <span className="font-medium text-gray-900">
                    Processing Time:
                  </span>
                  <span className="ml-2 text-gray-600">
                    {formatDuration(selectedAnalysis.processing_time)}
                  </span>
                </div>
                <div>
                  <span className="font-medium text-gray-900">Created:</span>
                  <span className="ml-2 text-gray-600">
                    {formatDate(selectedAnalysis.created_at)}
                  </span>
                </div>
                {selectedAnalysis.completed_at && (
                  <div>
                    <span className="font-medium text-gray-900">
                      Completed:
                    </span>
                    <span className="ml-2 text-gray-600">
                      {formatDate(selectedAnalysis.completed_at)}
                    </span>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {showDeleteModal && analysisToDelete && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <Card className="max-w-md w-full">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-red-600">
                    Delete Analysis
                  </CardTitle>
                  <CardDescription>
                    This action cannot be undone
                  </CardDescription>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={closeDeleteModal}
                  className="text-gray-400 hover:text-gray-600"
                >
                  <X className="h-5 w-5" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="p-4 bg-red-50 border border-red-200 rounded-md">
                <div className="flex items-start">
                  <Trash2 className="h-5 w-5 text-red-600 mr-3 mt-0.5" />
                  <div>
                    <p className="text-sm font-medium text-red-800 mb-1">
                      Are you sure you want to delete this analysis?
                    </p>
                    <p className="text-sm text-red-700">
                      <strong>Document:</strong>{" "}
                      {getDocumentName(analysisToDelete.document_id)}
                    </p>
                    <p className="text-sm text-red-700">
                      <strong>Query:</strong> {analysisToDelete.query}
                    </p>
                    <p className="text-xs text-red-600 mt-2 p-2 bg-red-100 rounded">
                      <strong>Note:</strong> If this is the only analysis for
                      this document, the document will also be deleted.
                    </p>
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Type <span className="font-bold text-red-600">DELETE</span> to
                  confirm:
                </label>
                <Input
                  value={deleteConfirmationText}
                  onChange={(e) => setDeleteConfirmationText(e.target.value)}
                  placeholder="Type DELETE to confirm"
                  className="border-red-200 focus:border-red-500 focus:ring-red-500"
                />
              </div>

              <div className="flex justify-end space-x-3 pt-4">
                <Button
                  variant="outline"
                  onClick={closeDeleteModal}
                  disabled={deletingAnalysis === analysisToDelete.id}
                >
                  Cancel
                </Button>
                <Button
                  variant="destructive"
                  onClick={confirmDelete}
                  disabled={
                    deleteConfirmationText !== "DELETE" ||
                    deletingAnalysis === analysisToDelete.id
                  }
                >
                  {deletingAnalysis === analysisToDelete.id ? (
                    <>
                      <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                      Deleting...
                    </>
                  ) : (
                    <>
                      <Trash2 className="h-4 w-4 mr-2" />
                      Delete Analysis
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
};

export default AnalysisHistory;
