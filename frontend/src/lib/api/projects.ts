import { apiDelete, apiGet, apiPost } from './client';
import type {
	CreatedProject,
	CreatedGrove,
	Gate,
	AddedGroveMember,
	GroveMember,
	GroveMembersResponse,
	GroveSummary,
	ProjectBoard,
	ProjectMember,
	ProjectMembersResponse,
	ProjectSummary,
	Sprint
} from './types';

export function getGroves(): Promise<GroveSummary[]> {
	return apiGet('/api/v1/groves/');
}

export function createGrove(body: { name: string; description?: string }): Promise<CreatedGrove> {
	return apiPost('/api/v1/groves/', body);
}

export function getGroveMembers(groveId: number): Promise<GroveMembersResponse> {
	return apiGet(`/api/v1/groves/${groveId}/members/`);
}

export function addGroveMember(
	groveId: number,
	body: { user_id?: number; username?: string; role?: 'ADMIN' | 'MEMBER' }
): Promise<AddedGroveMember> {
	return apiPost(`/api/v1/groves/${groveId}/members/`, body);
}

export function getProjects(): Promise<ProjectSummary[]> {
	return apiGet('/api/v1/projects/');
}

export function createProject(body: {
	name: string;
	description?: string;
	grove_id?: number;
}): Promise<CreatedProject> {
	return apiPost('/api/v1/projects/', body);
}

export function getProject(projectId: number): Promise<ProjectSummary> {
	return apiGet(`/api/v1/projects/${projectId}/`);
}

export function getProjectMembers(projectId: number): Promise<ProjectMembersResponse> {
	return apiGet(`/api/v1/projects/${projectId}/members/`);
}

export function addProjectMember(
	projectId: number,
	body: { user_id?: number; username?: string; role?: 'MANAGER' | 'MEMBER' }
): Promise<ProjectMember> {
	return apiPost(`/api/v1/projects/${projectId}/members/add/`, body);
}

export function removeProjectMember(projectId: number, userId: number): Promise<{ project_id: number; removed_user_id: number }> {
	return apiDelete(`/api/v1/projects/${projectId}/members/${userId}/`);
}

export function addProjectGate(
	projectId: number,
	body: { name: string; exit_criteria?: string; target_date?: string | null }
): Promise<Gate> {
	return apiPost(`/api/v1/projects/${projectId}/gates/`, body);
}

export function addProjectSprint(
	projectId: number,
	body: { name: string; goal?: string; start_date?: string | null; end_date?: string | null }
): Promise<Sprint> {
	return apiPost(`/api/v1/projects/${projectId}/sprints/`, body);
}

export function getProjectSprints(projectId: number): Promise<Sprint[]> {
	return apiGet(`/api/v1/projects/${projectId}/sprints/`);
}

export function getProjectBoard(projectId: number): Promise<ProjectBoard> {
	return apiGet(`/api/v1/projects/${projectId}/board/`);
}
