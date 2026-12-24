import { getGroves, getProjects } from '#lib/api/projects';
import type { GroveSummary, ProjectSummary } from '#lib/api/types';

interface ProjectsState {
	items: ProjectSummary[];
	groves: GroveSummary[];
	activeProjectId: number | null;
	loading: boolean;
	error: string | null;
}

export const projectsState = $state<ProjectsState>({
	items: [],
	groves: [],
	activeProjectId: null,
	loading: false,
	error: null
});

export async function refreshWorkspace(): Promise<void> {
	projectsState.loading = true;
	projectsState.error = null;
	try {
		const [groves, projects] = await Promise.all([getGroves(), getProjects()]);
		projectsState.groves = groves;
		projectsState.items = projects;
		if (
			projectsState.activeProjectId !== null &&
			!projects.some((project) => project.id === projectsState.activeProjectId)
		) {
			projectsState.activeProjectId = null;
		}
	} catch (error) {
		projectsState.error = error instanceof Error ? error.message : 'Could not load workspace.';
		throw error;
	} finally {
		projectsState.loading = false;
	}
}

export async function refreshProjects(): Promise<void> {
	projectsState.loading = true;
	projectsState.error = null;
	try {
		projectsState.items = await getProjects();
	} catch (error) {
		projectsState.error = error instanceof Error ? error.message : 'Could not load projects.';
		throw error;
	} finally {
		projectsState.loading = false;
	}
}

export async function refreshGroves(): Promise<void> {
	projectsState.groves = await getGroves();
}

export function setActiveProject(projectId: number | null): void {
	projectsState.activeProjectId = projectId;
}

export function clearWorkspace(): void {
	projectsState.items = [];
	projectsState.groves = [];
	projectsState.activeProjectId = null;
	projectsState.error = null;
}
