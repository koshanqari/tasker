import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from './ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { Calendar } from './ui/calendar';
import { ArrowLeft, CalendarIcon, Building2, CheckCircle, Users, Clock, Timer, Plus, AlertCircle, Activity, Pause, Archive, Gauge, TrendingDown, Award, MessageSquare, Cpu, Heart, Crown, BarChart3, TrendingUp } from 'lucide-react';
import WorkspaceDropdown from './WorkspaceDropdown';
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const api = axios.create({
  baseURL: `${BACKEND_URL}/api`,
  withCredentials: true,
  timeout: 30000,
});

// Add request interceptor for auth
api.interceptors.request.use(
  (config) => {
    const user = localStorage.getItem('user');
    let sessionToken = localStorage.getItem('session_token');
    
    if (user && !sessionToken) {
      try {
        const userData = JSON.parse(user);
        sessionToken = userData.session_token;
      } catch (e) {
        console.error('Error parsing user data:', e);
      }
    }
    
    if (sessionToken) {
      config.headers.Authorization = `Bearer ${sessionToken}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Workspace Analytics Page Component
const WorkspaceAnalyticsPage = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [workspaces, setWorkspaces] = useState([]);
  const [currentWorkspace, setCurrentWorkspace] = useState(null);
  const [workspaceAnalytics, setWorkspaceAnalytics] = useState(null);
  const [error, setError] = useState(null);
  const [dateRange, setDateRange] = useState(() => {
    // Pre-fill with current week
    const today = new Date();
    const currentDay = today.getDay();
    const mondayOffset = currentDay === 0 ? -6 : 1 - currentDay;
    
    const mondayDate = new Date(today);
    mondayDate.setDate(today.getDate() + mondayOffset);
    
    const sundayDate = new Date(mondayDate);
    sundayDate.setDate(mondayDate.getDate() + 6);
    
    return { from: mondayDate, to: sundayDate };
  });
  const [datePreset, setDatePreset] = useState('thisWeek');

  const getDateRangeForPreset = (preset) => {
    const today = new Date();
    const currentDay = today.getDay();
    
    switch (preset) {
      case 'today': return { from: today, to: today };
      case 'thisWeek':
        const mondayOffset = currentDay === 0 ? -6 : 1 - currentDay;
        const mondayDate = new Date(today);
        mondayDate.setDate(today.getDate() + mondayOffset);
        const sundayDate = new Date(mondayDate);
        sundayDate.setDate(mondayDate.getDate() + 6);
        return { from: mondayDate, to: sundayDate };
      case 'lastWeek':
        const lastWeekMonday = new Date(today);
        lastWeekMonday.setDate(today.getDate() - (currentDay === 0 ? 6 : currentDay) - 6);
        const lastWeekSunday = new Date(lastWeekMonday);
        lastWeekSunday.setDate(lastWeekMonday.getDate() + 6);
        return { from: lastWeekMonday, to: lastWeekSunday };
      case 'monthToDate':
        return { from: new Date(today.getFullYear(), today.getMonth(), 1), to: today };
      case 'thisMonth':
        return { from: new Date(today.getFullYear(), today.getMonth(), 1), to: new Date(today.getFullYear(), today.getMonth() + 1, 0) };
      case 'lastMonth':
        return { from: new Date(today.getFullYear(), today.getMonth() - 1, 1), to: new Date(today.getFullYear(), today.getMonth(), 0) };
      default: return dateRange;
    }
  };

  const handleDatePresetChange = (preset) => {
    setDatePreset(preset);
    if (preset !== 'custom') {
      const newRange = getDateRangeForPreset(preset);
      setDateRange(newRange);
    }
  };

  useEffect(() => {
    loadWorkspaces();
  }, []);

  const loadWorkspaces = async () => {
    try {
      const response = await api.get('/workspaces');
      setWorkspaces(response.data);
      if (response.data.length > 0) {
        // Find a Pro or Premium workspace first, fallback to first workspace
        const proOrPremiumWorkspace = response.data.find(ws => 
          ws.plan && (ws.plan.toUpperCase() === 'PRO' || ws.plan.toUpperCase() === 'PREMIUM')
        );
        const selectedWorkspace = proOrPremiumWorkspace || response.data[0];
        
        setCurrentWorkspace(selectedWorkspace);
        loadWorkspaceAnalytics(selectedWorkspace.slug);
      } else {
        setLoading(false);
      }
    } catch (error) {
      console.error('Failed to load workspaces:', error);
      setError('Failed to load workspace data');
      setLoading(false);
    }
  };

  const loadWorkspaceAnalytics = async (workspaceSlug) => {
    if (!workspaceSlug) return;
    
    try {
      setLoading(true);
      
      // Add explicit authentication headers for better reliability
      const sessionToken = localStorage.getItem('session_token');
      if (!sessionToken) {
        setError('Please log in to view workspace analytics');
        setLoading(false);
        return;
      }
      
      const response = await api.get(`/analytics/${workspaceSlug}`, {
        headers: {
          'Authorization': `Bearer ${sessionToken}`,
          'Content-Type': 'application/json'
        }
      });
      
      // Use REAL workspace analytics data directly from backend
      const backendData = response.data;
      const analytics = backendData.analytics || backendData; // Handle both response formats
      
      setWorkspaceAnalytics({
        // Core Workspace Metrics (Direct from Backend)
        workspace_name: analytics.workspace_name || currentWorkspace?.name,
        workspace_slug: analytics.workspace_slug,
        plan: analytics.plan,
        
        // Task Metrics (Real Workspace Data)
        total_tasks: analytics.total_tasks || 0,
        completed_tasks: analytics.completed_tasks || 0,
        active_tasks: analytics.active_tasks || 0,
        pending_tasks: analytics.pending_tasks || 0,
        overdue_tasks: analytics.overdue_tasks || 0,
        
        // Performance Metrics (Backend Calculated)
        completion_rate: analytics.completion_rate || 0,
        team_efficiency: analytics.team_efficiency || 0,
        avg_completion_time_hours: analytics.avg_completion_time_hours || 0,
        deadline_adherence_rate: analytics.deadline_adherence_rate || 0,
        
        // Team Metrics (Real Workspace Team Data)
        team_members: analytics.team_members || 0,
        tasks_per_member: analytics.tasks_per_member || 0,
        completed_per_member: analytics.completed_per_member || 0,
        
        // Time-based Metrics (Backend Calculated)
        weekly_completed: analytics.weekly_completed || 0,
        weekly_created: analytics.weekly_created || 0,
        monthly_completed: analytics.monthly_completed || 0,
        monthly_created: analytics.monthly_created || 0,
        weekly_completion_rate: analytics.weekly_completion_rate || 0,
        monthly_completion_rate: analytics.monthly_completion_rate || 0,
        
        // Distribution Data (Backend Provided)
        priority_distribution: analytics.priority_distribution || {},
        tag_distribution: analytics.tag_distribution || {},
        
        // Additional Workspace Insights
        tasks_created_today: analytics.daily_created || 0,
        tasks_created_week: analytics.weekly_created || 0,
        recently_completed: analytics.recently_completed || 0,
        
        // Calculated fallbacks only if not provided by backend
        in_progress_tasks: analytics.active_tasks || Math.max(0, (analytics.total_tasks || 0) - (analytics.completed_tasks || 0) - (analytics.overdue_tasks || 0))
      });
    } catch (error) {
      console.error('Failed to load workspace analytics:', error);
      console.error('Error details:', error.response?.data);
      console.error('Error status:', error.response?.status);
      
      // Specific error handling for common status codes
      if (error.response?.status === 401) {
        setError('Authentication required. Please log in again to access workspace analytics.');
      } else if (error.response?.status === 403) {
        setError('Access denied. This workspace may require a higher plan for analytics.');
      } else if (error.response?.data?.detail) {
        setError(error.response.data.detail);
      } else {
        setError('Failed to load workspace analytics. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleWorkspaceChange = (workspaceSlug) => {
    const selectedWorkspace = workspaces.find(ws => ws.slug === workspaceSlug);
    setCurrentWorkspace(selectedWorkspace);
    setWorkspaceAnalytics(null);
    setError(null); // Clear any previous error messages
    loadWorkspaceAnalytics(workspaceSlug);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-32 w-32 border-b-2 border-green-600 mx-auto"></div>
          <p className="mt-4 text-lg text-gray-600">Loading workspace analytics...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between max-w-7xl mx-auto">
          <div className="flex items-center">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/dashboard')}
              className="mr-4 p-2"
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <h1 className="text-2xl font-bold text-gray-900 flex items-center">
              <Building2 className="w-8 h-8 mr-3 text-green-600" />
              Workspace Analytics
            </h1>
          </div>
          
          <div className="flex items-center space-x-4">
            {/* Workspace Selector */}
            {workspaces.length > 0 && (
              <div className="flex items-center space-x-2">
                <span className="text-sm font-medium text-gray-700">Workspace:</span>
                <WorkspaceDropdown
                  workspaces={workspaces}
                  currentWorkspace={currentWorkspace}
                  onWorkspaceChange={handleWorkspaceChange}
                  label=""
                />
              </div>
            )}
            
            {/* Date Range Filter */}
            <div className="flex items-center space-x-2">
              <span className="text-sm font-medium text-gray-700">Period:</span>
              <select 
                value={datePreset} 
                onChange={(e) => handleDatePresetChange(e.target.value)}
                className="px-3 py-2 border border-gray-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
              >
                <option value="today">Today</option>
                <option value="thisWeek">This Week</option>
                <option value="lastWeek">Last Week</option>
                <option value="monthToDate">Month to Date</option>
                <option value="thisMonth">This Month</option>
                <option value="lastMonth">Last Month</option>
                <option value="custom">Custom Range</option>
              </select>
              
              {datePreset === 'custom' && (
                <Popover>
                  <PopoverTrigger asChild>
                    <Button variant="outline" className="w-[280px] justify-start text-left font-normal">
                      <CalendarIcon className="mr-2 h-4 w-4" />
                      {dateRange?.from ? (
                        dateRange.to ? (
                          <>
                            {new Date(dateRange.from).toLocaleDateString()} - {new Date(dateRange.to).toLocaleDateString()}
                          </>
                        ) : (
                          new Date(dateRange.from).toLocaleDateString()
                        )
                      ) : (
                        <span>Pick a date range</span>
                      )}
                    </Button>
                  </PopoverTrigger>
                  <PopoverContent className="w-auto p-0" align="end">
                    <Calendar
                      initialFocus
                      mode="range"
                      defaultMonth={dateRange?.from}
                      selected={dateRange}
                      onSelect={setDateRange}
                      numberOfMonths={2}
                      disabled={(date) => date > new Date()}
                      toDate={new Date()}
                    />
                  </PopoverContent>
                </Popover>
              )}
            </div>
          </div>
        </div>
      </header>
      
      <main className="px-6 py-8">
        <div className="max-w-7xl mx-auto">
          
          {error && (
            <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg">
              <div className="flex items-center">
                <AlertCircle className="w-5 h-5 text-red-600 mr-2" />
                <p className="text-red-700">{error}</p>
              </div>
              {error.includes('Pro or Premium') && (
                <div className="mt-3">
                  <Button className="bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 text-white">
                    <Crown className="w-4 h-4 mr-2" />
                    Upgrade Now
                  </Button>
                </div>
              )}
            </div>
          )}

          {workspaceAnalytics && currentWorkspace && (
            <div className="space-y-8">
              {/* Workspace Header */}
              <div className="bg-gradient-to-r from-green-50 to-emerald-50 border border-green-200 rounded-lg p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-2xl font-bold text-green-800">{currentWorkspace.name}</h2>
                    <p className="text-green-600 mt-1">Workspace Performance Overview</p>
                  </div>
                  <div className="text-right">
                    <div className="text-3xl font-bold text-green-700">{workspaceAnalytics.completion_rate}%</div>
                    <p className="text-sm text-green-600">Overall Completion</p>
                  </div>
                </div>
              </div>

              {/* Core Workspace KPI Grid - Real Dynamic Data */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                
                <Card className="bg-gradient-to-br from-green-50 to-emerald-50 border-green-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <CheckCircle className="w-4 h-4 mr-2 text-green-600" />
                      Completion Rate
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-green-700">{workspaceAnalytics.completion_rate}%</div>
                    <p className="text-sm text-green-600 mt-1">{workspaceAnalytics.completed_tasks}/{workspaceAnalytics.total_tasks} completed</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <TrendingUp className="w-4 h-4 mr-2 text-blue-600" />
                      Total Tasks
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-blue-700">{workspaceAnalytics.total_tasks}</div>
                    <p className="text-sm text-blue-600 mt-1">all workspace tasks</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-purple-50 to-violet-50 border-purple-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Users className="w-4 h-4 mr-2 text-purple-600" />
                      Team Members
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-purple-700">{workspaceAnalytics.team_members}</div>
                    <p className="text-sm text-purple-600 mt-1">active members</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-red-50 to-pink-50 border-red-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <AlertCircle className="w-4 h-4 mr-2 text-red-600" />
                      Overdue Tasks
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-red-700">{workspaceAnalytics.overdue_tasks}</div>
                    <p className="text-sm text-red-600 mt-1">need attention</p>
                  </CardContent>
                </Card>

                {/* Row 2: Activity Metrics */}
                <Card className="bg-gradient-to-br from-teal-50 to-cyan-50 border-teal-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Activity className="w-4 h-4 mr-2 text-teal-600" />
                      In Progress
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-teal-700">{workspaceAnalytics.in_progress_tasks}</div>
                    <p className="text-sm text-teal-600 mt-1">actively worked on</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-yellow-50 to-amber-50 border-yellow-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Clock className="w-4 h-4 mr-2 text-yellow-600" />
                      Pending Tasks
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-yellow-700">{workspaceAnalytics.pending_tasks}</div>
                    <p className="text-sm text-yellow-600 mt-1">waiting to start</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-indigo-50 to-purple-50 border-indigo-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Plus className="w-4 h-4 mr-2 text-indigo-600" />
                      Tasks Created Today
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-indigo-700">{workspaceAnalytics.tasks_created_today}</div>
                    <p className="text-sm text-indigo-600 mt-1">new tasks today</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-pink-50 to-rose-50 border-pink-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <CalendarIcon className="w-4 h-4 mr-2 text-pink-600" />
                      Tasks This Week
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-pink-700">{workspaceAnalytics.tasks_created_week}</div>
                    <p className="text-sm text-pink-600 mt-1">weekly creation</p>
                  </CardContent>
                </Card>

                {/* Row 3: Simple Metrics */}
                <Card className="bg-gradient-to-br from-cyan-50 to-blue-50 border-cyan-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <BarChart3 className="w-4 h-4 mr-2 text-cyan-600" />
                      Tasks Per Member
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-cyan-700">{workspaceAnalytics.tasks_per_member}</div>
                    <p className="text-sm text-cyan-600 mt-1">average workload</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-teal-50 to-cyan-50 border-teal-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Plus className="w-4 h-4 mr-2 text-teal-600" />
                      Tasks Created Today
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-teal-700">{workspaceAnalytics.tasks_created_today}</div>
                    <p className="text-sm text-teal-600 mt-1">new tasks created</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-pink-50 to-rose-50 border-pink-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <CalendarIcon className="w-4 h-4 mr-2 text-pink-600" />
                      Weekly Tasks
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-pink-700">{workspaceAnalytics.tasks_created_week}</div>
                    <p className="text-sm text-pink-600 mt-1">tasks created this week</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-red-50 to-pink-50 border-red-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <AlertCircle className="w-4 h-4 mr-2 text-red-600" />
                      Overdue Tasks
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-red-700">{workspaceAnalytics.overdue_tasks}</div>
                    <p className="text-sm text-red-600 mt-1">requiring immediate attention</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-yellow-50 to-amber-50 border-yellow-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Activity className="w-4 h-4 mr-2 text-yellow-600" />
                      In Progress
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-yellow-700">{workspaceAnalytics.in_progress_tasks}</div>
                    <p className="text-sm text-yellow-600 mt-1">actively worked on</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-gray-50 to-slate-50 border-gray-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <CalendarIcon className="w-4 h-4 mr-2 text-gray-600" />
                      Due This Week
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-gray-700">{workspaceAnalytics.tasks_due_this_week}</div>
                    <p className="text-sm text-gray-600 mt-1">tasks due this week</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-indigo-50 to-blue-50 border-indigo-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <CheckCircle className="w-4 h-4 mr-2 text-indigo-600" />
                      Recently Completed
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-indigo-700">{workspaceAnalytics.recently_completed}</div>
                    <p className="text-sm text-indigo-600 mt-1">completed recently</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-emerald-50 to-green-50 border-emerald-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Activity className="w-4 h-4 mr-2 text-emerald-600" />
                      Active This Month
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-emerald-700">{workspaceAnalytics.active_this_month}</div>
                    <p className="text-sm text-emerald-600 mt-1">tasks active this month</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-cyan-50 to-blue-50 border-cyan-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <TrendingUp className="w-4 h-4 mr-2 text-cyan-600" />
                      Completion Trend
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-cyan-700">{workspaceAnalytics.completion_trend}%</div>
                    <p className="text-sm text-cyan-600 mt-1">completion trend</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-amber-50 to-orange-50 border-amber-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Users className="w-4 h-4 mr-2 text-amber-600" />
                      Workload Distribution
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-amber-700">{workspaceAnalytics.workload_distribution}</div>
                    <p className="text-sm text-amber-600 mt-1">tasks per member</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-violet-50 to-purple-50 border-violet-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Timer className="w-4 h-4 mr-2 text-violet-600" />
                      Task Turnover
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-violet-700">{workspaceAnalytics.task_turnover}</div>
                    <p className="text-sm text-violet-600 mt-1">tasks in transition</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-rose-50 to-pink-50 border-rose-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <BarChart3 className="w-4 h-4 mr-2 text-rose-600" />
                      Weekly Throughput
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-rose-700">{workspaceAnalytics.weekly_throughput}</div>
                    <p className="text-sm text-rose-600 mt-1">tasks completed per week</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <AlertCircle className="w-4 h-4 mr-2 text-blue-500" />
                      Overdue Percentage
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-blue-600">{workspaceAnalytics.overdue_percentage}%</div>
                    <p className="text-sm text-blue-500 mt-1">of tasks overdue</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-green-50 to-emerald-50 border-green-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Users className="w-4 h-4 mr-2 text-green-500" />
                      Member Engagement
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-green-600">{workspaceAnalytics.member_engagement}%</div>
                    <p className="text-sm text-green-500 mt-1">member activity level</p>
                  </CardContent>
                </Card>

                <Card className="bg-gradient-to-br from-orange-50 to-amber-50 border-orange-200">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm font-medium flex items-center">
                      <Clock className="w-4 h-4 mr-2 text-orange-500" />
                      Task Velocity
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-3xl font-bold text-orange-600">{workspaceAnalytics.task_velocity}</div>
                    <p className="text-sm text-orange-500 mt-1">completed tasks rate</p>
                  </CardContent>
                </Card>

              </div>

              {/* Workspace Charts Section */}
              <div className="mt-8 grid grid-cols-1 lg:grid-cols-2 gap-6">
                
                {/* Team Performance Overview */}
                <Card className="bg-white border-gray-200">
                  <CardHeader>
                    <CardTitle className="text-lg font-semibold text-gray-900">Team Performance</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-4">
                      {/* Team Efficiency Progress */}
                      <div>
                        <div className="flex items-center justify-between mb-2">
                          <span className="text-sm font-medium text-gray-700">Task Completion</span>
                          <span className="text-sm font-bold text-green-600">{workspaceAnalytics.completion_rate}%</span>
                        </div>
                        <div className="w-full bg-gray-200 rounded-full h-4">
                          <div 
                            className="bg-gradient-to-r from-green-400 to-green-600 h-4 rounded-full transition-all duration-500"
                            style={{ width: `${workspaceAnalytics.completion_rate}%` }}
                          ></div>
                        </div>
                      </div>
                      
                      {/* Team Stats Grid */}
                      <div className="grid grid-cols-2 gap-4 pt-4 border-t border-gray-100">
                        <div className="text-center p-3 bg-blue-50 rounded-lg">
                          <div className="text-2xl font-bold text-blue-700">{workspaceAnalytics.team_members}</div>
                          <div className="text-xs text-gray-600">Team Members</div>
                        </div>
                        <div className="text-center p-3 bg-purple-50 rounded-lg">
                          <div className="text-2xl font-bold text-purple-700">{workspaceAnalytics.avg_tasks_per_member}</div>
                          <div className="text-xs text-gray-600">Tasks per Member</div>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Task Flow Chart */}
                <Card className="bg-white border-gray-200">
                  <CardHeader>
                    <CardTitle className="text-lg font-semibold text-gray-900">Task Flow</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-4">
                      {/* Task Status Visualization */}
                      <div className="grid grid-cols-4 gap-2">
                        <div className="text-center p-2 bg-green-50 rounded-lg border border-green-200">
                          <div className="w-8 h-8 mx-auto bg-green-100 rounded-full flex items-center justify-center mb-1">
                            <CheckCircle className="w-4 h-4 text-green-600" />
                          </div>
                          <div className="text-sm font-bold text-green-700">{workspaceAnalytics.completed_tasks}</div>
                          <div className="text-xs text-gray-600">Done</div>
                        </div>
                        <div className="text-center p-2 bg-yellow-50 rounded-lg border border-yellow-200">
                          <div className="w-8 h-8 mx-auto bg-yellow-100 rounded-full flex items-center justify-center mb-1">
                            <Activity className="w-4 h-4 text-yellow-600" />
                          </div>
                          <div className="text-sm font-bold text-yellow-700">{workspaceAnalytics.in_progress_tasks}</div>
                          <div className="text-xs text-gray-600">Active</div>
                        </div>
                        <div className="text-center p-2 bg-blue-50 rounded-lg border border-blue-200">
                          <div className="w-8 h-8 mx-auto bg-blue-100 rounded-full flex items-center justify-center mb-1">
                            <Clock className="w-4 h-4 text-blue-600" />
                          </div>
                          <div className="text-sm font-bold text-blue-700">{workspaceAnalytics.pending_tasks}</div>
                          <div className="text-xs text-gray-600">Pending</div>
                        </div>
                        <div className="text-center p-2 bg-red-50 rounded-lg border border-red-200">
                          <div className="w-8 h-8 mx-auto bg-red-100 rounded-full flex items-center justify-center mb-1">
                            <AlertCircle className="w-4 h-4 text-red-600" />
                          </div>
                          <div className="text-sm font-bold text-red-700">{workspaceAnalytics.overdue_tasks}</div>
                          <div className="text-xs text-gray-600">Overdue</div>
                        </div>
                      </div>

                      {/* Workspace Health Indicator */}
                      <div className="pt-4 border-t border-gray-100">
                        <div className="text-center">
                          <div className="text-2xl font-bold text-indigo-700">{workspaceAnalytics.completion_rate}%</div>
                          <div className="text-sm text-indigo-600">Completion Rate</div>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>

              </div>
            </div>
          )}

          {!workspaceAnalytics && !error && workspaces.length === 0 && (
            <div className="text-center py-12">
              <Building2 className="w-16 h-16 text-gray-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">No Workspaces Found</h3>
              <p className="text-gray-600 mb-4">Create a workspace to start viewing analytics.</p>
              <Button onClick={() => navigate('/dashboard')}>
                Go to Dashboard
              </Button>
            </div>
          )}

        </div>
      </main>
    </div>
  );
};

export default WorkspaceAnalyticsPage;