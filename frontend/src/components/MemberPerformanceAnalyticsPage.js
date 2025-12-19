import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from './ui/button';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Badge } from './ui/badge';
import { Avatar, AvatarFallback, AvatarImage } from './ui/avatar';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { Calendar } from './ui/calendar';
import { ArrowLeft, CalendarIcon, Users, AlertCircle, Crown, MessageSquare, FileText } from 'lucide-react';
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

// Member Performance Analytics Page Component
const MemberPerformanceAnalyticsPage = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [workspaces, setWorkspaces] = useState([]);
  const [currentWorkspace, setCurrentWorkspace] = useState(null);
  const [memberAnalytics, setMemberAnalytics] = useState([]);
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
        // Find a premium workspace if available
        const premiumWorkspace = response.data.find(ws => ws.plan?.toUpperCase() === 'PREMIUM');
        const selectedWorkspace = premiumWorkspace || response.data[0];
        setCurrentWorkspace(selectedWorkspace);
        loadMemberAnalytics(selectedWorkspace.slug);
      } else {
        setLoading(false);
      }
    } catch (error) {
      console.error('Failed to load workspaces:', error);
      setError('Failed to load workspace data');
      setLoading(false);
    }
  };

  const loadMemberAnalytics = async (workspaceSlug) => {
    if (!workspaceSlug) return;
    
    try {
      setLoading(true);
      setError(null);
      
      // Add explicit authentication headers for better reliability
      const sessionToken = localStorage.getItem('session_token');
      if (!sessionToken) {
        setError('Please log in to view member performance analytics');
        setLoading(false);
        return;
      }
      
      const response = await api.get(`/analytics/${workspaceSlug}/member-performance`, {
        headers: {
          'Authorization': `Bearer ${sessionToken}`,
          'Content-Type': 'application/json'
        }
      });
      
      // Ensure we always set an array
      const memberData = response.data;
      if (Array.isArray(memberData)) {
        setMemberAnalytics(memberData);
      } else if (memberData) {
        // If response is an object with members array
        setMemberAnalytics(memberData.members || memberData.analytics || []);
      } else {
        setMemberAnalytics([]);
      }
      
      console.log('✅ Member analytics loaded:', memberData);
    } catch (error) {
      console.error('❌ Failed to load member analytics:', error);
      console.error('Error details:', error.response?.data);
      
      // Always set empty array on error to prevent map error
      setMemberAnalytics([]);
      
      if (error.response?.status === 401) {
        setError('Authentication required. Please log in again to access member performance analytics.');
      } else if (error.response?.status === 403) {
        setError('Member performance analytics requires Premium plan. Upgrade to Premium to access detailed member insights.');
      } else {
        setError('Failed to load member performance analytics');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleWorkspaceChange = (workspaceSlug) => {
    const selectedWorkspace = workspaces.find(ws => ws.slug === workspaceSlug);
    setCurrentWorkspace(selectedWorkspace);
    setMemberAnalytics([]); // Always set empty array, never null
    loadMemberAnalytics(workspaceSlug);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-32 w-32 border-b-2 border-purple-600 mx-auto"></div>
          <p className="mt-4 text-lg text-gray-600">Loading member performance analytics...</p>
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
              <Users className="w-8 h-8 mr-3 text-purple-600" />
              Member Performance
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
            
            {/* Member Selector */}
            {memberAnalytics && memberAnalytics.length > 0 && (
              <div className="flex items-center space-x-3">
                <span className="text-sm font-semibold text-gray-700">Member:</span>
                <select 
                  className="px-4 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-purple-500 bg-white shadow-sm min-w-[200px]"
                  onChange={(e) => {
                    if (e.target.value === 'all') {
                      // Show all members
                    } else {
                      // Filter to specific member
                      const selectedMember = memberAnalytics.find(m => m.user_id === e.target.value);
                      console.log('Selected member:', selectedMember);
                    }
                  }}
                >
                  <option value="all">All Members</option>
                  {memberAnalytics.map(member => (
                    <option key={member.user_id} value={member.user_id}>
                      {member.name} ({member.email})
                    </option>
                  ))}
                </select>
              </div>
            )}
            
            {/* Date Range Filter */}
            <div className="flex items-center space-x-2">
              <span className="text-sm font-medium text-gray-700">Date Range:</span>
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
                  />
                </PopoverContent>
              </Popover>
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
              {(error.includes('Premium plan') || error.includes('Premium') || error.includes('plan feature')) && (
                <div className="mt-4">
                  <Button 
                    className="bg-gradient-to-r from-purple-600 to-violet-600 hover:from-purple-700 hover:to-violet-700 text-white shadow-lg"
                    onClick={() => navigate('/settings?tab=billing')}
                  >
                    <Crown className="w-4 h-4 mr-2" />
                    Upgrade to Premium
                  </Button>
                </div>
              )}
            </div>
          )}

          {memberAnalytics && currentWorkspace && (
            <div className="space-y-8">
              {/* Header with workspace info */}
              <div className="bg-gradient-to-r from-purple-50 to-violet-50 border border-purple-200 rounded-lg p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-2xl font-bold text-purple-800">{currentWorkspace.name}</h2>
                    <p className="text-purple-600 mt-1">Team Member Performance Overview</p>
                  </div>
                  <div className="text-right">
                    <div className="text-3xl font-bold text-purple-700">{memberAnalytics.length}</div>
                    <p className="text-sm text-purple-600">Active Members</p>
                  </div>
                </div>
              </div>

              {/* Member Performance Cards */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {Array.isArray(memberAnalytics) && memberAnalytics.length > 0 ? memberAnalytics.map((member, index) => (
                  <Card key={member.user_id} className="bg-white border-gray-200 hover:shadow-lg transition-shadow duration-200">
                    <CardHeader className="pb-4">
                      <div className="flex items-center space-x-4">
                        <Avatar className="w-12 h-12">
                          <AvatarImage src={member.picture} />
                          <AvatarFallback className="bg-gradient-to-br from-purple-500 to-violet-600 text-white">
                            {member.name?.split(' ').map(n => n[0]).join('').toUpperCase() || 'U'}
                          </AvatarFallback>
                        </Avatar>
                        <div className="flex-1">
                          <h3 className="text-lg font-semibold text-gray-900">{member.name}</h3>
                          <p className="text-sm text-gray-600">{member.email}</p>
                          <div className="flex items-center mt-1">
                            <Badge 
                              variant={member.completion_rate >= 80 ? "default" : member.completion_rate >= 60 ? "secondary" : "destructive"}
                              className="text-xs"
                            >
                              {member.completion_rate >= 80 ? "High Performer" : member.completion_rate >= 60 ? "Good Performer" : "Needs Improvement"}
                            </Badge>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-2xl font-bold text-purple-700">{member.completion_rate}%</div>
                          <p className="text-xs text-gray-600">Completion Rate</p>
                        </div>
                      </div>
                    </CardHeader>
                    
                    <CardContent className="space-y-4">
                      {/* Key Metrics Grid - Real Workspace Data */}
                      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                        <div className="text-center p-3 bg-green-50 rounded-lg border border-green-200">
                          <div className="text-lg font-bold text-green-700">{member.total_assigned}</div>
                          <p className="text-xs text-green-600">Tasks Assigned</p>
                        </div>
                        
                        <div className="text-center p-3 bg-blue-50 rounded-lg border border-blue-200">
                          <div className="text-lg font-bold text-blue-700">{member.completed_assigned}</div>
                          <p className="text-xs text-blue-600">Completed</p>
                        </div>
                        
                        <div className="text-center p-3 bg-purple-50 rounded-lg border border-purple-200">
                          <div className="text-lg font-bold text-purple-700">{member.completion_rate}%</div>
                          <p className="text-xs text-purple-600">Completion Rate</p>
                        </div>
                        
                        <div className="text-center p-3 bg-orange-50 rounded-lg border border-orange-200">
                          <div className="text-lg font-bold text-orange-700">{member.avg_completion_days}</div>
                          <p className="text-xs text-orange-600">Avg Days</p>
                        </div>
                      </div>

                      {/* Performance Progress Bars */}
                      <div className="space-y-3">
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-gray-600">Task Completion</span>
                          <div className="flex items-center space-x-2">
                            <div className="w-32 bg-gray-200 rounded-full h-2">
                              <div 
                                className="bg-green-600 h-2 rounded-full transition-all duration-300" 
                                style={{ width: `${member.completion_rate}%` }}
                              ></div>
                            </div>
                            <span className="text-sm font-medium text-gray-900">{member.completion_rate}%</span>
                          </div>
                        </div>

                        <div className="flex items-center justify-between">
                          <span className="text-sm text-gray-600">On-Time Delivery</span>
                          <div className="flex items-center space-x-2">
                            <div className="w-32 bg-gray-200 rounded-full h-2">
                              <div 
                                className="bg-blue-600 h-2 rounded-full transition-all duration-300" 
                                style={{ width: `${100 - (member.overdue_rate || 0)}%` }}
                              ></div>
                            </div>
                            <span className="text-sm font-medium text-gray-900">{100 - (member.overdue_rate || 0)}%</span>
                          </div>
                        </div>

                        <div className="flex items-center justify-between">
                          <span className="text-sm text-gray-600">Activity Level</span>
                          <div className="flex items-center space-x-2">
                            <div className="w-32 bg-gray-200 rounded-full h-2">
                              <div 
                                className="bg-purple-600 h-2 rounded-full transition-all duration-300" 
                                style={{ width: `${Math.min(100, (member.total_assigned || 0) * 10)}%` }}
                              ></div>
                            </div>
                            <span className="text-sm font-medium text-gray-900">{Math.min(100, (member.total_assigned || 0) * 10)}%</span>
                          </div>
                        </div>
                      </div>

                      {/* Workspace Contribution Stats */}
                      <div className="pt-3 border-t border-gray-100">
                        <div className="grid grid-cols-3 gap-4 text-center">
                          <div>
                            <div className="text-sm font-bold text-gray-900">{member.total_created}</div>
                            <p className="text-xs text-gray-600">Tasks Created</p>
                          </div>
                          <div>
                            <div className="text-sm font-bold text-gray-900">{member.overdue_assigned || 0}</div>
                            <p className="text-xs text-gray-600">Overdue</p>
                          </div>
                          <div>
                            <div className="text-sm font-bold text-gray-900">{Math.max(0, (member.total_assigned || 0) - (member.completed_assigned || 0))}</div>
                            <p className="text-xs text-gray-600">In Progress</p>
                          </div>
                        </div>
                      </div>

                      {/* Quick Actions */}
                      <div className="pt-3 border-t border-gray-100">
                        <div className="flex space-x-2">
                          <Button size="sm" variant="outline" className="flex-1">
                            <MessageSquare className="w-3 h-3 mr-1" />
                            Message
                          </Button>
                          <Button size="sm" variant="outline" className="flex-1">
                            <FileText className="w-3 h-3 mr-1" />
                            View Tasks
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                )) : (
                  <div className="col-span-full text-center py-12">
                    <Users className="w-16 h-16 text-gray-300 mx-auto mb-4" />
                    <h3 className="text-lg font-medium text-gray-900 mb-2">No Team Members Found</h3>
                    <p className="text-gray-600 mb-4">
                      {error ? error : "This workspace doesn't have any team members yet, or you may need a Premium plan to view member analytics."}
                    </p>
                    <Button onClick={() => navigate('/dashboard')}>
                      Go to Dashboard
                    </Button>
                  </div>
                )}
              </div>

              {/* Team Summary Stats */}
              {memberAnalytics.length > 0 && (
                <div className="space-y-6">
                  {/* Team Overview Chart */}
                  <Card className="bg-white border-gray-200">
                    <CardHeader>
                      <CardTitle className="text-lg font-semibold text-gray-900">Team Performance Overview</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                        <div className="text-center p-4 bg-green-50 rounded-lg border border-green-200">
                          <div className="text-3xl font-bold text-green-700">
                            {memberAnalytics.length > 0 ? Math.round(memberAnalytics.reduce((acc, member) => acc + (member.completion_rate || 0), 0) / memberAnalytics.length) : 0}%
                          </div>
                          <p className="text-sm text-green-600 mt-1">Avg Completion Rate</p>
                        </div>
                        
                        <div className="text-center p-4 bg-blue-50 rounded-lg border border-blue-200">
                          <div className="text-3xl font-bold text-blue-700">
                            {memberAnalytics.reduce((acc, member) => acc + (member.total_assigned || 0), 0)}
                          </div>
                          <p className="text-sm text-blue-600 mt-1">Total Tasks Assigned</p>
                        </div>
                        
                        <div className="text-center p-4 bg-purple-50 rounded-lg border border-purple-200">
                          <div className="text-3xl font-bold text-purple-700">
                            {memberAnalytics.reduce((acc, member) => acc + (member.completed_assigned || 0), 0)}
                          </div>
                          <p className="text-sm text-purple-600 mt-1">Total Completed</p>
                        </div>
                        
                        <div className="text-center p-4 bg-orange-50 rounded-lg border border-orange-200">
                          <div className="text-3xl font-bold text-orange-700">
                            {memberAnalytics.length}
                          </div>
                          <p className="text-sm text-orange-600 mt-1">Active Members</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>

                  {/* Member Performance Comparison Chart */}
                  <Card className="bg-white border-gray-200">
                    <CardHeader>
                      <CardTitle className="text-lg font-semibold text-gray-900">Member Performance Comparison</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-4">
                        {memberAnalytics.slice(0, 5).map((member, index) => (
                          <div key={member.user_id} className="flex items-center space-x-4">
                            <div className="w-24 text-sm font-medium text-gray-700 truncate">
                              {member.name?.split(' ')[0] || `Member ${index + 1}`}
                            </div>
                            <div className="flex-1">
                              <div className="flex items-center justify-between mb-1">
                                <span className="text-xs text-gray-600">Completion Rate</span>
                                <span className="text-xs font-bold text-gray-900">{member.completion_rate || 0}%</span>
                              </div>
                              <div className="w-full bg-gray-200 rounded-full h-2">
                                <div 
                                  className="bg-gradient-to-r from-blue-400 to-blue-600 h-2 rounded-full transition-all duration-500"
                                  style={{ width: `${member.completion_rate || 0}%` }}
                                ></div>
                              </div>
                            </div>
                            <div className="w-16 text-right">
                              <div className="text-sm font-bold text-gray-900">{member.completed_assigned || 0}</div>
                              <div className="text-xs text-gray-600">tasks</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </CardContent>
                  </Card>
                </div>
              )}
            </div>
          )}

          {!memberAnalytics && !error && workspaces.length === 0 && (
            <div className="text-center py-12">
              <Users className="w-16 h-16 text-gray-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">No Workspaces Found</h3>
              <p className="text-gray-600 mb-4">Create a workspace to start viewing member analytics.</p>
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

export default MemberPerformanceAnalyticsPage;