import { apiGet, apiPatch } from './client';
import type { ProfileResponse } from './types';

export type ProfileUpdate = Partial<
	Pick<ProfileResponse, 'role_title' | 'department' | 'bio'>
> &
	Partial<Pick<ProfileResponse['user'], 'first_name' | 'last_name'>>;

export function getProfile(): Promise<ProfileResponse> {
	return apiGet('/api/v1/profile/');
}

export function updateProfile(changes: ProfileUpdate): Promise<ProfileResponse> {
	return apiPatch('/api/v1/profile/', changes);
}
