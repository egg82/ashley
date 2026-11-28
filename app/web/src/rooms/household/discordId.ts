/** A Discord user id is 17 to 20 digits (Developer Mode, right-click, Copy User ID); the route refuses anything else. */
export const looksLikeDiscordId = (s: string): boolean => /^[0-9]{17,20}$/.test(s.trim());
