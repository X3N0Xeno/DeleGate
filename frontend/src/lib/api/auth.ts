import { apiGet, apiPost } from './client';
import type { AuthMe, AuthMeAuthenticated } from './types';

export function getMe(): Promise<AuthMe> {
	return apiGet('/api/v1/auth/me/');
}

export function login(username: string, password: string): Promise<AuthMeAuthenticated> {
	return apiPost('/api/v1/auth/login/', { username, password });
}

export function register(
	username: string,
	password1: string,
	password2: string
): Promise<AuthMeAuthenticated> {
	return apiPost('/api/v1/auth/register/', { username, password1, password2 });
}

export function logout(): Promise<{ authenticated: false }> {
	return apiPost('/api/v1/auth/logout/');
}
