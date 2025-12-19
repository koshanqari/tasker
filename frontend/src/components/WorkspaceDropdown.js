import React from 'react';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select';
import { Badge } from './ui/badge';

/**
 * Reusable Workspace Dropdown Component
 * 
 * Provides consistent workspace selection UI across all pages
 * Includes plan badges and responsive design
 */
const WorkspaceDropdown = ({
  workspaces = [],
  currentWorkspace = null,
  onWorkspaceChange,
  label = "Workspace:",
  placeholder = "Select workspace",
  showPlanBadges = true,
  className = "",
  disabled = false,
  // Settings page specific styling
  settingsStyle = false
}) => {
  // Don't render if only one workspace (optional behavior) 
  if (workspaces.length <= 1) {
    return null;
  }

  const renderSettingsStyle = () => (
    <Select value={currentWorkspace?.slug || ''} onValueChange={onWorkspaceChange} disabled={disabled}>
      <SelectTrigger className={`transition-all duration-200 hover:border-indigo-300 ${className}`}>
        <SelectValue placeholder={placeholder}>
          <span className="font-medium truncate">{currentWorkspace?.name || placeholder}</span>
        </SelectValue>
      </SelectTrigger>
      <SelectContent>
        {workspaces.map(workspace => (
          <SelectItem key={workspace.slug} value={workspace.slug}>
            <div className="flex items-center gap-2">
              <div className={`w-2 h-2 rounded-full ${getPlanDotColor(workspace.plan)}`}></div>
              <span className="truncate">{workspace.name}</span>
              <span className="text-xs text-gray-500 flex-shrink-0">({workspace.plan || 'Free'})</span>
            </div>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );

  const renderStandardStyle = () => (
    <div className={`flex items-center space-x-2 ${className}`}>
      {label && (
        <label className="text-sm font-medium text-gray-700 whitespace-nowrap">
          {label}
        </label>
      )}
      <Select 
        value={currentWorkspace?.slug || ''} 
        onValueChange={onWorkspaceChange}
        disabled={disabled}
      >
        <SelectTrigger className="w-48 min-w-0">
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent>
          {workspaces.map((workspace) => (
            <SelectItem key={workspace.slug} value={workspace.slug}>
              <div className="flex items-center justify-between w-full">
                <span className="truncate max-w-[120px]">{workspace.name}</span>
                {showPlanBadges && (
                  <Badge 
                    variant="outline" 
                    className={`ml-2 text-xs ${getPlanBadgeStyle(workspace.plan)}`}
                  >
                    {workspace.plan}
                  </Badge>
                )}
              </div>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );

  return settingsStyle ? renderSettingsStyle() : renderStandardStyle();
};

/**
 * Get plan-specific badge styling
 */
const getPlanBadgeStyle = (plan) => {
  switch (plan?.toLowerCase()) {
    case 'premium':
      return 'bg-purple-50 text-purple-700 border-purple-200';
    case 'pro':
      return 'bg-blue-50 text-blue-700 border-blue-200';
    case 'free':
    default:
      return 'bg-gray-50 text-gray-600 border-gray-200';
  }
};

/**
 * Get plan-specific dot color for settings style
 */
const getPlanDotColor = (plan) => {
  switch (plan?.toLowerCase()) {
    case 'premium':
      return 'bg-purple-500';
    case 'pro':
      return 'bg-blue-500';
    case 'free':
    default:
      return 'bg-gray-400';
  }
};

export default WorkspaceDropdown;