import React, { createContext, useContext, useState, useEffect } from 'react';
import axios from 'axios';
import { parseUserPreferences } from '../utils/dateTimeUtils';

// Create the context
const UserPreferencesContext = createContext();

// Create axios instance
const api = axios.create({
  baseURL: process.env.REACT_APP_BACKEND_URL,
  withCredentials: true,
});

// Provider component
export const UserPreferencesProvider = ({ children }) => {
  const [userPreferences, setUserPreferences] = useState({
    timezone: 'UTC',
    language: 'en',
    date_format: 'DD MMM YYYY',
    time_format: '12'
  });
  const [loading, setLoading] = useState(true);

  // Load user preferences from API
  const loadUserPreferences = async () => {
    try {
      const response = await api.get('/users/profile');
      const preferences = response.data.preferences;
      if (preferences) {
        const parsedPreferences = parseUserPreferences(preferences);
        setUserPreferences(parsedPreferences);
      }
    } catch (error) {
      console.error('Failed to load user preferences:', error);
      // Keep default values if loading fails
    } finally {
      setLoading(false);
    }
  };

  // Update user preferences (for settings page)
  const updateUserPreferences = async (newPreferences) => {
    try {
      setUserPreferences(newPreferences);
      // You can add API call here to save preferences to backend
      await api.put('/users/profile', {
        preferences: newPreferences
      });
    } catch (error) {
      console.error('Failed to update user preferences:', error);
      // Optionally revert the changes on error
    }
  };

  // Load preferences on mount
  useEffect(() => {
    loadUserPreferences();
  }, []);

  const contextValue = {
    userPreferences,
    setUserPreferences,
    updateUserPreferences,
    loadUserPreferences,
    loading
  };

  return (
    <UserPreferencesContext.Provider value={contextValue}>
      {children}
    </UserPreferencesContext.Provider>
  );
};

// Custom hook to use user preferences
export const useUserPreferences = () => {
  const context = useContext(UserPreferencesContext);
  if (!context) {
    throw new Error('useUserPreferences must be used within a UserPreferencesProvider');
  }
  return context;
};

// Custom hook for formatting dates with user preferences
export const useDateTimeFormatter = () => {
  const { userPreferences } = useUserPreferences();
  
  return {
    formatDate: (dateString, options = {}) => {
      if (!dateString) return '';
      const { formatDate } = require('../utils/dateTimeUtils');
      return formatDate(dateString, userPreferences, options);
    },
    formatTime: (dateString, options = {}) => {
      if (!dateString) return '';
      const { formatTime } = require('../utils/dateTimeUtils');
      return formatTime(dateString, userPreferences, options);
    },
    formatDateTime: (dateString, options = {}) => {
      if (!dateString) return '';
      const { formatDateTime } = require('../utils/dateTimeUtils');
      return formatDateTime(dateString, userPreferences, options);
    }
  };
};