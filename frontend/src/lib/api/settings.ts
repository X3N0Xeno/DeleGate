import { apiGet, apiPatch, apiPost } from './client';
import type { Priority, SettingsData, Theme } from './types';

export type SettingsUpdate = Partial<
	Pick<SettingsData, 'default_priority' | 'compact_view' | 'email_notifications' | 'weekly_digest'>
>;

export interface PasswordUpdate {
	current_password: string;
	new_password: string;
	confirm_password: string;
}

export function getSettings(): Promise<SettingsData> {
	return apiGet('/api/v1/settings/');
}

export function updateSettings(changes: SettingsUpdate): Promise<SettingsData> {
	return apiPatch('/api/v1/settings/', changes);
}

export function updateTheme(theme: Theme): Promise<{ theme: Theme }> {
	return apiPost('/api/v1/settings/theme/', { theme });
}

export function updatePassword(changes: PasswordUpdate): Promise<{ password_updated: true }> {
	return apiPost('/api/v1/settings/password/', changes);
}

export const priorities: readonly Priority[] = ['LOW', 'MED', 'HIGH', 'CRIT'];
