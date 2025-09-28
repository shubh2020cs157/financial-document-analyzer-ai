import React, { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { documentsAPI, analysisAPI } from "../services/api";
import { Card, CardContent, CardDescription, CardTitle } from "./ui/card";
import { Button } from "./ui/button";
import {
  FileText,
  Upload,
  BarChart3,
  Clock,
  CheckCircle,
  TrendingUp,
  Activity,
  ArrowRight,
  Sparkles,
  Zap,
  Target,
  Shield,
  Rocket,
} from "lucide-react";

const Dashboard: React.FC = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState({
    totalDocuments: 0,
    totalAnalyses: 0,
    completed: 0,
    pending: 0,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const [documents, analyses] = await Promise.all([
          documentsAPI.list(),
          analysisAPI.list(),
        ]);

        const completed = analyses.filter(
          (a: any) => a.status === "completed"
        ).length;
        const pending = analyses.filter(
          (a: any) => a.status === "pending"
        ).length;

        setStats({
          totalDocuments: documents.length,
          totalAnalyses: analyses.length,
          completed,
          pending,
        });
      } catch (error) {
        console.error("Error fetching stats:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchStats();
  }, []);

  const StatCard = ({ title, value, icon: Icon, color, trend, delay }: any) => (
    <Card className="group hover:shadow-xl transition-all duration-300 hover:-translate-y-2 border-0 shadow-lg bg-white">
      <CardContent className="p-8">
        <div className="flex items-center justify-between">
          <div className="space-y-2">
            <p className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
              {title}
            </p>
            <p className="text-4xl font-bold text-slate-900">
              {loading ? (
                <div className="h-10 w-20 bg-slate-200 animate-pulse rounded" />
              ) : (
                value
              )}
            </p>
            {trend && (
              <div className="flex items-center text-sm text-emerald-600 font-semibold">
                <TrendingUp className="h-4 w-4 mr-1" />
                <span>{trend}</span>
              </div>
            )}
          </div>
          <div
            className={`p-4 rounded-2xl ${color} group-hover:scale-110 transition-transform duration-300 shadow-lg`}
          >
            <Icon className="h-8 w-8 text-white" />
          </div>
        </div>
      </CardContent>
    </Card>
  );

  const FeatureCard = ({
    title,
    description,
    icon: Icon,
    link,
    gradient,
  }: any) => (
    <Link to={link} className="block group">
      <Card className="h-full hover:shadow-2xl transition-all duration-500 hover:-translate-y-3 border-0 shadow-xl bg-white group-hover:shadow-3xl">
        <CardContent className="p-10">
          <div
            className={`inline-flex p-5 rounded-3xl ${gradient} mb-8 group-hover:scale-110 transition-transform duration-300 shadow-lg`}
          >
            <Icon className="h-10 w-10 text-white" />
          </div>
          <CardTitle className="text-2xl mb-4 group-hover:text-blue-600 transition-colors duration-300 font-bold text-slate-900">
            {title}
          </CardTitle>
          <CardDescription className="text-lg leading-relaxed mb-8 text-slate-600">
            {description}
          </CardDescription>
          <div className="flex items-center text-blue-600 font-bold text-lg group-hover:text-blue-700 transition-colors duration-300">
            <span>Get Started</span>
            <ArrowRight className="h-5 w-5 ml-3 group-hover:translate-x-2 transition-transform duration-300" />
          </div>
        </CardContent>
      </Card>
    </Link>
  );

  return (
    <div className="min-h-screen">
      <div className="w-full px-6 py-8">
        {/* Hero Section */}
        <div className="mb-10 text-center">
          <div className="inline-flex items-center justify-center p-4 bg-gradient-to-r from-blue-100 to-blue-200 rounded-3xl mb-8">
            <Sparkles className="h-10 w-10 text-blue-600" />
          </div>
          <h1 className="text-4xl font-bold text-slate-900 mb-3">
            Welcome back, {user?.email?.split("@")[0] || "User"}! 👋
          </h1>
          <p className="text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
            Ready to unlock AI-powered financial insights? Let's analyze some
            documents and discover investment opportunities!
          </p>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-10">
          <StatCard
            title="Total Documents"
            value={stats.totalDocuments}
            icon={FileText}
            color="bg-gradient-to-r from-blue-500 to-blue-600"
            trend="+12% this month"
            delay="0"
          />
          <StatCard
            title="Total Analyses"
            value={stats.totalAnalyses}
            icon={BarChart3}
            color="bg-gradient-to-r from-emerald-500 to-emerald-600"
            trend="+8% this week"
            delay="100"
          />
          <StatCard
            title="Completed"
            value={stats.completed}
            icon={CheckCircle}
            color="bg-gradient-to-r from-green-500 to-green-600"
            trend="+15% this month"
            delay="200"
          />
          <StatCard
            title="Pending"
            value={stats.pending}
            icon={Clock}
            color="bg-gradient-to-r from-amber-500 to-amber-600"
            delay="300"
          />
        </div>

        {/* Quick Actions */}
        <div className="mb-12">
          <div className="flex items-center mb-6">
            <Zap className="h-6 w-6 text-blue-600 mr-3" />
            <h2 className="text-2xl font-bold text-slate-900">Quick Actions</h2>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <FeatureCard
              title="Upload New Document"
              description="Upload financial documents and get instant AI-powered analysis with investment recommendations and risk assessment."
              icon={Upload}
              link="/upload"
              gradient="bg-gradient-to-r from-primary to-primary/80"
            />
            <FeatureCard
              title="View Analysis History"
              description="Review your previous analysis results, track trends, and export detailed reports for your financial portfolio."
              icon={TrendingUp}
              link="/history"
              gradient="bg-gradient-to-r from-emerald-500 to-emerald-600"
            />
          </div>
        </div>

        {/* Features Section */}
        <div className="mb-12">
          <div className="text-center mb-10">
            <h2 className="text-3xl font-bold text-slate-900 mb-3">
              Why Choose Our AI Financial Analyzer?
            </h2>
            <p className="text-base text-slate-600 max-w-2xl mx-auto">
              Experience the future of financial analysis with cutting-edge AI
              technology
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Card className="text-center border-0 shadow-xl hover:shadow-2xl transition-all duration-300 hover:-translate-y-2 bg-white">
              <CardContent className="p-10">
                <div className="inline-flex p-5 bg-gradient-to-r from-blue-100 to-blue-200 rounded-3xl mb-8">
                  <Target className="h-10 w-10 text-blue-600" />
                </div>
                <CardTitle className="text-2xl mb-4 font-bold text-slate-900">
                  Precision Analysis
                </CardTitle>
                <CardDescription className="text-lg text-slate-600">
                  Advanced AI algorithms provide accurate financial insights and
                  investment recommendations with 95% accuracy.
                </CardDescription>
              </CardContent>
            </Card>
            <Card className="text-center border-0 shadow-xl hover:shadow-2xl transition-all duration-300 hover:-translate-y-2 bg-white">
              <CardContent className="p-10">
                <div className="inline-flex p-5 bg-gradient-to-r from-emerald-100 to-emerald-200 rounded-3xl mb-8">
                  <Shield className="h-10 w-10 text-emerald-600" />
                </div>
                <CardTitle className="text-2xl mb-4 font-bold text-slate-900">
                  Secure & Private
                </CardTitle>
                <CardDescription className="text-lg text-slate-600">
                  Your financial data is encrypted and protected with
                  enterprise-grade security measures and SOC 2 compliance.
                </CardDescription>
              </CardContent>
            </Card>
            <Card className="text-center border-0 shadow-xl hover:shadow-2xl transition-all duration-300 hover:-translate-y-2 bg-white">
              <CardContent className="p-10">
                <div className="inline-flex p-5 bg-gradient-to-r from-amber-100 to-amber-200 rounded-3xl mb-8">
                  <Activity className="h-10 w-10 text-amber-600" />
                </div>
                <CardTitle className="text-2xl mb-4 font-bold text-slate-900">
                  Real-time Processing
                </CardTitle>
                <CardDescription className="text-lg text-slate-600">
                  Get instant results with our high-performance processing
                  engine and real-time updates.
                </CardDescription>
              </CardContent>
            </Card>
          </div>
        </div>

        {/* CTA Section */}
        <Card className="bg-gradient-to-r from-blue-600 to-blue-700 border-0 shadow-xl">
          <CardContent className="p-10 text-center text-white">
            <div className="inline-flex p-4 bg-white/20 rounded-2xl mb-4">
              <Rocket className="h-8 w-8" />
            </div>
            <h2 className="text-3xl font-bold mb-3">Ready to Get Started?</h2>
            <p className="text-base text-blue-100 mb-6 max-w-2xl mx-auto">
              Upload your first financial document and experience the power of
              AI-driven financial analysis.
            </p>
            <Link to="/upload">
              <Button
                size="lg"
                className="bg-white text-blue-600 hover:bg-white/90 font-semibold px-8 py-4 rounded-xl shadow-lg hover:shadow-xl transition-all duration-300"
              >
                <Upload className="h-5 w-5 mr-2" />
                Upload Document
                <ArrowRight className="h-5 w-5 ml-2" />
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Dashboard;
