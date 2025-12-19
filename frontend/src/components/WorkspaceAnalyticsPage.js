import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from './ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { Calendar } from './ui/calendar';
import { ArrowLeft, CalendarIcon, Building2, CheckCircle, Users, Clock, Timer, Plus, AlertCircle, Activity, TrendingUp, BarChart3, Crown, Award } from 'lucide-react';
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

// Workspace Analytics Page Component - Professional Design
const WorkspaceAnalyticsPage = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [workspaces, setWorkspaces] = useState([]);
  const [currentWorkspace, setCurrentWorkspace] = useState(null);
  const [workspaceAnalytics, setWorkspaceAnalytics] = useState(null);
  const [hashtagAnalytics, setHashtagAnalytics] = useState(null);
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
      
      setError(null);
      
      // Load hashtag analytics for Premium workspaces
      if (currentWorkspace?.slug) {
        try {
          const hashtagResponse = await api.get(`/analytics/${currentWorkspace.slug}/hashtags`, {
            headers: {
              'Authorization': `Bearer ${sessionToken}`,
              'Content-Type': 'application/json'
            }
          });
          setHashtagAnalytics(hashtagResponse.data);
        } catch (hashtagError) {
          // Hashtag analytics might not be available (Premium feature)
          if (hashtagError.response?.status !== 403) {
            console.warn('Failed to load hashtag analytics:', hashtagError);
          }
          setHashtagAnalytics(null);
        }
      }
      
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
      <header className="bg-white border-b border-gray-200 px-6 py-4 shadow-sm">
        <div className="flex items-center justify-between max-w-7xl mx-auto">
          <div className="flex items-center">
            <Button 
              variant="ghost" 
              onClick={() => navigate('/dashboard')}
              className="mr-4 p-2 hover:bg-gray-100"
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <h1 className="text-3xl font-bold text-gray-900 flex items-center">
              <Building2 className="w-8 h-8 mr-3 text-green-600" />
              Workspace Analytics
            </h1>
          </div>
          
          <div className="flex items-center space-x-6">
            {/* Workspace Selector */}
            {workspaces.length > 0 && (
              <div className="flex items-center space-x-3">
                <span className="text-sm font-semibold text-gray-700">Workspace:</span>
                <WorkspaceDropdown
                  workspaces={workspaces}
                  currentWorkspace={currentWorkspace}
                  onWorkspaceChange={handleWorkspaceChange}
                  label=""
                />
              </div>
            )}
            
            {/* Date Range Filter */}
            <div className="flex items-center space-x-3">
              <span className="text-sm font-semibold text-gray-700">Period:</span>
              <select 
                value={datePreset} 
                onChange={(e) => handleDatePresetChange(e.target.value)}
                className="px-4 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500 bg-white shadow-sm"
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
            <div className="mb-8 p-6 bg-red-50 border border-red-200 rounded-xl shadow-sm">
              <div className="flex items-center">
                <AlertCircle className="w-6 h-6 text-red-600 mr-3" />
                <p className="text-red-700 font-medium">{error}</p>
              </div>
              {/* Show upgrade buttons for any analytics access error */}
              <div className="mt-4 flex flex-col sm:flex-row gap-3">
                <Button 
                  className="bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white shadow-lg"
                  onClick={() => navigate('/settings?tab=billing')}
                >
                  <Crown className="w-4 h-4 mr-2" />
                  Upgrade to Pro
                </Button>
                <Button 
                  className="bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 text-white shadow-lg"
                  onClick={() => navigate('/settings?tab=billing')}
                >
                  <Crown className="w-4 h-4 mr-2" />
                  Upgrade to Premium
                </Button>
              </div>
            </div>
          )}

          {workspaceAnalytics && currentWorkspace && (
            <div className="space-y-8">
              {/* Professional Workspace Header */}
              <div className="bg-gradient-to-r from-green-600 to-emerald-700 rounded-xl shadow-lg p-8 text-white">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-3xl font-bold mb-2">{currentWorkspace.name}</h2>
                    <p className="text-green-100 text-lg">Workspace Performance & Team Analytics</p>
                    <div className="flex items-center mt-4 space-x-4">
                      <div className="bg-green-500 bg-opacity-30 px-3 py-1 rounded-full">
                        <span className="text-sm font-semibold">{currentWorkspace.plan || 'FREE'} Plan</span>
                      </div>
                      <div className="text-green-100">
                        <span className="text-sm">{workspaceAnalytics.team_members} Team Members</span>
                      </div>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-5xl font-bold mb-1">{workspaceAnalytics.completion_rate}%</div>
                    <p className="text-green-200">Task Completion Rate</p>
                    <p className="text-sm text-green-300">{workspaceAnalytics.completed_tasks} of {workspaceAnalytics.total_tasks} tasks completed</p>
                  </div>
                </div>
              </div>

              {/* Core Workspace KPIs - Clean & Professional - Two Column Layout */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                
                {/* Total Tasks */}
                <Card className="bg-white border-0 shadow-lg hover:shadow-xl transition-shadow duration-300">
                  <CardContent className="p-6">
                    <div className="flex items-center">
                      <div className="p-3 bg-blue-100 rounded-full mr-4">
                        <BarChart3 className="w-6 h-6 text-blue-600" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-600 uppercase tracking-wide">Total Tasks</p>
                        <p className="text-3xl font-bold text-gray-900">{workspaceAnalytics.total_tasks}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Completed Tasks */}
                <Card className="bg-white border-0 shadow-lg hover:shadow-xl transition-shadow duration-300">
                  <CardContent className="p-6">
                    <div className="flex items-center">
                      <div className="p-3 bg-green-100 rounded-full mr-4">
                        <CheckCircle className="w-6 h-6 text-green-600" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-600 uppercase tracking-wide">Completed</p>
                        <p className="text-3xl font-bold text-gray-900">{workspaceAnalytics.completed_tasks}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Team Members */}
                <Card className="bg-white border-0 shadow-lg hover:shadow-xl transition-shadow duration-300">
                  <CardContent className="p-6">
                    <div className="flex items-center">
                      <div className="p-3 bg-purple-100 rounded-full mr-4">
                        <Users className="w-6 h-6 text-purple-600" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-600 uppercase tracking-wide">Team Members</p>
                        <p className="text-3xl font-bold text-gray-900">{workspaceAnalytics.team_members}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Pending Tasks */}
                <Card className="bg-white border-0 shadow-lg hover:shadow-xl transition-shadow duration-300">
                  <CardContent className="p-6">
                    <div className="flex items-center">
                      <div className="p-3 bg-yellow-100 rounded-full mr-4">
                        <Clock className="w-6 h-6 text-yellow-600" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-600 uppercase tracking-wide">Pending</p>
                        <p className="text-3xl font-bold text-gray-900">{workspaceAnalytics.pending_tasks}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Overdue Tasks */}
                <Card className="bg-white border-0 shadow-lg hover:shadow-xl transition-shadow duration-300">
                  <CardContent className="p-6">
                    <div className="flex items-center">
                      <div className="p-3 bg-red-100 rounded-full mr-4">
                        <AlertCircle className="w-6 h-6 text-red-600" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-600 uppercase tracking-wide">Overdue</p>
                        <p className="text-3xl font-bold text-gray-900">{workspaceAnalytics.overdue_tasks}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Tasks Per Member */}
                <Card className="bg-white border-0 shadow-lg hover:shadow-xl transition-shadow duration-300">
                  <CardContent className="p-6">
                    <div className="flex items-center">
                      <div className="p-3 bg-indigo-100 rounded-full mr-4">
                        <Activity className="w-6 h-6 text-indigo-600" />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-600 uppercase tracking-wide">Tasks Per Member</p>
                        <p className="text-3xl font-bold text-gray-900">{workspaceAnalytics.tasks_per_member}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

              </div>

              {/* Team Performance & Analytics Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                
                {/* Team Performance Overview */}
                <Card className="bg-white border-0 shadow-lg">
                  <CardHeader className="pb-4">
                    <CardTitle className="text-xl font-bold text-gray-900 flex items-center">
                      <Users className="w-5 h-5 mr-3 text-purple-600" />
                      Team Performance
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-6">
                      {/* Team Efficiency Progress */}
                      <div>
                        <div className="flex items-center justify-between mb-3">
                          <span className="text-lg font-semibold text-gray-700">Completion Rate</span>
                          <span className="text-2xl font-bold text-green-600">{workspaceAnalytics.completion_rate}%</span>
                        </div>
                        <div className="w-full bg-gray-200 rounded-full h-4 shadow-inner">
                          <div 
                            className="bg-gradient-to-r from-green-500 to-green-600 h-4 rounded-full transition-all duration-1000"
                            style={{ width: `${workspaceAnalytics.completion_rate}%` }}
                          ></div>
                        </div>
                      </div>
                      
                      {/* Team Stats Grid */}
                      <div className="grid grid-cols-3 gap-4 pt-4 border-t border-gray-100">
                        <div className="text-center p-4 bg-blue-50 rounded-lg border border-blue-200">
                          <div className="text-2xl font-bold text-blue-700">{workspaceAnalytics.team_members}</div>
                          <div className="text-sm text-blue-600 font-medium">Team Members</div>
                        </div>
                        <div className="text-center p-4 bg-purple-50 rounded-lg border border-purple-200">
                          <div className="text-2xl font-bold text-purple-700">{workspaceAnalytics.tasks_per_member}</div>
                          <div className="text-sm text-purple-600 font-medium">Tasks per Member</div>
                        </div>
                        <div className="text-center p-4 bg-green-50 rounded-lg border border-green-200">
                          <div className="text-2xl font-bold text-green-700">{workspaceAnalytics.completed_per_member}</div>
                          <div className="text-sm text-green-600 font-medium">Completed per Member</div>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Workspace Activity Overview */}
                <Card className="bg-white border-0 shadow-lg">
                  <CardHeader className="pb-4">
                    <CardTitle className="text-xl font-bold text-gray-900 flex items-center">
                      <TrendingUp className="w-5 h-5 mr-3 text-indigo-600" />
                      Activity Overview
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-6">
                      {/* Task Status Visualization */}
                      <div className="grid grid-cols-4 gap-3">
                        <div className="text-center p-3 bg-green-50 rounded-lg border border-green-200">
                          <div className="w-10 h-10 mx-auto bg-green-100 rounded-full flex items-center justify-center mb-2">
                            <CheckCircle className="w-5 h-5 text-green-600" />
                          </div>
                          <div className="text-lg font-bold text-green-700">{workspaceAnalytics.completed_tasks}</div>
                          <div className="text-xs text-green-600 font-medium">Done</div>
                        </div>
                        <div className="text-center p-3 bg-yellow-50 rounded-lg border border-yellow-200">
                          <div className="w-10 h-10 mx-auto bg-yellow-100 rounded-full flex items-center justify-center mb-2">
                            <Activity className="w-5 h-5 text-yellow-600" />
                          </div>
                          <div className="text-lg font-bold text-yellow-700">{workspaceAnalytics.in_progress_tasks}</div>
                          <div className="text-xs text-yellow-600 font-medium">Active</div>
                        </div>
                        <div className="text-center p-3 bg-blue-50 rounded-lg border border-blue-200">
                          <div className="w-10 h-10 mx-auto bg-blue-100 rounded-full flex items-center justify-center mb-2">
                            <Clock className="w-5 h-5 text-blue-600" />
                          </div>
                          <div className="text-lg font-bold text-blue-700">{workspaceAnalytics.pending_tasks}</div>
                          <div className="text-xs text-blue-600 font-medium">Pending</div>
                        </div>
                        <div className="text-center p-3 bg-red-50 rounded-lg border border-red-200">
                          <div className="w-10 h-10 mx-auto bg-red-100 rounded-full flex items-center justify-center mb-2">
                            <AlertCircle className="w-5 h-5 text-red-600" />
                          </div>
                          <div className="text-lg font-bold text-red-700">{workspaceAnalytics.overdue_tasks}</div>
                          <div className="text-xs text-red-600 font-medium">Overdue</div>
                        </div>
                      </div>

                      {/* Workspace Insights */}
                      <div className="pt-4 border-t border-gray-100">
                        <div className="grid grid-cols-2 gap-4">
                          <div className="text-center p-3 bg-indigo-50 rounded-lg">
                            <div className="text-xl font-bold text-indigo-700">{workspaceAnalytics.weekly_created}</div>
                            <div className="text-sm text-indigo-600">Created This Week</div>
                          </div>
                          <div className="text-center p-3 bg-emerald-50 rounded-lg">
                            <div className="text-xl font-bold text-emerald-700">{workspaceAnalytics.weekly_completed}</div>
                            <div className="text-sm text-emerald-600">Completed This Week</div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>

              </div>

              {/* Real Workspace Metrics - Two Column Layout */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                
                {/* This Week Activity */}
                <Card className="bg-white border-0 shadow-lg">
                  <CardHeader className="pb-4">
                    <CardTitle className="text-xl font-bold text-gray-900 flex items-center">
                      <CalendarIcon className="w-5 h-5 mr-3 text-blue-600" />
                      This Week's Activity
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 gap-6">
                      <div className="text-center p-4 bg-gradient-to-br from-green-50 to-emerald-50 rounded-xl border border-green-100">
                        <div className="text-3xl font-bold text-green-700">{workspaceAnalytics.weekly_created}</div>
                        <div className="text-sm text-green-600 font-medium mt-1">Tasks Created</div>
                      </div>
                      
                      <div className="text-center p-4 bg-gradient-to-br from-blue-50 to-indigo-50 rounded-xl border border-blue-100">
                        <div className="text-3xl font-bold text-blue-700">{workspaceAnalytics.weekly_completed}</div>
                        <div className="text-sm text-blue-600 font-medium mt-1">Tasks Completed</div>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* This Month Activity */}
                <Card className="bg-white border-0 shadow-lg">
                  <CardHeader className="pb-4">
                    <CardTitle className="text-xl font-bold text-gray-900 flex items-center">
                      <TrendingUp className="w-5 h-5 mr-3 text-purple-600" />
                      This Month's Activity
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="grid grid-cols-2 gap-6">
                      <div className="text-center p-4 bg-gradient-to-br from-purple-50 to-violet-50 rounded-xl border border-purple-100">
                        <div className="text-3xl font-bold text-purple-700">{workspaceAnalytics.monthly_created}</div>
                        <div className="text-sm text-purple-600 font-medium mt-1">Tasks Created</div>
                      </div>
                      
                      <div className="text-center p-4 bg-gradient-to-br from-orange-50 to-amber-50 rounded-xl border border-orange-100">
                        <div className="text-3xl font-bold text-orange-700">{workspaceAnalytics.monthly_completed}</div>
                        <div className="text-sm text-orange-600 font-medium mt-1">Tasks Completed</div>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Hashtag Analytics - Premium Feature */}
                {hashtagAnalytics && (
                  <Card className="border-purple-200 bg-gradient-to-br from-purple-50 to-violet-50">
                    <CardHeader className="border-b border-purple-100">
                      <CardTitle className="text-xl font-bold text-purple-800 flex items-center">
                        <Award className="w-6 h-6 mr-2 text-purple-600" />
                        Hashtag Analytics
                        <span className="ml-2 bg-purple-100 text-purple-700 text-xs px-2 py-1 rounded-full font-medium">Premium</span>
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      {/* Hashtag Overview Stats */}
                      <div className="grid grid-cols-3 gap-4 mb-6">
                        <div className="text-center p-4 bg-white rounded-xl border border-purple-100 shadow-sm">
                          <div className="text-3xl font-bold text-purple-700">{hashtagAnalytics.total_unique_hashtags}</div>
                          <div className="text-sm text-purple-600 font-medium mt-1">Unique Hashtags</div>
                        </div>
                        
                        <div className="text-center p-4 bg-white rounded-xl border border-purple-100 shadow-sm">
                          <div className="text-3xl font-bold text-purple-700">{hashtagAnalytics.total_tagged_tasks}</div>
                          <div className="text-sm text-purple-600 font-medium mt-1">Tagged Tasks</div>
                        </div>
                        
                        <div className="text-center p-4 bg-white rounded-xl border border-purple-100 shadow-sm">
                          <div className="text-3xl font-bold text-purple-700">{hashtagAnalytics.hashtag_usage_rate}%</div>
                          <div className="text-sm text-purple-600 font-medium mt-1">Usage Rate</div>
                        </div>
                      </div>

                      {/* Top Performing Hashtags */}
                      {hashtagAnalytics.hashtag_analytics && hashtagAnalytics.hashtag_analytics.length > 0 && (
                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                          {/* Most Used Hashtags */}
                          <div className="bg-white rounded-xl p-4 border border-purple-100">
                            <h4 className="font-semibold text-purple-800 mb-3 flex items-center">
                              <BarChart3 className="w-4 h-4 mr-2" />
                              Most Used Hashtags
                            </h4>
                            <div className="space-y-2">
                              {hashtagAnalytics.hashtag_analytics.slice(0, 5).map((hashtag, index) => (
                                <div key={index} className="flex items-center justify-between p-2 bg-purple-50 rounded-lg">
                                  <div className="flex items-center">
                                    <span className="text-sm font-mono text-purple-700">#{hashtag.hashtag}</span>
                                  </div>
                                  <div className="flex items-center space-x-2">
                                    <span className="text-sm text-purple-600">{hashtag.total_tasks} tasks</span>
                                    <div className="w-16 bg-purple-200 rounded-full h-2">
                                      <div 
                                        className="bg-purple-500 h-2 rounded-full" 
                                        style={{
                                          width: `${Math.min(100, (hashtag.total_tasks / Math.max(...hashtagAnalytics.hashtag_analytics.map(h => h.total_tasks))) * 100)}%`
                                        }}
                                      ></div>
                                    </div>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>

                          {/* Best Performing Hashtags */}
                          <div className="bg-white rounded-xl p-4 border border-purple-100">
                            <h4 className="font-semibold text-purple-800 mb-3 flex items-center">
                              <TrendingUp className="w-4 h-4 mr-2" />
                              Best Completion Rates
                            </h4>
                            <div className="space-y-2">
                              {hashtagAnalytics.top_performing_hashtags && hashtagAnalytics.top_performing_hashtags.slice(0, 5).map((hashtag, index) => (
                                <div key={index} className="flex items-center justify-between p-2 bg-green-50 rounded-lg">
                                  <div className="flex items-center">
                                    <span className="text-sm font-mono text-green-700">#{hashtag.hashtag}</span>
                                  </div>
                                  <div className="flex items-center space-x-2">
                                    <span className="text-sm text-green-600">{hashtag.completion_rate}%</span>
                                    <div className="w-16 bg-green-200 rounded-full h-2">
                                      <div 
                                        className="bg-green-500 h-2 rounded-full" 
                                        style={{width: `${hashtag.completion_rate}%`}}
                                      ></div>
                                    </div>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Hashtag Trends Summary */}
                      {hashtagAnalytics.hashtag_trends && (
                        <div className="mt-6 grid grid-cols-3 gap-4">
                          {hashtagAnalytics.hashtag_trends.most_used && (
                            <div className="text-center p-3 bg-blue-50 rounded-lg border border-blue-200">
                              <div className="text-sm text-blue-600 mb-1">Most Used</div>
                              <div className="font-mono text-lg font-bold text-blue-700">#{hashtagAnalytics.hashtag_trends.most_used}</div>
                            </div>
                          )}
                          
                          {hashtagAnalytics.hashtag_trends.highest_completion && (
                            <div className="text-center p-3 bg-green-50 rounded-lg border border-green-200">
                              <div className="text-sm text-green-600 mb-1">Best Performance</div>
                              <div className="font-mono text-lg font-bold text-green-700">#{hashtagAnalytics.hashtag_trends.highest_completion}</div>
                            </div>
                          )}
                          
                          {hashtagAnalytics.hashtag_trends.most_overdue && (
                            <div className="text-center p-3 bg-red-50 rounded-lg border border-red-200">
                              <div className="text-sm text-red-600 mb-1">Needs Attention</div>
                              <div className="font-mono text-lg font-bold text-red-700">#{hashtagAnalytics.hashtag_trends.most_overdue}</div>
                            </div>
                          )}
                        </div>
                      )}

                      {(!hashtagAnalytics.hashtag_analytics || hashtagAnalytics.hashtag_analytics.length === 0) && (
                        <div className="text-center py-8">
                          <Award className="w-16 h-16 text-purple-300 mx-auto mb-4" />
                          <h4 className="text-lg font-semibold text-purple-800 mb-2">No Hashtags Found</h4>
                          <p className="text-purple-600">Start using hashtags in your task titles and descriptions to track themed work!</p>
                          <p className="text-sm text-purple-500 mt-2">Example: #marketing #urgent #quarterly-review</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                )}
              </div>
            </div>
          )}

          {!workspaceAnalytics && !error && workspaces.length === 0 && (
            <div className="text-center py-16">
              <Building2 className="w-20 h-20 text-gray-300 mx-auto mb-6" />
              <h3 className="text-2xl font-semibold text-gray-900 mb-4">No Workspaces Found</h3>
              <p className="text-gray-600 mb-6 text-lg">Create a workspace to start viewing analytics.</p>
              <Button onClick={() => navigate('/dashboard')} className="bg-green-600 hover:bg-green-700">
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