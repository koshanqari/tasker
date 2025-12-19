/**
 * Centralized Date/Time Utility Functions
 * Handles user preferences for timezone, date format, and time format
 */

// Default preferences fallback
const DEFAULT_PREFERENCES = {
  timezone: 'UTC',
  date_format: 'DD MMM YYYY',
  time_format: '12'
};

/**
 * Format date according to user preferences
 * @param {string|Date} dateString - Date to format
 * @param {Object} userPreferences - User preferences object
 * @param {Object} options - Additional formatting options
 * @returns {string} Formatted date string
 */
export const formatDate = (dateString, userPreferences = {}, options = {}) => {
  if (!dateString) return '';
  
  try {
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return dateString; // Return original if invalid
    
    // Merge with defaults
    const prefs = { ...DEFAULT_PREFERENCES, ...userPreferences };
    const format = options.format || prefs.date_format;
    const timezone = options.timezone || prefs.timezone;
    
    // Handle different date formats
    switch (format) {
      case 'DD MMM YYYY':
        return new Intl.DateTimeFormat('en-US', {
          day: '2-digit',
          month: 'short',
          year: 'numeric',
          timeZone: timezone
        }).format(date);
      
      case 'MM/DD/YYYY':
        return new Intl.DateTimeFormat('en-US', {
          month: '2-digit',
          day: '2-digit',
          year: 'numeric',
          timeZone: timezone
        }).format(date);
      
      case 'DD/MM/YYYY':
        return new Intl.DateTimeFormat('en-GB', {
          day: '2-digit',
          month: '2-digit',
          year: 'numeric',
          timeZone: timezone
        }).format(date);
      
      case 'YYYY-MM-DD':
        return new Intl.DateTimeFormat('sv-SE', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          timeZone: timezone
        }).format(date);
      
      case 'DD-MM-YYYY':
        const ddMmYyyy = new Intl.DateTimeFormat('en-GB', {
          day: '2-digit',
          month: '2-digit',
          year: 'numeric',
          timeZone: timezone
        }).format(date);
        return ddMmYyyy.replace(/\//g, '-');
      
      case 'MM-DD-YYYY':
        const mmDdYyyy = new Intl.DateTimeFormat('en-US', {
          month: '2-digit',
          day: '2-digit',
          year: 'numeric',
          timeZone: timezone
        }).format(date);
        return mmDdYyyy.replace(/\//g, '-');
      
      default:
        return new Intl.DateTimeFormat('en-US', {
          day: '2-digit',
          month: 'short',
          year: 'numeric',
          timeZone: timezone
        }).format(date);
    }
  } catch (error) {
    console.error('Error formatting date:', error);
    return dateString;
  }
};

/**
 * Format time according to user preferences
 * @param {string|Date} dateString - Date to format time from
 * @param {Object} userPreferences - User preferences object
 * @param {Object} options - Additional formatting options
 * @returns {string} Formatted time string
 */
export const formatTime = (dateString, userPreferences = {}, options = {}) => {
  if (!dateString) return '';
  
  try {
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return dateString;
    
    // Merge with defaults
    const prefs = { ...DEFAULT_PREFERENCES, ...userPreferences };
    const format = options.format || prefs.time_format;
    const timezone = options.timezone || prefs.timezone;
    const hour12 = format === '12';
    
    return new Intl.DateTimeFormat('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: hour12,
      timeZone: timezone
    }).format(date);
  } catch (error) {
    console.error('Error formatting time:', error);
    return dateString;
  }
};

/**
 * Format combined date and time
 * @param {string|Date} dateString - Date to format
 * @param {Object} userPreferences - User preferences object
 * @param {Object} options - Additional formatting options
 * @returns {string} Formatted date and time string
 */
export const formatDateTime = (dateString, userPreferences = {}, options = {}) => {
  if (!dateString) return '';
  
  const date = formatDate(dateString, userPreferences, options);
  const time = formatTime(dateString, userPreferences, options);
  
  return `${date} at ${time}`;
};

/**
 * Convert user's local time to UTC for backend storage
 * @param {string} dateString - Date string from user input (YYYY-MM-DD)
 * @param {string} timeString - Time string from user input (HH:MM)
 * @param {Object} userPreferences - User preferences object
 * @returns {string} ISO string in UTC
 */
export const convertToUTC = (dateString, timeString, userPreferences = {}) => {
  if (!dateString) return null;
  
  try {
    const prefs = { ...DEFAULT_PREFERENCES, ...userPreferences };
    const timeStr = timeString || '09:00';
    
    // Create a date string in the format that works with user's timezone
    const localDateTimeString = `${dateString}T${timeStr}:00`;
    
    // Parse the date as if it's in the user's timezone
    // This creates a Date object representing the local time in user's timezone
    const tempDate = new Date(localDateTimeString);
    
    // Get the timezone offset for the user's timezone at this specific date
    // This is important for handling DST correctly
    const userTimezone = prefs.timezone || 'UTC';
    
    // Use Intl.DateTimeFormat to get the correct UTC conversion
    // This properly handles DST and timezone rules
    const formatter = new Intl.DateTimeFormat('en-CA', {
      timeZone: userTimezone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false
    });
    
    // Parse the formatted result to ensure we're working with the right time
    const parts = formatter.formatToParts(tempDate);
    const partMap = {};
    parts.forEach(part => {
      partMap[part.type] = part.value;
    });
    
    // Create the date in user's timezone
    const userLocalTime = new Date(`${partMap.year}-${partMap.month}-${partMap.day}T${partMap.hour}:${partMap.minute}:${partMap.second}`);
    
    // Calculate the offset between the intended time and what we got
    const intendedTime = new Date(`${dateString}T${timeStr}:00`);
    const offset = userLocalTime.getTime() - intendedTime.getTime();
    
    // Adjust by the offset to get the correct UTC time
    const correctUTC = new Date(tempDate.getTime() - offset);
    
    return correctUTC.toISOString();
  } catch (error) {
    console.error('Error converting to UTC:', error);
    
    // Fallback: simple conversion (what we had before)
    try {
      const fallbackDateTime = new Date(`${dateString}T${timeString || '09:00'}:00`);
      return fallbackDateTime.toISOString();
    } catch (fallbackError) {
      console.error('Fallback conversion also failed:', fallbackError);
      return null;
    }
  }
};

/**
 * Check if a date is in the past relative to user's timezone
 * @param {string|Date} dateString - Date to check (should be UTC ISO string from backend)
 * @param {Object} userPreferences - User preferences object
 * @returns {boolean} True if date is in the past
 */
export const isDateInPast = (dateString, userPreferences = {}) => {
  if (!dateString) return false;
  
  try {
    const prefs = { ...DEFAULT_PREFERENCES, ...userPreferences };
    const userTimezone = prefs.timezone || 'UTC';
    
    // Parse the date (should be UTC from backend)
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return false;
    
    // Get current time in user's timezone
    const now = new Date();
    
    // Convert both dates to user's timezone for comparison
    const dateInUserTZ = new Date(date.toLocaleString("en-US", { timeZone: userTimezone }));
    const nowInUserTZ = new Date(now.toLocaleString("en-US", { timeZone: userTimezone }));
    
    return dateInUserTZ < nowInUserTZ;
  } catch (error) {
    console.error('Error checking if date is in past:', error);
    return false;
  }
};

/**
 * Get current date/time in user's timezone
 * @param {Object} userPreferences - User preferences object
 * @returns {Date} Current date in user's timezone
 */
export const getCurrentDateInUserTimezone = (userPreferences = {}) => {
  const prefs = { ...DEFAULT_PREFERENCES, ...userPreferences };
  const now = new Date();
  
  // Create a new Date object representing the current time in user's timezone
  return new Date(now.toLocaleString("en-US", { timeZone: prefs.timezone }));
};

/**
 * Auto-detect user's timezone using browser API
 * @returns {string} Detected timezone (e.g., 'America/New_York')
 */
export const detectUserTimezone = () => {
  try {
    // Use Intl.DateTimeFormat to get the user's timezone
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    
    // Validate that we got a proper timezone
    if (timezone && timezone.includes('/')) {
      return timezone;
    }
    
    // Fallback detection methods
    const date = new Date();
    const januaryOffset = new Date(date.getFullYear(), 0, 1).getTimezoneOffset();
    const julyOffset = new Date(date.getFullYear(), 6, 1).getTimezoneOffset();
    
    // Map common timezone offsets to timezone names
    const timezoneMap = {
      '-480': 'America/Los_Angeles', // PST/PDT
      '-420': 'America/Denver',      // MST/MDT
      '-360': 'America/Chicago',     // CST/CDT
      '-300': 'America/New_York',    // EST/EDT
      '0': 'Europe/London',          // GMT/BST
      '60': 'Europe/Berlin',         // CET/CEST
      '120': 'Europe/Helsinki',      // EET/EEST
      '330': 'Asia/Kolkata',         // IST
      '480': 'Asia/Shanghai',        // CST
      '540': 'Asia/Tokyo'            // JST
    };
    
    const currentOffset = date.getTimezoneOffset().toString();
    return timezoneMap[currentOffset] || 'UTC';
    
  } catch (error) {
    console.error('Error detecting timezone:', error);
    return 'UTC';
  }
};

/**
 * Check if user preferences need timezone initialization
 * @param {Object} userPreferences - Current user preferences
 * @returns {boolean} True if timezone should be auto-detected
 */
export const shouldAutoDetectTimezone = (userPreferences) => {
  return !userPreferences || 
         !userPreferences.timezone || 
         userPreferences.timezone === 'UTC' ||
         userPreferences.timezone === DEFAULT_PREFERENCES.timezone;
};

/**
 * Create initial user preferences with detected timezone
 * @returns {Object} Initial preferences with detected timezone
 */
export const createInitialUserPreferences = () => {
  const detectedTimezone = detectUserTimezone();
  
  return {
    ...DEFAULT_PREFERENCES,
    timezone: detectedTimezone
  };
};
export const parseUserPreferences = (preferencesData) => {
  // Handle null, undefined, empty object, or empty string cases
  if (!preferencesData || 
      (typeof preferencesData === 'object' && Object.keys(preferencesData).length === 0) ||
      (typeof preferencesData === 'string' && preferencesData.trim() === '')) {
    return { ...DEFAULT_PREFERENCES };
  }
  
  // Handle string JSON case
  let parsedData = preferencesData;
  if (typeof preferencesData === 'string') {
    try {
      parsedData = JSON.parse(preferencesData);
    } catch (error) {
      console.warn('Failed to parse preferences JSON, using defaults:', error);
      return { ...DEFAULT_PREFERENCES };
    }
  }
  
  // Merge with defaults to ensure all required fields exist
  return {
    timezone: parsedData.timezone || DEFAULT_PREFERENCES.timezone,
    language: parsedData.language || DEFAULT_PREFERENCES.language || 'en',
    date_format: parsedData.date_format || DEFAULT_PREFERENCES.date_format,
    time_format: parsedData.time_format || DEFAULT_PREFERENCES.time_format
  };
};