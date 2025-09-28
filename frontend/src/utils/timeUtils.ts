import moment from "moment-timezone";

/**
 * Format a UTC timestamp to IST (Indian Standard Time)
 * @param dateString - UTC timestamp string
 * @param format - Moment.js format string (default: "MMM DD, YYYY hh:mm A")
 * @returns Formatted date string in IST
 */
export const formatToIST = (
  dateString: string,
  format: string = "MMM DD, YYYY hh:mm A"
): string => {
  return moment.utc(dateString).tz("Asia/Kolkata").format(format);
};

/**
 * Format a UTC timestamp to IST with relative time
 * @param dateString - UTC timestamp string
 * @returns Formatted date string with relative time (e.g., "2 hours ago")
 */
export const formatToISTRelative = (dateString: string): string => {
  return moment.utc(dateString).tz("Asia/Kolkata").fromNow();
};

/**
 * Get current IST timestamp
 * @returns Current timestamp in IST
 */
export const getCurrentIST = (): string => {
  return moment().tz("Asia/Kolkata").format("MMM DD, YYYY hh:mm A");
};

/**
 * Format duration in seconds to human readable format
 * @param seconds - Duration in seconds
 * @returns Formatted duration string
 */
export const formatDuration = (seconds?: number): string => {
  if (!seconds) return "N/A";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `${minutes}m ${remainingSeconds.toFixed(1)}s`;
};
