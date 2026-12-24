import { getProjects } from '#lib/api/projects';
import type { ProjectSummary } from '#lib/api/types';

interface ProjectsState {
	items: ProjectSummary[];
	loading: boolean;
	error: string | null;
}

export const projectsState = $state<ProjectsState>({
	items: [],
	loading: false,
	error: null
});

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
